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