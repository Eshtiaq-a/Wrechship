#!/usr/bin/env python3
"""
Discover recent shipwrecks from Wikipedia yearly lists and resolve coordinates.

Primary source: https://en.wikipedia.org/wiki/List_of_shipwrecks_in_YYYY
Uses MediaWiki + Nominatim (OpenStreetMap) with caching and rate limits.
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
GEOCODE_CACHE = ROOT / "data" / "geocode_cache.json"
UA = "WreckshipIngest/1.0 (https://www.wreckship.me; educational shipwreck catalogue)"

MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

SHIP_TMPL = re.compile(
    r"\{\{(?:MV|MS|SS|RMS|HMS|USS|MT|MFV|FV|SY|SV|RV|PS|TS)\|([^}|]+)",
    re.I,
)
BEGIN_DATE_RE = re.compile(r"\{\{shipwreck list begin\|date=([^}|]+)", re.I)
DAY_HEAD_RE = re.compile(r"^===\s*(\d{1,2}\s+[A-Za-z]+)\s*===", re.M)
REF_URL_RE = re.compile(r"\|\s*url\s*=\s*(https?://[^\s|}]+)", re.I)
WIKI_LINK_RE = re.compile(r"\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]")
FIELD_RE = re.compile(r"^\s*\|([A-Za-z0-9_]+)\s*=\s*(.*)$")
DEATHS_RE = re.compile(
    r"(?:loss of|killed|dead|died|fatalit(?:y|ies)|casualt(?:y|ies)|lost)\s+"
    r"(?:of\s+)?(?:all\s+)?(\d{1,4})|"
    r"(\d{1,4})\s+(?:people|crew|passengers|of (?:her|his|the) (?:crew|people)).{0,40}"
    r"(?:killed|died|dead|lost|drowned)",
    re.I,
)
PLACE_PATTERNS = [
    # Prefer explicit wiki-linked places after location prepositions.
    re.compile(
        r"\b(?:off(?:\s+the(?:\s+coast\s+of)?)?|near|outside|at|in(?:\s+the)?)\s+\[\[([^\]|#]+)",
        re.I,
    ),
    re.compile(
        r"\b(?:off(?:\s+the(?:\s+coast\s+of)?)?|near|outside|at|in(?:\s+the)?)\s+"
        r"([A-Z][\w\.'\-]+(?:\s+[A-Z][\w\.'\-]+){0,4}(?:,\s*[A-Z][\w\.'\-]+)?)",
    ),
]


def http_get_json(url: str, timeout: int = 90) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_geocode_cache() -> dict[str, Any]:
    if GEOCODE_CACHE.exists():
        try:
            return json.loads(GEOCODE_CACHE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_geocode_cache(cache: dict[str, Any]) -> None:
    GEOCODE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    GEOCODE_CACHE.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def clean_wiki_text(value: str) -> str:
    text = value or ""
    text = re.sub(r"<ref\b[^>]*>.*?</ref>", "", text, flags=re.I | re.S)
    text = re.sub(r"<ref\b[^/]*/>", "", text, flags=re.I)
    text = re.sub(r"\{\{convert\|([^}|]+)\|[^}]*\}\}", r"\1", text, flags=re.I)
    text = re.sub(r"\{\{[^}]+\}\}", "", text)
    text = WIKI_LINK_RE.sub(lambda m: m.group(1).split("|")[-1], text)
    text = text.replace("''", "").replace("'''", "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_ship_name(raw: str) -> str:
    raw = (raw or "").strip()
    m = SHIP_TMPL.search(raw)
    if m:
        name = m.group(1).strip()
        return clean_wiki_text(name) or name
    raw = raw.strip("'\" ")
    raw = WIKI_LINK_RE.sub(lambda m: m.group(1).split("|")[-1], raw)
    raw = re.sub(r"\{\{[^}]+\}\}", "", raw)
    name = clean_wiki_text(raw) or "Unnamed vessel"
    name = re.split(r'\s+or\s+"', name, maxsplit=1)[0].strip(" \"'")
    return name or "Unnamed vessel"


def parse_list_date(raw: str, year: int) -> str:
    raw = (raw or "").strip()
    m = re.match(r"(\d{1,2})\s+([A-Za-z]+)", raw)
    if not m:
        return f"{year}-01-01"
    day = int(m.group(1))
    month = MONTHS.get(m.group(2).lower())
    if not month:
        return f"{year}-01-01"
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return f"{year}-{month:02d}-01"


def infer_class(desc: str) -> str:
    blob = (desc or "").lower()
    if any(k in blob for k in ("submarine", "u-boat")):
        return "submarine"
    if "submersible" in blob:
        return "submersible"
    if any(k in blob for k in ("ferry", "passenger", "cruise ship", "liner", "ro-ro passenger")):
        return "ferry"
    if any(k in blob for k in ("navy", "naval", "destroyer", "frigate", "warship", "missile boat")):
        return "military"
    if any(k in blob for k in ("oil spill", "tanker spill", "environmental", "pollution")):
        return "enviro"
    if any(
        k in blob
        for k in (
            "cargo",
            "bulk carrier",
            "container",
            "freighter",
            "tanker",
            "ro-ro",
            "fishing",
            "trawler",
            "barge",
        )
    ):
        return "cargo"
    if any(k in blob for k in ("migrant", "refugee", "dinghy", "panga")):
        return "ferry"
    return "other"


def extract_deaths(desc: str) -> Any:
    text = desc or ""
    m = DEATHS_RE.search(text)
    if not m:
        if re.search(r"\bno (?:one|crew|fatalities|casualties)\b", text, re.I):
            return 0
        return "Unknown"
    for g in m.groups():
        if g:
            try:
                return int(g)
            except ValueError:
                continue
    return "Unknown"


def extract_sources(raw_desc: str) -> list[str]:
    urls = []
    for m in REF_URL_RE.finditer(raw_desc or ""):
        u = m.group(1).rstrip(".,;)")
        if u not in urls:
            urls.append(u)
    return urls[:8]


def extract_place(desc_raw: str, desc_clean: str) -> str | None:
    for pat in PLACE_PATTERNS:
        m = pat.search(desc_raw) or pat.search(desc_clean)
        if not m:
            continue
        place = clean_wiki_text(m.group(1))
        place = re.sub(r"\s+", " ", place).strip(" ,.")
        # Drop trailing verbs / junk
        place = re.split(
            r"\b(with|after|when|while|and|but|on a|during|at dock)\b",
            place,
            maxsplit=1,
        )[0].strip(" ,.")
        low = place.lower()
        if low.startswith("the "):
            place = place[4:].strip()
            low = place.lower()
        if len(place) >= 3 and low not in {
            "the",
            "a",
            "an",
            "dock",
            "port",
            "sea",
            "ocean",
            "ro-ro",
            "cargo ship",
            "fishing vessel",
            "bulk carrier",
            "tanker",
            "ferry",
        }:
            return place
    return None


def geocode_place(place: str, cache: dict[str, Any], *, sleep_s: float = 1.05) -> tuple[float, float] | None:
    key = place.strip().lower()
    if not key:
        return None
    hit = cache.get(key)
    if isinstance(hit, dict) and "lat" in hit and "lon" in hit:
        if hit.get("lat") is None:
            return None
        return float(hit["lat"]), float(hit["lon"])

    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": place, "format": "json", "limit": 1}
    )
    time.sleep(sleep_s)
    try:
        data = http_get_json(url, timeout=40)
    except Exception:
        cache[key] = {"lat": None, "lon": None, "error": "request_failed"}
        return None
    if not data:
        cache[key] = {"lat": None, "lon": None, "error": "not_found"}
        return None
    lat = float(data[0]["lat"])
    lon = float(data[0]["lon"])
    cache[key] = {
        "lat": lat,
        "lon": lon,
        "display_name": data[0].get("display_name"),
        "updated": datetime.now(timezone.utc).isoformat(),
    }
    return lat, lon


def fetch_year_list_wikitext(year: int) -> str | None:
    title = f"List of shipwrecks in {year}"
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "parse", "page": title, "prop": "wikitext", "format": "json"}
    )
    try:
        data = http_get_json(url, timeout=120)
    except Exception:
        return None
    try:
        return data["parse"]["wikitext"]["*"]
    except Exception:
        return None


def iter_shipwreck_items(wikitext: str):
    """
    Yield (current_date_hint, field_dict) for each shipwreck list item.
    Uses a line scanner so nested {{MV|...}} templates do not truncate fields.
    """
    current_date_hint = ""
    lines = wikitext.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        day_m = DAY_HEAD_RE.match(line)
        if day_m:
            current_date_hint = day_m.group(1)
            i += 1
            continue
        begin_m = BEGIN_DATE_RE.search(line)
        if begin_m:
            current_date_hint = begin_m.group(1).strip()
            i += 1
            continue

        if re.match(r"^\{\{shipwreck list item\b", line, re.I):
            fields: dict[str, str] = {}
            current_field = None
            i += 1
            while i < len(lines):
                raw = lines[i]
                if raw.strip() == "}}":
                    break
                fm = FIELD_RE.match(raw)
                if fm:
                    current_field = fm.group(1).lower()
                    fields[current_field] = fm.group(2)
                elif current_field:
                    fields[current_field] = fields.get(current_field, "") + "\n" + raw
                i += 1
            yield current_date_hint, fields
        i += 1


def parse_year_list(wikitext: str, year: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not wikitext:
        return rows

    current_date = f"{year}-01-01"
    for date_hint, fields in iter_shipwreck_items(wikitext):
        if date_hint:
            current_date = parse_list_date(date_hint, year)
        ship_raw = fields.get("ship", "")
        desc_raw = fields.get("desc", "")
        if not ship_raw or not desc_raw:
            continue
        name = parse_ship_name(ship_raw)
        if not name or name.lower() in {"unnamed", "unknown"}:
            name = f"Unnamed vessel ({current_date})"
        desc_clean = clean_wiki_text(desc_raw)
        if len(desc_clean) < 20:
            continue
        sources = extract_sources(desc_raw)
        sources.append(f"https://en.wikipedia.org/wiki/List_of_shipwrecks_in_{year}")
        seen = set()
        src = []
        for u in sources:
            if u not in seen:
                seen.add(u)
                src.append(u)
        place = extract_place(desc_raw, desc_clean)
        rows.append(
            {
                "name": name[:120],
                "date": current_date,
                "cls": infer_class(desc_clean),
                "deaths": extract_deaths(desc_clean),
                "sea": place or "international waters",
                "precision": "approx",
                "desc": desc_clean[:600],
                "src": src[:8],
                "_place": place,
                "_source": "wikipedia_year_list",
            }
        )
    return rows


def discover_wikipedia_years(
    years: list[int],
    *,
    geocode: bool = True,
    max_geocode: int = 120,
) -> list[dict[str, Any]]:
    """
    Return incident-shaped dicts ready for ingest normalize_record.
    Geocoding is optional but required for map plotting.
    """
    cache = load_geocode_cache()
    out: list[dict[str, Any]] = []
    geocode_budget = max_geocode

    for year in years:
        wt = fetch_year_list_wikitext(year)
        if not wt:
            print(f"wikipedia: no list for {year}")
            continue
        parsed = parse_year_list(wt, year)
        print(f"wikipedia: parsed {len(parsed)} candidates from {year}")
        for row in parsed:
            place = row.pop("_place", None)
            row.pop("_source", None)
            if geocode and place and geocode_budget > 0:
                coords = geocode_place(place, cache)
                geocode_budget -= 1
                if coords:
                    row["lat"], row["lon"] = coords
                    out.append(row)
                    continue
            # Without coords the map cannot plot the point — skip.
            # Callers may still inspect skipped names via state logs.
            if "lat" in row and "lon" in row:
                out.append(row)
    if geocode:
        save_geocode_cache(cache)
    return out
