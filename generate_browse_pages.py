#!/usr/bin/env python3
"""
Generate year and category browse pages for Wreckship with CollectionPage,
ItemList, and BreadcrumbList JSON-LD, canonical slug linking, and healthy
internal navigation.
"""

from __future__ import annotations

import html
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "wrecks_combined.json"
ALIAS_FILE = ROOT / "data" / "seo_aliases.json"
WRECK_DIR = ROOT / "wreck"
BASE_URL = "https://www.wreckship.me"
MAX_CARDS_PER_CATEGORY = 200
MAX_ITEMLIST_JSONLD = 50

CATEGORY_LABELS = {
    "military": "Military",
    "ferry": "Passenger/Ferry",
    "passenger_ferry": "Passenger/Ferry",
    "submarine": "Submarine",
    "submersible": "Submersible",
    "cargo": "Cargo/Merchant",
    "cargo_merchant": "Cargo/Merchant",
    "enviro": "Environmental",
    "environmental": "Environmental",
    "other": "Other Incident",
    "other_maritime_incident": "Other Incident",
    "unknown": "Unknown",
}

CATEGORY_COLORS = {
    "military": "#e8734a",
    "ferry": "#2dd4bf",
    "passenger_ferry": "#2dd4bf",
    "submarine": "#a78bfa",
    "cargo": "#e3b23c",
    "cargo_merchant": "#e3b23c",
    "submersible": "#7c5cbf",
    "enviro": "#c98b4a",
    "environmental": "#c98b4a",
    "other": "#6b9080",
    "other_maritime_incident": "#6b9080",
    "unknown": "#7c93a6",
}

PREFIX_RE = re.compile(
    r"^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|hmnas|rfa|ins|pns|ijn|sms|ssv|sv|rv)\s+",
    re.I,
)


def ascii_fold(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(ch)
    )


def canonical_slugify(name: str) -> str:
    n = ascii_fold(PREFIX_RE.sub("", (name or "").strip().lower()))
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"[\s_]+", "-", n).strip("-")
    n = re.sub(r"-{2,}", "-", n)
    return n[:80] or "wreck"


def load_alias_map() -> dict[str, str]:
    if not ALIAS_FILE.exists():
        return {}
    cfg = json.loads(ALIAS_FILE.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    for g in cfg.get("groups") or []:
        canon = str(g.get("canonical_slug") or "").strip()
        if not canon:
            continue
        for r in g.get("redirect_slugs") or []:
            out[str(r).strip()] = canon
            out[canonical_slugify(str(r).replace("-", " "))] = canon
    return out


def load_deployed_slugs() -> set[str]:
    if not WRECK_DIR.is_dir():
        return set()
    return {
        d.name for d in WRECK_DIR.iterdir()
        if d.is_dir() and (d / "index.html").exists()
    }


def resolve_wreck_slug(name: str, aliases: dict[str, str], deployed: set[str]) -> str | None:
    s = canonical_slugify(name)
    s = aliases.get(s, s)
    if s in deployed:
        return s
    # Fallback: try raw without prefix strip if deployed
    raw = ascii_fold((name or "").strip().lower())
    raw = re.sub(r"[^\w\s\-]", "", raw)
    raw = re.sub(r"[\s_]+", "-", raw).strip("-")[:80]
    raw = aliases.get(raw, raw)
    if raw in deployed:
        return raw
    return None


def parse_year(date_str) -> int | None:
    if not date_str:
        return None
    match = re.search(r"\b(1[6-9]\d{2}|20\d{2})\b", str(date_str))
    return int(match.group()) if match else None


def deaths_num(deaths) -> int:
    try:
        return int(deaths)
    except (ValueError, TypeError):
        return 0


def format_deaths(deaths) -> str:
    if deaths is None or deaths == "" or deaths == "Unknown":
        return "Unknown"
    try:
        val = int(deaths)
        if val > 1000:
            return f"{val:,}+"
        return str(val)
    except (ValueError, TypeError):
        return str(deaths)


def get_category_label(cls: str) -> str:
    return CATEGORY_LABELS.get(cls, cls.title())


def get_category_color(cls: str) -> str:
    return CATEGORY_COLORS.get(cls, CATEGORY_COLORS["unknown"])


def esc(text: str) -> str:
    return html.escape(str(text or ""), quote=True)


def get_page_header(title: str, description: str, canonical_url: str, json_ld: dict,
                    og_image: str = f"{BASE_URL}/assets/social/og-default.png") -> str:
    ld_json = json.dumps(json_ld, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'''<!doctype html>
<html lang="en" data-type="software" data-radius="sharp" data-ground="sky" data-buttons="solid" data-motion>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)} | Wreckship</title>
<meta name="description" content="{esc(description)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Wreckship">
<meta property="og:locale" content="en_US">
<meta property="og:url" content="{esc(canonical_url)}">
<meta property="og:title" content="{esc(title)} | Wreckship">
<meta property="og:description" content="{esc(description)}">
<meta property="og:image" content="{esc(og_image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(title)} on Wreckship">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)} | Wreckship">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(og_image)}">
<link rel="canonical" href="{esc(canonical_url)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="icon" href="/assets/icons/mark-initial.svg" type="image/svg+xml">
<meta name="theme-color" content="#0a0d14">
<meta name="site-kind" content="software">
<meta name="page-type" content="software">
<script type="application/ld+json">
{ld_json}
</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Funnel+Display:wght@400..700&family=Funnel+Sans:wght@400..600&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/assets/system.css">
<link rel="stylesheet" href="/assets/assets/ui/cards.css">
<link rel="stylesheet" href="/assets/assets/motion/motion.css">
<link rel="stylesheet" href="/assets/assets/backgrounds/backgrounds.css">
<link rel="stylesheet" href="/assets/assets/layout/layout.css">
<link rel="stylesheet" href="/assets/assets/icons/icon.css">
<script>document.documentElement.classList.add('m-enter');setTimeout(()=>document.documentElement.classList.add('m-enter-done'),700)</script>
<script src="/assets/assets/backgrounds/backgrounds.js"></script>
<script>document.documentElement.classList.add('mo-js');setTimeout(()=>document.documentElement.classList.add('mo-safe'),2500)</script>
<link rel="modulepreload" href="/assets/assets/moments/moments.js">
<link rel="modulepreload" href="/assets/assets/moments/lib.js">
<link rel="modulepreload" href="/assets/assets/moments/cursor-spotlight/moment.js">
<link rel="modulepreload" href="/assets/assets/moments/counter-rolls/moment.js">
</head>
<body>
<a href="#main-content" class="skip-link">Skip to main content</a>

<header class="nav">
  <div class="wrap nav__bar">
    <a class="nav__logo" href="/"><span class="mark" data-mark="initial" aria-hidden="true"></span>Wreckship</a>
    <nav class="nav__links" aria-label="Main">
      <div class="nav__item">
        <a class="nav__link" href="/explore/">Explore <svg class="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
        <div class="nav__menu">
          <div class="wrap grid">
            <div class="menu-col span-3">
              <p class="t-label">Explore</p>
              <a href="/globe/">Globe<span>Interactive 3D map of all wrecks</span></a>
              <a href="/wrecks/">Notable Wrecks<span>Curated directory of major disasters</span></a>
              <a href="/explore/">Collections<span>Wartime themes &amp; vessel categories</span></a>
            </div>
            <div class="menu-col span-3">
              <p class="t-label">Developers</p>
              <a href="/api/">API Docs<span>GeoJSON, CSV, KML &amp; GPX endpoints</span></a>
              <a href="/attribution/">Sources<span>EMODnet, Wikipedia &amp; archives</span></a>
              <a href="/contribute/">Contribute<span>Submit corrections &amp; citations</span></a>
            </div>
            <a class="menu-card span-3 start-10" href="/about/">
              <div class="panel"><img class="frame__img" src="/assets/photos/maritime-researcher.jpg" alt="Researcher analyzing wreck data on screen" loading="lazy"></div>
              <span class="t-card">About Wreckship</span>
              <span class="t-small muted">Our mission &amp; methodology</span>
            </a>
          </div>
        </div>
      </div>
      <div class="nav__item"><a class="nav__link" href="/wrecks/">Wrecks</a></div>
      <div class="nav__item"><a class="nav__link" href="/api/">API</a></div>
      <div class="nav__item"><a class="nav__link" href="/about/">About</a></div>
    </nav>
    <div class="nav__actions">
      <a class="btn btn--primary" href="/globe/">Explore globe</a>
    </div>
    <button class="nav__toggle" type="button" aria-expanded="false" aria-label="Menu"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5h14M2 13h14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg></button>
  </div>
</header>

<main id="main-content">
'''


def get_page_footer() -> str:
    return '''</main>

<footer class="footer footer--dark footer-columns ground-inverse" aria-labelledby="close-h" style="--h: 2;">
  <div class="wrap">
    <div class="closing__cta close--word">
      <div class="section-head"><h2 id="close-h">Explore 20,930 wrecks on the globe</h2></div>
      <a class="btn btn--primary btn--xl btn--wide" href="/globe/">Explore globe<svg class="m-arrow" viewBox="0 0 12 12" aria-hidden="true"><path class="m-arrow__stem" d="M1 6h8"/><path class="m-arrow__head" d="M4.5 2.5 8 6l-3.5 3.5"/></svg></a>
    </div>
    <div class="closing__links">
      <div class="grid">
        <div class="span-6 stack-5"><a class="footer__mark" href="/"><span class="mark" data-mark="initial" aria-hidden="true"></span>Wreckship</a></div>
        <div class="span-3 start-7 footer__col"><h4>Product</h4><ul><li><a href="/globe/">Globe</a></li><li><a href="/wrecks/">Notable Wrecks</a></li><li><a href="/explore/">Collections</a></li><li><a href="/api/">API &amp; Exports</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Data</h4><ul><li><a href="/category/ferry/">Passenger/Ferry</a></li><li><a href="/category/military/">Military</a></li><li><a href="/category/submarine/">Submarines</a></li><li><a href="/year/1912/">By Year</a></li><li><a href="/attribution/">Sources</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Company</h4><ul><li><a href="/about/">About</a></li><li><a href="/contribute/">Contribute</a></li><li><a href="/compare/">Compare</a></li><li><a href="/contact/">Contact</a></li><li><a href="https://github.com/Eshtiaq-a/Wrechship">GitHub</a></li></ul></div>
      </div>
      <div class="footer__legal"><span>&copy; 2026 Wreckship.</span><span><a href="/privacy/">Privacy</a> &nbsp; <a href="/attribution/">Attribution</a> &nbsp; <a href="/cookies/">Cookies</a></span></div>
      <div class="footer__credits">Globe: Three.js. Wreck data: EMODnet, Wikipedia, Wikidata, public maritime archives.</div>
    </div>
  </div>
</footer>

<script type="module" src="/assets/assets/system.js"></script>
<script type="module" src="/assets/assets/layout/layout.js"></script>
<script defer src="/analytics.js"></script>
</body>
</html>
'''


def build_collection_jsonld(canonical: str, name: str, description: str,
                            items: list[tuple[str, str]], total_count: int,
                            breadcrumb_parent: tuple[str, str], current_label: str) -> dict:
    item_elements = [
        {
            "@type": "ListItem",
            "position": idx,
            "name": item_name,
            "url": f"{BASE_URL}/wreck/{item_slug}/",
        }
        for idx, (item_name, item_slug) in enumerate(items[:MAX_ITEMLIST_JSONLD], start=1)
    ]
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": f"{canonical}#page",
                "url": canonical,
                "name": name,
                "description": description,
                "isPartOf": {"@id": f"{BASE_URL}/#site"},
                "mainEntity": {
                    "@type": "ItemList",
                    "numberOfItems": total_count,
                    "itemListElement": item_elements,
                },
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
                    {"@type": "ListItem", "position": 2, "name": breadcrumb_parent[0], "item": f"{BASE_URL}{breadcrumb_parent[1]}"},
                    {"@type": "ListItem", "position": 3, "name": current_label, "item": canonical},
                ],
            },
        ],
    }


def generate_year_pages(wrecks: list[dict], aliases: dict[str, str], deployed: set[str]) -> None:
    years = sorted(set(parse_year(w.get("date", "")) for w in wrecks if parse_year(w.get("date", ""))))

    for idx, year in enumerate(years):
        year_wrecks = [
            w for w in wrecks
            if parse_year(w.get("date", "")) == year
            and w.get("name")
            and w["name"].strip().lower() != "unknown"
        ]
        year_wrecks.sort(key=lambda w: (-deaths_num(w.get("deaths")), w.get("name", "")))

        year_dir = ROOT / "year" / str(year)
        year_dir.mkdir(parents=True, exist_ok=True)

        total_casualties = sum(deaths_num(w.get("deaths")) for w in year_wrecks)
        linked_items: list[tuple[str, str]] = []
        cards_html: list[str] = []

        for wreck in year_wrecks:
            name = wreck.get("name", "Unknown")
            slug = resolve_wreck_slug(name, aliases, deployed)
            cls = wreck.get("cls", "other")
            sea = wreck.get("sea", "Maritime location")
            deaths = format_deaths(wreck.get("deaths", ""))
            color = get_category_color(cls)
            if slug:
                linked_items.append((name, slug))
                cards_html.append(f'''          <a href="/wreck/{slug}/" class="card card--row card--open span-6" style="border-left: 4px solid {color};">
            <div class="card__ico" style="width: 12px; height: 12px; border-radius: 3px; background: {color};"></div>
            <div style="flex: 1; min-width: 0;">
              <h3 style="margin: 0 0 4px; font-size: 16px;">{esc(name)}</h3>
              <p class="t-small muted" style="margin: 0;">{esc(deaths)} casualties &bull; {esc(sea)}</p>
            </div>
            <svg class="card__arrow" viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M3 3l6 6-6 6"/></svg>
          </a>\n''')
            else:
                cards_html.append(f'''          <article class="card card--row card--open span-6" style="border-left: 4px solid {color};">
            <div class="card__ico" style="width: 12px; height: 12px; border-radius: 3px; background: {color};"></div>
            <div style="flex: 1; min-width: 0;">
              <h3 style="margin: 0 0 4px; font-size: 16px;">{esc(name)}</h3>
              <p class="t-small muted" style="margin: 0;">{esc(deaths)} casualties &bull; {esc(sea)}</p>
            </div>
          </article>\n''')

        top_names = ", ".join(w.get("name", "") for w in year_wrecks[:3] if w.get("name"))
        title = f"{year} Maritime Disasters & Shipwrecks"
        description = (
            f"Explore {len(year_wrecks)} documented shipwrecks and maritime disasters in {year}"
            + (f", including {top_names}" if top_names else "")
            + ". Inspect coordinates, recorded casualties, and historical sources on Wreckship."
        )[:165]
        canonical = f"{BASE_URL}/year/{year}/"
        json_ld = build_collection_jsonld(
            canonical, title, description, linked_items, len(year_wrecks),
            ("Explore", "/explore/"), f"{year} Disasters"
        )

        prev_link = f'<a class="btn btn--secondary" href="/year/{years[idx - 1]}/">&larr; {years[idx - 1]}</a>' if idx > 0 else ""
        next_link = f'<a class="btn btn--secondary" href="/year/{years[idx + 1]}/">{years[idx + 1]} &rarr;</a>' if idx < len(years) - 1 else ""

        html_parts = [get_page_header(title, description, canonical, json_ld)]
        html_parts.append(f'''
  <!-- HERO -->
  <section class="hero hero--centred" data-enter aria-labelledby="hero-h" data-moment="cursor-spotlight" data-moment-opts='{{"radius": 0.4}}'>
    <div class="wrap"><div class="hero-text">
      <div class="hero__c">
        <nav class="breadcrumbs" aria-label="Breadcrumb" style="margin-bottom: 14px; font-size: 14px; color: var(--p-muted);">
          <a href="/">Home</a> / <a href="/explore/">Explore</a> / <span aria-current="page" style="color: var(--p-ink);">{year}</span>
        </nav>
        <a class="pill" href="#proof"><span>{len(year_wrecks)} wrecks in {year}</span><span class="muted">1742–2024</span></a>
        <h1 id="hero-h"><span class="ly-mark" aria-hidden="true"></span> Maritime Disasters in {year}</h1>
        <p class="hero__lead" style="color: var(--p-ink);">{len(year_wrecks)} documented shipwrecks and maritime incidents from {year} with coordinates, recorded casualties ({total_casualties:,}), and source citations.</p>
        <div class="btn-row">
          <a class="btn btn--primary" href="/globe/">Explore on globe</a>
          {prev_link}
          {next_link}
        </div>
      </div>
    </div></div>
  </section>

  <!-- WRECK LIST -->
  <section class="section g2 bg-topglow" id="wrecks" aria-labelledby="wrecks-h">
    <div class="wrap">
      <div class="group">
        <div class="section-head">
          <h2 id="wrecks-h">Incidents in {year}. <span class="muted">{len(year_wrecks)} wrecks documented.</span></h2>
        </div>
        <div class="grid">
{''.join(cards_html)}        </div>
      </div>
    </div>
  </section>

  <!-- STATS -->
  <section class="section bg-deep" id="proof" aria-labelledby="proof-h">
    <div class="wrap">
      <div class="section-head section-head--center">
        <h2 id="proof-h">Year Summary. <span class="muted">The numbers at a glance.</span></h2>
      </div>
      <div class="grid" data-moment="counter-rolls">
        <article class="card card--row card--open span-3">
          <strong class="t-stat" data-m-count>{len(year_wrecks)}</strong>
          <p>Wrecks documented</p>
        </article>
        <article class="card card--row card--open span-3">
          <strong class="t-stat" data-m-count>{total_casualties:,}</strong>
          <p>Total casualties (reported)</p>
        </article>
        <article class="card card--row card--open span-3">
          <strong class="t-stat" data-m-count>{len(set(w.get('cls') for w in year_wrecks if w.get('cls')))}</strong>
          <p>Vessel categories</p>
        </article>
        <article class="card card--row card--open span-3">
          <strong class="t-stat" data-m-count>{len(set(w.get('sea') for w in year_wrecks if w.get('sea')))}</strong>
          <p>Bodies of water</p>
        </article>
      </div>
    </div>
  </section>
''')
        html_parts.append(get_page_footer())
        (year_dir / "index.html").write_text("".join(html_parts), encoding="utf-8")

    print(f"Generated {len(years)} year browse pages")


def generate_category_pages(wrecks: list[dict], aliases: dict[str, str], deployed: set[str]) -> None:
    categories = sorted(set(w.get("cls", "") for w in wrecks if w.get("cls")))

    for cls in categories:
        cat_wrecks = [
            w for w in wrecks
            if w.get("cls") == cls
            and w.get("name")
            and w["name"].strip().lower() != "unknown"
        ]
        # Sort by casualties desc, then year desc, so the most notable records lead
        cat_wrecks.sort(key=lambda w: (-deaths_num(w.get("deaths")), -(parse_year(w.get("date", "")) or 0), w.get("name", "")))

        cat_dir = ROOT / "category" / cls
        cat_dir.mkdir(parents=True, exist_ok=True)

        label = get_category_label(cls)
        color = get_category_color(cls)
        total_casualties = sum(deaths_num(w.get("deaths")) for w in cat_wrecks)
        years_span = sorted(set(parse_year(w.get("date", "")) for w in cat_wrecks if parse_year(w.get("date", ""))))

        display_wrecks = cat_wrecks[:MAX_CARDS_PER_CATEGORY]
        linked_items: list[tuple[str, str]] = []
        cards_html: list[str] = []

        for wreck in display_wrecks:
            name = wreck.get("name", "Unknown")
            slug = resolve_wreck_slug(name, aliases, deployed)
            sea = wreck.get("sea", "Maritime location")
            deaths = format_deaths(wreck.get("deaths", ""))
            year = parse_year(wreck.get("date", "")) or "Date unknown"
            if slug:
                linked_items.append((name, slug))
                cards_html.append(f'''          <a href="/wreck/{slug}/" class="card card--row card--open span-6" style="border-left: 4px solid {color};">
            <div class="card__ico" style="width: 12px; height: 12px; border-radius: 3px; background: {color};"></div>
            <div style="flex: 1; min-width: 0;">
              <h3 style="margin: 0 0 4px; font-size: 16px;">{esc(name)}</h3>
              <p class="t-small muted" style="margin: 0;">{esc(str(year))} &bull; {esc(deaths)} casualties &bull; {esc(sea)}</p>
            </div>
            <svg class="card__arrow" viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M3 3l6 6-6 6"/></svg>
          </a>\n''')
            else:
                cards_html.append(f'''          <article class="card card--row card--open span-6" style="border-left: 4px solid {color};">
            <div class="card__ico" style="width: 12px; height: 12px; border-radius: 3px; background: {color};"></div>
            <div style="flex: 1; min-width: 0;">
              <h3 style="margin: 0 0 4px; font-size: 16px;">{esc(name)}</h3>
              <p class="t-small muted" style="margin: 0;">{esc(str(year))} &bull; {esc(deaths)} casualties &bull; {esc(sea)}</p>
            </div>
          </article>\n''')

        title = f"{label} Shipwrecks & Maritime Disasters"
        span_text = f" ({years_span[0]}–{years_span[-1]})" if years_span else ""
        description = (
            f"Browse {len(cat_wrecks):,} documented {label.lower()} shipwrecks and maritime incidents{span_text}. "
            f"Inspect coordinates, recorded casualties, and archival sources on Wreckship."
        )[:165]
        canonical = f"{BASE_URL}/category/{cls}/"
        json_ld = build_collection_jsonld(
            canonical, title, description, linked_items, len(cat_wrecks),
            ("Explore", "/explore/"), f"{label} Shipwrecks"
        )

        sibling_links = " &middot; ".join(
            f'<a href="/category/{c}/" style="color: var(--p-accent);">{esc(get_category_label(c))}</a>'
            for c in categories if c != cls
        )
        truncation_note = (
            f'<p style="margin-top: 24px; color: var(--p-muted); font-size: 14px;">Showing the {len(display_wrecks)} most notable records of {len(cat_wrecks):,} total {label.lower()} incidents. Open the <a href="/globe/" style="color: var(--p-accent);">interactive 3D globe</a> to filter all {len(cat_wrecks):,} records by region and year.</p>'
            if len(cat_wrecks) > len(display_wrecks)
            else ""
        )

        html_parts = [get_page_header(title, description, canonical, json_ld)]
        html_parts.append(f'''
  <!-- HERO -->
  <section class="hero hero--centred" data-enter aria-labelledby="hero-h" data-moment="cursor-spotlight" data-moment-opts='{{"radius": 0.4}}'>
    <div class="wrap"><div class="hero-text">
      <div class="hero__c">
        <nav class="breadcrumbs" aria-label="Breadcrumb" style="margin-bottom: 14px; font-size: 14px; color: var(--p-muted);">
          <a href="/">Home</a> / <a href="/explore/">Explore</a> / <span aria-current="page" style="color: var(--p-ink);">{esc(label)}</span>
        </nav>
        <a class="pill" href="#proof"><span>{len(cat_wrecks):,} {esc(label.lower())} wrecks</span><span class="muted">{years_span[0] if years_span else ''}–{years_span[-1] if years_span else ''}</span></a>
        <h1 id="hero-h"><span class="ly-mark" aria-hidden="true" style="--mark-color: {color};"></span> {esc(label)} Shipwrecks</h1>
        <p class="hero__lead" style="color: var(--p-ink);">{len(cat_wrecks):,} documented {esc(label.lower())} shipwrecks and maritime incidents across all recorded years, with coordinates, casualty figures, and archival sources.</p>
        <div class="btn-row"><a class="btn btn--primary" href="/globe/">Explore on globe</a><a class="btn btn--secondary" href="/explore/">All collections</a></div>
        <p style="margin-top: 16px; font-size: 14px; color: var(--p-muted);">Other categories: {sibling_links}</p>
      </div>
    </div></div>
  </section>

  <!-- WRECK LIST -->
  <section class="section g2 bg-topglow" id="wrecks" aria-labelledby="wrecks-h">
    <div class="wrap">
      <div class="group">
        <div class="section-head">
          <h2 id="wrecks-h">Notable {esc(label)} Incidents. <span class="muted">{len(cat_wrecks):,} wrecks documented.</span></h2>
        </div>
        <div class="grid">
{''.join(cards_html)}        </div>
        {truncation_note}
      </div>
    </div>
  </section>

  <!-- STATS -->
  <section class="section bg-deep" id="proof" aria-labelledby="proof-h">
    <div class="wrap">
      <div class="section-head section-head--center">
        <h2 id="proof-h">Category Summary. <span class="muted">The numbers at a glance.</span></h2>
      </div>
      <div class="grid" data-moment="counter-rolls">
        <article class="card card--row card--open span-3">
          <strong class="t-stat" data-m-count>{len(cat_wrecks)}</strong>
          <p>Wrecks documented</p>
        </article>
        <article class="card card--row card--open span-3">
          <strong class="t-stat" data-m-count>{total_casualties:,}</strong>
          <p>Total casualties (reported)</p>
        </article>
        <article class="card card--row card--open span-3">
          <strong class="t-stat" data-m-count>{years_span[0] if years_span else '?'}</strong>
          <p>Earliest year</p>
        </article>
        <article class="card card--row card--open span-3">
          <strong class="t-stat" data-m-count>{years_span[-1] if years_span else '?'}</strong>
          <p>Latest year</p>
        </article>
      </div>
    </div>
  </section>
''')
        html_parts.append(get_page_footer())
        (cat_dir / "index.html").write_text("".join(html_parts), encoding="utf-8")

    print(f"Generated {len(categories)} category browse pages")


if __name__ == "__main__":
    wrecks = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    aliases = load_alias_map()
    deployed = load_deployed_slugs()
    print(f"Loaded {len(wrecks)} wrecks ({len(deployed)} deployed static slugs, {len(aliases)} alias mappings)")
    generate_year_pages(wrecks, aliases, deployed)
    generate_category_pages(wrecks, aliases, deployed)
    print("Done!")
