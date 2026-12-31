#!/usr/bin/env python3
"""
Free ($0) Multi-Source Shipwreck Discovery Harvesters.

Sources:
  1. Wikipedia Shipwreck Categories (e.g. Category:2024_shipwrecks,
     Category:2025_shipwrecks, Category:2026_shipwrecks,
     Category:2023_shipwrecks, Category:Maritime_incidents_in_2024/2025/2026).
  2. Wikidata SPARQL (documented shipwrecks Q852190 with coordinates + date +
     English Wikipedia article).

All network calls use polite rate limits and the standard Wreckship User-Agent.
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from typing import Any, Optional

from scripts.enrichment_v3.cache_and_limits import DiskCache, HostRateLimiter
from scripts.enrichment_v3.contracts import canonicalize_source_url

USER_AGENT = "WreckshipDiscoveryBot/1.0 (https://www.wreckship.me; open maritime history archive)"

DEFAULT_WIKI_CATEGORIES: list[str] = [
    "Category:2026 shipwrecks",
    "Category:2025 shipwrecks",
    "Category:2024 shipwrecks",
    "Category:2023 shipwrecks",
    "Category:Maritime incidents in 2026",
    "Category:Maritime incidents in 2025",
    "Category:Maritime incidents in 2024",
]

CLS_KEYWORDS: list[tuple[str, re.Pattern[str]]] = [
    ("submarine", re.compile(r"\b(submarine|u-boat|submersible|mini-sub)\b", re.I)),
    ("military", re.compile(r"\b(warship|battleship|cruiser|destroyer|frigate|corvette|minesweeper|patrol boat|naval|navy|gunboat|aircraft carrier|landing ship|amphibious|torpedo boat|hms |uss |ijn |sms |ara )\b", re.I)),
    ("enviro", re.compile(r"\b(oil tanker|oil spill|chemical tanker|crude carrier|vlcc|supertanker|drilling rig|oil platform)\b", re.I)),
    ("ferry", re.compile(r"\b(ferry|passenger ship|cruise ship|ocean liner|passenger boat|tour boat|tourist boat|pleasure boat|migrant boat|wooden boat carrying|dhows?|water taxi|riverboat|yacht|schooner|superyacht)\b", re.I)),
    ("cargo", re.compile(r"\b(cargo ship|container ship|bulk carrier|freighter|merchant ship|tugboat|trawler|fishing vessel|fishing boat|barge|coaster|dredger|ro-ro|car carrier|tanker|general cargo|supply vessel)\b", re.I)),
]


def _http_get_json(
    url: str,
    *,
    cache: Optional[DiskCache] = None,
    limiter: Optional[HostRateLimiter] = None,
    accept: str = "application/json",
    timeout: int = 25,
    retries: int = 3,
) -> Optional[dict[str, Any]]:
    cache_key = f"discovery:{url}"
    if cache:
        hit = cache.get("discovery_http", cache_key)
        if hit is not None:
            return hit

    host = urllib.parse.urlparse(url).netloc
    for attempt in range(retries):
        if limiter:
            limiter.wait(host)
        req = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": accept},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if cache:
                    cache.set("discovery_http", cache_key, data)
                return data
        except Exception:
            if attempt + 1 < retries:
                time.sleep(1.0 * (attempt + 1))
    return None


def infer_vessel_class(title: str, text: str) -> str:
    hay = f"{title} {text[:800]}"
    for cls, pat in CLS_KEYWORDS:
        if pat.search(hay):
            return cls
    return "other"


def extract_date_from_text(text: str, fallback_year: Optional[int] = None) -> str:
    """Extract an ISO YYYY-MM-DD or YYYY date from the lead text."""
    head = (text or "")[:600]
    months = {
        "january": "01", "february": "02", "march": "03", "april": "04",
        "may": "05", "june": "06", "july": "07", "august": "08",
        "september": "09", "october": "10", "november": "11", "december": "12",
    }
    # e.g. "20 August 2024"
    m = re.search(
        r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(1[5-9]\d{2}|20\d{2})\b",
        head,
        re.I,
    )
    if m:
        day = int(m.group(1))
        mo = months[m.group(2).lower()]
        yr = m.group(3)
        if 1 <= day <= 31:
            return f"{yr}-{mo}-{day:02d}"
    # e.g. "August 20, 2024"
    m2 = re.search(
        r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),?\s+(1[5-9]\d{2}|20\d{2})\b",
        head,
        re.I,
    )
    if m2:
        mo = months[m2.group(1).lower()]
        day = int(m2.group(2))
        yr = m2.group(3)
        if 1 <= day <= 31:
            return f"{yr}-{mo}-{day:02d}"
    if fallback_year:
        return str(fallback_year)
    m3 = re.search(r"\b(1[5-9]\d{2}|20\d{2})\b", head)
    return m3.group(1) if m3 else ""


def extract_sea_from_text(text: str) -> str:
    head = (text or "")[:700]
    m = re.search(
        r"\b(?:in|off|near|across|on)\s+(?:the\s+)?([A-Z][A-Za-z\s'-]{2,45}?(?:Sea|Ocean|Gulf|Bay|Strait|Channel|River|Lake|Sound|Harbour|Harbor|Coast|Islands?|Peninsula|Reef|Atoll))\b",
        head,
    )
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return ""


def clean_vessel_title(title: str) -> str:
    """Turn a Wikipedia article title like 'Sinking of the Bayesian' or 'MV Rubymar' into a clean display name."""
    t = title.strip()
    t = re.sub(r"\s*\((?:ship|vessel|yacht|ferry|boat|trawler|tanker|cargo ship|container ship|submarine|\d{4})\)\s*$", "", t, flags=re.I)
    return t.strip()


def discover_from_wikipedia_categories(
    categories: Optional[list[str]] = None,
    *,
    limit_per_category: int = 40,
    cache: Optional[DiskCache] = None,
    limiter: Optional[HostRateLimiter] = None,
) -> list[dict[str, Any]]:
    """Harvest candidate shipwreck pages from Wikipedia categories."""
    cats = categories or DEFAULT_WIKI_CATEGORIES
    seen_titles: set[str] = set()
    raw_titles: list[tuple[str, str, Optional[int]]] = []

    for cat in cats:
        yr_m = re.search(r"\b(1[5-9]\d{2}|20\d{2})\b", cat)
        cat_year = int(yr_m.group(1)) if yr_m else None
        params = urllib.parse.urlencode({
            "action": "query",
            "list": "categorymembers",
            "cmtitle": cat,
            "cmnamespace": 0,  # Main article namespace only
            "cmlimit": min(limit_per_category, 50),
            "format": "json",
            "utf8": 1,
        })
        data = _http_get_json(
            f"https://en.wikipedia.org/w/api.php?{params}",
            cache=cache,
            limiter=limiter,
        )
        if not data:
            continue
        for member in data.get("query", {}).get("categorymembers", []):
            title = str(member.get("title") or "").strip()
            if not title or title in seen_titles:
                continue
            seen_titles.add(title)
            raw_titles.append((title, cat, cat_year))

    if not raw_titles:
        return []

    # Batch-fetch page extracts, coordinates, URL, and Wikidata QID (20 titles per request)
    candidates: list[dict[str, Any]] = []
    meta_by_title = {t: (cat, cy) for t, cat, cy in raw_titles}
    batch_size = 20
    for i in range(0, len(raw_titles), batch_size):
        batch = [t for t, _, _ in raw_titles[i : i + batch_size]]
        params = urllib.parse.urlencode({
            "action": "query",
            "titles": "|".join(batch),
            "redirects": 1,
            "prop": "extracts|coordinates|info|pageprops",
            "exintro": 1,
            "explaintext": 1,
            "exchars": 700,
            "inprop": "url",
            "ppprop": "wikibase_item",
            "format": "json",
            "utf8": 1,
        })
        data = _http_get_json(
            f"https://en.wikipedia.org/w/api.php?{params}",
            cache=cache,
            limiter=limiter,
        )
        if not data:
            continue
        pages = data.get("query", {}).get("pages", {})
        for pid, page in pages.items():
            if str(pid) == "-1" or page.get("missing") is not None:
                continue
            title = str(page.get("title") or "").strip()
            extract = re.sub(r"\s+", " ", str(page.get("extract") or "")).strip()
            fullurl = str(page.get("fullurl") or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}")
            qid = (page.get("pageprops") or {}).get("wikibase_item")
            coords = (page.get("coordinates") or [{}])[0]
            lat = coords.get("lat")
            lon = coords.get("lon")
            cat_name, cat_year = meta_by_title.get(title, ("wikipedia_category", None))

            src_list = [canonicalize_source_url(fullurl)]
            if qid:
                src_list.append(f"https://www.wikidata.org/wiki/{qid}")

            date_str = extract_date_from_text(extract, fallback_year=cat_year)
            sea = extract_sea_from_text(extract)
            cls = infer_vessel_class(title, extract)
            desc = extract[:340].rsplit(".", 1)[0] + "." if "." in extract[:340] else extract[:300]

            candidates.append({
                "name": clean_vessel_title(title),
                "wiki_title": title,
                "date": date_str,
                "lat": round(float(lat), 5) if lat is not None else None,
                "lon": round(float(lon), 5) if lon is not None else None,
                "cls": cls,
                "deaths": None,
                "sea": sea or "Unknown",
                "precision": "exact" if (lat is not None and lon is not None) else "unknown",
                "desc": desc,
                "src": src_list,
                "wikidata_qid": qid,
                "discovery_source": f"wikipedia:{cat_name}",
            })
    return candidates


def discover_from_wikidata_sparql(
    *,
    min_year: int = 2020,
    max_year: int = 2026,
    limit: int = 60,
    cache: Optional[DiskCache] = None,
    limiter: Optional[HostRateLimiter] = None,
) -> list[dict[str, Any]]:
    """Harvest documented shipwrecks with coordinates + English Wikipedia article from Wikidata SPARQL."""
    sparql = f"""
SELECT DISTINCT ?item ?itemLabel ?date ?coord ?deaths ?article WHERE {{
  ?item wdt:P31/wdt:P279* wd:Q852190 .
  ?item wdt:P625 ?coord .
  {{ ?item wdt:P585 ?date . }} UNION {{ ?item wdt:P576 ?date . }}
  FILTER(YEAR(?date) >= {int(min_year)} && YEAR(?date) <= {int(max_year)})
  OPTIONAL {{ ?item wdt:P1120 ?deaths . }}
  ?article schema:about ?item ;
           schema:isPartOf <https://en.wikipedia.org/> .
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
ORDER BY DESC(?date)
LIMIT {int(limit)}
""".strip()

    params = urllib.parse.urlencode({"query": sparql, "format": "json"})
    url = f"https://query.wikidata.org/sparql?{params}"
    data = _http_get_json(
        url,
        cache=cache,
        limiter=limiter,
        accept="application/sparql-results+json",
        timeout=30,
    )
    if not data:
        return []

    candidates: list[dict[str, Any]] = []
    seen_qids: set[str] = set()
    for row in data.get("results", {}).get("bindings", []):
        item_uri = (row.get("item") or {}).get("value", "")
        qid_m = re.search(r"(Q\d+)$", item_uri)
        qid = qid_m.group(1) if qid_m else None
        if qid and qid in seen_qids:
            continue
        if qid:
            seen_qids.add(qid)

        label = str((row.get("itemLabel") or {}).get("value") or "").strip()
        if not label or re.match(r"^Q\d+$", label):
            continue

        coord_str = str((row.get("coord") or {}).get("value") or "")
        cm = re.match(r"Point\(\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)\s*\)", coord_str)
        lon = round(float(cm.group(1)), 5) if cm else None
        lat = round(float(cm.group(2)), 5) if cm else None

        raw_date = str((row.get("date") or {}).get("value") or "")
        dm = re.match(r"^(\d{4}-\d{2}-\d{2})", raw_date)
        date_str = dm.group(1) if dm else ""

        deaths_raw = (row.get("deaths") or {}).get("value")
        deaths: Optional[int] = None
        if deaths_raw is not None:
            try:
                deaths = int(float(deaths_raw))
            except Exception:
                deaths = None

        article_url = str((row.get("article") or {}).get("value") or "").strip()
        src_list: list[str] = []
        if article_url:
            src_list.append(canonicalize_source_url(article_url))
        if qid:
            src_list.append(f"https://www.wikidata.org/wiki/{qid}")

        candidates.append({
            "name": clean_vessel_title(label),
            "wiki_title": urllib.parse.unquote(article_url.rsplit("/wiki/", 1)[-1]).replace("_", " ") if "/wiki/" in article_url else label,
            "date": date_str,
            "lat": lat,
            "lon": lon,
            "cls": infer_vessel_class(label, ""),
            "deaths": deaths,
            "sea": "Unknown",
            "precision": "exact" if (lat is not None and lon is not None) else "unknown",
            "desc": "",
            "src": src_list,
            "wikidata_qid": qid,
            "discovery_source": "wikidata:sparql_Q852190",
        })
    return candidates
