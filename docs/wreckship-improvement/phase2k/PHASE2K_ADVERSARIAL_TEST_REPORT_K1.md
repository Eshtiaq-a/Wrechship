# Phase 2K Adversarial Quality Gate Report (K1)

**Target:** `scripts/quality_gate.py` (`evaluate_enrichment`, `_deduplicate_findings`, `_classify_severity`)
**Test Suite Baseline:** `python3 tests/test_quality_gate.py` -> **50 passed, 0 failed out of 50 total**
**Scope:** Read-only adversarial inspection and live `python3` probing across all 8 required probe categories. No production code or tests were modified.

---

## Executive Summary of Defects Found

| Defect ID | Severity | Summary | Probes |
|---|---|---|---|
| **K1-QG-01** | High | `validation={"ok": False, "errors": [], "flags": [...]}` is unsafely `APPROVED_FOR_HUMAN_REVIEW`; `validation["ok"] is False` and `validation["flags"]` are ignored for decision-making. | 1c |
| **K1-QG-02** | High | Unvalidated/unnormalized `severity_hint` (`"CRITICAL"`, `None`, missing `{}`): missing defaults to `"minor"`, while `"CRITICAL"`/`None` bypass `_has_critical_finding` & `_has_major_finding` and silently yield `APPROVED_FOR_HUMAN_REVIEW: no defects found`. | 4a, 4b, 4c |
| **K1-QG-03** | High | Unhandled crashes (`TypeError` / `AttributeError`) on `None`/wrong-type fields: `trust_level=None` or `"2"`, non-dict finding items, `findings` as dict, non-dict provenance field info, unhashable `code=[]`; string `validation["errors"]` iterates character-by-character. | 2c, 4d, 4e, 4g, 4h, 4i, 4k |
| **K1-QG-04** | High | `_deduplicate_findings` groups solely by `code` (ignoring `field` and message) and drops findings from output, silently erasing multiple `validation_error`s, multiple `no_provenance`/`unsupported_claim` fields, and cross-field defects sharing a code. | 4f, 5c, 6a, 6b, 6c, 6d |
| **K1-QG-05** | High | `evidence_support` reads `evidence_audit.get("classification")` instead of real G1 `evidence_classification` dict (ignoring `"conflicting"`), and its fallback formula scores minor findings (`1.0`) higher than clean (`0.7`) while flooring all-critical findings at `0.7`. | 3b, 6d, 7d |
| **K1-QG-06** | Medium | `provenance` `trust_level` is not clamped to `[0, 4]`: `trust_level=10` produces `provenance_quality=2.5` & `overall=1.16`; `trust_level=-2` produces `provenance_quality=-0.5` and classifies as `major` (`QUARANTINED`) instead of `critical` (`REJECTED`). | 7b, 7c |
| **K1-QG-07** | Medium | `validation={"ok": None}` skips the critical/major `factual_confidence` penalty applied when `validation=None`; `parsed` (including `confidence`) and `record` (including empty `{}`) are completely unused, allowing empty records/enrichments to approve at `overall=0.56`. | 1a, 2a, 2b, 7a, 8a, 8b |
| **K1-QG-08** | Low | Dead helper `_classify_severity` is unused and leaks `"critical"` across unrelated codes whenever any `evidence_audit` finding is critical or `validation.errors` is non-empty. | 5d |

---

## Existing Test Suite Output

Command:
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/test_quality_gate.py
```
Actual output tail:
```text
SUMMARY: 50 passed, 0 failed out of 50 total
All tests PASSED!
```

---

## Detailed Probes & Actual Outputs

### Probe 1: Missing `validation` object

#### 1a. `validation=None`, no audit/provenance
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, None, None, validation=None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 0.56, "provenance_quality": 0.5}}
  ```
- **Analysis:** Approves an unvalidated, empty candidate with `overall=0.56`. See **K1-QG-07**.

#### 1b. `validation={}` (empty dict)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": []}, {"fields": {}}, validation={}), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 0.56, "provenance_quality": 0.5}}
  ```
- **Analysis:** `{}` is falsy, so it behaves identically to `validation=None`.

#### 1c. `validation={"ok": False, "errors": [], "flags": ["invented_date"]}`
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": []}, {"fields": {}}, validation={"ok": False, "errors": [], "flags": ["invented_date"]}), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 0.1, "overall": 0.4, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-01** (High)
- **Root Cause:** `evaluate_enrichment` (`scripts/quality_gate.py:169-177`) only converts `validation["errors"]` into `critical` findings and completely ignores `validation.get("ok") is False` and `validation.get("flags")`. In `scripts/llm/prompts.py`, blocking flags like `invented_date` and `perturbation_missed` set `ok=False` with `errors=[]`.
- **Proposed Fix:** When `validation.get("ok") is False` (or blocking `validation["flags"]` are present) without `errors`, emit a `critical` (or `major` for non-blocking warning flags) finding so decision cannot be `APPROVED_FOR_HUMAN_REVIEW`.

#### 1d. `validation=None`, 1 critical finding
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "critical", "code": "x", "message": "bad"}]}, None, validation=None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: x: bad", "findings": [{"code": "x", "field": null, "message": "bad", "severity": "critical"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.2, "overall": 0.44, "provenance_quality": 0.5}}
  ```
- **Analysis:** Decision is safely `REJECTED`; `factual_confidence` is penalized to `0.2`. (Contrast with Probe 2b.)

---

### Probe 2: `null` / `None` confidence

#### 2a. `parsed` field with `confidence: None`
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({"suggested_fields": {"date": {"value": "1942-01-01", "confidence": None, "evidence": "none"}}}, {"name": "Ship"}, None, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 0.56, "provenance_quality": 0.5}}
  ```
- **Analysis:** `parsed` is never read by `evaluate_enrichment` (see **K1-QG-07**).

#### 2b. `validation={"ok": None}` with critical finding
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "critical", "code": "x", "message": "bad"}]}, None, validation={"ok": None}), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: x: bad", "findings": [{"code": "x", "field": null, "message": "bad", "severity": "critical"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 0.56, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-07** (Medium)
- **Root Cause:** `if validation:` (`scripts/quality_gate.py:216`) is `True` for `{"ok": None}`, entering the `else` at line 222 (`factual_confidence = 0.5`) and skipping the defect-severity penalty at lines 227-235.
- **Proposed Fix:** Apply the defect-severity penalty whenever `validation` is absent OR `validation.get("ok") is None` (and `perturbation_caught` is false).

#### 2c. `provenance` `trust_level=None`
- **Command:**
  ```bash
  python3 -c 'from scripts.quality_gate import evaluate_enrichment; print(evaluate_enrichment({}, {}, None, {"fields": {"date": {"trust_level": None}}}, None))'
  ```
- **Actual Output:**
  ```text
  TypeError: '<=' not supported between instances of 'NoneType' and 'int'
  ```
- **Defect ID:** **K1-QG-03** (High)
- **Root Cause:** `pinfo.get("trust_level", 0)` (`scripts/quality_gate.py:150`) returns `None` when key `"trust_level"` exists with value `None`; line 159 executes `elif trust_level <= 1:`, raising `TypeError`.
- **Proposed Fix:** Coerce and validate `trust_level` (treat `None` or non-numeric values as missing/0 and emit a defect).

---

### Probe 3: Empty defects list

#### 3a. `evidence_audit={"findings": []}`
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": []}, {"fields": {}}, {"ok": True, "errors": []}), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 1.0, "overall": 0.76, "provenance_quality": 0.5}}
  ```
- **Analysis:** Passes decision check (`APPROVED_FOR_HUMAN_REVIEW`), though `evidence_support=0.7` is lower than having minor findings (`1.0`, see Probe 6d / **K1-QG-05**).

#### 3b. `evidence_audit={"findings": [], "evidence_classification": {"date": "conflicting"}}` (real G1 `audit_evidence` output shape)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [], "evidence_classification": {"date": "conflicting"}}, {"fields": {}}, {"ok": True, "errors": []}), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 1.0, "overall": 0.76, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-05** (High)
- **Root Cause:** `scripts/quality_gate.py:250` checks `evidence_audit.get("classification")` (a single string), whereas `scripts/llm/evidence.py:audit_evidence()` returns `evidence_classification` (a `dict[field, category]`). Thus real G1 `"conflicting"` classifications are ignored for `evidence_support`, leaving `evidence_support=0.7` and `overall=0.76`.
- **Proposed Fix:** Support both `evidence_classification` (aggregating/mapping per-field categories, worst-case or mean) and legacy `classification`.

---

### Probe 4: Malformed defect structures (missing keys, wrong types)

#### 4a. Finding missing all keys (`{}`)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: only minor defects found (: )", "findings": [{"code": "", "field": null, "message": "", "severity": "minor"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 0.56, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-02** (High)
- **Root Cause:** `ef.get("severity_hint", "minor")` (`scripts/quality_gate.py:139`) defaults unknown/unlabelled defects to `"minor"`, allowing malformed defects to approve.

#### 4b. Finding with uppercase `"CRITICAL"` severity
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "CRITICAL", "code": "c1", "message": "bad"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [{"code": "c1", "field": null, "message": "bad", "severity": "CRITICAL"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 0.56, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-02** (High)
- **Root Cause:** `_has_critical_finding`, `_has_major_finding`, and `decision_reason` compare exact lowercase strings (`== "critical"`, `== "major"`, `== "minor"`). `"CRITICAL"` fails all checks and produces `APPROVED_FOR_HUMAN_REVIEW: no defects found` despite a `"CRITICAL"` finding in `findings`.

#### 4c. Finding with `severity_hint: None`
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": None, "code": "c1", "message": "bad"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [{"code": "c1", "field": null, "message": "bad", "severity": null}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 0.56, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-02** (High)
- **Proposed Fix (for 4a-4c):** Normalize `severity_hint` via `.strip().lower()` and fail closed (e.g., treat missing/unknown/unrecognized severity as `"major"` or `"critical"` rather than `"minor"` or silent pass).

#### 4d–4e, 4g–4i. Wrong types in `findings`, `provenance`, `code`
- **Commands & Actual Outputs:**
  - **4d** (`findings: ["critical_error"]`):
    `AttributeError: 'str' object has no attribute 'get'`
  - **4e** (`findings: {"severity_hint": "critical"}`):
    `AttributeError: 'str' object has no attribute 'get'`
  - **4g** (`provenance["fields"]["date"] = "ok"`):
    `AttributeError: 'str' object has no attribute 'get'`
  - **4h** (`trust_level = "2"`):
    `TypeError: '<=' not supported between instances of 'str' and 'int'`
  - **4i** (`code = ["x"]`):
    `TypeError: cannot use 'list' as a dict key (unhashable type: 'list')`
- **Defect ID:** **K1-QG-03** (High)
- **Root Cause:** Zero `isinstance(..., dict|list)` type guards before calling `.get()`, iterating, comparing `<=`, or indexing `groups[code]`.
- **Proposed Fix:** Validate container and element types at ingestion; coerce `code` to `str` and emit a `critical` malformed-input finding rather than crashing.

#### 4f. Multiple malformed findings missing `code`
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "minor", "message": "m1"}, {"severity_hint": "major", "message": "m2"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "QUARANTINED", "decision_reason": "Major defect detected: : m2", "findings": [{"code": "", "field": null, "message": "m2", "severity": "major"}], "scores": {"evidence_support": 0.925, "factual_confidence": 0.4, "overall": 0.588, "provenance_quality": 0.5}}
  ```
- **Analysis:** Both findings default to `code=""`, so `_deduplicate_findings` drops `m1` (see **K1-QG-04**). Also `evidence_support=0.925` is inflated despite a major defect (see **K1-QG-05**).

#### 4k. `validation["errors"]` as a string (`"bad date"`)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, None, None, {"errors": "bad date", "ok": False}), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: validation_error: b", "findings": [{"code": "validation_error", "field": null, "message": "b", "severity": "critical"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.1, "overall": 0.4, "provenance_quality": 0.5}}
  ```
- **Analysis:** Iterates over string characters (`"b"`, `"a"`, `"d"`, ...) and then deduplication drops everything except `"b"` (**K1-QG-03** + **K1-QG-04**).

---

### Probe 5: Contradictory severity classifications (`critical` + `minor` on same field)

#### 5a. Same field (`"date"`), different codes (`minor` + `critical`)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "minor", "code": "missing_citation", "field": "date", "message": "minor issue"}, {"severity_hint": "critical", "code": "contradictory_evidence", "field": "date", "message": "critical issue"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: contradictory_evidence: critical issue", "findings": [{"code": "missing_citation", "field": "date", "message": "minor issue", "severity": "minor"}, {"code": "contradictory_evidence", "field": "date", "message": "critical issue", "severity": "critical"}], "scores": {"evidence_support": 0.85, "factual_confidence": 0.2, "overall": 0.485, "provenance_quality": 0.5}}
  ```
- **Analysis:** Decision is safely `REJECTED` and both findings are preserved, though `evidence_support` rises from `0.7` (1 critical) to `0.85` because adding a `minor` defect dilutes `(0.3) / total`!

#### 5b. Same field (`"date"`), SAME code (`minor` + `critical`)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "minor", "code": "date_issue", "field": "date", "message": "minor issue"}, {"severity_hint": "critical", "code": "date_issue", "field": "date", "message": "critical issue"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: date_issue: critical issue", "findings": [{"code": "date_issue", "field": "date", "message": "critical issue", "severity": "critical"}], "scores": {"evidence_support": 0.85, "factual_confidence": 0.2, "overall": 0.485, "provenance_quality": 0.5}}
  ```
- **Analysis:** Keeps `critical` (`REJECTED`) and drops the `minor` entry.

#### 5c. Different fields (`"date"` critical, `"deaths"` minor), SAME code
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "critical", "code": "shared_code", "field": "date", "message": "critical on date"}, {"severity_hint": "minor", "code": "shared_code", "field": "deaths", "message": "minor on deaths"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: shared_code: critical on date", "findings": [{"code": "shared_code", "field": "date", "message": "critical on date", "severity": "critical"}], "scores": {"evidence_support": 0.85, "factual_confidence": 0.2, "overall": 0.485, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-04** (High) — `"deaths"` finding is silently dropped because deduplication ignores `field`.

#### 5d. `_classify_severity` dead-code cross-contamination
- **Command:**
  ```bash
  python3 -c 'from scripts.quality_gate import _classify_severity; print(_classify_severity("missing_citation", "minor msg", {"findings": [{"severity_hint": "critical", "code": "other"}]}, None, None))'
  ```
- **Actual Output:**
  ```text
  critical
  ```
- **Defect ID:** **K1-QG-08** (Low) — Unused helper returns `"critical"` for any finding if `evidence_audit` contains any critical finding or `validation.errors` is non-empty.

---

### Probe 6: Deduplication edge cases

#### 6a. Duplicate critical defects (same code, different fields)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "critical", "code": "cross_record_copy", "field": "date", "message": "copied date"}, {"severity_hint": "critical", "code": "cross_record_copy", "field": "casualties", "message": "copied casualties"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: cross_record_copy: copied date", "findings": [{"code": "cross_record_copy", "field": "date", "message": "copied date", "severity": "critical"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.2, "overall": 0.44, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-04** (High) — `casualties` critical finding is lost; `critical_count` in `factual_confidence` sees 1 instead of 2 (`0.2` instead of `0.0`).

#### 6b. Duplicate critical via `validation["errors"]`
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, None, None, {"errors": ["err1", "err2", "err3"], "ok": False}), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: validation_error: err1", "findings": [{"code": "validation_error", "field": null, "message": "err1", "severity": "critical"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.1, "overall": 0.4, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-04** (High) — `err2` and `err3` are completely dropped because all validation errors hardcode `code="validation_error"`.

#### 6c. Duplicate critical via `provenance` `trust_level=0` on 2 fields
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, None, {"fields": {"date": {"trust_level": 0}, "deaths": {"trust_level": 0}}}, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: no_provenance: No provenance evidence for field 'date'", "findings": [{"code": "no_provenance", "field": "date", "message": "No provenance evidence for field 'date'", "severity": "critical"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.2, "overall": 0.29, "provenance_quality": 0.0}}
  ```
- **Defect ID:** **K1-QG-04** (High) — `"deaths"` `no_provenance` finding is dropped.

#### 6d. Duplicate minor defects (same code, different fields)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "minor", "code": "missing_citation", "field": "date", "message": "m1"}, {"severity_hint": "minor", "code": "missing_citation", "field": "sea", "message": "m2"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: only minor defects found (missing_citation: m1)", "findings": [{"code": "missing_citation", "field": "date", "message": "m1", "severity": "minor"}], "scores": {"evidence_support": 1.0, "factual_confidence": 0.5, "overall": 0.65, "provenance_quality": 0.5}}
  ```
- **Analysis:** Drops `"sea"` minor finding (**K1-QG-04**), AND computes `evidence_support=1.0`—higher than `0.7` when zero defects exist (**K1-QG-05**).

#### 6e. Duplicate minor then major with same code
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "minor", "code": "c", "field": "date", "message": "minor first"}, {"severity_hint": "major", "code": "c", "field": "date", "message": "major second"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "QUARANTINED", "decision_reason": "Major defect detected: c: major second", "findings": [{"code": "c", "field": "date", "message": "major second", "severity": "major"}], "scores": {"evidence_support": 0.925, "factual_confidence": 0.4, "overall": 0.588, "provenance_quality": 0.5}}
  ```
- **Analysis:** Order-independent selection of `major` over `minor` works (`QUARANTINED`), though `evidence_support=0.925` is still inflated.
- **Proposed Fix (for K1-QG-04):** Preserve all distinct findings in `result["findings"]` (or deduplicate only for scoring, keyed by `(field, evidence_string)` / `(code, field, message)` rather than bare `code`).

---

### Probe 7: Confidence values out of `[0, 1]`

#### 7a. `parsed` field confidences `-0.5` and `2.5`
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({"suggested_fields": {"date": {"confidence": -0.5}, "sea": {"confidence": 2.5}}}, {"name": "Ship"}, None, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 0.56, "provenance_quality": 0.5}}
  ```
- **Analysis:** `parsed` confidences are ignored (**K1-QG-07**).

#### 7b. `provenance` `trust_level=10` (`> 4`)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, None, {"fields": {"date": {"trust_level": 10}}}, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 1.16, "provenance_quality": 2.5}}
  ```
- **Defect ID:** **K1-QG-06** (Medium) — `provenance_quality=2.5` and `overall=1.16`, exceeding `[0, 1]`.

#### 7c. `provenance` `trust_level=-2` (`< 0`)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, None, {"fields": {"date": {"trust_level": -2}}}, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "QUARANTINED", "decision_reason": "Major defect detected: unsupported_claim: Low provenance trust level -2 for field 'date'", "findings": [{"code": "unsupported_claim", "field": "date", "message": "Low provenance trust level -2 for field 'date'", "severity": "major"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.4, "overall": 0.22, "provenance_quality": -0.5}}
  ```
- **Defect ID:** **K1-QG-06** (Medium) — Negative `provenance_quality=-0.5`, AND `trust_level=-2` falls into `elif trust_level <= 1:` (`major`/`QUARANTINED`) instead of `critical`/`REJECTED` because line 151 checks `trust_level == 0`.
- **Proposed Fix:** Clamp `trust_level` to `[0, 4]` for scoring (or flag out-of-range `trust_level` as invalid) and change `if trust_level == 0:` to `if trust_level <= 0:`.

#### 7d. 3 critical findings with distinct codes (fallback `evidence_support`)
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, {"findings": [{"severity_hint": "critical", "code": "c1", "message": "m1"}, {"severity_hint": "critical", "code": "c2", "message": "m2"}, {"severity_hint": "critical", "code": "c3", "message": "m3"}]}, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "REJECTED", "decision_reason": "Critical defect detected: c1: m1; c2: m2; c3: m3", "findings": [{"code": "c1", "field": null, "message": "m1", "severity": "critical"}, {"code": "c2", "field": null, "message": "m2", "severity": "critical"}, {"code": "c3", "field": null, "message": "m3", "severity": "critical"}], "scores": {"evidence_support": 0.7, "factual_confidence": 0.0, "overall": 0.36, "provenance_quality": 0.5}}
  ```
- **Analysis:** `evidence_support` stays at `0.7` even when 100% of findings are `critical` (**K1-QG-05**).

---

### Probe 8: Empty record

#### 8a. Empty `record={}` with `None` inputs
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({}, {}, None, None, None), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 0.5, "overall": 0.56, "provenance_quality": 0.5}}
  ```

#### 8b. Empty `record={}` with non-empty `parsed` claims
- **Command:**
  ```bash
  python3 -c 'import json; from scripts.quality_gate import evaluate_enrichment; print(json.dumps(evaluate_enrichment({"suggested_fields": {"date": {"value": "1945-01-30", "confidence": 0.99}}}, {}, {"findings": []}, {"fields": {}}, {"ok": True, "errors": []}), sort_keys=True))'
  ```
- **Actual Output:**
  ```json
  {"decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found", "findings": [], "scores": {"evidence_support": 0.7, "factual_confidence": 1.0, "overall": 0.76, "provenance_quality": 0.5}}
  ```
- **Defect ID:** **K1-QG-07** (Medium)
- **Root Cause:** `record` and `parsed` are never inspected inside `evaluate_enrichment`. An enrichment against an empty `record={}` (with no provenance fields and no G1 evidence classification) receives `APPROVED_FOR_HUMAN_REVIEW` and `overall=0.76`.
- **Proposed Fix:** Require non-empty `record` (or emit a `critical`/`major` finding when `record` is empty/non-dict) and fail closed when `parsed` has claims without corresponding `provenance` entries.
