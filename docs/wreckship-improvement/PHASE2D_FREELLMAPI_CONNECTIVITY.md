# PHASE 2D — FreeLLMAPI Connectivity Report (WRECKSHIP Task 4, spec Part B)

**Agent:** B2 (connectivity tests) · **Date:** 2026-12-20 · **Branch:** `phase2/security-and-ai-readiness`
**Test tool:** [scripts/llm/test_connectivity.py](../../scripts/llm/test_connectivity.py) (stdlib only)
**Adapter under test:** [scripts/llm/freellmapi.py](../../scripts/llm/freellmapi.py) (agent B1, imported OK — used for authed checks)
**Spec:** [DATA_QUALITY_AND_FREELLMAPI_SPEC.md](specs/DATA_QUALITY_AND_FREELLMAPI_SPEC.md) Part B

---

## 1. Configuration summary

| Item | Value |
|---|---|
| Base URL | `http://127.0.0.1:31415/v1` (locally running FreeLLMAPI instance; process `FreeLLMAP` PID 52152, verified by coordinator) |
| API key env var / GitHub secret name | `FREELLMAPI_API_KEY` (adapter env var name matches the secret name exactly — zero mapping) |
| Model env var | `WRECKSHIP_LLM_MODEL` (default `auto`) |
| Base URL env var | `WRECKSHIP_LLM_BASE_URL` (test default: `http://127.0.0.1:31415/v1`) |
| Key handling in tests | Read once from `$FREELLMAPI_API_KEY`, sent only in the `Authorization: Bearer` header; never printed, never stored, never echoed in errors. Test 6 is a self-scrub that fails the suite if the key value ever appears in captured output. |

### ⚠️ Localhost implication (decision recorded)

`127.0.0.1` is **unreachable from GitHub Actions runners**. Consequences:

- Live connectivity tests **and the 20-record enrichment pilot must run locally on this machine.**
- For CI, the base URL would need a publicly reachable host (tunnel, LAN-exposed instance, or hosted deployment) — **user decision, deferred to a later phase.**
- The GitHub secret `FREELLMAPI_API_KEY` remains correctly named now; only `WRECKSHIP_LLM_BASE_URL` would change for CI.

---

## 2. Test suite design

Six checks, each reported as `{name, status: pass|fail|skipped|blocked, detail, latency_ms}`:

| # | Test | What it proves |
|---|---|---|
| 1 | `server_up` | GET `{base}/models` **without** auth → HTTP 401 with `{"error":{"type":"authentication_error"}}`. Proves server up **and** auth enforced **and** OpenAI-compatible error shape. |
| 2 | `openapi_available` | GET `{base}/openapi.json` → paths (names only), `/chat/completions` presence, `response_format` / `json_object` declaration in the schema. |
| 3 | `docs_available` | GET `{base}/docs` → status only (200/404 both fine, informational). |
| 4 | `models_list` | GET `{base}/models` **with** Bearer key → 200, model count + IDs + which `auto*` aliases are declared. `blocked` without key. |
| 5 | `chat_smoke` | POST `{base}/chat/completions` with key, `max_tokens=10`, prompt "Reply with the single word: OK" → content, `x-routed-via`, usage, latency. |
| 5b | `chat_json_mode` | Same call with `response_format: {"type":"json_object"}`, prompt `Return JSON {"ok": true}` → reply must `json.loads`. Runs only when test 2 advertises json support. |
| 6 | `security_scrub` | Scans everything the suite is about to print for the raw key value → `scrub: clean` or self-flagging fail. |

CLI: `--base-url` (default `$WRECKSHIP_LLM_BASE_URL`, else the localhost URL) · `--authenticated` (require key; unauth checks always run) · `--json`. Exit `0` when no FAIL (blocked/skipped are OK), `1` on any FAIL, `2` on usage error.

---

## 3. Live results (real run, 2026-12-20)

Command: `cd "/Users/eshtiaqahmad/ship wrech " && python3 scripts/llm/test_connectivity.py`

```text
=== FreeLLMAPI connectivity tests ===
base_url : http://127.0.0.1:31415/v1
model    : auto
key      : FREELLMAPI_API_KEY UNSET (authed tests report blocked)
adapter  : scripts/llm/freellmapi.py imported OK (adapter used for authed checks)

1. server_up           pass         10 ms  HTTP 401 without auth; error.type=authentication_error — server up, auth enforced, OpenAI-compatible error shape confirmed
2. openapi_available   pass          1 ms  HTTP 200; 34 paths; {base}/chat/completions present: True; response_format declared: True; json_object mentioned: False; paths: /api/chat, /api/embed, /api/embeddings, /api/generate, /api/show, /api/tags, /api/version, /v1/audio/speech, /v1/audio/transcriptions, /v1/chat/completions, /v1/completions, /v1/decisions, /v1/decisions/models, /v1/embeddings, /v1/images/generations, /v1/messages, /v1/messages/count_tokens, /v1/models, /v1/models/{id}, /v1/responses …
3. docs_available      pass          0 ms  HTTP 200 (Swagger UI exposed)
4. models_list         blocked       0 ms  set FREELLMAPI_API_KEY in your shell (value never requested or stored by tests)
5. chat_smoke          blocked       0 ms  set FREELLMAPI_API_KEY in your shell (value never requested or stored by tests)
5b. chat_json_mode     blocked       0 ms  set FREELLMAPI_API_KEY in your shell (value never requested or stored by tests)
6. security_scrub      pass          0 ms  scrub: clean (key not set; no authed requests made)

summary: 4 pass, 0 fail, 3 blocked, 0 skipped  →  exit 0
```

Latencies across three runs: server_up 8–13 ms, openapi 1–2 ms, docs 0–1 ms — all local-loopback, well within budget. **Zero FAILs; exit code 0.**

### `--json` output (machine-readable, truncated at 50 lines as verified)

```text
{
    "config": {
        "base_url": "http://127.0.0.1:31415/v1",
        "model": "auto",
        "key_env": "FREELLMAPI_API_KEY",
        "key_set": false,
        "adapter": "scripts/llm/freellmapi.py imported OK (adapter used for authed checks)"
    },
    "summary": { "pass": 4, "fail": 0, "blocked": 3, "skipped": 0, "ok": true, "exit_code": 0 },
    "results": [ … full per-test rows with extra evidence fields … ]
}
```

### `--authenticated` guard (no key set)

```text
ERROR: --authenticated requires FREELLMAPI_API_KEY to be set in the environment (the value is never read by this script beyond the Authorization header).
EXIT=2
```

---

## 4. Server surface discovered (from openapi.json, unauthenticated)

- **34 paths** exposed. OpenAI-compatible set: `/v1/chat/completions`, `/v1/completions`, `/v1/models`, `/v1/models/{id}`, `/v1/embeddings`, `/v1/responses`, `/v1/messages` (+ `count_tokens`), `/v1/audio/speech`, `/v1/audio/transcriptions`, `/v1/images/generations`.
- Also: `/v1/decisions`, `/v1/decisions/models` (router introspection), plus Ollama-native `/api/chat`, `/api/generate`, `/api/embed(dings)`, `/api/tags`, `/api/show`, `/api/version` — the instance appears to proxy a local Ollama backend.
- **Swagger UI live at `/docs`** (HTTP 200) — full interactive schema available for later-phase contract work.

### json_mode verdict (from schema; needs authed confirmation)

- `response_format` **is declared** in the schema, but the literal `json_object` token does **not** appear anywhere in `openapi.json`.
- Verdict: **json support "declared, unconfirmed."** Test 5b will run automatically once the key is set and settle it empirically. If 5b fails, the adapter's spec-B2 fallback (prompt-level JSON contract + strict `json.loads` + one re-ask) is already implemented in B1's `FreeLLMClient.chat(json_mode=False)` path.

### Routed-model behavior (`x-routed-via`)

- Not observable unauthenticated (401 responses carry no routing header). Test 5 records it on every authed run; B1's adapter also falls back to the response body's `model` field when the header is absent. Until the key is set: **pending**.

---

## 5. Key availability audit (var NAME only — values never read)

| Location | `FREELLMAPI_API_KEY` present? |
|---|---|
| `~/.zshrc` | no |
| `~/.zprofile` | no |
| `~/.zshenv` | no |
| `~/.profile`, `~/.zsh_sessions`, launchctl env | no |
| Repo `.env` / `.env.local` | no `.env*` files exist |
| This test shell | no |

**Conclusion: the key is not yet exported anywhere the tests can read it.** Tests 4, 5, 5b are therefore honestly `blocked`, not failed — by design, so nothing can be mistaken for a passing authed check. The value was never requested, never printed, never stored; the final scrub check confirms no key material appears in this report.

**To unblock** (user action, in the shell that runs the pilot):

```sh
export FREELLMAPI_API_KEY='<your key>'   # value never requested or stored by tests
python3 scripts/llm/test_connectivity.py --authenticated
```

---

## 6. What remains blocked

| Item | Status | Unblock path |
|---|---|---|
| `models_list` (model inventory + count) | blocked — needs key | set `FREELLMAPI_API_KEY`, rerun with `--authenticated` |
| `chat_smoke` (`x-routed-via`, usage, latency, `auto` acceptance) | blocked — needs key | same |
| `chat_json_mode` (5b parse validation) | blocked — needs key; also gated on test 2's json advertisement (currently "declared, unconfirmed") | same |
| CI execution | blocked by design — `127.0.0.1` unreachable from Actions runners | user decision: publicly reachable host (later phase); secret name already correct |
| Everything else | **nothing blocked** — server up, auth enforced, OpenAI error shape confirmed, schema + docs mapped, adapter imports clean | — |

## 7. Exit criteria status (spec B4)

1. ~~`client.models()` confirms base URL + auth + catalog~~ → **armed**: test 4 runs it the moment the key is set; unauth-side proof of reachability + auth already done.
2. ~~Smoke chat validating `x-routed-via`, usage, latency~~ → **armed**: test 5.
3. 20-record pilot → gated on 1–2 + key, per `PILOT_DESIGN_20_RECORDS.md`.
