#!/usr/bin/env python3
"""
Multi-Layer Deduplication & Anti-Noise Filter for New Shipwreck Discovery.

Prevents:
  1. Duplicate vessel entries (by exact slug, prefix-stripped name + year,
     Wikipedia/Wikidata URL, or geo+year proximity).
  2. Non-shipwreck noise (lists, categories, people, battles without a vessel,
     films/books, countries/places, or articles lacking sinking/wreck cues).
  3. Re-processing previously evaluated candidates (persistent seen-state).
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Optional

from scripts.enrichment_v3.contracts import canonicalize_source_url, slugify_name
from scripts.enrichment_v3.geo_intelligence import is_valid_coord

VESSEL_PREFIX_RE = re.compile(
    r"^(?:rms|hms|uss|mv|ms|ss|ijn|sms|ara|rv|fv|sv|my|sy|hmt|usns|hmhs|tsms|tss|ps|cs|mt|m/v|s/s|sinking of(?: the)?|loss of(?: the)?|wreck of(?: the)?|capsize of(?: the)?|disappearance of(?: the)?)\s+",
    re.I,
)

NON_WRECK_TITLE_RE = re.compile(
    r"^(?:list of |category:|portal:|timeline of |history of |battle of |siege of |operation |attack on |raid on |maritime incidents in |shipwrecks in |\d{4}\s+in\s+)",
    re.I,
)

NON_WRECK_CONTENT_RE = re.compile(
    r"\b(is a \d{4} film|is a \d{4} novel|is a studio album|is a video game|is a television series|is an american actor|is a british politician|was an? (?:american|british|french|german) (?:actor|singer|writer|politician))\b",
    re.I,
)

MARITIME_INCIDENT_CUE_RE = re.compile(
    r"\b(sank|sunk|sinking|shipwreck|wrecked|capsized|foundered|ran aground|aground|scuttled|torpedoed|struck a mine|caught fire|explosion aboard|collision|lost at sea|went down|abandoned at sea|broken in two|split in two|submerged|maritime disaster)\b",
    re.I,
)


def _ascii_fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c))


def normalize_vessel_name(name: str) -> str:
    s = _ascii_fold(str(name or "")).lower().strip()
    s = re.sub(r"\([^)]*\)", " ", s)
    # Iteratively strip leading prefixes ("Sinking of the MV Foo" -> "foo")
    for _ in range(3):
        nxt = VESSEL_PREFIX_RE.sub("", s).strip()
        if nxt == s:
            break
        s = nxt
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def extract_year(date_str: Any) -> Optional[int]:
    m = re.search(r"\b(1[5-9]\d{2}|20\d{2})\b", str(date_str or ""))
    return int(m.group(1)) if m else None


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


class CatalogueDedupIndex:
    """Fast in-memory deduplication index over all existing catalogue records."""

    def __init__(self, catalogue: list[dict[str, Any]]) -> None:
        self.slugs: set[str] = set()
        self.norm_names_all: dict[str, list[Optional[int]]] = {}
        self.norm_name_year: set[tuple[str, int]] = set()
        self.source_urls: set[str] = set()
        self.by_year_geo: dict[int, list[tuple[float, float, str, str]]] = {}

        for rec in catalogue:
            self.add_record(rec)

    def add_record(self, rec: dict[str, Any]) -> None:
        name = str(rec.get("name") or "")
        slug = slugify_name(name)
        if slug:
            self.slugs.add(slug)

        norm = normalize_vessel_name(name)
        yr = extract_year(rec.get("date"))
        if norm:
            self.norm_names_all.setdefault(norm, []).append(yr)
            if yr is not None:
                self.norm_name_year.add((norm, yr))

        srcs = rec.get("src") or []
        if isinstance(srcs, str):
            srcs = [srcs]
        for u in srcs:
            cu = canonicalize_source_url(str(u))
            if cu and not self._is_generic_list_url(cu):
                self.source_urls.add(cu)

        lat, lon = rec.get("lat"), rec.get("lon")
        if yr is not None and is_valid_coord(lat, lon):
            self.by_year_geo.setdefault(yr, []).append((float(lat), float(lon), norm, name))

    @staticmethod
    def _is_generic_list_url(url: str) -> bool:
        ul = url.lower()
        return "/wiki/list_of_" in ul or "emodnet" in ul

    def check_duplicate(self, candidate: dict[str, Any]) -> Optional[str]:
        """Return a reason string if candidate duplicates an existing record, else None."""
        name = str(candidate.get("name") or "")
        slug = slugify_name(name)
        norm = normalize_vessel_name(name)
        yr = extract_year(candidate.get("date"))

        # 1. Exact non-list source URL match (Wikipedia article or Wikidata QID)
        srcs = candidate.get("src") or []
        if isinstance(srcs, str):
            srcs = [srcs]
        for u in srcs:
            cu = canonicalize_source_url(str(u))
            if cu and not self._is_generic_list_url(cu) and cu in self.source_urls:
                return f"duplicate_source_url:{cu}"

        # 2. Normalized vessel name + same year (or +/-1 year tolerance)
        if norm and yr is not None:
            for dy in (0, -1, 1):
                if (norm, yr + dy) in self.norm_name_year:
                    return f"duplicate_name_year:{norm} ({yr + dy})"

        # 3. Exact slug match when candidate has no year or existing has no year
        if slug and slug in self.slugs:
            existing_years = self.norm_names_all.get(norm, [])
            if yr is None or not existing_years or any(ey is None or abs(ey - yr) <= 1 for ey in existing_years):
                return f"duplicate_slug:{slug}"

        # 4. Geo + year proximity + token overlap (catches renamed/alternate-spelling duplicates)
        lat, lon = candidate.get("lat"), candidate.get("lon")
        if yr is not None and is_valid_coord(lat, lon) and norm:
            cand_tokens = {t for t in norm.split() if len(t) >= 3}
            for elat, elon, enorm, ename in self.by_year_geo.get(yr, []):
                if haversine_km(float(lat), float(lon), elat, elon) <= 25.0:
                    etoks = {t for t in enorm.split() if len(t) >= 3}
                    if cand_tokens and etoks and (cand_tokens & etoks):
                        return f"duplicate_geo_year_tokens:{ename} ({yr})"

        return None


def prefilter_candidate(candidate: dict[str, Any]) -> Optional[str]:
    """Return a rejection reason if candidate is clearly non-shipwreck noise, else None."""
    name = str(candidate.get("name") or "").strip()
    wiki_title = str(candidate.get("wiki_title") or name).strip()
    desc = str(candidate.get("desc") or "").strip()

    if len(name) < 2:
        return "empty_or_short_name"

    if NON_WRECK_TITLE_RE.search(wiki_title) or NON_WRECK_TITLE_RE.search(name):
        return f"non_wreck_title:{wiki_title}"

    if desc and NON_WRECK_CONTENT_RE.search(desc):
        return "non_wreck_media_or_person"

    # If we have a Wikipedia lead extract, require a genuine maritime sinking/wreck cue
    if desc and len(desc) >= 60 and not MARITIME_INCIDENT_CUE_RE.search(f"{wiki_title} {desc}"):
        return "no_maritime_incident_cue_in_lead"

    # Must have at least one source URL to verify
    srcs = candidate.get("src") or []
    if not srcs:
        return "no_source_urls"

    return None
