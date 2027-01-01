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

import email.utils
import html as html_lib
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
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
    ("ferry", re.compile(r"\b(ferry|passenger ship|cruise ship|ocean liner|passenger boat|tour boat|tourist boat|pleasure boat|migrant boat|wooden boat carrying|commuter boat|boat disaster|ferry accident|dhows?|water taxi|riverboat|yacht|schooner|superyacht)\b", re.I)),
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


def normalize_sea_name(raw: str) -> str:
    """Clean extracted water-body names: strip leading 'the ', trailing '/', punctuation, and collapse spaces."""
    s = re.sub(r"\s+", " ", str(raw or "")).strip(" ,.;:/-")
    s = re.sub(r"^the\s+", "", s, flags=re.I).strip(" ,.;:/-")
    return s


def extract_sea_from_text(text: str) -> str:
    head = (text or "")[:700]
    # Named prefix water bodies ("Lake Kariba", "Gulf of Aden", "Bay of Biscay", "Strait of Hormuz", "Sea of Japan")
    m_pre = re.search(
        r"\b(?:in|off|near|across|on)\s+(?:the\s+)?((?:Lake|Gulf of|Bay of|Strait of|Sea of|Coast of)\s+[A-Z][A-Za-z'-]+(?:\s+[A-Z][A-Za-z'-]+){0,2})\b",
        head,
    )
    if m_pre:
        return normalize_sea_name(m_pre.group(1))
    m = re.search(
        r"\b(?:in|off|near|across|on)\s+(?:the\s+)?([A-Z][A-Za-z\s'-]{2,45}?(?:Sea|Ocean|Gulf|Bay|Strait|Channel|River|Lake|Sound|Harbour|Harbor|Coast|Islands?|Peninsula|Reef|Atoll))\b",
        head,
    )
    if m:
        return normalize_sea_name(m.group(1))
    return ""


def _trim_clean_sentence(text: str, max_len: int = 340) -> str:
    """Trim text cleanly at a sentence boundary without mid-sentence truncation."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_len:
        return s
    window = s[:max_len]
    m_end = None
    for m in re.finditer(r"[.!?](?:\s|$)", window):
        if m.end() >= 60:
            m_end = m
    if m_end:
        return window[: m_end.start() + 1].strip()
    return window.rsplit(" ", 1)[0].rstrip(",;:") + "..."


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
            desc = _trim_clean_sentence(extract, 340)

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


def _http_get_text(
    url: str,
    *,
    cache: Optional[DiskCache] = None,
    limiter: Optional[HostRateLimiter] = None,
    timeout: int = 20,
    retries: int = 2,
) -> Optional[str]:
    cache_key = f"discovery_txt:{url}"
    if cache:
        hit = cache.get("discovery_http", cache_key)
        if isinstance(hit, str):
            return hit

    host = urllib.parse.urlparse(url).netloc
    for attempt in range(retries):
        if limiter:
            limiter.wait(host)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read().decode("utf-8", errors="replace")
                if cache:
                    cache.set("discovery_http", cache_key, text)
                return text
        except Exception:
            if attempt + 1 < retries:
                time.sleep(1.0 * (attempt + 1))
    return None


def _strip_html_tags(s: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def _parse_rfc2822_date(pub_date: str) -> str:
    if not pub_date:
        return ""
    try:
        dt = email.utils.parsedate_to_datetime(pub_date)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return extract_date_from_text(pub_date)


MAIB_VESSEL_RE = re.compile(
    r"(?:sinking|capsize|capsizing|foundering|loss|grounding|collision|fire)\s+(?:and\s+(?:sinking|capsize|foundering|loss)\s+)?of\s+(?:the\s+)?(?:(?:small|twin-rig|prawn|multipurpose|stern|beam|scallop|creel|wooden|steel|uk|british|scottish|motor|sailing|passenger|cargo|fishing|commercial|pleasure|work|survey|patrol|ro-ro|general|bulk|container|chemical|oil|whelk|pair|seine)\s+)*(?:trawler|fishing vessel|vessel|ferry|boat|ship|yacht|tug|barge|coaster|freighter|tanker|carrier|dredger|potter|netter|crabber|rib|craft|workboat|catamaran|ketch|schooner|liner|cruiser)\s+([A-Z][A-Za-z0-9'\- ]{1,38}?)(?:\s+(?:with\s+loss|while\s+|off\s+|in\s+|near\s+|east\s+of|west\s+of|north\s+of|south\s+of|at\s+|following|after|\(|,)|$)",
    re.I,
)

RSS_WRECK_CUE_RE = re.compile(
    r"\b(sank|sunk|sinks|sinking|shipwreck|capsized|capsizes|capsizing|foundered|founders|foundering|vessel lost|wreck found|wreck discovered)\b",
    re.I,
)

NEWS_VESSEL_NAME_RE = re.compile(
    r"\b(?:MV|MS|SS|RMS|HMS|USS|FV|RV|SV|MT|MY)\s+([A-Z][A-Za-z0-9'\-]+(?:\s+[A-Z0-9][A-Za-z0-9'\-]+){0,2})\b"
)

MARITIME_RSS_FEEDS: dict[str, str] = {
    "gcaptain": "https://gcaptain.com/feed/",
    "splash247": "https://splash247.com/feed/",
    "marine_insight": "https://www.marineinsight.com/feed/",
}

GOOGLE_NEWS_QUERIES: list[str] = [
    '("ship sank" OR "vessel sank" OR "ferry capsized" OR "cargo ship sank")',
    '("trawler sank" OR "fishing boat sank" OR "shipwreck discovered" OR "wreck found")',
]


def discover_from_uk_maib(
    *,
    limit: int = 30,
    cache: Optional[DiskCache] = None,
    limiter: Optional[HostRateLimiter] = None,
) -> list[dict[str, Any]]:
    """Tier-1 UK Government Marine Accident Investigation Branch (MAIB) official sinking/capsize reports."""
    params = urllib.parse.urlencode({
        "filter_format": "maib_report",
        "q": "sinking OR capsize OR foundering",
        "count": min(limit, 50),
    })
    url = f"https://www.gov.uk/api/search.json?{params}"
    data = _http_get_json(url, cache=cache, limiter=limiter)
    if not data:
        return []

    candidates: list[dict[str, Any]] = []
    for item in data.get("results", []):
        title = str(item.get("title") or "").strip()
        link = str(item.get("link") or "").strip()
        desc_raw = str(item.get("description") or "").strip()
        pub_ts = str(item.get("public_timestamp") or "").strip()

        if not title or not link:
            continue
        if not re.search(r"\b(sink|sank|sunk|capsize|founder|loss of)\b", title, re.I):
            continue

        vm = MAIB_VESSEL_RE.search(title)
        vessel_name = vm.group(1).strip(" ,.-") if vm else clean_vessel_title(title)
        if len(vessel_name) < 2:
            continue

        deaths: Optional[int] = None
        dm = re.search(r"loss of (\d+)\s+liv(?:e|es|e)", title, re.I)
        if not dm:
            dm = re.search(r"loss of (\d+)\s+life", title, re.I)
        if dm:
            deaths = int(dm.group(1))

        loc_m = re.search(r"Location:\s*([^.\n]+)", desc_raw, re.I)
        raw_sea = loc_m.group(1).strip() if loc_m else (extract_sea_from_text(title) or "United Kingdom waters")
        # Strip leading nautical-distance bearings ("1.2nm south east of Southend Pier" -> "Southend Pier")
        # so Nominatim / v3 Geo Intelligence can geocode the coastal landmark cleanly.
        sea = normalize_sea_name(
            re.sub(
                r"^(?:approximately\s+|approx\.?\s+|about\s+|near\s+)?\d+(?:\.\d+)?\s*(?:nm|nautical\s+miles?|miles?|km)\s+(?:(?:north|south|east|west|north-?east|north-?west|south-?east|south-?west|ne|nw|se|sw)\s+)+(?:of\s+)?",
                "",
                raw_sea,
                flags=re.I,
            )
        ) or normalize_sea_name(raw_sea)

        # Do NOT substitute GOV.UK report public_timestamp for the actual sinking date;
        # leave blank when not in title/description so v3 extracts the true incident date from the report page.
        date_str = extract_date_from_text(f"{title} {desc_raw}")

        full_url = f"https://www.gov.uk{link}" if link.startswith("/") else link
        desc = f"{title}. {desc_raw}".strip()
        if not desc.endswith("."):
            desc += "."

        candidates.append({
            "name": vessel_name,
            "wiki_title": title,
            "date": date_str,
            "lat": None,
            "lon": None,
            "cls": infer_vessel_class(title, desc),
            "deaths": deaths,
            "sea": sea,
            "precision": "unknown",
            "desc": desc,
            "src": [canonicalize_source_url(full_url)],
            "wikidata_qid": None,
            "discovery_source": "gov_uk:maib_report",
        })
    return candidates


def _parse_rss_feed(
    feed_url: str,
    source_label: str,
    *,
    limit: int = 25,
    cache: Optional[DiskCache] = None,
    limiter: Optional[HostRateLimiter] = None,
) -> list[dict[str, Any]]:
    xml_text = _http_get_text(feed_url, cache=cache, limiter=limiter)
    if not xml_text:
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    candidates: list[dict[str, Any]] = []
    for item in root.findall(".//item"):
        title = _strip_html_tags(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        summary = _strip_html_tags(item.findtext("description") or "")
        pub_date = (item.findtext("pubDate") or "").strip()

        if not title or not link:
            continue
        combined = f"{title} {summary}"
        if not RSS_WRECK_CUE_RE.search(combined):
            continue

        # Extract named vessel if present (MV/MS/SS/HMS/USS/FV ...), else clean headline
        nm = NEWS_VESSEL_NAME_RE.search(combined)
        if nm:
            vessel_name = nm.group(0).strip()
        else:
            # Strip trailing " - Publisher Name" from Google News headlines
            vessel_name = re.sub(r"\s+[-–|]\s+[^-–|]{2,40}$", "", title).strip()

        date_str = extract_date_from_text(combined) or _parse_rfc2822_date(pub_date)
        sea = extract_sea_from_text(combined) or "Unknown"
        desc = _trim_clean_sentence(summary, 320) if len(summary) >= 50 else _trim_clean_sentence(f"{title}. {summary}".strip(), 320)

        candidates.append({
            "name": clean_vessel_title(vessel_name),
            "wiki_title": title,
            "date": date_str,
            "lat": None,
            "lon": None,
            "cls": infer_vessel_class(title, summary),
            "deaths": None,
            "sea": sea,
            "precision": "unknown",
            "desc": desc,
            "src": [canonicalize_source_url(link)],
            "wikidata_qid": None,
            "discovery_source": source_label,
        })
        if len(candidates) >= limit:
            break
    return candidates


def discover_from_maritime_rss(
    feeds: Optional[list[str]] = None,
    *,
    limit_per_feed: int = 20,
    cache: Optional[DiskCache] = None,
    limiter: Optional[HostRateLimiter] = None,
) -> list[dict[str, Any]]:
    """Tier-2 global maritime press RSS harvesters (gCaptain, Splash247, Marine Insight)."""
    selected = feeds or list(MARITIME_RSS_FEEDS.keys())
    out: list[dict[str, Any]] = []
    for key in selected:
        url = MARITIME_RSS_FEEDS.get(key)
        if not url:
            continue
        out.extend(
            _parse_rss_feed(
                url,
                f"maritime_rss:{key}",
                limit=limit_per_feed,
                cache=cache,
                limiter=limiter,
            )
        )
    return out


def discover_from_google_news_rss(
    queries: Optional[list[str]] = None,
    *,
    limit_per_query: int = 20,
    cache: Optional[DiskCache] = None,
    limiter: Optional[HostRateLimiter] = None,
) -> list[dict[str, Any]]:
    """Open-web global news search via Google News RSS (Reuters, BBC, AP, Coast Guard, regional press)."""
    qs = queries or GOOGLE_NEWS_QUERIES
    out: list[dict[str, Any]] = []
    for q in qs:
        params = urllib.parse.urlencode({"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"})
        url = f"https://news.google.com/rss/search?{params}"
        out.extend(
            _parse_rss_feed(
                url,
                "open_web:google_news_rss",
                limit=limit_per_query,
                cache=cache,
                limiter=limiter,
            )
        )
    return out
