#!/usr/bin/env python3
"""
Generate year and category browse pages for Wreckship using design-taste-frontend style.
"""

import json
from pathlib import Path

DATA_FILE = Path("data/wrecks_combined.json")
BASE_URL = "https://www.wreckship.me"

# Category labels matching design-taste-frontend
CATEGORY_LABELS = {
    "military": "Military",
    "passenger_ferry": "Passenger/Ferry",
    "submarine": "Submarine",
    "submersible": "Submersible",
    "cargo_merchant": "Cargo/Merchant",
    "environmental": "Environmental",
    "other_maritime_incident": "Other Incident",
    "unknown": "Unknown",
}

CATEGORY_COLORS = {
    "military": "#e8734a",
    "passenger_ferry": "#2dd4bf",
    "submarine": "#a78bfa",
    "cargo_merchant": "#e3b23c",
    "submersible": "#7c5cbf",
    "environmental": "#c98b4a",
    "other_maritime_incident": "#6b9080",
    "unknown": "#7c93a6",
}

def slugify(text):
    import re
    if not text:
        return "unknown"
    text = text.lower()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_-]+', '-', text)
    return text.strip('-')

def parse_year(date_str):
    import re
    if not date_str:
        return None
    match = re.search(r'\b(19|20)\d{2}\b', str(date_str))
    return int(match.group()) if match else None

def format_deaths(deaths):
    if not deaths or deaths == "Unknown":
        return "Unknown"
    try:
        val = int(deaths)
        if val > 1000:
            return f"{val:,}+"
        return str(val)
    except (ValueError, TypeError):
        return str(deaths)

def get_category_label(cls):
    return CATEGORY_LABELS.get(cls, cls.title())

def get_category_color(cls):
    return CATEGORY_COLORS.get(cls, CATEGORY_COLORS["unknown"])

# Base HTML template matching design-taste-frontend
def get_page_header(title, description, canonical_url, og_image=f"{BASE_URL}/assets/social/og-default.png"):
    return f'''<!doctype html>
<!-- Wreckship Browse — design-taste-frontend rebuild
type: software (data list)
deal: hero centred, nav nav-mega, footer footer-columns, rhythm dark-band, buttons solid, mark initial
palette: blue-black-cornflower (dark ocean bg #0a0d14, teal accent #5ab9fc)
type: funnel (Funnel Display / Funnel Sans + DM Mono)
moments: cursor-spotlight (hero), counter-rolls (stats)
page-kind: browse
-->
<html lang="en" data-type="software" data-radius="sharp" data-ground="sky" data-buttons="solid" data-motion>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title} | Wreckship</title>
<meta name="description" content="{description}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Wreckship">
<meta property="og:locale" content="en_US">
<meta property="og:url" content="{canonical_url}">
<meta property="og:title" content="{title} | Wreckship">
<meta property="og:description" content="{description}">
<meta property="og:image" content="{og_image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title} | Wreckship">
<meta name="twitter:description" content="{description}">
<meta name="twitter:image" content="{og_image}">
<link rel="canonical" href="{canonical_url}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="icon" href="/assets/icons/mark-initial.svg" type="image/svg+xml">
<meta name="theme-color" content="#0a0d14">
<meta name="site-kind" content="software">
<meta name="page-type" content="software">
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
        <a class="nav__link" href="#product">Product <svg class="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
        <div class="nav__menu">
          <div class="wrap grid">
            <div class="menu-col span-3">
              <p class="t-label">Explore</p>
              <a href="/globe/">Globe<span>Interactive 3D map of all wrecks</span></a>
              <a href="#product">Search<span>Filter by name, year, category</span></a>
              <a href="#product">Categories<span>40 vessel types</span></a>
            </div>
            <div class="menu-col span-3">
              <p class="t-label">Developers</p>
              <a href="#product">API<span>REST, sub-100ms, GeoJSON</span></a>
              <a href="#product">Exports<span>JSON, CSV, KML, GPX</span></a>
              <a href="#product">Docs<span>OpenAPI spec &amp; examples</span></a>
            </div>
            <a class="menu-card span-3 start-10" href="/about/">
              <div class="panel"><img class="frame__img" src="/assets/photos/maritime-researcher.jpg" alt="Researcher analyzing wreck data on screen" loading="lazy"></div>
              <span class="t-card">About Wreckship</span>
              <span class="t-small muted">Our mission &amp; team</span>
            </a>
          </div>
        </div>
      </div>
      <div class="nav__item"><a class="nav__link" href="#proof">Data</a></div>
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

def get_page_footer():
    return '''</main>

<footer class="footer footer--dark footer-columns ground-inverse" aria-labelledby="close-h" style="--h: 2;">
  <div class="wrap">
    <div class="closing__cta close--word">
      <div class="section-head"><h2 id="close-h">Explore 5,566 wrecks on the globe</h2></div>
      <a class="btn btn--primary btn--xl btn--wide" href="/globe/">Explore globe<svg class="m-arrow" viewBox="0 0 12 12" aria-hidden="true"><path class="m-arrow__stem" d="M1 6h8"/><path class="m-arrow__head" d="M4.5 2.5 8 6l-3.5 3.5"/></svg></a>
    </div>
    <div class="closing__links">
      <div class="grid">
        <div class="span-6 stack-5"><a class="footer__mark" href="/"><span class="mark" data-mark="initial" aria-hidden="true"></span>Wreckship</a></div>
        <div class="span-3 start-7 footer__col"><h4>Product</h4><ul><li><a href="/globe/">Globe</a></li><li><a href="#product">Search</a></li><li><a href="#product">API</a></li><li><a href="#product">Exports</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Data</h4><ul><li><a href="/wrecks/">All wrecks</a></li><li><a href="/year/">By year</a></li><li><a href="/category/">By category</a></li><li><a href="/sources/">Sources</a></li><li><a href="/contribute/">Contribute</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Company</h4><ul><li><a href="/about/">About</a></li><li><a href="/blog/">Blog</a></li><li><a href="/careers/">Careers</a></li><li><a href="/contact/">Contact</a></li><li><a href="https://github.com/wreckship">GitHub</a></ul></div>
      </div>
      <div class="footer__legal"><span>&copy; 2026 Wreckship. San Francisco, SOMA.</span><span><a href="/privacy/">Privacy</a> &nbsp; <a href="/terms/">Terms</a> &nbsp; <a href="/cookies/">Cookies</a></span></div>
      <div class="footer__credits">Globe: Three.js. Wreck photos: Wikipedia, Wikidata, public archives. Stand-in photos: Unsplash, Wikimedia.</div>
    </div>
  </div>
</footer>

<script type="module" src="/assets/assets/system.js"></script>
<script type="module" src="/assets/assets/layout/layout.js"></script>
<script defer src="/analytics.js"></script>
</body>
</html>
'''

def generate_year_pages(wrecks):
    """Generate year browse pages."""
    years = sorted(set(parse_year(w.get('date', '')) for w in wrecks if parse_year(w.get('date', ''))))
    
    for year in years:
        year_wrecks = [w for w in wrecks if parse_year(w.get('date', '')) == year and w.get('name') and w['name'].strip().lower() != 'unknown']
        
        year_dir = Path('year') / str(year)
        year_dir.mkdir(parents=True, exist_ok=True)
        
        year_wrecks.sort(key=lambda w: w.get('name', ''))
        
        title = f"{year} Maritime Disasters"
        description = f"Browse {len(year_wrecks)} shipwrecks and maritime incidents that occurred in {year}. Explore locations, casualties, and historical details."
        canonical = f"{BASE_URL}/year/{year}/"
        
        html_parts = [get_page_header(title, description, canonical)]
        
        # Hero section
        html_parts.append(f'''
  <!-- HERO -->
  <section class="hero hero--centred" data-enter aria-labelledby="hero-h" data-moment="cursor-spotlight" data-moment-opts='{{"radius": 0.4}}'>
    <div class="wrap"><div class="hero-text">
      <div class="hero__c">
        <a class="pill" href="#proof"><span>{len(year_wrecks)} wrecks in {year}</span><span class="muted">1742–2024</span></a>
        <h1 id="hero-h"><span class="ly-mark" aria-hidden="true"></span> Maritime Disasters in {year}</h1>
        <p class="hero__lead" style="color: var(--p-ink);">{len(year_wrecks)} shipwrecks and incidents documented in our catalogue for this year.</p>
        <div class="btn-row"><a class="btn btn--primary" href="/globe/">Explore on globe</a></div>
      </div>
      <div class="hero__window" role="img" aria-label="Year {year} wreck distribution">
        <div class="ly-piece" aria-hidden="true" style="background: radial-gradient(ellipse at center, #1a2a3a 0%, #0a0d14 70%); border-radius: var(--r-lg); min-height: 300px; display: flex; align-items: center; justify-content: center;">
          <svg viewBox="0 0 120 120" width="120" height="120" fill="none" stroke="var(--p-accent)" stroke-width="1.5" opacity="0.3" aria-hidden="true">
            <circle cx="60" cy="60" r="50"/>
            <path d="M60 10v12M60 98v12M10 60h12M98 60h12"/>
          </svg>
        </div>
      </div>
    </div></div>
  </section>
''')
        
        # Wreck list section
        html_parts.append(f'''
  <!-- WRECK LIST -->
  <section class="section g2 bg-topglow" id="wrecks" aria-labelledby="wrecks-h">
    <div class="wrap">
      <div class="group">
        <div class="section-head">
          <h2 id="wrecks-h">Incidents. <span class="muted">{len(year_wrecks)} wrecks documented.</span></h2>
        </div>
        <div class="grid">
''')
        
        # Show all wrecks for the year (not just 50)
        for wreck in year_wrecks:
            name = wreck.get('name', 'Unknown')
            wreck_slug = slugify(name)
            cls = wreck.get('cls', 'other')
            sea = wreck.get('sea', 'Unknown location')
            deaths = format_deaths(wreck.get('deaths', ''))
            color = get_category_color(cls)
            
            html_parts.append(f'''          <a href="/wreck/{wreck_slug}/" class="card card--row card--open span-6" style="border-left: 4px solid {color};">
            <div class="card__ico" style="width: 12px; height: 12px; border-radius: 3px; background: {color};"></div>
            <div style="flex: 1; min-width: 0;">
              <h3 style="margin: 0 0 4px; font-size: 16px;">{name}</h3>
              <p class="t-small muted" style="margin: 0;">{deaths} casualties • {sea}</p>
            </div>
            <svg class="card__arrow" viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M3 3l6 6-6 6"/></svg>
          </a>
''')
        
        html_parts.append('''        </div>
      </div>
    </div>
  </section>
''')
        
        # Stats section
        total_casualties = sum(int(w.get('deaths', 0)) for w in year_wrecks if w.get('deaths') and str(w.get('deaths')).isdigit())
        html_parts.append(f'''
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
        
        with open(year_dir / "index.html", 'w') as f:
            f.write(''.join(html_parts))
    
    print(f"Generated {len(years)} year browse pages")

def generate_category_pages(wrecks):
    """Generate category browse pages."""
    categories = set(w.get('cls', '') for w in wrecks if w.get('cls'))
    
    for cls in categories:
        cat_wrecks = [w for w in wrecks if w.get('cls') == cls and w.get('name') and w['name'].strip().lower() != 'unknown']
        
        cat_dir = Path('category') / cls
        cat_dir.mkdir(parents=True, exist_ok=True)
        
        label = get_category_label(cls)
        color = get_category_color(cls)
        
        cat_wrecks.sort(key=lambda w: parse_year(w.get('date', '')) or 0)
        
        title = f"{label} Shipwrecks"
        description = f"Browse {len(cat_wrecks)} {label.lower()} shipwrecks and maritime incidents. Explore locations, casualties, and historical details."
        canonical = f"{BASE_URL}/category/{cls}/"
        
        html_parts = [get_page_header(title, description, canonical)]
        
        # Hero section
        html_parts.append(f'''
  <!-- HERO -->
  <section class="hero hero--centred" data-enter aria-labelledby="hero-h" data-moment="cursor-spotlight" data-moment-opts='{{"radius": 0.4}}'>
    <div class="wrap"><div class="hero-text">
      <div class="hero__c">
        <a class="pill" href="#proof"><span>{len(cat_wrecks)} {label.lower()} wrecks</span><span class="muted">All years</span></a>
        <h1 id="hero-h"><span class="ly-mark" aria-hidden="true" style="--mark-color: {color};"></span> {label} Shipwrecks</h1>
        <p class="hero__lead" style="color: var(--p-ink);">{len(cat_wrecks)} incidents in this category across all documented years.</p>
        <div class="btn-row"><a class="btn btn--primary" href="/globe/">Explore on globe</a></div>
      </div>
      <div class="hero__window" role="img" aria-label="{label} wreck distribution">
        <div class="ly-piece" aria-hidden="true" style="background: radial-gradient(ellipse at center, {color}22 0%, #0a0d14 70%); border-radius: var(--r-lg); min-height: 300px; display: flex; align-items: center; justify-content: center;">
          <svg viewBox="0 0 120 120" width="120" height="120" fill="none" stroke="{color}" stroke-width="1.5" opacity="0.3" aria-hidden="true">
            <circle cx="60" cy="60" r="50"/>
            <path d="M60 10v12M60 98v12M10 60h12M98 60h12"/>
          </svg>
        </div>
      </div>
    </div></div>
  </section>
''')
        
        # Wreck list section
        html_parts.append(f'''
  <!-- WRECK LIST -->
  <section class="section g2 bg-topglow" id="wrecks" aria-labelledby="wrecks-h">
    <div class="wrap">
      <div class="group">
        <div class="section-head">
          <h2 id="wrecks-h">Incidents. <span class="muted">{len(cat_wrecks)} wrecks documented.</span></h2>
        </div>
        <div class="grid">
''')
        
        for wreck in cat_wrecks:
            name = wreck.get('name', 'Unknown')
            wreck_slug = slugify(name)
            sea = wreck.get('sea', 'Unknown location')
            deaths = format_deaths(wreck.get('deaths', ''))
            year = parse_year(wreck.get('date', '')) or '?'
            
            html_parts.append(f'''          <a href="/wreck/{wreck_slug}/" class="card card--row card--open span-6" style="border-left: 4px solid {color};">
            <div class="card__ico" style="width: 12px; height: 12px; border-radius: 3px; background: {color};"></div>
            <div style="flex: 1; min-width: 0;">
              <h3 style="margin: 0 0 4px; font-size: 16px;">{name}</h3>
              <p class="t-small muted" style="margin: 0;">{year} • {deaths} casualties • {sea}</p>
            </div>
            <svg class="card__arrow" viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M3 3l6 6-6 6"/></svg>
          </a>
''')
        
        html_parts.append('''        </div>
      </div>
    </div>
  </section>
''')
        
        # Stats section
        total_casualties = sum(int(w.get('deaths', 0)) for w in cat_wrecks if w.get('deaths') and str(w.get('deaths')).isdigit())
        years_span = sorted(set(parse_year(w.get('date', '')) for w in cat_wrecks if parse_year(w.get('date', ''))))
        html_parts.append(f'''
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
        
        with open(cat_dir / "index.html", 'w') as f:
            f.write(''.join(html_parts))
    
    print(f"Generated {len(categories)} category browse pages")

if __name__ == "__main__":
    with open(DATA_FILE) as f:
        wrecks = json.load(f)
    
    print(f"Loaded {len(wrecks)} wrecks")
    generate_year_pages(wrecks)
    generate_category_pages(wrecks)
    print("Done!")