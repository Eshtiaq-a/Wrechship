# Phase 2K Acceptance Audit — Closure Report (K1, Workstream A)

**Auditor:** K1 — Pilot Acceptance Auditor
**Scope:** Workstream A — verify accepted Phase 2K pilot outputs and their integrity
**Repo:** `/Users/eshtiaqahmad/ship wrech ` (read-only on `data/`; exactly one new file created: this report)
**Budget:** $0 — no LLM calls, no network fetches. All checks are file reads + local computation.
**HEAD at audit time:** `a3d075c1` (branch `phase2/phase2k-production-reliability`)

---

## 1. Actual Output Counts (directive claimed "17 previously accepted enrichment outputs")

| Set | Location | Count | Status |
|---|---|---:|---|
| Live LLM pilot record outputs | `data/enrichments/pilot/*.json` (per-slug) | **20** | Git-tracked in HEAD; working tree clean vs HEAD |
| — `validation_status: approved` | same files | 18 | |
| — `validation_status: flagged` (`perturbation_missed`) | `titanic.json`, `wilhelm-gustloff.json` | 2 | Canary records; checkpoint correctly holds `validation_rejected` for both |
| 100-record dry-run preview results | `data/enrichments/phase2k/100/pilot_results.json` | **100** | Untracked (`?? data/enrichments/phase2k/`) |
| Dry-run review-sheet entries | `data/enrichments/phase2k/100/REVIEW_SHEET.md` | 100 sections | Untracked |
| Rejected / quarantined records | `phase2k/100/rejected_records.json`, `quarantined_records.json` | 0 / 0 (both `[]`) | Untracked |
| Provenance report / evidence audit | `phase2k/100/provenance_report.json`, `evidence_audit.json` | 0 / 0 (both `[]`) | Untracked |
| `phase2k/500/`, `phase2k/1000/` | empty dirs | 0 | Untracked, pre-created for later scale-up |
| Legacy pilot run artifacts | `data/enrichments/pilot/` (REVIEW_SHEET, results, summary, log, usage_log.jsonl, checkpoint) | — | Tracked except checkpoint (gitignored: `.gitignore:49`) |

**"17" vs actual: DISCREPANCY (count only).** No document found that enumerates 17 accepted outputs. The only near-matching figure is `PHASE2K_QUALITY_FILTER_K14.md:68` ("missing 17 completed pilot records" = 20 total − 3 listed in a stale Dec-23 sheet). Actual accepted per-slug enrichment outputs on disk are **20** (18 approved + 2 flagged canaries), and the 100-record dry-run adds 100 previewed entries (previews, not enrichment outputs). **Accepted enrichment outputs: 20, not 17.**

---

## 2. Consistency Table — `phase2k/100` (dry-run pilot)

| Check | Expected | Observed | Verdict |
|---|---|---|---|
| results count == summary `counts.dry_run_previewed` | 100 | 100 / 100 | ✅ |
| Sum of outcome types == 100 | rejected + quarantined + previewed = 100 | 0 + 0 + 100 = 100 | ✅ (matches FINAL_REPORT L29 claim) |
| `decisions_by_type` | consistent with dry-run semantics | `{"unknown": 100}` — expected for dry-run preview (no gate decision executed) | ✅ |
| `llm_attempts` / tokens vs `--dry-run` mode | 0 / 0 | 0 / `{"prompt":0,"completion":0,"total":0}` | ✅ ($0 verified) |
| `llm_attempted` per result | `false` × 100 | `false` on all 100 | ✅ |
| `prompt_version` uniformity | pv-2 | pv-2 on all 100 | ✅ |
| `record_content_hash` present, non-empty, unique per slug | 100 | 100, no duplicate slugs, no missing hashes | ✅ |
| All 20 pilot record files' `record_content_hash` match the same slugs in the 100-run results | equal | 20/20 match, 0 mismatches | ✅ |
| REVIEW_SHEET ↔ results 1:1 | 100 == 100, same slugs | 100 sections, identical slug set, no dupes, no extras | ✅ |
| Sheet fields vs results (hash / prompt chars / outcome) | all equal | 0 mismatches across **all 100** sections (full sweep, not just spot-check) | ✅ |
| Sheet approval state | PENDING | 100 × `PENDING_REVIEW (approve / reject: __________)`; 0 APPROVED/REJECTED marks | ✅ |
| `rejected_records.json` / `quarantined_records.json` reason preservation | non-empty entries carry reasons | Both `[]` (3 bytes). No entries to inspect — vacuously consistent with 0 rejected / 0 quarantined in summary; no empty or fabricated entries | ✅ (vacuous) |
| `provenance_report.json` / `evidence_audit.json` slug coverage | cover results' slug set | Both `[]`. Dry-run executed no LLM call, so no provenance/evidence rows exist to generate; coverage is therefore "0 of 100" rather than "100 of 100". Acceptable only under the dry-run interpretation (see D2/D3) | ⚠️ |
| execution.log vs pilot_execution.log | same run, different artifact | Identical modulo timestamps; `pilot_execution.log` = `execution.log` + summary line `{"counts": {"dry_run_previewed": 100}, "decisions_by_type": {"unknown": 100}}` + "run finished" line | ✅ |
| SUMMARY line in logs vs pilot_summary.json | equal | `{"dry_run_previewed": 100}` in both | ✅ |
| Generated timestamps consistent | summary/log/sheet within one run | all `2026-12-24T17:15:10` (log start 17:15:10.246, sheet 17:15:10.280) | ✅ |

## 3. Verified Field Invariants

- **Results entries (100/100):** `outcome` ∈ {`dry_run_previewed`}; every outcome is consistent with the quality-gate decision channel (K14-QF-03 separation): no processed/quarantined/rejected outcomes appear in results; rejections and quarantines are carried exclusively by `rejected_records.json` / `quarantined_records.json` (both empty ⇒ consistent).
- **Invariants NOT present on results entries (by design for dry-run):** `validation_status="pending_human_review"`, `human_approval_required=true`, `auto_approved=false` appear on **0 of 100** results entries. See D1.
- **Pilot record files (20/20):** all carry `validation_status` (`approved` ×18, `flagged` ×2), `fact_check`, `confidence`, `sources_consulted`, `insufficient_evidence_fields`, `prompt_version: pv-1`, `generated_at` within 2026-12-20T06:42–06:51 UTC.
- **Fabricated-citation check (all 20 files, not just 3):** for every record, the set of URLs appearing anywhere in the document body (description, evidence, uncertainty notes, conflicts) is a subset of URLs in its `sources_consulted`. **0 fabricated citations.** Spot-check samples: `cyclops.json` (absence-statement source, no URLs in body), `empress-of-ireland.json` (2 Wikipedia URLs in sources, both present, none extra), `dorsetshire.json` ("None provided", no URLs in body).
- **Reason preservation (canaries):** `titanic.json` — `flag: perturbation_missed`, `fact_check.verdict: "conflict"` (vessel_type ferry vs "luxury liner"), explicit reasoning text; checkpoint → `validation_rejected`. `wilhelm-gustloff.json` — `flag: perturbation_missed`, `fact_check.verdict: "insufficient"`; checkpoint → `validation_rejected`. Both rejections carry real, documented reasons; none are empty or fabricated.
- **`usage_log.jsonl`:** 22 call entries, 20 unique slugs, 122,851 total tokens, all `usage_estimated: false`. Consistent with 18 live-processed slugs' `generated_at` (06:42–06:51).
- **Checkpoint:** `.checkpoint.json` = 18 × `processed` + 2 × `validation_rejected`; `.gitignore:49` excludes it (`data/enrichments/pilot/.checkpoint.json*`). Stale checkpoint files (`Dec 20 12:03/12:38`) preserved as `.stale-*` siblings.

## 4. Git / Working-Tree State (step 8)

- `git log --oneline -3`: `a3d075c1` (HEAD, `origin/main`) → `60018695` → `4fc4d46f`.
- `git status --porcelain data/enrichments/` → **only** `?? data/enrichments/phase2k/`. No tracked enrichment file shows as modified.
- All 25 tracked files under `data/enrichments/pilot/` (20 records + 5 artifacts) are clean vs HEAD — i.e., accepted outputs have not been modified after commit.
- ⚠️ Refinement of the directive's premise: the **100-record dry-run outputs under `data/enrichments/phase2k/` ARE untracked** (as expected), but the **20 pilot record outputs under `data/enrichments/pilot/` are tracked and committed in HEAD**, not untracked working-tree artifacts. The "untracked" characterization applies only to `phase2k/100/`, `phase2k/500/`, `phase2k/1000/`.
- `data/incidents.js` is clean vs HEAD (last touch `e1cd6760`); not modified by this audit; no auto-merge of any accepted output into it is detectable (FINAL_REPORT L20-29 asserts dry-run only).
- `data/enrichments/pilot/` **mtime = Dec 24 23:00:03** (21:03 record-file mtime = 2:43 regeneration; 23:00 = regeneration of REVIEW_SHEET/results/summary after a later 3-record dry-run, matching the last `===== run started 2026-12-23T10:11:17 =====` block in `pilot_execution.log` and the regenerated `pilot_summary.json` `generated_at: 2026-12-23T10:11:17.807557`).
- **mtime anomaly:** `data/enrichments/phase2k/` dir mtime = Dec 24 23:43:30, ~43 min after the `phase2k/100/` artifacts (23:15). This is explained by creation of the empty `phase2k/500/` and `phase2k/1000/` dirs (23:43); no artifact content was modified afterward. No accepted output was modified after its artifact mtime.

## 5. Discrepancies Found

| ID | Severity | Description | Reference |
|---|---|---|---|
| D1 | **Noteworthy** | `FINAL_REPORT` L81 (K7-PL-07 "Copy quality_gate onto results entries") claims results entries carry `quality_gate`/`validation_status: pending_human_review` / `human_approval_required=true` / `auto_approved=false` (K14-QF-02). The accepted `phase2k/100/pilot_results.json` contains **none** of these fields on any of its 100 entries (verified: 0 occurrences). The K14-QF-02 invariants are therefore not observable in the accepted dry-run outputs; they are verifiable only via the pipeline code path (`scripts/enrich_pilot.py` + `scripts/quality_gate.py`) and the integration tests, not in this artifact. No gate was bypassed (dry-run legitimately short-circuits before gate evaluation), but the claim's artifact-level verifiability for the 100-run does not hold. | `pilot_results.json` (all 100 entries); `FINAL_REPORT.md` L81-82 |
| D2 | Minor | `provenance_report.json` and `evidence_audit.json` are `[]` — they do not cover the 100-result slug set (they cover 0). Defensible under dry-run semantics (no LLM call ⇒ no evidence/provenance rows), and FINAL_REPORT L29 records the gates as "all run" (executed with 0 findings), but an empty report is a weaker integrity artifact than a 100-slug report with `not_applicable: dry_run` rows. | `phase2k/100/provenance_report.json`, `evidence_audit.json` (3 bytes each) |
| D3 | Minor | The 20 record files in `data/enrichments/pilot/` are **tracked in HEAD** while the 100-run outputs are untracked. Consequence: the 21:03 regeneration of record files (mtimes Dec 24 21:03:29) predates the Dec 24 dry-run (17:15 UTC ≈ 23:15 local), and `pilot_summary.json` in that dir was regenerated at 23:00 local for a 3-record dry-run whose `pilot_results.json` now carries only 3 entries — a stale/partial sheet state that K14.md L68 already flagged. The Dec-20 `generated_at` timestamps inside the 20 record files are internally consistent with the Dec-20 usage log, so content provenance is intact; the mtime ≠ content-timestamp gap is expected for a regeneration and is documented here for the closure record. | `pilot/pilot_results.json` (3 entries) vs `pilot/REVIEW_SHEET.md` (100-row Dec-23 sheet in the 100 dir only — the pilot-dir sheet is 3-row); `PHASE2K_QUALITY_FILTER_K14.md:68` |
| D4 | Informational | Directive's "17 previously accepted enrichment outputs" does not match disk: actual = **20** accepted per-slug outputs (18 approved + 2 flagged canaries) + 100 dry-run previews. No document enumerates exactly 17 accepted outputs. | §1 above |

No discrepancies affecting data integrity were found: counts are internally consistent, the 1:1 sheet/results correspondence holds for all 100, hashes match across sets, no fabricated citations, canary rejections carry real reasons, and no committed output was modified after commit.

## 6. Verdict

**ACCEPTANCE VERIFIED — with 4 documented discrepancies (D1 noteworthy, D2–D4 minor/informational), none blocking.**

- The 100-record dry-run pilot (`data/enrichments/phase2k/100/`) is internally consistent end-to-end: 0 rejected + 0 quarantined + 100 dry_run_previewed = 100; $0 LLM spend confirmed; all 8 required artifacts present; review sheet in 1:1 correspondence with results.
- The 20 accepted live-enrichment outputs (`data/enrichments/pilot/*.json`) pass the fabricated-citation spot check and the K14-QF-03 separation check (2 flagged canaries correctly rejected in checkpoint; 18 approved).
- Blocking follow-up recommended: **(a)** add the K14-QF-02 field invariants (`validation_status`/`human_approval_required`/`auto_approved`) to results entries in live (non-dry-run) outputs or document why the dry-run artifact omits them (D1); **(b)** correct the "17" acceptance count to 20 in downstream directives (D4).

---
*Audit performed 2026-12-25 (UTC). Read-only on `data/`. No commits made. No `data/incidents.js` modifications.*
