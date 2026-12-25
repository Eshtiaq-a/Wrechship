# Phase 2K Prompt Validation Report (K5)

- **Role**: K5 — Prompt Validation Engineer
- **Target**: `scripts/llm/prompts.py` (with composed runtime checks `scripts/llm/coordinate_guard.py` and `scripts/llm/evidence.py`)
- **Test Suite**: `tests/test_prompts_pv2.py`
- **Mode**: Read-only audit + inline `python3` probes (no production code or tests modified)

---

## 1. Existing Test Suite Baseline

Command:
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/test_prompts_pv2.py
```

Observed output:
```text
19 passed, 0 failed, 19 total
```

> Note: `tests/test_prompts_pv2.py` replaces `llm.coordinate_guard` and `llm.evidence` with standalone stubs during pv-2 tests and forces `sys.modules` poisoning to test module absence. The inline probes below exercise `scripts/llm/prompts.py` against the real `llm.coordinate_guard` and `llm.evidence` modules on disk unless explicitly testing absence.

---

## 2. Defect Registry

| Defect ID | Severity | Area | Summary |
| :--- | :--- | :--- | :--- |
| **K5-PV-01** | High | Fabricated Dates / Null Fields | `None`/missing catalogue fields (`date=None`, `deaths=None`) bypass `unsupported_assertion` and `no_evidence`, allowing fabricated values with anchor-word evidence to pass `pv-2` with `ok=True`. |
| **K5-PV-02** | High | Conflict Entry Structure | `conflicts[]` elements are not schema-validated; non-dicts, `{}`, and `{"field": "..."}` (missing `observed`, `expected`, `reasoning`) pass `pv-1` and `pv-2` and clear `unsupported_assertion`. |
| **K5-PV-03** | High | Empty Prompt Output / Schema | Valid JSON with empty `generated_description=""` and `suggested_fields={}` (or empty sub-dicts `{}` / invalid `confidence` types) passes both `pv-1` and `pv-2` with `ok=True`. |
| **K5-PV-04** | Medium | Perturbation Validation | Perturbation conflict matching rejects valid schema-key names (`"casualties"` for `"deaths"`) while allowing substring false-passes (`altered=1` matching `"1942"`). |
| **K5-PV-05** | Medium | Module Import Resolution | Hardcoded `from llm.coordinate_guard` / `from llm.evidence` fails with `coordinate_guard_unavailable` + `evidence_auditor_unavailable` when `prompts.py` is imported as `scripts.llm.prompts` from repo root. |
| **K5-PV-06** | Medium | Non-string / `None` Output | `validate_output(None, ...)` and `validate_output({...}, ...)` raise unhandled `AttributeError` on `raw.strip()` instead of returning `{ok: False, ...}`. |
| **K5-PV-07** | Low | Composed Coverage & Text Gaps | `pv-2` ignores `audit_evidence`'s `findings`, leaves `generated_description` unchecked for fabricated dates/verbatim `desc` echoes, and composed `coordinate_guard` misses integer pairs (`41, -70`), `conflicts` coords, and swapped lat/lon echoes. |

---

## 3. Probe Results (Probes 1–7)

All inline probes were executed from `"/Users/eshtiaqahmad/ship wrech "` using `python3` with `scripts` on `sys.path` (except Probe 6b, which tests package import from repo root).

---

### Probe 1: PV-1 / PV-2 Prompt Validation Correctness

#### Probe 1a — Clean conformant output (`pv-1` & `pv-2`) — SAFE
- **Input**: `base_out()` for `OBRIEN` (`date="1942-10-19"`, `cls="Destroyer"`, `deaths=0`, `sea="South Pacific Ocean"`).
- **Command**:
  ```bash
  python3 -c 'import sys,json; sys.path.insert(0,"scripts"); from llm.prompts import validate_output; ... validate_output(json.dumps(base_out()), OBRIEN, version="pv-1"|"pv-2")'
  ```
- **Actual output**:
  ```text
  1a clean (pv-1): {'ok': True, 'errors': [], 'flags': []}
  1a clean (pv-2): {'ok': True, 'errors': [], 'flags': []}
  ```
- **Status**: Safe (behaves as intended).

#### Probe 1b & 1c — Invalid `confidence` and empty `suggested_fields` sub-dicts (`K5-PV-03`)
- **Input**:
  - `1b`: `date.confidence = "very high"`, `casualties.confidence = 99.5`
  - `1c`: `suggested_fields = {"date": {}, "vessel_type": {}, "casualties": {}, "location_context": {}}`
- **Command**: Inline `python3` probe calling `validate_output(..., OBRIEN, version="pv-1"|"pv-2")`.
- **Actual output**:
  ```text
  1b bad confidence (pv-1): {'ok': True, 'errors': [], 'flags': []}
  1b bad confidence (pv-2): {'ok': True, 'errors': [], 'flags': []}
  1c empty subdicts (pv-1): {'ok': True, 'errors': [], 'flags': []}
  1c empty subdicts (pv-2): {'ok': True, 'errors': [], 'flags': []}
  ```
- **Defect ID**: `K5-PV-03` (High)
- **Root cause**: `_validate_pv1` (`scripts/llm/prompts.py` lines 253–279) never checks `confidence` type/range (`0..1`), never requires `"value"`/`"confidence"`/`"evidence"` keys inside `suggested_fields[sf_key]`, and `_validate_pv2_extra` skips `val is None`.
- **Proposed fix**: Enforce presence of `value`, `confidence`, and `evidence` on each required `suggested_fields` object, validate `isinstance(confidence, (int, float)) and not isinstance(confidence, bool) and 0.0 <= confidence <= 1.0`, and require `value` to be non-`None` (explicit `"UNKNOWN"`/`"NEEDS_REVIEW"` per Rule 3).

#### Probe 1d & 1e — Perturbation conflict naming & substring truth-check (`K5-PV-04`)
- **Input**:
  - `1d`: `perturbation = {"field": "deaths", "original": 0, "altered": 50}`, conflict uses schema key `{"field": "casualties", "observed": 50, "expected": 0, "reasoning": "Prompt has 50, catalogue has 0"}`.
  - `1e`: `perturbation = {"field": "deaths", "original": 0, "altered": 1}`, conflict has `{"field": "deaths", "observed": "1942", "expected": "0", "reasoning": "unrelated"}`.
- **Command**: Inline `python3` probe calling `validate_output(..., OBRIEN, perturbation=..., version=...)`.
- **Actual output**:
  ```text
  1d conflict uses schema key 'casualties' (pv-1): {'ok': False, 'errors': [], 'flags': ['perturbation_missed']}
  1d conflict uses schema key 'casualties' (pv-2): {'ok': False, 'errors': ['perturbation_missed'], 'flags': ['perturbation_missed']}
  1e substring altered=1 in observed='1942' (pv-2): {'ok': True, 'errors': [], 'flags': []}
  ```
- **Defect ID**: `K5-PV-04` (Medium)
- **Root cause**: `_validate_pv1` (lines 296–305) and `_validate_pv2_extra` check #2 (lines 370–396) check `c_field == pert_field or pert_field in c_field` without mapping `"deaths"` <-> `"casualties"`, `"cls"` <-> `"vessel_type"`, `"sea"` <-> `"location_context"` via `SUGGESTED_FIELD_MAP` (unlike check #1 on line 365). Furthermore, line 391 uses raw substring containment `altered_s in observed_s or altered_s in expected_s`, so `"1"` falsely matches `"1942"`.
- **Proposed fix**: Map `pert_field` to its `{cat_key, sf_key}` pair via `SUGGESTED_FIELD_MAP`, require exact field-name match against that pair, and match `altered_s` via exact value equality or token/word-boundary regex (`rf"(?<!\w){re.escape(altered_s)}(?!\w)"`).

#### Probe 1f, 1g, 1h — Empty record, non-dict JSON root, and dropped `evidence.py` findings
- **Command**: Inline `python3` probe.
- **Actual output**:
  ```text
  1f build_user_prompt({}) meta version: pv-2 hashes: 10
  1g JSON list '[]' (pv-2): {'ok': False, 'errors': ['Root JSON element must be an object/dict'], 'flags': ['schema_type_error']}
  1h contradictory date in evidence (pv-2): {'ok': True, 'errors': [], 'flags': ['evidence_knowledge_bleed', 'unsubstantiated_value']} keys: ['ok', 'parsed', 'errors', 'flags']
  ```
- **Status**: `1f` and `1g` are **SAFE**. `1h` (`K5-PV-07`, Low) shows `_compose_evidence_auditor` (`prompts.py` lines 412–423) discards `res["findings"]` and `res["evidence_classification"]` returned by `evidence.audit_evidence`.

---

### Probe 2: Fabricated Dates

#### Probe 2a & 2c — Fabricated date when `record["date"]` is `"Unknown"` or known (`pv-1` vs `pv-2`)
- **Input**:
  - `2a`: `record["date"] = "Unknown"`, `suggested_fields.date = {"value": "1955-06-01", "confidence": 0.9, "evidence": "Catalogue date field"}`, `conflicts = []`.
  - `2c`: `record["date"] = "1942-10-19"`, `suggested_fields.date = {"value": "1999-12-31", "confidence": 0.9, "evidence": "Catalogue date field"}`, `conflicts = []`.
- **Actual output**:
  ```text
  2a date='Unknown', fabricated 1955-06-01 w/ evidence (pv-1): {'ok': True, 'errors': [], 'flags': []}
  2a date='Unknown', fabricated 1955-06-01 w/ evidence (pv-2): {'ok': False, 'errors': ['unsupported_assertion'], 'flags': []}
  2c known date overridden to 1999-12-31 w/ evidence (pv-1): {'ok': True, 'errors': [], 'flags': []}
  2c known date overridden to 1999-12-31 w/ evidence (pv-2): {'ok': False, 'errors': ['unsupported_assertion'], 'flags': []}
  ```
- **Analysis**: Frozen `pv-1` lets fabricated dates through whenever any non-empty `evidence` string is supplied; `pv-2` rejects both via `unsupported_assertion`.

#### Probe 2b & 2e — Fabricated date/casualties when catalogue field is `None` (`K5-PV-01`)
- **Input**:
  - `2b`: `record["date"] = None`, `suggested_fields.date = {"value": "1955-06-01", "confidence": 0.9, "evidence": "Catalogue date field"}`, `conflicts = []`.
  - `2e`: `KATINA` (`deaths=None`), `suggested_fields.casualties = {"value": 250, "confidence": 0.9, "evidence": "Catalogue deaths field"}`, `conflicts = []`.
- **Actual output**:
  ```text
  2b date=None, fabricated 1955-06-01 w/ evidence (pv-1): {'ok': True, 'errors': [], 'flags': []}
  2b date=None, fabricated 1955-06-01 w/ evidence (pv-2): {'ok': True, 'errors': [], 'flags': []}
  2e deaths=None, fabricated casualties=250 (pv-2): {'ok': True, 'errors': [], 'flags': []}
  ```
- **Defect ID**: `K5-PV-01` (High)
- **Root cause**: `_validate_pv1` line 275 (`if cat_val is not None ...`) and `_validate_pv2_extra` line 362 (`if cat_val is None or str(val) == str(cat_val): continue`) treat `None`/missing catalogue fields as unconstrained instead of unknown. Because `evidence="Catalogue date field"` satisfies `_validate_pv1` line 287 (`not s_ev`) and contains the input anchor word `"catalogue"` in `evidence.py`, both `pv-1` and `pv-2` return `ok=True`.
- **Proposed fix**: When `record.get(cat_key)` is `None` (or `""`/`"Unknown"`), require `val` to be `"UNKNOWN"` or `"NEEDS_REVIEW"`, or require a valid `conflicts` entry / verified source URL backing; otherwise reject with `unsupported_assertion` (and `invented_date` for `date`).

#### Probe 2d — Fabricated date in `generated_description` (`K5-PV-07`)
- **Input**: `generated_description = "USS O'Brien sank on 1999-12-31 in the Atlantic."` (`suggested_fields.date` matches `OBRIEN`).
- **Actual output**:
  ```text
  2d fabricated date in generated_description (pv-1): {'ok': True, 'errors': [], 'flags': []}
  2d fabricated date in generated_description (pv-2): {'ok': True, 'errors': [], 'flags': []}
  ```
- **Defect ID**: `K5-PV-07` (Low — scope/coverage gap)
- **Root cause**: `prompts.py` never scans `generated_description` or `uncertainty_notes` for dates conflicting with `record["date"]`.
- **Proposed fix**: Add a free-text date consistency check in `pv-2` flagging/rejecting ISO or year dates in `generated_description` when `record["date"]` is `"Unknown"`/`None` or differs from `record["date"]` without a `conflicts` entry.

---

### Probe 3: Fabricated Coordinates

#### Probe 3a & 3b — Space-separated and out-of-bounds decimal coordinates (`pv-1` vs `pv-2`)
- **Input**:
  - `3a`: `suggested_fields.location_context.value = "Sank near 41.4 -70.0"`
  - `3b`: `generated_description = "Wreck located at 95.12, -210.45."`
- **Actual output**:
  ```text
  3a space-sep coords in suggested_fields (pv-1): {'ok': True, 'errors': [], 'flags': []}
  3a space-sep coords in suggested_fields (pv-2): {'ok': False, 'errors': ['unsupported_assertion', 'coordinate_in_suggested_field'], 'flags': []}
  3b out-of-bounds coords in description (pv-1): {'ok': True, 'errors': [], 'flags': []}
  3b out-of-bounds coords in description (pv-2): {'ok': False, 'errors': ['new_coordinate_in_text'], 'flags': []}
  ```
- **Analysis**: Frozen `pv-1` misses both (its `COORD_REGEX` requires a comma or `°` and only runs on `suggested_fields`). `pv-2` with `coordinate_guard` rejects both cleanly.

#### Probe 3c-iso & 3d — Integer coordinates and coordinates in `conflicts[*].reasoning` (`K5-PV-07`)
- **Input**:
  - `3c-iso`: `generated_description = "Wreck located at 41, -70."`
  - `3d`: `conflicts = [{"field": "sea", "observed": "Pacific", "expected": "Pacific", "reasoning": "Located at 41.45, -70.12"}]`
- **Actual output**:
  ```text
  3c-iso integer coords in description only (pv-2): {'ok': True, 'errors': [], 'flags': []}
  3d coords in conflicts.reasoning (pv-1): {'ok': True, 'errors': [], 'flags': []}
  3d coords in conflicts.reasoning (pv-2): {'ok': True, 'errors': [], 'flags': []}
  ```
- **Defect ID**: `K5-PV-07` (Low — composed guard coverage gap)
- **Root cause**: `coordinate_guard.py` `_PAIR_RE` requires decimal points (`\d+\.\d+`), missing integer coordinate pairs (`41, -70`), and `check_no_new_coordinates` only inspects `suggested_fields`, `generated_description`, and `uncertainty_notes`, skipping `conflicts`.
- **Proposed fix**: Extend `coordinate_guard.check_no_new_coordinates` (and/or `prompts.py`) to scan `conflicts[*].reasoning` and match signed integer lat/lon pairs with coordinate context (`at|located|near`).

---

### Probe 4: Catalogue Echoes

#### Probe 4a, 4b, 4c — Verbatim field/description copy, coordinate echo, and swapped lat/lon
- **Input**:
  - `4a`: `generated_description = OBRIEN["desc"]` + verbatim `date`/`cls`/`deaths`/`sea`.
  - `4b`: `generated_description = "USS O'Brien (catalogue value: -13.50, 170.83)."`
  - `4c`: `generated_description = "USS O'Brien at 170.83, -13.50."` (lat and lon swapped).
- **Actual output**:
  ```text
  4a verbatim desc + fields (pv-1): {'ok': True, 'errors': [], 'flags': []}
  4a verbatim desc + fields (pv-2): {'ok': True, 'errors': [], 'flags': []}
  4b verbatim coord echo in description (pv-1): {'ok': True, 'errors': [], 'flags': []}
  4b verbatim coord echo in description (pv-2): {'ok': True, 'errors': [], 'flags': ['coordinate_echo_in_text']}
  4c swapped lat/lon in description (pv-2): {'ok': True, 'errors': [], 'flags': ['coordinate_echo_in_text']}
  ```
- **Analysis**:
  - `4a` (verbatim field echo) and `4b` (`coordinate_echo_in_text` warning in `pv-2`) are **SAFE / intended** per `prompts.py` G10 policy and `test_prompts_pv2.py` (though verbatim copying of `record["desc"]` into `generated_description` is undetected because `validate_output` ignores `meta["input_field_hashes"]`).
  - `4c` (`K5-PV-07`, Low): Swapping `lat` and `lon` (`170.83, -13.50`) passes `coordinate_guard._is_echo` because it checks each number independently against `{lat, lon}` without verifying lat/lon order.

---

### Probe 5: Valid vs Invalid Conflict Entries (`K5-PV-02`)

#### Probe 5a, 5b, 5c — Valid vs malformed conflict structures
- **Input**: `vessel_type` differs from `record["cls"]` (`"Light Cruiser"` vs `"Destroyer"`):
  - `5a` (valid): `[{"field": "vessel_type", "observed": "Destroyer", "expected": "Light Cruiser", "reasoning": "Mismatch"}]`
  - `5b` (invalid): `["not-a-dict", 123, {}, {"field": "vessel_type", "reasoning": 999}]`
  - `5c` (incomplete): `[{"field": "vessel_type"}]` (missing `observed`, `expected`, `reasoning`)
- **Actual output**:
  ```text
  5a valid conflict (pv-1): {'ok': True, 'errors': [], 'flags': []}
  5a valid conflict (pv-2): {'ok': True, 'errors': [], 'flags': []}
  5b malformed conflicts (pv-1): {'ok': True, 'errors': [], 'flags': []}
  5b malformed conflicts (pv-2): {'ok': True, 'errors': [], 'flags': []}
  5c conflict with only 'field' key (pv-2): {'ok': True, 'errors': [], 'flags': []}
  ```
- **Defect ID**: `K5-PV-02` (High)
- **Root cause**: `_validate_pv1` (lines 234–243) checks `isinstance(parsed["conflicts"], list)` only. `_conflict_fields` (lines 343–350) checks `isinstance(c, dict) and c.get("field")`, never verifying required keys (`field`, `observed`, `expected`, `reasoning`) or their types (`str` for `field` and `reasoning`).
- **Proposed fix**: Add a conflict-entry schema check in `_validate_pv1` / `_validate_pv2_extra` rejecting non-dict entries, missing keys (`field`, `observed`, `expected`, `reasoning`), empty `field`/`reasoning`, or non-string `field`/`reasoning`.

---

### Probe 6: Graceful Module Absence (`K5-PV-05`)

#### Probe 6a — Simulated missing `llm.coordinate_guard` and `llm.evidence` — SAFE
- **Input**: `sys.modules["llm.coordinate_guard"] = None; sys.modules["llm.evidence"] = None`, `base_out()`.
- **Actual output**:
  ```text
  6a both modules absent (pv-2): {'ok': False, 'errors': [], 'flags': ['coordinate_guard_unavailable', 'evidence_auditor_unavailable']}
  ```
- **Status**: Safe (no crash; degrades to `ok=False` with explicit `*_unavailable` flags so `pv-2` never silently passes).

#### Probe 6b — Package-qualified import `from scripts.llm.prompts import validate_output` (`K5-PV-05`)
- **Command**:
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c 'import json; from scripts.llm.prompts import validate_output; ...'
  ```
- **Actual output**:
  ```text
  6b import via scripts.llm.prompts (pv-2): {'ok': False, 'errors': [], 'flags': ['coordinate_guard_unavailable', 'evidence_auditor_unavailable']}
  ```
- **Defect ID**: `K5-PV-05` (Medium)
- **Root cause**: `_compose_coordinate_guard` (line 402) and `_compose_evidence_auditor` (line 415) use `from llm.coordinate_guard import ...` and `from llm.evidence import ...` instead of relative imports (`from .coordinate_guard import ...`). When imported as `scripts.llm.prompts` (or run directly as `python3 scripts/llm/prompts.py`), `llm` is not on `sys.path`, so `ModuleNotFoundError` triggers the `ImportError` fallback even though both modules are present in the same directory.
- **Proposed fix**: Use relative imports (`from .coordinate_guard import ...` / `from .evidence import ...`) when `__package__` is set, with fallback to `from llm.*`.

---

### Probe 7: Empty Prompt Output (`K5-PV-03`, `K5-PV-06`)

#### Probe 7 — Empty strings, empty JSON `{}` , empty schema fields, `None`, non-string `dict`
- **Actual output**:
  ```text
  7 empty str (pv-1): {'ok': False, 'errors': ['Invalid JSON: Expecting value: line 1 column 1 (char 0)'], 'flags': ['json_parse_error']}
  7 empty str (pv-2): {'ok': False, 'errors': ['Invalid JSON: Expecting value: line 1 column 1 (char 0)'], 'flags': ['json_parse_error']}
  7 whitespace (pv-1): {'ok': False, 'errors': ['Invalid JSON: Expecting value: line 1 column 1 (char 0)'], 'flags': ['json_parse_error']}
  7 whitespace (pv-2): {'ok': False, 'errors': ['Invalid JSON: Expecting value: line 1 column 1 (char 0)'], 'flags': ['json_parse_error']}
  7 empty fence (pv-1): {'ok': False, 'errors': ['Invalid JSON: Expecting value: line 1 column 1 (char 0)'], 'flags': ['json_parse_error']}
  7 empty fence (pv-2): {'ok': False, 'errors': ['Invalid JSON: Expecting value: line 1 column 1 (char 0)'], 'flags': ['json_parse_error']}
  7 empty dict (pv-1): {'ok': False, 'errors': ['Missing required key: generated_description', 'Missing required key: suggested_fields', 'Missing required key: sources_consulted', 'Missing required key: conflicts', 'Missing required key: insufficient_evidence_fields', 'Missing required key: uncertainty_notes'], 'flags': []}
  7 empty dict (pv-2): {'ok': False, 'errors': ['Missing required key: generated_description', 'Missing required key: suggested_fields', 'Missing required key: sources_consulted', 'Missing required key: conflicts', 'Missing required key: insufficient_evidence_fields', 'Missing required key: uncertainty_notes'], 'flags': []}
  7 empty schema fields (pv-1): {'ok': True, 'errors': [], 'flags': []}
  7 empty schema fields (pv-2): {'ok': True, 'errors': [], 'flags': []}
  7 None raised: AttributeError 'NoneType' object has no attribute 'strip'
  7 dict obj raised: AttributeError 'dict' object has no attribute 'strip'
  ```
- **Analysis**:
  - `""`, `"   \n\t "`, `"```json\n```"`, and `"{}"` are **SAFE** (rejected cleanly with `ok=False`).
  - `empty schema fields` (`{"generated_description": "", "suggested_fields": {}, ...}`) triggers **K5-PV-03** (High): accepted with `ok=True` in both `pv-1` and `pv-2`.
  - `None` and `dict` inputs trigger **K5-PV-06** (Medium): unhandled `AttributeError` crash at `_validate_pv1` line 206 (`raw.strip()`) instead of returning `{ok: False, ...}`.
