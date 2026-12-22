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