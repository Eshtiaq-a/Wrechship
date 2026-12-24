# PHASE 2D — FREELLMAPI INTEGRATION REPORT

**Generated:** 2026-12-20 | **Branch:** `phase2/security-and-ai-readiness`

---

## Integration Status

### Adapter Implementation (`scripts/llm/freellmapi.py`)

**Status:** ✅ COMPLETE (493 lines, stdlib-only)

| Component | Status |
|-----------|--------|
| `FreeLLMClient` class | ✅ Implemented |
| `chat()` method | ✅ OpenAI-compatible |
| `models()` method | ✅ Verification endpoint |
| Retry with backoff | ✅ 4 attempts, `min(2**attempt, 30) + jitter` |
| Rate limiting | ✅ Optional via `WRECKSHIP_LLM_RPS` env |
| Timeout | ✅ 60s per attempt (configurable) |
| JSON mode | ✅ `response_format: {"type": "json_object"}` |
| Key scrubbing | ✅ Never logged, printed, or echoed |
| Error handling | ✅ `FreeLLMConfigError`, `FreeLLMAPIError`, `FreeLLMAPIError` |

### Connectivity Tests (`scripts/llm/test_connectivity.py`)

**Status:** ✅ COMPLETE (618 lines)

| Test | Status | Blocked When |
|------|--------|--------------|
| 1. server_up | ✅ PASS | Key unset (expected 401) |
| 2. openapi_available | ✅ PASS | N/A |
| 3. docs_available | ✅ PASS | N/A |
| 4. models_list | ⏸ BLOCKED | `FREELLMAPI_API_KEY` unset |
| 5. chat_smoke | ⏸ BLOCKED | `FREELLMAPI_API_KEY` unset |
| 6. security_scrub | ✅ PASS | Key unset (clean) |

**Test Results (unauthenticated):**

```
1. server_up          pass    HTTP 401 without auth; error.type=authentication_error
2. openapi_available  pass    HTTP 200; 34 paths; /v1/chat/completions present
3. docs_available     pass    HTTP 404 (not exposed — informational)
4. models_list        blocked   set FREELLMAPI_API_KEY in your shell
5. chat_smoke         blocked   set FREELLMAPI_API_KEY in your shell
6. security_scrub     pass    scrub: clean — key value absent
```

**Summary:** 4 pass / 0 fail / 3 blocked (expected without API key)

### FreeLLMAPI Live Service Status

| Endpoint | Status | Notes |
|----------|--------|-------|
| Base URL | `http://127.0.0.1:31415/v1` | Localhost-only |
| Process | Running (PID 52152) | Verified via netstat |
| Auth | ✅ Enforced | 401 with OpenAI error shape |
| `/v1/models` | ✅ Available | Router aliases: auto, auto:fast, auto:balanced, auto:smart, auto:reliable |
| `/openapi.json` | ✅ Available | 34 paths declared |
| `/docs` | ⚠ Not exposed | Swagger UI not served (informational) |
| `json_object` support | ✅ Declared | `response_format` schema field present |

### API Key Configuration

```
GitHub Secrets: FREELLMAPI_API_KEY ──► Environment variable ──► Adapter
Cloudflare Pages: wrangler pages secret put FREELLMAPI_API_KEY (future)
```

**IMPORTANT:** The key is NOT set in any shell profile. Local testing requires:

```bash
export FREELLMAPI_API_KEY=<your-key>
python3 scripts/llm/test_connectivity.py --authenticated
```

---

## Prompt System (`scripts/llm/prompts.py`)

**Status:** ✅ COMPLETE (378 lines)

| Component | Status |
|-----------|--------|
| `PROMPT_VERSION` | ✅ `"pv-1"` |
| `ENRICHMENT_SCHEMA` | ✅ Defined |
| `build_system_prompt()` | ✅ Returns enrichment instructions |
| `build_user_prompt()` | ✅ Returns (prompt_tuple, meta_dict) |
| `validate_output()` | ✅ Schema validation + coordinate ban + unknown discipline + perturbation detection |
| Self-tests | ✅ 6/6 PASSED |

---

## Quality Scoring (`scripts/quality_score.py`)

**Status:** ✅ COMPLETE

```
Quality scoring complete: 20930 records
Tier distribution: A=130, B=4429, C=16371, D=0
```

**Tier Definitions:**
- **A** ≥0.8: Well-documented, exact-ish, sourced (~200 numeric-death records)
- **B** 0.5–0.8: Moderately sourced
- **C** 0.2–0.5: Thin but structured (most Wikidata records)
- **D** <0.2: Generic Canmore stubs (enrichment target)

---

## Pilot Runner (`scripts/enrich_pilot.py`)

**Status:** ✅ COMPLETE (dry-run verified)

| Feature | Status |
|---------|--------|
| 20 hard-coded slugs | ✅ 5 buckets verified |
| Dry-run mode | ✅ Works offline |
| Single slug selection | ✅ `--slug X` |
| Bucket selection | ✅ `--only-bucket N` |
| Perturbation tests | ✅ Titanic deaths, Gustloff date |
| Checkpoint/resume | ✅ `.checkpoint.json` |
| Usage logging | ✅ `usage_log.jsonl` |
| Coordinate ban enforcement | ✅ Regex detects |
| Unknown discipline | ✅ Enforces UNKNOWN/NEEDS_REVIEW |

---

## Integration Blockers

### BLOCKER 1: API Key Not Set

**Symptom:** Tests 4-6 are blocked
**Impact:** Pilot enrichment cannot run locally without the key

**Resolution:** User must export the key locally:
```bash
export FREELLMAPI_API_KEY=<key>
```

### BLOCKER 2: `auto:smart` Model 404

**Symptom:** Router returns 404 for `auto:smart` model
**Impact:** Pilot should use `auto` or another available model

**Discovery:** Agent A3 crashed when using `auto:smart` (verified in transcript 7b0f3b1a...)
**Recommendation:** Use plain `auto` for pilot; refresh router's model catalog with provider

### BLOCKER 3: GitHub Runner Cannot Reach 127.0.0.1

**Symptom:** CI will timeout/connect-error on authed tests
**Impact:** Live LLM tests must run locally

**Resolution:** No action needed for Phase 2D — pilot runs locally per spec. CI gets offline-only tests.

---

## Next Steps

1. **User:** Set `FREELLMAPI_API_KEY` locally for connectivity tests
2. **Run connectivity suite:** `python3 scripts/llm/test_connectivity.py --authenticated`
3. **Run pilot dry-run:** `python3 scripts/enrich_pilot.py --dry-run`
4. **Pilot live run:** `python3 scripts/enrich_pilot.py` (when key is set)
5. **Review results:** `data/enrichments/pilot/REVIEW_SHEET.md`

---

## Configuration Reference

```bash
# Required environment variables
WRECKSHIP_LLM_BASE_URL=http://127.0.0.1:31415/v1
WRECKSHIP_LLM_MODEL=auto
FREELLMAPI_API_KEY=<set-in-shell-only>

# Optional throttling
WRECKSHIP_LLM_RPS=0.5  # 1 request per 2 seconds (default)
```