#!/usr/bin/env python3
"""
A4 (Geographic Intelligence Agent) — Coordinate Verification, Geocoding & Precision Tracking.

Responsibilities:
  - Validate existing catalogue coordinates (reject impossible or (0,0) null-island values).
  - Extract Wikidata P625 / Wikipedia coordinates from identity-verified sources.
  - Geocode documented sea/location descriptions via $0 Nominatim (OpenStreetMap) when missing.
  - Record explicit coordinate_precision and derivation.
  - Reject fabricated coordinates while preserving honest uncertainty (missing coords != FAIL).
"""

from __future__ import annotations

import json
import math
import ssl
import urllib.parse
import urllib.request
from typing import Any, Optional

from .cache_and_limits import DiskCache, HostRateLimiter
from .contracts import RetrievedSource

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "WreckshipGeoIntelligence/3.0 (https://www.wreckship.me; $0 maritime research)"


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def is_valid_coord(lat: Any, lon: Any) -> bool:
    try:
        la = float(lat)
        lo = float(lon)
    except (TypeError, ValueError):
        return False
    if not (math.isfinite(la) and math.isfinite(lo)):
        return False
    if abs(la) > 90.0 or abs(lo) > 180.0:
        return False
    # (0, 0) Null Island is an invalid sentinel in shipwreck catalogues
    if abs(la) < 1e-6 and abs(lo) < 1e-6:
        return False
    return True


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


class GeographicIntelligenceAgent:
    """A4: Validates, recovers, and classifies geographic coordinates honestly."""

    def __init__(
        self,
        cache: Optional[DiskCache] = None,
        limiter: Optional[HostRateLimiter] = None,
        offline: bool = False,
    ) -> None:
        self.cache = cache or DiskCache()
        self.limiter = limiter or HostRateLimiter()
        self.offline = offline
        self._ctx = _ssl_context()

    def geocode_free_nominatim(self, place_name: str) -> Optional[dict[str, Any]]:
        """Geocode a documented sea/coastal region via free OpenStreetMap Nominatim."""
        q = str(place_name or "").strip()
        if not q or q.lower() in ("unknown", "international waters", "open ocean", "high seas"):
            return None

        cached = self.cache.get("nominatim", q.lower())
        if cached is not None:
            return cached if cached.get("found") else None

        if self.offline:
            return None

        params = urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": "1"})
        url = f"{NOMINATIM_URL}?{params}"
        self.limiter.wait("nominatim.openstreetmap.org")
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=12, context=self._ctx) as resp:
                data = json.loads(resp.read(65536).decode("utf-8", errors="replace"))
            if isinstance(data, list) and data:
                hit = data[0]
                lat, lon = float(hit["lat"]), float(hit["lon"])
                if is_valid_coord(lat, lon):
                    res = {
                        "found": True,
                        "lat": round(lat, 5),
                        "lon": round(lon, 5),
                        "display_name": hit.get("display_name", q),
                        "source_url": url,
                    }
                    self.cache.set("nominatim", q.lower(), res)
                    return res
            # Only cache confirmed empty-result misses, never transient network/timeout errors
            self.cache.set("nominatim", q.lower(), {"found": False})
            return None
        except Exception:
            return None

    def assess_geography(
        self,
        record: dict[str, Any],
        matched_sources: list[RetrievedSource],
        proposed_lat: Any = None,
        proposed_lon: Any = None,
    ) -> dict[str, Any]:
        """Assess coordinates, recover missing positions, and detect fabricated coordinates."""
        orig_lat = record.get("lat")
        orig_lon = record.get("lon")
        orig_valid = is_valid_coord(orig_lat, orig_lon)
        sea = str(record.get("sea") or "").strip()

        # Check for impossible/fabricated coordinates proposed by an upstream candidate
        if proposed_lat is not None or proposed_lon is not None:
            if not is_valid_coord(proposed_lat, proposed_lon):
                return {
                    "lat": float(orig_lat) if orig_valid else None,
                    "lon": float(orig_lon) if orig_valid else None,
                    "coordinate_precision": "UNKNOWN" if not orig_valid else "APPROXIMATE_SEA_AREA",
                    "derivation": "rejected_impossible_proposed_coordinate",
                    "fabrication_detected": True,
                    "source_url": None,
                    "notes": ["Proposed coordinates were out of range or (0,0) null-island."],
                }

        # Extract verified external coordinates from matched Tier 1-3 sources (Wikidata P625 / Wikipedia)
        ext_coords: list[tuple[float, float, str, int]] = []
        for s in matched_sources:
            if not s.ok or s.source_tier > 3:
                continue
            sf = s.structured_facts or {}
            if is_valid_coord(sf.get("lat"), sf.get("lon")):
                ext_coords.append((float(sf["lat"]), float(sf["lon"]), s.url, s.source_tier))

        # Case 1: Original catalogue already has valid coordinates
        if orig_valid:
            la, lo = float(orig_lat), float(orig_lon)
            notes: list[str] = []
            precision = "APPROXIMATE_SEA_AREA"
            derivation = "original_catalogue"
            src_url = None

            geo_mismatch = False
            max_offset_km = 0.0
            if ext_coords:
                # Prefer highest-tier, closest external coordinate (avoid letting a wrong-ship coord shadow a closer match)
                ext_coords.sort(key=lambda c: (c[3], haversine_km(la, lo, c[0], c[1])))
                ext_lat, ext_lon, ext_url, _ = ext_coords[0]
                dist_km = haversine_km(la, lo, ext_lat, ext_lon)
                max_offset_km = round(dist_km, 1)
                src_url = ext_url
                if dist_km <= 2.5:
                    precision = "EXACT_WRECK_SITE"
                    derivation = "catalogue_corroborated_by_external_source"
                    notes.append(f"Corroborated within {dist_km:.1f} km by {ext_url}")
                elif dist_km <= 150.0:
                    precision = "VERIFIED_NEARBY"
                    derivation = "catalogue_near_external_source"
                    notes.append(f"Within {dist_km:.1f} km of documented site ({ext_url})")
                elif dist_km > 1000.0:
                    geo_mismatch = True
                    precision = "APPROXIMATE_SEA_AREA"
                    notes.append(f"Extreme coordinate mismatch ({dist_km:.0f} km vs {ext_url}); likely wrong-entity or wrong-incident match.")
                else:
                    precision = "APPROXIMATE_SEA_AREA"
                    notes.append(f"Catalogue vs external coord offset {dist_km:.0f} km; preserved original pending high-precision hydrographic confirmation.")

            return {
                "lat": la,
                "lon": lo,
                "coordinate_precision": precision,
                "derivation": derivation,
                "fabrication_detected": False,
                "geo_mismatch_detected": geo_mismatch,
                "offset_km": max_offset_km,
                "source_url": src_url,
                "notes": notes,
            }

        # Case 2: Original coordinates missing/invalid — recover from Wikidata/Wikipedia P625
        if ext_coords:
            ext_lat, ext_lon, ext_url, _ = ext_coords[0]
            return {
                "lat": round(ext_lat, 5),
                "lon": round(ext_lon, 5),
                "coordinate_precision": "EXACT_WRECK_SITE",
                "derivation": "recovered_from_verified_source",
                "fabrication_detected": False,
                "source_url": ext_url,
                "notes": [f"Recovered missing coordinates from {ext_url}"],
            }

        # Case 3: No exact coordinates — geocode documented sea/location honestly as REGION_ESTIMATE
        if sea:
            geo = self.geocode_free_nominatim(sea)
            if geo:
                return {
                    "lat": geo["lat"],
                    "lon": geo["lon"],
                    "coordinate_precision": "REGION_ESTIMATE",
                    "derivation": f"nominatim_geocode:{sea}",
                    "fabrication_detected": False,
                    "source_url": geo["source_url"],
                    "notes": [f"Approximate regional position geocoded from '{sea}' via Nominatim."],
                }

        # Case 4: Genuinely unknown — preserve uncertainty honestly (NEVER forces FAIL by itself)
        return {
            "lat": None,
            "lon": None,
            "coordinate_precision": "UNKNOWN",
            "derivation": "unlocated_historical_incident",
            "fabrication_detected": False,
            "source_url": None,
            "notes": ["Exact historical coordinates unavailable after research; preserved honestly as UNKNOWN."],
        }
