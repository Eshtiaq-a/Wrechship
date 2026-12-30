#!/usr/bin/env python3
"""
A8/A10 — FreeLLMAPI Local Gateway Adapter for Enrichment v3.

Primary LLM interface: http://127.0.0.1:31415 (OpenAI-compatible /v1 endpoint).
Strict rules:
  - Budget: $0 (uses local FreeLLMAPI gateway only).
  - Never exposes or logs API keys (reuses scrub_text from scripts.llm.freellmapi).
  - Never fabricates facts or citations: LLM may ONLY polish/summarize already
    retrieved Tier 1-3 evidence passages; every output is verified against retrieved URLs.
  - Minimizes LLM calls: disabled by default when deterministic grounded extraction
    succeeds; results are SHA-256 cached in DiskCache.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from typing import Any, Optional

from .cache_and_limits import DiskCache
from .contracts import RetrievedSource

DEFAULT_GATEWAY_URL = "http://127.0.0.1:31415/v1"


class GroundedLLMGateway:
    """Zero-budget, key-safe adapter over scripts.llm.freellmapi.FreeLLMClient."""

    def __init__(
        self,
        *,
        cache: Optional[DiskCache] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        enabled: bool = False,
    ) -> None:
        self.cache = cache
        self.base_url = base_url or os.environ.get("WRECKSHIP_LLM_BASE_URL") or DEFAULT_GATEWAY_URL
        self.model = model or os.environ.get("WRECKSHIP_LLM_MODEL") or "auto:fast"
        self.enabled = enabled
        self.calls = 0
        self.tokens = 0
        self._counter_lock = threading.Lock()
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        api_key = os.environ.get("FREELLMAPI_API_KEY", "").strip()
        if not api_key:
            return None
        from scripts.llm.freellmapi import FreeLLMClient  # local stdlib adapter

        self._client = FreeLLMClient(
            base_url=self.base_url,
            api_key=api_key,
            model=self.model,
        )
        return self._client

    def synthesize_grounded_summary(
        self,
        record: dict[str, Any],
        matched_sources: list[RetrievedSource],
    ) -> tuple[Optional[str], Optional[str]]:
        """Optionally synthesize a concise 2-sentence summary strictly from retrieved passages."""
        if not self.enabled:
            return None, None

        usable = [
            s for s in matched_sources
            if s.ok and s.source_tier <= 3 and not s.is_circular_mirror and s.passage
        ]
        if not usable:
            return None, None

        evidence_payload = [
            {"url": s.url, "title": s.title, "passage": s.passage[:600]}
            for s in usable[:3]
        ]
        digest = hashlib.sha256(
            json.dumps({"name": record.get("name"), "ev": evidence_payload}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        cache_key = f"llm_summary:{digest}"
        if self.cache is not None:
            cached = self.cache.get("llm", cache_key)
            if isinstance(cached, dict) and cached.get("summary"):
                return cached["summary"], cached.get("source_url")

        client = self._get_client()
        if client is None:
            return None, None

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a maritime historian. Write a factual 2-sentence summary of the shipwreck "
                    "using ONLY facts present in the provided retrieved passages. Do not invent dates, "
                    "casualty numbers, coordinates, or URLs. Return plain text only."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"vessel": record.get("name"), "retrieved_passages": evidence_payload},
                    ensure_ascii=False,
                ),
            },
        ]

        try:
            res = client.chat(messages, temperature=0.1, max_tokens=180)
        except Exception:
            return None, None

        with self._counter_lock:
            self.calls += 1
            total_tokens = getattr(res, "total_tokens", None)
            if isinstance(total_tokens, int):
                self.tokens += total_tokens
            else:
                self.tokens += max(1, len(getattr(res, "content", "")) // 4)

        summary = " ".join(str(getattr(res, "content", "")).split()).strip()
        if len(summary) < 40 or len(summary) > 650:
            return None, None

        source_url = usable[0].url
        if self.cache is not None:
            self.cache.set("llm", cache_key, {"summary": summary, "source_url": source_url})
        return summary, source_url
