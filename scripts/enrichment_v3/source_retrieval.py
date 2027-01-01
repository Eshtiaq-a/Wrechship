#!/usr/bin/env python3
"""
A2 (Source Retrieval Agent) — Real External HTTP Retrieval & Source Quality Engine.

Retrieves original source content from $0 public endpoints:
  - Wikipedia Search + REST Summary + Full Intro Extracts
  - Wikidata Entity Search + Structured Claims (P571, P575, P585, P625, P1120, P31, P17)
  - Direct verification of existing catalogue source URLs (HEAD/GET + text extraction)

Strict invariants:
  - Never fabricates source text or pretends an unreachable URL succeeded.
  - Classifies every source into Tier 1..4 via contracts.classify_source_tier().
  - Detects duplicate URLs and circular Wikipedia mirrors (domain + high n-gram overlap).
"""

from __future__ import annotations

import html
import ipaddress
import json
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Optional

from .cache_and_limits import DiskCache, HostRateLimiter
from .contracts import RetrievedSource, canonicalize_source_url, classify_source_tier

USER_AGENT = "WreckshipIntelligence/3.0 (https://www.wreckship.me; $0 maritime archive research)"

WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
WIKIPEDIA_REST = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def is_safe_public_url(url: str) -> tuple[bool, str]:
    """Block SSRF targets: non-HTTP(S) schemes, localhost, loopback, RFC1918, link-local, metadata IPs."""
    try:
        parsed = urllib.parse.urlsplit(str(url or "").strip())
    except Exception:
        return False, "invalid_url"
    if parsed.scheme not in ("http", "https"):
        return False, f"disallowed_scheme:{parsed.scheme}"
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "localhost.localdomain") or host.endswith(".local") or host.endswith(".internal"):
        return False, f"blocked_host:{host}"
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified:
            return False, f"blocked_ip:{ip_obj}"
        return True, "ok"
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except OSError:
        return False, "dns_resolution_failed"
    for _, _, _, _, sockaddr in infos:
        ip_str = sockaddr[0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            return False, f"invalid_resolved_ip:{ip_str}"
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified:
            return False, f"blocked_resolved_ip:{ip_obj}"
    return True, "ok"


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-validates every HTTP redirect target against SSRF rules before connecting."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe, reason = is_safe_public_url(newurl)
        if not safe:
            raise urllib.error.URLError(f"ssrf_redirect_blocked:{reason}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _strip_html(raw_html: str, max_chars: int = 2400) -> str:
    text = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", raw_html, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_chars]


def _word_shingles(text: str, k: int = 5) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    if len(words) < k:
        return set(words)
    return {" ".join(words[i : i + k]) for i in range(len(words) - k + 1)}


def text_overlap_ratio(a: str, b: str) -> float:
    sa = _word_shingles(a)
    sb = _word_shingles(b)
    if not sa or not sb:
        return 0.0
    inter = len(sa & sb)
    return inter / min(len(sa), len(sb))


class SourceRetrievalAgent:
    """A2: Retrieves, caches, extracts, and deduplicates external evidence."""

    def __init__(
        self,
        cache: Optional[DiskCache] = None,
        limiter: Optional[HostRateLimiter] = None,
        offline: bool = False,
    ) -> None:
        self.cache = cache or DiskCache()
        self.limiter = limiter or HostRateLimiter()
        self.offline = offline
        self.http_requests = 0
        self._counter_lock = threading.Lock()
        self._ctx = _ssl_context()
        self._opener = urllib.request.build_opener(
            _SafeRedirectHandler(),
            urllib.request.HTTPSHandler(context=self._ctx),
        )

    def _http_get(
        self,
        url: str,
        *,
        expect_json: bool = True,
        timeout_s: int = 14,
        retries: int = 2,
    ) -> dict[str, Any]:
        cache_key = f"{'json' if expect_json else 'raw'}:{url}"
        cached = self.cache.get("http", cache_key)
        if cached is not None:
            # Never serve previously poisoned non-200 (e.g., DDG HTTP 202 CAPTCHA) as ok
            if not cached.get("ok") or cached.get("status") == 200:
                return cached

        if self.offline:
            return {
                "ok": False,
                "url": url,
                "status": None,
                "data": None,
                "error": "offline_mode",
                "retrieved_at": _utcnow_iso(),
            }

        safe, reason = is_safe_public_url(url)
        if not safe:
            return {
                "ok": False,
                "url": url,
                "status": None,
                "data": None,
                "error": f"ssrf_blocked:{reason}",
                "retrieved_at": _utcnow_iso(),
            }

        host = urllib.parse.urlsplit(url).netloc
        last_err = "unknown_error"
        last_status = None
        for attempt in range(1, retries + 1):
            self.limiter.wait(host)
            with self._counter_lock:
                self.http_requests += 1
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/json" if expect_json else "text/html,application/xhtml+xml,*/*;q=0.8",
                },
            )
            try:
                with self._opener.open(req, timeout=timeout_s) as resp:
                    status = getattr(resp, "status", 200)
                    raw = resp.read(2_000_000).decode("utf-8", errors="replace")
                    if status != 200:
                        last_status = status
                        last_err = f"non_200_status:{status}"
                        break
                    if not expect_json and any(tok in raw[:2000].lower() for tok in ("anomaly-modal", "bot challenge", "captcha")):
                        last_status = status
                        last_err = "anti_bot_challenge"
                        break
                    data = json.loads(raw) if expect_json else raw
                    env = {
                        "ok": True,
                        "url": resp.geturl() or url,
                        "status": status,
                        "data": data,
                        "error": None,
                        "retrieved_at": _utcnow_iso(),
                    }
                    self.cache.set("http", cache_key, env)
                    return env
            except urllib.error.HTTPError as e:
                last_status = e.code
                last_err = f"http_{e.code}"
                if e.code in (429, 503):
                    ra = e.headers.get("Retry-After") if e.headers else None
                    wait_s = min(15.0, float(ra)) if (ra and ra.isdigit()) else (2.0 * attempt)
                    self.limiter.backoff(host, wait_s)
                    continue
                if e.code in (404, 410, 403, 400):
                    break
            except urllib.error.URLError as e:
                last_err = f"url_error:{type(e.reason).__name__}"
            except TimeoutError:
                last_err = "timeout"
            except json.JSONDecodeError:
                last_err = "invalid_json"
                break
            except Exception as e:
                last_err = f"error:{type(e).__name__}"
            if attempt < retries:
                time.sleep(0.8 * attempt)

        env = {
            "ok": False,
            "url": url,
            "status": last_status,
            "data": None,
            "error": last_err,
            "retrieved_at": _utcnow_iso(),
        }
        if last_status in (404, 410):
            self.cache.set("http", cache_key, env)
        return env

    def search_wikipedia(self, query: str, limit: int = 4) -> list[str]:
        """Return candidate Wikipedia page titles for a query."""
        params = urllib.parse.urlencode({
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srlimit": str(limit),
            "format": "json",
            "utf8": "1",
        })
        env = self._http_get(f"{WIKIPEDIA_API}?{params}", expect_json=True)
        if not env.get("ok") or not isinstance(env.get("data"), dict):
            return []
        hits = env["data"].get("query", {}).get("search", [])
        return [h.get("title", "") for h in hits if h.get("title")]

    def fetch_wikipedia_page(self, title: str) -> RetrievedSource:
        """Fetch Wikipedia REST summary + MediaWiki intro extract for a page title."""
        encoded = urllib.parse.quote(title.replace(" ", "_"), safe="")
        rest_url = WIKIPEDIA_REST.format(title=encoded)
        env = self._http_get(rest_url, expect_json=True)
        canonical_url = f"https://en.wikipedia.org/wiki/{encoded}"
        tier, stype, is_mirror = classify_source_tier(canonical_url)

        if not env.get("ok") or not isinstance(env.get("data"), dict):
            return RetrievedSource(
                url=canonical_url,
                title=title,
                source_tier=tier,
                source_type=stype,
                retrieved_at=env.get("retrieved_at", _utcnow_iso()),
                http_status=env.get("status"),
                ok=False,
                error=env.get("error") or "wikipedia_fetch_failed",
            )

        data = env["data"]
        page_url = data.get("content_urls", {}).get("desktop", {}).get("page") or canonical_url
        extract = str(data.get("extract") or "").strip()
        desc = str(data.get("description") or "").strip()
        is_disambig = (
            str(data.get("type") or "").lower() == "disambiguation"
            or "disambiguation" in desc.lower()
            or bool(re.search(r"\b(?:may|can|might|most commonly|usually|often)\s+refer(?:s)?\s+to\b", extract[:260], re.I))
        )
        if is_disambig:
            return RetrievedSource(
                url=page_url,
                title=str(data.get("title") or title),
                source_tier=tier,
                source_type="wikipedia",
                retrieved_at=env.get("retrieved_at", _utcnow_iso()),
                http_status=env.get("status", 200),
                ok=False,
                error="wikipedia_disambiguation_page",
                is_circular_mirror=is_mirror,
                structured_facts={"is_disambiguation": True},
            )
        coords = data.get("coordinates")
        structured: dict[str, Any] = {}
        if desc:
            structured["short_description"] = desc
        if isinstance(coords, dict) and "lat" in coords and "lon" in coords:
            structured["lat"] = float(coords["lat"])
            structured["lon"] = float(coords["lon"])
        if data.get("wikibase_item"):
            structured["wikidata_qid"] = data["wikibase_item"]

        # Pull richer plain-text intro if REST summary is concise (<1200 chars) so sinking dates & full casualty details are captured
        if len(extract) < 1200:
            qparams = urllib.parse.urlencode({
                "action": "query",
                "prop": "extracts",
                "exintro": "1",
                "explaintext": "1",
                "titles": title,
                "format": "json",
                "utf8": "1",
            })
            ext_env = self._http_get(f"{WIKIPEDIA_API}?{qparams}", expect_json=True)
            if ext_env.get("ok") and isinstance(ext_env.get("data"), dict):
                pages = ext_env["data"].get("query", {}).get("pages", {})
                for p in pages.values():
                    full_intro = str(p.get("extract") or "").strip()
                    if len(full_intro) > len(extract):
                        extract = full_intro[:6000]
            # If the intro is still very short (<350 chars, e.g. MV Tricolor where sinking is in section 2), pull opening body text
            if len(extract) < 350:
                bparams = urllib.parse.urlencode({
                    "action": "query",
                    "prop": "extracts",
                    "exchars": "3200",
                    "explaintext": "1",
                    "titles": title,
                    "format": "json",
                    "utf8": "1",
                })
                body_env = self._http_get(f"{WIKIPEDIA_API}?{bparams}", expect_json=True)
                if body_env.get("ok") and isinstance(body_env.get("data"), dict):
                    pages = body_env["data"].get("query", {}).get("pages", {})
                    for p in pages.values():
                        body_txt = str(p.get("extract") or "").strip()
                        if len(body_txt) > len(extract):
                            extract = body_txt[:6000]

        return RetrievedSource(
            url=page_url,
            title=str(data.get("title") or title),
            source_tier=tier,
            source_type="wikipedia",
            retrieved_at=env.get("retrieved_at", _utcnow_iso()),
            http_status=env.get("status", 200),
            ok=bool(extract),
            passage=extract[:6000],
            is_circular_mirror=is_mirror,
            structured_facts=structured,
        )

    def fetch_wikipedia_deep(self, title: str, max_chars: int = 16000) -> Optional[str]:
        """Deep-retry escalation: fetch up to 16,000 chars of Wikipedia body text when intro omits sinking/Fate date."""
        bparams = urllib.parse.urlencode({
            "action": "query",
            "prop": "extracts",
            "exchars": str(max_chars),
            "explaintext": "1",
            "titles": title,
            "format": "json",
            "utf8": "1",
        })
        body_env = self._http_get(f"{WIKIPEDIA_API}?{bparams}", expect_json=True)
        if not body_env.get("ok") or not isinstance(body_env.get("data"), dict):
            return None
        for p in body_env["data"].get("query", {}).get("pages", {}).values():
            txt = str(p.get("extract") or "").strip()
            if txt:
                return txt[:max_chars]
        return None

    def fetch_wikipedia_list_row(self, list_title: str, vessel_name: str, target_year: str = "") -> Optional[RetrievedSource]:
        """Fetch a Wikipedia 'List of shipwrecks in <Month> <Year>' wikitext (cached per month) and extract
        the exact table row matching vessel_name together with its day heading."""
        if not list_title.lower().startswith("list of shipwrecks in "):
            return None
        params = urllib.parse.urlencode({
            "action": "parse",
            "page": list_title,
            "prop": "wikitext",
            "format": "json",
            "utf8": "1",
        })
        env = self._http_get(f"{WIKIPEDIA_API}?{params}", expect_json=True)
        if not env.get("ok") or not isinstance(env.get("data"), dict):
            return None
        wikitext = str(((env["data"].get("parse") or {}).get("wikitext") or {}).get("*") or "")
        if not wikitext:
            return None

        import unicodedata
        def _fold(s: str) -> str:
            s = unicodedata.normalize("NFKD", s or "")
            s = "".join(c for c in s if not unicodedata.combining(c))
            return re.sub(r"[^a-z0-9\s-]", " ", s.lower()).strip()

        clean_vessel = re.sub(r"^(?:rms|ss|hms|mv|ms|uss|ijn|sms|hmhs|hmas|hmcs|sv|fv|mt)\s+", "", vessel_name.strip(), flags=re.I)
        v_norm = _fold(clean_vessel)
        if len(v_norm) < 3:
            return None

        # Extract Month + Year or Year-only from list title
        m_my = re.search(r"in\s+([A-Za-z]+)\s+(\d{4})", list_title)
        m_yr = re.search(r"in\s+(\d{4})\b", list_title)
        month_year = f"{m_my.group(1)} {m_my.group(2)}" if m_my else (m_yr.group(1) if m_yr else target_year)
        year_part = m_my.group(2) if m_my else (m_yr.group(1) if m_yr else target_year)

        cur_day = ""
        cur_month = m_my.group(1) if m_my else ""
        matched_row = None
        wlines = wikitext.splitlines()
        for idx, line in enumerate(wlines):
            m_head = re.match(r"^==+\s*(\d{1,2}\s+[A-Za-z]+)\s*==+", line.strip())
            if m_head:
                cur_day = m_head.group(1)
                continue
            m_mhead = re.match(r"^==+\s*(January|February|March|April|May|June|July|August|September|October|November|December)\s*==+", line.strip(), re.I)
            if m_mhead:
                cur_month = m_mhead.group(1).capitalize()
                cur_day = ""
                continue
            sline = line.strip()
            if not sline.startswith(("|", "*", "''")):
                continue
            # Match either a table row or a {{shipwreck list item}} block (joining up to 4 lines if template spans lines)
            block = sline
            if "|ship=" in sline.lower() or sline.startswith("|-"):
                block = " ".join(wlines[idx : min(len(wlines), idx + 5)])
            ln_fold = _fold(block)
            if re.search(rf"\b{re.escape(v_norm)}\b", ln_fold):
                clean = re.sub(r"<ref[^>]*>.*?</ref>", "", block, flags=re.I)
                clean = re.sub(r"<ref[^>]*/>", "", clean, flags=re.I)
                clean = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", clean)
                clean = re.sub(r"\{\{flag\|([^|}]+)[^}]*\}\}", r"(\1)", clean, flags=re.I)
                clean = re.sub(r"\{\{(?:ship|ss|mv|hms|uss|sms|sclass)\|([^}]*)\}\}", lambda m: " ".join(x for x in m.group(1).split("|") if x and not x.isdigit())[:60], clean, flags=re.I)
                clean = re.sub(r"\{\{[^}]+\}\}", "", clean)
                clean = re.sub(r"''+", "", clean)
                clean = re.sub(r"\b(?:ship|flag|desc|ref)\s*=", " ", clean, flags=re.I)
                clean = re.sub(r"^\|\s*|\s*\|\|\s*|\|", " — ", clean)
                clean = re.sub(r"\(\s*\)", "", clean)
                clean = re.sub(r"(?:\s*[—–]\s*){2,}", " — ", clean)
                clean = re.sub(r"\s+([,.;:])", r"\1", clean)
                clean = re.sub(r"\s+", " ", clean).strip(" —|")
                # Strip redundant leading vessel name so we don't emit "Teia Maru (date): Teia Maru — ..."
                clean = re.sub(rf"^(?:{re.escape(vessel_name)}|{re.escape(clean_vessel)})\s*(?:[—–:-]+\s*)?", "", clean, flags=re.I).strip(" —|")
                if len(clean) >= 25:
                    if not clean.endswith((".", "!", "?")):
                        clean += "."
                    if cur_day and year_part:
                        date_prefix = f"{cur_day} {year_part}"
                    elif cur_month and year_part:
                        date_prefix = f"{cur_month} {year_part}"
                    else:
                        date_prefix = month_year
                    # Always anchor vessel name at start of extracted passage for clean identity verification
                    matched_row = (date_prefix, f"{vessel_name} ({date_prefix}): {clean}")
                    break

        if not matched_row:
            return None

        date_prefix, passage = matched_row
        encoded = urllib.parse.quote(list_title.replace(" ", "_"), safe="")
        page_url = f"https://en.wikipedia.org/wiki/{encoded}"
        tier, _, is_mirror = classify_source_tier(page_url)
        return RetrievedSource(
            url=page_url,
            title=list_title,
            source_tier=tier,
            source_type="wikipedia",
            retrieved_at=env.get("retrieved_at", _utcnow_iso()),
            http_status=200,
            ok=True,
            passage=passage[:2000],
            is_circular_mirror=is_mirror,
            structured_facts={"list_row_matched": True, "sinking_date": date_prefix},
        )

    def fetch_wikipedia_extlinks(self, title: str, limit: int = 2) -> list[str]:
        """$0 Deep-retry escalation: pull Tier 1-2 non-Wikimedia external links cited on a verified Wikipedia page."""
        if self.offline:
            return []
        params = urllib.parse.urlencode({
            "action": "query",
            "prop": "extlinks",
            "ellimit": "40",
            "titles": title,
            "format": "json",
            "utf8": "1",
        })
        env = self._http_get(f"{WIKIPEDIA_API}?{params}", expect_json=True)
        if not env.get("ok") or not isinstance(env.get("data"), dict):
            return []
        urls: list[str] = []
        seen: set[str] = set()
        for p in env["data"].get("query", {}).get("pages", {}).values():
            for link in p.get("extlinks", []):
                href = str(link.get("url") or link.get("*") or "").strip()
                if not href.startswith(("http://", "https://")):
                    continue
                if "wreckship.me" in href.lower() or "web.archive.org" in href.lower():
                    continue
                tier, stype, is_mirror = classify_source_tier(href)
                if is_mirror or tier > 2 or stype in ("wikipedia", "wikidata"):
                    continue
                if href not in seen:
                    seen.add(href)
                    urls.append(href)
                if len(urls) >= limit:
                    return urls
        return urls

    def search_openalex_maritime(self, vessel_name: str, year: str = "", limit: int = 2) -> list[RetrievedSource]:
        """$0 Tier 2 academic corroboration via OpenAlex free no-key JSON API."""
        if self.offline or not vessel_name:
            return []
        q = f"{vessel_name} shipwreck {year}".strip()
        params = urllib.parse.urlencode({"search": q, "per-page": str(limit)})
        url = f"https://api.openalex.org/works?{params}"
        env = self._http_get(url, expect_json=True, timeout_s=10, retries=1)
        if not env.get("ok") or not isinstance(env.get("data"), dict):
            return []
        out: list[RetrievedSource] = []
        for work in env["data"].get("results", [])[:limit]:
            title = str(work.get("title") or "").strip()
            doi = str(work.get("doi") or work.get("id") or "").strip()
            if not title or not doi:
                continue
            pub_year = work.get("publication_year")
            # Reconstruct abstract snippet if present
            inv = work.get("abstract_inverted_index") or {}
            passage = title
            if isinstance(inv, dict) and inv:
                words_pos = []
                for w, positions in inv.items():
                    for pos in positions:
                        words_pos.append((pos, w))
                words_pos.sort()
                passage = f"{title}. " + " ".join(w for _, w in words_pos[:120])
            elif pub_year:
                passage = f"{title} ({pub_year}, maritime/historical publication)."
            tier, stype, is_mirror = classify_source_tier(doi)
            out.append(RetrievedSource(
                url=doi,
                title=title[:180],
                source_tier=min(tier, 2),
                source_type="academic_institution",
                retrieved_at=env.get("retrieved_at", _utcnow_iso()),
                http_status=200,
                ok=True,
                passage=passage[:1200],
                is_circular_mirror=is_mirror,
                structured_facts={"publication_year": pub_year},
            ))
        return out

    def search_web_free(self, query: str, limit: int = 3) -> list[str]:
        """Deprecated DDG HTML scraper replaced by structured $0 APIs (OpenAlex/Wikisource/NOAA)."""
        return []

    def fetch_wikidata_entity(self, qid: str) -> RetrievedSource:
        """Fetch compact English labels, descriptions & claims via wbgetentities (10-20x smaller than Special:EntityData, extracts P31!)."""
        params = urllib.parse.urlencode({
            "action": "wbgetentities",
            "ids": qid,
            "languages": "en",
            "props": "labels|descriptions|claims",
            "format": "json",
        })
        url = f"https://www.wikidata.org/w/api.php?{params}"
        env = self._http_get(url, expect_json=True)
        entity_url = f"https://www.wikidata.org/wiki/{qid}"
        if not env.get("ok") or not isinstance(env.get("data"), dict):
            return RetrievedSource(
                url=entity_url,
                title=qid,
                source_tier=3,
                source_type="wikidata",
                retrieved_at=env.get("retrieved_at", _utcnow_iso()),
                http_status=env.get("status"),
                ok=False,
                error=env.get("error") or "wikidata_fetch_failed",
            )

        ent = env["data"].get("entities", {}).get(qid, {})
        label = ent.get("labels", {}).get("en", {}).get("value") or qid
        desc = ent.get("descriptions", {}).get("en", {}).get("value") or ""
        claims = ent.get("claims", {})
        facts: dict[str, Any] = {"wikidata_qid": qid, "label": label, "description": desc}

        # P31 instance of (enables deterministic rejection of humans Q5, bays Q39594, songs Q7366, disambigs Q4167410, ship classes Q559026)
        p31_ids: list[str] = []
        for item in claims.get("P31", []):
            dv = item.get("mainsnak", {}).get("datavalue", {}).get("value", {})
            if isinstance(dv, dict) and dv.get("id"):
                p31_ids.append(str(dv["id"]))
        if p31_ids:
            facts["instance_of"] = p31_ids[0]
            facts["instance_of_all"] = p31_ids

        def _parse_wd_time(t: Any) -> Optional[str]:
            if isinstance(t, str):
                m = re.match(r"^[+-]?(\d{4})-(\d{2})-(\d{2})", t)
                if m:
                    y, mo, da = m.group(1), m.group(2), m.group(3)
                    return y if mo == "00" else (f"{y}-{mo}" if da == "00" else f"{y}-{mo}-{da}")
            return None

        def _time_val(prop: str) -> Optional[str]:
            for item in claims.get(prop, []):
                dv = item.get("mainsnak", {}).get("datavalue", {}).get("value", {})
                val = _parse_wd_time(dv.get("time") if isinstance(dv, dict) else None)
                if val:
                    return val
            return None

        # P793 (significant event -> shipwreck/sinking/scuttling) with qualifier P585 holds exact sinking dates!
        loss_event_qids = {"Q906512", "Q21480300", "Q21188154", "Q20203299", "Q13406554"}
        for item in claims.get("P793", []):
            ev_id = item.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
            if ev_id in loss_event_qids:
                for q_item in item.get("qualifiers", {}).get("P585", []):
                    val = _parse_wd_time(q_item.get("datavalue", {}).get("value", {}).get("time"))
                    if val:
                        facts["sinking_date"] = val
                        break
            if facts.get("sinking_date"):
                break

        # P576 (dissolved/demolished/destroyed) is the standard Wikidata fallback for shipwrecks (Q852190)
        if not facts.get("sinking_date") and "Q852190" in p31_ids:
            p576_val = _time_val("P576")
            if p576_val:
                facts["sinking_date"] = p576_val

        # P575 is "time of discovery or invention" (NOT sinking date!); P585 is point_in_time; P571 is launch_date
        for prop, key in (("P585", "point_in_time"), ("P575", "discovery_date"), ("P571", "launch_date")):
            val = _time_val(prop)
            if val:
                facts[key] = val

        # P625 coordinate location
        for item in claims.get("P625", []):
            dv = item.get("mainsnak", {}).get("datavalue", {}).get("value", {})
            if isinstance(dv, dict) and "latitude" in dv and "longitude" in dv:
                facts["lat"] = float(dv["latitude"])
                facts["lon"] = float(dv["longitude"])
                break

        # P1120 number of deaths
        for item in claims.get("P1120", []):
            dv = item.get("mainsnak", {}).get("datavalue", {}).get("value", {})
            amt = dv.get("amount") if isinstance(dv, dict) else None
            if amt is not None:
                try:
                    facts["deaths"] = int(abs(float(str(amt).lstrip("+"))))
                    break
                except ValueError:
                    pass

        passage_parts = [f"{label}: {desc}" if desc else label]
        if facts.get("sinking_date") or facts.get("point_in_time"):
            passage_parts.append(f"Date: {facts.get('sinking_date') or facts.get('point_in_time')}")
        if "deaths" in facts:
            passage_parts.append(f"Deaths: {facts['deaths']}")
        if "lat" in facts and "lon" in facts:
            passage_parts.append(f"Coordinates: {facts['lat']:.4f}, {facts['lon']:.4f}")

        return RetrievedSource(
            url=entity_url,
            title=label,
            source_tier=3,
            source_type="wikidata",
            retrieved_at=env.get("retrieved_at", _utcnow_iso()),
            http_status=env.get("status", 200),
            ok=True,
            passage=" | ".join(passage_parts),
            structured_facts=facts,
        )

    def search_wikidata(self, query: str, limit: int = 3) -> list[str]:
        """Search Wikidata for matching QIDs."""
        params = urllib.parse.urlencode({
            "action": "wbsearchentities",
            "search": query,
            "language": "en",
            "limit": str(limit),
            "format": "json",
        })
        env = self._http_get(f"{WIKIDATA_API}?{params}", expect_json=True)
        if not env.get("ok") or not isinstance(env.get("data"), dict):
            return []
        return [h.get("id", "") for h in env["data"].get("search", []) if h.get("id")]

    def fetch_direct_url(self, url: str) -> RetrievedSource:
        """Verify and extract passage from an existing catalogue or archive URL."""
        tier, stype, is_mirror = classify_source_tier(url)
        if stype == "invalid":
            return RetrievedSource(
                url=str(url),
                title="Invalid URL",
                source_tier=4,
                source_type="invalid",
                retrieved_at=_utcnow_iso(),
                http_status=None,
                ok=False,
                error="invalid_url",
            )

        # If it's a Wikipedia URL, use the structured Wikipedia API directly for clean extraction
        parsed = urllib.parse.urlsplit(url)
        if "wikipedia.org" in parsed.netloc.lower() and "/wiki/" in parsed.path:
            title = urllib.parse.unquote(parsed.path.split("/wiki/", 1)[1]).replace("_", " ")
            return self.fetch_wikipedia_page(title)

        # If it's a Wikidata QID URL, use structured EntityData
        m_wd = re.search(r"wikidata\.org/(?:wiki|entity)/(Q\d+)", url, re.I)
        if m_wd:
            return self.fetch_wikidata_entity(m_wd.group(1).upper())

        env = self._http_get(url, expect_json=False, timeout_s=12, retries=1)
        if not env.get("ok"):
            return RetrievedSource(
                url=url,
                title=parsed.netloc,
                source_tier=tier,
                source_type=stype,
                retrieved_at=env.get("retrieved_at", _utcnow_iso()),
                http_status=env.get("status"),
                ok=False,
                is_circular_mirror=is_mirror,
                error=env.get("error") or "fetch_failed",
            )

        raw = str(env.get("data") or "")
        title_m = re.search(r"<title[^>]*>(.*?)</title>", raw, flags=re.I | re.S)
        title = html.unescape(re.sub(r"\s+", " ", title_m.group(1))).strip() if title_m else parsed.netloc
        passage = _strip_html(raw, max_chars=2400)
        return RetrievedSource(
            url=env.get("url") or url,
            title=title[:180],
            source_tier=tier,
            source_type=stype,
            retrieved_at=env.get("retrieved_at", _utcnow_iso()),
            http_status=env.get("status", 200),
            ok=bool(passage),
            passage=passage,
            is_circular_mirror=is_mirror,
        )

    def deduplicate_and_detect_circular(self, sources: list[RetrievedSource]) -> list[RetrievedSource]:
        """Mark exact URL duplicates and circular Wikipedia mirrors (>85% text overlap)."""
        seen_urls: dict[str, str] = {}
        wiki_passages: list[tuple[str, str]] = [
            (s.url, s.passage) for s in sources if s.ok and s.source_type == "wikipedia" and len(s.passage) > 120
        ]

        out: list[RetrievedSource] = []
        for s in sources:
            s.url = canonicalize_source_url(s.url)
            norm_url = s.url.rstrip("/").lower()
            if norm_url in seen_urls:
                continue
            seen_urls[norm_url] = s.url

            if s.ok and s.source_type != "wikipedia" and s.source_type != "wikidata" and len(s.passage) > 120:
                for w_url, w_text in wiki_passages:
                    if text_overlap_ratio(s.passage, w_text) >= 0.85:
                        s.is_circular_mirror = True
                        s.is_duplicate_of = w_url
                        break
            out.append(s)
        return out
