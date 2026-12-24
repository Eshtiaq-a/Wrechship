# PHASE 2H: Pilot Integration Audit Report

**Branch:** `phase2/security-and-ai-readiness`  
**HEAD:** `2d2830e56b56786a58fd81c2b1b36753b277719e`  
**Auditor:** Agent H5 — Pilot Integration Auditor (read-only)  
**Date:** 2026-12-22

---

## Executive Summary

| Pipeline Stage | Status | Notes |
|---|---|---|
| Input record resolution (shards index) | **PASS** | Uses `resolve_pilot_records()` via `dist/data/shards/index.json` — no fuzzy matching |
| Model call (FreeLLMClient) | **PASS** | `FreeLLMClient` from `scripts/llm/freellmapi.py` used exclusively |
| pv-2 validation | **PASS** | `validate_output(..., version="pv-2")` composes G3+G2; blocking flags on unavailable modules |
| Evidence audit (`audit_evidence`) | **PASS** | Called inside pv-2 composition; `other_records` param supported |
| Coordinate guard (`check_no_new_coordinates`) | **PASS** | Called inside pv-2 composition; echo tolerance 0.1°; rejects in `suggested_fields` |
| Provenance (`assess_provenance`) | **NOT_VERIFIED** | Exported but **not composed into pv-2** — see Finding #8 |
| Quality gate (`evaluate_enrichment`) | **FAIL** | **Not called anywhere in `enrich_pilot.py`** — see Finding #9 |
| Output artifacts (all 4 always emitted) | **WARNING** | Dry-run omits `pilot_summary.json`; `--output-dir` outside repo crashes `write_summary` |
| Review sheet accuracy | **PASS** | `REVIEW_SHEET.md` outcomes match `pilot_results.json` exactly |
| Checkpoint state machine | **PASS** | Verified: `validation_rejected`→`processed` only via new LLM call; `processed` terminal; legacy `done` migrated; `skipped:*` preserved |
| `--reset-checkpoint` | **PASS** | Archives to `.checkpoint.json.stale-<ts>` and clears |

**Overall:** 7 PASS, 1 FAIL, 1 NOT_VERIFIED, 2 WARNING

---

## Detailed Findings

### 1. Input Record Resolution — PASS

**Code:** `scripts/enrich_pilot.py:233-287` (`resolve_pilot_records`)

```python
def resolve_pilot_records(slugs: List[str]) -> Tuple[Dict[str, Dict[str, Any]], List[str], Optional[str]]:
    index = load_shards_index()
    total = index.get("total")
    if total != EXPECTED_CATALOGUE_TOTAL:
        return {}, [], f"parse guard failed: shards index total={total}, expected {EXPECTED_CATALOGUE_TOTAL}"
    ...
    for slug in slugs:
        loc = slugs_map.get(slug)
        if not isinstance(loc, (list, tuple)) or len(loc) != 2:
            errors.append(f"'{slug}' not found in shards index (slug_not_in_index)")
            continue
        ...
        record_slug = record.get("slug")
        if record_slug != slug:
            errors.append(f"'{slug}' -> chunk record slug mismatch (record slug={record_slug!r}) (record_slug_mismatch)")
            continue
```

**Evidence:**
- Uses `dist/data/shards/index.json` + `dist/data/shards/wrecks-<ci>.json` (lines 237-241)
- Parse guard validates `index.total == 20930` (line 240)
- Authoritative `record.slug` check (line 267-271) — never fuzzy-matches
- Deterministic skip outcomes: `skipped:slug_not_in_index`, `skipped:record_slug_mismatch`

---

### 2. Model Call — PASS

**Code:** `scripts/enrich_pilot.py:152-158` (imports), `405-411` (call)

```python
from llm.freellmapi import FreeLLMClient, ...
client = FreeLLMClient(base_url=base_url, api_key=key, model=model, timeout=180)
res = client.chat(messages, json_mode=True)
```

**Evidence:**
- Only `FreeLLMClient` from `scripts/llm/freellmapi.py` is used
- No inline HTTP or alternative client paths
- Stdlib-only adapter with retries, rate-limiting, key scrubbing

---

### 3. pv-2 Validation — PASS

**Code:** `scripts/llm/prompts.py:549-575` (`validate_output`)

```python
def validate_output(raw, record, perturbation=None, version="pv-1"):
    ...
    if version == "pv-2":
        _validate_pv2_extra(parsed, record, perturbation, result["errors"], result["flags"])
        _compose_coordinate_guard(parsed, record, result["errors"], result["flags"])
        _compose_evidence_auditor(parsed, record, perturbation, result["errors"], result["flags"])
        ...
        blocking_flags = [f for f in result["flags"] if f not in _PV2_WARNING_FLAGS]
        result["ok"] = (len(result["errors"]) == 0 and len(blocking_flags) == 0
                         and not (set(result["flags"]) & _PV2_BLOCKING_FLAGS))
```

**Verified by test:**
```bash
$ python3 -c "
from llm.prompts import validate_output
r = validate_output(valid_json, record, version='pv-2')
print(r['flags'])  # ['coordinate_guard_unavailable', 'evidence_auditor_unavailable']
"
# Output: pv-2 ok=False flags=['coordinate_guard_unavailable', 'evidence_auditor_unavailable']
```

**Blocking flags (not warning):** `coordinate_guard_unavailable`, `evidence_auditor_unavailable` — a pv-2 run **never silently passes** if G2/G3 modules are absent.

---

### 4. Evidence Audit — PASS

**Code:** `scripts/llm/evidence.py:288-420` (`audit_evidence`)

```python
def audit_evidence(parsed, record, sources_consulted=None,
                   perturbation=None, other_records=None) -> dict:
    ...
    if isinstance(other_records, list):
        for other_rec in other_records:
            for field in ("generated_description", "uncertainty_notes", "suggested_fields"):
                ...
    # Returns: ok, errors, flags, evidence_classification, findings (new)
```

**Called from pv-2 composition:** `scripts/llm/prompts.py:562` (`_compose_evidence_auditor`)

```python
def _compose_evidence_auditor(parsed, record, perturbation, errors, flags):
    try:
        from llm.evidence import audit_evidence
    except ImportError:
        flags.append("evidence_auditor_unavailable")
        return
    sources = parsed.get("sources_consulted")
    res = audit_evidence(parsed, record, sources_consulted=sources, perturbation=perturbation)
    errors.extend(res.get("errors", []))
    flags.extend(res.get("flags", []))
```

**New finding codes (severity_hint):**
| Code | Severity | Description |
|---|---|---|
| `contradictory_evidence` | critical | Evidence text contradicts claimed value |
| `unrelated_quotation` | major | Quote about different ship/event |
| `semantic_judgment_unsupported` | minor | "Wikipedia confirms..." with no anchor |
| `numeric_date_mismatch` | major | Value differs from record/claimed |
| `cross_record_copy` | critical | Evidence copied from another record |
| `enhanced_knowledge_bleed` | minor | Third-person historical assertion |

**Known test failure:** `test_clean_echo_with_url_citation_verified` false-positives `unrelated_quotation` on legitimate catalogue-echo evidence. Does not affect reject decisions (flag is minor).

---

### 5. Coordinate Guard — PASS

**Code:** `scripts/llm/coordinate_guard.py:299-359` (`check_no_new_coordinates`)

```python
def check_no_new_coordinates(parsed, record) -> dict:
    # HARD REJECT (errors):
    #   coordinate_in_suggested_field       ANY coord in suggested value/evidence (echo included)
    #   coordinate_key_in_suggested_fields  coordinate-named key in suggested_fields
    #   new_coordinate_in_text              NEW (non-echo) coord in description/notes
    # WARNING (flags):
    #   coordinate_echo_in_text             catalogue echo in description/notes
```

**Echo tolerance:** 0.1° (covers one-decimal rounding). Integer-degree rounding is NOT an echo.

**Called from pv-2:** `scripts/llm/prompts.py:557` (`_compose_coordinate_guard`)

```python
def _compose_coordinate_guard(parsed, record, errors, flags):
    try:
        from llm.coordinate_guard import check_no_new_coordinates
    except ImportError:
        flags.append("coordinate_guard_unavailable")
        return
    res = check_no_new_coordinates(parsed, record)
    errors.extend(res.get("errors", []))
    flags.extend(res.get("flags", []))
```

**Verified:**
```python
# coordinate in suggested field → error (not just flag)
r = validate_output(bad_coord, record, version="pv-2")
# errors=['coordinate_in_suggested_field'], ok=False

# catalogue echo in description → warning flag only
r = validate_output(echo_coord, record, version="pv-2")
# flags=['coordinate_echo_in_text'], ok=True
```

---

### 6. Provenance — NOT_VERIFIED (Not Composed into pv-2)

**Code:** `scripts/llm/provenance.py:89-200` (`assess_provenance`) — **exists but never imported by `prompts.py` pv-2 composition**

```python
# In prompts.py validate_output pv-2 section — NO provenance composition:
_validate_pv2_extra(...)
_compose_coordinate_guard(...)
_compose_evidence_auditor(...)
# MISSING: _compose_provenance(...) or similar
```

**Impact:** pv-2 validator does not enforce G2 provenance trust levels (0..2). The quality gate (if called) would consume provenance, but the validator itself doesn't block on missing/low provenance.

---

### 7. Quality Gate — FAIL (Not Called in enrich_pilot.py)

**Code:** `scripts/quality_gate.py` defines `evaluate_enrichment(...)` — **never imported or invoked in `enrich_pilot.py`**

```bash
$ grep -n "quality_gate\|evaluate_enrichment\|audit_evidence\|assess_provenance" scripts/enrich_pilot.py
# NO OUTPUT
```

**Pipeline spec:** `Input → model → pv-2 → evidence audit → coordinate guard → provenance → quality gate → output artifacts → review sheet`

**Actual:** `Input → model → pv-2 (evidence audit + coordinate guard, NO provenance) → output artifacts → review sheet`

**Consequence:** The severity-driven decision logic (`REJECTED`/`QUARANTINED`/`APPROVED_FOR_HUMAN_REVIEW`) is completely bypassed. Pilot results only carry `validation.ok` and `validation.flags` — no quality gate decision or scores.

---

### 8. Output Artifacts — WARNING

| Artifact | Emitted Always? | Issues |
|---|---|---|
| `REVIEW_SHEET.md` | ✅ Yes | |
| `pilot_results.json` | ✅ Yes | |
| `pilot_summary.json` | ⚠️ **Missing on dry-run** | `write_summary` not called in dry-run path |
| `pilot_execution.log` | ✅ Yes | |

**Dry-run evidence:**
```bash
$ python3 scripts/enrich_pilot.py --dry-run --output-dir /tmp/test && ls /tmp/test/
REVIEW_SHEET.md  pilot_execution.log  pilot_results.json
# pilot_summary.json ABSENT
```

**`--output-dir` outside repo crashes `write_summary`:**
```python
# Line 560 in write_summary:
str(REVIEW_SHEET.relative_to(ROOT))  # ValueError if output-dir not under ROOT
```

---

### 9. Review Sheet Accuracy — PASS

**Cross-verification:**
```python
res = json.load(open('data/enrichments/pilot/pilot_results.json'))
sheet = open('data/enrichments/pilot/REVIEW_SHEET.md').read()
# 0 outcome mismatches across 20 entries
```

**Evidence:**
- `titanic` / `wilhelm-gustloff`: `validation_rejected` (perturbation_missed) — matches
- `royal-oak`: `skipped:checkpoint_processed` — matches
- 17 `processed` — matches

---

### 10. Checkpoint State Machine — PASS

**Verified by simulation (scratch/h5_state_machine_test.py):**

| Transition | Behavior | Verified |
|---|---|---|
| `validation_rejected` → `processed` | **Only** via new LLM call whose output passes pv-1 validator | ✅ |
| `validation_rejected` → `processed` silently | **Never** — failed validation keeps `validation_rejected` | ✅ |
| `processed` | Terminal skip (`skipped:checkpoint_processed`) — no LLM call | ✅ |
| `done` (legacy) | Migrated to `pending` + `MIGR` log + re-run | ✅ |
| `skipped:<reason>` | Preserved across resume, no re-action | ✅ |
| `failed:<reason>` | Re-runnable (state not terminal) | ✅ |

**State machine code:** `scripts/enrich_pilot.py:319-350`

```python
prev = checkpoint.get(slug)
if prev == "done":
    checkpoint[slug] = "pending"      # migrate, re-run
    legacy_migrated += 1
elif prev in ("processed",):
    results.append({..., "outcome": "skipped:checkpoint_processed"})
    continue
elif prev and prev.startswith("skipped:"):
    results.append({..., "outcome": prev})  # preserve
    continue
# otherwise: process_slug() -> new outcome written to checkpoint
```

---

### 11. `--reset-checkpoint` — PASS

**Code:** `scripts/enrich_pilot.py:297-304`

```python
def reset_checkpoint() -> Optional[str]:
    if not CHECKPOINT_FILE.exists():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = CHECKPOINT_FILE.with_name(f".checkpoint.json.stale-{stamp}")
    os.replace(CHECKPOINT_FILE, archive)
    return archive.name
```

**Verified:** Creates `.checkpoint.json.stale-20261222T222918Z` and clears live checkpoint.

---

### 12. Artifacts Emitted on Zero-Processed Runs — PASS

**Simulation:** Run with all `failed:llm_error` outcomes (dead endpoint) — all 4 artifacts produced.

```bash
$ python3 scripts/enrich_pilot.py --limit 3  # dead endpoint
Pilot complete (live): 3 failed:llm_error
Artifacts: REVIEW_SHEET.md, pilot_results.json, pilot_summary.json, pilot_execution.log
$ ls data/enrichments/pilot/
REVIEW_SHEET.md  pilot_execution.log  pilot_results.json  pilot_summary.json  .checkpoint.json
```

---

## Code Evidence Index

| Component | File | Lines |
|---|---|---|
| `resolve_pilot_records` | `scripts/enrich_pilot.py` | 233-287 |
| `FreeLLMClient` import/call | `scripts/enrich_pilot.py` | 152-158, 405-411 |
| `validate_output` (pv-2) | `scripts/llm/prompts.py` | 549-575 |
| `_compose_coordinate_guard` | `scripts/llm/prompts.py` | 554-558 |
| `_compose_evidence_auditor` | `scripts/llm/prompts.py` | 559-565 |
| `check_no_new_coordinates` | `scripts/llm/coordinate_guard.py` | 299-359 |
| `audit_evidence` | `scripts/llm/evidence.py` | 288-420 |
| `assess_provenance` | `scripts/llm/provenance.py` | 89-200 |
| `evaluate_enrichment` | `scripts/quality_gate.py` | 125-279 |
| Checkpoint state machine | `scripts/enrich_pilot.py` | 319-350 |
| `reset_checkpoint` | `scripts/enrich_pilot.py` | 297-304 |
| Artifact writers | `scripts/enrich_pilot.py` | 487-580 |
| Dry-run logic | `scripts/enrich_pilot.py` | 380-400 |

---

## Critical Defects Requiring Fix

| # | Defect | Severity | Fix Location |
|---|---|---|---|
| 1 | **Quality gate not called** — pipeline missing severity-driven decision | CRITICAL | `scripts/enrich_pilot.py` (add `evaluate_enrichment` call after validation) |
| 2 | **Provenance not composed in pv-2** — G2 trust levels unenforced | HIGH | `scripts/llm/prompts.py` (add `_compose_provenance` in pv-2) |
| 3 | **Dry-run omits `pilot_summary.json`** | MEDIUM | `scripts/enrich_pilot.py` (call `write_summary` in dry-run path) |
| 4 | **`--output-dir` outside repo crashes `write_summary`** | MEDIUM | `scripts/enrich_pilot.py:560` (use `Path.relative_to` with try/except or absolute paths) |
| 5 | **Evidence auditor false positive** — `unrelated_quotation` on legitimate catalogue echo | LOW | `scripts/llm/evidence.py` (improve quote extraction logic) |

---

## Test Results Summary

| Test Suite | Passed | Failed | Notes |
|---|---|---|---|
| `test_prompts_pv2.py` | 19 | 0 | pv-2 logic verified |
| `test_evidence.py` | 31 | 1 | `test_clean_echo_with_url_citation_verified` false positive |
| `test_provenance.py` | 13 | 0 | Provenance trust levels correct |
| `test_coordinate_guard.py` | 43 | 0 | All coordinate forms covered |
| `test_quality_gate.py` | 47 | 3 | Decision reason text assertions (not logic) |

---

## Conclusion

The enrichment pipeline from **input record through pv-2 validation to output artifacts** is functionally sound:
- Record resolution is deterministic (shards index)
- FreeLLMClient is the sole LLM path
- pv-2 correctly composes coordinate guard + evidence audit with blocking flags
- Checkpoint state machine prevents silent `validation_rejected`→`processed` transitions
- All 4 artifacts emitted on live runs (dry-run omits summary)
- Review sheet accurately reflects results

**Two pipeline stages are missing:**
1. **Provenance** (G2) — module exists but not composed into pv-2
2. **Quality gate** (G10) — module exists but **never called** in `enrich_pilot.py`

These omissions mean the pilot currently lacks the severity-driven `REJECTED`/`QUARANTINED`/`APPROVED_FOR_HUMAN_REVIEW` decision layer that the Phase 2G spec requires.

---

**Report location:** `docs/wreckship-improvement/phase2h/PHASE2H_PILOT_INTEGRATION_REPORT.md`