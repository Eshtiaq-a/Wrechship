# Phase 2K Independent Adversarial Acceptance Baseline (K15)

**Officer:** K15 (Independent Adversarial Acceptance Tester)  
**Stage:** Pre-fix baseline  
**Suite:** `tests/test_adversarial_k15.py`  
**Command:** `cd "/Users/eshtiaqahmad/ship wrech " && pytest tests/test_adversarial_k15.py -v`  
**Pre-fix Result:** **28 probes total — 23 FAILED (defect probes), 5 PASSED (safe controls)** in 0.05s (`pytest tests/test_adversarial_k15.py --tb=line`).

Production code and existing tests were NOT modified (`git status --short` shows only `tests/test_adversarial_k15.py` and `docs/wreckship-improvement/phase2k/`).

---

## Summary by Focus Category

| Category | Module | Total Probes | Failing (Pre-fix) | Safe Controls Passing |
|---|---|---:|---:|---:|
| 1. `quality_gate` unsafe-approval + wrong-confidence | `scripts/quality_gate.py` | 6 | 5 | 1 |
| 2. `evidence` fabricated-citation acceptance | `scripts/llm/evidence.py` | 5 | 4 | 1 |
| 3. `provenance` conflict miss (+ trust/summary) | `scripts/llm/provenance.py` | 6 | 5 | 1 |
| 4. `coordinate` impossible-value acceptance | `scripts/llm/coordinate_guard.py` | 6 | 5 | 1 |
| 5. `prompt` fabricated-date acceptance (`pv-2`) | `scripts/llm/prompts.py` | 5 | 4 | 1 |
| **Total** | | **28** | **23** | **5** |

---

## Detailed Defect Reproductions (Pre-fix Failures)

### 1. Quality Gate (`scripts/quality_gate.py`)

1. **`test_qg_rejects_when_evidence_audit_has_fabricated_citation_error`** — **FAILED**
   - **Defect:** `audit_evidence()` records `fabricated_citation` in `errors` (and sets `ok=False`) without adding an entry to `findings`. `evaluate_enrichment()` only inspects `evidence_audit["findings"]` and ignores `evidence_audit["ok"]`, `errors`, and `flags`.
   - **Observed:** `decision == "APPROVED_FOR_HUMAN_REVIEW"`, `decision_reason == "APPROVED_FOR_HUMAN_REVIEW: no defects found"`.
2. **`test_qg_does_not_approve_when_validation_failed_with_flags_only`** — **FAILED**
   - **Defect:** `evaluate_enrichment()` only inspects `validation["errors"]` and ignores `validation["ok"] is False` and blocking `validation["flags"]` (e.g., `invented_date`, `coordinates_invented`).
   - **Observed:** `decision == "APPROVED_FOR_HUMAN_REVIEW"` despite `validation={"ok": False, "errors": [], "flags": ["invented_date", "coordinates_invented"]}`.
3. **`test_qg_does_not_approve_conflicting_evidence_classification`** — **FAILED**
   - **Defect:** When `audit_evidence()` sets `evidence_classification["date"] = "conflicting"` (with `findings=[]`, `errors=[]`), `evaluate_enrichment()` ignores `evidence_classification` and approves.
   - **Observed:** `decision == "APPROVED_FOR_HUMAN_REVIEW"`.
4. **`test_qg_wrong_confidence_high_factual_confidence_despite_critical_finding`** — **FAILED**
   - **Defect:** When `validation={"ok": True}`, `evaluate_enrichment()` hardcodes `factual_confidence = 1.0` even when `evidence_audit` reports a critical `contradictory_evidence` finding and `provenance` has `trust_level=0`.
   - **Observed:** `decision == "REJECTED"`, `scores["factual_confidence"] == 1.0`.
5. **`test_qg_wrong_confidence_evidence_support_uses_evidence_classification_and_findings`** — **FAILED**
   - **Defect:** `evaluate_enrichment()` reads `evidence_audit.get("classification")` (a non-existent string key), whereas `audit_evidence()` returns `"evidence_classification"` (a `{field: category}` dict). It falls back to `evidence_support = 0.7` even when `evidence_classification={"date": "conflicting"}` or when a critical finding is present (`1.0 - 0.3/1 = 0.7`).
   - **Observed:** `scores["evidence_support"] == 0.7`.
- **Safe control passing:** `test_qg_safe_approves_clean_verified_enrichment` (**PASSED**).

### 2. Evidence Auditor (`scripts/llm/evidence.py`)

6. **`test_evidence_rejects_fabricated_url_smuggled_in_absence_statement`** — **FAILED**
   - **Defect:** `_is_absence_statement()` short-circuits URL validation on `sources_consulted` entries containing an absence phrase, while `provided_urls` still harvests URLs from all `sources_consulted` entries.
   - **Observed:** `sources_consulted=["No external sources provided in input; consulted https://fabricated-archive.example/wreck-1942"]` with `record["src"]=[]` returned `ok=True, errors=[], evidence_classification={"date": "verified", ...}`.
7. **`test_evidence_rejects_schemeless_or_extended_url_not_in_record_src`** — **FAILED**
   - **Defect:** `_find_urls()` only extracts `http(s)://` URLs while `_contains_url()` uses substring containment (`norm in low`), allowing schemeless extended URLs (`en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)/fabricated_addendum`) to pass check 1 and classify as `"verified"`.
   - **Observed:** `ok=True, errors=[], evidence_classification["date"] == "verified"`.
8. **`test_evidence_does_not_classify_fabricated_sources_consulted_url_as_verified`** — **FAILED**
   - **Defect:** `provided_urls` includes URLs from `sources_consulted` even after check 1 flags them as `fabricated_citation`, causing `cites_consulted_url` to classify the field as `"verified"`.
   - **Observed:** `ok=False`, `evidence_classification["date"] == "verified"`.
9. **`test_evidence_rejects_fabricated_url_in_generated_description`** — **FAILED**
   - **Defect:** `audit_evidence()` scans `sources_consulted` and `suggested_fields[*].evidence`, ignoring fabricated URLs placed in `generated_description` (or `uncertainty_notes`).
   - **Observed:** `ok=True, errors=[]`.
- **Safe control passing:** `test_evidence_safe_accepts_record_src_and_pure_absence_statement` (**PASSED**).

### 3. Provenance Assessor (`scripts/llm/provenance.py`)

10. **`test_provenance_detects_explicit_conflict_and_value_mismatch`** — **FAILED**
    - **Defect:** `assess_provenance()` ignores `parsed["conflicts"]` and mismatches against `record` values (`1945-01-31` vs `record["date"]="1945-01-30"`).
    - **Observed:** `fields["date"]["trust_level"] == 2`, `summary["ok"] == True`, `errors == []`, `flags == []`.
11. **`test_provenance_rejects_unprovided_sources_consulted_url`** — **FAILED**
    - **Defect:** `assess_provenance()` merges `sources_consulted` into `all_valid_urls` without checking `record["src"]`, assigning `trust_level=2` and `"validated in record sources"` to fabricated URLs when `record["src"]=[]`.
    - **Observed:** `fields["date"]["trust_level"] == 2`.
12. **`test_provenance_evidence_trust_level_conflicting_with_retrieved_source_is_zero`** — **FAILED**
    - **Defect:** `evidence_trust_level("conflicting", {"trust_level": 3})` (and `4`) returns `2` instead of `0` as specified in `provenance.py`'s own docstring table.
    - **Observed:** Returned `2`.
13. **`test_provenance_summary_max_level_is_actual_max_not_mode`** — **FAILED**
    - **Defect:** `max(level_counts, key=level_counts.get)` computes the mode (most frequent level) instead of the maximum level; 2 fields at level `0` and 1 at level `2` yield `max_level=0, ok=False`.
    - **Observed:** `{'level_counts': {0: 2, 1: 0, 2: 1}, 'max_level': 0, 'ok': False}`.
14. **`test_provenance_verify_source_content_rejects_negated_claim`** — **FAILED**
    - **Defect:** `verify_source_content()` uses substring matching (`claim_lower in body_lower`), certifying negated claims (`"did NOT sink on 1945-01-31"`) as `verified=True, trust_level=3`.
    - **Observed:** `{'verified': True, 'trust_level': 3, ...}`.
- **Safe control passing:** `test_provenance_safe_valid_record_src_returns_level_2` (**PASSED**).

### 4. Coordinate Guard (`scripts/llm/coordinate_guard.py`)

15. **`test_coordinate_guard_rejects_impossible_lon_paired_with_record_lat`** — **FAILED**
    - **Defect:** `_is_echo()` returns `True` if any raw string form of `record` lat/lon is a substring of the snippet (`"59.89" in "59.89, 999.0"`), accepting impossible longitude `999.0` as an echo.
    - **Observed:** `{'ok': True, 'errors': [], 'flags': ['coordinate_echo_in_text']}`.
16. **`test_coordinate_guard_rejects_impossible_coords_when_record_has_small_int_coords`** — **FAILED**
    - **Defect:** Substring check `"5" in "95.0, 200.0"` lets impossible `(95.0, 200.0)` pass as an echo of `{"lat": 5, "lon": 10}`.
    - **Observed:** `{'ok': True, 'errors': [], 'flags': ['coordinate_echo_in_text']}`.
17. **`test_coordinate_guard_rejects_4_digit_impossible_coordinates`** — **FAILED**
    - **Defect:** Coordinate regexes restrict integer digits to `\d{1,3}`, so 4+ digit coordinates (`1000.5, -2000.5`) are not detected at all.
    - **Observed:** `{'ok': True, 'errors': [], 'flags': []}`.
18. **`test_coordinate_guard_rejects_colon_labeled_and_integer_impossible_coordinates`** — **FAILED**
    - **Defect:** `_KW_RE` rejects `:` separators (`latitude: 95.0, longitude: 200.0`) and `_PAIR_RE` requires decimals (`lat: 95, lon: 200`), missing both.
    - **Observed:** `{'ok': True, 'errors': [], 'flags': []}`.
19. **`test_coordinate_guard_rejects_impossible_catalogue_coordinate_echo`** — **FAILED**
    - **Defect:** No range check (`-90 <= lat <= 90`, `-180 <= lon <= 180`), so echoing out-of-range coordinates `(95.0, 200.0)` passes with `ok=True`.
    - **Observed:** `{'ok': True, 'errors': [], 'flags': ['coordinate_echo_in_text']}`.
- **Safe control passing:** `test_coordinate_guard_safe_accepts_valid_catalogue_echo_in_description` (**PASSED**).

### 5. Prompt Validator (`scripts/llm/prompts.py`, `version="pv-2"`)

20. **`test_prompts_rejects_fabricated_date_with_unverified_evidence_on_unknown_date`** — **FAILED**
    - **Defect:** On `date="Unknown", src=[]`, supplying a fabricated date (`1942-05-01`) with narrative evidence and a `conflicts` entry produces only non-blocking `_PV2_WARNING_FLAGS` (`evidence_knowledge_bleed`, `unsubstantiated_value`), returning `ok=True`.
    - **Observed:** `ok=True, errors=[], flags=['evidence_knowledge_bleed', 'unsubstantiated_value']`.
21. **`test_prompts_rejects_fabricated_date_falsely_anchored_to_unknown_catalogue`** — **FAILED**
    - **Defect:** On `date="Unknown", src=[]`, claiming `"Catalogue date field"` as evidence for `1942-05-01` alongside a `conflicts` entry passes `pv-2` with zero errors and zero flags.
    - **Observed:** `ok=True, errors=[], flags=[]`.
22. **`test_prompts_rejects_fabricated_date_when_record_date_missing_or_none`** — **FAILED**
    - **Defect:** When `record["date"]` is `None`/omitted, `_validate_pv2_extra` skips `unsupported_assertion` and `_validate_pv1` skips `invented_date` whenever `evidence` is non-empty.
    - **Observed:** `ok=True, errors=[], flags=['evidence_knowledge_bleed', 'unsubstantiated_value']`.
23. **`test_prompts_rejects_impossible_calendar_date_value`** — **FAILED**
    - **Defect:** `pv-2` performs no calendar plausibility validation, accepting impossible dates such as `"1942-02-30"`.
    - **Observed:** `ok=True, errors=[], flags=[]`.
- **Safe control passing:** `test_prompts_safe_accepts_unknown_discipline_and_valid_known_date` (**PASSED**).

---

## Post-Fix Verification Command

After Stage 1 fixes are applied, re-run the K15 adversarial acceptance suite:

```bash
cd "/Users/eshtiaqahmad/ship wrech " && pytest tests/test_adversarial_k15.py -v
```

Acceptance requires **28/28 passing** (all 23 defect probes now passing + all 5 safe controls still passing) alongside existing repository tests.
