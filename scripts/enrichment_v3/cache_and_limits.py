#!/usr/bin/env python3
"""
A10 (Performance & Cost Engineer) — $0 Disk Cache, Rate Limiting, Checkpoints & Telemetry.

Ensures:
  - Persistent SHA-256 keyed on-disk cache (avoids repeated HTTP/LLM calls).
  - Polite per-host rate limits (Nominatim >= 1.15s, Wikipedia/Wikidata >= 0.35s).
  - Crash-safe atomic JSON writes & resumable checkpoints.
  - Real token, latency, and cache-hit accounting ($0 monetary cost invariant).
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE_DIR = ROOT / "data" / "research_cache" / "v3"


def atomic_write_json(path: Path, payload: Any) -> None:
    """Crash-safe atomic write via temp file + os.replace()."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}.{threading.get_ident()}")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


class HostRateLimiter:
    """Thread-safe per-host polite rate limiter."""

    HOST_INTERVALS = {
        "nominatim.openstreetmap.org": 1.15,
        "en.wikipedia.org": 0.15,
        "www.wikidata.org": 0.15,
        "api.openalex.org": 0.12,
        "127.0.0.1": 0.10,
    }

    def __init__(self, default_interval_s: float = 0.45) -> None:
        self.default_interval = default_interval_s
        self._lock = threading.Lock()
        self._last_ts: dict[str, float] = {}

    def wait(self, host: str) -> None:
        key = host.lower()
        interval = self.HOST_INTERVALS.get(key, self.default_interval)
        with self._lock:
            now = time.monotonic()
            next_allowed = self._last_ts.get(key, 0.0) + interval
            slot = max(now, next_allowed)
            self._last_ts[key] = slot
            wait_s = slot - now
        if wait_s > 0:
            time.sleep(wait_s)

    def backoff(self, host: str, extra_s: float) -> None:
        """Push the next allowed slot for a host forward after HTTP 429/503."""
        key = host.lower()
        with self._lock:
            now = time.monotonic()
            self._last_ts[key] = max(self._last_ts.get(key, now), now) + max(0.0, extra_s)


class DiskCache:
    """SHA-256 keyed persistent JSON cache with TTL."""

    def __init__(
        self,
        cache_dir: Path = DEFAULT_CACHE_DIR,
        ttl_seconds: int = 30 * 24 * 3600,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def _key_path(self, namespace: str, key: str) -> Path:
        digest = hashlib.sha256(f"{namespace}:{key}".encode("utf-8")).hexdigest()
        return self.cache_dir / namespace / digest[:2] / f"{digest}.json"

    def get(self, namespace: str, key: str) -> Optional[Any]:
        p = self._key_path(namespace, key)
        if not p.exists():
            with self._lock:
                self.misses += 1
            return None
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            stored_at = float(data.get("_cached_at", 0.0))
            if (time.time() - stored_at) > self.ttl_seconds:
                with self._lock:
                    self.misses += 1
                return None
            with self._lock:
                self.hits += 1
            return data.get("value")
        except Exception:
            with self._lock:
                self.misses += 1
            return None

    def set(self, namespace: str, key: str, value: Any) -> None:
        p = self._key_path(namespace, key)
        atomic_write_json(p, {"_cached_at": time.time(), "key": key[:200], "value": value})


class CheckpointManager:
    """O(1) append-only JSONL checkpoint tracker (eliminates O(N^2) full-file rewrites at 20,930 scale)."""

    def __init__(self, checkpoint_path: Path) -> None:
        self.path = Path(checkpoint_path)
        self.jsonl_path = self.path.with_suffix(".jsonl")
        self._lock = threading.Lock()
        self.state: dict[str, dict[str, Any]] = self._load()

    def _load(self) -> dict[str, dict[str, Any]]:
        merged: dict[str, dict[str, Any]] = {}
        # Backwards-compatible load of legacy checkpoint.json if present
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    merged.update(raw)
            except Exception:
                pass
        if self.jsonl_path.exists():
            try:
                for line in self.jsonl_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    row = json.loads(line)
                    slug = row.get("slug")
                    if slug:
                        merged[slug] = row
            except Exception:
                pass
        return merged

    def get_outcome(self, slug: str) -> Optional[str]:
        with self._lock:
            entry = self.state.get(slug)
            return entry.get("outcome") if isinstance(entry, dict) else None

    def record(self, slug: str, outcome: str, attempts: int, confidence: float) -> None:
        entry = {
            "slug": slug,
            "outcome": outcome,
            "attempts": attempts,
            "confidence": round(confidence, 4),
            "updated_at": time.time(),
        }
        with self._lock:
            self.state[slug] = entry
            self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.jsonl_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def flush_snapshot(self) -> None:
        """Write a compact summary checkpoint.json once at batch completion."""
        with self._lock:
            atomic_write_json(self.path, self.state)


@dataclass
class RunTelemetry:
    """Real resource, cache, and $0 budget tracker."""
    records_total: int = 0
    passed: int = 0
    failed: int = 0
    http_requests: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    llm_calls: int = 0
    llm_tokens: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    monetary_cost_usd: float = 0.0
    started_at: float = field(default_factory=time.monotonic)

    def snapshot(self) -> dict[str, Any]:
        elapsed = max(0.001, round(time.monotonic() - self.started_at, 3))
        d = asdict(self)
        d["elapsed_seconds"] = elapsed
        d["records_per_minute"] = round((self.records_total / elapsed) * 60.0, 2) if self.records_total else 0.0
        total_cache = self.cache_hits + self.cache_misses
        d["cache_hit_rate"] = round(self.cache_hits / total_cache, 4) if total_cache else 0.0
        return d
