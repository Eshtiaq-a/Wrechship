#!/usr/bin/env python3
"""
Generate the dynamic, visual Notable Shipwrecks Directory (wrecks/index.html)
from data/notable_histories.json, matching the flagship Wreckship theme.
"""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORIES_JSON = ROOT / "data" / "notable_histories.json"
OUT_HTML = ROOT / "wrecks" / "index.html"
SITE = "https://www.wreckship.me"

CAT_META = {
    "ferry": ("Passenger / Ferry", "#2dd4bf", "rgba(45,212,191,0.14)", "rgba(45,212,191,0.34)"),
    "passenger_ferry": ("Passenger / Ferry", "#2dd4bf", "rgba(45,212,191,0.14)", "rgba(45,212,191,0.34)"),
    "military": ("Military", "#f2855e", "rgba(232,115,74,0.16)", "rgba(232,115,74,0.38)"),
    "cargo": ("Cargo / Merchant", "#eab949", "rgba(227,178,60,0.14)", "rgba(227,178,60,0.36)"),
    "cargo_merchant": ("Cargo / Merchant", "#eab949", "rgba(227,178,60,0.14)", "rgba(227,178,60,0.36)"),
    "submarine": ("Submarine", "#b79cf8", "rgba(167,139,250,0.16)", "rgba(167,139,250,0.38)"),
    "submersible": ("Submersible", "#a98ff0", "rgba(124,92,191,0.18)", "rgba(124,92,191,0.40)"),
    "enviro": ("Environmental", "#d89a5b", "rgba(201,139,74,0.16)", "rgba(201,139,74,0.38)"),
    "environmental": ("Environmental", "#d89a5b", "rgba(201,139,74,0.16)", "rgba(201,139,74,0.38)"),
}


def norm_cat(cls: str) -> str:
    c = (cls or "").lower()
    if c in ("passenger_ferry", "ferry"):
        return "ferry"
    if c in ("cargo_merchant", "cargo"):
        return "cargo"
    if c in ("environmental", "enviro"):
        return "enviro"
    if c in ("submarine", "submersible"):
        return "submarine"
    if c == "military":
        return "military"
    return "other"


def deaths_num(val) -> int:
    if isinstance(val, (int, float)):
        return max(0, int(val))
    m = re.search(r"\d[\d,]*", str(val or ""))
    return int(m.group(0).replace(",", "")) if m else 0


def fmt_deaths(val) -> str:
    if val is None or val == "" or str(val).strip().lower() in {"unknown", "n/a", "-"}:
        return "Unknown"
    if isinstance(val, (int, float)):
        n = int(val)
        return "0 reported" if n <= 0 else f"{n:,}"
    return str(val)


def fmt_coords(lat, lon) -> str:
    try:
        la, lo = float(lat), float(lon)
        return f"{abs(la):.2f}°{'N' if la >= 0 else 'S'}, {abs(lo):.2f}°{'E' if lo >= 0 else 'W'}"
    except (TypeError, ValueError):
        return "Coordinates archived"


def era_bucket(year: int | None) -> str:
    if not year:
        return "unknown"
    if year < 1900:
        return "pre1900"
    if year <= 1938:
        return "1900-1938"
    if year <= 1945:
        return "wwii"
    if year <= 1999:
        return "1946-1999"
    return "2000plus"


def build_card(w: dict) -> str:
    slug = w["slug"]
    rank = int(w["rank"])
    name = w["name"]
    date_str = str(w.get("date") or "Unknown")
    year = w.get("year") or 0
    cls_raw = str(w.get("cls") or "other").lower()
    cat_key = norm_cat(cls_raw)
    cat_label, cat_color, cat_bg, cat_border = CAT_META.get(
        cls_raw, ("Maritime Incident", "#5ab9fc", "rgba(90,185,252,0.14)", "rgba(90,185,252,0.34)")
    )
    deaths_n = deaths_num(w.get("deaths"))
    deaths_disp = fmt_deaths(w.get("deaths"))
    sea = str(w.get("sea") or "Open waters")
    coords = fmt_coords(w.get("lat"), w.get("lon"))
    excerpt = str(w.get("lead_excerpt") or w.get("catalog_desc") or "")
    has_story = bool(w.get("sections"))
    read_min = int(w.get("read_minutes") or 1)
    img = w.get("image")
    has_photo = "1" if (img and img.get("card_url")) else "0"
    era = era_bucket(w.get("year"))

    search_blob = f"{name} {date_str} {sea} {cat_label} {excerpt}".lower()

    fallback_visual = f"""
        <div class="nw-fallback" style="--cat-c:{cat_color};">
          <div class="nw-fallback__grid" aria-hidden="true"></div>
          <div class="nw-fallback__compass" aria-hidden="true">
            <svg viewBox="0 0 64 64" width="44" height="44" fill="none" stroke="currentColor" stroke-width="1.3">
              <circle cx="32" cy="32" r="24" opacity="0.35"/>
              <circle cx="32" cy="32" r="14" stroke-dasharray="3 3" opacity="0.5"/>
              <path d="M32 4v10M32 50v10M4 32h10M50 32h10" opacity="0.45"/>
              <polygon points="32,14 36.5,32 32,36 27.5,32" fill="currentColor" opacity="0.85"/>
              <polygon points="32,50 36.5,32 32,28 27.5,32" fill="currentColor" opacity="0.25"/>
            </svg>
          </div>
          <div class="nw-fallback__meta">
            <span class="nw-fallback__year">{escape(str(year) if year else 'ARCHIVE')}</span>
            <span class="nw-fallback__coords">{escape(coords)}</span>
            <span class="nw-fallback__nophoto">No archival photo available</span>
          </div>
        </div>"""

    if img and img.get("card_url"):
        card_src = str(img["card_url"])
        if "upload.wikimedia.org/" in card_src and "/thumb/" in card_src:
            card_src = re.sub(r"/\d+px-([^/]+)$", r"/480px-\1", card_src)
        img_loading = 'loading="eager" fetchpriority="high"' if rank == 1 else 'loading="lazy"'
        media_html = f"""
      <div class="nw-card__media">
        <img class="nw-card__img" src="{escape(card_src)}" alt="{escape(name)} historical photograph" width="480" height="300" {img_loading} decoding="async" referrerpolicy="no-referrer" onerror="this.style.display='none';this.nextElementSibling.style.display='flex';">
        <div class="nw-fallback" style="display:none;--cat-c:{cat_color};">
          <div class="nw-fallback__grid" aria-hidden="true"></div>
          <div class="nw-fallback__meta">
            <span class="nw-fallback__year">{escape(str(year) if year else 'ARCHIVE')}</span>
            <span class="nw-fallback__coords">{escape(coords)}</span>
            <span class="nw-fallback__nophoto">No archival photo available</span>
          </div>
        </div>
        <div class="nw-card__scrim" aria-hidden="true"></div>
        <span class="nw-rank">#{rank:02d}</span>
        <span class="nw-cat" style="color:{cat_color};background:{cat_bg};border-color:{cat_border};">{escape(cat_label)}</span>
        <span class="nw-photo-tag" title="{escape(img.get('license', 'Wikimedia Commons'))}">Archival Photo</span>
      </div>"""
    else:
        media_html = f"""
      <div class="nw-card__media">
        {fallback_visual}
        <div class="nw-card__scrim" aria-hidden="true"></div>
        <span class="nw-rank">#{rank:02d}</span>
        <span class="nw-cat" style="color:{cat_color};background:{cat_bg};border-color:{cat_border};">{escape(cat_label)}</span>
      </div>"""

    story_badge = (
        f'<span class="nw-story-pill">Full story · {read_min} min read</span>'
        if has_story
        else '<span class="nw-story-pill nw-story-pill--brief">Archival record</span>'
    )

    return f"""    <article class="nw-card" data-rank="{rank}" data-cat="{cat_key}" data-era="{era}" data-year="{year}" data-deaths="{deaths_n}" data-name="{escape(name.lower())}" data-photo="{has_photo}" data-search="{escape(search_blob)}">
      <a class="nw-card__link-wrap" href="/wreck/{escape(slug)}/">
        {media_html}
        <div class="nw-card__body">
          <div class="nw-card__top-meta">
            <span class="nw-date">{escape(date_str)}</span>
            {story_badge}
          </div>
          <h2 class="nw-card__title">{escape(name)}</h2>
          <p class="nw-card__sea">{escape(sea)}</p>
          <p class="nw-card__excerpt">{escape(excerpt)}</p>
          <div class="nw-card__stats">
            <div class="nw-stat">
              <span class="nw-stat__k">Casualties</span>
              <span class="nw-stat__v">{escape(deaths_disp)}</span>
            </div>
            <div class="nw-stat">
              <span class="nw-stat__k">Coordinates</span>
              <span class="nw-stat__v nw-mono">{escape(coords)}</span>
            </div>
          </div>
        </div>
      </a>
      <div class="nw-card__actions">
        <a class="nw-btn-story" href="/wreck/{escape(slug)}/">Read full story <span aria-hidden="true">&rarr;</span></a>
        <a class="nw-btn-globe" href="/globe/?wreck={escape(slug)}" title="Inspect {escape(name)} on the 3D globe">3D Globe</a>
      </div>
    </article>"""


def main() -> None:
    payload = json.loads(HISTORIES_JSON.read_text(encoding="utf-8"))
    all_wrecks = list(payload["wrecks"].values())
    wrecks = sorted(
        [w for w in all_wrecks if int(w.get("rank") or 9999) <= 200],
        key=lambda w: int(w.get("rank") or 9999),
    )[:200]
    with_history_count = sum(1 for w in wrecks if w.get("sections") or w.get("lead"))
    with_image_count = sum(1 for w in wrecks if (w.get("image") or {}).get("card_url"))

    # Count per category for filter pills
    cat_counts = {"all": len(wrecks), "ferry": 0, "military": 0, "cargo": 0, "submarine": 0, "enviro": 0}
    for w in wrecks:
        ck = norm_cat(w.get("cls", ""))
        if ck in cat_counts:
            cat_counts[ck] += 1

    # Top 20 ItemList for Schema.org JSON-LD
    item_list_elements = [
        {
            "@type": "ListItem",
            "position": idx + 1,
            "name": w["name"],
            "url": f"{SITE}/wreck/{w['slug']}/",
        }
        for idx, w in enumerate(wrecks[:20])
    ]
    schema_obj = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": f"{SITE}/wrecks/#page",
                "url": f"{SITE}/wrecks/",
                "name": "Notable Shipwrecks Directory",
                "description": "Interactive visual archive of 200 major historical shipwrecks and maritime disasters with archival photographs, full multi-chapter histories, coordinates, casualties, and primary sources.",
                "isPartOf": {"@id": f"{SITE}/#site"},
                "mainEntity": {
                    "@type": "ItemList",
                    "numberOfItems": len(wrecks),
                    "itemListElement": item_list_elements,
                },
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
                    {"@type": "ListItem", "position": 2, "name": "Notable wrecks", "item": f"{SITE}/wrecks/"},
                ],
            },
        ],
    }
    schema_json = json.dumps(schema_obj, indent=2, ensure_ascii=False)

    cards_html = "\n".join(build_card(w) for w in wrecks)

    title = "200 Famous &amp; Deadliest Shipwrecks: Map &amp; History | Wreckship"
    description = (
        "Browse 200 famous and deadliest shipwrecks in history with archival photos, "
        "exact wreck coordinates, casualty counts, full histories, and interactive 3D map."
    )
    keywords = (
        "famous shipwrecks, deadliest shipwrecks, shipwreck list, list of shipwrecks, "
        "notable shipwrecks, Titanic wreck, Wilhelm Gustloff, Doña Paz, Lusitania, "
        "Edmund Fitzgerald, maritime disasters"
    )
    canonical = f"{SITE}/wrecks/"

    html = f"""<!doctype html>
<html lang="en" data-type="software" data-radius="sharp" data-ground="sky" data-buttons="solid" data-motion>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{description}">
<meta name="keywords" content="{keywords}">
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
<meta property="og:image:alt" content="Wreckship notable shipwrecks visual directory">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<meta name="twitter:image" content="{SITE}/assets/social/og-wrecks.png">
<link rel="icon" href="/assets/icons/mark-initial.svg" type="image/svg+xml">
<meta name="theme-color" content="#0a0d14">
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
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Funnel+Display:wght@400..700&family=Funnel+Sans:wght@400..600&family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/assets/system.css">
<link rel="stylesheet" href="/assets/assets/ui/cards.css">
<link rel="stylesheet" href="/assets/assets/motion/motion.css">
<link rel="stylesheet" href="/assets/assets/backgrounds/backgrounds.css">
<link rel="stylesheet" href="/assets/assets/layout/layout.css">
<link rel="stylesheet" href="/assets/assets/icons/icon.css">
<script defer src="/cookie-consent.js"></script>
<script defer src="/analytics.js"></script>
<script type="application/ld+json">
{schema_json}
</script>
<style>
:root {{
  --p-bg: #0a0d14; --p-surface: #131824; --p-ink: #e9edf3; --p-muted: #8891a1;
  --p-accent: #5ab9fc; --p-accent-ink: #0a0d14; --p-action: #5ab9fc; --p-action-ink: #0a0d14;
  --p-inv-bg: #e9edf3; --p-inv-surface: #d7dbe1; --p-inv-ink: #0a0d14; --p-inv-muted: #54575f;
  --p-inv-accent: #0a0d14; --p-inv-accent-ink: #e9edf3; --p-inv-action: #0a0d14; --p-inv-action-ink: #e9edf3;
  --font-display: "Funnel Display", "Plus Jakarta Sans", system-ui, sans-serif;
  --font-text: "Funnel Sans", "Inter", system-ui, sans-serif;
  --font-mono: "DM Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
}}
body {{
  background: #070b14;
  color: var(--p-ink);
  font-family: var(--font-text);
  overflow-x: hidden;
}}
main > :is(section, .section), footer.footer, footer.closing {{
  position: relative !important;
  display: block !important;
  height: auto !important;
  min-height: 0 !important;
  max-height: none !important;
  overflow: visible !important;
}}
main > :is(section, .section) > :is(.wrap, .container),
footer.footer > .wrap,
footer.closing > .wrap {{
  position: relative !important;
  display: block !important;
  height: auto !important;
  min-height: 0 !important;
}}
[data-placeholder] {{
  outline: none !important;
  border: none !important;
}}

/* Unified flagship Wreckship navbar */
header.nav {{
  background: linear-gradient(180deg, rgba(10, 18, 34, 0.94) 0%, rgba(11, 20, 38, 0.88) 100%);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border-bottom: 1px solid rgba(90, 185, 252, 0.14);
  font-family: "Plus Jakarta Sans", "Inter", system-ui, -apple-system, sans-serif;
}}
header.nav .nav__bar {{ min-height: 70px; gap: 24px; }}
header.nav .nav__logo {{
  display: inline-flex; align-items: center; gap: 11px; color: #ffffff;
  font-family: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
  font-size: 18px; font-weight: 700; letter-spacing: -0.025em; text-decoration: none;
}}
.nav__compass {{ width: 26px; height: 26px; flex: none; display: block; }}
header.nav .nav__links {{ margin-left: 18px; gap: 28px; }}
header.nav .nav__link {{
  font-family: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
  font-size: 14.5px; font-weight: 500; letter-spacing: -0.01em; color: #a7afc0;
  transition: color 160ms ease;
}}
header.nav .nav__link:hover, header.nav .nav__link:focus-visible, header.nav .nav__link.is-active {{ color: #ffffff; }}
header.nav .nav__actions .btn--primary {{
  height: 40px; padding: 0 22px; border-radius: 9999px;
  background: linear-gradient(180deg, #3366ff 0%, #244cf0 100%);
  border: 1px solid rgba(125, 165, 255, 0.35); color: #ffffff;
  font-family: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
  font-size: 14px; font-weight: 600; display: inline-flex; align-items: center; gap: 8px;
  box-shadow: 0 6px 20px rgba(36, 76, 240, 0.32);
}}
header.nav .nav__actions .btn--primary:hover {{ filter: brightness(1.1); }}
.explore-globe-icon {{ width: 16px; height: 16px; flex-shrink: 0; }}

/* Hero banner */
.nw-hero {{
  position: relative;
  padding: clamp(44px, 6vw, 72px) 0 36px;
  background:
    radial-gradient(ellipse 75% 65% at 50% -10%, rgba(56, 130, 246, 0.22) 0%, rgba(10, 18, 34, 0.0) 68%),
    radial-gradient(ellipse 50% 45% at 85% 20%, rgba(45, 212, 191, 0.10) 0%, transparent 70%),
    linear-gradient(180deg, #091122 0%, #070b14 100%);
  border-bottom: 1px solid rgba(90, 185, 252, 0.12);
}}
.nw-crumbs {{
  display: flex; align-items: center; gap: 8px; list-style: none; padding: 0; margin: 0 0 18px;
  font-family: var(--font-mono); font-size: 12px; color: #8c99b0;
}}
.nw-crumbs a {{ color: #8ec8ff; text-decoration: none; }}
.nw-crumbs a:hover {{ text-decoration: underline; }}
.nw-hero__row {{
  display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 24px;
}}
.nw-hero__title {{
  font-family: var(--font-display);
  font-size: clamp(34px, 5vw, 56px);
  line-height: 1.04;
  letter-spacing: -0.035em;
  color: #f8fafc;
  margin: 0 0 14px;
}}
.nw-hero__lead {{
  max-width: 64ch;
  font-size: 16.5px;
  line-height: 1.62;
  color: #a9b5c9;
  margin: 0;
}}
.nw-hero__stats {{
  display: flex; flex-wrap: wrap; gap: 12px; margin-top: 24px;
}}
.nw-kpi {{
  background: rgba(15, 24, 42, 0.78);
  border: 1px solid rgba(90, 185, 252, 0.18);
  border-radius: 12px;
  padding: 12px 18px;
  min-width: 145px;
}}
.nw-kpi__v {{
  display: block;
  font-family: var(--font-display);
  font-size: 22px; font-weight: 600; color: #ffffff; line-height: 1.15;
}}
.nw-kpi__k {{
  display: block;
  font-family: var(--font-mono);
  font-size: 11px; color: #8fa0bc; text-transform: uppercase; letter-spacing: 0.06em; margin-top: 4px;
}}
.nw-quick-links {{
  margin-top: 18px; font-size: 13.5px; color: #8fa0bc;
}}
.nw-quick-links a {{ color: #7cc4ff; text-decoration: none; }}
.nw-quick-links a:hover {{ text-decoration: underline; }}

/* Sticky Filter & Search Toolbar */
.nw-toolbar-wrap {{
  position: sticky;
  top: 70px;
  z-index: 40;
  background: rgba(8, 13, 24, 0.90);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border-bottom: 1px solid rgba(90, 185, 252, 0.12);
  padding: 14px 0;
}}
.nw-toolbar {{
  display: flex; flex-direction: column; gap: 12px;
}}
.nw-controls-top {{
  display: grid;
  grid-template-columns: minmax(220px, 1.8fr) minmax(150px, 0.9fr) minmax(165px, 0.95fr) auto;
  gap: 10px;
  align-items: center;
}}
@media (max-width: 900px) {{
  .nw-controls-top {{ grid-template-columns: 1fr 1fr; }}
}}
@media (max-width: 560px) {{
  .nw-controls-top {{ grid-template-columns: 1fr; }}
}}
.nw-search-box {{
  position: relative;
}}
.nw-search-box svg {{
  position: absolute; left: 13px; top: 50%; transform: translateY(-50%);
  color: #7c8da8; pointer-events: none;
}}
.nw-input, .nw-select {{
  width: 100%; height: 42px;
  background: rgba(14, 22, 38, 0.92);
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 10px;
  color: #f1f5f9;
  font-family: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
  font-size: 14px;
  padding: 0 13px;
  outline: none;
  transition: border-color 150ms ease, box-shadow 150ms ease;
}}
.nw-input {{ padding-left: 38px; }}
.nw-input:focus, .nw-select:focus {{
  border-color: #5ab9fc;
  box-shadow: 0 0 0 3px rgba(90, 185, 252, 0.16);
}}
.nw-photo-toggle {{
  display: inline-flex; align-items: center; gap: 8px; height: 42px; padding: 0 14px;
  border-radius: 10px; cursor: pointer; user-select: none;
  background: rgba(14, 22, 38, 0.92);
  border: 1px solid rgba(148, 163, 184, 0.22);
  color: #cbd5e1; font-size: 13.5px; font-weight: 500; white-space: nowrap;
  transition: border-color 150ms ease, background 150ms ease, color 150ms ease;
}}
.nw-photo-toggle input {{ accent-color: #5ab9fc; width: 15px; height: 15px; }}
.nw-photo-toggle.is-on {{
  border-color: rgba(90, 185, 252, 0.55);
  background: rgba(90, 185, 252, 0.14);
  color: #ffffff;
}}

.nw-pills-row {{
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
}}
.nw-pills {{
  display: flex; flex-wrap: wrap; gap: 8px;
}}
.nw-pill {{
  height: 33px; padding: 0 13px; border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(15, 24, 42, 0.72);
  color: #b7c4d8; font-size: 13px; font-weight: 500;
  cursor: pointer; display: inline-flex; align-items: center; gap: 6px;
  transition: all 150ms ease;
}}
.nw-pill:hover {{ border-color: rgba(90, 185, 252, 0.45); color: #ffffff; }}
.nw-pill.is-active {{
  background: linear-gradient(180deg, rgba(90, 185, 252, 0.24) 0%, rgba(56, 130, 246, 0.22) 100%);
  border-color: #5ab9fc; color: #ffffff;
}}
.nw-pill__n {{
  font-family: var(--font-mono); font-size: 11px; opacity: 0.75;
}}
.nw-count-status {{
  font-family: var(--font-mono); font-size: 12.5px; color: #8fa0bc;
}}

/* Visual Card Grid */
.nw-grid-section {{
  padding: 32px 0 84px;
}}
.nw-grid {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 22px;
}}
@media (max-width: 1040px) {{
  .nw-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}
@media (max-width: 660px) {{
  .nw-grid {{ grid-template-columns: 1fr; }}
}}

.nw-card {{
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, rgba(16, 24, 40, 0.92) 0%, rgba(11, 16, 28, 0.96) 100%);
  border: 1px solid rgba(125, 167, 201, 0.16);
  border-radius: 16px;
  overflow: hidden;
  content-visibility: auto;
  contain-intrinsic-size: 0 460px;
  transition: transform 220ms cubic-bezier(0.22, 1, 0.36, 1), border-color 200ms ease, box-shadow 220ms ease;
}}
@media (hover: hover) and (pointer: fine) {{
  .nw-card:hover {{
    transform: translateY(-4px);
    border-color: rgba(90, 185, 252, 0.44);
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.48), 0 0 0 1px rgba(90, 185, 252, 0.12);
  }}
  .nw-card:hover .nw-card__img {{ transform: scale(1.06); }}
}}
.nw-card.is-hidden {{ display: none; }}
.nw-card__link-wrap {{
  display: flex; flex-direction: column; flex: 1; text-decoration: none; color: inherit;
}}

.nw-card__media {{
  position: relative;
  aspect-ratio: 16 / 10;
  background: #0b1220;
  overflow: hidden;
}}
.nw-card__img {{
  width: 100%; height: 100%; object-fit: cover; display: block;
  transition: transform 520ms cubic-bezier(0.22, 1, 0.36, 1);
}}
.nw-card__scrim {{
  position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(180deg, rgba(7, 11, 20, 0.42) 0%, rgba(7, 11, 20, 0.0) 40%, rgba(11, 16, 28, 0.92) 100%);
}}
.nw-fallback {{
  position: relative; width: 100%; height: 100%;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px;
  background:
    radial-gradient(circle at 50% 42%, color-mix(in srgb, var(--cat-c, #5ab9fc) 18%, transparent) 0%, transparent 66%),
    linear-gradient(145deg, #0d1729 0%, #070d18 100%);
  color: var(--cat-c, #5ab9fc);
}}
.nw-fallback__grid {{
  position: absolute; inset: 0; opacity: 0.24;
  background-image:
    linear-gradient(to right, rgba(90, 185, 252, 0.22) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(90, 185, 252, 0.22) 1px, transparent 1px);
  background-size: 28px 28px;
}}
.nw-fallback__compass {{ position: relative; z-index: 1; opacity: 0.85; }}
.nw-fallback__meta {{
  position: relative; z-index: 1; text-align: center; display: flex; flex-direction: column; gap: 2px;
}}
.nw-fallback__year {{
  font-family: var(--font-display); font-size: 19px; font-weight: 600; color: #e2e8f0; letter-spacing: 0.04em;
}}
.nw-fallback__coords {{
  font-family: var(--font-mono); font-size: 11px; color: #8fa0bc;
}}
.nw-fallback__nophoto {{
  margin-top: 6px; display: inline-block;
  font-family: var(--font-mono); font-size: 10px; letter-spacing: 0.05em; text-transform: uppercase;
  color: #94a3b8; background: rgba(7, 11, 20, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.24); padding: 2px 8px; border-radius: 999px;
}}

.nw-rank {{
  position: absolute; top: 12px; left: 12px; z-index: 2;
  font-family: var(--font-mono); font-size: 11.5px; font-weight: 500;
  color: #e2e8f0; background: rgba(7, 11, 20, 0.78);
  border: 1px solid rgba(255, 255, 255, 0.16);
  backdrop-filter: blur(8px); padding: 3px 8px; border-radius: 7px;
}}
.nw-cat {{
  position: absolute; top: 12px; right: 12px; z-index: 2;
  font-family: var(--font-mono); font-size: 11px; font-weight: 600;
  border: 1px solid; backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
  background: rgba(7, 11, 20, 0.84) !important;
  padding: 3px 10px; border-radius: 999px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.6);
}}
.nw-photo-tag {{
  position: absolute; bottom: 10px; right: 12px; z-index: 2;
  font-family: var(--font-mono); font-size: 10px; letter-spacing: 0.04em; text-transform: uppercase;
  color: rgba(241, 245, 249, 0.88); background: rgba(7, 11, 20, 0.68);
  border: 1px solid rgba(255, 255, 255, 0.14); padding: 2px 7px; border-radius: 6px;
}}

.nw-card__body {{
  display: flex; flex-direction: column; flex: 1;
  padding: 16px 18px 14px;
}}
.nw-card__top-meta {{
  display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 7px;
}}
.nw-date {{
  font-family: var(--font-mono); font-size: 12px; color: #7cc4ff;
}}
.nw-story-pill {{
  font-family: var(--font-mono); font-size: 10.5px; color: #2dd4bf;
  background: rgba(45, 212, 191, 0.12); border: 1px solid rgba(45, 212, 191, 0.28);
  padding: 2px 7px; border-radius: 999px;
}}
.nw-story-pill--brief {{
  color: #94a3b8; background: rgba(148, 163, 184, 0.10); border-color: rgba(148, 163, 184, 0.22);
}}
.nw-card__title {{
  font-family: var(--font-display);
  font-size: 20px; line-height: 1.22; letter-spacing: -0.02em;
  color: #ffffff; margin: 0 0 4px;
}}
.nw-card__sea {{
  font-size: 13px; color: #8fa0bc; margin: 0 0 10px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}
.nw-card__excerpt {{
  font-size: 13.8px; line-height: 1.54; color: #b7c3d6; margin: 0 0 14px;
  display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;
  flex: 1;
}}
.nw-card__stats {{
  display: grid; grid-template-columns: 1fr 1.25fr; gap: 10px;
  padding-top: 12px; border-top: 1px solid rgba(148, 163, 184, 0.12);
}}
.nw-stat__k {{
  display: block; font-family: var(--font-mono); font-size: 10px;
  text-transform: uppercase; letter-spacing: 0.06em; color: #70829e;
}}
.nw-stat__v {{
  display: block; font-size: 13px; font-weight: 600; color: #e2e8f0; margin-top: 2px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}
.nw-mono {{ font-family: var(--font-mono); font-size: 12px; font-weight: 500; }}

.nw-card__actions {{
  display: flex; align-items: center; gap: 8px;
  padding: 11px 18px 15px;
  border-top: 1px solid rgba(148, 163, 184, 0.08);
  background: rgba(8, 13, 24, 0.45);
}}
.nw-btn-story {{
  flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  height: 36px; border-radius: 9px; text-decoration: none;
  background: rgba(90, 185, 252, 0.13); border: 1px solid rgba(90, 185, 252, 0.30);
  color: #8fd0ff; font-size: 13px; font-weight: 600;
  transition: background 150ms ease, color 150ms ease, border-color 150ms ease;
}}
.nw-btn-story:hover {{
  background: #5ab9fc; border-color: #5ab9fc; color: #07101f;
}}
.nw-btn-globe {{
  display: inline-flex; align-items: center; justify-content: center;
  height: 36px; padding: 0 13px; border-radius: 9px; text-decoration: none;
  background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.13);
  color: #cbd5e1; font-size: 12.5px; font-weight: 500;
  transition: background 150ms ease, color 150ms ease;
}}
.nw-btn-globe:hover {{ background: rgba(255, 255, 255, 0.12); color: #ffffff; }}

.nw-empty {{
  display: none; text-align: center; padding: 64px 20px;
  background: rgba(15, 24, 42, 0.6); border: 1px solid rgba(90, 185, 252, 0.16);
  border-radius: 16px; margin-top: 20px;
}}
.nw-empty.is-show {{ display: block; }}
.nw-empty h3 {{ font-family: var(--font-display); font-size: 22px; margin: 0 0 8px; color: #fff; }}
.nw-empty p {{ color: #94a3b8; margin: 0 0 18px; }}
.nw-reset-btn {{
  height: 38px; padding: 0 18px; border-radius: 9px; border: 1px solid rgba(90, 185, 252, 0.45);
  background: rgba(90, 185, 252, 0.16); color: #fff; font-weight: 600; cursor: pointer;
}}

/* Unified flagship footer alignment & spacing */
footer.footer {{ padding-top: 64px; padding-bottom: 48px; }}
footer.footer .closing__cta {{ margin-bottom: 52px; }}
footer.footer .closing__links {{ padding-top: 28px; border-top: 1px solid rgba(148, 163, 184, 0.14); }}
footer.footer .closing__links .grid {{ align-items: start; }}
footer.footer .footer__col {{ align-self: start; margin-top: 0; padding-top: 0; }}
footer.footer .footer__col h4 {{ margin-top: 0; }}

@media (max-width: 1023px) {{
  .nw-toolbar-wrap {{ position: relative; top: auto; padding: 12px 0; }}
}}
@media (max-width: 639px) {{
  header.nav .nav__bar {{ min-height: 56px; gap: 12px; }}
  .nw-hero {{ padding: 28px 0 24px; }}
  .nw-input, .nw-select {{ font-size: 16px; height: 44px; }}
  .nw-photo-toggle {{ height: 44px; }}
  .nw-pills {{
    flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; padding-bottom: 4px;
    -webkit-overflow-scrolling: touch; width: 100%;
  }}
  .nw-pills::-webkit-scrollbar {{ display: none; }}
  .nw-pill {{ flex: 0 0 auto; white-space: nowrap; height: 40px; padding: 0 14px; }}
  .nw-btn-story, .nw-btn-globe {{ height: 44px; }}
}}
</style>
</head>
<body data-page-type="directory">
<header class="nav">
  <div class="wrap nav__bar">
    <a class="skip-link" href="#main-content">Skip to main content</a>
    <a class="nav__logo" href="/"><svg class="nav__compass" viewBox="0 0 28 28" aria-hidden="true"><circle cx="14" cy="14" r="13" fill="#ffffff"/><polygon points="14,5 17.6,14 10.4,14" fill="#2548f5"/><polygon points="14,23 17.6,14 10.4,14" fill="#0b0e18"/></svg><span>Wreckship</span></a>
    <nav class="nav__links" aria-label="Main">
      <div class="nav__item">
        <a class="nav__link is-active" href="/wrecks/">Product <svg class="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
        <div class="nav__menu">
          <div class="wrap grid">
            <div class="menu-col span-3">
              <p class="t-label">Explore</p>
              <a href="/globe/">Globe<span>Interactive 3D map of all wrecks</span></a>
              <a href="/wrecks/">Notable Wrecks<span>Curated directory of major disasters</span></a>
              <a href="/explore/">Collections<span>Wartime themes &amp; vessel categories</span></a>
            </div>
            <a class="menu-card span-3 start-10" href="/about/">
              <div class="panel"><img class="frame__img" src="/assets/photos/maritime-researcher.jpg" alt="Researcher analyzing wreck data on screen" loading="lazy"></div>
              <span class="t-card">About Wreckship</span>
              <span class="t-small muted">Our mission &amp; team</span>
            </a>
          </div>
        </div>
      </div>
      <div class="nav__item"><a class="nav__link" href="/#wreck-graph">Wreck Graph</a></div>
      <div class="nav__item"><a class="nav__link" href="/#proof">Data</a></div>
      <div class="nav__item"><a class="nav__link" href="/about/">About</a></div>
    </nav>
    <div class="nav__actions">
      <a class="btn btn--primary" href="/globe/"><svg class="explore-globe-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4.2" ry="9.5"/><path d="M2.8 9.2h18.4M2.8 14.8h18.4"/></svg><span>Explore globe</span></a>
    </div>
    <button class="nav__toggle" type="button" aria-expanded="false" aria-label="Menu"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5h14M2 13h14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg></button>
  </div>
</header>

<main id="main-content">
  <section class="nw-hero">
    <div class="wrap">
      <nav aria-label="Breadcrumb">
        <ol class="nw-crumbs">
          <li><a href="/">Home</a></li>
          <li aria-hidden="true">/</li>
          <li aria-current="page">Notable Shipwrecks</li>
        </ol>
      </nav>
      <div class="nw-hero__row">
        <div>
          <h1 class="nw-hero__title">Notable Shipwrecks</h1>
          <p class="nw-hero__lead">An interactive historical archive of {len(wrecks)} landmark maritime disasters — featuring verified archival photographs, full multi-chapter histories, exact wreck coordinates, and one-click 3D globe exploration.</p>
        </div>
      </div>
      <div class="nw-hero__stats">
        <div class="nw-kpi"><span class="nw-kpi__v">{len(wrecks)}</span><span class="nw-kpi__k">Curated Wrecks</span></div>
        <div class="nw-kpi"><span class="nw-kpi__v">{with_history_count}+</span><span class="nw-kpi__k">Full Histories</span></div>
        <div class="nw-kpi"><span class="nw-kpi__v">{with_image_count}</span><span class="nw-kpi__k">Archival Photos</span></div>
        <div class="nw-kpi"><span class="nw-kpi__v">1628–2026</span><span class="nw-kpi__k">Historical Span</span></div>
      </div>
      <p class="nw-quick-links">Prefer themed hubs? Browse <a href="/explore/">Explore collections</a>, filter by class (<a href="/category/ferry/">Passenger/Ferry</a>, <a href="/category/military/">Military</a>, <a href="/category/submarine/">Submarine</a>, <a href="/category/cargo/">Cargo</a>, <a href="/category/enviro/">Environmental</a>), or jump to key years (<a href="/year/1912/">1912</a>, <a href="/year/1915/">1915</a>, <a href="/year/1941/">1941</a>, <a href="/year/1945/">1945</a>, <a href="/year/1987/">1987</a>, <a href="/year/1994/">1994</a>).</p>
    </div>
  </section>

  <section class="nw-toolbar-wrap" aria-label="Filter and search notable shipwrecks">
    <div class="wrap nw-toolbar">
      <div class="nw-controls-top">
        <div class="nw-search-box">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
          <input id="nwSearch" class="nw-input" type="search" placeholder="Search vessel, sea, year, or disaster (e.g. Titanic, Baltic, 1945)..." autocomplete="off">
        </div>
        <select id="nwEra" class="nw-select" aria-label="Filter by era">
          <option value="all">All historical eras</option>
          <option value="pre1900">Before 1900</option>
          <option value="1900-1938">1900 – 1938 (WWI &amp; Golden Liners)</option>
          <option value="wwii">WWII (1939 – 1945)</option>
          <option value="1946-1999">1946 – 1999</option>
          <option value="2000plus">2000 – Present</option>
        </select>
        <select id="nwSort" class="nw-select" aria-label="Sort wrecks">
          <option value="rank">Sort: Notable Rank</option>
          <option value="deaths">Sort: Casualties (High &rarr; Low)</option>
          <option value="newest">Sort: Newest First</option>
          <option value="oldest">Sort: Oldest First</option>
          <option value="name">Sort: Vessel Name (A &rarr; Z)</option>
        </select>
        <label class="nw-photo-toggle" id="nwPhotoLabel">
          <input type="checkbox" id="nwPhotoOnly">
          <span>Photos only ({with_image_count})</span>
        </label>
      </div>
      <div class="nw-pills-row">
        <div class="nw-pills" role="group" aria-label="Filter by vessel category">
          <button type="button" class="nw-pill is-active" data-cat="all">All <span class="nw-pill__n">{cat_counts['all']}</span></button>
          <button type="button" class="nw-pill" data-cat="ferry">Passenger / Ferry <span class="nw-pill__n">{cat_counts['ferry']}</span></button>
          <button type="button" class="nw-pill" data-cat="military">Military <span class="nw-pill__n">{cat_counts['military']}</span></button>
          <button type="button" class="nw-pill" data-cat="cargo">Cargo / Merchant <span class="nw-pill__n">{cat_counts['cargo']}</span></button>
          <button type="button" class="nw-pill" data-cat="submarine">Submarine <span class="nw-pill__n">{cat_counts['submarine']}</span></button>
          <button type="button" class="nw-pill" data-cat="enviro">Environmental <span class="nw-pill__n">{cat_counts['enviro']}</span></button>
        </div>
        <div class="nw-count-status" id="nwCountStatus">Showing {len(wrecks)} of {len(wrecks)} notable wrecks</div>
      </div>
    </div>
  </section>

  <section class="nw-grid-section" aria-label="Notable shipwreck records">
    <div class="wrap">
      <div class="nw-grid" id="nwGrid">
{cards_html}
      </div>
      <div class="nw-empty" id="nwEmpty">
        <h3>No matching shipwrecks found</h3>
        <p>Try broadening your search keywords or clearing one of the active era/category filters.</p>
        <button type="button" class="nw-reset-btn" id="nwResetBtn">Reset all filters</button>
      </div>
    </div>
  </section>
</main>

<footer class="footer footer--dark footer-columns ground-inverse" aria-labelledby="close-h" style="--h: 2;">
  <div class="wrap">
    <div class="closing__cta close--word">
      <div class="section-head"><h2 id="close-h">Explore all 20,930 wrecks on the 3D globe</h2></div>
      <a class="btn btn--primary btn--xl btn--wide" href="/globe/">Explore globe<svg class="m-arrow" viewBox="0 0 12 12" aria-hidden="true"><path class="m-arrow__stem" d="M1 6h8"/><path class="m-arrow__head" d="M4.5 2.5 8 6l-3.5 3.5"/></svg></a>
    </div>
    <div class="closing__links">
      <div class="grid">
        <div class="span-3 stack-5"><a class="footer__mark" href="/"><span class="mark" data-mark="initial" aria-hidden="true"></span>Wreckship</a></div>
        <div class="span-3 footer__col"><h4>Product</h4><ul><li><a href="/globe/">Globe</a></li><li><a href="/#wreck-graph">Wreck Graph</a></li><li><a href="/explore/">Collections</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Data</h4><ul><li><a href="/wrecks/">Notable wrecks</a></li><li><a href="/year/1912/">By year</a></li><li><a href="/category/military/">By category</a></li><li><a href="/attribution/">Sources</a></li><li><a href="/contribute/">Contribute</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Company</h4><ul><li><a href="/about/">About</a></li><li><a href="/newsletter/">Newsletter</a></li><li><a href="/compare/">Compare</a></li><li><a href="/contact/">Contact</a></li><li><a href="https://github.com/Eshtiaq-a/Wrechship">GitHub</a></li></ul></div>
      </div>
      <div class="footer__legal"><span>&copy; 2026 Wreckship. Open maritime history archive.</span><span><a href="/privacy/">Privacy</a> &nbsp; <a href="/attribution/">Attribution</a> &nbsp; <a href="/cookies/">Cookies</a></span></div>
      <div class="footer__credits">Historical narratives adapted from Wikipedia (CC BY-SA 4.0). Archival vessel photos from Wikimedia Commons (Public Domain / CC).</div>
    </div>
  </div>
</footer>

<script type="module" src="/assets/assets/system.js"></script>
<script type="module" src="/assets/assets/layout/layout.js"></script>
<script>
(function () {{
  const grid = document.getElementById('nwGrid');
  const cards = Array.from(grid.querySelectorAll('.nw-card'));
  const searchEl = document.getElementById('nwSearch');
  const eraEl = document.getElementById('nwEra');
  const sortEl = document.getElementById('nwSort');
  const photoEl = document.getElementById('nwPhotoOnly');
  const photoLabel = document.getElementById('nwPhotoLabel');
  const pills = Array.from(document.querySelectorAll('.nw-pill'));
  const countStatus = document.getElementById('nwCountStatus');
  const emptyEl = document.getElementById('nwEmpty');
  const resetBtn = document.getElementById('nwResetBtn');

  let activeCat = 'all';

  function applyFilters() {{
    const q = (searchEl.value || '').trim().toLowerCase();
    const era = eraEl.value;
    const sortBy = sortEl.value;
    const photoOnly = photoEl.checked;
    photoLabel.classList.toggle('is-on', photoOnly);

    const visible = [];
    for (const c of cards) {{
      const matchCat = activeCat === 'all' || c.dataset.cat === activeCat;
      const matchEra = era === 'all' || c.dataset.era === era;
      const matchPhoto = !photoOnly || c.dataset.photo === '1';
      const matchQ = !q || (c.dataset.search || '').includes(q);
      const show = matchCat && matchEra && matchPhoto && matchQ;
      c.classList.toggle('is-hidden', !show);
      if (show) visible.push(c);
    }}

    visible.sort((a, b) => {{
      if (sortBy === 'deaths') return (Number(b.dataset.deaths) || 0) - (Number(a.dataset.deaths) || 0) || (Number(a.dataset.rank) - Number(b.dataset.rank));
      if (sortBy === 'newest') return (Number(b.dataset.year) || 0) - (Number(a.dataset.year) || 0) || (Number(a.dataset.rank) - Number(b.dataset.rank));
      if (sortBy === 'oldest') return (Number(a.dataset.year) || 9999) - (Number(b.dataset.year) || 9999) || (Number(a.dataset.rank) - Number(b.dataset.rank));
      if (sortBy === 'name') return (a.dataset.name || '').localeCompare(b.dataset.name || '');
      return Number(a.dataset.rank) - Number(b.dataset.rank);
    }});

    const frag = document.createDocumentFragment();
    for (const c of visible) frag.appendChild(c);
    for (const c of cards) if (c.classList.contains('is-hidden')) frag.appendChild(c);
    grid.appendChild(frag);

    countStatus.textContent = `Showing ${{visible.length}} of ${{cards.length}} notable wrecks`;
    emptyEl.classList.toggle('is-show', visible.length === 0);
  }}

  pills.forEach(btn => {{
    btn.addEventListener('click', () => {{
      activeCat = btn.dataset.cat || 'all';
      pills.forEach(p => p.classList.toggle('is-active', p === btn));
      applyFilters();
    }});
  }});

  let _searchTimer = null;
  searchEl.addEventListener('input', () => {{
    clearTimeout(_searchTimer);
    _searchTimer = setTimeout(applyFilters, 80);
  }});
  eraEl.addEventListener('change', applyFilters);
  sortEl.addEventListener('change', applyFilters);
  photoEl.addEventListener('change', applyFilters);

  resetBtn.addEventListener('click', () => {{
    searchEl.value = '';
    eraEl.value = 'all';
    sortEl.value = 'rank';
    photoEl.checked = false;
    activeCat = 'all';
    pills.forEach(p => p.classList.toggle('is-active', p.dataset.cat === 'all'));
    applyFilters();
  }});

  document.addEventListener('click', function (ev) {{
    const a = ev.target && ev.target.closest ? ev.target.closest('a[href^="/wreck/"]') : null;
    if (!a || !window.WreckshipAnalytics) return;
    const m = (a.getAttribute('href') || '').match(/^\\/wreck\\/([^\\/]+)\\/?/);
    window.WreckshipAnalytics.track('directory_to_record_click', {{
      record_slug: m ? m[1] : '',
      referral_class: 'wrecks_directory'
    }});
  }});
}})();
</script>
</body>
</html>
"""

    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Generated {OUT_HTML} ({OUT_HTML.stat().st_size / 1024:.1f} KB) with {len(wrecks)} visual cards!")


if __name__ == "__main__":
    main()
