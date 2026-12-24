#!/usr/bin/env python3
"""
FreeLLMAPI connectivity tests — WRECKSHIP Task 4 (spec Part B), agent B2.

Python 3 STDLIB ONLY. Verifies a FreeLLMAPI instance end to end WITHOUT ever
printing or storing the API key: the key is read once from $FREELLMAPI_API_KEY,
sent only in the Authorization header, and test 6 is a self-scrub that proves
the key value never reaches this script's own output (human table or JSON).

Tests
  1. server_up       GET {base}/models WITHOUT auth -> HTTP 401 with an
                     OpenAI-shaped {"error":{"type":"authentication_error"}}
                     body proves: server up + auth enforced + error shape.
  2. openapi_available  GET {base}/openapi.json -> paths (names only),
                     /chat/completions presence, response_format/json_mode
                     declared in the schema (informational).
  3. docs_available  GET {base}/docs -> status only (200/404 both fine).
  4. models_list     GET {base}/models WITH Bearer key -> 200 + model COUNT
                     and IDs (config, safe to print) + which 'auto*' router
                     aliases are declared. 'blocked' when the key is unset.
  5. chat_smoke      POST {base}/chat/completions WITH key, model from
                     $WRECKSHIP_LLM_MODEL (default 'auto'), max_tokens=10 ->
                     content, x-routed-via, usage, latency.
      5b. chat_json_mode  same call with response_format {"type":"json_object"}
                     and prompt 'Return JSON {"ok": true}' -> validate the
                     reply parses as JSON. Only runs when test 2 detected
                     json_mode support in the schema; otherwise 'skipped'.
  6. security_scrub  scans everything this suite is about to print for the
                     raw key value; redacts it and FAILS if ever found.

Exit codes: 0 = no FAIL ('blocked'/'skipped' are OK), 1 = at least one FAIL,
2 = usage error (e.g. --authenticated without FREELLMAPI_API_KEY set).

Usage
  python3 scripts/llm/test_connectivity.py [--base-url URL] [--authenticated] [--json]

  --base-url       default: $WRECKSHIP_LLM_BASE_URL, else
                   http://127.0.0.1:31415/v1 (the locally running instance)
  --authenticated  require the key to be set, so an authed check can never be
                   mistaken for a passing one when it was only 'blocked';
                   unauthenticated checks always run regardless
  --json           machine-readable summary only (config + counts + results)

NOTE: 127.0.0.1 is unreachable from GitHub Actions runners — this suite (and
any pilot enrichment) must run locally. CI needs a publicly reachable host
(user decision, later phase).

The adapter (scripts/llm/freellmapi.py, agent B1) is imported defensively;
when absent the suite falls back to raw urllib and says so in its output.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

ENV_BASE_URL = "WRECKSHIP_LLM_BASE_URL"
ENV_MODEL = "WRECKSHIP_LLM_MODEL"
ENV_API_KEY = "FREELLMAPI_API_KEY"

DEFAULT_BASE_URL = "http://127.0.0.1:31415/v1"   # locally running instance
DEFAULT_MODEL = "auto"
KEY_MASK = "***REDACTED***"

# Router aliases the spec says FreeLLMAPI accepts (B2 table).
AUTO_ALIASES = ["auto", "auto:fast", "auto:balanced", "auto:smart", "auto:reliable"]


def redact(text: str, key: Optional[str]) -> str:
    """Return text with every occurrence of the key value masked."""
    if key and text and key in text:
        return text.replace(key, KEY_MASK)
    return text


def redact_all(obj: Any, key: Optional[str]) -> None:
    """Recursively redact the key value from strings inside obj (in place)."""
    if not key:
        return
    if isinstance(obj, list):
        for i, item in enumerate(obj):
            if isinstance(item, str):
                obj[i] = redact(item, key)
            else:
                redact_all(item, key)
    elif isinstance(obj, dict):
        for k, v in list(obj.items()):
            if isinstance(v, str):
                obj[k] = redact(v, key)
            else:
                redact_all(v, key)


# --------------------------------------------------------------------------
# Defensive import of B1's adapter (scripts/llm/freellmapi.py).
# If it is missing/broken we fall back to raw urllib and say so in the output.
# --------------------------------------------------------------------------
ADAPTER_OK = False
ADAPTER_NOTE = ""
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from freellmapi import FreeLLMClient  # noqa: E402
    ADAPTER_OK = True
    ADAPTER_NOTE = "scripts/llm/freellmapi.py imported OK (adapter used for authed checks)"
except ImportError as exc:  # pragma: no cover - fallback path
    ADAPTER_NOTE = f"adapter import FAILED ({exc}); using raw urllib fallback"
    FreeLLMClient = None  # type: ignore[assignment]


def raw_request(method: str, url: str, key: Optional[str] = None,
                body: Optional[bytes] = None, timeout: int = 10
                ) -> Tuple[int, Any, bytes, str]:
    """One raw HTTP attempt. Returns (status, headers, raw_bytes, error).

    status is 0 and error non-empty on transport failure. The key is only
    ever attached as the Authorization header and never appears in errors.
    """
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.headers, resp.read(), ""
    except urllib.error.HTTPError as exc:      # HTTP 4xx/5xx response received
        try:
            raw = exc.read()
        finally:
            exc.close()
        return exc.code, exc.headers, raw, ""
    except OSError as exc:                     # URLError, socket.timeout, ...
        return 0, None, b"", f"{type(exc).__name__}: {exc}"


def excerpt(raw: bytes, limit: int = 200) -> str:
    """First `limit` chars of a body, newline-collapsed (for detail strings)."""
    text = raw.decode("utf-8", errors="replace") if raw else ""
    return " ".join(text.split())[:limit]


def make_result(name: str, status: str, detail: str, latency_ms: int = 0,
                **extra: Any) -> Dict[str, Any]:
    """One suite row: {name, status: pass|fail|skipped|blocked, detail, latency_ms}."""
    result: Dict[str, Any] = {"name": name, "status": status,
                              "detail": detail, "latency_ms": latency_ms}
    if extra:
        result["extra"] = extra
    return result


def adapter_error_detail(exc: Exception, key: Optional[str]) -> str:
    """Safe one-line description of an adapter exception (never shows the key)."""
    parts = [redact(f"{type(exc).__name__}: {exc}", key)]
    status = getattr(exc, "status", None)
    if status:
        parts.append(f"HTTP {status}")
    body = getattr(exc, "body_excerpt", "")
    if body:
        parts.append("body: " + redact(" ".join(body.split())[:160], key))
    return "; ".join(parts)


# --------------------------------------------------------------------------
# Tests 1-3: unauthenticated (always run, never send the key)
# --------------------------------------------------------------------------

def test_server_up(base_url: str, key: Optional[str]) -> Dict[str, Any]:
    """GET {base}/models without auth: HTTP 401 proves up + auth + shape."""
    t0 = time.monotonic()
    status, _headers, raw, err = raw_request("GET", base_url + "/models")
    latency_ms = int((time.monotonic() - t0) * 1000)

    if err:
        return make_result("1. server_up", "fail",
                           redact(f"transport error: {err}", key), latency_ms)
    if status != 401:
        return make_result(
            "1. server_up", "fail",
            redact(f"expected HTTP 401 without auth, got {status}; "
                   f"body: {excerpt(raw)}", key), latency_ms,
            http_status=status)

    error_type = ""
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
        error_type = data["error"]["type"]
    except Exception:
        pass
    if error_type == "authentication_error":
        detail = ("HTTP 401 without auth; error.type=authentication_error — "
                  "server up, auth enforced, OpenAI-compatible error shape confirmed")
    else:
        detail = ("HTTP 401 without auth — server up + auth enforced, but the "
                  "error body is not the OpenAI authentication_error shape "
                  f"(body: {excerpt(raw)})")
    return make_result("1. server_up", "pass", detail, latency_ms,
                       http_status=status, error_type=error_type or None,
                       openai_error_shape=(error_type == "authentication_error"))


def test_openapi(base_url: str, key: Optional[str]) -> Dict[str, Any]:
    """GET {base}/openapi.json: record paths + json_mode support if exposed."""
    t0 = time.monotonic()
    status, _headers, raw, err = raw_request("GET", base_url + "/openapi.json")
    latency_ms = int((time.monotonic() - t0) * 1000)

    if err:
        return make_result("2. openapi_available", "fail",
                           redact(f"transport error: {err}", key), latency_ms)
    if status != 200:
        return make_result(
            "2. openapi_available", "skipped",
            f"openapi.json not exposed (HTTP {status}) — informational", latency_ms,
            http_status=status)
    try:
        spec = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        return make_result("2. openapi_available", "skipped",
                           "HTTP 200 but body is not JSON — informational",
                           latency_ms, http_status=200)

    paths = sorted(spec.get("paths", {}).keys()) if isinstance(spec, dict) else []
    has_chat = any(p.endswith("/chat/completions") for p in paths)
    text = raw.decode("utf-8", errors="replace")
    rf_declared = "response_format" in text
    json_object_mentioned = "json_object" in text

    detail = (f"HTTP 200; {len(paths)} paths; "
              f"{{base}}/chat/completions present: "
              f"{has_chat}; response_format declared: {rf_declared}; "
              f"json_object mentioned: {json_object_mentioned}")
    if paths:
        shown = ", ".join(paths[:20])
        detail += f"; paths: {shown}" + (" …" if len(paths) > 20 else "")
    return make_result("2. openapi_available", "pass", detail, latency_ms,
                       http_status=200, paths=paths,
                       chat_completions_present=has_chat,
                       response_format_declared=rf_declared,
                       json_object_mentioned=json_object_mentioned,
                       json_mode_advertised=(rf_declared or json_object_mentioned))


def test_docs(base_url: str, key: Optional[str]) -> Dict[str, Any]:
    """GET {base}/docs: 200/404 both fine — informational only."""
    t0 = time.monotonic()
    status, _headers, raw, err = raw_request("GET", base_url + "/docs")
    latency_ms = int((time.monotonic() - t0) * 1000)

    if err:
        return make_result("3. docs_available", "fail",
                           redact(f"transport error: {err}", key), latency_ms)
    note = "Swagger UI exposed" if status == 200 else "docs not exposed — informational"
    return make_result("3. docs_available", "pass", f"HTTP {status} ({note})",
                       latency_ms, http_status=status)


# --------------------------------------------------------------------------
# Tests 4-5b: authenticated (use B1's adapter when importable, else raw urllib)
# --------------------------------------------------------------------------

BLOCKED_DETAIL = ("set FREELLMAPI_API_KEY in your shell (value never requested "
                  "or stored by tests)")


def test_models_list(base_url: str, key: Optional[str],
                     openapi_result: Dict[str, Any]) -> Dict[str, Any]:
    """GET {base}/models with the Bearer key: count + IDs + auto* aliases."""
    if not key:
        return make_result("4. models_list", "blocked", BLOCKED_DETAIL)

    t0 = time.monotonic()
    ids: Any = None
    if ADAPTER_OK:
        try:
            client = FreeLLMClient(base_url=base_url, api_key=key, model="auto",
                                   timeout=15, max_retries=2, rps=1.0)
            ids = client.models()
        except Exception as exc:
            return make_result("4. models_list", "fail",
                               adapter_error_detail(exc, key),
                               int((time.monotonic() - t0) * 1000),
                               via="adapter")
    else:
        status, _headers, raw, err = raw_request("GET", base_url + "/models",
                                                 key=key, timeout=15)
        latency_ms = int((time.monotonic() - t0) * 1000)
        if err:
            return make_result("4. models_list", "fail",
                               redact(f"transport error: {err}", key), latency_ms,
                               via="raw urllib")
        if status != 200:
            return make_result("4. models_list", "fail",
                               redact(f"expected HTTP 200, got {status}; "
                                      f"body: {excerpt(raw)}", key), latency_ms,
                               via="raw urllib", http_status=status)
        try:
            data = json.loads(raw.decode("utf-8", errors="replace"))
            if isinstance(data, dict) and isinstance(data.get("data"), list):
                ids = [m.get("id", m) if isinstance(m, dict) else m
                       for m in data["data"]]
            else:
                ids = data
        except ValueError:
            return make_result("4. models_list", "fail",
                               "HTTP 200 but body is not JSON", latency_ms,
                               via="raw urllib")

    latency_ms = int((time.monotonic() - t0) * 1000)
    if not isinstance(ids, list):
        return make_result("4. models_list", "fail",
                           f"unexpected /models shape: {type(ids).__name__}",
                           latency_ms, via=_via())

    # If the schema was exposed, re-fetch it (cheap on localhost) and grep the
    # raw text for the auto* alias names — they are router config, not
    # necessarily /models rows.
    openapi_raw = ""
    if openapi_result.get("extra", {}).get("http_status") == 200:
        _s, _h, _raw, _e = raw_request("GET", base_url + "/openapi.json",
                                       timeout=10)
        if not _e and _s == 200:
            openapi_raw = _raw.decode("utf-8", errors="replace")

    alias_report: Dict[str, Dict[str, bool]] = {}
    for alias in AUTO_ALIASES:
        alias_report[alias] = {
            "in_models_list": alias in ids,
            "in_openapi": (f'"{alias}"' in openapi_raw),
        }
    in_models = [a for a, v in alias_report.items() if v["in_models_list"]]
    in_openapi = [a for a, v in alias_report.items() if v["in_openapi"]]

    detail = (f"HTTP 200 via {_via()}; {len(ids)} models; "
              f"auto aliases in models list: "
              f"{', '.join(in_models) if in_models else 'none'}; "
              f"quoted in openapi schema: "
              f"{', '.join(in_openapi) if in_openapi else 'none'}. "
              f"Router aliases need not appear in /models; acceptance of "
              f"'auto' is verified by chat_smoke (test 5).")
    return make_result("4. models_list", "pass", detail, latency_ms,
                       via=_via(), model_count=len(ids), models=ids,
                       auto_aliases=alias_report)


def _via() -> str:
    return "adapter" if ADAPTER_OK else "raw urllib"


def _usage_from_raw(data: Dict[str, Any], messages: List[Dict[str, str]],
                    content: str) -> Dict[str, Any]:
    usage = data.get("usage") if isinstance(data, dict) else None
    if isinstance(usage, dict) and usage:
        usage = dict(usage)
    else:
        usage = {"estimated": True,
                 "prompt_tokens": len(json.dumps(messages)) // 4,
                 "completion_tokens": len(content or "") // 4}
    usage["total_tokens"] = (usage.get("prompt_tokens", 0)
                             + usage.get("completion_tokens", 0))
    return usage


def test_chat_smoke(base_url: str, key: Optional[str], model: str,
                    json_mode_advertised: bool
                    ) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """POST {base}/chat/completions with auth; record content/routing/usage."""
    if not key:
        blocked = make_result("5. chat_smoke", "blocked", BLOCKED_DETAIL)
        blocked_b = None
        if json_mode_advertised:
            blocked_b = make_result("5b. chat_json_mode", "blocked", BLOCKED_DETAIL)
        return blocked, blocked_b

    messages = [{"role": "user", "content": "Reply with the single word: OK"}]
    t0 = time.monotonic()

    if ADAPTER_OK:
        try:
            client = FreeLLMClient(base_url=base_url, api_key=key, model=model,
                                   timeout=60, max_retries=2, rps=1.0)
            res = client.chat(messages, max_tokens=10)
        except Exception as exc:
            return make_result("5. chat_smoke", "fail",
                               adapter_error_detail(exc, key),
                               int((time.monotonic() - t0) * 1000),
                               via=_via()), None
        content = res.content or ""
        routed = res.model_routed
        usage = dict(res.usage or {})
        latency_ms = int((time.monotonic() - t0) * 1000)
        http_status = res.raw_status
    else:
        payload = {"model": model, "messages": messages,
                   "temperature": 0.2, "max_tokens": 10}
        status, headers, raw, err = raw_request(
            "POST", base_url + "/chat/completions", key=key,
            body=json.dumps(payload).encode("utf-8"), timeout=60)
        latency_ms = int((time.monotonic() - t0) * 1000)
        if err:
            return make_result("5. chat_smoke", "fail",
                               redact(f"transport error: {err}", key),
                               latency_ms, via=_via()), None
        if status != 200:
            return make_result("5. chat_smoke", "fail",
                               redact(f"expected HTTP 200, got {status}; "
                                      f"body: {excerpt(raw)}", key),
                               latency_ms, via=_via(), http_status=status), None
        try:
            data = json.loads(raw.decode("utf-8", errors="replace"))
            content = data["choices"][0]["message"]["content"] or ""
        except Exception as exc:
            return make_result("5. chat_smoke", "fail",
                               redact(f"HTTP 200 but payload unusable ({exc}); "
                                      f"body: {excerpt(raw)}", key),
                               latency_ms, via=_via(), http_status=status), None
        routed = headers.get("x-routed-via") if headers is not None else None
        if not routed and isinstance(data, dict):
            routed = data.get("model")
        usage = _usage_from_raw(data, messages, content)
        http_status = status

    est = " (estimated chars/4)" if usage.get("estimated") else ""
    detail = (f"HTTP {http_status} via {_via()}; content={content!r}; "
              f"routed via (x-routed-via): {routed or 'n/a'}; usage: "
              f"prompt={usage.get('prompt_tokens')} "
              f"completion={usage.get('completion_tokens')} "
              f"total={usage.get('total_tokens')}{est}")
    row = make_result("5. chat_smoke", "pass", detail, latency_ms,
                      via=_via(), http_status=http_status, content=content,
                      routed_via=routed, usage=usage)

    row_b: Optional[Dict[str, Any]] = None
    if json_mode_advertised:
        row_b = _test_chat_json_mode(base_url, key, model)
    return row, row_b


def _test_chat_json_mode(base_url: str, key: str, model: str) -> Dict[str, Any]:
    """5b: response_format json_object probe; validate the reply parses."""
    messages = [{"role": "user", "content": 'Return JSON {"ok": true}'}]
    t0 = time.monotonic()

    if ADAPTER_OK:
        try:
            client = FreeLLMClient(base_url=base_url, api_key=key, model=model,
                                   timeout=60, max_retries=2, rps=1.0)
            res = client.chat(messages, json_mode=True, max_tokens=30)
        except Exception as exc:
            return make_result("5b. chat_json_mode", "fail",
                               adapter_error_detail(exc, key),
                               int((time.monotonic() - t0) * 1000), via=_via())
        content = res.content or ""
        http_status = res.raw_status
    else:
        payload = {"model": model, "messages": messages, "temperature": 0.2,
                   "max_tokens": 30,
                   "response_format": {"type": "json_object"}}
        status, _headers, raw, err = raw_request(
            "POST", base_url + "/chat/completions", key=key,
            body=json.dumps(payload).encode("utf-8"), timeout=60)
        latency_ms = int((time.monotonic() - t0) * 1000)
        if err:
            return make_result("5b. chat_json_mode", "fail",
                               redact(f"transport error: {err}", key),
                               latency_ms, via=_via())
        if status != 200:
            return make_result("5b. chat_json_mode", "fail",
                               redact(f"expected HTTP 200, got {status}; "
                                      f"body: {excerpt(raw)}", key),
                               latency_ms, via=_via(), http_status=status)
        try:
            data = json.loads(raw.decode("utf-8", errors="replace"))
            content = data["choices"][0]["message"]["content"] or ""
        except Exception as exc:
            return make_result("5b. chat_json_mode", "fail",
                               redact(f"HTTP 200 but payload unusable ({exc}); "
                                      f"body: {excerpt(raw)}", key),
                               latency_ms, via=_via(), http_status=status)
        http_status = status

    latency_ms = int((time.monotonic() - t0) * 1000)
    parsed: Any = None
    how = ""
    try:
        parsed = json.loads(content)
        how = "direct json.loads"
    except ValueError:
        stripped = content.strip()
        if stripped.startswith("```"):
            inner = stripped.strip("`")
            if inner.lstrip().lower().startswith("json"):
                inner = inner.lstrip()[4:]
            try:
                parsed = json.loads(inner.strip())
                how = "code-fence stripped json.loads"
            except ValueError:
                pass
    if isinstance(parsed, dict):
        detail = (f"HTTP {http_status} via {_via()}; content={content!r}; "
                  f"parse: OK ({how}); parsed={json.dumps(parsed)[:80]}")
        return make_result("5b. chat_json_mode", "pass", detail, latency_ms,
                           via=_via(), http_status=http_status, content=content,
                           parsed=parsed)
    return make_result("5b. chat_json_mode", "fail",
                       f"HTTP {http_status} via {_via()}; content={content!r}; "
                       f"parse: FAIL — not valid JSON", latency_ms,
                       via=_via(), http_status=http_status, content=content)


# --------------------------------------------------------------------------
# Test 6: self-scrub — the suite's own output must never contain the key
# --------------------------------------------------------------------------

def test_security_scrub(results: List[Dict[str, Any]],
                        key: Optional[str]) -> Dict[str, Any]:
    """Scan everything about to be printed for the raw key value."""
    if not key:
        return make_result("6. security_scrub", "pass",
                           "scrub: clean (key not set; no authed requests made)")
    blob = json.dumps(results, ensure_ascii=False)
    if key in blob:
        redact_all(results, key)
        return make_result(
            "6. security_scrub", "fail",
            "scrub: LEAK — the API key value appeared in captured test output "
            "and has been redacted; this is a test-suite bug, not a server verdict")
    return make_result(
        "6. security_scrub", "pass",
        "scrub: clean — key value absent from all captured output (table + JSON)")


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def print_table(base_url: str, model: str, key_set: bool, results: List[Dict[str, Any]]) -> None:
    print("=== FreeLLMAPI connectivity tests ===")
    print(f"base_url : {base_url}")
    print(f"model    : {model}")
    print(f"key      : {ENV_API_KEY} {'SET (value never printed)' if key_set else 'UNSET (authed tests report blocked)'}")
    print(f"adapter  : {ADAPTER_NOTE}")
    print()
    for r in results:
        print(f"{r['name']:<22} {r['status']:<8} {r['latency_ms']:>6} ms  {r['detail']}")
    counts = _counts(results)
    code = 1 if counts["fail"] else 0
    print()
    print(f"summary: {counts['pass']} pass, {counts['fail']} fail, "
          f"{counts['blocked']} blocked, {counts['skipped']} skipped  →  exit {code}")


def _counts(results: List[Dict[str, Any]]) -> Dict[str, int]:
    counts = {"pass": 0, "fail": 0, "blocked": 0, "skipped": 0}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return counts


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="FreeLLMAPI connectivity tests (WRECKSHIP Task 4, spec Part B). "
                    "Never prints or stores the API key.")
    parser.add_argument("--base-url", default=None,
                        help=f"default: ${ENV_BASE_URL}, else {DEFAULT_BASE_URL}")
    parser.add_argument("--authenticated", action="store_true",
                        help=f"require ${ENV_API_KEY} to be set (guards against "
                             f"mistaking a 'blocked' authed check for a passing one); "
                             f"unauthenticated checks always run")
    parser.add_argument("--json", action="store_true",
                        help="machine-readable summary output only")
    args = parser.parse_args(argv)

    key = os.environ.get(ENV_API_KEY, "").strip()
    base_url = (args.base_url or os.environ.get(ENV_BASE_URL, "").strip()
                or DEFAULT_BASE_URL).rstrip("/")
    model = os.environ.get(ENV_MODEL, "").strip() or DEFAULT_MODEL

    if args.authenticated and not key:
        print(f"ERROR: --authenticated requires {ENV_API_KEY} to be set in the "
              f"environment (the value is never read by this script beyond the "
              f"Authorization header).", file=sys.stderr)
        return 2

    results: List[Dict[str, Any]] = []
    results.append(test_server_up(base_url, key))
    r2 = test_openapi(base_url, key)
    results.append(r2)
    results.append(test_docs(base_url, key))
    results.append(test_models_list(base_url, key, r2))
    r5, r5b = test_chat_smoke(base_url, key, model,
                              bool(r2.get("extra", {}).get("json_mode_advertised")))
    results.append(r5)
    if r5b is not None:
        results.append(r5b)
    results.append(test_security_scrub(results, key))

    counts = _counts(results)
    exit_code = 1 if counts["fail"] else 0

    if args.json:
        payload = {
            "config": {"base_url": base_url, "model": model,
                       "key_env": ENV_API_KEY, "key_set": bool(key),
                       "adapter": ADAPTER_NOTE},
            "summary": {**counts, "ok": counts["fail"] == 0,
                        "exit_code": exit_code},
            "results": results,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print_table(base_url, model, bool(key), results)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
