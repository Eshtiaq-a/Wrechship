#!/usr/bin/env python3
"""
Generate indexable SEO pages for notable wrecks and refresh sitemap.xml.

Usage:
  python3 scripts/generate_wreck_pages.py
  python3 scripts/generate_wreck_pages.py --limit 200
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import unicodedata
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IO_JS = ROOT / "scripts" / "incidents_io.mjs"
ALIAS_FILE = ROOT / "data" / "seo_aliases.json"
COLLECTIONS_FILE = ROOT / "data" / "seo_collections.json"
NETLIFY_TOML = ROOT / "netlify.toml"
WRECK_DIR = ROOT / "wreck"
WRECKS_INDEX = ROOT / "wrecks" / "index.html"
EXPLORE_DIR = ROOT / "explore"
SITEMAP = ROOT / "sitemap.xml"
SITE = "https://www.wreckship.me"
TODAY = date.today().isoformat()
ALIAS_REDIRECT_BEGIN = "# BEGIN SEO_ALIAS_REDIRECTS (generated — do not edit by hand)"
ALIAS_REDIRECT_END = "# END SEO_ALIAS_REDIRECTS"

PREFIX_RE = re.compile(
    r"^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|hmnas|rfa|ins|pns|ijn|sms|ssv|sv|rv)\s+",
    re.I,
)
FAMOUS = re.compile(
    r"titanic|lusitania|wilhelm\s*gustloff|empress\s*of\s*ireland|edmund\s*fitzgerald|"
    r"thistlegorm|costa\s*concordia|estonia|kursk|bismarck|hood|arizona|yamato|"
    r"britannic|carpathia|dona\s*paz|doña\s*paz|lancastria|cap\s*arcona|goya|"
    r"general\s*von\s*steuben|mary\s*rose|vasa|andrea\s*doria|ocean\s*osprey|"
    r"exxon\s*valdez|deepwater|halifax\s*explosion|dong\s*fang",
    re.I,
)


def load_incidents() -> list[dict]:
    result = subprocess.run(
        ["node", str(IO_JS), "load"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr or "failed to load incidents")
    return json.loads(result.stdout)


def deaths_num(val) -> int:
    if isinstance(val, (int, float)):
        return int(val)
    m = re.search(r"\d+", str(val or ""))
    return int(m.group(0)) if m else 0


def ascii_fold(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(ch)
    )


def normalize_name(name: str) -> str:
    n = ascii_fold(PREFIX_RE.sub("", (name or "").strip().lower()))
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"\s+", " ", n).strip()
    return n


def slugify(name: str) -> str:
    n = ascii_fold(PREFIX_RE.sub("", (name or "").strip().lower()))
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"[\s_]+", "-", n).strip("-")
    n = re.sub(r"-{2,}", "-", n)
    return n[:80] or "wreck"


def load_alias_config() -> dict:
    if not ALIAS_FILE.exists():
        return {"groups": []}
    return json.loads(ALIAS_FILE.read_text(encoding="utf-8"))


def build_alias_indexes(cfg: dict) -> tuple[dict[str, dict], dict[str, str]]:
    """Map normalize_name → group, and redirect_slug → canonical_slug."""
    by_name: dict[str, dict] = {}
    redirect_to: dict[str, str] = {}
    for group in cfg.get("groups") or []:
        canonical = str(group.get("canonical_slug") or "").strip()
        if not canonical:
            continue
        for raw in group.get("match_names") or []:
            key = normalize_name(str(raw))
            if key:
                by_name[key] = group
        for slug in group.get("redirect_slugs") or []:
            s = str(slug).strip()
            if s and s != canonical:
                redirect_to[s] = canonical
                # Also map percent-encoded unicode forms via ascii fold of slug path
                folded = slugify(s.replace("-", " "))
                if folded and folded != canonical:
                    redirect_to[folded] = canonical
    return by_name, redirect_to


def score(rec: dict) -> float:
    s = 0.0
    s += min(deaths_num(rec.get("deaths")), 8000) / 10.0
    desc = str(rec.get("desc") or "")
    if len(desc) > 120:
        s += 40
    elif len(desc) > 40:
        s += 20
    src = rec.get("src") or []
    if isinstance(src, list) and src:
        s += 35 + min(len(src), 3) * 5
        if any("wikipedia.org" in str(u) for u in src):
            s += 25
    if rec.get("precision") == "exact":
        s += 12
    if FAMOUS.search(str(rec.get("name") or "")):
        s += 220
    name = str(rec.get("name") or "")
    if name and name.lower() not in {"unknown", "n/a"}:
        s += 8
    return s


def is_seo_eligible(rec: dict) -> bool:
    """Keep indexable pages on named, sourced, substantive incidents only."""
    name = str(rec.get("name") or "").strip()
    if not name or name.lower() in {"unknown", "n/a", "ship"}:
        return False
    if re.match(r"^unnamed\b", name, re.I):
        return False
    if re.match(r"^(two|three|four|several)\s+unknown\b", name, re.I):
        return False
    desc = str(rec.get("desc") or "").strip()
    if len(desc) < 40:
        return False
    src = rec.get("src") if isinstance(rec.get("src"), list) else []
    has_wiki = any("wikipedia.org" in str(u) for u in src)
    # Allow famous names even if the winning row is light; otherwise require a source.
    if not src and not FAMOUS.search(name):
        return False
    if not has_wiki and deaths_num(rec.get("deaths")) < 20 and not FAMOUS.search(name):
        return False
    return True


def pick_top(
    records: list[dict],
    limit: int,
    alias_by_name: dict[str, dict] | None = None,
) -> list[dict]:
    alias_by_name = alias_by_name or {}
    best: dict[str, dict] = {}
    alias_names: dict[str, set[str]] = {}
    for rec in records:
        name = str(rec.get("name") or "").strip()
        if not name or name.lower() in {"unknown", "n/a", "ship"}:
            continue
        try:
            lat = float(rec["lat"])
            lon = float(rec["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        if not is_seo_eligible(rec):
            continue
        nkey = normalize_name(name)
        if not nkey:
            continue
        group = alias_by_name.get(nkey)
        key = f"alias:{group['id']}" if group else nkey
        cand = dict(rec)
        cand["_score"] = score(cand)
        if group:
            cand["_alias_group"] = group
            if group.get("preferred_name"):
                # Prefer the human-facing canonical name when this row wins.
                cand["_preferred_name"] = str(group["preferred_name"])
            alias_names.setdefault(key, set()).add(name)
            if group.get("preferred_name"):
                alias_names[key].add(str(group["preferred_name"]))
        prev = best.get(key)
        if not prev or cand["_score"] > prev["_score"]:
            # Preserve accumulated alias names across replacements.
            if prev and prev.get("_alias_names"):
                cand["_alias_names"] = set(prev["_alias_names"])
            best[key] = cand
        if key in alias_names:
            best[key].setdefault("_alias_names", set()).update(alias_names[key])
            best[key]["_alias_names"].add(name)
    ranked = sorted(best.values(), key=lambda r: r["_score"], reverse=True)
    return ranked[:limit]


def fmt_deaths(val) -> str:
    if val is None or val == "" or str(val).lower() == "unknown":
        return "Unknown"
    if isinstance(val, (int, float)):
        n = int(val)
        return "None reported" if n <= 0 else f"{n:,}"
    return str(val)


def cls_label(cls: str) -> str:
    return {
        "military": "Military",
        "ferry": "Passenger / Ferry",
        "passenger_ferry": "Passenger / Ferry",
        "submarine": "Submarine",
        "submersible": "Submersible",
        "cargo": "Cargo / Merchant",
        "cargo_merchant": "Cargo / Merchant",
        "enviro": "Environmental",
        "environmental": "Environmental",
    }.get((cls or "").lower(), "Maritime incident")


def normalize_cls(cls: str) -> str:
    c = (cls or "").lower()
    return {
        "passenger_ferry": "ferry",
        "cargo_merchant": "cargo",
        "enviro": "environmental",
    }.get(c, c)


def event_year(rec: dict) -> int | None:
    raw = str(rec.get("date") or "")
    m = re.search(r"(18|19|20)\d{2}", raw)
    return int(m.group(0)) if m else None


def sea_tokens(sea: str) -> set[str]:
    stop = {
        "the", "of", "off", "near", "and", "in", "on", "to", "a", "an", "from",
        "coast", "island", "islands", "river", "bay", "strait", "sea", "ocean",
        "waters", "international", "unknown",
    }
    parts = re.split(r"[^a-z0-9]+", ascii_fold(sea or "").lower())
    return {p for p in parts if len(p) > 2 and p not in stop}


def casualty_note(val) -> tuple[str, str]:
    """Return (display, certainty label). Never invent values."""
    if val is None or val == "" or str(val).lower() in {"unknown", "n/a", "-"}:
        return "Unknown", "unknown"
    if isinstance(val, (int, float)):
        n = int(val)
        if n <= 0:
            return "None reported", "reported"
        return f"{n:,}", "estimate"
    s = str(val).strip()
    if re.search(r"[–—\-]|to|\+", s) or re.search(r"\best\b", s, re.I):
        return s, "estimate/range"
    if re.fullmatch(r"\d[\d,]*", s):
        return s, "estimate"
    return s, "as recorded"


def related_incidents(
    rec: dict,
    slug: str,
    pool: list[tuple[str, dict]],
    limit: int = 5,
) -> list[tuple[str, dict, str]]:
    """Deterministic related links: category, shared waters tokens, nearby year."""
    self_cls = normalize_cls(str(rec.get("cls") or ""))
    self_year = event_year(rec)
    self_sea = sea_tokens(str(rec.get("sea") or ""))
    self_name = normalize_name(str(rec.get("_preferred_name") or rec.get("name") or ""))
    scored: list[tuple[float, str, dict, str]] = []

    for other_slug, other in pool:
        if other_slug == slug:
            continue
        other_name = normalize_name(str(other.get("_preferred_name") or other.get("name") or ""))
        if other_name and other_name == self_name:
            continue
        reasons: list[str] = []
        pts = 0.0
        other_cls = normalize_cls(str(other.get("cls") or ""))
        if self_cls and other_cls and self_cls == other_cls:
            pts += 3
            reasons.append("same category")
        shared = self_sea & sea_tokens(str(other.get("sea") or ""))
        if shared:
            pts += min(4.0, 1.5 * len(shared))
            reasons.append("related waters")
        oy = event_year(other)
        if self_year is not None and oy is not None:
            delta = abs(self_year - oy)
            if delta == 0:
                pts += 3
                reasons.append("same year")
            elif delta <= 5:
                pts += 2
                reasons.append("same period")
            elif delta <= 15:
                pts += 1
                reasons.append("nearby period")
        # Prefer better-documented neighbors when scores tie.
        pts += min(2.0, score(other) / 400.0)
        if pts < 3 or not reasons:
            continue
        # Cap explanation to the strongest two reasons for clarity.
        reason = "; ".join(reasons[:2])
        scored.append((pts, other_slug, other, reason))

    scored.sort(
        key=lambda row: (
            -row[0],
            abs((event_year(row[2]) or 0) - (self_year or 0)),
            str(row[2].get("name") or "").lower(),
        )
    )
    out: list[tuple[str, dict, str]] = []
    seen_names: set[str] = set()
    for _, other_slug, other, reason in scored:
        key = normalize_name(str(other.get("_preferred_name") or other.get("name") or ""))
        if key in seen_names:
            continue
        seen_names.add(key)
        out.append((other_slug, other, reason))
        if len(out) >= limit:
            break
    return out


def page_html(
    rec: dict,
    slug: str,
    related: list[tuple[str, dict, str]] | None = None,
) -> str:
    name = str(rec.get("_preferred_name") or rec["name"])
    event_date = str(rec.get("date") or "Unknown")
    sea = str(rec.get("sea") or "international waters")
    desc = str(rec.get("desc") or "").strip()
    deaths_display, deaths_certainty = casualty_note(rec.get("deaths"))
    cls = cls_label(str(rec.get("cls") or ""))
    precision = str(rec.get("precision") or "approx")
    precision_label = (
        "exact (catalogue)"
        if precision == "exact"
        else "approximate (catalogue)"
    )
    lat = float(rec["lat"])
    lon = float(rec["lon"])
    # Keep published coordinate display at a safe archival precision.
    lat_disp = f"{lat:.4f}"
    lon_disp = f"{lon:.4f}"
    src = rec.get("src") if isinstance(rec.get("src"), list) else []
    src = [str(s) for s in src if s]
    related = related or []

    aliases = sorted(
        {
            str(a).strip()
            for a in (rec.get("_alias_names") or [])
            if str(a).strip() and str(a).strip().casefold() != name.strip().casefold()
        },
        key=lambda s: s.lower(),
    )
    aliases_html = ""
    if aliases:
        aliases_html = (
            "<p><strong>Also known as:</strong> "
            + ", ".join(escape(a) for a in aliases)
            + "</p>"
        )

    title = f"{name} Shipwreck — Date, Location & Casualties | Wreckship"
    description = (
        f"{name} maritime incident ({event_date}). Location: {sea}. "
        f"Casualties: {deaths_display}. Explore this wreck on the Wreckship 3D map."
    )
    if len(description) > 160:
        description = description[:157] + "..."
    canonical = f"{SITE}/wreck/{slug}/"
    map_link = f"/?wreck={escape(slug)}"
    iso_date = event_date if re.match(r"^\d{4}-\d{2}-\d{2}$", event_date) else None
    date_published = iso_date or (str(event_year(rec)) if event_year(rec) else None)

    sources_html = ""
    if src:
        items = "".join(
            f'<li><a href="{escape(u)}" rel="noopener noreferrer" target="_blank">{escape(u)}</a></li>'
            for u in src[:6]
        )
        sources_html = (
            "<h2>Source provenance</h2>\n"
            "      <p>Links below are the catalogue citations for this entry. "
            "Figures may disagree across sources; Wreckship does not invent missing values.</p>\n"
            f"      <ul>{items}</ul>"
        )
    else:
        sources_html = (
            "<h2>Source provenance</h2>\n"
            "      <p>No public source links are attached to this catalogue entry yet.</p>"
        )

    related_html = ""
    if related:
        items = "".join(
            "<li><a href=\"/wreck/{slug}/\">{name}</a>"
            " <span class=\"related-reason\">— {reason}</span></li>".format(
                slug=escape(rslug),
                name=escape(str(rrec.get("_preferred_name") or rrec.get("name") or "Incident")),
                reason=escape(reason),
            )
            for rslug, rrec, reason in related
        )
        related_html = f"""<h2>Related incidents</h2>
      <p>Selected from neighbouring Wreckship records using category, waters, and period — not keyword stuffing.</p>
      <ul class="related-list">
        {items}
      </ul>"""

    same_as = ""
    wiki = next((u for u in src if "wikipedia.org/wiki/" in u), None)
    if wiki:
        same_as = f',\n        "sameAs": ["{escape(wiki)}"]'

    date_published_json = f',\n    "datePublished": "{escape(date_published)}"' if date_published else ""

    json_ld = f"""  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "Article",
    "headline": "{escape(name)} shipwreck",
    "description": "{escape(description)}"{date_published_json},
    "author": {{
      "@type": "Organization",
      "name": "Wreckship"
    }},
    "mainEntity": {{
      "@type": "Ship",
      "name": "{escape(name)}",
      "description": "{escape(desc[:300])}"{same_as}
    }},
    "about": {{
      "@type": "Place",
      "name": "{escape(sea)}",
      "geo": {{
        "@type": "GeoCoordinates",
        "latitude": {lat_disp},
        "longitude": {lon_disp}
      }}
    }}
  }}
  </script>
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    "itemListElement": [
      {{
        "@type": "ListItem",
        "position": 1,
        "name": "Home",
        "item": "{SITE}/"
      }},
      {{
        "@type": "ListItem",
        "position": 2,
        "name": "Notable wrecks",
        "item": "{SITE}/wrecks/"
      }},
      {{
        "@type": "ListItem",
        "position": 3,
        "name": "{escape(name)}",
        "item": "{canonical}"
      }}
    ]
  }}
  </script>"""

    what_happened = desc if desc else "No narrative summary is attached to this catalogue entry yet."

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(description)}">
  <link rel="canonical" href="{canonical}">
  <meta name="robots" content="index,follow,max-image-preview:large">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="Wreckship">
  <meta property="og:locale" content="en_US">
  <meta property="og:url" content="{canonical}">
  <meta property="og:title" content="{escape(title)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:image" content="{SITE}/assets/social/wrecks/{slug}.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{escape(name)} — Wreckship historical shipwreck record">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{escape(title)}">
  <meta name="twitter:description" content="{escape(description)}">
  <meta name="twitter:image" content="{SITE}/assets/social/wrecks/{slug}.png">
  <link rel="icon" type="image/png" href="/favicon.png">
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    (function() {{
      var defaultConsent = {{
        'analytics_storage': 'denied',
        'ad_storage': 'denied',
        'ad_user_data': 'denied',
        'ad_personalization': 'denied',
        'wait_for_update': 500
      }};
      try {{
        var stored = localStorage.getItem('wreckship_cookie_consent');
        if (stored) {{
          var parsed = JSON.parse(stored);
          if (parsed && typeof parsed === 'object') defaultConsent = parsed;
        }}
      }} catch (e) {{}}
      gtag('consent', 'default', defaultConsent);
    }})();
  </script>
  <meta http-equiv="Content-Security-Policy"
    content="default-src 'self'; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://www.googletagmanager.com https://www.google-analytics.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data: blob: https://threejs.org https://upload.wikimedia.org https://*.wikimedia.org https://www.google-analytics.com https://www.googletagmanager.com; connect-src 'self' https://en.wikipedia.org https://cdnjs.cloudflare.com https://threejs.org https://www.google-analytics.com https://analytics.google.com https://www.googletagmanager.com; frame-src 'self' https://www.googletagmanager.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests">
  <meta http-equiv="X-Content-Type-Options" content="nosniff">
  <meta http-equiv="X-Frame-Options" content="DENY">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;600;700;800&family=Source+Sans+3:ital,wght@0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/pages.css">
  <script defer src="/cookie-consent.js"></script>
  <script defer src="/analytics.js"></script>
{json_ld}
</head>
<body data-page-type="record" data-record-slug="{escape(slug)}" data-record-category="{escape(normalize_cls(str(rec.get('cls') or '')))}">
  <a href="#main-content" class="skip-link">Skip to main content</a>
  <header class="site-header">
    <div class="brand-group">
      <a href="/" class="brand" aria-label="Wreckship Home">
        <span class="dot"></span>
        <span class="brand-title">WRECKSHIP</span>
      </a>
      <span class="brand-tagline">| Wreck record</span>
    </div>
    <nav aria-label="Main Navigation">
      <ul class="site-nav">
        <li><a href="/">Map</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/explore/">Explore</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/attribution/">Attribution</a></li>
        <li><a href="/contact/">Contact</a></li>
      </ul>
    </nav>
  </header>

  <main id="main-content" class="page-container">
    <article class="content-card">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <ol>
          <li><a href="/">Home</a></li>
          <li><a href="/wrecks/">Notable wrecks</a></li>
          <li aria-current="page">{escape(name)}</li>
        </ol>
      </nav>
      <h1>{escape(name)}</h1>
      <div class="subtitle">{escape(cls)} · {escape(event_date)}</div>
      {aliases_html}

      <h2>What happened</h2>
      <p>{escape(what_happened)}</p>

      <h2>Key facts</h2>
      <table class="facts-table">
        <tbody>
          <tr><th scope="row">Date</th><td>{escape(event_date)}</td></tr>
          <tr><th scope="row">Category</th><td>{escape(cls)}</td></tr>
          <tr><th scope="row">Casualties</th><td>{escape(deaths_display)} <span class="certainty">({escape(deaths_certainty)})</span></td></tr>
          <tr><th scope="row">Coordinate precision</th><td>{escape(precision_label)}</td></tr>
        </tbody>
      </table>

      <h2>Location &amp; context</h2>
      <p><strong>Waters:</strong> {escape(sea)}</p>
      <p><strong>Catalogue coordinates:</strong> {escape(lat_disp)}, {escape(lon_disp)} — educational placement only; not for navigation or dive planning.</p>

      <p class="record-actions">
        <a class="consent-btn consent-btn-primary" id="mapOpenFromRecord" href="{map_link}">Explore on the 3D map</a>
        <button type="button" class="consent-btn consent-btn-secondary" id="shareRecordBtn" data-share-title="{escape(name)}" data-share-url="{canonical}">Share this record</button>
      </p>

      {sources_html}

      {related_html}

      <p style="margin-top:24px;color:var(--text-dim);font-size:0.95rem;">
        Wreckship is for educational and historical exploration only. Coordinates and casualty figures may be incomplete or disputed and must not be used for navigation or diving safety.
      </p>
      <div class="last-updated">Template rendered: {TODAY} (does not imply the historical record changed)</div>
    </article>
  </main>

  <footer class="site-footer">
    <nav aria-label="Footer Navigation">
      <ul class="footer-nav">
        <li><a href="/">Home</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/explore/">Explore</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/attribution/">Attribution</a></li>
        <li><a href="/privacy/">Privacy Policy</a></li>
        <li><a href="/cookies/">Cookie Policy</a></li>
      </ul>
    </nav>
    <div class="footer-copy">&copy; {date.today().year} Wreckship. All rights reserved.</div>
  </footer>
  <script>
    (function () {{
      if (window.WreckshipAnalytics && typeof window.WreckshipAnalytics.track === 'function') {{
        window.WreckshipAnalytics.track('record_view', {{
          record_slug: document.body.getAttribute('data-record-slug') || '',
          category: document.body.getAttribute('data-record-category') || '',
          template_version: 'record-v2'
        }});
      }}
      var mapBtn = document.getElementById('mapOpenFromRecord');
      if (mapBtn) {{
        mapBtn.addEventListener('click', function () {{
          if (window.WreckshipAnalytics) {{
            window.WreckshipAnalytics.track('map_open_from_record', {{
              record_slug: document.body.getAttribute('data-record-slug') || '',
              category: document.body.getAttribute('data-record-category') || ''
            }});
          }}
        }});
      }}
      var shareBtn = document.getElementById('shareRecordBtn');
      if (shareBtn) {{
        shareBtn.addEventListener('click', async function () {{
          var title = shareBtn.getAttribute('data-share-title') || document.title;
          var url = shareBtn.getAttribute('data-share-url') || window.location.href;
          if (window.WreckshipAnalytics) {{
            window.WreckshipAnalytics.track('share_initiated', {{
              record_slug: document.body.getAttribute('data-record-slug') || '',
              method: (navigator.share ? 'native' : 'copy')
            }});
          }}
          try {{
            if (navigator.share) {{
              await navigator.share({{ title: title, url: url }});
            }} else if (navigator.clipboard && navigator.clipboard.writeText) {{
              await navigator.clipboard.writeText(url);
              shareBtn.textContent = 'Link copied';
              setTimeout(function () {{ shareBtn.textContent = 'Share this record'; }}, 1600);
            }}
          }} catch (err) {{ /* user cancelled or clipboard blocked */ }}
        }});
      }}
    }})();
  </script>
</body>
</html>
"""


def redirect_page_html(canonical_slug: str, display_name: str) -> str:
    target = f"/wreck/{canonical_slug}/"
    abs_canon = f"{SITE}{target}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Redirecting to {escape(display_name)} | Wreckship</title>
  <link rel="canonical" href="{abs_canon}">
  <meta name="robots" content="noindex,follow">
  <meta http-equiv="refresh" content="0;url={escape(target)}">
  <script>location.replace({json.dumps(target)});</script>
</head>
<body>
  <p>This record is filed under <a href="{escape(target)}">{escape(display_name)}</a>.</p>
</body>
</html>
"""


def write_netlify_alias_redirects(redirect_map: dict[str, str]) -> None:
    """Replace the generated alias redirect block inside netlify.toml."""
    block_lines = [ALIAS_REDIRECT_BEGIN]
    for src, dest in sorted(redirect_map.items()):
        if src == dest:
            continue
        block_lines.append("[[redirects]]")
        block_lines.append(f'  from = "/wreck/{src}"')
        block_lines.append(f'  to = "/wreck/{dest}/"')
        block_lines.append("  status = 301")
        block_lines.append("")
        block_lines.append("[[redirects]]")
        block_lines.append(f'  from = "/wreck/{src}/"')
        block_lines.append(f'  to = "/wreck/{dest}/"')
        block_lines.append("  status = 301")
        block_lines.append("")
        # Percent-encoded form for Unicode path segments (e.g. doña-paz)
        from urllib.parse import quote

        enc = quote(src, safe="-")
        if enc != src:
            block_lines.append("[[redirects]]")
            block_lines.append(f'  from = "/wreck/{enc}"')
            block_lines.append(f'  to = "/wreck/{dest}/"')
            block_lines.append("  status = 301")
            block_lines.append("")
            block_lines.append("[[redirects]]")
            block_lines.append(f'  from = "/wreck/{enc}/"')
            block_lines.append(f'  to = "/wreck/{dest}/"')
            block_lines.append("  status = 301")
            block_lines.append("")
    block_lines.append(ALIAS_REDIRECT_END)
    block = "\n".join(block_lines) + "\n"

    text = NETLIFY_TOML.read_text(encoding="utf-8") if NETLIFY_TOML.exists() else ""
    if ALIAS_REDIRECT_BEGIN in text and ALIAS_REDIRECT_END in text:
        pre = text.split(ALIAS_REDIRECT_BEGIN, 1)[0].rstrip() + "\n\n"
        post = text.split(ALIAS_REDIRECT_END, 1)[1].lstrip("\n")
        NETLIFY_TOML.write_text(pre + block + post, encoding="utf-8")
    else:
        NETLIFY_TOML.write_text(text.rstrip() + "\n\n" + block, encoding="utf-8")


def index_html(pages: list[tuple[str, dict]]) -> str:
    items = "\n".join(
        f'        <li><a href="/wreck/{slug}/">{escape(rec["name"])}</a> '
        f'<span style="color:var(--text-dim)">— {escape(str(rec.get("date") or "Unknown"))}</span></li>'
        for slug, rec in pages
    )
    title = "Notable Shipwrecks Directory | Wreckship"
    description = (
        "Browse notable shipwrecks and major maritime incidents with dates, locations, "
        "casualties, and links to the Wreckship 3D map."
    )
    canonical = f"{SITE}/wrecks/"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <meta name="description" content="{description}">
  <link rel="canonical" href="{canonical}">
  <meta name="robots" content="index,follow,max-image-preview:large">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Wreckship">
  <meta property="og:locale" content="en_US">
  <meta property="og:url" content="{canonical}">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{description}">
  <meta property="og:image" content="{SITE}/assets/social/og-wrecks.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="Wreckship notable shipwrecks directory">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title}">
  <meta name="twitter:description" content="{description}">
  <meta name="twitter:image" content="{SITE}/assets/social/og-wrecks.png">
  <link rel="icon" type="image/png" href="/favicon.png">
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    (function() {{
      var defaultConsent = {{
        'analytics_storage': 'denied',
        'ad_storage': 'denied',
        'ad_user_data': 'denied',
        'ad_personalization': 'denied',
        'wait_for_update': 500
      }};
      try {{
        var stored = localStorage.getItem('wreckship_cookie_consent');
        if (stored) {{
          var parsed = JSON.parse(stored);
          if (parsed && typeof parsed === 'object') defaultConsent = parsed;
        }}
      }} catch (e) {{}}
      gtag('consent', 'default', defaultConsent);
    }})();
  </script>
  <meta http-equiv="Content-Security-Policy"
    content="default-src 'self'; script-src 'self' 'unsafe-inline' https://www.googletagmanager.com https://www.google-analytics.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data: blob: https://www.google-analytics.com https://www.googletagmanager.com; connect-src 'self' https://www.google-analytics.com https://analytics.google.com https://www.googletagmanager.com; frame-src 'self' https://www.googletagmanager.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests">
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;600;700;800&family=Source+Sans+3:ital,wght@0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/pages.css">
  <script defer src="/cookie-consent.js"></script>
  <script defer src="/analytics.js"></script>
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    "itemListElement": [
      {{"@type": "ListItem", "position": 1, "name": "Home", "item": "{SITE}/"}},
      {{"@type": "ListItem", "position": 2, "name": "Notable wrecks", "item": "{canonical}"}}
    ]
  }}
  </script>
</head>
<body data-page-type="directory">
  <a href="#main-content" class="skip-link">Skip to main content</a>
  <header class="site-header">
    <div class="brand-group">
      <a href="/" class="brand" aria-label="Wreckship Home">
        <span class="dot"></span>
        <span class="brand-title">WRECKSHIP</span>
      </a>
      <span class="brand-tagline">| Notable wrecks</span>
    </div>
    <nav aria-label="Main Navigation">
      <ul class="site-nav">
        <li><a href="/">Map</a></li>
        <li><a href="/wrecks/" class="active" aria-current="page">Wrecks</a></li>
        <li><a href="/explore/">Explore</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/attribution/">Attribution</a></li>
        <li><a href="/contact/">Contact</a></li>
      </ul>
    </nav>
  </header>
  <main id="main-content" class="page-container">
    <article class="content-card">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <ol>
          <li><a href="/">Home</a></li>
          <li aria-current="page">Notable wrecks</li>
        </ol>
      </nav>
      <h1>Notable shipwrecks</h1>
      <div class="subtitle">{len(pages)} curated records with dedicated SEO pages</div>
      <p>These pages highlight major maritime disasters from the Wreckship catalogue. Open any record for facts and sources, or jump into the interactive 3D map.</p>
      <p class="explore-callout">Prefer themes? Browse <a href="/explore/">Explore collections</a> by category, wartime period, or on-this-day matches.</p>
      <ol>
{items}
      </ol>
      <div class="last-updated">Directory regenerated: {TODAY}</div>
    </article>
  </main>
  <footer class="site-footer">
    <nav aria-label="Footer Navigation">
      <ul class="footer-nav">
        <li><a href="/">Home</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/explore/">Explore</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/privacy/">Privacy Policy</a></li>
      </ul>
    </nav>
    <div class="footer-copy">&copy; {date.today().year} Wreckship. All rights reserved.</div>
  </footer>
  <script>
    document.addEventListener('click', function (ev) {{
      var a = ev.target && ev.target.closest ? ev.target.closest('a[href^="/wreck/"]') : null;
      if (!a || !window.WreckshipAnalytics) return;
      var href = a.getAttribute('href') || '';
      var m = href.match(/^\\/wreck\\/([^\\/]+)\\/?/);
      window.WreckshipAnalytics.track('directory_to_record_click', {{
        record_slug: m ? m[1] : '',
        referral_class: 'wrecks_directory'
      }});
    }});
  </script>
</body>
</html>
"""


def write_sitemap(slugs: list[str], collection_slugs: list[str] | None = None) -> None:
    static = [
        ("/", 1.0, "weekly"),
        ("/wrecks/", 0.9, "weekly"),
        ("/explore/", 0.85, "weekly"),
        ("/about/", 0.7, "monthly"),
        ("/attribution/", 0.5, "monthly"),
        ("/contact/", 0.4, "yearly"),
        ("/privacy/", 0.3, "yearly"),
        ("/cookies/", 0.3, "yearly"),
    ]
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for path, priority, freq in static:
        lines.append("  <url>")
        lines.append(f"    <loc>{SITE}{path}</loc>")
        lines.append(f"    <lastmod>{TODAY}</lastmod>")
        lines.append(f"    <changefreq>{freq}</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        lines.append("  </url>")
    for cslug in collection_slugs or []:
        lines.append("  <url>")
        lines.append(f"    <loc>{SITE}/explore/{cslug}/</loc>")
        lines.append(f"    <lastmod>{TODAY}</lastmod>")
        lines.append("    <changefreq>weekly</changefreq>")
        lines.append("    <priority>0.82</priority>")
        lines.append("  </url>")
    for slug in slugs:
        lines.append("  <url>")
        lines.append(f"    <loc>{SITE}/wreck/{slug}/</loc>")
        lines.append(f"    <lastmod>{TODAY}</lastmod>")
        lines.append("    <changefreq>monthly</changefreq>")
        lines.append("    <priority>0.8</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    lines.append("")
    SITEMAP.write_text("\n".join(lines), encoding="utf-8")


def load_collections_config() -> dict:
    if not COLLECTIONS_FILE.exists():
        return {"collections": []}
    return json.loads(COLLECTIONS_FILE.read_text(encoding="utf-8"))


def record_month_day(rec: dict) -> tuple[int, int] | None:
    raw = str(rec.get("date") or "").strip()
    iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", raw)
    if iso:
        return int(iso.group(2)), int(iso.group(3))
    # e.g. 7 April 1945 / April 7, 1945
    m = re.search(
        r"(\d{1,2})\s+(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{4})",
        raw,
        re.I,
    )
    months = {
        "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
        "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    }
    if m:
        return months[m.group(2).lower()], int(m.group(1))
    m2 = re.search(
        r"(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2}),?\s+(\d{4})",
        raw,
        re.I,
    )
    if m2:
        return months[m2.group(1).lower()], int(m2.group(2))
    return None


def collection_matches(spec: dict, slug: str, rec: dict, today: date) -> bool:
    ctype = spec.get("type")
    if ctype == "on_this_day":
        md = record_month_day(rec)
        return bool(md and md[0] == today.month and md[1] == today.day)

    classes = [normalize_cls(c) for c in (spec.get("match_cls") or [])]
    if classes:
        if normalize_cls(str(rec.get("cls") or "")) not in classes:
            return False

    y = event_year(rec)
    y_from = spec.get("year_from")
    y_to = spec.get("year_to")
    if y_from is not None or y_to is not None:
        if y is None:
            return False
        if y_from is not None and y < int(y_from):
            return False
        if y_to is not None and y > int(y_to):
            return False
    return True


def collection_page_html(spec: dict, members: list[tuple[str, dict]]) -> str:
    slug = spec["slug"]
    title = f"{spec['title']} | Wreckship"
    description = str(spec.get("description") or "")[:160]
    canonical = f"{SITE}/explore/{slug}/"
    h1 = escape(str(spec.get("h1") or spec["title"]))
    intro = escape(str(spec.get("intro") or ""))
    items = "\n".join(
        "        <li><a href=\"/wreck/{s}/\">{n}</a> "
        "<span style=\"color:var(--text-dim)\">— {d} · {c}</span></li>".format(
            s=escape(s),
            n=escape(str(r.get("_preferred_name") or r.get("name"))),
            d=escape(str(r.get("date") or "Unknown")),
            c=escape(cls_label(str(r.get("cls") or ""))),
        )
        for s, r in members
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(description)}">
  <link rel="canonical" href="{canonical}">
  <meta name="robots" content="index,follow,max-image-preview:large">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Wreckship">
  <meta property="og:locale" content="en_US">
  <meta property="og:url" content="{canonical}">
  <meta property="og:title" content="{escape(title)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:image" content="{SITE}/assets/social/og-explore.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="Wreckship explore maritime history collections">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{escape(title)}">
  <meta name="twitter:description" content="{escape(description)}">
  <meta name="twitter:image" content="{SITE}/assets/social/og-explore.png">
  <link rel="icon" type="image/png" href="/favicon.png">
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    (function() {{
      var defaultConsent = {{
        'analytics_storage': 'denied', 'ad_storage': 'denied',
        'ad_user_data': 'denied', 'ad_personalization': 'denied', 'wait_for_update': 500
      }};
      try {{
        var stored = localStorage.getItem('wreckship_cookie_consent');
        if (stored) {{
          var parsed = JSON.parse(stored);
          if (parsed && typeof parsed === 'object') defaultConsent = parsed;
        }}
      }} catch (e) {{}}
      gtag('consent', 'default', defaultConsent);
    }})();
  </script>
  <meta http-equiv="Content-Security-Policy"
    content="default-src 'self'; script-src 'self' 'unsafe-inline' https://www.googletagmanager.com https://www.google-analytics.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data: blob: https://www.google-analytics.com https://www.googletagmanager.com; connect-src 'self' https://www.google-analytics.com https://analytics.google.com https://www.googletagmanager.com; frame-src 'self' https://www.googletagmanager.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests">
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;600;700;800&family=Source+Sans+3:ital,wght@0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/pages.css">
  <script defer src="/cookie-consent.js"></script>
  <script defer src="/analytics.js"></script>
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    "itemListElement": [
      {{"@type": "ListItem", "position": 1, "name": "Home", "item": "{SITE}/"}},
      {{"@type": "ListItem", "position": 2, "name": "Explore", "item": "{SITE}/explore/"}},
      {{"@type": "ListItem", "position": 3, "name": "{escape(str(spec.get('h1') or spec['title']))}", "item": "{canonical}"}}
    ]
  }}
  </script>
</head>
<body data-page-type="collection" data-collection-slug="{escape(slug)}">
  <a href="#main-content" class="skip-link">Skip to main content</a>
  <header class="site-header">
    <div class="brand-group">
      <a href="/" class="brand" aria-label="Wreckship Home"><span class="dot"></span><span class="brand-title">WRECKSHIP</span></a>
      <span class="brand-tagline">| Explore</span>
    </div>
    <nav aria-label="Main Navigation">
      <ul class="site-nav">
        <li><a href="/">Map</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/explore/" class="active" aria-current="page">Explore</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/contact/">Contact</a></li>
      </ul>
    </nav>
  </header>
  <main id="main-content" class="page-container">
    <article class="content-card">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <ol>
          <li><a href="/">Home</a></li>
          <li><a href="/explore/">Explore</a></li>
          <li aria-current="page">{h1}</li>
        </ol>
      </nav>
      <h1>{h1}</h1>
      <div class="subtitle">{len(members)} catalogue records · data-backed collection</div>
      <p>{intro}</p>
      <p><a href="/">Open the 3D map</a> · <a href="/wrecks/">All notable wrecks</a></p>
      <ol>
{items}
      </ol>
      <div class="last-updated">Collection generated: {TODAY}</div>
    </article>
  </main>
  <footer class="site-footer">
    <nav aria-label="Footer Navigation">
      <ul class="footer-nav">
        <li><a href="/">Home</a></li>
        <li><a href="/explore/">Explore</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/privacy/">Privacy Policy</a></li>
      </ul>
    </nav>
    <div class="footer-copy">&copy; {date.today().year} Wreckship. All rights reserved.</div>
  </footer>
</body>
</html>
"""


def explore_index_html(published: list[dict]) -> str:
    links = "\n".join(
        f'        <li><a href="/explore/{escape(c["slug"])}/">{escape(c["h1"])}</a>'
        f' <span style="color:var(--text-dim)">— {int(c["_count"])} records</span></li>'
        for c in published
    )
    canonical = f"{SITE}/explore/"
    title = "Explore maritime history collections | Wreckship"
    description = (
        "Browse allowlisted Wreckship collections by vessel category, wartime period, "
        "and on-this-day maritime history."
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <meta name="description" content="{description}">
  <link rel="canonical" href="{canonical}">
  <meta name="robots" content="index,follow,max-image-preview:large">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Wreckship">
  <meta property="og:url" content="{canonical}">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{description}">
  <meta property="og:image" content="{SITE}/assets/social/og-explore.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="Wreckship explore maritime history">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title}">
  <meta name="twitter:description" content="{description}">
  <meta name="twitter:image" content="{SITE}/assets/social/og-explore.png">
  <link rel="icon" type="image/png" href="/favicon.png">
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    (function() {{
      var defaultConsent = {{
        'analytics_storage': 'denied', 'ad_storage': 'denied',
        'ad_user_data': 'denied', 'ad_personalization': 'denied', 'wait_for_update': 500
      }};
      try {{
        var stored = localStorage.getItem('wreckship_cookie_consent');
        if (stored) {{
          var parsed = JSON.parse(stored);
          if (parsed && typeof parsed === 'object') defaultConsent = parsed;
        }}
      }} catch (e) {{}}
      gtag('consent', 'default', defaultConsent);
    }})();
  </script>
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;600;700;800&family=Source+Sans+3:ital,wght@0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/pages.css">
  <script defer src="/cookie-consent.js"></script>
  <script defer src="/analytics.js"></script>
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    "itemListElement": [
      {{"@type": "ListItem", "position": 1, "name": "Home", "item": "{SITE}/"}},
      {{"@type": "ListItem", "position": 2, "name": "Explore", "item": "{canonical}"}}
    ]
  }}
  </script>
</head>
<body data-page-type="explore">
  <a href="#main-content" class="skip-link">Skip to main content</a>
  <header class="site-header">
    <div class="brand-group">
      <a href="/" class="brand" aria-label="Wreckship Home"><span class="dot"></span><span class="brand-title">WRECKSHIP</span></a>
      <span class="brand-tagline">| Explore</span>
    </div>
    <nav aria-label="Main Navigation">
      <ul class="site-nav">
        <li><a href="/">Map</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/explore/" class="active" aria-current="page">Explore</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/contact/">Contact</a></li>
      </ul>
    </nav>
  </header>
  <main id="main-content" class="page-container">
    <article class="content-card">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <ol>
          <li><a href="/">Home</a></li>
          <li aria-current="page">Explore</li>
        </ol>
      </nav>
      <h1>Explore maritime history</h1>
      <div class="subtitle">Quality-controlled collections from the Wreckship catalogue</div>
      <p>These hubs are allowlisted from verified coverage — categories, wartime periods, and calendar “on this day” matches — not auto-generated keyword combinations.</p>
      <ul class="explore-list">
{links}
      </ul>
      <p style="margin-top:20px"><a href="/wrecks/">Browse all notable wreck pages</a> · <a href="/">Open the 3D map</a></p>
    </article>
  </main>
  <footer class="site-footer">
    <nav aria-label="Footer Navigation">
      <ul class="footer-nav">
        <li><a href="/">Home</a></li>
        <li><a href="/explore/">Explore</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/privacy/">Privacy Policy</a></li>
      </ul>
    </nav>
    <div class="footer-copy">&copy; {date.today().year} Wreckship. All rights reserved.</div>
  </footer>
</body>
</html>
"""


def write_collections(pages: list[tuple[str, dict]]) -> list[str]:
    cfg = load_collections_config()
    today = date.today()
    EXPLORE_DIR.mkdir(parents=True, exist_ok=True)
    # Clean previous collection dirs except index
    for child in list(EXPLORE_DIR.iterdir()):
        if child.is_dir():
            index = child / "index.html"
            if index.exists():
                index.unlink()
            try:
                child.rmdir()
            except OSError:
                pass

    published: list[dict] = []
    for spec in cfg.get("collections") or []:
        slug = str(spec.get("slug") or "").strip()
        if not slug:
            continue
        members = [
            (s, r) for s, r in pages if collection_matches(spec, s, r, today)
        ]
        members.sort(
            key=lambda pair: (
                -(deaths_num(pair[1].get("deaths"))),
                str(pair[1].get("date") or ""),
                str(pair[1].get("name") or "").lower(),
            )
        )
        # Keep collection pages scannable.
        members = members[:120]
        minimum = int(spec.get("min_records") or 1)
        if len(members) < minimum:
            print(f"skip collection {slug}: {len(members)} < min {minimum}")
            continue
        out_dir = EXPLORE_DIR / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(
            collection_page_html(spec, members), encoding="utf-8"
        )
        meta = dict(spec)
        meta["_count"] = len(members)
        published.append(meta)

    (EXPLORE_DIR / "index.html").write_text(
        explore_index_html(published), encoding="utf-8"
    )
    return [c["slug"] for c in published]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=200)
    args = parser.parse_args()

    alias_cfg = load_alias_config()
    alias_by_name, redirect_to = build_alias_indexes(alias_cfg)

    records = load_incidents()
    top = pick_top(records, args.limit, alias_by_name=alias_by_name)

    # Clean previous generated wreck pages (keep folder)
    if WRECK_DIR.exists():
        for child in WRECK_DIR.iterdir():
            if child.is_dir():
                index = child / "index.html"
                if index.exists():
                    index.unlink()
                try:
                    child.rmdir()
                except OSError:
                    pass

    WRECK_DIR.mkdir(exist_ok=True)
    (ROOT / "wrecks").mkdir(exist_ok=True)

    used_slugs: set[str] = set()
    pages: list[tuple[str, dict]] = []
    for rec in top:
        group = rec.get("_alias_group") or {}
        forced = str(group.get("canonical_slug") or "").strip()
        base = forced or slugify(str(rec.get("_preferred_name") or rec["name"]))
        slug = base
        i = 2
        while slug in used_slugs:
            slug = f"{base}-{i}"
            i += 1
        used_slugs.add(slug)
        pages.append((slug, rec))

    for slug, rec in pages:
        group = rec.get("_alias_group") or {}
        out_dir = WRECK_DIR / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        related = related_incidents(rec, slug, pages)
        (out_dir / "index.html").write_text(
            page_html(rec, slug, related=related), encoding="utf-8"
        )

        # Static redirect stubs for verified alias slugs (works without Netlify).
        for alias_slug in group.get("redirect_slugs") or []:
            a = str(alias_slug).strip()
            if not a or a == slug or a in used_slugs:
                continue
            used_slugs.add(a)
            redirect_to[a] = slug
            alias_dir = WRECK_DIR / a
            alias_dir.mkdir(parents=True, exist_ok=True)
            display = str(rec.get("_preferred_name") or rec["name"])
            (alias_dir / "index.html").write_text(
                redirect_page_html(slug, display), encoding="utf-8"
            )

    # Ensure config-level redirects are recorded even if not selected in top-N.
    for group in alias_cfg.get("groups") or []:
        canonical = str(group.get("canonical_slug") or "").strip()
        if not canonical:
            continue
        for alias_slug in group.get("redirect_slugs") or []:
            a = str(alias_slug).strip()
            if a and a != canonical:
                redirect_to[a] = canonical

    WRECKS_INDEX.write_text(index_html(pages), encoding="utf-8")
    collection_slugs = write_collections(pages)
    write_sitemap([slug for slug, _ in pages], collection_slugs=collection_slugs)
    write_netlify_alias_redirects(redirect_to)
    print(
        f"generated {len(pages)} wreck pages + /wrecks/ + "
        f"{len(collection_slugs)} collections + sitemap.xml + "
        f"{len(redirect_to)} alias redirects"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
