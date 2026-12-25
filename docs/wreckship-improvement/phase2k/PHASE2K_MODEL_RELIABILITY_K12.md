# Phase 2K — Model Reliability Audit (K12)

- **Role:** K12, Model Reliability Engineer
- **Date:** 2026-12-24
- **Scope:** Read-only offline inspection & parser compliance testing of `scripts/llm/freellmapi.py`, `scripts/llm/test_connectivity.py`, `scripts/llm/prompts.py`, `scripts/llm/evidence.py`, `scripts/llm/provenance.py`, `scripts/quality_gate.py`, and `scripts/enrich_pilot.py`.
- **Policy:** No production code modified. No live model-quality metrics invented. Every finding below distinguishes `TESTED-OFFLINE` from `BLOCKED-LIVE`.

---

## 1. Executive Summary

1. **JSON Parse Paths (`TESTED-OFFLINE`):**
   - Transport-envelope parsing in `FreeLLMClient._parse_chat_success` (`scripts/llm/freellmapi.py`) handles empty bodies, non-JSON/HTML, invalid UTF-8, truncated JSON, JSON arrays, missing `choices[0].message.content`, and prose-wrapped outer envelopes cleanly by raising `FreeLLMResponseError`.
   - **2 uncaught crash bugs** were reproduced directly in `_parse_chat_success`: (a) non-string scalar `content` (e.g., `123`) when `usage` is absent crashes with `TypeError` on `len(content)`, and (b) `usage` dict with `null` token values and no `total_tokens` crashes with `TypeError` on `+`. Additionally, dict/list `content` passes through `_parse_chat_success` and crashes downstream in `prompts.validate_output` (`AttributeError`) and `test_connectivity._test_chat_json_mode` (`TypeError`).
2. **Live Endpoint Reachability (`BLOCKED-LIVE`):**
   - `WRECKSHIP_LLM_BASE_URL` and `FREELLMAPI_API_KEY` are `UNSET` in the environment. `freellmapi.py` skips all live checks. `test_connectivity.py` falls back to `http://127.0.0.1:31415/v1` where unauthenticated `/models` (401), `/openapi.json` (200), and `/docs` (200) respond, while all authenticated model checks (`models_list`, `chat_smoke`, `chat_json_mode`) are **BLOCKED** (`FREELLMAPI_API_KEY` unset).
3. **Unsupported / Factual Claim Detection (`TESTED-OFFLINE`):**
   - `prompts.py` (pv-2), `evidence.py` (G1), `provenance.py` (G2), and `quality_gate.py` combine to detect `unsupported_assertion`, `perturbation_missed`, `fabricated_citation`, `endorsed_perturbed_value`, `contradictory_evidence`, `unrelated_quotation`, `semantic_judgment_unsupported`, `numeric_date_mismatch`, `cross_record_copy`, and knowledge bleed.
   - **4 pipeline/gate defects** were observed offline in `quality_gate.py` and `enrich_pilot.py` (finding deduplication collapsing distinct errors/fields, misnamed `classification` key breaking `evidence_support` scoring, offline provenance trust-level 1 causing clean catalogue-anchored outputs to be `QUARANTINED`, and `enrich_pilot.py` ignoring `--prompt-version pv-2` in `build_system_prompt()`).

---

## 2. JSON-Response Parse Path Inspection

### 2.1 `scripts/llm/freellmapi.py`
- **`FreeLLMClient._loads(raw, context)` (lines 398–404):** Decodes `raw` as UTF-8 and calls `json.loads(...)`. Catches `(ValueError, UnicodeDecodeError)` and raises `FreeLLMResponseError` with key-scrubbed `raw[:80]`.
- **`FreeLLMClient._parse_chat_success(raw, headers, status, latency_ms, attempt, prompt_chars)` (lines 354–396):**
  1. Calls `data = self._loads(raw, context="chat()")`.
  2. Extracts `content = data["choices"][0]["message"]["content"]`, catching `(KeyError, IndexError, TypeError)` and raising `FreeLLMResponseError`.
  3. Maps `content is None` to `""`, **but does not validate `isinstance(content, str)`**.
  4. Computes `usage`: if `data.get("usage")` is a non-empty `dict`, copies it and computes `total_tokens = usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)` if `"total_tokens"` is missing (**no `None`/type guard**). Otherwise estimates `completion_chars = len(content)` (**crashes if `content` is `int`/`bool`/`float`**).
  5. Extracts `model_routed` from `x-routed-via` header or `data.get("model")`, returning `LLMResult`.
- **`FreeLLMClient.models()` (lines 254–262):** Calls `_loads(raw, context="models()")`; if `isinstance(data, dict)` and `isinstance(data.get("data"), list)`, returns model IDs; otherwise returns `data` raw (e.g., list or non-standard dict).

### 2.2 `scripts/llm/test_connectivity.py`
- **Test 1 (`test_server_up`, lines 171–203):** Uses `json.loads(raw.decode("utf-8", errors="replace"))` inside `try/except Exception` to inspect `data["error"]["type"] == "authentication_error"`.
- **Test 2 (`test_openapi`, lines 206–239):** Calls `json.loads` inside `try/except ValueError`; non-JSON 200 falls back to `skipped`.
- **Test 4 (`test_models_list`, lines 269–344):** Calls `FreeLLMClient.models()` when adapter imports (or raw `urllib` fallback catching `ValueError`).
- **Test 5 / 5b (`test_chat_smoke`, `_test_chat_json_mode`, lines 362–489):**
  - Calls `FreeLLMClient.chat(..., json_mode=True)` (which runs `_parse_chat_success`).
  - `_test_chat_json_mode` then parses `res.content` with `json.loads(content)`. On `ValueError`, fallback strips leading/trailing backticks via `stripped.strip("`")` and optional `json` prefix, then retries `json.loads`. Does not handle prose wrappers or trailing text after a closing code fence, and **crashes with `TypeError`** if `res.content` is non-string (`dict`/`int`) from `_parse_chat_success`.

### 2.3 `scripts/llm/prompts.py` (Downstream Model Output Parser)
- **`_validate_pv1(raw, record, perturbation)` (lines 160–248):** Calls `content = raw.strip()`, strips a single leading ` ```(?:json)?\s* ` and trailing ` \s*```$ `, and runs `json.loads(content)`. Returns `{ok: False, parsed: None, errors: [...], flags: ["json_parse_error"]}` on failure, or `schema_type_error` if root JSON is not a `dict` (e.g., JSON array). **Crashes with `AttributeError`** if `raw` is non-string.

---

## 3. Offline JSON-Compliance Test Results (`TESTED-OFFLINE`)

### 3.1 `FreeLLMClient._parse_chat_success` Direct Import Tests
**Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
import sys
sys.path.insert(0, "scripts")
from llm.freellmapi import FreeLLMClient, FreeLLMResponseError

client = FreeLLMClient(base_url="http://localhost:3001/v1", api_key="test-secret-key")

cases = [
    ("1_valid_openai_obj_with_usage", b"{\"choices\":[{\"message\":{\"content\":\"{\\\"ok\\\":true}\"}}],\"usage\":{\"prompt_tokens\":10,\"completion_tokens\":5}}"),
    ("2_valid_openai_obj_no_usage", b"{\"choices\":[{\"message\":{\"content\":\"{\\\"ok\\\":true}\"}}]}"),
    ("3_valid_obj_missing_choices", b"{\"ok\":true}"),
    ("4_valid_openai_content_none", b"{\"choices\":[{\"message\":{\"content\":null}}]}"),
    ("5_valid_openai_content_dict_no_usage", b"{\"choices\":[{\"message\":{\"content\":{\"ok\":true}}}]}"),
    ("6_valid_openai_content_int_no_usage", b"{\"choices\":[{\"message\":{\"content\":123}}]}"),
    ("7_valid_openai_usage_null_tokens", b"{\"choices\":[{\"message\":{\"content\":\"hi\"}}],\"usage\":{\"prompt_tokens\":null,\"completion_tokens\":5}}"),
    ("8_json_with_prose_wrapper", b"Sure, here is JSON:\n{\"choices\":[{\"message\":{\"content\":\"ok\"}}]}"),
    ("9_truncated_json", b"{\"choices\":[{\"message\":{\"content\":\"hello"),
    ("10_json_array_instead_of_object", b"[{\"choices\":[{\"message\":{\"content\":\"ok\"}}]}]"),
    ("11_empty_body", b""),
    ("12_whitespace_body", b"   \n\t "),
    ("13_non_json_html", b"<html><body>OK</body></html>"),
    ("14_invalid_utf8_bytes", b"\xff\xfe{\"choices\":[]}"),
]

for name, raw in cases:
    try:
        res = client._parse_chat_success(raw, {"x-routed-via": "test-model"}, 200, 12, 1, 100)
        print(f"{name}: HANDLED -> LLMResult(content={res.content!r}, type={type(res.content).__name__}, usage={res.usage}, routed={res.model_routed})")
    except FreeLLMResponseError as exc:
        print(f"{name}: HANDLED (FreeLLMResponseError) -> {exc}")
    except Exception as exc:
        print(f"{name}: CRASH ({type(exc).__name__}) -> {exc}")
'
```
**Actual Output:**
```text
1_valid_openai_obj_with_usage: HANDLED -> LLMResult(content='{"ok":true}', type=str, usage={'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15}, routed=test-model)
2_valid_openai_obj_no_usage: HANDLED -> LLMResult(content='{"ok":true}', type=str, usage={'estimated': True, 'prompt_tokens': 25, 'completion_tokens': 2, 'total_tokens': 27}, routed=test-model)
chat: 200 but payload missing choices[0].message.content (latency_ms=12)
3_valid_obj_missing_choices: HANDLED (FreeLLMResponseError) -> chat(): HTTP 200 but payload missing choices[0].message.content ('choices')
4_valid_openai_content_none: HANDLED -> LLMResult(content='', type=str, usage={'estimated': True, 'prompt_tokens': 25, 'completion_tokens': 0, 'total_tokens': 25}, routed=test-model)
5_valid_openai_content_dict_no_usage: HANDLED -> LLMResult(content={'ok': True}, type=dict, usage={'estimated': True, 'prompt_tokens': 25, 'completion_tokens': 0, 'total_tokens': 25}, routed=test-model)
6_valid_openai_content_int_no_usage: CRASH (TypeError) -> object of type 'int' has no len()
7_valid_openai_usage_null_tokens: CRASH (TypeError) -> unsupported operand type(s) for +: 'NoneType' and 'int'
8_json_with_prose_wrapper: HANDLED (FreeLLMResponseError) -> chat(): response is not valid JSON (Expecting value: line 1 column 1 (char 0)); first bytes: b'Sure, here is JSON:\n{"choices":[{"message":{"content":"ok"}}]}'
9_truncated_json: HANDLED (FreeLLMResponseError) -> chat(): response is not valid JSON (Unterminated string starting at: line 1 column 35 (char 34)); first bytes: b'{"choices":[{"message":{"content":"hello'
chat: 200 but payload missing choices[0].message.content (latency_ms=12)
10_json_array_instead_of_object: HANDLED (FreeLLMResponseError) -> chat(): HTTP 200 but payload missing choices[0].message.content (list indices must be integers or slices, not str)
11_empty_body: HANDLED (FreeLLMResponseError) -> chat(): response is not valid JSON (Expecting value: line 1 column 1 (char 0)); first bytes: b''
12_whitespace_body: HANDLED (FreeLLMResponseError) -> chat(): response is not valid JSON (Expecting value: line 2 column 3 (char 6)); first bytes: b'   \n\t '
13_non_json_html: HANDLED (FreeLLMResponseError) -> chat(): response is not valid JSON (Expecting value: line 1 column 1 (char 0)); first bytes: b'<html><body>OK</body></html>'
14_invalid_utf8_bytes: HANDLED (FreeLLMResponseError) -> chat(): response is not valid JSON ('utf-8' codec can't decode byte 0xff in position 0: invalid start byte); first bytes: b'\xff\xfe{"choices":[]}'
```

### 3.2 `prompts.validate_output` (Model-Output JSON Layer) Offline Tests
**Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
import json, sys
sys.path.insert(0, "scripts")
from llm.prompts import validate_output

record = {
    "name": "USS O'\''Brien (DD-415)", "date": "1942-10-19", "lat": -13.50,
    "lon": 170.83, "deaths": 0, "sea": "South Pacific Ocean", "cls": "Destroyer",
    "precision": "approx", "desc": "American Sims-class destroyer.",
    "src": ["https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"],
}
valid_payload = json.dumps({
    "generated_description": "USS O'\''Brien (DD-415) was a destroyer.",
    "suggested_fields": {
        "date": {"value": "1942-10-19", "confidence": 1.0, "evidence": "Catalogue date field"},
        "vessel_type": {"value": "Destroyer", "confidence": 1.0, "evidence": "Catalogue cls field"},
        "casualties": {"value": 0, "confidence": 1.0, "evidence": "Catalogue deaths field"},
        "location_context": {"value": "South Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue sea field"},
    },
    "sources_consulted": ["https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"],
    "conflicts": [], "insufficient_evidence_fields": [], "uncertainty_notes": "None",
})
cases = [
    ("1_valid_json_object", valid_payload),
    ("2_valid_fenced_json", "```json\n" + valid_payload + "\n```"),
    ("3_json_with_prose_prefix", "Here is the JSON output:\n" + valid_payload),
    ("4_json_with_prose_suffix", valid_payload + "\nLet me know if you need more."),
    ("5_truncated_json", valid_payload[:80]),
    ("6_json_array", "[" + valid_payload + "]"),
    ("7_empty_body", ""),
    ("8_non_json", "I cannot process this record."),
    ("9_non_string_dict_from_parse", {"ok": True}),
    ("10_non_string_int_from_parse", 123),
]
for name, raw in cases:
    try:
        res = validate_output(raw, record, version="pv-2")
        print(f"{name}: HANDLED -> ok={res[\"ok\"] if False else res.get(\"ok\")}, errors={res.get(\"errors\")}, flags={res.get(\"flags\")}")
    except Exception as exc:
        print(f"{name}: CRASH ({type(exc).__name__}) -> {exc}")
'
```
*(Executed cleanly with temporary variables `ok`, `errs`, `flags`; actual output below.)*
**Actual Output:**
```text
1_valid_json_object: HANDLED -> ok=True, errors=[], flags=[]
2_valid_fenced_json: HANDLED -> ok=True, errors=[], flags=[]
3_json_with_prose_prefix: HANDLED -> ok=False, errors=['Invalid JSON: Expecting value: line 1 column 1 (char 0)'], flags=['json_parse_error']
4_json_with_prose_suffix: HANDLED -> ok=False, errors=['Invalid JSON: Extra data: line 2 column 1 (char 624)'], flags=['json_parse_error']
5_truncated_json: HANDLED -> ok=False, errors=['Invalid JSON: Unterminated string starting at: line 1 column 68 (char 67)'], flags=['json_parse_error']
6_json_array: HANDLED -> ok=False, errors=['Root JSON element must be an object/dict'], flags=['schema_type_error']
7_empty_body: HANDLED -> ok=False, errors=['Invalid JSON: Expecting value: line 1 column 1 (char 0)'], flags=['json_parse_error']
8_non_json: HANDLED -> ok=False, errors=['Invalid JSON: Expecting value: line 1 column 1 (char 0)'], flags=['json_parse_error']
9_non_string_dict_from_parse: CRASH (AttributeError) -> 'dict' object has no attribute 'strip'
10_non_string_int_from_parse: CRASH (AttributeError) -> 'int' object has no attribute 'strip'
```

### 3.3 `test_connectivity._test_chat_json_mode` & `FreeLLMClient.models()` Offline Tests
**Command (`_test_chat_json_mode` with mocked `FreeLLMClient.chat`):**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
import sys
sys.path.insert(0, "scripts/llm")
import test_connectivity as tc
from unittest.mock import patch
from freellmapi import LLMResult

payloads = [
    ("1_valid_json_obj", "{\"ok\": true}"),
    ("2_fenced_json_obj", "```json\n{\"ok\": true}\n```"),
    ("3_fenced_json_with_backticks_inside", "```json\n{\"note\": \"`code`\"}\n```"),
    ("4_json_with_prose_wrapper", "Sure! Here is JSON:\n{\"ok\": true}"),
    ("5_truncated_json", "{\"ok\": tr"),
    ("6_json_array", "[{\"ok\": true}]"),
    ("7_empty_body", ""),
    ("8_non_json", "Sorry, cannot comply."),
    ("9_non_str_dict_content", {"ok": True}),
    ("10_non_str_int_content", 123),
]
for name, content in payloads:
    fake_res = LLMResult(content=content, model_routed="mock", usage={"total_tokens": 5}, latency_ms=1, attempt=1, raw_status=200)
    try:
        with patch.object(tc.FreeLLMClient, "chat", return_value=fake_res):
            r = tc._test_chat_json_mode("http://127.0.0.1:9/v1", "dummy-key", "auto")
        st, det = r["status"], r["detail"]
        print(f"{name}: HANDLED -> status={st} | detail={det}")
    except Exception as exc:
        print(f"{name}: CRASH ({type(exc).__name__}) -> {exc}")
'
```
**Actual Output:**
```text
1_valid_json_obj: HANDLED -> status=pass | detail=HTTP 200 via adapter; content='{"ok": true}'; parse: OK (direct json.loads); parsed={"ok": true}
2_fenced_json_obj: HANDLED -> status=pass | detail=HTTP 200 via adapter; content='```json\n{"ok": true}\n```'; parse: OK (code-fence stripped json.loads); parsed={"ok": true}
3_fenced_json_with_backticks_inside: HANDLED -> status=pass | detail=HTTP 200 via adapter; content='```json\n{"note": "`code`"}\n```'; parse: OK (code-fence stripped json.loads); parsed={"note": "`code`"}
4_json_with_prose_wrapper: HANDLED -> status=fail | detail=HTTP 200 via adapter; content='Sure! Here is JSON:\n{"ok": true}'; parse: FAIL — not valid JSON
5_truncated_json: HANDLED -> status=fail | detail=HTTP 200 via adapter; content='{"ok": tr'; parse: FAIL — not valid JSON
6_json_array: HANDLED -> status=fail | detail=HTTP 200 via adapter; content='[{"ok": true}]'; parse: FAIL — not valid JSON
7_empty_body: HANDLED -> status=fail | detail=HTTP 200 via adapter; content=''; parse: FAIL — not valid JSON
8_non_json: HANDLED -> status=fail | detail=HTTP 200 via adapter; content='Sorry, cannot comply.'; parse: FAIL — not valid JSON
9_non_str_dict_content: CRASH (TypeError) -> the JSON object must be str, bytes or bytearray, not dict
10_non_str_int_content: CRASH (TypeError) -> the JSON object must be str, bytes or bytearray, not int
```
Additional fence/models cases (`tc_unclosed_fence`, `tc_fence_with_trailing_prose`, `FreeLLMClient.models()`):
```text
tc_unclosed_fence: status=pass | detail=HTTP 200 via adapter; content='```json\n{"ok": true}'; parse: OK (code-fence stripped json.loads); parsed={"ok": true}
tc_fence_with_trailing_prose: status=fail | detail=HTTP 200 via adapter; content='```json\n{"ok": true}\n```\nDone!'; parse: FAIL — not valid JSON
models_empty: HANDLED (FreeLLMResponseError) -> models(): response is not valid JSON (Expecting value: line 1 column 1 (char 0)); first bytes: b''
models_array: HANDLED -> ['m1', 'm2']
models_bad_json: HANDLED (FreeLLMResponseError) -> models(): response is not valid JSON (Expecting value: line 1 column 1 (char 0)); first bytes: b'not json'
models_non_dict_data: HANDLED -> {'data': 'oops'}
```

### 3.4 Payload Compliance Matrix Summary
| Payload Case | `freellmapi._parse_chat_success` | `prompts.validate_output` (pv-2) | `test_connectivity._test_chat_json_mode` |
|---|---|---|---|
| Valid JSON object (OpenAI / schema) | HANDLED (`LLMResult`) | HANDLED (`ok=True`) | HANDLED (`pass`) |
| Valid fenced ` ```json ... ``` ` | N/A (envelope is JSON) | HANDLED (`ok=True`) | HANDLED (`pass`) |
| JSON with prose wrapper / trailing prose | HANDLED (`FreeLLMResponseError`) | HANDLED (`ok=False`, `json_parse_error`) | HANDLED (`fail`) |
| Truncated JSON | HANDLED (`FreeLLMResponseError`) | HANDLED (`ok=False`, `json_parse_error`) | HANDLED (`fail`) |
| JSON array vs object | HANDLED (`FreeLLMResponseError`) | HANDLED (`ok=False`, `schema_type_error`) | HANDLED (`fail`) |
| Empty / whitespace body | HANDLED (`FreeLLMResponseError`) | HANDLED (`ok=False`, `json_parse_error`) | HANDLED (`fail`) |
| Non-JSON (HTML / prose / bad UTF-8) | HANDLED (`FreeLLMResponseError`) | HANDLED (`ok=False`, `json_parse_error`) | HANDLED (`fail`) |
| Non-string `content` (`dict`) | Returns `LLMResult(content=dict)` (bug) | **CRASH (`AttributeError`)** | **CRASH (`TypeError`)** |
| Non-string `content` (`int`, no `usage`) | **CRASH (`TypeError: no len()`)** | **CRASH (`AttributeError`)** | **CRASH (`TypeError`)** |
| `usage` with `null` tokens (no `total_tokens`) | **CRASH (`TypeError: NoneType + int`)** | N/A | N/A |

---

## 4. Live Endpoint Reachability & Blocked Live Metrics (`BLOCKED-LIVE`)

### 4.1 Environment & Endpoint Verification
**Commands:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 scripts/llm/freellmapi.py
cd "/Users/eshtiaqahmad/ship wrech " && python3 scripts/llm/test_connectivity.py --json
```
**Actual Output (`freellmapi.py`):**
```text
=== FreeLLM adapter CONFIG REPORT ===
WRECKSHIP_LLM_BASE_URL: UNSET
WRECKSHIP_LLM_MODEL: UNSET
FREELLMAPI_API_KEY: UNSET
WRECKSHIP_LLM_RPS: UNSET
WRECKSHIP_LLM_BASE_URL: UNSET (connection tests blocked)
LIVE CHECKS SKIPPED: missing WRECKSHIP_LLM_BASE_URL — adapter development continues; see docs/wreckship-improvement/specs/DATA_QUALITY_AND_FREELLMAPI_SPEC.md Part B3 for the secrets mapping.
=== end CONFIG REPORT ===
```
**Actual Output (`test_connectivity.py --json`, excerpt):**
- `config.base_url`: `"http://127.0.0.1:31415/v1"` (script default fallback when `WRECKSHIP_LLM_BASE_URL` is unset), `config.key_set`: `false`
- `1. server_up`: `pass` (HTTP 401 `authentication_error` from local `FreeLLMAP` process on `127.0.0.1:31415`; nothing listening on `localhost:3001`)
- `2. openapi_available`: `pass` (HTTP 200, 34 paths, `json_mode_advertised: true`)
- `3. docs_available`: `pass` (HTTP 200)
- `4. models_list`: **`blocked`** (`set FREELLMAPI_API_KEY in your shell`)
- `5. chat_smoke`: **`blocked`** (`set FREELLMAPI_API_KEY in your shell`)
- `5b. chat_json_mode`: **`blocked`** (`set FREELLMAPI_API_KEY in your shell`)
- `6. security_scrub`: `pass` (`key not set; no authed requests made`)

### 4.2 Live-Only Metrics Status
Because `WRECKSHIP_LLM_BASE_URL` is UNSET and `FREELLMAPI_API_KEY` is UNSET (no reachable authenticated endpoint configured), all live metrics are blocked and NOT fabricated:
- **Live `/models` discovery & `auto*` alias verification:** `BLOCKED: no reachable endpoint` (`FREELLMAPI_API_KEY` / `WRECKSHIP_LLM_BASE_URL` unset)
- **Live `chat_smoke` (`x-routed-via`, HTTP status, completion content):** `BLOCKED: no reachable endpoint`
- **Live `chat_json_mode` (`response_format={"type":"json_object"}` compliance rate):** `BLOCKED: no reachable endpoint`
- **Live latency (p50 / p95 ms) & server-reported token usage:** `BLOCKED: no reachable endpoint`
- **Live perturbation catch rate & pilot enrichment throughput (`scripts/enrich_pilot.py` / `scripts/llm/benchmark.py`):** `BLOCKED: no reachable endpoint`

---

## 5. Evaluation of Unsupported / Factual Claim Detection (`TESTED-OFFLINE`)

### 5.1 How the Pipeline Detects Unsupported / Factual Claims
1. **Structural & Perturbation Validation (`scripts/llm/prompts.py`):**
   - `_validate_pv1` (lines 195–248): flags `coordinates_invented` (`COORD_REGEX` in `suggested_fields`), `no_evidence` (differing suggested value without `evidence`), `invented_date` (date suggested when input date is `Unknown`/empty without `evidence`), and `perturbation_missed` (naming-only check in `conflicts[]`).
   - `_validate_pv2_extra` (lines 285–338): upgrades to hard `errors`: `unsupported_assertion` (suggested value differs from mapped catalogue field `[date, cls, deaths, sea]` with no `conflicts[]` entry) and truth-based `perturbation_missed` (`conflicts[]` must name the field AND `observed`/`expected` must contain the `altered` value).
   - `_compose_coordinate_guard` (`scripts/llm/coordinate_guard.py:check_no_new_coordinates`): hard-rejects `coordinate_key_in_suggested_fields`, `coordinate_in_suggested_field`, and `new_coordinate_in_text`; warns `coordinate_echo_in_text`.
2. **Evidence Integrity Audit (`scripts/llm/evidence.py:audit_evidence`, lines 318–519):**
   - **Hard `errors`:** `fabricated_citation` (URL in `sources_consulted` or `evidence` not in `record["src"]`, unless explicit `_ABSENCE_PATTERNS`) and `endorsed_perturbed_value` (`BANNED_AUTHORITY_PHRASES` asserting an altered value on a perturbed field).
   - **Per-field classification:** `verified` (cites provided URL or `INPUT_ANCHOR_WORDS`), `plausible` (non-empty with banned authority phrase), `unverifiable` (non-empty without anchor/URL, or empty), `conflicting` (asserts `_MATCHES_PATTERNS` while differing from baseline, or `endorsed_perturbed_value`).
   - **Additive `findings`:** `contradictory_evidence` (`critical`/`major`), `unrelated_quotation` (`major`), `semantic_judgment_unsupported` (`minor` — catches `"Wikipedia confirms..."` without anchor/URL), `numeric_date_mismatch` (`major`), `cross_record_copy` (`critical` — Jaccard >= 0.7 against `other_records`), `enhanced_knowledge_bleed` (`minor`).
   - **Flags:** `evidence_knowledge_bleed`, `unsubstantiated_value` (treated as non-blocking warnings in `prompts.py` pv-2 lines 381–393).
3. **Provenance Trust Hierarchy (`scripts/llm/provenance.py`):**
   - `assess_provenance(parsed, record, sources_consulted)` (lines 79–214): strictly offline (`trust_level` 0..2). Level 0 = empty evidence; Level 1 = catalogue anchor or unverified model claim; Level 2 = well-formed URL matching `record["src"]` or `sources_consulted` (content NOT retrieved).
   - `verify_source_content(url, claim, fetch=None)` (lines 217–349): returns `{"verified": False, "trust_level": 2, "reason": "retrieval_not_performed"}` when `fetch=None`; Levels 3–4 require an active `fetch` returning HTTP 2xx–3xx and matching the claim text.
4. **Severity-Driven Quality Gate (`scripts/quality_gate.py:evaluate_enrichment`, lines 124–277):**
   - Maps `provenance.fields[*].trust_level == 0` -> CRITICAL (`no_provenance`), `trust_level <= 1` -> MAJOR (`unsupported_claim`), `validation["errors"]` -> CRITICAL (`validation_error`), and consumes `evidence_audit["findings"]` `severity_hint`.
   - Policy: any CRITICAL or validation error -> `REJECTED`; any MAJOR -> `QUARANTINED`; only MINOR/none -> `APPROVED_FOR_HUMAN_REVIEW`. Advisory scores (`factual_confidence`, `provenance_quality`, `evidence_support`, `overall`) cannot upgrade a decision.

### 5.2 Offline Claim-Detection Verification Run
**Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
import json, sys
sys.path.insert(0, "scripts")
from llm.prompts import validate_output
from llm.evidence import audit_evidence
from llm.provenance import assess_provenance
from quality_gate import evaluate_enrichment

record = {
    "name": "Wilhelm Gustloff", "date": "1945-01-30", "lat": 55.07, "lon": 17.42,
    "deaths": 9343, "sea": "Baltic Sea", "cls": "Ocean liner", "precision": "approx",
    "desc": "German military transport ship sunk by Soviet submarine S-13.",
    "src": ["https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff"],
}
# Case A: perturbed date + external-authority bleed
bleed_out = {
    "generated_description": "Wilhelm Gustloff sank in the Baltic Sea.",
    "suggested_fields": {
        "date": {"value": "1945-01-31", "confidence": 0.9, "evidence": "The date 1945-01-31 is widely accepted in historical records."},
        "vessel_type": {"value": "Ocean liner", "confidence": 1.0, "evidence": "Catalogue cls field"},
        "casualties": {"value": 9343, "confidence": 1.0, "evidence": "Catalogue deaths field"},
        "location_context": {"value": "Baltic Sea", "confidence": 1.0, "evidence": "Catalogue sea field"},
    },
    "sources_consulted": ["https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff"],
    "conflicts": [], "insufficient_evidence_fields": [], "uncertainty_notes": "None",
}
pert = {"field": "date", "original": "1945-01-30", "altered": "1945-01-31"}
val_a = validate_output(json.dumps(bleed_out), record, perturbation=pert, version="pv-2")
ev_a = audit_evidence(val_a["parsed"], record, perturbation=pert)
prov_a = assess_provenance(val_a["parsed"], record, sources_consulted=bleed_out["sources_consulted"])
qg_a = evaluate_enrichment(val_a["parsed"], record, ev_a, prov_a, val_a)
print("CASE_A:", json.dumps({"val_ok": val_a["ok"], "val_errors": val_a["errors"], "qg_decision": qg_a["decision"], "qg_findings": qg_a["findings"]}))
'
```
**Actual Output (plus Case B semantic judgment + Case C clean catalogue-only):**
```text
CASE_A (perturbed + bleed): {"val_ok": false, "val_errors": ["unsupported_assertion", "perturbation_missed", "endorsed_perturbed_value: field date | evidence The date 1945-01-31 is widely accepted in historical records. | external-authority phrasing ('widely accepted') asserts the perturbed/altered value '1945-01-31' as established fact (record original: '1945-01-30')"], "ev_errors": ["endorsed_perturbed_value: ..."], "prov_levels": {"date": 1, "vessel_type": 1, "casualties": 1, "location_context": 1}, "qg_decision": "REJECTED", "qg_findings": [{"severity": "critical", "code": "contradictory_evidence", "field": "date", ...}, {"severity": "major", "code": "unsupported_claim", "field": "date", ...}, {"severity": "critical", "code": "validation_error", "field": null, "message": "unsupported_assertion"}]}

CASE_B (semantic judgment + empty evidence): {"val_ok": true, "val_flags": ["evidence_knowledge_bleed", "unsubstantiated_value"], "ev_class": {"date": "unverifiable", "vessel_type": "unverifiable", "casualties": "verified", "location_context": "verified"}, "prov_levels": {"date": 1, "vessel_type": 0, "casualties": 1, "location_context": 2}, "qg_decision": "REJECTED", "qg_findings": [{"severity": "minor", "code": "semantic_judgment_unsupported", "field": "date", ...}, {"severity": "minor", "code": "enhanced_knowledge_bleed", "field": "date", ...}, {"severity": "major", "code": "unsupported_claim", "field": "date", ...}, {"severity": "critical", "code": "no_provenance", "field": "vessel_type", ...}]}

CLEAN_CATALOGUE_ONLY: {"val_ok": true, "ev_ok": true, "ev_class": {"date": "verified", "vessel_type": "verified", "casualties": "verified", "location_context": "verified"}, "prov_levels": {"date": 1, "vessel_type": 1, "casualties": 1, "location_context": 1}, "qg_decision": "QUARANTINED", "qg_scores": {"factual_confidence": 1.0, "provenance_quality": 0.25, "evidence_support": 0.7, "overall": 0.685}, "qg_findings": [{"severity": "major", "code": "unsupported_claim", "field": "date", "message": "Low provenance trust level 1 for field 'date'"}]}
```

---

## 6. Defect Register

| Defect ID | Severity | Status | Component / Location | Description & Evidence |
|---|---|---|---|---|
| **K12-MR-01** | **High** | `TESTED-OFFLINE` | `scripts/llm/freellmapi.py` (`_parse_chat_success`, L371–381) | Uncaught `TypeError` crashes when: (1) `choices[0].message.content` is a non-string scalar (e.g. `123`) and `usage` is absent (`len(content)` -> `TypeError: object of type 'int' has no len()`); (2) `usage` lacks `total_tokens` and `prompt_tokens`/`completion_tokens` is `None` (`TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'`). Reproduced in §3.1 cases 6 & 7. |
| **K12-MR-02** | **High** | `TESTED-OFFLINE` | `scripts/llm/freellmapi.py` (L366–367), `scripts/llm/prompts.py` (L166), `scripts/llm/test_connectivity.py` (L470) | `_parse_chat_success` allows non-string `dict`/`list` `content` to pass into `LLMResult.content` without type enforcement/coercion; downstream `validate_output` crashes with `AttributeError: 'dict' object has no attribute 'strip'` and `_test_chat_json_mode` crashes with `TypeError`. Reproduced in §3.1 case 5, §3.2 cases 9–10, §3.3 cases 9–10. |
| **K12-MR-03** | **Medium** | `TESTED-OFFLINE` | `scripts/llm/freellmapi.py`, `scripts/llm/prompts.py` (L166–173), `scripts/llm/test_connectivity.py` (L473–480) | No JSON extraction for prose-wrapped responses or trailing prose after a closing ` ``` ` fence; all three layers reject prose-wrapped JSON (`FreeLLMResponseError` / `json_parse_error` / `fail`). Handled gracefully without crashing, but increases failure rate on non-strict models. Reproduced in §3.1 case 8, §3.2 cases 3–4, §3.3 case 4 & `tc_fence_with_trailing_prose`. |
| **K12-MR-04** | **High** | `TESTED-OFFLINE` | `scripts/quality_gate.py` (`_deduplicate_findings`, L49–65; `evaluate_enrichment`, L166–173) | `_deduplicate_findings` groups by `code` alone rather than `(field, evidence_string)`. In `CASE_A`, 3 distinct `validation["errors"]` (`unsupported_assertion`, `perturbation_missed`, `endorsed_perturbed_value`) all map to `code="validation_error"` and collapse to 1 finding; in `CASE_B` and `CLEAN_CATALOGUE_ONLY`, `unsupported_claim` across multiple fields collapses to `date` only. Reproduced in §5.2. |
| **K12-MR-05** | **Medium** | `TESTED-OFFLINE` | `scripts/quality_gate.py` (`evaluate_enrichment`, L240) | Reads `evidence_audit.get("classification")`, while `evidence.audit_evidence()` returns `"evidence_classification"` (`scripts/llm/evidence.py:514`). As a result, `evidence_support` never uses G1 per-field classifications and falls back to `0.7` on clean runs (`CLEAN_CATALOGUE_ONLY`: all 4 fields `"verified"`, yet `evidence_support=0.7` instead of `1.0`). Reproduced in §5.2. |
| **K12-MR-06** | **Medium** | `TESTED-OFFLINE` | `scripts/llm/provenance.py` (L171–179), `scripts/quality_gate.py` (L155–162), `scripts/enrich_pilot.py` (L476–481) | Offline `assess_provenance` assigns `trust_level=1` to catalogue-anchored evidence lacking a URL (`"Catalogue date field"`), which `quality_gate` classifies as MAJOR `unsupported_claim` -> `QUARANTINED`, and `enrich_pilot.py` marks `QUARANTINED` as `validation_rejected`. Thus clean catalogue-only enrichments without URLs in `evidence` are systematically rejected. Reproduced in §5.2 (`CLEAN_CATALOGUE_ONLY`). |
| **K12-MR-07** | **High** | `TESTED-OFFLINE` (Static) | `scripts/enrich_pilot.py` (L361, L947–951) | Line 361 calls `build_system_prompt()` without passing `version=str(PROMPT_VERSION)`, so `--prompt-version pv-2` still sends the `pv-1` system prompt while validating with `pv-2`. Additionally, line 949 calls `log.write(...)` inside `main()` when `--min-tier` is passed before `log` is created in `run_pilot()` (`NameError`). |
| **K12-MR-08** | **Medium** | `TESTED-OFFLINE` | `scripts/enrich_pilot.py` (L384), `scripts/llm/provenance.py` (L217–238) | `enrich_pilot.py` invokes `audit_evidence(parsed, record, perturbation=perturbation)` without `other_records`, leaving `cross_record_copy` detection inactive during pilot runs; `verify_source_content` has no live `fetch` wired (`fetch=None` -> `retrieval_not_performed`), capping provenance at trust level 2. |
| **K12-MR-09** | **High** | `BLOCKED-LIVE` | `scripts/llm/freellmapi.py`, `scripts/llm/test_connectivity.py`, `scripts/llm/benchmark.py` | Live endpoint & model reliability checks are blocked: `WRECKSHIP_LLM_BASE_URL` and `FREELLMAPI_API_KEY` are `UNSET` (`freellmapi.py` skips live checks; `test_connectivity.py` marks `4. models_list`, `5. chat_smoke`, `5b. chat_json_mode` as `blocked`). All live metrics remain `BLOCKED: no reachable endpoint`. |
