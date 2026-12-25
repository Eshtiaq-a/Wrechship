# Phase 2K — Quality Filter & Human-Approval Audit (K14)

**Role:** K14 — Human Review and Quality Filter Engineer (Read-Only Audit)
**Date:** 2026-12-24
**Repo:** `/Users/eshtiaqahmad/ship wrech ` (HEAD `a3d075c1` on `main`)
**Scope:** Read-only inspection of quality filtering, candidate eligibility/quarantine/rejection, `REVIEW_SHEET.md` generation, and human-approval enforcement. No production code modified.

---

## 1. Executive Summary & Filter Locations

| Component | Status | Location | Role |
|---|---|---|---|
| `scripts/quality_filter.py` | **ABSENT** | N/A (`scripts/` searched) | Referenced by `scripts/enrich_pilot.py:12,973` ("I9"); file does not exist in repo |
| Post-enrichment quality gate | **PRESENT** | `scripts/quality_gate.py:31-298` (`evaluate_enrichment`) | Severity-driven `APPROVED_FOR_HUMAN_REVIEW` / `QUARANTINED` / `REJECTED` decision; advisory scores |
| Pre-enrichment `--min-tier` filter | **BROKEN / NO-OP** | `scripts/enrich_pilot.py:12,727,937-938,972-976,988` | Crashes with `NameError: name 'log' is not defined` at L976; `min_tier` / `WRECKSHIP_MIN_TIER` never read |
| Layer-2 quality scorer (batch) | **PRESENT (UNWIRED)** | `scripts/quality_score.py:1-418` | Writes `data/quality/{records,index}.json` (tiers A/B/C/D); never read by `enrich_pilot.py` |
| Source quality analyzer | **PRESENT (UNWIRED)** | `scripts/source_quality.py:1-387` | Standalone URL classifier / coverage report; never called by pilot or quality gate |
| Human review sheet generator | **PARTIAL / STALE** | `scripts/enrich_pilot.py:599-704` (`write_review_sheet`) | Emits `data/enrichments/pilot/REVIEW_SHEET.md`; on-disk copy lists only 3 of 20 records |

**Critical Human-Approval Verdict:** **NOT ENFORCED** in enrichment artifacts/runner. `scripts/enrich_pilot.py:454` writes `"validation_status": "approved"` solely from automated `validation["ok"]` without any human step, and `{slug}.json` lacks a `human_approval` schema field. (Mitigating factor: no merge/publish script currently reads `data/enrichments/` into `data/incidents.js` or `dist/`.)

---

## 2. Task 1 — Quality Filter Location & Architecture

1. **`scripts/quality_filter.py` is absent.** Searching `scripts/` and the full repository confirms no `quality_filter.py` exists. Only comments at `scripts/enrich_pilot.py:12` and `scripts/enrich_pilot.py:973` reference it.
2. **Equivalent filtering lives in two places:**
   - **Pre-enrichment candidate selection (`scripts/enrich_pilot.py`):** Hardcoded to the 20 slugs in `PILOT_SLUGS` (`scripts/enrich_pilot.py:55-80`), narrowed only by `--limit`, `--slug`, `--only-bucket` (`scripts/enrich_pilot.py:744-760`), shard index resolution (`resolve_pilot_records`, L165-221), and `.checkpoint.json` state (`L820-847`). The `--min-tier` flag (`L937-938`) is non-functional.
   - **Post-enrichment quality gate (`scripts/quality_gate.py`):** `evaluate_enrichment(parsed, record, evidence_audit, provenance, validation=None)` (`L123-298`) is imported at `scripts/enrich_pilot.py:124` and called per live LLM call at `scripts/enrich_pilot.py:424-425`. All 50 assertions in `tests/test_quality_gate.py` pass when run standalone (`python3 tests/test_quality_gate.py` → `50 passed, 0 failed`), though against synthetic fixtures.

---

## 3. Task 2 — Candidate Eligibility, Quarantine, and Rejection Definitions

### 3.1 Pre-enrichment eligibility (`scripts/enrich_pilot.py`, `scripts/quality_score.py`)
- Intended design: filter records by Layer-2 tier (`A >= 0.8`, `B >= 0.5`, `C >= 0.2`, `D < 0.2` in `scripts/quality_score.py:345-352`; `data/quality/index.json` distribution: `A=130, B=4429, C=16371, D=0`).
- Actual behavior: **no tier check exists**. Any slug in `PILOT_SLUGS` that resolves cleanly in `dist/data/shards/index.json` and is not checkpointed as `"processed"` or `"skipped:*"` (`scripts/enrich_pilot.py:828-847`) is eligible to run. `"validation_rejected"` and `"failed:*"` slugs automatically re-run.

### 3.2 Post-enrichment decisions (`scripts/quality_gate.py:31-32, 143-214`)
Decisions are **severity-driven, never score-driven** (`DECISIONS = ("APPROVED_FOR_HUMAN_REVIEW", "QUARANTINED", "REJECTED")` at `L32`). Inputs mapped into `raw_findings`:
- G1 `evidence_audit["findings"]`: keeps `ef.get("severity_hint", "minor")` (`L147-153`).
- G2 `provenance["fields"]`: `trust_level == 0` → `severity="critical"`, `code="no_provenance"` (`L159-164`); `trust_level <= 1` → `severity="major"`, `code="unsupported_claim"` (`L166-172`).
- PV-2 `validation["errors"]`: each entry → `severity="critical"`, `code="validation_error"` (`L175-182`).

After `_deduplicate_findings()` (`L35-68`, groups by `code` and retains most severe):
- **`REJECTED`** (`L191-195`): `_has_critical_finding(findings)` is `True` (at least one `critical` finding or non-empty `validation["errors"]`).
- **`QUARANTINED`** (`L196-200`): no `critical` finding, and `_has_major_finding(findings)` is `True` (at least one `major` finding).
- **`APPROVED_FOR_HUMAN_REVIEW`** (`L201-214`): neither `critical` nor `major` findings (only `minor` findings or empty `findings`).
- **Advisory scores** (`L216-284`: `factual_confidence`, `provenance_quality`, `evidence_support`, `overall`) cannot upgrade or downgrade `decision`.

---

## 4. Task 3 — Quarantine vs. Rejection Distinction & Correctness

1. **Inside `scripts/quality_gate.py`:** `QUARANTINED` (major-only) and `REJECTED` (critical or validation error) are distinct in `decision` and `decision_reason` (`L191-200`).
2. **Inside `scripts/enrich_pilot.py`:** Distinction is **collapsed** at `L506-517`:
   - `QUARANTINED` sets `entry["outcome"] = "validation_rejected"` (`L507`), `checkpoint[slug] = "validation_rejected"` (`L508`), logs `REJ` (`L509`), and returns `"validation_rejected"` (`L510`).
   - `REJECTED` sets the exact same `entry["outcome"] = "validation_rejected"` (`L513`), `checkpoint[slug] = "validation_rejected"` (`L514`), logs `REJ` (`L515`), and returns `"validation_rejected"` (`L516`).
   - Both write `{slug}.json` to `PILOT_DIR` before the decision check (`L475-476`), both cause `exit_code = 1` (`L856-860`), and both get re-queued identically on the next run instead of holding quarantined items for human triage.
3. **Validator-flag blind spot (`scripts/quality_gate.py:175-182`):** `quality_gate` checks `validation.get("errors")` only—ignoring `validation["flags"]` and `validation["ok"] is False`. Under `pv-1` (default), `perturbation_missed`, `coordinates_invented`, `invented_date`, and `no_evidence` are emitted only in `flags` (`scripts/llm/prompts.py:249-293`), and under `pv-2`, `*_unavailable` blocking flags (`prompts.py:428-436`) also live in `flags`.

---

## 5. Task 4 — Human-Review Artifact (`REVIEW_SHEET.md`) Verification

`write_review_sheet()` (`scripts/enrich_pilot.py:599-704`) generates `data/enrichments/pilot/REVIEW_SHEET.md` with per-record headers, metadata table, proposed description, `suggested_fields` table (value, confidence, evidence), sources, conflicts, uncertainty notes, and validator/gate summaries. However:
- **Partial & stale listing:** `write_review_sheet()` iterates only `results` from the current invocation (`L615`). The on-disk `data/enrichments/pilot/REVIEW_SHEET.md` (from a Dec 23 `--dry-run --limit 3` run) lists only **3 of 20** pilot records (`titanic`, `wilhelm-gustloff`, `royal-oak`), missing 17 completed pilot records. Early-exit runs produce an empty header-only `REVIEW_SHEET.md` (observed in `data/enrichments/phase2k/scratch_k7/REVIEW_SHEET.md`).
- **Lost metadata on checkpoint skips:** Skipped entries (`L828-836`) omit `validation` and `quality_gate`, causing `royal-oak` in `data/enrichments/pilot/REVIEW_SHEET.md:61` to render `Validator: ok=None · flags=None · errors=None`.
- **Unfiltered listing:** `dry_run_previewed`, `failed:*`, `QUARANTINED`, and `REJECTED` records all receive `| Approval | PENDING_REVIEW (approve / reject: __________) |` (`L627`), and there is no `--rebuild-review-sheet` flag to regenerate across all `{slug}.json` files.

---

## 6. Task 5 (CRITICAL) — Human-Approval Enforcement Verification

**Status: NOT ENFORCED at the enrichment artifact/runner layer.**

Exact code citations:
- **Failure to enforce (`scripts/enrich_pilot.py:454`):**
  ```python
  "validation_status": "approved" if validation["ok"] else "flagged",
  ```
  Automated validation pass (`validation["ok"] == True`) writes `"validation_status": "approved"` directly into `{slug}.json` (observed in `data/enrichments/pilot/royal-oak.json:53`), contradicting `docs/wreckship-improvement/specs/PILOT_DESIGN_20_RECORDS.md:47` (`"pending_review"`) and `DATA_QUALITY_AND_FREELLMAPI_SPEC.md:62-72` (where `"approved"` is the human-approved editorial state). Moreover, `L454` ignores `quality_result["decision"]`, so a `QUARANTINED` or `REJECTED` record with `validation["ok"] == True` is still stamped `"validation_status": "approved"`.
- **No `human_approval` schema field (`scripts/enrich_pilot.py:428-473`):** `out_doc` contains no `human_approval`, `approval_status`, `approved_by`, or `approved_at` field.
- **Unenforced Markdown placeholder (`scripts/enrich_pilot.py:610-611, 627`):** `REVIEW_SHEET.md` prints `No auto-merge into data/incidents.js` and `| Approval | PENDING_REVIEW (approve / reject: __________) |`, but zero code anywhere in `scripts/` or `functions/` parses or checks this field.
- **Terminal checkpoint without human sign-off (`scripts/enrich_pilot.py:499-505`):** `APPROVED_FOR_HUMAN_REVIEW` sets `checkpoint[slug] = "processed"` (terminal skip).
- **Partial safeguards present:** `scripts/quality_gate.py:32,202` names the automated pass `APPROVED_FOR_HUMAN_REVIEW` (never `"APPROVED"`), and repo-wide grep confirms no script (`build.mjs`, `generate_wreck_pages.py`, `ingest_incidents.py`, `functions/wreck/[slug].js`) currently reads `data/enrichments/` to merge or publish enrichments.

---

## 7. Defect Register

| Defect ID | Severity | Location (`file:line`) | Evidence & Impact |
|---|---|---|---|
| **K14-QF-01** | **High** | `scripts/quality_filter.py` (absent); `scripts/enrich_pilot.py:12,727,937-938,972-976,988` | `quality_filter.py` does not exist. Passing `--min-tier` crashes `main()` at `L976` with `NameError: name 'log' is not defined`. `min_tier` (`L727`) and `WRECKSHIP_MIN_TIER` (`L975`) are never read; `data/quality/*.json` is never consulted. |
| **K14-QF-02** | **Critical** | `scripts/enrich_pilot.py:454,428-473,499-505,627` | Automated `validation["ok"]` sets `"validation_status": "approved"` (`L454`, seen in `royal-oak.json:53`) without any human step and regardless of `quality_gate.decision`. `out_doc` has no `human_approval` field; `REVIEW_SHEET.md` approval row (`L627`) is decorative Markdown with no enforcement reader. |
| **K14-QF-03** | **High** | `scripts/enrich_pilot.py:506-517,475-476,856-860` | `QUARANTINED` and `REJECTED` are collapsed into identical downstream behavior: both set `outcome="validation_rejected"`, `checkpoint[slug]="validation_rejected"`, log `REJ`, write `{slug}.json`, and return exit code 1. |
| **K14-QF-04** | **High** | `scripts/quality_gate.py:175-182` vs. `scripts/llm/prompts.py:249-293,428-436` | `quality_gate.py` only inspects `validation.get("errors")` and ignores `validation["flags"]` / `validation["ok"] is False`. Failed `pv-1` runs (`perturbation_missed`, `coordinates_invented`, `invented_date`, `no_evidence`) and `pv-2` `*_unavailable` flags do not trigger `REJECTED` in `quality_gate`. |
| **K14-QF-05** | **Medium** | `scripts/enrich_pilot.py:400-525,564-567,681-686,875,891-896` | `process_slug()` never writes `quality_gate`, `evidence_audit_summary`, or `provenance_summary` onto `entry` in `results`, so `pilot_summary.json["decisions_by_type"]` always reports `"unknown"` and `REVIEW_SHEET.md` L681-686 prints `None`. `L875` calls undefined `_counts_line(results)`, raising `NameError` at the end of `run_pilot()`. |
| **K14-QF-06** | **Medium** | `scripts/quality_gate.py:35-68,81-120,166-172,248-256`; `scripts/llm/evidence.py:664`; `scripts/enrich_pilot.py:421`; `scripts/llm/provenance.py:124,186-193` | (a) `quality_gate.py:248` reads `evidence_audit.get("classification")` (str), whereas `evidence.py:664` returns `"evidence_classification"` (dict), so `classification_map` never matches live data. (b) `_deduplicate_findings` groups only by `code`, dropping multi-field `no_provenance`/`unsupported_claim` findings while failing to dedup distinct codes from one evidence string. (c) `_classify_severity` (`L81-120`) is dead code. (d) `enrich_pilot.py:421` omits `sources_consulted`, and `quality_gate.py:166-172` turns all offline catalogue-anchored claims (`trust_level == 1`) into `major` → `QUARANTINED`. |
| **K14-QF-07** | **Medium** | `scripts/enrich_pilot.py:615-703,828-836`; `data/enrichments/pilot/REVIEW_SHEET.md` | `write_review_sheet()` only renders current-run `results` (on-disk `REVIEW_SHEET.md` shows 3/20 records), loses validator/gate fields on checkpoint-skipped entries (`royal-oak` shows `ok=None`), mixes `REJECTED`/`dry_run_previewed`/`failed` entries into `PENDING_REVIEW` rows, and lacks `--rebuild-review-sheet`. |
