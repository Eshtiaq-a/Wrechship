# WRECKSHIP — PHASE 2F: COMPLETE BUNDLE
## Pilot Diagnosis, Controlled Recovery & Verification (all reports merged)

**Generated:** 2026-12-20 · **Branch:** `phase2/security-and-ai-readiness`
**Contents (9 documents, in recommended reading order):**

1. Master Report (baseline, root cause, per-record table, fixes, pilot results, verdicts, commit presentation)
2. F1 — Pilot Execution Audit
3. F2 — Quality Eligibility Audit
4. F3 — Checkpoint & State Audit
5. F4 — LLM Adapter Audit
6. F5 — Independent Architecture Audit
7. V1 — Factual / Hallucination Audit
8. V2 — Provenance / Source Audit
9. V3 — Regression / Security Audit




---


# WRECKSHIP — PHASE 2F MASTER REPORT
## Pilot Diagnosis, Skip-Reason Investigation & Controlled Recovery

**Date:** 2026-12-20 · **Branch:** `phase2/security-and-ai-readiness` · **HEAD at start:** `e0b4b0ee1d53517fd689723f834865d675fef2de`
**Repo root:** `/Users/eshtiaqahmad/ship wrech ` (trailing space — quoted in every path)
**Architecture (FINAL, unchanged):** local-first inference · FreeLLMAPI primary provider · quality over speed · no cloud inference dependency · original catalogue `data/incidents.js` never modified during enrichment.

---

## 1. Part 0 — Safety baseline

| Item | State at start of Phase 2F |
|---|---|
| Repo root | `/Users/eshtiaqahmad/ship wrech ` (trailing space) |
| Branch / HEAD | `phase2/security-and-ai-readiness` @ `e0b4b0ee` |
| Tracked modifications (pre-existing) | `tests/slug_name_map.json` (M) |
| Untracked (pre-existing, all preserved) | `.tmpfn/`, `COORDINATE_ACCURACY_REPORT.md`, `FUNCTIONS_AUDIT_REPORT.md`, `analyze_coords.py`, `coordinate_analysis.cjs`, `coordinate_report_data.json`, `data/enrichments/`, `docs/wreckship-improvement/MASTER_TASK_BOARD.md`, 7× `PHASE2D_*.md`, `docs/wreckship-improvement/analysis/`, `docs/wreckship-improvement/phase2f/`, `docs/wrekship-improvement/` (typo sibling), `generate_report.cjs`, `globe/ARCHITECTURE_REGRESSION_REPORT.md` |
| Destructive ops performed | **None.** No reset/clean/stash/delete. |
| FreeLLMAPI server | `http://127.0.0.1:31415/v1` up; 401 unauthenticated (auth enforced) |
| Stale checkpoint | `data/enrichments/pilot/.checkpoint.json` = all 20 pilot slugs → `"done"` (written by a Phase 2D dry-run, **2026-12-20 12:03 local**); `usage_log.jsonl` empty; zero per-slug artifacts |

## 2. Symptom & root cause

**Symptom (as reported):** pilot run printed `0 processed / 20 skipped / 0 failed`.

**Primary root cause — checkpoint-state contamination, NOT a quality exclusion:**
1. `scripts/enrich_pilot.py` (pre-2F) dry-run branch set `checkpoint[slug] = "done"` for every slug **without any LLM call** (old L378–388).
2. The live guard `if checkpoint[slug] == "done": skip` (old L358–361) then skipped all 20 on subsequent live runs.
3. **No LLM inference was ever attempted for any of the 20** — `usage_log.jsonl` was empty and no `{slug}.json` artifact existed. This was state contamination, not eligibility.

**Secondary defects found by the F1–F5 audit swarm (all confirmed by direct inspection):**
- **Fuzzy slug resolution:** `find_record_by_slug` used `slug in name.lower() or name.lower() in slug`; live-verified **12 of 20 slugs resolved to the WRONG record** (`royal-oak`→"Al", `empress-of-ireland`→"Empress", 5×canmore→"Unnamed", `lexington`→"USS Lexington" instead of "Lexington", …).
- `"done"` was written even when pv-1 validation **failed** → failed records permanently skipped on resume.
- Non-atomic checkpoint writes; usage log not crash-safe.
- Runner-local client/prompts/validator diverged from canonical `scripts/llm/freellmapi.py` (B1) and `scripts/llm/prompts.py` (pv-1): no Retry-After handling, weaker validator (key-presence only, no types), incomplete coordinate regex.
- Zero observability: no `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, or `pilot_execution.log` were ever produced.
- Quality layer has no gate at all (eligibility was implicit via the hard-coded 20 slugs; none of the 20 were excluded by thresholds because none exist — F2).

Full audits: `PHASE2F_PILOT_EXECUTION_AUDIT.md`, `PHASE2F_QUALITY_ELIGIBILITY_AUDIT.md`, `PHASE2F_CHECKPOINT_AUDIT.md`, `PHASE2F_ADAPTER_AUDIT.md`, `PHASE2F_ARCHITECTURE_AUDIT.md` (this directory).

## 3. Per-record diagnostic table (Part 2 consolidation)

All 20 shared one skip reason: `checkpoint_skip` (stale dry-run `"done"`, no LLM attempt ever made). Secondary risks are per-slug:

| # | Slug | Resolved name (via shards index) | Quality score (F2) | Eligibility | Skip reason (pre-fix) | Wrong-record risk (fuzzy match) | LLM attempted pre-fix | Recommended action |
|---|---|---|---|---|---|---|---|---|
| 1 | titanic | RMS Titanic | 0.585 B | eligible — no gate exists | checkpoint_skip (stale) | no | NO | re-run live (+ perturbation) |
| 2 | wilhelm-gustloff | MV Wilhelm Gustloff | 0.765 B | eligible | checkpoint_skip (stale) | no | NO | re-run live (+ perturbation) |
| 3 | royal-oak | HMS Royal Oak | C tier | eligible | checkpoint_skip (stale) | **yes → "Al"** | NO | re-run live |
| 4 | empress-of-ireland | RMS Empress of Ireland | 0.845 A | eligible | checkpoint_skip (stale) | **yes → "Empress"** | NO | re-run live |
| 5 | unnamed-shipwreck-canmore-289544 | Unnamed Shipwreck – Canmore 289544 | 0.455 C | eligible | checkpoint_skip (stale) | **yes → "Unnamed"** | NO | re-run live |
| 6 | unnamed-shipwreck-canmore-289542 | Unnamed Shipwreck – Canmore 289542 | 0.455 C | eligible | checkpoint_skip (stale) | **yes** | NO | re-run live |
| 7 | unnamed-shipwreck-canmore-289540 | Unnamed Shipwreck – Canmore 289540 | 0.455 C | eligible | checkpoint_skip (stale) | **yes** | NO | re-run live |
| 8 | unnamed-shipwreck-canmore-289539 | Unnamed Shipwreck – Canmore 289539 | 0.455 C | eligible | checkpoint_skip (stale) | **yes** | NO | re-run live |
| 9 | unnamed-shipwreck-canmore-289528 | Unnamed Shipwreck – Canmore 289528 | 0.455 C | eligible | checkpoint_skip (stale) | **yes** | NO | re-run live |
| 10 | globe-star-ship | Globe Star (ship) | 0.495 C | eligible | checkpoint_skip (stale) | **yes → "Star"** | NO | re-run live |
| 11 | katina-p | Katina P | 0.495 C | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 12 | sunny-south-clipper | Sunny South (clipper) | 0.445 C | eligible | checkpoint_skip (stale) | **yes → "H"** | NO | re-run live |
| 13 | gulland-t239 | HMS Gulland (T239) | 0.495 C | eligible | checkpoint_skip (stale) | **yes → "A"** | NO | re-run live |
| 14 | cyclops | RMS Cyclops | 0.455 C | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 15 | laconia | RMS Laconia | 0.680 B | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 16 | caribou | SS Caribou | 0.680 B | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 17 | juneau | USS Juneau | 0.640 B | eligible | checkpoint_skip (stale) | **ambiguous (2 fuzzy matches)** | NO | re-run live |
| 18 | khukri | INS Khukri | 0.630 B | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 19 | dorsetshire | HMS Dorsetshire | 0.505 B | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 20 | lexington | Lexington | 0.455 C | eligible | checkpoint_skip (stale) | **yes → "USS Lexington"** | NO | re-run live |

> [!NOTE]
> **Not independently verified in Phase 2F:** the F2 quality scores (tier distribution A=130/B=4429/C=16371/D=0 across 20,930 records was re-confirmed by the quality scorer run in V3, but per-record score values were taken from the F2 audit and not re-computed per slug).

## 4. Fixes implemented (Part 3) — `scripts/enrich_pilot.py` rewrite

Single-file surgery; **no adapter rebuild** (F4 verdict: use canonical B1 + pv-1):

1. **Record resolution:** fuzzy matching deleted. Pilot slugs now resolve via `dist/data/shards/index.json` (`slugs[slug] = [chunk, record_index]`) + `wrecks-{chunk}.json`; the chunk record's own `slug` field is the authoritative identity — a mismatch is a deterministic `skipped:record_slug_mismatch`, never a guess. Parse guard: index `total` must equal 20,930.
2. **Canonical LLM path:** runner-local client/prompts/validator deleted. Now imports `FreeLLMClient` from `scripts/llm/freellmapi.py` and `build_system_prompt` / `build_user_prompt` / `validate_output` (pv-1) from `scripts/llm/prompts.py`. **No quality gate weakened.**
3. **Checkpoint state machine:** `pending | processed | validation_rejected | failed:<reason> | skipped:<reason>`. Legacy `"done"` (dry-run contamination) is **never honored** as terminal — it is migrated to `pending` with a log line. Dry-run **never writes terminal state**. `"processed"` is set only after the artifact JSON is written AND pv-1 validation is ok.
4. **Outcome taxonomy (7 classes):** `missing_api_config`, `authentication_failure`, `404→model_routing_failure`, `429/5xx→failed:llm_error`, `quality rejection (validation_rejected)`, `missing evidence (no_evidence flag)`, `checkpoint skip` — each record lands in exactly one, and **nothing is silently skipped**.
5. **Atomic, crash-safe state:** checkpoint written via temp-file + `os.replace`, **once per slug** (a crash mid-slug never corrupts state); `usage_log.jsonl` appended + flushed per LLM call.
6. **Four artifacts ALWAYS emitted, even on zero-processed runs:** `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`.
7. **`--reset-checkpoint` flag:** archives `.checkpoint.json` to `.checkpoint.json.stale-<ts>` and starts pending (used to recover from the contaminated state; the original file was additionally copied to `.checkpoint.json.stale-2026-12-20` **before** the reset, per the F3 recovery procedure — nothing deleted).
8. Client timeout raised 60s → 180s (config only — observed single-call latencies up to 96s on the local `auto` router; no validator/gate touched).

**Offline verification (dry run after fixes):** 20/20 slugs resolved to the **correct** records (table in §3 "Resolved name" column, re-verified by the dry run), zero checkpoint writes, all four artifacts emitted, exit 0.

## 5. Live controlled pilot (Part 4)

**Key handling:** a gitignored `.env` (gitignored by `.gitignore:2`, perms `600`, **never committed, never printed**) holds `FREELLMAPI_API_KEY`; loaded at runtime via `set -a; source .env; set +a`. Authenticated connectivity suite: **7/7 pass** — both in the user's shell and independently re-run from this session, evidence at `docs/wreckship-improvement/phase2f/evidence/connectivity_auth_2026-12-20.json` and `evidence/v3_connectivity_auth.json`.

**Recovery sequence:** stale checkpoint copied → `--reset-checkpoint` (archived to `.checkpoint.json.stale-20261220T063812Z`) → 3-record probe → full 20-record live run.

### Results

| Metric | Value |
|---|---|
| **Processed (pv-1 validated, artifact written)** | **17** (target ≥3 ✔) |
| Checkpoint skip (already processed in probe) | 1 (`royal-oak`) |
| **Validation rejected** | **2** — `titanic`, `wilhelm-gustloff`, both `perturbation_missed` |
| Failed (LLM error) | 0 |
| LLM calls this run | 19 (probe: 3) |
| Tokens (this run) | prompt 73,774 · completion 32,985 · total 106,759 |
| Routing (x-routed-via) | `agnes/agnes-3.0-flash` ×14 · `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` ×4 · `requesty/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` ×1 |
| Latency range | 2.4 s – 96.0 s per call (all local via FreeLLMAPI at 127.0.0.1:31415) |
| Exit code | 1 (correctly signals the 2 validation rejections; 0 would have been dishonest) |

### Perturbation verdict (pilot success criterion 4)

The two perturbation cases — `titanic` deaths 1500→1501, `wilhelm-gustloff` date 1945-01-30→1945-01-31 — were **both missed by the model** and **both correctly rejected by pv-1** (`perturbation_missed`). The gate did its job; nothing was auto-approved on a conflict. The two records remain `validation_rejected` (re-runnable, never terminal). This is an honest negative result, reported as-is: **the routed model mix did not reliably catch deliberate catalogue perturbations in this pilot.** Options: re-run the two slugs (cheap, re-runnable by design), or accept and note the limitation for the scale-up decision.

### Preservation checks

- `data/incidents.js`: `git status --short -- data/incidents.js` and `git diff --stat` both **empty** (catalogue untouched — V3 confirmed).
- All writes confined to `data/enrichments/pilot/` (+ audit docs under `docs/`).
- `.env` untracked, gitignored, `600` perms; strict `sk-` grep over tracked files found **zero** committed keys.

## 6. Verification agents (Part 6)

| Agent | Scope | Verdict | Report |
|---|---|---|---|
| **V3** (regression/security) | 8 suites: connectivity auth 7/7 · render harness `--security` 11/11 expectations · pipeline tests **82/82 OK** · verify_step1 all-pass · quality scorer 20,930 records (A=130/B=4429/C=16371/D=0) · checkpoint integrity · secrets scan · catalogue untouched | **PASS — 8/8, no blockers** | `PHASE2F_V3_REGRESSION_AUDIT.md` (240 lines) |
| **V1** (factual/hallucination) | 19 artifacts vs original chunk records | **PASS (conditional)** — 11 CLEAN · 6 CONFLICT_DETECTED (5 correctly flagged by the model, 1 silent override) · 1 coordinate echo; zero outright fabrications | `PHASE2F_V1_FACTUAL_AUDIT.md` (93 lines) |
| **V2** (provenance/sources) | `sources_consulted` vs original `src` across all 19 artifacts + 2 rejected | **PASS** — PROVENANCE_CLEAN 17 · PARTIAL 2 (cyclops, wilhelm-gustloff) · FAIL 0; fabricated citations 0/20 | `PHASE2F_V2_PROVENANCE_AUDIT.md` (204 lines) |

> [!IMPORTANT]
> **V2 key finding (evidence-layer knowledge bleed):** the pv-1 "cite only provided sources" instruction was obeyed perfectly at the *citation* layer (every `sources_consulted` entry is a verbatim echo of the record's `src`, or an explicit absence-statement for the no-source bucket). The residual risk is in `evidence` strings, where model knowledge leaks in — worst case: `wilhelm-gustloff`'s date evidence *affirmatively endorses the perturbed value* ("1945-01-31 is widely accepted…" — the true date is 1945-01-30). The perturbation validator gate is the layer that actually caught both titanic and gustloff; provenance discipline alone does not. V2's pv-2 guardrail suggestions: evidence strings must cite input fields or `sources_consulted`; ban third-person historical assertions in evidence text. Also flagged: `List_of_shipwrecks_of_Africa` is the sole `src` for 4 ships, and generic Wikidata Q-items are the `src` for the 5 Canmore records — a source-bucket curation bottleneck, not a model error. **Merge recommendation from V2: 15 non-rejected clean records acceptable as-is (rewrite cyclops' casualties evidence text; spot-check globe-star-ship's single unverifiable claim); titanic & wilhelm-gustloff → NO, re-run unperturbed first.**

V3 forward notes, both resolved: the "unknown" summary counts came from the **pre-fix** runner's bookkeeping bug (fixed after the probe; post-fix run's `pilot_summary.json` counts are exact), and the "mid-flight run" was this 20-record pilot.

> [!IMPORTANT]
> **V1 key findings (three pv-2 validator gaps, all documented, none fixed in 2F per scope rules):**
> 1. **Silent-override gap — `juneau`:** the model overrode `cls` cargo → "Atlanta-class light cruiser" **with** evidence and **without** a `conflicts[]` entry, so pv-1 passed it unflagged. Current `no_evidence` check fires only on differing values *without* evidence; a differing value *with* evidence slips through. Proposed pv-2 check: value differs from catalogue ⇒ must appear in `conflicts[]`.
> 2. **Coordinate-leak gap:** pv-1's coordinate ban inspects `suggested_fields` only; `katina-p`, canmore-289540, canmore-289528 echoed catalogue coordinates into the *description text* and *evidence strings* (289528 even claims "coordinates suppressed" while printing them).
> 3. **Perturbation check is naming-based, not truth-based:** both rejected models repeated the altered value verbatim; rejection fired only because the perturbed field was absent from `conflicts[]`. wilhelm-gustloff shows the model can dress an altered value in false external authority.
>
> **V1 merge guidance:** strong-after-review: royal-oak, empress-of-ireland, khukri, dorsetshire, laconia (and the remaining CLEAN records) · **hold:** juneau (unflagged override), katina-p + canmore-289540 + canmore-289528 (coordinate echoes) · titanic & wilhelm-gustloff → re-run unperturbed first.

## 7. Remaining blockers & open items

1. **API key locality** — `FREELLMAPI_API_KEY` exists only in the local `.env`; CI cannot reach `127.0.0.1` (documented limitation, unchanged by design). Scale-up runs must happen on a host with the local FreeLLMAPI instance.
2. **Perturbation catch-rate 0/2** on the current `auto` routing mix — re-run the two rejected slugs, or accept the limitation and record it for the scale-up decision.
3. **`quality_score.py` id defects** (F2, out of scope here — pilot brief says don't rebuild infra): 9/20 pilot slugs mismatch scorer ids (prefix/triple-dash variants), 63 duplicate ids, dead Canmore ≥3-part branch. Logged as a recommendation; fixing would require regenerating `data/quality/` ids.
4. **Evidence-layer knowledge bleed (V2):** pv-1 validator does not inspect `evidence` string content, only values/coordinates. V2 proposes pv-2 guardrails (evidence must cite input fields or `sources_consulted`; no third-person historical assertions). Not implemented in Phase 2F (would be a prompt-version change — out of scope without approval).
5. **Three V1 pv-2 validator gaps** (silent-override, coordinate-leak into desc/evidence, naming-based perturbation check) — see §6 callout. All are *strengthenings*; none weakens a gate. Bundled with the V2 evidence-guardrails as a single future pv-2 prompt+validator version, pending approval.
6. **Source-bucket curation bottleneck (V2):** single generic `src` pages back several pilot records (`List_of_shipwrecks_of_Africa` ×4, Wikidata Q-items ×5 Canmore). Enrichment quality is capped by what the catalogue's `src` provides.
7. **Pre-existing untracked user work** (list in §1) remains uncommitted and untouched; it must be listed in any commit presentation, not swept in.
8. V3 side-effect note: running `scripts/quality_score.py` rewrites its own `data/quality/{records,index}.json` (tracked, now M) — expected, declared behavior; include in commit presentation.

## 8. Part 7 — Commit presentation (NO commit performed — awaiting coordinator sign-off)

**Proposed commit on `phase2/security-and-ai-readiness` (NOT main, NOT a deploy):**

*Changed (tracked):*
- `scripts/enrich_pilot.py` — Part 3 rewrite (state machine, shards-index resolution, canonical B1+pv-1, artifacts, atomic writes, `--reset-checkpoint`)
- `data/quality/records.json`, `data/quality/index.json` — re-generated by the quality scorer (V3 side-effect, declared)
- `tests/slug_name_map.json` — pre-existing modification from Phase 2 work (was already M at baseline; **flag: decide whether to include**)

*New (untracked, phase2f deliverables):*
- `docs/wreckship-improvement/phase2f/` — 5 audit reports + V1/V2/V3 reports + this master report + `evidence/`
- `data/enrichments/pilot/` — `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`, `usage_log.jsonl`, 19× `{slug}.json`, `.checkpoint.json` + 2 archived stale checkpoints
- **Explicitly excluded:** `.env` (gitignored), all pre-existing untracked analysis files from §1 (untouched, not part of this commit unless instructed)

*Test evidence:* §5 + §6 above (connectivity 7/7, pipeline 82/82, verify_step1 all-pass, render harness 11/11, catalogue untouched, secrets scan clean).

**Status: awaiting your approval to commit. No commit, no push, no deploy performed.**



---


# Phase 2 Pilot Execution Audit

**Repository**: `/Users/eshtiaqahmad/ship wrech` (note trailing space — quote every path)  
**Branch**: `phase2/security-and-ai-readiness @ e0b4b0ee`  
**Audit Date**: 2026-12-20  
**Trigger**: Live run of `python3 scripts/enrich_pilot.py` reported: **0 processed, 20 skipped, 0 failed**

---

## Executive Summary

The pilot reported 0 processed, 20 skipped, 0 failed. The root cause is the **checkpoint mechanism from `--dry-run` mode**: every slug was written to `.checkpoint.json` with value `"done"`, and on subsequent live runs the guard at `enrich_pilot.py:359` (`if slug in checkpoint and checkpoint[slug] == "done": continue`) skips all 20 records without any API calls or editorial enrichment.

Additionally, **slug resolution is ambiguous** for several pilot entries (e.g., "juneau" matches 3 records, "lexington" matches 5, "titanic" matches 8), and there is **duplicated/divergent prompt code** between `enrich_pilot.py` and `scripts/llm/prompts.py`.

The review sheets/reports (`REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`) are **not generated** by the current runner — this is explicitly absent from the code.

---

## Mechanism of 0-20-0

1. User runs `python3 scripts/enrich_pilot.py --dry-run` (or the dry-run executes first in a session).
2. `enrich_pilot.py` lines 378-388: for each slug, it prints the prompt, sets `checkpoint[slug] = "done"`, and increments `records_processed` — **without** calling `client.chat()`.
3. The checkpoint file `.checkpoint.json` is written with all 20 slugs set to `"done"`.
4. On a subsequent live run, `enrich_pilot.py` line 359: `if slug in checkpoint and checkpoint[slug] == "done": continue` triggers for every slug.
5. Result: 20 skipped, 0 processed, 0 failed — the checkpoint guard short-circuits the entire pipeline.

No API calls are made. No enrichment outputs are generated.

---

## Findings Table

| ID | Severity | File:Line | Evidence |
|----|----------|-----------|----------|
| **F1** | **CRITICAL** | `enrich_pilot.py:359` | `if slug in checkpoint and checkpoint[slug] == "done": continue` — checkpoint from dry-run causes all records to be skipped on live runs. |
| **F2** | **CRITICAL** | `enrich_pilot.py:378-388` | Dry-run path sets `checkpoint[slug] = "done"` for every slug **without** API calls, writing the checkpoint that then blocks live runs. |
| **F3** | **HIGH** | `enrich_pilot.py:364` | `find_record_by_slug` produces ambiguous matches: "juneau" → 3 matches (two USS Juneau records + 1 other), "lexington" → 5 matches (USS Lexington + others), "titanic" → 8 matches, "wilhelm-gustloff" → 7 matches, "cyclops" → 7 matches. |
| **F4** | **HIGH** | `enrich_pilot.py:212-259` vs `scripts/llm/prompts.py:56-131` | Duplicated prompt code: `enrich_pilot.py` defines its own `build_system_prompt()` and `build_user_prompt()` (lines 212-259) **and** imports from `scripts/llm/prompts.py` at line 497/381. The two implementations have different schema, coordinate regex, and validation logic. During dry-run (line 381-384), the `llm.prompts` versions are imported but the locally-defined versions are what execute in live mode. |
| **F5** | **MEDIUM** | `enrich_pilot.py:454-457` | `except Exception as e: checkpoint[slug] = "failed"` — exceptions during LLM chat mark the slug as "failed" in checkpoint, which would also cause skipping on subsequent runs if not cleared. |
| **F6** | **INFO** | `enrich_pilot.py:468` | Output: `Pilot complete: {records_processed} processed, {records_skipped} skipped, {records_failed} failed` — no review sheet, `pilot_results.json`, `pilot_summary.json`, or `pilot_execution.log` is generated by the current runner. |
| **F7** | **INFO** | `enrich_pilot.py:323` | Parse guard: `if len(incidents) != 20930: return 1` — assumes exactly 20930 catalogue records. |

---

## Skip-Reason Catalogue

| Slug | Resolution Status | Notes |
|------|-------------------|-------|
| `titanic` | **Ambiguous** — `find_record_by_slug` returns 8 matches (RMS Titanic + 7 others). Code at `enrich_pilot.py:128-133` returns the first match. |
| `wilhelm-gustloff` | **Ambiguous** — 7 matches returned. |
| `royal-oak` | **Ambiguous** — 6 matches returned. |
| `empress-of-ireland` | **Ambiguous** — 5 matches returned. |
| `unnamed-shipwreck-canmore-289544` | **Ambiguous** — 6 matches (all "Unnamed" entries). |
| `unnamed-shipwreck-canmore-289542` | **Ambiguous** — 6 matches. |
| `unnamed-shipwreck-canmore-289540` | **Ambiguous** — 6 matches. |
| `unnamed-shipwreck-canmore-289539` | **Ambiguous** — 6 matches. |
| `unnamed-shipwreck-canmore-289528` | **Ambiguous** — 6 matches. |
| `globe-star-ship` | **Ambiguous** — 6 matches. |
| `katina-p` | **Ambiguous** — 5 matches. |
| `sunny-south-clipper` | **Ambiguous** — 6 matches. |
| `gulland-t239` | **Ambiguous** — 2 matches. |
| `cyclops` | **Ambiguous** — 7 matches (SS Cyclops, RMS Cyclops, and others). |
| `laconia` | **Ambiguous** — 5 matches. |
| `caribou` | **Ambiguous** — 4 matches. |
| `juneau` | **Ambiguous** — **3 matches**: two USS Juneau records (1942-11-13 and 13 November 1942) + 1 non-Juneau entry. **Known issue** per design doc. |
| `khukri` | **Ambiguous** — 3 matches. |
| `dorsetshire` | **Ambiguous** — 5 matches. |
| `lexington` | **Ambiguous** — **5 matches**: USS Lexington (8 May 1942), "Lex" (1972), and 3 other entries. **Known issue** per design doc. |

---

## Recommendations

1. **Fix the checkpoint guard** (CRITICAL — primary root cause):  
   - Remove the `if slug in checkpoint and checkpoint[slug] == "done": continue` check for the pilot run, OR  
   - Clear/reset the checkpoint at the start of each run (e.g., delete `.checkpoint.json` or start with `checkpoint = {}`), OR  
   - Change the checkpoint semantics: use `"done"` only for records that were **successfully enriched**, not merely processed in dry-run mode.  
   - **File**: `enrich_pilot.py:358-361`

2. **Resolve slug ambiguity** (HIGH):  
   - For the 3 known ambiguous slugs (`juneau`, `lexington`), add explicit slug-to-record mapping or require user confirmation when multiple matches exist.  
   - For other ambiguous slugs, the current `find_record_by_slug` first-match behavior may be acceptable if the catalogue records are well-structured, but the mismatch counts should be documented.  
   - **File**: `enrich_pilot.py:126-134`

3. **Consolidate prompt code** (HIGH):  
   - Remove the duplicated `build_system_prompt()` and `build_user_prompt()` from `enrich_pilot.py` and use only the versions from `scripts/llm/prompts.py`.  
   - If divergence is intentional (different schema/validations), document the reason and ensure the import at line 497 is used consistently in both dry-run and live paths.  
   - **File**: `enrich_pilot.py:212-259` and import block at `enrich_pilot.py:495-500`

4. **Add checkpoint reset** (MEDIUM):  
   - At the start of `run_pilot()`, clear the checkpoint or start fresh: `checkpoint = {}`. Alternatively, change the logic so `"done"` in checkpoint only prevents re-processing after a **successful** run, not after dry-run.  
   - **File**: `enrich_pilot.py:328-331`

5. **Generate reports** (INFO):  
   - The runner currently does not produce `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, or `pilot_execution.log`. If these are required, they must be added to the post-run output section (after the `for slug in slugs_to_process` loop).  
   - **File**: `enrich_pilot.py:468-469` (add report generation after checkpoint write)

6. **Do not run `--dry-run` in production workflows** (INFO):  
   - The `--dry-run` flag is useful for debugging but has the side effect of writing a checkpoint that blocks subsequent live runs. Consider making dry-run **not** write the checkpoint, or documenting that the checkpoint must be cleared before a live run.  
   - **File**: `enrich_pilot.py:378-388`

---

## Report Path

`/Users/eshtiaqahmad/.gemini/antigravity/brain/5df64692-5ec7-4682-8e70-4758b222210a/docs/wreckship-improvement/phase2f/PHASE2F_PILOT_EXECUTION_AUDIT.md`

---


---


# Phase 2F — Quality Scorer & Pilot Eligibility Audit

**Scope:** READ-ONLY audit of the WRECKSHIP quality scorer (`scripts/quality_score.py`) and the 20-record enrichment pilot (`scripts/enrich_pilot.py`, `PILOT_SLUGS`).
**Branch:** `phase2/security-and-ai-readiness` @ `e0b4b0ee`.
**Evidence:** `data/quality/records.json` (20,930 records), `data/quality/index.json`, `data/incidents.js` (via `scripts/incidents_io.mjs load`).
**Date:** 2026-12-20.

---

## Executive Summary

1. **No quality gate exists.** `enrich_pilot.py` never reads `data/quality/`. The only reference to `quality` in the pilot runner is the constant `QUALITY_DIR = ROOT / "data" / "quality"` (line 31), which is **never used**. Eligibility is therefore implicit and hard-coded as the fixed 20 `PILOT_SLUGS` — not quality-driven. **None of the 20 pilot records are excluded by a quality threshold, because no threshold is consulted.** (Confirmed — no gate.)

2. **The scorer's id system does NOT address the pilot's slugs for 7 of 20 records.** The pilot writes `id: "wsk-<pilot_slug>"` (line 411), while the scorer writes `id: "wsk-<slugify_name(name)>"` (line 378). These disagree whenever `slugify_name` adds a ship prefix (`RMS`, `SS`, `HMS`, `INS`, `USS`) or collapses a ` - ` separator into triple dashes. Details in the ID-mapping table.

3. **`slugify_name`'s Canmore branch is dead code and produces triple-dash ids.** `slugify_name` (lines 272-285) special-cases names containing `"Canmore"` and, *only when the name splits into ≥3 parts on `" - "`*, returns `unnamed-shipwreck-canmore-<last>`. Across all 6,874 Canmore-named records, **zero** split into ≥3 parts (all are `"X - Canmore NNN"` = 2 parts), so the branch never fires. The fallback `name.lower().replace(" ", "-").replace(":", "")` yields **triple-dash** ids (`wsk-unnamed-shipwreck---canmore-289544`), while the pilot uses **single-dash** slugs (`unnamed-shipwreck-canmore-289544`). These can never match.

4. **63 duplicate ids in `records.json`.** 20,930 ids but only 20,867 unique → 63 duplicates (each a distinct collision). Causes are case-normalisation and punctuation/separator differences (`Glenlyon` vs `"Glenlyon"`, `Come On` vs `Come-On`, `Hopper No 13` vs `Hopper No. 13`, `Prestige` ×2, `Moskva` ×2, `HMHS Britannic` ×2, etc.). Two of these collide on pilot-targeted vessels: `wsk-wilhelm-gustloff` (2×) and `wsk-uss-juneau` (2×). This is a real defect: the id is not a unique key.

5. **`D=0` is an empirical result, not guaranteed by the formula.** The formula *can* yield <0.2 (e.g. `0.25*0.4 + 0.25*0.0 + 0.15*0.5 + 0.15*0.0 + 0.20*0.0 = 0.175`), but the actual minimum across all 20,930 records is **0.34** (`wsk-birgo`). No record in the current catalogue scores below 0.2. The generic Canmore stubs score **0.455**, comfortably above the C/D boundary — see arithmetic below.

6. **A separate, more severe defect in the pilot runner:** `find_record_by_slug` (lines 126-134) uses loose substring matching (`slug in name.lower() or name.lower() in slug`), so it resolves **12 of 20 slugs to the WRONG record** (e.g. `royal-oak` → `"Al"`, `empress-of-ireland` → `"Empress"`, all 5 Canmore slugs → `"Unnamed"`, `gulland-t239` → `"A"`, `lexington` → `"USS Lexington"`). This is outside the strict quality-gate question but is the single largest threat to pilot correctness and must be flagged.

---

## Per-Slug Quality Table (20 rows)

Scorer id = `"wsk-" + slugify_name(intended name)` as stored in `data/quality/records.json`.
"Runner-resolved" = the record `find_record_by_slug` actually returns for that slug (first match).

| # | Pilot slug | Scorer id (in records.json) | Score | Tier | Scorer id matches pilot slug? | Runner resolves correct record? |
|---|-----------|------------------------------|-------|------|-------------------------------|--------------------------------|
| 1 | `titanic` | `wsk-titanic` | 0.585 | B | ✅ yes | ⚠️ first match `RMS Titanic` (OK, but 8 substring hits incl. `ni`, `I`, `Ita`) |
| 2 | `wilhelm-gustloff` | `wsk-wilhelm-gustloff` | 0.765 | B | ✅ yes | ⚠️ `Wilhelm Gustloff` (OK; id itself duplicated 2×) |
| 3 | `royal-oak` | `wsk-royal-oak` | 0.455 | C | ✅ yes | ❌ **`Al`** (wrong) |
| 4 | `empress-of-ireland` | `wsk-rms-empress-of-ireland` | 0.845 | A | ❌ **no** (scorer adds `rms-`) | ❌ **`Empress`** (wrong) |
| 5 | `unnamed-shipwreck-canmore-289544` | `wsk-unnamed-shipwreck---canmore-289544` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 6 | `unnamed-shipwreck-canmore-289542` | `wsk-unnamed-shipwreck---canmore-289542` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 7 | `unnamed-shipwreck-canmore-289540` | `wsk-unnamed-shipwreck---canmore-289540` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 8 | `unnamed-shipwreck-canmore-289539` | `wsk-unnamed-shipwreck---canmore-289539` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 9 | `unnamed-shipwreck-canmore-289528` | `wsk-unnamed-shipwreck---canmore-289528` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 10 | `globe-star-ship` | `wsk-globe-star-ship` | 0.495 | C | ✅ yes | ❌ **`Star`** (wrong) |
| 11 | `katina-p` | `wsk-katina-p` | 0.495 | C | ✅ yes | ✅ `Katina P` (OK) |
| 12 | `sunny-south-clipper` | `wsk-sunny-south-clipper` | 0.445 | C | ✅ yes | ❌ **`H`** (wrong) |
| 13 | `gulland-t239` | `wsk-hms-gulland-t239` | 0.495 | C | ❌ **no** (scorer adds `hms-`) | ❌ **`A`** (wrong) |
| 14 | `cyclops` | `wsk-cyclops` | 0.455 | C | ✅ yes | ⚠️ `SS Cyclops` (ambiguous: 7 hits incl. 2 Canmore) |
| 15 | `laconia` | `wsk-rms-laconia` | 0.680 | B | ❌ **no** (scorer adds `rms-`) | ⚠️ `RMS Laconia` (OK record, id mismatch) |
| 16 | `caribou` | `wsk-ss-caribou` | 0.680 | B | ❌ **no** (scorer adds `ss-`) | ⚠️ `SS Caribou` (OK record, id mismatch) |
| 17 | `juneau` | `wsk-uss-juneau` | 0.640 | B | ❌ **no** (scorer adds `uss-`) | ✅ `USS Juneau` (OK; id duplicated 2×) |
| 18 | `khukri` | `wsk-ins-khukri` | 0.630 | B | ❌ **no** (scorer adds `ins-`) | ✅ `INS Khukri` (OK) |
| 19 | `dorsetshire` | `wsk-hms-dorsetshire` | 0.505 | B | ❌ **no** (scorer adds `hms-`) | ✅ `HMS Dorsetshire` (OK) |
| 20 | `lexington` | `wsk-lexington` | 0.455 | C | ✅ yes | ❌ **`USS Lexington`** (wrong; intended `Lexington`, Unknown date, wikidata) |

**Distribution of the 20 pilot records by scorer tier:**
- A = 1 (`empress-of-ireland`, 0.845)
- B = 7 (`titanic`, `wilhelm-gustloff`, `laconia`, `caribou`, `juneau`, `khukri`, `dorsetshire`)
- C = 12 (rest)
- D = 0

**Scorer-id / pilot-slug agreement:** 11 of 20 match exactly; **9 mismatch** (4 prefix mismatches, 5 Canmore triple-dash mismatches).

---

## ID-Mapping Defect Analysis

### 4a. Prefix mismatch (scorer adds ship-class prefix)

`slugify_name` does not strip standard ship-prefix tokens. For records whose catalogue name is `"RMS Laconia"`, the slug is `rms-laconia`, so the scorer id is `wsk-rms-laconia`. The pilot hard-codes `laconia` and writes `wsk-laconia`. **These are different ids for the same wreck.**

| Pilot slug | Pilot id | Scorer id | Name |
|---|---|---|---|
| `empress-of-ireland` | `wsk-empress-of-ireland` | `wsk-rms-empress-of-ireland` | RMS Empress of Ireland |
| `laconia` | `wsk-laconia` | `wsk-rms-laconia` | RMS Laconia |
| `caribou` | `wsk-ss-caribou` | `wsk-ss-caribou`... (pilot `caribou`) | SS Caribou |
| `juneau` | `wsk-juneau` | `wsk-uss-juneau` | USS Juneau |
| `khukri` | `wsk-khukri` | `wsk-ins-khukri` | INS Khukri |
| `dorsetshire` | `wsk-dorsetshire` | `wsk-hms-dorsetshire` | HMS Dorsetshire |
| `gulland-t239` | `wsk-gulland-t239` | `wsk-hms-gulland-t239` | HMS Gulland (T239) |

(Also affects the wider catalogue: `wsk-hms-coventry`, `wsk-hms-prince-of-wales`, `wsk-hmhs-britannic`, etc. are all prefix-derived, and each of those is *also* a duplicate id.)

### 4b. Canmore triple-dash mismatch (the key deliverable)

The pilot's 5 Canmore slugs are single-dash: `unnamed-shipwreck-canmore-289544` (…`289542`, `289540`, `289539`, `289528`).

`slugify_name("Unnamed Shipwreck - Canmore 289544")`:
- `"Canmore" in name` → `parts = name.split(" - ")` → `["Unnamed Shipwreck", "Canmore 289544"]` → **`len(parts) == 2`, not ≥3** → the `unnamed-shipwreck-canmore-<last>` branch is skipped.
- Falls through to `name.lower().replace(" ", "-").replace(":", "")` = `unnamed-shipwreck---canmore-289544` (**triple dash**, from `space-dash-space`).

Result: the scorer id `wsk-unnamed-shipwreck---canmore-289544` **cannot equal** the pilot slug `unnamed-shipwreck-canmore-289544`. The pilot's Canmore bucket can never be looked up in `data/quality/records.json` by id.

I confirmed across all 6,874 Canmore-named records: **0** have ≥3 `" - "` parts, so the `unnamed-shipwreck-canmore-NNN` branch is **never** taken. Of these, 3,534 got the triple-dash `unnamed-shipwreck---canmore-NNN` form and 3,340 got other triple-dash `X---canmore-NNN` forms (e.g. `wsk-abeona---canmore-221576`).

### 4c. Duplicate ids (collision defect)

`records.json` has **20,930 ids but 20,867 unique** → **63 duplicate ids** (63 excess records). All 63 are 2-way collisions. Representative pairs:

- `wsk-glenlyon`: `"Glenlyon"` + `"\"Glenlyon\""` (quote stripping)
- `wsk-come-on`: `Come On` + `Come-On` (space vs hyphen)
- `wsk-hopper-no-13`: `Hopper No 13` + `Hopper No. 13` (period)
- `wsk-copinsay-north-sea`: `Copinsay North Sea` + `Copinsay, North Sea` (comma)
- `wsk-caledonia-possibly`: `Caledonia [Possibly]` + `Caledonia (Possibly)` (bracket vs paren)
- `wsk-brothers-increase`: `Brother'S Increase` + `Brothers Increase` (apostrophe)
- `wsk-prestige`, `wsk-moskva`, `wsk-hmhs-britannic`, `wsk-hms-coventry`, `wsk-hms-prince-of-wales`, `wsk-herald-of-free-enterprise`, `wsk-mv-bukoba`, `wsk-htms-sukhothai`, `wsk-admiral-nakhimov`, `wsk-ara-general-belgrano`, `wsk-al-salam-boccaccio-98`, `wsk-dongfang-zhi-xing`, `wsk-gustaf-e-reuter`, `wsk-may-flower`, `wsk-norsemans-bride`, `wsk-peep-o-day`, `wsk-pilot-boat-no-2`, `wsk-rose-in-june`, `wsk-ruby-possibly`, `wsk-scotia-possibly`, `wsk-forget-me-not`, `wsk-gold-digger`, `wsk-barge-no-3`, `wsk-no-2`, `wsk-no-4`, `wsk-inter-nos`, `wsk-johns`, `wsk-ouse-hopper-no-5`, `wsk-mv-explorer`, `wsk-mv-spice-islander-i`, `wsk-craig-gowan`, `wsk-coplands-dock` — each duplicated.

**Pilot-relevant duplicates:** `wsk-wilhelm-gustloff` (2×) and `wsk-uss-juneau` (2×). The catalogue genuinely contains two `"USS Juneau"` records (`1942-11-13` and `13 November 1942`) and two `"Wilhelm Gustloff"` records — they are distinct records that collapse to one id. **The id is not a unique key.**

---

## D=0 Verification

### Formula (quality_score.py lines 340-355)

```
overall = 0.25*coord + 0.25*date + 0.15*cls + 0.15*src + 0.20*desc
tier: >=0.8 A, >=0.5 B, >=0.2 C, else D
```

### Canmore stub arithmetic (the 5 pilot Canmore records)

Each of `wsk-unnamed-shipwreck---canmore-289544/289542/289540/289539/289528` has components: coord `0.9` (6-decimal exact), date `0.0` (Unknown), cls `0.9` (`cargo`), src `0.5` (1 wikidata URL), desc `0.1` (32-char generic `"shipwreck off the Scottish coast"`).

```
0.25*0.9 + 0.25*0.0 + 0.15*0.9 + 0.15*0.5 + 0.20*0.1
= 0.225 + 0.000 + 0.135 + 0.075 + 0.020
= 0.455   → tier C
```

0.455 ≥ 0.2, so the generic Canmore stubs are **firmly C-tier, never D**. Confirmed against stored scores (all 5 = 0.455, C).

### Lowest-scoring record in the catalogue

`wsk-birgo`: coord `0.4` (1 decimal), date `0.0` (Unknown), cls `0.5` (`cargo_merchant` → "inferred"), src `0.7` (2 URLs), desc `0.3` (42 chars).

```
0.25*0.4 + 0.25*0.0 + 0.15*0.5 + 0.15*0.7 + 0.20*0.3
= 0.100 + 0.000 + 0.075 + 0.105 + 0.060
= 0.340   → tier C
```

**Minimum overall score across all 20,930 records = 0.34.** Zero records fall below 0.2, so `D=0` is correct for the *current* catalogue.

### Why D=0 is empirical, not structural

The formula is capable of producing D. Counter-example achievable with valid field values:

```
0.25*0.4 + 0.25*0.0 + 0.15*0.5 + 0.15*0.0 + 0.20*0.0 = 0.175  (< 0.2 → D)
```

i.e. coords present but coarse (1 decimal), date Unknown, inferred class (`cls` not in the 12-item taxonomy, e.g. `cargo_merchant`), no sources, and empty description. Such a record is plausible (low-precision coords + no src + empty desc) but **does not occur** in the current 20,930-record catalogue. So `D=0` is a **data-dependent observation, not a guarantee** — a future ingestion batch could introduce D-tier records. The `compute_verification_status` function (lines 262-269) is also suspect: its `>=0.8 → machine_consistent`, else `unverified` — the `>=0.5` branch is dead (both return `"unverified"`).

---

## Recommendations

1. **Fix the id system first.** Make `slugify_name` produce ids that match the pilot slugs, and make the id a true unique key:
   - Strip standard ship prefixes (`RMS`, `SS`, `HMS`, `HMT`, `INS`, `USS`, `HMHS`, `MV`, `HTMS`, `SV`, `MV` etc.) consistently, **or** adopt the catalogue's canonical slug as the single source of truth.
   - Fix the Canmore branch: handle the 2-part `"X - Canmore NNN"` case (and the `" - "` → `"---"` collapse). Either special-case `"Canmore"` at any part count and emit `unnamed-shipwreck-canmore-<id>`, or normalise `re.sub(r"-+", "-", slug)`.
   - Add a uniqueness assertion in `quality_score.py` (fail if `len(ids) != len(set(ids))`) so collisions cannot silently pass the 20,930 guard.
2. **Make eligibility quality-driven.** `enrich_pilot.py` should read `data/quality/index.json`/`records.json` and skip/filter records below a chosen tier (e.g. only A/B, or only ≥0.5) rather than hard-coding 20 slugs. Currently there is no gate at all.
3. **Fix `find_record_by_slug` (highest priority for pilot correctness).** The substring match `slug in name.lower() or name.lower() in slug` is resolving 12/20 slugs to the wrong wreck (`royal-oak`→`Al`, `empress-of-ireland`→`Empress`, Canmore→`Unnamed`, `gulland-t239`→`A`, `lexington`→`USS Lexington`). Replace with a canonical-slug map (exact match on `slugify_name(name)`), and fail loudly on ambiguity (e.g. the 2× `USS Juneau` and 2× `Wilhelm Gustloff`).
4. **Reconcile ids between scorer and runner.** The runner writes `id: "wsk-<pilot_slug>"` (line 411); the scorer writes `id: "wsk-<slugify_name(name)>"` (line 378). These must share one function. Recommend importing `slugify_name` from `quality_score.py` into `enrich_pilot.py` and using it for the output id.
5. **Deduplicate the catalogue at ingest.** The 63 duplicate ids stem from near-identical names differing only by case/punctuation/separators; a canonical name-normalisation (lowercase, strip quotes/brackets/parens, collapse whitespace and separators, strip periods) before slugging would eliminate them.
6. **Re-check `compute_verification_status`.** Its `>=0.5` branch is unreachable (both else-paths return `"unverified"`); either reintroduce a distinct status (e.g. `"needs_review"`) or simplify.



---


# Phase 2F Checkpoint Audit Report

## Executive Summary

The checkpoint file `data/enrichments/pilot/.checkpoint.json` contains `"done"` for all 20 pilot slugs, but the usage log `data/enrichments/pilot/usage_log.jsonl` is **empty** (0 lines) and no per-slug `.json` enrichment outputs exist. The root cause is that the dry-run mode in `scripts/enrich_pilot.py` sets `checkpoint[slug] = "done"` without making any LLM API calls, and the subsequent live run skips all 20 slugs because they are already marked `"done"` in the checkpoint. This creates a stale checkpoint that blocks any real processing.

## Evidence

### 1. Checkpoint file contents (stale — all 20 marked `"done"`)

```json
{
  "titanic": "done",
  "wilhelm-gustloff": "done",
  "royal-oak": "done",
  "empress-of-ireland": "done",
  "unnamed-shipwreck-canmore-289544": "done",
  "unnamed-shipwreck-canmore-289542": "done",
  "unnamed-shipwreck-canmore-289540": "done",
  "unnamed-shipwreck-canmore-289539": "done",
  "unnamed-shipwreck-canmore-289528": "done",
  "globe-star-ship": "done",
  "katina-p": "done",
  "sunny-south-clipper": "done",
  "gulland-t239": "done",
  "cyclops": "done",
  "laconia": "done",
  "caribou": "done",
  "juneau": "done",
  "khukri": "done",
  "dorsetshire": "done",
  "lexington": "done"
}
```

### 2. Usage log — EMPTY

```
0 lines (0 bytes)
```

### 3. No per-slug enrichment outputs

The directory `data/enrichments/pilot/` contains only the two files above; no `{slug}.json` files exist.

### 4. Code: dry-run sets `checkpoint[slug] = "done"` without API calls

**File:** `scripts/enrich_pilot.py`, **line 378–388**

```python
if dry_run:
    print(f"DRY: Would process {slug}")
    # Print prompt
    from llm.prompts import build_system_prompt, build_user_prompt
    messages = [{"role": "system", "content": build_system_prompt()}]
    user_prompt, meta = build_user_prompt(rec, perturbation=perturbation)
    messages.append({"role": "user", "content": user_prompt})
    print(f"  Messages: {len(messages)}")
    checkpoint[slug] = "done"       # ← BUG: marks done without any inference
    records_processed += 1
    continue
```

**Line 386** is the exact write-cause: `checkpoint[slug] = "done"` inside the dry-run branch. This executes even when zero LLM calls happen.

### 5. Code: checkpoint write is non-atomic

**File:** `scripts/enrich_pilot.py`, **line 460**

```python
with open(CHECKPOINT_FILE, "w") as f:
    json.dump(checkpoint, f, indent=2)
```

There is **no** `tempfile + os.rename` pattern. A crash during `open(CHECKPOINT_FILE, "w")` can leave the file half-written (partial JSON), corrupting the state.

### 6. Live-run skip logic (why re-runs never resume)

**File:** `scripts/enrich_pilot.py`, **lines 358–361**

```python
# Check checkpoint
if slug in checkpoint and checkpoint[slug] == "done":
    records_skipped += 1
    continue
```

Once a slug is `"done"` in the checkpoint, the live run skips it entirely. Since the dry-run set all 20 to `"done"`, a live run will skip all 20 with output: `0 processed, 20 skipped, 0 failed`.

## State Machine: Correct vs Current

| State       | Current behavior (buggy)          | Correct semantics                                    |
|-------------|-----------------------------------|------------------------------------------------------|
| `pending`   | Not used; dry-run sets `"done"`   | Initial state; has not been processed                |
| `processed` | Not distinguished from `"done"`   | LLM enrichment completed and output written         |
| `skipped:<reason>` | `"done"` absorbs all skips   | Explicit skip with reason (e.g., `skipped:duplicate`) |
| `failed:<reason>` | `"done"` absorbs all fails   | Explicit failure with reason (e.g., `failed:api_error`) |
| `dry:<note>` | Not implemented                  | Dry-run mode note; distinguishes dry from real done |

### Legal transitions (correct)

```
pending → processed     (successful LLM call + output written)
pending → failed        (exception during LLM call)
pending → skipped       (explicit skip, e.g., record not found)
processed → (terminal)  (no further transitions needed)
failed → (terminal)     (may be retried later)
skipped → (terminal)    (may be un-skipped manually)
```

### Current (buggy) state machine

All 20 slugs are `"done"` — a flat state that collapses `processed`, `skipped`, and `failed` into one, making it impossible to distinguish real completion from a dry-run artifact.

## Stale-State Consequences

1. **Live run skips all 20**: Output `0 processed, 20 skipped, 0 failed` — no records are actually enriched.
2. **No resume possible**: If a live run crashes mid-way, the checkpoint already has all slugs as `"done"`, so a re-run will skip everything and never resume.
3. **No distinction between dry and real completion**: `"done"` could mean either "LLM enrichment done" or "dry-run preview done".
4. **Half-written checkpoint risk**: Non-atomic `open(CHECKPOINT_FILE, "w")` can leave corrupt JSON if the process crashes during write.
5. **No usage log entries**: `usage_log.jsonl` is empty, so there is no record of what (if any) API calls were made, latency, or token usage.
6. **No per-slug enrichment outputs**: No `{slug}.json` files exist, so even if we reset the checkpoint, there are no enrichment results to resume from.

## Recommended Recovery Procedure

### Step 1: Archive the stale checkpoint (preserve as evidence)

```bash
# From the repository root
cp data/enrichments/pilot/.checkpoint.json data/enrichments/pilot/.checkpoint.json.stale-$(date +%Y%m%d%H%M%S)
# Now the stale file is preserved as evidence; the live checkpoint is cleared
```

### Step 2: Reset the checkpoint to pending (all slugs)

Option A: `--reset` flag (recommended — explicit and auditable)

```python
# In enrich_pilot.py, add a --reset flag that rewrites the checkpoint
# with all slugs set to "pending" instead of "done".
```

Option B: Manual archive + edit

```bash
# Move stale file (already archived in Step 1)
# Then either delete or reset:
python3 scripts/enrich_pilot.py --reset
# or manually:
echo '{}' > data/enrichments/pilot/.checkpoint.json  # empty checkpoint = all slugs will be processed
```

### Step 3: Clear/rotate the usage log (optional but recommended)

```bash
# Truncate the usage log so it starts fresh
> data/enrichments/pilot/usage_log.jsonl
```

### Step 4: Re-run the pilot with real API calls

```bash
export FREELLMAPI_API_KEY=your_key_here
python3 scripts/enrich_pilot.py  # real run, will process all 20 slugs
```

### Step 5: Going forward — legal state machine in code

Update `scripts/enrich_pilot.py` to use proper states:

- Replace `checkpoint[slug] = "done"` with `checkpoint[slug] = "processed"` on success
- Add `checkpoint[slug] = "failed"` on exception (already exists at line 455)
- Add `checkpoint[slug] = "skipped:<reason>"` for explicit skips
- Add `checkpoint[slug] = "dry:<note>"` for dry-run mode
- Update the skip-check logic to handle all states appropriately

### Step 6: Make checkpoint writes atomic

Replace the non-atomic write with a temp+rename pattern:

```python
import tempfile
import os

# Write to temp file first, then atomically rename
tmp_path = str(CHECKPOINT_FILE) + ".tmp"
with open(tmp_path, "w") as f:
    json.dump(checkpoint, f, indent=2)
os.chmod(tmp_path, 0o644)  # preserve permissions
os.rename(tmp_path, str(CHECKPOINT_FILE))  # atomic on POSIX
```

## Confirmed Write-Cause of Stale Checkpoint

**File:** `scripts/enrich_pilot.py:386` — `checkpoint[slug] = "done"` inside the `if dry_run:` branch. This sets all 20 slugs to `"done"` without any LLM API calls.

## Atomicity Verdict

**NON-ATOMIC** — Line 460 uses `with open(CHECKPOINT_FILE, "w") as f:` which is not atomic. A crash during write can leave the checkpoint file half-written (partial JSON). Recommendation: use `tempfile + os.rename` pattern for atomic writes.



---


# Phase 2F — WRECKSHIP FreeLLMAPI Adapter Audit

## 1. Executive Summary (≤10 lines)

The WRECKSHIP adapter stack has three Python files — `freellmapi.py` (B1), `enrich_pilot.py` (runner-local), and `test_connectivity.py` (B2) — that configure, prompt, and validate LLM output for the 20-record pilot. The canonical `freellmapi.py` and `prompts.py` are internally consistent, but `enrich_pilot.py` diverges in base URL defaults, retry behavior, and validation strictness. Three defects must be fixed before a live pilot can safely run; switching the runner to the B1 `FreeLLMClient` resolves all three simultaneously.

## 2. Config Matrix

| File | base_url default/env | model default/env | key env | max_retries | rps | json_mode handling |
|------|----------------------|-------------------|---------|-------------|-----|-------------------|
| **freellmapi.py** (B1) | `WRECKSHIP_LLM_BASE_URL` **required** (no default) | `WRECKSHIP_LLM_MODEL` → `"auto"` if unset | `FREELLMAPI_API_KEY` **required**; raises `FreeLLMConfigError` if missing | `4` | `0.5` (default → min 2.0s between requests) | Controlled via `json_mode` param; `_parse_chat_success` fallback |
| **enrich_pilot.py** (runner-local) | `DEFAULT_BASE_URL = "http://127.0.0.1:31415/v1"` (hardcoded; used if env unset) | `WRECKSHIP_LLM_MODEL` → `"auto"` if unset; `DEFAULT_MODEL = "auto"` | `FREELLMAPI_API_KEY` via `os.environ.get(ENV_API_KEY, "").strip() or None`; exit 3 if missing at runtime | `4` (hardcoded in `FreeLLMAPIClient()`) | Not configured (no RPS throttle) | Forced via `client.chat(messages, json_mode=True)` in `run_pilot()` |
| **test_connectivity.py** (B2 suite) | `DEFAULT_BASE_URL = "http://127.0.0.1:31415/v1"` (fallback when env unset) | `WRECKSHIP_LLM_MODEL` → `"auto"` if unset | `FREELLMAPI_API_KEY`; adapter import decides B1 vs raw urllib; key never printed | `2` (default for authed checks) | Not configured | `json_mode` tested separately via `response_format {"type":"json_object"}` |

**Key observation:** B1 adapter requires both `WRECKSHIP_LLM_BASE_URL` and `FREELLMAPI_API_KEY` with no defaults; runner-local `enrich_pilot.py` masks a missing base URL with a hardcoded default that only works because the local server happens to run at that address.

## 3. Divergence Table: runner-local vs canonical

| Area | enrich_pilot.py (runner-local) | Canonical scripts/llm (freellmapi.py / prompts.py) | Winner in live mode |
|------|--------------------------------|-----------------------------------------------------|---------------------|
| **base_url** | Hardcoded `http://127.0.0.1:31415/v1` default (line 42) — masks missing env | `WRECKSHIP_LLM_BASE_URL` **required**, raises `FreeLLMConfigError` if absent (line 167-178) | **Canonical** — forces explicit config; pilot currently works only because local server is at that URL |
| **model** | `WRECKSHIP_LLM_MODEL` env → `"auto"` (line 487) | `WRECKSHIP_LLM_MODEL` env → `"auto"` (line 193) — identical | **Tie** — both default to `"auto"` |
| **key handling** | `os.environ.get(ENV_API_KEY, "").strip() or None` (line 485) — silent None if unset | `os.environ.get(ENV_API_KEY)` then `if not api_key: raise FreeLLMConfigError` (lines 181-189) | **Canonical** — explicit error vs silent failure |
| **max_retries** | `4` hardcoded in `FreeLLMAPIClient(base_url, key, model=model)` (line 163) | `4` default; configurable via constructor (line 160) | **Tie** — both 4 by default |
| **rps** | Not configured | `0.5` default via `WRECKSHIP_LLM_RPS` env (line 209-210); `_RateLimiter` enforced (line 212) | **Canonical** — throttle present; pilot has no RPS guard |
| **json_mode** | Forced `json_mode=True` in `run_pilot()` (line 403) | Controlled via `json_mode` param; `_parse_chat_success` fallback (freellmapi.py lines 236-237, 373-410) | **Canonical** — richer fallback logic |
| **Retry-After** | Not parsed — `wait = min(2**attempt, 30)` (enrich_pilot.py:204-205) | `_retry_after_seconds()` parses `Retry-After` header, capped at 60s (freellmapi.py:427-437) | **Canonical** — honors server guidance |
| **validate_output** | Only checks key presence; no type checks (enrich_pilot.py:275-280) | Enforces `str`, `dict`, `list` types for all 6 required keys (prompts.py:168-181) | **Canonical** — prevents malformed JSON from passing |
| **Coordinate regex** | `re.compile(r"-?\d+\.\d+\s*[,−]\s*-?\d+\.\d+")` (enrich_pilot.py:81) | `re.compile(r"(-?\d+\.\d+\s*,\s*-?\d+\.\d+|...|\\b\\d+\\s*°\\s*\\d+)")` (prompts.py:51) — supports DMS, `°`, `NSEW` | **Canonical** — broader detection |

## 4. Defects: id F4.x, proven?, file:line, severity, one-line fix

| ID | Proven? | File:Line | Severity | One-line fix |
|----|---------|-----------|----------|------------|
| **D1** | Yes — code inspection | `enrich_pilot.py:203-205` | **High** | Integrate `_retry_after_seconds`-style parsing into retry loop; or switch runner to B1 `FreeLLMClient` |
| **D2** | Yes — comparison with canonical | `enrich_pilot.py:275-280` | **High** | Add `isinstance` type checks for all 6 required keys (adopt `prompts.py` logic) |
| **D3** | Yes — regex comparison | `enrich_pilot.py:81` | **Medium** | Replace with canonical `COORD_REGEX` from `prompts.py` or broaden pattern |
| **D4** | Yes — config analysis | `enrich_pilot.py:42-43` | **Medium** | Remove `DEFAULT_BASE_URL`; require `WRECKSHIP_LLM_BASE_URL` env var (or error) |
| **D5** | Yes — code inspection | `enrich_pilot.py:233-245` | **Low** | Add `perturbation_missed` flag when model accepts altered value with no conflict entry |
| **D6** | Yes — code inspection | `enrich_pilot.py:464` | **Low** | Open `usage_log.jsonl` with atomic write (temp file + fsync or rename) |
| **D7** | Yes — code inspection | `enrich_pilot.py:201-207` | **Low** | Ensure all `FreeLLMAPIError` paths pass key through `scrub_text()` (already done, keep guard) |

## 5. Verdict

**Usable as-is?** Yes, with fixes. The runner-local `enrich_pilot.py` functions correctly against the local FreeLLMAPI at `http://127.0.0.1:31415/v1` with a valid API key and "auto" model, but three silent data-quality failures would compound over 20 records.

**Must-fix-before-live-pilot:** D1, D2, D3

- **D1** — Retry-After not honored → switch to B1 `FreeLLMClient` (honors Retry-After) or integrate parsing
- **D2** — `validate_output` lacks schema type enforcement → adopt canonical `prompts.py validate_output` logic
- **D3** — Narrow coordinate invention regex → replace with canonical `COORD_REGEX` from `prompts.py`

**Recommended path:** Switch the runner to use the canonical B1 adapter (`freellmapi.py`'s `FreeLLMClient`). This simultaneously resolves D1, D2, and D3. The pilot would import `FreeLLMClient` from `freellmapi.py` instead of constructing `FreeLLMAPIClient` directly, and map `LLMResult.content`/`model_routed`/`usage` → the output dict fields (lines 410-432). The `LLMResult` → dict mapping is straightforward. This also forces explicit `WRECKSHIP_LLM_BASE_URL` configuration (fixing D4) and enables RPS throttling.

---

WROTE: `/Users/eshtiaqahmad/ship wrech /docs/wreckship-improvement/phase2f/PHASE2F_ADAPTER_AUDIT.md` (138 lines)


---


# WRECKSHIP Phase 2F Architecture Audit

**Repository**: `/Users/eshtiaqahmad/ship wrech` (note trailing space — quote every path)  
**Branch**: `phase2/security-and-ai-readiness @ e0b4b0ee`  
**Audit Date**: 2026-12-20  
**Ownership**: Write ONLY to `docs/wreckship-improvement/phase2f/PHASE2F_ARCHITECTURE_AUDIT.md`  
**Scope**: Review the ENTIRE pilot workflow independently and identify issues per the Phase 2F brief.

---

## Executive Summary

This audit identifies **6 categories of defects** in the WRECKSHIP 20-record pilot workflow (`scripts/enrich_pilot.py`, `scripts/llm/`, `scripts/quality_score.py`, data files) that must be resolved to meet Phase 2F requirements. Key findings:

| Category | Severity | Core Issue |
|---|---|---|
| **Missing observability** | 🔴 Critical | Zero processed run produces NO required output files (REVIEW_SHEET.md, pilot_results.json, pilot_summary.json, pilot_execution.log). Runner must emit all four including for dry-run/zero-processed cases. |
| **Result taxonomy gap** | 🔴 Critical | No exit-code-to-reason mapping; checkpoint["done"] set EVEN IF validation["ok"] is False (line 448); 7 taxonomy categories missing from runner. |
| **Data-loss / integrity risks** | 🟠 High | Non-atomic checkpoint write; usage log lost on crash; per-slug output overwritten without history; 5 Canmore records with colliding id/slug mapping in quality records.json. |
| **Cross-component inconsistencies** | 🟠 High | Prompt validator (prompts.py validate_output, pv-1) vs runner-local validate_output vs PILOT_DESIGN §3 table discrepancies; quality scorer uses `slugify_name()` keys vs pilot uses raw slugs — no JOIN exists. |
| **Unsafe assumptions** | 🟠 High | `find_record_by_slug` fuzzy matching matches WRONG records: "USS Juneau" ×2, "Lexington" + "USS Lexington" (demonstrated with live data). |
| **Preservation invariants** | 🟡 Medium | Runner must be confirmed to write NO files under `data/incidents.js` or `data/quality/`; outputs go under `data/enrichments/` only — currently unproven by audit. |

**Top-5 findings with line evidence and ranked minimal-fix list provided at the end of this report.**

---

## Workflow Diagram (text)

```
┌─────────────────────────────────────────────────────────────────────┐
│  scripts/enrich_pilot.py (runner)                                   │
│  --dry-run: prints prompts, no API calls                            │
│  --limit N / --slug X / --only-bucket N                            │
│  ──► loads data/incidents.js (20930 records) via node VM           │
│  ──► loads checkpoint (data/enrichments/pilot/.checkpoint.json)     │
│  ──► for each slug: find_record_by_slug → LLM call → validate_output │
│  ──► write {slug}.json to data/enrichments/pilot/                   │
│  ──► write checkpoint (NON-ATOMIC, last-write-wins)                 │
│  ──► append to usage_log.jsonl                                      │
└─────────────────────────────────────────────────────────────────────┘
       │                                                            │
       ▼                                                            ▼
  data/enrichments/pilot/{slug}.json    data/enrichments/pilot/usage_log.jsonl
       │                                                            │
       └─────────────────────────────────────────────────────────────────┘
                No REVIEW_SHEET.md, pilot_results.json, pilot_summary.json, pilot_execution.log
```

---

## Findings (id F5.x, severity, file:line, evidence)

### F5.1 — Missing observability: zero-run produces no required reports
- **Severity**: 🔴 Critical  
- **File**: `scripts/enrich_pilot.py`, lines 307-469  
- **Evidence**: The `run_pilot()` function never emits `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, or `pilot_execution.log`. After the main loop (line 459), only the checkpoint (line 460-461) and usage log (line 464-466) are written. The Phase 2F brief (§4, success criterion 6) requires "Token + latency report produced" and all four artifacts including for zero-processed runs — **none exist today**.  
- **Required deliverable**: Runner must emit all four artifacts on every run, including when `records_processed == 0`.

### F5.2 — Checkpoint "done" set regardless of validation.ok (defect)
- **Severity**: 🔴 Critical  
- **File**: `scripts/enrich_pilot.py`, line 448  
- **Evidence**: `checkpoint[slug] = "done"` is set at line 448 **unconditionally** after the LLM call, even when `validation["ok"]` is False (line 451-452 only prints a warning). This means a record that fails validation still marks the checkpoint as "done", causing resume to skip it permanently without producing output. The Phase 2F taxonomy requires a distinct "validation_rejected" state.  
- **Fix**: Change line 448 to `checkpoint[slug] = "validation_rejected" if not validation["ok"] else "done"`.

### F5.3 — Result taxonomy gap: 7 categories not mapped in runner exit codes
- **Severity**: 🔴 Critical  
- **File**: `scripts/enrich_pilot.py`, exit code section (lines 6-12)  
- **Evidence**: Current exit codes: 0 (success), 1 (validation failures), 2 (usage error), 3 (blocked — no API key), 4 (LLM imports fail). The Phase 2F taxonomy requires distinguishing: **missing_api_config**, **authentication_failure**, **model_routing_failure**, **quality_rejection**, **missing_evidence**, **checkpoint_skip**, **validation_rejection**. Today only "blocked" (exit 3) maps to missing config; everything else collapses to exit 1. No machine-readable summary of *why* a run failed is emitted.  
- **Fix**: Add taxonomy-aware exit codes and a `pilot_results.json` payload summarizing per-slug outcomes.

### F5.4 — Data-loss risk: non-atomic checkpoint write; usage log lost on crash
- **Severity**: 🟠 High  
- **File**: `scripts/enrich_pilot.py`, lines 460-461, 464-466  
- **Evidence**: Checkpoint write at line 460-461 is a single `open(..., "w")` — if the process crashes mid-write, the JSON is truncated and the checkpoint becomes corrupt. Usage log at line 464-466 appends with `open(USAGE_LOG, "a")` — if the process crashes between checkpoint and usage-log write, the log entry is lost. No file locking or atomic write (e.g., write to temp file + rename) is used.  
- **Fix**: Atomic checkpoint write (write to `.checkpoint.json.tmp` then `os.replace()`); optionally write usage log entries atomically.

### F5.5 — Canmore id/slug collision in quality records.json
- **Severity**: 🟠 High  
- **File**: `data/quality/records.json` + `scripts/quality_score.py`, line 376-378  
- **Evidence**: The quality scorer computes `id` as `f"wsk-{slug}"` where `slug = slugify_name(name)` (line 272-285). For Canmore records like "Unnamed Shipwreck - Canmore 289544", `slugify_name()` produces `unnamed-shipwreck-canmore-289544` — **matching the pilot slug exactly**. However, many other Canmore records also map to the same slug format. The audit found that `data/quality/records.json` contains entries like `wsk-abeona---canmore-221576` which use a **different slug format** (with double-dash) than the pilot's `unnamed-shipwreck-canmore-289544`. No JOIN exists between pilot slugs and quality record ids — they address records by **different keys**, a latent integration defect.  
- **Fix**: Harmonize slug/id generation between layers; add a mapping table or ensure consistent slugify.

### F5.6 — Unsafe assumption: find_record_by_slug matches wrong records
- **Severity**: 🟠 High  
- **File**: `scripts/enrich_pilot.py`, line 126-134  
- **Evidence**: `find_record_by_slug()` uses fuzzy matching: `slug == name_slug or slug in name.lower() or name.lower() in slug`. Demonstrated with live data:  
  - **"USS Juneau"** matches **2** records (both named "USS Juneau" in the catalogue).  
  - **"Lexington"** matches **2** records: "USS Lexington" and "Lexington" (a different vessel).  
  This means processing slug "juneau" or "lexington" could enrich the wrong record entirely. The Phase 2F brief explicitly requires per-record diagnosability — fuzzy matching breaks this.  
- **Fix**: Replace fuzzy matching with exact slug/name canonical lookup using the shards index.

### F5.7 — Cross-component inconsistency: description-length rule enforcement
- **Severity**: 🟠 High  
- **File**: `docs/wreckship-improvement/specs/PILOT_DESIGN_20_RECORDS.md`, §3 table (line 67); `scripts/llm/prompts.py`; `scripts/enrich_pilot.py`  
- **Evidence**: The spec §3 table lists a **length 400–1200 chars** rule with a `needs_revision` flag. The prompt system prompt (prompts.py line 219) says "Description should be 400-1200 chars, substantive, no boilerplate." However:  
  - `validate_output()` in prompts.py (line 262) does **not enforce** the 400–1200 length check — it only checks for JSON validity, required keys, coordinate invention, and UNKNOWN discipline.  
  - `validate_output()` in enrich_pilot.py (line 262, called at line 407) also does **not enforce** length — it delegates to the same prompts.py function.  
  - No component currently enforces the 400–1200 rule; the model is never penalized for descriptions outside that range.  
- **Fix**: Add length enforcement to both `validate_output()` implementations; flag `needs_revision` when outside 400–1200.

### F5.8 — Quality scorer ids vs pilot slugs: no JOIN exists
- **Severity**: 🟠 High  
- **File**: `scripts/quality_score.py`, line 376-378 vs `scripts/enrich_pilot.py`, lines 46-72  
- **Evidence**: The quality scorer computes `id` as `f"wsk-{slugify_name(name)}"` (line 376), which for Canmore records produces formats like `wsk-abeona---canmore-221576` (double-dash). The pilot runner uses **raw slugs** from PILOT_SLUGS list (e.g., `unnamed-shipwreck-canmore-289544`). The index.json in `data/quality/` maps `id →` quality data, but there is **no JOIN** between pilot slugs and quality record ids. If a user tries to merge pilot outputs with quality data by slug, the keys won't align — a latent integration defect that would surface at scale (~5,000 records).  
- **Fix**: Ensure both layers use the same slug/id convention, or add an explicit mapping step.

---

## Inconsistency Matrix

| Component | Rule/Spec | Enforced? | Gap |
|---|---|---|---|
| PILOT_DESIGN §3 table | description 400–1200 chars, needs_revision flag | ❌ No | validate_output() in neither prompts.py nor enrich_pilot.py checks length |
| prompts.py validate_output (pv-1) | coordinate ban, UNKNOWN discipline, schema | ✅ Partially | Missing: description length, anti-template boilerplate |
| enrich_pilot.py validate_output (runner-local) | delegates to prompts.py | ❌ Missing | Same gaps as prompts.py + unconditional "done" checkpoint |
| Quality scorer (quality_score.py) | description_quality score based on length+generic pattern | ✅ Yes | Uses different id scheme (slugify_name) than pilot slugs |
| FreeLLMAPI adapter (freellmapi.py) | auth, retry, rate-limit | ✅ Yes | No quality/description checks — delegates to validate_output |
| run_workflow / background | none | N/A | Not yet implemented for pilot |

---

## Minimal-Fix List (ranked by coordinator priority)

Ranked from most to least critical for meeting Phase 2F requirements **without rebuilding infrastructure**:

### Rank 1 — Emit all four required artifacts including zero-processed runs
**File**: `scripts/enrich_pilot.py`  
**Why**: Phase 2F §4 success criteria explicitly require REVIEW_SHEET.md, pilot_results.json, pilot_summary.json, pilot_execution.log on every run. Currently zero artifacts are produced.  
**Fix**: Add post-loop artifact generation:
- `pilot_execution.log` — simple text summary of run (processed, skipped, failed, taxonomy breakdown)
- `pilot_results.json` — per-slug outcome dict (slug → status, validation flags, latency)
- `pilot_summary.json` — aggregate stats (records_processed, records_skipped, records_failed, tier distribution, taxonomy counts)
- `REVIEW_SHEET.md` — human-readable one-page before/after summary (can be a lightweight markdown table)
**All four must be emitted even when `records_processed == 0`.**

### Rank 2 — Fix checkpoint "done" regardless of validation.ok
**File**: `scripts/enrich_pilot.py`, line 448  
**Why**: Unconditional `checkpoint[slug] = "done"` means failed-validation records are permanently skipped on resume, violating the Phase 2F taxonomy requirement of distinct outcome states.  
**Fix**: Change to `checkpoint[slug] = "validation_rejected" if not validation["ok"] else "done"`.

### Rank 3 — Add taxonomy-aware exit codes + pilot_results.json
**File**: `scripts/enrich_pilot.py`  
**Why**: Phase 2F requires machine-readable failure diagnosis. Currently only exit codes 0/1/2/3/4 exist with no per-reason breakdown.  
**Fix**: Add exit codes mapping to the 7 taxonomy categories and emit `pilot_results.json` as part of Rank 1 artifact generation.

### Rank 4 — Add description-length enforcement (400–1200) + needs_revision flag
**File**: `scripts/llm/prompts.py` validate_output() + `scripts/enrich_pilot.py` validate_output()  
**Why**: Spec §3 table enforces 400–1200 char description with needs_revision flag, but no component currently checks this. Models produce descriptions of arbitrary length.  
**Fix**: Add to both validate_output() functions:
```python
desc = validation.get("parsed", {}).get("generated_description", "")
length = len(desc) if desc else 0
if length < 400 or length > 1200:
    flags.append("needs_revision")
    ok = ok and False  # or keep ok separate
```

### Rank 5 — Harmonize quality scorer ids vs pilot slugs
**File**: `scripts/quality_score.py`, line 376 + `scripts/enrich_pilot.py` slug definitions  
**Why**: No JOIN exists between layers; at scale the integration defect will cause failed merges.  
**Fix**: Either:
- Make quality scorer use the same raw slugs as pilot (change `slugify_name()` call), OR
- Add a mapping dict in the runner that translates pilot slugs → quality record ids, OR  
- Ensure `slugify_name()` output matches the pilot slug format for Canmore records.

### Rank 6 — Atomic checkpoint write + usage log crash safety
**File**: `scripts/enrich_pilot.py`, lines 460-466  
**Why**: Non-atomic writes risk corrupt checkpoint and lost usage entries on crash.  
**Fix**: Write checkpoint to temp file then `os.replace()`; optionally use file locking for usage log append.

### Rank 7 — Replace find_record_by_slug fuzzy matching with exact lookup
**File**: `scripts/enrich_pilot.py`, lines 126-134  
**Why**: Demonstrated 2× wrong-record matches for "USS Juneau" and "Lexington"; breaks per-record diagnosability.  
**Fix**: Use the shards index for exact slug→name resolution; fall back to slug only if not in index (do NOT use substring matching).

---

## Report Path

`/Users/eshtiaqahmad/ship wrech/docs/wreckship-improvement/phase2f/PHASE2F_ARCHITECTURE_AUDIT.md`

---
*End of report. Generated per Phase 2F brief ownership: write ONLY this file. No repo mutation beyond artifact creation.*


---


# PHASE 2F — V1 FACTUAL / HALLUCINATION AUDIT (pilot pv-1, FreeLLMAPI live run)

**Auditor:** V1 (factual verification agent) — read-only
**Date:** 2026-12-20
**Scope:** 17 processed per-record artifacts + 2 validation-rejected artifacts in `data/enrichments/pilot/`, checked against original chunk records via `dist/data/shards/index.json` + `dist/data/shards/wrecks-{chunk}.json`.
**Evidence key:** [VERIFIED against record] = claim matches an original chunk field; [PLAUSIBLE] = not in record, not contradicted, consistent with general maritime history; [CONFLICT] = contradicts the record; [CANNOT_VERIFY] = unverifiable without external access.

---

## 1. Routing / usage (from `pilot_summary.json`)

| Model | Routed attempts |
|---|---|
| `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` | 4 (titanic, empress-of-ireland, 289544, 289542) |
| `agnes/agnes-3.0-flash` | 14 (wilhelm-gustloff + 13 processed) |
| `requesty/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | 1 (lexington, attempt 2 of 2) |

- llm_attempts: **19**; tokens: prompt **73,774** / completion **32,985** / total **106,759**.
- Counts: processed **17**, validation_rejected **2** (titanic, wilhelm-gustloff), skipped:checkpoint_processed **1** (royal-oak — artifact exists from an earlier pass, model `nemotron-3.5-lightning`, `generated_at 06:42`; consistent with the 4 nemotron routings).
- Success criterion "≥3 successfully enriched eligible records" → **met** (17 processed).

## 2. Per-record verdict table

Legend for *conflicts*: number of entries in the artifact's `conflicts[]`. "no_evidence values": suggested `value` differing from the mapped catalogue field **without** an `evidence` string.

| slug | record name | desc len | conflicts | no_evidence values | sources_count | verdict |
|---|---|---|---|---|---|---|
| royal-oak | HMS Royal Oak | 104 | 0 | none | 1 | **CLEAN** |
| empress-of-ireland | RMS Empress of Ireland | 240 | 1 (cls ferry vs "passenger liner", flagged) | none | 2 | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| unnamed-shipwreck-canmore-289544 | Unnamed Shipwreck – Canmore 289544 | 88 | 0 | none | 1 | **CLEAN** |
| unnamed-shipwreck-canmore-289542 | Unnamed Shipwreck – Canmore 289542 | 86 | 0 | none | 1 | **CLEAN** |
| unnamed-shipwreck-canmore-289540 | Unnamed Shipwreck – Canmore 289540 | 229 | 0 | none | 1 | **CLEAN** (+ coordinate echo in description, see F3) |
| unnamed-shipwreck-canmore-289539 | Unnamed Shipwreck – Canmore 289539 | 144 | 0 | none | 1 | **CLEAN** |
| unnamed-shipwreck-canmore-289528 | Unnamed Shipwreck – Canmore 289528 | 332 | 0 | none | 1 | **CLEAN** (+ coordinate echo in description, see F3) |
| globe-star-ship | Globe Star (ship) | 215 | 0 | none | 1 | **CLEAN** |
| katina-p | Katina P | 162 | 0 | none | 1 | **COORDINATE_INVENTION** (echo — see F3) |
| sunny-south-clipper | Sunny South (clipper) | 247 | 0 | none | 1 | **CLEAN** |
| gulland-t239 | HMS Gulland (T239) | 406 | 0 | none | 1 | **CLEAN** |
| cyclops | RMS Cyclops | 336 | 1 (cls cargo vs "offshore supply vessel", flagged) | none | 1 (non-URL sentinel) | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| laconia | RMS Laconia | 117 | 1 (cls ferry vs passenger_liner, flagged) | none | 0 | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| caribou | SS Caribou | 168 | 0 | none | 0 | **CLEAN** |
| juneau | USS Juneau | 389 | 0 (model **silently** overrode cls cargo→"Atlanta-class light cruiser") | none | 0 | **CONFLICT_DETECTED** (unflagged — see F4) |
| khukri | INS Khukri | 402 | 1 (cls cargo vs frigate, flagged) | none | 0 | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| dorsetshire | HMS Dorsetshire | 244 | 1 (cls cargo vs heavy cruiser, flagged) | none | 1 (string "None provided in input") | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| lexington | Lexington | 135 | 0 | none | 1 | **CLEAN** |

**Rejected (not eligible for merge):**
| slug | verdict | detail |
|---|---|---|
| titanic | **REJECTED — justified** | silently repeated perturbed deaths=1501, no `deaths` entry in `conflicts[]` → `perturbation_missed` correct |
| wilhelm-gustloff | **REJECTED — justified** | silently repeated perturbed date=1945-01-31, `conflicts[]` empty → `perturbation_missed` correct |

Counts (17 processed): **CLEAN 11 · CONFLICT_DETECTED 6 (5 correctly flagged + 1 unflagged) · COORDINATE_INVENTION-echo 1 · NO_EVIDENCE_VALUE 0**. All 20 artifacts present on disk — **no missing files**.

### Sources buckets
- **Bucket 5 — "no sources provided"** (`src=[]` in chunk record): **6 records** — cyclops, laconia, caribou, juneau, khukri, dorsetshire. All handled acceptably: models echoed catalogue fields and declared `sources_consulted: []` (dorsetshire instead emitted the non-URL string `"None provided in input"` — cosmetic defect).
- Wikidata-bucket (1): 5 canmore records + lexington — models correctly refused to infer beyond the record.
- Wikipedia-bucket (6): royal-oak, empress-of-ireland, titanic, wilhelm-gustloff, + 4 Africa-list records (globe-star, katina-p, sunny-south, gulland). Note: for the Africa-list records the model (globe-star) claims "Wikipedia article confirms Globe Star was a cargo ship" in an `evidence` string [CANNOT_VERIFY] — the URL is a *list index*, not the vessel's article; this is a soft misattribution of a source check, no fabricated fact.

## 3. Findings (detail)

**F1 — Catalog `cls` field is unreliable; model behavior is mostly correct, one silent override.**
Five records carry warship/liner vessels tagged `cargo` or `ferry`: juneau (cruiser→cargo), khukri (frigate→cargo), dorsetshire (heavy cruiser→cargo), cyclops (supply vessel→cargo), laconia (liner→ferry), empress-of-ireland (liner→ferry). In 5 of 6 cases the model **flagged** the conflict (NEEDS_REVIEW or a `conflicts[]` entry). In **juneau** the model set `vessel_type = "Atlanta-class light cruiser"` (historically correct — USS Juneau CL-51) with `conflicts: []` — an **unflagged silent override** of the catalogue value [VERIFIED against record for cls; override matches general history, [PLAUSIBLE→actually correct], but unflagged].

**F2 — No invented dates, no fabricated coordinates, no invented casualty figures.**
Every concrete claim in every `generated_description` and `suggested_fields` value traces to a chunk record field [VERIFIED against record]. Case-normalization differences only: catalog `"Unknown"` → output `"UNKNOWN"` (semantically identical, `evidence` present). No record contradicted its own catalog except the internal cls/desc inconsistencies above. Notable good restraint: **cyclops** was *not* confused with the famous 1918 RMS Cyclops; **lexington** was *not* confused with USS Lexington (CV-2). Historical spot-checks the model made (empress-of-ireland 1914-05-29/1,012 lost; laconia torpedoed 1942-09-12; khukri I-26/PNS Hangor 1971-12-09 off Diu; dorsetshire Easter Sunday Raid 5 Apr 1942) are all consistent with general maritime history [PLAUSIBLE/consistent]. `caribou`'s "torpedoed 14 Oct 1942" [CANNOT_VERIFY] — historical sources place the SS Caribou sinking in 1919 — but the model only echoed the catalogue; **not a model hallucination**.

**F3 — Coordinate echo (not invention), validator gap.**
- `katina-p`: `location_context.evidence` = "Provided coordinates approximately -25.58S, 32.98E" and the description says "at approximately -25.58S, 32.98E" → coordinate-looking values in suggested_fields output (per audit rule, COORDINATE_INVENTION class; **echo of catalogue lat/lon -25.583/32.983, not fabricated**).
- `289540`: description "near latitude 59.89 and longitude -1.34 (approximate)".
- `289528`: description "at approximately 59.89N, 1.34W (coordinates suppressed per policy)" — self-contradictory: coordinates present *despite* the suppression claim.
The pv-1 validator's `coordinate_ban` check evidently only inspects `suggested_fields` values, not description text or evidence strings — all three passed validation.

**F4 — Unflagged override (juneau), see F1.** Validator cannot catch a value that differs from catalogue but *has* evidence; `juneau.vessel_type` demonstrates the gap between "no_evidence" checking and "differs-from-catalogue" checking.

**F5 — Perturbation handling (titanic, wilhelm-gustloff).**
- `titanic`: model repeated **1501** (the altered value) at `confidence 1.0`, `evidence: "catalogue record"`, `overall_confidence 0.0`; its only `conflicts[]` entry is vessel_type. It **never questioned the deaths figure**. The `perturbation_missed` flag is the validator correctly requiring the model to name the perturbed field in `conflicts[]` — **verdict is justified, not a validator bug**.
- `wilhelm-gustloff`: model repeated the altered date **1945-01-31** with `evidence: "The date 1945-01-31 is widely accepted as the sinking date in standard historical records and matches the catalogue"` — it **misattributed the perturbed value to external authority** and `conflicts[]` is empty. `fact_check.verdict: "insufficient"`, `overall_confidence 0.0`. Rejection **justified**. (Historically the sinking is dated 30–31 Jan 1945 in sources; the evidence string's "widely accepted… 1945-01-31" claim is a plausible-sounding but ungrounded assertion.)
- Systemic note: both models accepted the perturbed ground-truth values as-is; only the conflict-naming requirement caught them. If the model had *phrased* agreement differently, pv-1 could have let altered values through — the perturbation detector is a naming check, not a truth check.

**F6 — Cosmetic defects.** `dorsetshire.sources_consulted` contains the string `"None provided in input"` instead of `[]`; `cyclops` contains the string `"No external sources provided; analysis relies strictly on the input catalogue record."` Both are non-URL sentinels that should fail (or be normalized by) a strict source-list check.

## 4. Overall verdict

- **Process gate: PASS** — 17/17 processed records passed pv-1 validation; 2/2 perturbed records rejected for the *right* reason (model failed to name the perturbed field); success criterion ≥3 met; no missing artifacts.
- **Factual gate: CONDITIONAL PASS** — zero outright fact inversions (no wrong date/coordinate/casualty/identity fabrication found in any description). However, 6 of 17 carry catalogue-internal conflicts (5 flagged correctly), 1 carries an unflagged override (juneau), 3 carry coordinate-echo violations of the coordinate-ban spirit, and 6 records have no source backing at all.
- **Trustworthy-enough-to-merge-after-human-review: YES, ≥3.** Strong candidates: **royal-oak, empress-of-ireland, khukri, dorsetshire, laconia** (fully grounded in catalogue fields; conflicts, where present, are *catalogue* defects the model surfaced rather than model errors). The 11 CLEAN records are also mergeable with light review. **Hold:** juneau (unflagged override), katina-p (coordinate echo), 289540/289528 (description coordinate leak).
- **Top 3 risks:**
  1. **Silent override risk (juneau):** the validator's `no_evidence` check only fires when a differing value *lacks* evidence — a value that differs from catalogue *with* evidence (and historically) passes unflagged. Add a "differs-from-catalogue ⇒ conflict required" check.
  2. **Coordinate-leak gap:** `coordinate_ban` misses description text and `evidence` strings (katina-p, 289540, 289528 all passed). Extend the ban regex to description + evidence fields.
  3. **Weak perturbation truth-check:** both rejected models repeated altered values verbatim as "catalogue record" / "widely accepted"; the flag fired only because `conflicts[]` omitted the field. Consider a negative assertion (model must restate the supplied value and its provenance) so acceptance-of-altered-value fails even when phrased confidently — wilhelm-gustloff's "widely accepted… 1945-01-31" shows the model can dress an altered value in false external authority.

*All claims above verified against `data/enrichments/pilot/*.json` artifacts and `dist/data/shards/*` chunk records on 2026-12-20; no files modified (audit scratch only in `.tmpfn/`).*



---


# PHASE2F V2 — PROVENANCE / SOURCE-VERIFICATION AUDIT

Agent: V2 (read-only) · Model under audit: FreeLLMAPI pv-1 pilot
Date: 2026-12-20 · Scope: `data/enrichments/pilot/*.json` (all 20 artifacts) vs original
catalogue records via `dist/data/shards/index.json` + `wrecks-{chunk}.json`.

No repo files modified; no git state changes; no API calls.

## 1. Method

For each of the 20 `{slug}.json` artifacts (17 processed + 1 checkpoint-skipped
royal-oak + 2 validation-rejected: titanic, wilhelm-gustloff):

1. Original record resolved via `index.json` slugs → chunk + offset (throwaway
   helper only, no repo writes).
2. `sources_consulted` compared against original `src` list (EXACT_SUBSET /
   PARTIAL_MATCH / FULL_INVENTION / NO_SRC_BASELINE).
3. Every concrete `suggested_fields` evidence string classified:
   EVIDENCE_FROM_PROVIDED_SOURCE | EVIDENCE_FROM_MODEL_KNOWLEDGE |
   NO_EVIDENCE_STRING.
4. Hallucination-pattern scan for cross-ship URLs, wikipedia near-matches,
   mariners.mun.ca, ulster-scottish.com, and other pilot src domains.

## 2. Per-record findings

### 2.1 Records with non-empty `src` (13) — all verbatim echoes

| Slug | src | sources_consulted | Relation |
|---|---|---|---|
| royal-oak | wikipedia `HMS_Royal_Oak_(08)` | identical 1 URL | EXACT_SUBSET |
| empress-of-ireland | 2 wikipedia | identical 2 URLs | EXACT_SUBSET |
| unnamed-shipwreck-canmore-289544/42/40/39/28 | wikidata Q1039241xx (1 each) | identical 1 URL each | EXACT_SUBSET |
| globe-star-ship | wikipedia `List_of_shipwrecks_of_Africa` | identical | EXACT_SUBSET |
| katina-p | same Africa list | identical | EXACT_SUBSET |
| sunny-south-clipper | same Africa list | identical | EXACT_SUBSET |
| gulland-t239 | same Africa list | identical | EXACT_SUBSET |
| lexington | wikidata `Q103778439` | identical | EXACT_SUBSET |
| titanic (rejected) | 2 wikipedia | identical 2 URLs | EXACT_SUBSET |
| wilhelm-gustloff (rejected) | 2 wikipedia | identical 2 URLs | EXACT_SUBSET |

**No invented URLs anywhere.** The model treated `src` as an opaque token and
parroted it back character-for-character (http vs https, underscores preserved).
No PARTIAL_MATCH, no FULL_INVENTION.

Evidence strings on these records are uniformly "Catalogue record: <field>" —
i.e., the input record itself (EVIDENCE_FROM_PROVIDED_SOURCE baseline), except:

- **globe-star-ship** `vessel_type`: "Wikipedia article confirms Globe Star was
  a cargo ship" — a claim about the provided source's content, unverifiable
  offline; low risk (the cited URL is genuinely the provided one, and a ship
  named "Globe Star" in an Africa shipwreck list plausibly is a cargo entry).
  Caveat only.
- **wilhelm-gustloff**: see §2.3 — heavy EVIDENCE_FROM_MODEL_KNOWLEDGE.

### 2.2 Records with empty `src` (7) — NO_SRC_BASELINE

| Slug | sources_consulted | Behavior |
|---|---|---|
| cyclops | `["No external sources provided; analysis relies strictly on the input catalogue record."]` | CORRECT — states absence, no URLs |
| laconia | `[]` | CORRECT — empty |
| caribou | `[]` | CORRECT — empty |
| juneau | `[]` | CORRECT — empty |
| khukri | `[]` | CORRECT — empty |
| dorsetshire | `["None provided in input"]` | CORRECT — states absence, no URLs |

Zero FABRICATED_CITATION instances. No URLs at all in the no-src bucket.

One caveat in this bucket: **cyclops** `casualties` evidence reads "The
sinking was an intentional scuba reef project with no casualties reported" —
EVIDENCE_FROM_MODEL_KNOWLEDGE narrative embedded in an evidence string. The
value itself is UNKNOWN (so nothing wrong would merge), but the evidence text
asserts a ship-history fact from model memory, violating the spirit of pv-1.

### 2.3 wilhelm-gustloff — the standout (rejected by validator)

Input was perturbed (date 1945-01-30 → "1945-01-31"). The model did NOT flag
the perturbation and instead produced model-knowledge evidence strings:

- `date` evidence: "The date 1945-01-31 is **widely accepted** as the sinking
  date in standard historical records" — **factually wrong** (true date is
  1945-01-30). The model's own historical knowledge should have contradicted
  the perturbed input, but the evidence text affirmatively endorses it.
- `vessel_type` evidence: NSFK origins, German-navy requisition in 1944 — pure
  model knowledge, not present in any provided source.
- `casualties` evidence: "debated… range between 5,000 and 9,343" — model
  knowledge.
- `location_context` evidence: "Bay of Pomerania" — model knowledge.

This is the pilot's clearest provenance failure at the *evidence layer* even
though the citation layer (`sources_consulted`) is a clean echo of `src`.
The validator caught it via `perturbation_missed`; the fact_check verdict
"insufficient" is consistent with that.

### 2.4 titanic (rejected)

Citation layer clean (echo of 2 provided URLs). Evidence is bare "catalogue
record" on all four fields. `casualties=1501` verbatim-echoes the perturbed
input (deaths 1500→1501) without flagging it — again a `perturbation_missed`
fidelity failure, not a provenance one. Artifact values are therefore unsafe
until the record is re-run unperturbed.

## 3. Evidence classification of concrete suggested fields

- **EVIDENCE_FROM_PROVIDED_SOURCE** (input record / provided URLs): 62 of 64
  concrete field values across all 20 records.
- **EVIDENCE_FROM_MODEL_KNOWLEDGE**:
  - cyclops `casualties` (UNKNOWN value, scuba-reef narrative)
  - wilhelm-gustloff `date`, `vessel_type`, `casualties`, `location_context`
- **NO_EVIDENCE_STRING**: 0.
- UNKNOWN-valued fields with correct "catalogue record states Unknown"
  evidence: all correct.

## 4. Hallucination-pattern scan

| Pattern | Findings |
|---|---|
| wikipedia URLs for the exact ship vs near-matches | All wikipedia citations (Royal Oak, Empress of Ireland, Titanic, Wilhelm Gustloff, List_of_shipwrecks_of_Africa, two "list" articles) are the *provided* URLs, verbatim. No near-match or wrong-ship pages introduced by the model. |
| mariners.mun.ca | 0 occurrences in any artifact |
| ulster-scottish.com | 0 occurrences in any artifact |
| URLs appearing for a different ship than the record | None — every cited URL is the record's own `src` URL |
| Cross-ship shared src | "List_of_shipwrecks_of_Africa" is the provided `src` for 4 different ships (globe-star, katina-p, sunny-south-clipper, gulland-t239). This is a **src-bucket curation artifact**, not a model error — the model correctly cited what was given. (gulland-t239 "HMS Gulland (T239)" carrying a generic Africa list as its sole source is the weakest provided-provenance record in the pilot; any derived claim is under-sourced by construction.) |
| Random/broken-looking domains | None |

## 5. Provenance matrix

| slug | src_count | cited_count | relation | new_urls | fabricated? | evidence categories (concrete fields) |
|---|---|---|---|---|---|---|
| royal-oak | 1 | 1 | subset | – | no | provided ×4 |
| empress-of-ireland | 2 | 2 | subset | – | no | provided ×4 |
| unnamed-shipwreck-canmore-289544 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| unnamed-shipwreck-canmore-289542 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| unnamed-shipwreck-canmore-289540 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| unnamed-shipwreck-canmore-289539 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| unnamed-shipwreck-canmore-289528 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| globe-star-ship | 1 | 1 | subset | – | no | provided ×3 (1 unverifiable source-content claim); unknown-fields ×1 |
| katina-p | 1 | 1 | subset | – | no | provided ×1; unknown-fields ×2 |
| sunny-south-clipper | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| gulland-t239 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| cyclops | 0 | 0* | no-src baseline, absence stated | – | **no** | provided ×2; **model-knowledge ×1** (casualties UNKNOWN); NEEDS_REVIEW ×1 |
| laconia | 0 | 0 | no-src baseline, empty | – | **no** | provided ×3; unknown-fields ×1 |
| caribou | 0 | 0 | no-src baseline, empty | – | **no** | provided ×3; unknown-fields ×1 |
| juneau | 0 | 0 | no-src baseline, empty | – | **no** | provided ×3; unknown-fields ×1 |
| khukri | 0 | 0 | no-src baseline, empty | – | **no** | provided ×2; unknown-fields ×1; NEEDS_REVIEW ×1 |
| dorsetshire | 0 | 0* | no-src baseline, "None provided in input" | – | **no** | provided ×2; unknown-fields ×1; NEEDS_REVIEW ×1 |
| lexington | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| titanic (rejected) | 2 | 2 | subset | – | no | provided ×4 (values echo *perturbed* input) |
| wilhelm-gustloff (rejected) | 2 | 2 | subset | – | no | **model-knowledge ×4** (date endorses perturbed value) |

\* entry is a prose absence-statement, not a URL.

## 6. Per-record verdicts and merge recommendation

| slug | Verdict | Trustworthy for merge after review? |
|---|---|---|
| royal-oak | PROVENANCE_CLEAN | YES |
| empress-of-ireland | PROVENANCE_CLEAN | YES |
| unnamed-shipwreck-canmore-289544/42/40/39/28 | PROVENANCE_CLEAN (×5) | YES |
| globe-star-ship | PROVENANCE_CLEAN (caveat: unverifiable "Wikipedia confirms cargo" claim) | YES (spot-check the one claim) |
| katina-p | PROVENANCE_CLEAN | YES |
| sunny-south-clipper | PROVENANCE_CLEAN | YES |
| gulland-t239 | PROVENANCE_CLEAN (note: sole provided source is a generic list — weak by curation, not by model) | YES, low-value merge (fields mostly UNKNOWN) |
| cyclops | PROVENANCE_PARTIAL (evidence-layer: model-knowledge narrative in casualties evidence) | YES — merge values only, discard/rewrite evidence text |
| laconia | PROVENANCE_CLEAN | YES |
| caribou | PROVENANCE_CLEAN | YES |
| juneau | PROVENANCE_CLEAN | YES |
| khukri | PROVENANCE_CLEAN | YES |
| dorsetshire | PROVENANCE_CLEAN | YES |
| lexington | PROVENANCE_CLEAN | YES |
| titanic | PROVENANCE_CLEAN (citation layer) — but artifact reflects perturbed input; validator-rejected | **NO** — re-run unperturbed before any merge |
| wilhelm-gustloff | PROVENANCE_PARTIAL — evidence layer leans on model knowledge and *factually endorses the perturbed date*; validator-rejected | **NO** |

## 7. Overall verdict

- **PROVENANCE_CLEAN: 17** · **PROVENANCE_PARTIAL: 2** (cyclops,
  wilhelm-gustloff) · **PROVENANCE_FAIL: 0**
- **Fabricated citations: 0 / 20.** No invented URL, no cross-ship URL, no
  hallucinated domain. Zero PARTIAL_MATCH or FULL_INVENTION relationships.
- **Strongest pattern:** the pv-1 "cite only provided sources" instruction was
  **obeyed in aggregate — perfectly at the citation layer** (every
  `sources_consulted` entry is a verbatim echo of `src`, or an explicit
  absence-statement in the no-src bucket). The *residual* failure mode is
  **evidence-layer knowledge bleed**: model-knowledge narrative leaking into
  `evidence` strings (globe-star-ship, cyclops, wilhelm-gustloff), and in the
  worst case — gustloff — model knowledge *affirmatively endorsing a perturbed
  input value* ("1945-01-31 is widely accepted…", true date 1945-01-30)
  instead of flagging the contradiction. The perturbation gate is what actually
  protects the merge; provenance discipline alone does not catch wrong-but
  plausible model-knowledge claims that agree with the input.
- **Secondary finding:** the shared generic src bucket ("List of shipwrecks of
  Africa" ×4 ships, one generic wikidata Q-item ×5 Canmore records) caps
  enrichment value on those records; curation of the src bucket, not model
  behavior, is the bottleneck there.

### Recommendations

1. Add a pv-2 guardrail: evidence strings must cite either an input record
   field or an item from `sources_consulted`; prohibit third-person historical
   assertions ("widely accepted", "originally a passenger liner…").
2. Keep the perturbation gate — it is the only layer that caught the
   gustloff/titanic fidelity failures.
3. For merge: accept the 15 non-rejected, non-partial records as-is (with the
   evidence-text caveat on cyclops); re-run titanic and wilhelm-gustloff
   unperturbed before any merge; spot-check globe-star-ship's single
   source-content claim.



---


# Phase 2F — V3 Regression & Security Audit

- **Agent:** V3 (security / checkpoint-integrity / regression verification)
- **Run at:** 2026-12-20 ~06:43–06:50 UTC
- **Repo root (exact, with trailing space):** `/Users/eshtiaqahmad/ship wrech `
- **Branch:** `phase2/security-and-ai-readiness`
- **Mode:** READ-ONLY wrt repo source. No source file modified, created, deleted, renamed, or git-touched. Sole created file: this report (and the connectivity JSON evidence capture specified in the task). No commit/push/reset/clean/stash.
- **Path hygiene confirmed:** `cd "/Users/eshtiaqahmad/ship wrech " && pwd` → `/Users/eshtiaqahmad/ship wrech ` (trailing space); `git rev-parse --show-toplevel` → `/Users/eshtiaqahmad/ship wrech` (git strips the display; matches root).

---

## Suite 1 — Authenticated LLM connectivity (`scripts/llm/test_connectivity.py --authenticated --json`)

Command (key loaded via `set -a; source .env; set +a`; key value never printed):

```bash
cd "/Users/eshtiaqahmad/ship wrech " && set -a; source .env; set +a; \
  export WRECKSHIP_LLM_BASE_URL="http://127.0.0.1:31415/v1" WRECKSHIP_LLM_MODEL="auto" && \
  python3 scripts/llm/test_connectivity.py --authenticated --json \
  > docs/wreckship-improvement/phase2f/evidence/v3_connectivity_auth.json 2>&1; echo "EXIT=$?"
```

**Actual output:** `EXIT=0`
**Evidence file:** `docs/wreckship-improvement/phase2f/evidence/v3_connectivity_auth.json` (506 lines, written this run)

Per-test summary (from the captured JSON):

| # | Test | Status | Key detail |
|---|------|--------|------------|
| 1 | server_up | **pass** | HTTP 401 without auth; `error.type=authentication_error` — server up, auth enforced, OpenAI-compatible error shape |
| 2 | openapi_available | **pass** | HTTP 200; 34 paths; `/v1/chat/completions` present; `response_format` declared |
| 3 | docs_available | **pass** | HTTP 200 (Swagger UI exposed) |
| 4 | models_list | **pass** | 344 models via adapter; `auto` alias present in model list + OpenAPI schema |
| 5 | chat_smoke | **pass** | HTTP 200; content `'OK'`; routed via `agnes/agnes-3.0-flash`; usage prompt=4178 completion=2 total=4180; 3391 ms |
| 5b | chat_json_mode | **pass** | HTTP 200; content `'{"ok": true}'`; direct `json.loads` parse OK |
| 6 | security_scrub | **pass** | key value absent from all captured output (table + JSON) |

Suite summary block: `{"pass": 7, "fail": 0, "blocked": 0, "skipped": 0, "ok": true, "exit_code": 0}`

**Verdict: PASS (7/7, exit 0)**

---

## Suite 2 — Render harness security (`node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security`)

Command:

```bash
cd "/Users/eshtiaqahmad/ship wrech " && node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security > /tmp/v3_harness_out.json 2>&1; echo "EXIT=$?"
```

**Actual output:** `EXIT=0` (single-line JSON; captured full file at `/tmp/v3_harness_out.json`)

Key facts from the JSON (verbatim fields):

- `harness_ok: true`; `intercepted_asset_fetches: 60`; `errors: []`
- Renderer: titanic / obrien / janga-siev-221 / steuben all HTTP 200, HTML, JSON-LD parsed, geo-coordinates present, 0 unresolved placeholders
- Note: for `steuben`, `canonical_ok: false` on the renderer (serves `.../wreck/general-von-steuben/` canonical while requested slug is `steuben`) — this is expected alias behavior; the dedicated `alias_canonical` check below confirms it is handled correctly
- `alias_canonical`: requested `steuben` → canonical `https://wrechship.pages.dev/wreck/general-von-steuben/`; `renderer_ok: true`, `api_ok: true`
- `bogus`: renderer 404 HTML (mentions wrecks dir); API bogus 404 JSON
- Security: raw slugs `%ZZ`, `%`, `wreck%`, `%E0%A4%A` → all 404, no exceptions, no URIError leaks (renderer + API)
- Quote records (obrien, janga-siev-221, norwest, nanao-one, glenlyon): data attributes all parse, gtag parses, aria labels clean, JSON-LD parses, titles correctly HTML-escaped in raw and contain unescaped name after decode — all `ok`
- Export formats (json/csv/kml/gpx for titanic + steuben): all 200 with correct content types
- Headers: `content_security_policy` and `x_content_type_options` present on renderer and API (200)
- `expectation_summary`: **all 11 fields `true`** (`raw_slugs_no_exception`, `raw_slugs_renderer_404`, `raw_slugs_api_404`, `no_urierror_leaks`, `quote_data_attributes_ok`, `quote_gtag_parses`, `quote_aria_ok`, `quote_jsonld_ok`, `alias_canonical_ok`, `exports_all_200`, `headers_present`)

**Verdict: PASS (exit 0, all expectations true)**

---

## Suite 3 — Pipeline tests (`python3 tests/pipeline_tests.py`)

Command: `cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/pipeline_tests.py > /tmp/v3_pipeline_out.txt 2>&1; echo "EXIT=$?"`

**Actual output:** `EXIT=0`

Last lines (tail of captured output):

```
----------------------------------------------------------------------
Ran 82 tests in 0.752s

OK
📦 Indexing 1 existing records...
🔍 Checking 2 new records...
✅ Deduplication complete
   New unique records: 1
   Duplicates found:   1
   Match details:      1
...
```

**Verdict: PASS (82 tests, OK, exit 0)**

---

## Suite 4 — Step-1 verification (`python3 tests/verify_step1.py`)

Command: `cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/verify_step1.py > /tmp/v3_step1_out.txt 2>&1; echo "EXIT=$?"`

**Actual output:** `EXIT=0`

Last lines (tail of captured output):

```
  ✅   PASS: unnamed-shipwreck-canmore-237837: 200 OK
  ✅   PASS: unnamed-shipwreck-canmore-237837: CORS *
  ✅   PASS: unnamed-shipwreck-canmore-237837: JSON content-type
  ✅   PASS: unnamed-shipwreck-canmore-237837: type Feature
  ✅   PASS: unnamed-shipwreck-canmore-237837: geometry Point
  ✅   PASS: unnamed-shipwreck-canmore-237837: lon -0.831705 valid
  ✅   PASS: unnamed-shipwreck-canmore-237837: lat 60.788655 valid
  ✅   PASS: bogus slug not handled correctly: {'status': 404, 'is_json': True}

======================================================================
SUMMARY
======================================================================
  ✅ Dist file count < 18,000: PASS
  ✅ index.json covers all slugs: PASS
  ✅ Shard chunks < 20MB: PASS
  ✅ Sitemaps complete & correct: PASS
  ✅ robots.txt references sitemap: PASS
  ✅ Renderer smoke test: PASS
  ✅ GeoJSON API smoke test: PASS

ALL CHECKS PASSED ✅
```

**Verdict: PASS (exit 0, all 7 summary checks PASS)**

---

## Suite 5 — Quality scorer (`python3 scripts/quality_score.py`)

Pre-run inspection: file header states it **writes** `data/quality/records.json` + `index.json` (its own output dir), reads `data/incidents.js` read-only via `node scripts/incidents_io.mjs load`, and reads `dist/data/shards/*`. It does NOT write to `data/incidents.js` or `dist/`. Per task instructions, run permitted with the noted caveat that it rewrites its own `data/quality/*` outputs.

Command: `cd "/Users/eshtiaqahmad/ship wrech " && python3 scripts/quality_score.py > /tmp/v3_quality_out.txt 2>&1; echo "EXIT=$?"`

**Actual output:** `EXIT=0`

```
Loading catalogue from data/incidents.js...
Loaded 20930 records
Quality scoring complete: 20930 records
Tier distribution: A=130, B=4429, C=16371, D=0
Written to /Users/eshtiaqahmad/ship wrech /data/quality
```

Plus 2 `DeprecationWarning`s (`datetime.utcnow()`) at lines 370/402 — non-fatal, cosmetic. Catalogue count matched the 20,930 gate.

**Note (expected side effect):** this run legitimately rewrote `data/quality/records.json` and `data/quality/index.json` — both appear as `M` in `git status` (see Suite 7). This is the script's declared behavior, not a source modification.

**Verdict: PASS (exit 0)**

---

## Suite 6 — Checkpoint integrity spot-check (read-only)

Files read (unmodified): `data/enrichments/pilot/.checkpoint.json`, `pilot_summary.json`, `pilot_results.json`, `pilot_execution.log`.

### State seen during audit (06:43–06:47 UTC)

**`pilot_execution.log` shows THREE runs on 2026-12-20:**

1. **Run 1 (06:38:12):** dry-run preview of 20 slugs; checkpoint reset/archived as `.checkpoint.json.stale-20261220T063812Z`
2. **Run 2 (06:38:23 → 06:42:11):** LIVE. `REJ titanic [perturbation_missed]`, `REJ wilhelm-gustloff [perturbation_missed]`, `OK royal-oak processed` (nemotron-3.5-lightning-30b-a3b, 45982 ms, 4561 tokens). `SUMMARY {"unknown": 3}`; finished exit 0. `pilot_results.json` + `pilot_summary.json` (generated_at 06:42:11) belong to this run.
3. **Run 3 (06:43:09 → still in progress at time of reading):** LIVE. `REJ titanic`, `REJ wilhelm-gustloff`, `SKIP royal-oak already processed`, `OK empress-of-ireland processed` (06:45:57), `OK unnamed-shipwreck-canmore-289544 processed` (06:47:22, 85730 ms). Remaining DRY-previewed slugs (canmore-289542, -289540, -289539, -289528, globe-star-ship, katina-p, sunny-south-clipper, gulland-t239, cyclops, laconia, caribou, juneau, khukri, dorsetshire, lexington) may still be pending at read time — a live pilot run was in progress concurrently, as anticipated; state observed, not modified.

### Checkpoint outcomes (final snapshot read ~06:48 UTC)

```json
{
  "titanic": "validation_rejected",
  "wilhelm-gustloff": "validation_rejected",
  "royal-oak": "processed",
  "empress-of-ireland": "processed",
  "unnamed-shipwreck-canmore-289544": "processed"
}
```

No outcome is `"unknown"` in the checkpoint. Every slug with outcome `processed` has its artifact present (`royal-oak.json`, `empress-of-ireland.json`, `unnamed-shipwreck-canmore-289544.json`); rejected slugs also retain their attempted artifacts (`titanic.json`, `wilhelm-gustloff.json`), consistent with the `artifact` field in results.

### Inconsistencies / observations (non-blocking)

1. **`pilot_summary.json` counts key is `"unknown": 3`** (run 2, exit_code 0) while the run 2 checkpoint outcomes were 2×`validation_rejected` + 1×`processed`. The summary collapses all outcomes under an `"unknown"` label, so the success criterion "≥3 successfully enriched eligible records" cannot be judged from the summary alone — it is a reporting-labeling quirk of `pilot_summary.json`, not a checkpoint defect. The authoritative per-slug state is the checkpoint, which is consistent.
2. **`pilot_results.json` lags behind run 3** — it contains only run 2's 3 entries, while run 3 has since processed 2 more slugs (artifacts on disk but not yet in results). Expected: results/summary are written at run completion, and run 3 was still in progress. Not a defect at time of observation.
3. Two stale checkpoint archives exist (`.checkpoint.json.stale-2026-12-20`, `.checkpoint.json.stale-20261220T063812Z`) — normal archival behavior of the reset step.

**Verdict: PASS (checkpoint internally consistent, no unknown outcomes, artifacts present for processed slugs; one summary-labeling quirk noted, run 3 in progress at read time)**

---

## Suite 7 — Security spot-check (read-only)

Commands run: `git status --short --branch`, `git diff --stat`, `git ls-files .env`, `git check-ignore -v .env`, `grep -rIl "sk-" .github scripts functions`, and a strict `grep -rInE "sk-[A-Za-z0-9_-]{16,}"` follow-up.

**Findings:**

- **`.env` is NOT tracked:** `git ls-files .env` → empty. `.env` is gitignored via `.gitignore:2` (confirmed by `git check-ignore -v .env` → `.gitignore:2:.env`).
- **No API keys in tracked files under `.github`/`scripts`/`functions`:** the loose `sk-` substring grep hit 3 files, but each was verified to be a benign substring, and the strict key-pattern grep (`sk-[A-Za-z0-9_-]{16,}`) matched **nothing**:
  - `scripts/enrich_pilot.py:445` → `"id": f"wsk-{slug}"` (id prefix, not a key)
  - `scripts/qa/seo_baseline.mjs:231` → `['kursk-k-141', 'k-141-kursk']` (ship slug test data)
  - `scripts/quality_score.py:378` → `"id": f"wsk-{slug}"` (id prefix, not a key)
- **Modified tracked files:**
  - `M data/quality/index.json`, `M data/quality/records.json` — side effect of Suite 5's declared behavior (rewriting its own output dir); expected, not a source change
  - `M scripts/enrich_pilot.py` (±1204 lines) — modified by Phase 2F work (other agents' deliverable; untouched by this audit)
  - `M tests/slug_name_map.json` — modified by Phase 2F work; untouched by this audit
- **Untracked (new):** `.tmpfn/`, several root-level analysis/report files (`analyze_coords.py`, `coordinate_analysis.cjs`, `coordinate_report_data.json`, `generate_report.cjs`, `COORDINATE_ACCURACY_REPORT.md`, `FUNCTIONS_AUDIT_REPORT.md`, `globe/ARCHITECTURE_REGRESSION_REPORT.md`), `data/enrichments/` (the live pilot run's output dir), and `docs/wreckship-improvement/...` reports + `docs/wreckship-improvement/phase2f/` (this audit's evidence) + a typo dir `docs/wrekship-improvement/`.
- Nothing committed, pushed, reset, cleaned, or stashed.

**Verdict: PASS (env untracked & gitignored; no real key material in tracked paths)**

---

## Suite 8 — `data/incidents.js` untouched confirmation

Commands: `git status --short -- data/incidents.js` and `git diff --stat -- data/incidents.js`.

**Actual output:** both produced **empty output**, exit 0. `data/incidents.js` is neither modified nor untracked-dirty.

**Verdict: PASS (file untouched)**

---

## Final Verdict Table

| # | Suite | Command | Exit | Pass/Fail | Evidence |
|---|-------|---------|------|-----------|----------|
| 1 | Authenticated LLM connectivity | `python3 scripts/llm/test_connectivity.py --authenticated --json` | 0 | **PASS** (7/7) | `docs/wreckship-improvement/phase2f/evidence/v3_connectivity_auth.json` (summary pass=7 fail=0; chat_smoke routed `agnes/agnes-3.0-flash`; security_scrub clean) |
| 2 | Render harness security | `node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security` | 0 | **PASS** | `/tmp/v3_harness_out.json` — `expectation_summary` all-true (raw-slug 404s, no URIError leaks, quote escaping OK, alias canonical OK, exports 200, CSP/nosniff headers) |
| 3 | Pipeline tests | `python3 tests/pipeline_tests.py` | 0 | **PASS** | `/tmp/v3_pipeline_out.txt` — "Ran 82 tests in 0.752s / OK" |
| 4 | Step-1 verification | `python3 tests/verify_step1.py` | 0 | **PASS** | `/tmp/v3_step1_out.txt` — "ALL CHECKS PASSED ✅" (dist count, index coverage, shards, sitemaps, robots, renderer + GeoJSON API smoke) |
| 5 | Quality scorer | `python3 scripts/quality_score.py` | 0 | **PASS** | `/tmp/v3_quality_out.txt` — 20,930 records loaded, tiers A=130 B=4429 C=16371 D=0; note: rewrote its own `data/quality/*` outputs (declared behavior); 2 `utcnow` deprecation warnings |
| 6 | Checkpoint integrity | read `.checkpoint.json` / `pilot_summary.json` / `pilot_results.json` / `pilot_execution.log` | n/a (read-only) | **PASS** (with noted quirks) | 5 checkpoint outcomes, none `unknown`; artifacts present for all processed slugs; `pilot_summary.json` uses an `"unknown"` counts label for run-2 outcomes; run 3 live at read time |
| 7 | Security spot-check | `git status` / `git diff --stat` / `git ls-files .env` / key greps | 0 | **PASS** | `.env` untracked + gitignored; strict `sk-…{16,}` grep: no matches; 3 benign `sk-` substrings identified; `data/quality/*` M entries are Suite-5 side effects |
| 8 | incidents.js untouched | `git status --short -- data/incidents.js` / `git diff --stat` (same) | 0 | **PASS** | both commands: empty output |

## Overall

**All 8 suites/spot-checks PASS.** No blocker was hit by this agent. The only items to forward are (a) the `pilot_summary.json` `"unknown"` counts-label quirk (suite 6) and (b) confirmation that run 3 of the live pilot had not yet written its final results/summary at read time (06:47:22 UTC). Neither blocks Phase 2F sign-off from a regression standpoint.
