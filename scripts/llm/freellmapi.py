#!/usr/bin/env python3
"""
FreeLLMAPI provider adapter — WRECKSHIP Task 4 (spec Part B).

One file. Python 3 STDLIB ONLY (urllib.request, urllib.error, json, time,
random, logging, dataclasses, typing, threading). No pip installs.
Server-side only; the API key never reaches the browser in this phase.

Spec: docs/wreckship-improvement/specs/DATA_QUALITY_AND_FREELLMAPI_SPEC.md
      Part B (B1 positioning, B2 contract, B3 secrets wiring, B4 verification)

Configuration (read at call time from the environment — the adapter never
invents a host or a key):
  WRECKSHIP_LLM_BASE_URL  required. e.g. http://localhost:3001/v1
  WRECKSHIP_LLM_MODEL     optional, default 'auto' (auto:fast/balanced/smart/
                          reliable or explicit IDs pass through verbatim)
  FREELLMAPI_API_KEY      required. NEVER logged, never echoed in errors, only
                          ever sent in the Authorization header.
  WRECKSHIP_LLM_RPS       optional client-side throttle (requests/sec);
                          default 0.5 => at least 2.0 s between request starts.

Custom exceptions: FreeLLMError (base), FreeLLMConfigError (missing env),
FreeLLMAPIError (HTTP), FreeLLMResponseError (unparseable JSON response).
Every exception text and body excerpt passes through _scrub(), which replaces
any occurrence of the API key with '***REDACTED***'.

Self-test (safe: prints env var NAMES + set/unset only, never values; exit 0
whether or not live checks run):
    python3 scripts/llm/freellmapi.py
"""

from __future__ import annotations

import json
import logging
import os
import random
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

__all__ = [
    "FreeLLMError",
    "FreeLLMConfigError",
    "FreeLLMAPIError",
    "FreeLLMResponseError",
    "LLMResult",
    "FreeLLMClient",
    "scrub_text",
]

LOGGER = logging.getLogger("wreckship.llm")

ENV_BASE_URL = "WRECKSHIP_LLM_BASE_URL"
ENV_MODEL = "WRECKSHIP_LLM_MODEL"
ENV_API_KEY = "FREELLMAPI_API_KEY"
ENV_RPS = "WRECKSHIP_LLM_RPS"

_DEFAULT_MODEL = "auto"
_DEFAULT_TIMEOUT = 60          # seconds per attempt (spec B2)
_DEFAULT_MAX_RETRIES = 4       # total attempts, incl. the first (spec B2)
_DEFAULT_RPS = 0.5             # requests/sec; 0.5 => min 2.0 s between starts

_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})
_BACKOFF_CAP = 30              # seconds (spec B2: min(2**attempt, 30))
_BACKOFF_JITTER = 1.0          # random 0..1 s added on top
_RETRY_AFTER_CAP = 60          # seconds; 429 Retry-After honored within this
_BODY_EXCERPT_LIMIT = 300      # chars of body kept in HTTP error text
_CHAR_PER_TOKEN = 4            # usage fallback: estimate = chars/4 (spec B2)

_KEY_MASK = "***REDACTED***"

_LOCK = threading.Lock()       # guards the module-wide rate-limiter state


def scrub_text(text: str, secret: Optional[str]) -> str:
    """Return `text` with every occurrence of `secret` masked.

    The scrub used on every error path (exception messages, body excerpts).
    A missing/empty secret returns the text unchanged.
    """
    if not secret or not text or secret not in text:
        return text
    return text.replace(secret, _KEY_MASK)


class FreeLLMError(Exception):
    """Base class for all FreeLLM adapter errors."""


class FreeLLMConfigError(FreeLLMError):
    """Missing or invalid configuration (e.g. a required env var is unset)."""


class FreeLLMAPIError(FreeLLMError):
    """HTTP-level or transport failure from the FreeLLMAPI endpoint.

    `message` is the safe, key-scrubbed description; `body_excerpt` holds at
    most _BODY_EXCERPT_LIMIT chars of the response body, also scrubbed.
    """

    def __init__(self, message: str, status: Optional[int] = None,
                 body_excerpt: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.body_excerpt = body_excerpt


class FreeLLMResponseError(FreeLLMError):
    """The endpoint answered, but the response could not be parsed."""


@dataclass
class LLMResult:
    """Per-call accounting returned by FreeLLMClient.chat()."""

    content: str
    model_routed: Optional[str]           # from the x-routed-via header
    usage: Dict[str, Any] = field(default_factory=dict)
    latency_ms: int = 0
    attempt: int = 1
    raw_status: int = 0


class _RateLimiter:
    """Monotonic-clock sleep lock: min interval between request STARTS."""

    def __init__(self, rps: Optional[float]) -> None:
        if rps is None or rps <= 0:
            self.min_interval = 0.0   # throttle disabled
        else:
            self.min_interval = 1.0 / float(rps)
        self._next_start = 0.0

    def wait_turn(self) -> float:
        """Block until this caller's turn; return seconds actually slept."""
        if self.min_interval <= 0.0:
            return 0.0
        with _LOCK:
            now = time.monotonic()
            delay = self._next_start - now
            if delay > 0:
                time.sleep(delay)
                slept = delay
            else:
                slept = 0.0
            self._next_start = max(now, self._next_start) + self.min_interval
        return slept


class FreeLLMClient:
    """OpenAI-compatible client for a FreeLLMAPI instance (stdlib only)."""

    def __init__(self, base_url: Optional[str] = None,
                 api_key: Optional[str] = None, model: Optional[str] = None,
                 timeout: int = _DEFAULT_TIMEOUT,
                 max_retries: int = _DEFAULT_MAX_RETRIES,
                 rps: Optional[float] = None) -> None:
        # Explicit args win; otherwise env at call time; FreeLLMConfigError
        # naming the exact missing var if required and absent.
        if base_url is None:
            base_url = os.environ.get(ENV_BASE_URL)
        if not base_url:
            raise FreeLLMConfigError(
                f"Missing required environment variable {ENV_BASE_URL}. "
                f"Set it to your FreeLLMAPI endpoint base URL, e.g. "
                f"'http://localhost:3001/v1' (the host is user-supplied; "
                f"the adapter never invents one)."
            )
        base_url = str(base_url).strip().rstrip("/")
        if not (base_url.startswith("http://") or base_url.startswith("https://")):
            raise FreeLLMConfigError(
                f"{ENV_BASE_URL} must start with http:// or https:// "
                f"(the configured value has no scheme)."
            )
        self.base_url = base_url

        if api_key is None:
            api_key = os.environ.get(ENV_API_KEY)
        if not api_key:
            raise FreeLLMConfigError(
                f"Missing required environment variable {ENV_API_KEY}. "
                f"Set it in the environment (or map it from the GitHub secret "
                f"in the workflow — see spec Part B3). The adapter never "
                f"logs it."
            )
        self._api_key = api_key

        if model is None:
            model = os.environ.get(ENV_MODEL) or _DEFAULT_MODEL
        self.model = str(model).strip() or _DEFAULT_MODEL

        self.timeout = timeout
        self.max_retries = max(int(max_retries), 1)

        if rps is None:
            env_rps = os.environ.get(ENV_RPS)
            if env_rps:
                try:
                    rps = float(env_rps)
                except ValueError:
                    raise FreeLLMConfigError(
                        f"{ENV_RPS} must be a number (requests per second); "
                        f"got a non-numeric value."
                    ) from None
            else:
                rps = _DEFAULT_RPS
        self._rps = rps
        self._limiter = _RateLimiter(rps)

        LOGGER.debug(
            "FreeLLMClient initialised: base_url=%s model=%s timeout=%ss "
            "max_retries=%d rps=%.3f",
            self.base_url, self.model, self.timeout, self.max_retries,
            (rps if rps and rps > 0 else 0.0),
        )

    # ------------------------------------------------------------------ #
    # public API
    # ------------------------------------------------------------------ #

    def chat(self, messages: List[Dict[str, str]], *, json_mode: bool = False,
             temperature: float = 0.2,
             max_tokens: Optional[int] = None) -> LLMResult:
        """POST /chat/completions with retries; returns an LLMResult."""
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = int(max_tokens)
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        body = json.dumps(payload).encode("utf-8")
        prompt_chars = len(json.dumps(messages))

        status, headers, raw, attempt, latency_ms = self._send_with_retries(
            "POST", "/chat/completions", body)
        return self._parse_chat_success(raw, headers, status, latency_ms,
                                        attempt, prompt_chars)

    def models(self) -> list:
        """GET /models with auth; list of ids when the shape matches, else raw."""
        status, _headers, raw, _attempt, latency_ms = self._send_with_retries(
            "GET", "/models", None)
        LOGGER.info("models() ok status=%d latency_ms=%d", status, latency_ms)
        data = self._loads(raw, context="models()")
        if isinstance(data, dict) and isinstance(data.get("data"), list):
            return [m.get("id", m) if isinstance(m, dict) else m
                    for m in data["data"]]
        return data

    # ------------------------------------------------------------------ #
    # internals
    # ------------------------------------------------------------------ #

    def _request(self, method: str, path: str,
                 body: Optional[bytes]) -> Tuple[int, Any, bytes]:
        """One raw HTTP attempt (rate limit applies to request STARTS)."""
        self._limiter.wait_turn()
        request = urllib.request.Request(self.base_url + path, data=body,
                                         method=method)
        request.add_header("Content-Type", "application/json")
        request.add_header("Authorization", f"Bearer {self._api_key}")
        response = urllib.request.urlopen(request, timeout=self.timeout)
        try:
            status = response.status
            headers = response.headers          # email.message.Message
            raw = response.read()
        finally:
            response.close()
        return status, headers, raw

    def _send_with_retries(self, method: str, path: str,
                           body: Optional[bytes]) -> Tuple[int, Any, bytes, int, int]:
        """Retry loop shared by chat() and models().

        Retries on URLError/socket timeouts and HTTP 429/500/502/503/504 with
        min(2**attempt, 30)+jitter backoff (Retry-After honored for 429).
        Non-retryable HTTP errors raise FreeLLMAPIError immediately.
        Returns (status, headers, raw_body, attempt, latency_ms_of_success).
        """
        last_error: Optional[FreeLLMError] = None
        for attempt in range(1, self.max_retries + 1):
            started = time.monotonic()
            try:
                status, headers, raw = self._request(method, path, body)
            except urllib.error.HTTPError as exc:  # HTTP 4xx/5xx response
                try:
                    raw = exc.read()
                finally:
                    exc.close()
                status, headers = exc.code, exc.headers
            except OSError as exc:  # URLError and socket.timeout are OSErrors
                safe = scrub_text(f"{type(exc).__name__}: {exc}", self._api_key)
                if attempt < self.max_retries:
                    LOGGER.warning("attempt %d/%d %s %s transport error before "
                                   "a response (%s); backing off",
                                   attempt, self.max_retries, method, path, safe)
                else:
                    LOGGER.warning("attempt %d/%d %s %s transport error before "
                                   "a response (%s); out of attempts",
                                   attempt, self.max_retries, method, path, safe)
                last_error = FreeLLMAPIError(safe)
                if attempt < self.max_retries:
                    self._sleep_backoff(attempt)
                continue

            latency_ms = int((time.monotonic() - started) * 1000)

            if status in _RETRYABLE_STATUS:
                if attempt < self.max_retries:
                    LOGGER.warning(
                        "attempt %d/%d %s %s retryable status=%d latency_ms=%d "
                        "model=%s; will retry",
                        attempt, self.max_retries, method, path, status,
                        latency_ms, self.model)
                else:
                    LOGGER.warning(
                        "attempt %d/%d %s %s retryable status=%d latency_ms=%d "
                        "model=%s; out of attempts",
                        attempt, self.max_retries, method, path, status,
                        latency_ms, self.model)
                if status == 429:
                    retry_after = self._retry_after_seconds(headers)
                    if retry_after is not None:
                        LOGGER.warning("honoring Retry-After: %ds (cap %ds)",
                                       retry_after, _RETRY_AFTER_CAP)
                        if attempt < self.max_retries:
                            time.sleep(retry_after)
                        last_error = FreeLLMAPIError(
                            scrub_text(f"HTTP 429 rate limited after attempt "
                                       f"{attempt}/{self.max_retries}",
                                       self._api_key),
                            status=429)
                        continue
                if attempt < self.max_retries:
                    self._sleep_backoff(attempt)
                last_error = FreeLLMAPIError(
                    scrub_text(f"HTTP {status} after attempt "
                               f"{attempt}/{self.max_retries}", self._api_key),
                    status=status,
                    body_excerpt=scrub_text(self._safe_excerpt(raw),
                                            self._api_key))
                continue

            if 200 <= status < 300:
                return status, headers, raw, attempt, latency_ms

            # 400/401/403/404 ...: non-retryable, raise immediately (spec B2)
            excerpt = scrub_text(self._safe_excerpt(raw), self._api_key)
            LOGGER.error("attempt %d/%d %s %s non-retryable status=%d "
                         "latency_ms=%d model=%s; aborting",
                         attempt, self.max_retries, method, path, status,
                         latency_ms, self.model)
            raise FreeLLMAPIError(
                scrub_text(f"{method} {path}: non-retryable HTTP {status} "
                           f"(attempt {attempt}/{self.max_retries})",
                           self._api_key),
                status=status, body_excerpt=excerpt)

        raise last_error if last_error is not None else FreeLLMError(
            f"{method} {path}: failed without a captured error")

    def _parse_chat_success(self, raw: bytes, headers: Any, status: int,
                            latency_ms: int, attempt: int,
                            prompt_chars: int) -> LLMResult:
        data = self._loads(raw, context="chat()")
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            LOGGER.error("chat: 200 but payload missing "
                         "choices[0].message.content (latency_ms=%d)", latency_ms)
            raise FreeLLMResponseError(
                scrub_text(f"chat(): HTTP {status} but payload missing "
                           f"choices[0].message.content ({exc})", self._api_key)
            ) from exc
        if content is None:
            content = ""

        usage = data.get("usage") if isinstance(data, dict) else None
        if isinstance(usage, dict) and usage:
            usage = dict(usage)  # server-reported; keep as-is (+totals below)
        else:
            # spec B2: estimate chars/4, flagged estimated
            completion_chars = len(content)
            usage = {
                "estimated": True,
                "prompt_tokens": prompt_chars // _CHAR_PER_TOKEN,
                "completion_tokens": completion_chars // _CHAR_PER_TOKEN,
            }
        if "total_tokens" not in usage:
            usage["total_tokens"] = (usage.get("prompt_tokens", 0)
                                     + usage.get("completion_tokens", 0))

        model_routed = headers.get("x-routed-via") if headers is not None else None
        if not model_routed and isinstance(data, dict):
            model_routed = data.get("model")

        LOGGER.info("chat ok status=%d attempt=%d latency_ms=%d model=%s "
                    "routed_via=%s usage=%s",
                    status, attempt, latency_ms, self.model, model_routed,
                    usage.get("total_tokens", "n/a"))
        return LLMResult(content=content, model_routed=model_routed, usage=usage,
                         latency_ms=latency_ms, attempt=attempt,
                         raw_status=status)

    def _loads(self, raw: bytes, context: str) -> Any:
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise FreeLLMResponseError(
                scrub_text(f"{context}: response is not valid JSON ({exc}); "
                           f"first bytes: {raw[:80]!r}", self._api_key)
            ) from exc

    @staticmethod
    def _safe_excerpt(raw: bytes) -> str:
        text = raw.decode("utf-8", errors="replace") if raw else ""
        return text[:_BODY_EXCERPT_LIMIT]

    @staticmethod
    def _retry_after_seconds(headers: Any) -> Optional[int]:
        """Parse the Retry-After header (int seconds), capped, else None."""
        if headers is None:
            return None
        value = headers.get("Retry-After")  # Message.get is case-insensitive
        if value is None:
            return None
        try:
            return min(int(float(str(value).strip())), _RETRY_AFTER_CAP)
        except (ValueError, TypeError):
            return None

    def _sleep_backoff(self, attempt: int) -> None:
        delay = min(2 ** attempt, _BACKOFF_CAP) + random.uniform(0, _BACKOFF_JITTER)
        LOGGER.debug("backoff sleep %.2fs before next attempt", delay)
        time.sleep(delay)


# ---------------------------------------------------------------------- #
# self-test: python3 scripts/llm/freellmapi.py
# ---------------------------------------------------------------------- #

def _config_report() -> int:
    """Print which env vars are present (names + set/unset ONLY, no values)."""
    print("=== FreeLLM adapter CONFIG REPORT ===")
    present: Dict[str, bool] = {}
    for name in (ENV_BASE_URL, ENV_MODEL, ENV_API_KEY, ENV_RPS):
        present[name] = bool(os.environ.get(name))
        print(f"{name}: {'SET' if present[name] else 'UNSET'}")

    base_url = os.environ.get(ENV_BASE_URL)
    if base_url:
        print(f"base_url as configured: {base_url}")
    else:
        print(f"{ENV_BASE_URL}: UNSET (connection tests blocked)")

    if present[ENV_BASE_URL] and present[ENV_API_KEY]:
        print(f"model: {os.environ.get(ENV_MODEL) or _DEFAULT_MODEL}")
        try:
            client = FreeLLMClient(timeout=15, max_retries=2)
            t0 = time.monotonic()
            ids = client.models()
            latency_ms = int((time.monotonic() - t0) * 1000)
            if isinstance(ids, list):
                print(f"models(): OK — {len(ids)} models in {latency_ms} ms")
                for model_id in ids[:10]:
                    print(f"  - {model_id}")
            else:
                print(f"models(): OK — non-list shape in {latency_ms} ms: "
                      f"{type(ids).__name__}")
        except FreeLLMError as exc:
            print(f"models() failed (key never shown): "
                  f"{scrub_text(str(exc), os.environ.get(ENV_API_KEY))}")
    else:
        missing = ENV_BASE_URL if not present[ENV_BASE_URL] else ENV_API_KEY
        print(f"LIVE CHECKS SKIPPED: missing {missing} — adapter development "
              "continues; see "
              "docs/wreckship-improvement/specs/DATA_QUALITY_AND_FREELLMAPI_SPEC.md "
              "Part B3 for the secrets mapping.")
    print("=== end CONFIG REPORT ===")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING,
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    raise SystemExit(_config_report())
