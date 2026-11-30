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
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IO_JS = ROOT / "scripts" / "incidents_io.mjs"
WRECK_DIR = ROOT / "wreck"
WRECKS_INDEX = ROOT / "wrecks" / "index.html"
SITEMAP = ROOT / "sitemap.xml"
SITE = "https://www.wreckship.me"
TODAY = date.today().isoformat()

PREFIX_RE = re.compile(
    r"^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|hmnas|rfa|ins|pns|ijn|sms|ssv|sv|rv)\s+",
    re.I,
)
FAMOUS = re.compile(
    r"titanic|lusitania|wilhelm\s*gustloff|empress\s*of\s*ireland|edmund\s*fitzgerald|"
    r"thistlegorm|costa\s*concordia|estonia|kursk|bismarck|hood|arizona|yamato|"
    r"britannic|carpathia|dona\s*paz|doña\s*paz|lancastria|cap\s*arcona|goya|"
    r"general\s*von\s*steuben|mary\s*rose|vasa|andrea\s*doria|ocean\s*osprey|"
    r"exxon\s*valdez|deepwater|halifax\s*explosion",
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


def normalize_name(name: str) -> str:
    n = PREFIX_RE.sub("", (name or "").strip().lower())
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"\s+", " ", n).strip()
    return n


def slugify(name: str) -> str:
    n = PREFIX_RE.sub("", (name or "").strip().lower())
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"[\s_]+", "-", n).strip("-")
    n = re.sub(r"-{2,}", "-", n)
    return n[:80] or "wreck"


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


def pick_top(records: list[dict], limit: int) -> list[dict]:
    best: dict[str, dict] = {}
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
        key = normalize_name(name)
        if not key:
            continue
        cand = dict(rec)
        cand["_score"] = score(cand)
        prev = best.get(key)
        if not prev or cand["_score"] > prev["_score"]:
            best[key] = cand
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


def page_html(rec: dict, slug: str) -> str:
    name = str(rec["name"])
    event_date = str(rec.get("date") or "Unknown")
    sea = str(rec.get("sea") or "international waters")
    desc = str(rec.get("desc") or "").strip()
    deaths = fmt_deaths(rec.get("deaths"))
    cls = cls_label(str(rec.get("cls") or ""))
    precision = str(rec.get("precision") or "approx")
    lat = float(rec["lat"])
    lon = float(rec["lon"])
    src = rec.get("src") if isinstance(rec.get("src"), list) else []
    src = [str(s) for s in src if s]

    title = f"{name} Shipwreck — Date, Location & Casualties | Wreckship"
    description = (
        f"{name} maritime incident ({event_date}). Location: {sea}. "
        f"Casualties: {deaths}. Explore this wreck on the Wreckship 3D map."
    )
    if len(description) > 160:
        description = description[:157] + "..."
    canonical = f"{SITE}/wreck/{slug}/"
    map_link = f"/?wreck={escape(slug)}"

    sources_html = ""
    if src:
        items = "".join(
            f'<li><a href="{escape(u)}" rel="noopener noreferrer" target="_blank">{escape(u)}</a></li>'
            for u in src[:6]
        )
        sources_html = f"<h2>Sources</h2>\n      <ul>{items}</ul>"
    else:
        sources_html = "<h2>Sources</h2>\n      <p>No public source links are attached to this catalogue entry yet.</p>"

    same_as = ""
    wiki = next((u for u in src if "wikipedia.org/wiki/" in u), None)
    if wiki:
        same_as = f',\n        "sameAs": ["{escape(wiki)}"]'

    json_ld = f"""  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "Article",
    "headline": "{escape(name)} shipwreck",
    "description": "{escape(description)}",
    "datePublished": "{escape(event_date) if re.match(r'^\\d{{4}}-\\d{{2}}-\\d{{2}}$', event_date) else TODAY}",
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
        "latitude": {lat},
        "longitude": {lon}
      }}
    }}
  }}
  </script>"""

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
  <meta property="og:image" content="{SITE}/favicon.png">
  <meta property="og:image:alt" content="Wreckship — shipwrecks and maritime incidents map">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{escape(title)}">
  <meta name="twitter:description" content="{escape(description)}">
  <meta name="twitter:image" content="{SITE}/favicon.png">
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
<body>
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
        <li><a href="/about/">About</a></li>
        <li><a href="/attribution/">Attribution</a></li>
        <li><a href="/contact/">Contact</a></li>
      </ul>
    </nav>
  </header>

  <main id="main-content" class="page-container">
    <article class="content-card">
      <p class="subtitle"><a href="/wrecks/">Notable wrecks</a> / {escape(name)}</p>
      <h1>{escape(name)}</h1>
      <div class="subtitle">{escape(cls)} · {escape(event_date)}</div>

      <p>{escape(desc)}</p>

      <h2>Key facts</h2>
      <ul>
        <li><strong>Date:</strong> {escape(event_date)}</li>
        <li><strong>Waters:</strong> {escape(sea)}</li>
        <li><strong>Coordinates:</strong> {lat:.5f}, {lon:.5f} ({escape(precision)})</li>
        <li><strong>Casualties:</strong> {escape(deaths)}</li>
        <li><strong>Category:</strong> {escape(cls)}</li>
      </ul>

      <p><a class="consent-btn consent-btn-primary" href="{map_link}">View on 3D map</a></p>

      {sources_html}

      <p style="margin-top:24px;color:var(--text-dim);font-size:0.95rem;">
        Wreckship is for educational and historical exploration only. Coordinates and casualty figures may be incomplete or disputed and must not be used for navigation or diving safety.
      </p>
      <div class="last-updated">Page generated: {TODAY}</div>
    </article>
  </main>

  <footer class="site-footer">
    <nav aria-label="Footer Navigation">
      <ul class="footer-nav">
        <li><a href="/">Home</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/attribution/">Attribution</a></li>
        <li><a href="/privacy/">Privacy Policy</a></li>
        <li><a href="/cookies/">Cookie Policy</a></li>
      </ul>
    </nav>
    <div class="footer-copy">&copy; {date.today().year} Wreckship. All rights reserved.</div>
  </footer>
</body>
</html>
"""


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
  <meta property="og:image" content="{SITE}/favicon.png">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title}">
  <meta name="twitter:description" content="{description}">
  <meta name="twitter:image" content="{SITE}/favicon.png">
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
</head>
<body>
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
        <li><a href="/about/">About</a></li>
        <li><a href="/attribution/">Attribution</a></li>
        <li><a href="/contact/">Contact</a></li>
      </ul>
    </nav>
  </header>
  <main id="main-content" class="page-container">
    <article class="content-card">
      <h1>Notable shipwrecks</h1>
      <div class="subtitle">{len(pages)} curated records with dedicated SEO pages</div>
      <p>These pages highlight major maritime disasters from the Wreckship catalogue. Open any record for facts and sources, or jump into the interactive 3D map.</p>
      <ol>
{items}
      </ol>
      <div class="last-updated">Updated: {TODAY}</div>
    </article>
  </main>
  <footer class="site-footer">
    <nav aria-label="Footer Navigation">
      <ul class="footer-nav">
        <li><a href="/">Home</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/privacy/">Privacy Policy</a></li>
      </ul>
    </nav>
    <div class="footer-copy">&copy; {date.today().year} Wreckship. All rights reserved.</div>
  </footer>
</body>
</html>
"""


def write_sitemap(slugs: list[str]) -> None:
    static = [
        ("/", 1.0, "weekly"),
        ("/wrecks/", 0.9, "weekly"),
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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=200)
    args = parser.parse_args()

    records = load_incidents()
    top = pick_top(records, args.limit)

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
        base = slugify(str(rec["name"]))
        slug = base
        i = 2
        while slug in used_slugs:
            slug = f"{base}-{i}"
            i += 1
        used_slugs.add(slug)
        out_dir = WRECK_DIR / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(page_html(rec, slug), encoding="utf-8")
        pages.append((slug, rec))

    WRECKS_INDEX.write_text(index_html(pages), encoding="utf-8")
    write_sitemap([slug for slug, _ in pages])
    print(f"generated {len(pages)} wreck pages + /wrecks/ + sitemap.xml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
