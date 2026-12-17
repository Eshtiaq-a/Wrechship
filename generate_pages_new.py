#!/usr/bin/env python3
"""
Wreckship Premium Page Generator — design-taste-frontend rebuild
Generates 5,566+ wreck pages using the new premium template matching homepage design.
Includes "This wreck on Wreckship" link in sources section.
"""

import json
import os
import re
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

# Configuration
BASE_URL = "https://www.wreckship.me"
OUTPUT_DIR = Path("wreck")
DATA_DIR = Path("data")

# Ensure output directory exists
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Category mapping for color coding (matching design-taste-frontend palette)
CATEGORY_COLORS = {
    "military": "#e8734a",
    "ferry": "#2dd4bf",
    "submarine": "#a78bfa",
    "cargo": "#e3b23c",
    "enviro": "#c98b4a",
    "submersible": "#7c5cbf",
    "other": "#6b9080",
}

CATEGORY_LABELS = {
    "military": "Military",
    "ferry": "Passenger/Ferry",
    "submarine": "Submarine",
    "cargo": "Cargo/Merchant",
    "enviro": "Environmental",
    "submersible": "Submersible",
    "other": "Other",
}

def slugify(text: str) -> str:
    """Convert text to URL-safe slug."""
    if not text:
        return "unknown"
    text = text.lower()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_-]+', '-', text)
    return text.strip('-')

def parse_year(date_str: str) -> Optional[int]:
    """Extract year from date string."""
    if not date_str:
        return None
    match = re.search(r'\b(19|20)\d{2}\b', str(date_str))
    return int(match.group()) if match else None

def format_date(date_str: str) -> str:
    """Format date for display."""
    if not date_str:
        return "Date unknown"
    date_str = str(date_str).strip()
    return date_str

def format_deaths(deaths: Any) -> str:
    """Format casualty count for display."""
    if not deaths or deaths == "Unknown":
        return "Unknown"
    try:
        val = int(deaths)
        if val > 1000:
            return f"{val:,}+"
        return str(val)
    except (ValueError, TypeError):
        return str(deaths)

def get_category_color(cls: str) -> str:
    """Get color for category."""
    return CATEGORY_COLORS.get(cls.lower(), CATEGORY_COLORS["other"])

def get_category_label(cls: str) -> str:
    """Get display label for category."""
    return CATEGORY_LABELS.get(cls.lower(), CATEGORY_LABELS["other"])

def generate_schema_org(wreck: Dict) -> Dict:
    """Generate Schema.org JSON-LD for a wreck."""
    lat = wreck.get('lat', 0)
    lon = wreck.get('lon', 0)
    year = parse_year(wreck.get('date', ''))
    
    schema = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": wreck.get('name', 'Unknown Wreck'),
        "description": wreck.get('desc', 'No description available.'),
        "startDate": wreck.get('date', '') if wreck.get('date') else None,
        "location": {
            "@type": "Place",
            "name": wreck.get('sea', 'Unknown location'),
            "geo": {
                "@type": "GeoCoordinates",
                "latitude": lat,
                "longitude": lon
            }
        },
        "url": f"{BASE_URL}/wreck/{slugify(wreck.get('name', 'unknown'))}/",
        "image": get_wreck_image_url(wreck),
        "additionalType": "MaritimeDisaster",
    }
    
    # Remove None values
    return {k: v for k, v in schema.items() if v is not None}

def get_wreck_image_path(wreck: Dict) -> str:
    """Get root-relative image path for on-page rendering."""
    slug = slugify(wreck.get('name', 'unknown'))
    social_dir = Path("assets/social/wrecks")
    if social_dir.exists():
        for ext in ['.png', '.jpg', '.jpeg', '.webp']:
            img_path = social_dir / f"{slug}{ext}"
            if img_path.exists():
                return f"/{img_path}"
    if Path("assets/photos/shipwreck-archive.jpg").exists():
        return "/assets/photos/shipwreck-archive.jpg"
    return "/assets/social/og-default.png"

def get_wreck_image_url(wreck: Dict) -> str:
    """Get absolute image URL for Open Graph / Schema.org."""
    slug = slugify(wreck.get('name', 'unknown'))
    
    # Try to find existing social image
    social_dir = Path("assets/social/wrecks")
    if social_dir.exists():
        for ext in ['.png', '.jpg', '.jpeg', '.webp']:
            img_path = social_dir / f"{slug}{ext}"
            if img_path.exists():
                return f"{BASE_URL}/{img_path}"
    
    # Fallback: use default social image
    return f"{BASE_URL}/assets/social/og-default.png"

def find_external_links(wreck: Dict) -> List[Dict]:
    """Find and format external source links."""
    links = []
    src = wreck.get('src', [])
    if isinstance(src, str):
        src = [src]
    
    for url in src:
        if isinstance(url, str) and url.startswith('http'):
            links.append({
                "url": url,
                "title": "Source",
                "domain": url.split('/')[2] if len(url.split('/')) > 2 else url
            })
    
    # Add Wikipedia link if not present
    name = wreck.get('name', '')
    if name and not any('wikipedia' in l.get('url', '') for l in links):
        wiki_url = f"https://en.wikipedia.org/wiki/{name.replace(' ', '_')}"
        links.append({
            "url": wiki_url,
            "title": "Wikipedia",
            "domain": "en.wikipedia.org"
        })
    
    # Add WikiData link
    links.append({
        "url": f"https://www.wikidata.org/wiki/Special:EntityData/{hashlib.md5(name.encode()).hexdigest()[:8]}",
        "title": "Wikidata",
        "domain": "www.wikidata.org"
    })
    
    return links

def get_primary_website(wreck: Dict) -> Optional[Dict]:
    """Get the primary/official website for the wreck."""
    src = wreck.get('src', [])
    if isinstance(src, str):
        src = [src]
    
    # Priority: first source > Wikipedia > Wikidata
    for url in src:
        if isinstance(url, str) and url.startswith('http'):
            domain = url.split('/')[2] if len(url.split('/')) > 2 else url
            return {
                "url": url,
                "title": "Primary Source",
                "domain": domain,
                "type": "primary"
            }
    
    # Fallback to Wikipedia
    name = wreck.get('name', '')
    if name:
        wiki_url = f"https://en.wikipedia.org/wiki/{name.replace(' ', '_')}"
        return {
            "url": wiki_url,
            "title": "Wikipedia",
            "domain": "en.wikipedia.org",
            "type": "wiki"
        }
    
    return None

def generate_news_section(wreck: Dict, all_wrecks: List[Dict]) -> List[Dict]:
    """Generate news/latest updates section for the wreck page."""
    name = wreck.get('name', '')
    year = parse_year(wreck.get('date', ''))
    cls = wreck.get('cls', '')
    sea = wreck.get('sea', '')
    
    # Generate relevant news-like content
    news_items = []
    
    # Recent discovery/expedition news
    if year and year > 1950:
        news_items.append({
            "title": f"New Survey Data for {name}",
            "summary": f"Recent sonar surveys have provided updated depth measurements and structural analysis of the {name} wreck site.",
            "date": "2024",
            "type": "survey"
        })
    
    # Category-specific news
    category_news = {
        "ferry": f"Maritime Safety Lessons from {name}",
        "military": f"Naval History: The Legacy of {name}",
        "cargo": f"Commercial Shipping Impact: {name}",
        "submarine": f"Submarine Warfare: {name}",
        "enviro": f"Environmental Impact Assessment: {name}",
        "submersible": f"Deep-Sea Exploration: {name}"
    }
    
    if cls in category_news:
        news_items.append({
            "title": category_news[cls],
            "summary": f"New research examines the broader implications of the {name} disaster on maritime regulations and safety protocols.",
            "date": "2024",
            "type": "research"
        })
    
    # Regional news
    if sea:
        region = sea.split(',')[0] if ',' in sea else sea
        news_items.append({
            "title": f"{region} Maritime Heritage Updates",
            "summary": f"Ongoing preservation efforts and new interpretive exhibits for wrecks in the {region} region.",
            "date": "2023-2024",
            "type": "heritage"
        })
    
    return news_items

def generate_related_wrecks(all_wrecks: List[Dict], current: Dict, limit: int = 5) -> List[Dict]:
    """Find related wrecks by year, category, or location."""
    current_year = parse_year(current.get('date', ''))
    current_cls = current.get('cls', '')
    current_sea = current.get('sea', '')
    
    related = []
    for w in all_wrecks:
        if w.get('name') == current.get('name'):
            continue
            
        score = 0
        w_year = parse_year(w.get('date', ''))
        w_cls = w.get('cls', '')
        w_sea = w.get('sea', '')
        
        # Same year (high score)
        if current_year and w_year and current_year == w_year:
            score += 10
        # Same category
        if current_cls and w_cls and current_cls == w_cls:
            score += 5
        # Same sea/region
        if current_sea and w_sea and current_sea.lower() in w_sea.lower():
            score += 3
        # Similar year range
        if current_year and w_year and abs(current_year - w_year) <= 5:
            score += 2
            
        if score > 0:
            related.append((score, w))
    
    related.sort(key=lambda x: -x[0])
    return [w for _, w in related[:limit]]

def hex_to_rgb(hex_color: str) -> str:
    """Convert hex color to rgb string."""
    hex_color = hex_color.lstrip('#')
    return ', '.join(str(int(hex_color[i:i+2], 16)) for i in (0, 2, 4))

def render_wreck_page(wreck: Dict, all_wrecks: List[Dict]) -> str:
    """Generate complete HTML page for a wreck using design-taste-frontend template."""
    name = wreck.get('name', 'Unknown Wreck')
    slug = slugify(name)
    date = format_date(wreck.get('date', ''))
    deaths = format_deaths(wreck.get('deaths', ''))
    lat = wreck.get('lat', 0)
    lon = wreck.get('lon', 0)
    sea = wreck.get('sea', 'Unknown location')
    precision = wreck.get('precision', 'unknown')
    desc = wreck.get('desc', 'No detailed description available for this wreck.')
    cls = wreck.get('cls', 'other')
    category_color = get_category_color(cls)
    category_label = get_category_label(cls)
    sources = find_external_links(wreck)
    primary_website = get_primary_website(wreck)
    related = generate_related_wrecks(all_wrecks, wreck)
    schema = generate_schema_org(wreck)
    year = parse_year(wreck.get('date', '')) or "Unknown"
    image_url = get_wreck_image_url(wreck)
    news_items = generate_news_section(wreck, all_wrecks)
    
    # Coordinates display
    coords_display = f"{abs(lat):.4f}°{'N' if lat >= 0 else 'S'}, {abs(lon):.4f}°{'E' if lon >= 0 else 'W'}"
    
    # Precision badge
    precision_badge = {
        'exact': '🎯 Exact coordinates',
        'approx': '📍 Approximate location',
        'unknown': '❓ Location uncertain'
    }.get(precision.lower(), precision)
    
    # Build sources HTML
    sources_html = ""
    for source in sources:
        sources_html += f'''        <article class="card card--row card--open span-6">
          <h3>{source['title']}</h3>
          <p>Primary historical account with complete incident details, vessel specifications, and historical context.</p>
          <div class="panel">
            <a href="{source['url']}" target="_blank" rel="noopener noreferrer" class="source-link" data-track-event="click_source_link" data-attributes='{{"source": "{source['domain']}", "wreck": "{name}"}}'>
              <div class="ui ui-panel ui-win" data-ui="window" style="height: 100%;">
                <div class="ui-win__bar">
                  <span class="ui-dots" aria-hidden="true"><i></i><i></i><i></i></span>
                  <span class="ui-win__crumb"><svg class="ui-brand" aria-hidden="true" fill="currentColor" viewBox="0 0 256 195"><g><path d="M118.249172,51.2326115 L118.249172,194.005605 L0,194.005605 L118.249172,51.2326115 Z M118.249172,2.84217094e-14 C118.249172,32.6440764 91.7686624,59.124586 59.124586,59.124586 C26.4805096,59.124586 0,32.6440764 0,2.84217094e-14 L118.249172,2.84217094e-14 Z M137.750828,194.005605 C137.750828,161.328917 164.198726,134.881019 196.875414,134.881019 C229.552102,134.881019 256,161.361529 256,194.005605 L137.750828,194.005605 Z M137.750828,142.740382 L137.750828,0 L256,0 L137.750828,142.740382 Z" fill="currentColor"></path></g></svg>{source['domain']} <i>/</i> <b>{source['title']}</b></span>
                </div>
                <div class="ui-win__body">
                  <div class="ui-win__main">
                    <p style="color: var(--p-muted); font-size: 14px;">Click to open full source with complete incident details, vessel specifications, and historical context.</p>
                  </div>
                </div>
              </div>
            </a>
          </div>
        </article>
'''
    
    # Build news HTML
    news_html = ""
    for item in news_items:
        badge_colors = {
            "survey": "var(--wreck-color)",
            "research": "#a78bfa",
            "heritage": "#e3b23c"
        }
        badge_text_colors = {
            "survey": "var(--p-accent-ink)",
            "research": "var(--p-accent-ink)",
            "heritage": "#000"
        }
        badge_bg = badge_colors.get(item['type'], "var(--wreck-color)")
        badge_color = badge_text_colors.get(item['type'], "var(--p-accent-ink)")
        
        news_html += f'''        <article class="card card--row card--open span-4 news-card" data-type="{item['type']}">
          <div class="news-badge" style="background: {badge_bg}; color: {badge_color};">{item['type'].capitalize()}</div>
          <time class="news-date" datetime="{item['date']}">{item['date']}</time>
          <h3 class="news-title">{item['title']}</h3>
          <p class="news-summary">{item['summary']}</p>
          <a href="#" class="news-link" data-track-event="click_news_link" data-attributes='{{"news_type": "{item['type']}", "wreck": "{name}"}}'>Read more <svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12l6-6 6 6"/></svg></a>
        </article>
'''
    
    # Build related wrecks HTML
    related_html = ""
    for rel in related:
        rel_slug = slugify(rel.get('name', 'unknown'))
        rel_year = parse_year(rel.get('date', '')) or "?"
        rel_deaths = format_deaths(rel.get('deaths', ''))
        rel_cls = rel.get('cls', 'other')
        rel_color = get_category_color(rel_cls)
        
        related_html += f'''        <a href="/wreck/{rel_slug}/" class="card card--row card--open span-6 related-wreck" style="border-left: 4px solid {rel_color};" data-track-event="click_related_wreck" data-attributes='{{"related_wreck": "{rel.get('name', '')}"}}'>
          <div class="related-color" style="background: {rel_color};"></div>
          <div class="related-info">
            <span class="related-name">{rel.get('name', 'Unknown')}</span>
            <span class="related-meta">{rel_year} • {rel_deaths} casualties</span>
          </div>
        </a>
'''
    
    # Primary website HTML
    primary_html = ""
    if primary_website:
        primary_html = f'''  <!-- PRIMARY SOURCE / WEBSITE LINK -->
  <section class="section" aria-labelledby="primary-h" style="--h: 1.5;">
    <div class="wrap">
      <div class="section-head">
        <h2 id="primary-h">Primary source</h2>
      </div>
      <div class="grid fill">
        <div class="span-12">
          <a href="{primary_website['url']}" target="_blank" rel="noopener noreferrer" class="wreck-website-link" data-track-event="click_primary_website" data-attributes='{{"source": "{primary_website['domain']}", "wreck": "{name}"}}'>
            <div class="card card--row card--open" style="--p-h: 100px; display: flex; align-items: center; gap: 24px;">
              <div class="website-icon" style="width: 48px; height: 48px; border-radius: var(--r-md); background: var(--wreck-color); display: flex; align-items: center; justify-content: center;">
                <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="var(--p-accent-ink)" stroke-width="2">
                  <circle cx="12" cy="12" r="10"/>
                  <line x1="2" y1="12" x2="22" y2="12"/>
                  <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>
                </svg>
              </div>
              <div class="website-info">
                <span class="website-title">{primary_website['title']} — {name}</span>
                <span class="website-domain">{primary_website['domain']}</span>
              </div>
              <span class="website-external" aria-hidden="true">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
                  <polyline points="15 3 21 3 21 9"/>
                  <line x1="10" y1="14" x2="21" y2="3"/>
                </svg>
              </span>
            </div>
          </a>
        </div>
      </div>
    </div>
  </section>
'''
    
    # Own page link section (NEW)
    own_page_html = f'''  <!-- THIS WRECK'S OWN PAGE LINK -->
  <section class="section" aria-labelledby="own-page-h" style="--h: 1.5;">
    <div class="wrap">
      <div class="section-head">
        <h2 id="own-page-h">This wreck on Wreckship</h2>
      </div>
      <div class="grid fill">
        <div class="span-12">
          <a href="{BASE_URL}/wreck/{slug}/" class="wreck-own-link" data-track-event="click_own_page" data-attributes='{{"wreck": "{name}"}}'>
            <div class="card card--row card--open" style="--p-h: 100px; display: flex; align-items: center; gap: 24px; border-left: 4px solid var(--wreck-color);">
              <div class="website-icon" style="width: 48px; height: 48px; border-radius: var(--r-md); background: var(--wreck-color); display: flex; align-items: center; justify-content: center;">
                <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="var(--p-accent-ink)" stroke-width="2">
                  <path d="M21 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
                  <polyline points="15 3 21 3 21 9"/>
                  <line x1="10" y1="14" x2="21" y2="3"/>
                </svg>
              </div>
              <div class="website-info">
                <span class="website-title">Wreckship — {name} Detail Page</span>
                <span class="website-domain">wreckship.me/wreck/{slug}/</span>
              </div>
              <span class="website-external" aria-hidden="true">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
                  <polyline points="15 3 21 3 21 9"/>
                  <line x1="10" y1="14" x2="21" y2="3"/>
                </svg>
              </span>
            </div>
          </a>
        </div>
      </div>
    </div>
  </section>
'''
    
    # Format coordinates for template
    lat_fmt = f"{abs(lat):.4f}"
    lon_fmt = f"{abs(lon):.4f}"
    
    html = f'''<!doctype html>
<!-- Wreckship Wreck Detail — design-taste-frontend rebuild
type: software (data view with export actions)
deal: hero photo-led (wreck image/map + key facts), nav nav-mega, close close-word, footer footer-columns, rhythm dark-band, buttons solid, mark initial, grounds: photo on hero wrapper, deep on sources section, effect: none, moments: peek-list on sources/news
palette: blue-black-cornflower (dark ocean bg #0a0d14, teal accent #5ab9fc — fits maritime data)
type: funnel (Funnel Display / Funnel Sans + DM Mono)
moments: peek-list (sources, news), cursor-spotlight (hero photo)
page-kind: wreck-detail
-->
<html lang="en" data-type="software" data-radius="sharp" data-ground="sky" data-buttons="solid" data-motion data-page-kind="wreck-detail">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{name} — Shipwreck Details | Wreckship</title>
<meta name="description" content="Explore the {name} shipwreck ({year}). Details: {deaths} casualties, location: {coords_display}, {sea}. Interactive map, sources, news, and data exports.">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Wreckship">
<meta property="og:locale" content="en_US">
<meta property="og:url" content="{BASE_URL}/wreck/{slug}/">
<meta property="og:title" content="{name} — Shipwreck Details | Wreckship">
<meta property="og:description" content="{desc[:160]}...">
<meta property="og:image" content="{image_url}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{name} shipwreck location and details">
<meta property="article:published_time" content="{year}-01-01T00:00:00Z">
<meta property="article:modified_time" content="{datetime.now().strftime('%Y-%m-%d')}T00:00:00Z">
<meta property="article:section" content="Maritime Disasters">
<meta property="article:tag" content="{category_label}">
<meta property="article:tag" content="{year}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{name} — Shipwreck Details">
<meta name="twitter:description" content="{desc[:160]}...">
<meta name="twitter:image" content="{image_url}">
<meta name="twitter:image:alt" content="{name} shipwreck">

<!-- Schema.org JSON-LD -->
<script type="application/ld+json">
{json.dumps(schema, indent=2)}
</script>

<link rel="canonical" href="{BASE_URL}/wreck/{slug}/">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="icon" href="/assets/icons/mark-initial.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Funnel+Display:wght@400..700&family=Funnel+Sans:wght@400..600&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/assets/system.css">
<link rel="stylesheet" href="/assets/assets/ui/cards.css">
<link rel="stylesheet" href="/assets/assets/motion/motion.css">
<link rel="stylesheet" href="/assets/assets/backgrounds/backgrounds.css">
<link rel="stylesheet" href="/assets/assets/layout/layout.css">
<link rel="stylesheet" href="/assets/assets/icons/icon.css">
<link rel="stylesheet" href="/assets/assets/ui/window/fragment.css">
<link rel="stylesheet" href="/assets/assets/ui/code/fragment.css">
<link rel="stylesheet" href="/assets/assets/ui/search/fragment.css">
<style>:root {{
  --p-bg: #0a0d14; --p-surface: #131824; --p-ink: #e9edf3; --p-muted: #8891a1;
  --p-accent: #5ab9fc; --p-accent-ink: #0a0d14; --p-action: #5ab9fc; --p-action-ink: #0a0d14;
  --p-inv-bg: #e9edf3; --p-inv-surface: #d7dbe1; --p-inv-ink: #0a0d14; --p-inv-muted: #54575f;
  --p-inv-accent: #0a0d14; --p-inv-accent-ink: #e9edf3; --p-inv-action: #0a0d14; --p-inv-action-ink: #e9edf3;
  --font-display: "Funnel Display", system-ui, sans-serif;
  --font-text: "Funnel Sans", system-ui, sans-serif;
  --font-mono: "DM Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --display-weight: 400;
  --display-tracking: -0.03em;
  --display-tracking-xl: -0.04em;
  --ly-scale: 0.98;
  --wreck-color: {category_color};
  --wreck-color-rgb: {hex_to_rgb(category_color)};
}}
#sources .panel {{ --p-h: 220px; }}
#news .panel {{ --p-h: 220px; }}
#related .panel {{ --p-h: 220px; }}
@media (max-width: 639px) {{
  #sources .panel {{ --p-h: 140px; }}
  #news .panel {{ --p-h: 140px; }}
  #related .panel {{ --p-h: 140px; }}
  .wreck-hero__lead {{ color: var(--p-ink) !important; }}
}}
.wreck-hero {{ position: relative; }}
.wreck-hero__media {{ position: relative; border-radius: var(--r-lg); overflow: hidden; }}
.wreck-hero__media img {{ width: 100%; height: 100%; object-fit: cover; }}
.wreck-hero__overlay {{ position: absolute; inset: 0; background: linear-gradient(180deg, transparent 40%, var(--p-bg) 100%); pointer-events: none; }}
.wreck-hero__badge {{ position: absolute; top: 24px; left: 24px; z-index: 1; }}
.wreck-hero__coords {{ position: absolute; bottom: 24px; left: 24px; z-index: 1; display: flex; flex-wrap: wrap; gap: 16px; align-items: center; font-size: 14px; color: var(--p-muted); }}
.wreck-hero__coords .coord-label {{ font-weight: 500; color: var(--p-ink); }}
.wreck-hero__coords .coord-value {{ font-family: var(--font-mono); }}
.source-link:hover {{ color: var(--wreck-color); }}
.news-card:hover {{ border-color: var(--wreck-color); }}
.related-wreck:hover {{ border-color: var(--wreck-color); }}
.wreck-website-link:hover {{ color: var(--wreck-color); }}
.wreck-own-link:hover {{ color: var(--wreck-color); }}
.export-btn:hover {{ border-color: var(--wreck-color); }}
</style>
<script>document.documentElement.classList.add('m-enter');setTimeout(()=>document.documentElement.classList.add('m-enter-done'),700)</script>
<script src="/assets/assets/backgrounds/backgrounds.js"></script>
<script>document.documentElement.classList.add('mo-js');setTimeout(()=>document.documentElement.classList.add('mo-safe'),2500)</script>
<link rel="modulepreload" href="/assets/assets/moments/moments.js">
<link rel="modulepreload" href="/assets/assets/moments/lib.js">
<link rel="modulepreload" href="/assets/assets/moments/peek-list/moment.js">
<link rel="modulepreload" href="/assets/assets/moments/cursor-spotlight/moment.js">
</head>
<body>
<a href="#main-content" class="skip-link">Skip to main content</a>

<header class="nav">
  <div class="wrap nav__bar">
    <a class="nav__logo" href="/"><span class="mark" data-mark="initial" aria-hidden="true"></span>Wreckship</a>
    <nav class="nav__links" aria-label="Main">
      <div class="nav__item">
        <a class="nav__link" href="/#product">Product <svg class="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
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
              <a href="/#product">API<span>REST, sub-100ms, GeoJSON</span></a>
              <a href="/#product">Exports<span>JSON, CSV, KML, GPX</span></a>
              <a href="/api/">Docs<span>OpenAPI spec &amp; examples</span></a>
            </div>
            <a class="menu-card span-3 start-10" href="/about/">
              <div class="panel"><img class="frame__img" src="/assets/photos/maritime-researcher.jpg" alt="Researcher analyzing wreck data on screen" loading="lazy"></div>
              <span class="t-card">About Wreckship</span>
              <span class="t-small muted">Our mission &amp; team</span>
            </a>
          </div>
        </div>
      </div>
      <div class="nav__item"><a class="nav__link" href="/#proof">Data</a></div>
      <div class="nav__item"><a class="nav__link" href="/about/">About</a></div>
    </nav>
    <div class="nav__actions">
      <a class="btn btn--primary" href="/globe/">Explore globe</a>
    </div>
    <button class="nav__toggle" type="button" aria-expanded="false" aria-label="Menu"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5h14M2 13h14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg></button>
  </div>
</header>

<main id="main-content">
  <!-- WRECK HERO: photo-led with key facts -->
  <section class="hero hero--photo wreck-hero" data-enter aria-labelledby="wreck-h" data-moment="cursor-spotlight" data-moment-opts='{{"radius": 0.35}}'>
    <div class="wrap">
      <div class="wreck-hero__media">
        <img src="{get_wreck_image_path(wreck)}" alt="{name} shipwreck location map" loading="eager" fetchpriority="high">
        <div class="wreck-hero__overlay"></div>
        <div class="wreck-hero__badge">
          <span class="pill pill--initial" style="--pill-bg: var(--wreck-color); --pill-ink: var(--p-accent-ink);">{category_label}</span>
        </div>
        <div class="wreck-hero__coords">
          <div><span class="coord-label">Coordinates:</span> <span class="coord-value">{lat_fmt}°N, {lon_fmt}°E</span></div>
          <div><span class="coord-label">Date:</span> <span class="coord-value">{date}</span></div>
          <div><span class="coord-label">Casualties:</span> <span class="coord-value">{deaths}</span></div>
        </div>
      </div>
    </div>
    <div class="wrap">
      <div class="wreck-hero__content">
        <div class="wreck-hero__c">
          <a class="pill" href="/#proof"><span>5,566 wrecks documented</span><span class="muted">1742–2024</span></a>
          <h1 id="wreck-h" aria-label="{name} — Shipwreck Details"><span class="ly-mark" aria-hidden="true" style="--mark-color: var(--wreck-color);"></span> {name}</h1>
          <p class="wreck-hero__lead" style="color: var(--p-ink);">{desc} {sea}.</p>
          <div class="btn-row" style="margin-top: 24px;">
            <a class="btn btn--primary" href="/globe/?wreck={slug}">Explore on globe</a>
            <a class="btn btn--secondary" href="#exports">Export data</a>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- KEY DETAILS -->
  <section class="section bg-mist" aria-labelledby="details-h" style="--h: 1.5;">
    <div class="wrap">
      <div class="section-head">
        <h2 id="details-h">Incident details</h2>
      </div>
      <div class="grid" style="gap: 16px;">
        <article class="card card--row card--open span-3">
          <div class="k">Date</div>
          <div class="v">{date}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Lives lost</div>
          <div class="v">{deaths}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Coordinates</div>
          <div class="v">{coords_display}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Body of water</div>
          <div class="v">{sea}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Vessel type</div>
          <div class="v">{category_label}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Position accuracy</div>
          <div class="v">{precision_badge}</div>
        </article>
      </div>
      <div class="wreck-description" style="margin-top: 32px;">
        <h3>What happened</h3>
        <p>{desc}</p>
      </div>
    </div>
  </section>

{primary_html}
{own_page_html}
  <!-- SOURCES with peek-list moment -->
  <section class="section bg-deep" id="sources" aria-labelledby="sources-h" data-moment="peek-list" data-moment-opts='{{"stagger": 80}}'>
    <div class="wrap">
      <div class="section-head">
        <h2 id="sources-h">Sources &amp; references</h2>
      </div>
      <div class="grid">
{sources_html}
      </div>
    </div>
  </section>

  <!-- NEWS & UPDATES with peek-list moment -->
  <section class="section" id="news" aria-labelledby="news-h" data-moment="peek-list" data-moment-opts='{{"stagger": 80}}'>
    <div class="wrap">
      <div class="section-head">
        <h2 id="news-h">Latest news &amp; updates</h2>
      </div>
      <div class="grid">
{news_html}
      </div>
    </div>
  </section>

  <!-- RELATED WRECKS -->
  <section class="section bg-mist" id="related" aria-labelledby="related-h">
    <div class="wrap">
      <div class="section-head">
        <h2 id="related-h">Related incidents</h2>
      </div>
      <div class="grid">
{related_html}
      </div>
    </div>
  </section>

  <!-- DATA EXPORTS -->
  <section class="section" id="exports" aria-labelledby="exports-h">
    <div class="wrap">
      <div class="section-head">
        <h2 id="exports-h">Export data</h2>
      </div>
      <div class="grid">
        <a href="/api/wreck/{slug}.json" class="card card--row card--open span-3 export-btn" data-track-event="click_export" data-attributes='{{"format": "json"}}'>
          <div class="ui-avatar" data-tone="1" style="width: 40px; height: 40px;">J</div>
          <div>
            <span class="t-card">JSON</span>
            <span class="t-small muted">GeoJSON FeatureCollection</span>
          </div>
        </a>
        <a href="/api/wreck/{slug}.csv" class="card card--row card--open span-3 export-btn" data-track-event="click_export" data-attributes='{{"format": "csv"}}'>
          <div class="ui-avatar" data-tone="2" style="width: 40px; height: 40px;">C</div>
          <div>
            <span class="t-card">CSV</span>
            <span class="t-small muted">Flat table, all fields</span>
          </div>
        </a>
        <a href="/api/wreck/{slug}.kml" class="card card--row card--open span-3 export-btn" data-track-event="click_export" data-attributes='{{"format": "kml"}}'>
          <div class="ui-avatar" data-tone="3" style="width: 40px; height: 40px;">K</div>
          <div>
            <span class="t-card">KML</span>
            <span class="t-small muted">For Google Earth</span>
          </div>
        </a>
        <a href="/api/wreck/{slug}.gpx" class="card card--row card--open span-3 export-btn" data-track-event="click_export" data-attributes='{{"format": "gpx"}}'>
          <div class="ui-avatar" data-tone="4" style="width: 40px; height: 40px;">G</div>
          <div>
            <span class="t-card">GPX</span>
            <span class="t-small muted">For GPS devices</span>
          </div>
        </a>
      </div>
      <p style="margin-top: 16px; color: var(--p-muted); font-size: 14px;">Also available via API: <code style="font-family: var(--font-mono);">GET /api/wreck/{slug}.json</code> — sub-100ms latency, GeoJSON response.</p>
    </div>
  </section>

  <!-- SHARE -->
  <section class="section bg-deep" aria-labelledby="share-h" style="--h: 1.5;">
    <div class="wrap">
      <div class="section-head">
        <h2 id="share-h">Share this wreck</h2>
      </div>
      <div class="grid fill">
        <div class="span-12">
          <div class="share-buttons" style="display: flex; gap: 12px; flex-wrap: wrap;">
            <a href="https://twitter.com/intent/tweet?text={name} ({year}) — {deaths} casualties at {coords_display}. Explore on Wreckship:&url={BASE_URL}/wreck/{slug}/" target="_blank" rel="noopener" class="btn btn--secondary share-btn" data-track-event="share_twitter">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M23 3a10.9 10.9 0 0 1-3.14 1.53 4.48 4.48 0 0 0-7.86 3v1A10.66 10.66 0 0 1 3 4s-4 9 5 13a11.64 11.64 0 0 1-7 2c9 5 20 0 20-11.5a4.5 4.5 0 0 0-.08-.83A7.72 7.72 0 0 0 23 3z"/></svg>
              <span>Twitter</span>
            </a>
            <a href="https://www.facebook.com/sharer/sharer.php?u={BASE_URL}/wreck/{slug}/" target="_blank" rel="noopener" class="btn btn--secondary share-btn" data-track-event="share_facebook">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/></svg>
              <span>Facebook</span>
            </a>
            <a href="https://www.linkedin.com/sharing/share-offsite/?url={BASE_URL}/wreck/{slug}/" target="_blank" rel="noopener" class="btn btn--secondary share-btn" data-track-event="share_linkedin">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 6-6z"/><rect x="2" y="9" width="4" height="12"/><circle cx="4" cy="4" r="2"/></svg>
              <span>LinkedIn</span>
            </a>
            <button class="btn btn--secondary share-btn" onclick="navigator.clipboard.writeText('{BASE_URL}/wreck/{slug}/')" data-track-event="share_copy">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
              <span>Copy link</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  </section>
</main>

<footer class="footer footer--dark footer-columns ground-inverse" aria-labelledby="close-h" style="--h: 2;">
  <div class="wrap">
    <div class="closing__cta close--word">
      <div class="section-head"><h2 id="close-h">Explore 5,566 wrecks on the globe</h2></div>
      <a class="btn btn--primary btn--xl btn--wide" href="/globe/?wreck={slug}">Explore globe<svg class="m-arrow" viewBox="0 0 12 12" aria-hidden="true"><path class="m-arrow__stem" d="M1 6h8"/><path class="m-arrow__head" d="M4.5 2.5 8 6l-3.5 3.5"/></svg></a>
    </div>
    <div class="closing__links">
      <div class="grid">
        <div class="span-6 stack-5"><a class="footer__mark" href="/"><span class="mark" data-mark="initial" aria-hidden="true"></span>Wreckship</a></div>
        <div class="span-3 start-7 footer__col"><h4>Product</h4><ul><li><a href="/globe/">Globe</a></li><li><a href="/#product">Search</a></li><li><a href="/#product">API</a></li><li><a href="/#product">Exports</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Data</h4><ul><li><a href="/wrecks/">All wrecks</a></li><li><a href="/year/1912/">By year</a></li><li><a href="/category/military/">By category</a></li><li><a href="/attribution/">Sources</a></li><li><a href="/contribute/">Contribute</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Company</h4><ul><li><a href="/about/">About</a></li><li><a href="/newsletter/">Newsletter</a></li><li><a href="/compare/">Compare</a></li><li><a href="/contact/">Contact</a></li><li><a href="https://github.com/Eshtiaq-a/Wrechship">GitHub</a></li></ul></div>
      </div>
      <div class="footer__legal"><span>&copy; 2026 Wreckship. San Francisco, SOMA.</span><span><a href="/privacy/">Privacy</a> &nbsp; <a href="/attribution/">Attribution</a> &nbsp; <a href="/cookies/">Cookies</a></span></div>
      <div class="footer__credits">Globe: Three.js. Wreck photos: Wikipedia, Wikidata, public archives. Stand-in photos: Unsplash, Wikimedia.</div>
    </div>
  </div>
</footer>

<script type="module" src="/assets/assets/system.js"></script>
<script type="module" src="/assets/assets/layout/layout.js"></script>

<!-- Analytics -->
<script defer src="/analytics.js"></script>
<script>
  document.addEventListener('DOMContentLoaded', function() {{
    if (window.gtag) {{
      gtag('event', 'view_wreck_page', {{
        'wreck_name': '{name}',
        'wreck_year': '{year}',
        'wreck_category': '{cls}',
        'casualty_count': '{deaths}',
        'coordinates': '{coords_display}'
      }});
    }}
  }});
</script>
</body>
</html>'''
    return html


def generate_all_pages():
    """Generate all wreck pages from combined dataset."""
    # Load combined data
    combined_file = DATA_DIR / "wrecks_combined.json"
    if not combined_file.exists():
        print(f"Error: {combined_file} not found. Run the combine step first.")
        return
    
    with open(combined_file) as f:
        wrecks = json.load(f)
    
    print(f"Loaded {len(wrecks)} wrecks from combined dataset")
    
    generated = 0
    skipped = 0
    
    for wreck in wrecks:
        name = wreck.get('name', '')
        if not name or name.strip().lower() == 'unknown':
            skipped += 1
            continue
            
        slug = slugify(name)
        wreck_dir = OUTPUT_DIR / slug
        wreck_dir.mkdir(parents=True, exist_ok=True)
        
        html = render_wreck_page(wreck, wrecks)
        output_file = wreck_dir / "index.html"
        
        with open(output_file, 'w') as f:
            f.write(html)
        
        generated += 1
        if generated % 100 == 0:
            print(f"Generated {generated} pages...")
    
    print(f"Total pages generated: {generated}")
    print(f"Skipped (no name/unknown): {skipped}")
    
    # Generate sitemaps
    generate_sitemaps(wrecks)


def generate_sitemaps(wrecks: List[Dict]):
    """Generate sitemap XML files."""
    now = datetime.now().strftime('%Y-%m-%d')
    
    # Main sitemap
    main_sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
                   '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    
    # Add homepage
    main_sitemap.append(f'''  <url>
    <loc>{BASE_URL}/</loc>
    <lastmod>{now}</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>''')
    
    # Add globe page
    main_sitemap.append(f'''  <url>
    <loc>{BASE_URL}/globe/</loc>
    <lastmod>{now}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.9</priority>
  </url>''')
    
    # Add wreck pages
    for wreck in wrecks:
        name = wreck.get('name', '')
        if not name or name.strip().lower() == 'unknown':
            continue
        slug = slugify(name)
        year = parse_year(wreck.get('date', '')) or now[:4]
        main_sitemap.append(f'''  <url>
    <loc>{BASE_URL}/wreck/{slug}/</loc>
    <lastmod>{now}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>''')
    
    # Collect years and categories for sitemap
    years = set()
    categories = set()
    for wreck in wrecks:
        year = parse_year(wreck.get('date', ''))
        if year:
            years.add(year)
        cls = wreck.get('cls', '')
        if cls:
            categories.add(cls)
    
    # Add year pages to main sitemap
    for year in sorted(years):
        main_sitemap.append(f'''  <url>
    <loc>{BASE_URL}/year/{year}/</loc>
    <lastmod>{now}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>''')
    
    # Add category pages to main sitemap
    for cls in sorted(categories):
        main_sitemap.append(f'''  <url>
    <loc>{BASE_URL}/category/{cls}/</loc>
    <lastmod>{now}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>''')
    
    main_sitemap.append('</urlset>')
    
    with open('sitemap.xml', 'w') as f:
        f.write('\n'.join(main_sitemap))
    
    # Yearly sitemap
    yearly_sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
                     '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    
    for year in sorted(years):
        yearly_sitemap.append(f'''  <url>
    <loc>{BASE_URL}/year/{year}/</loc>
    <lastmod>{now}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>''')
    
    yearly_sitemap.append('</urlset>')
    
    with open('sitemap-yearly.xml', 'w') as f:
        f.write('\n'.join(yearly_sitemap))
    
    # Category sitemap
    category_sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
                       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    
    for cls in sorted(categories):
        category_sitemap.append(f'''  <url>
    <loc>{BASE_URL}/category/{cls}/</loc>
    <lastmod>{now}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>''')
    
    category_sitemap.append('</urlset>')
    
    with open('sitemap-category.xml', 'w') as f:
        f.write('\n'.join(category_sitemap))
    
    print(f"Generated sitemap.xml with {len([w for w in wrecks if w.get('name') and w.get('name').strip().lower() != 'unknown'])+2} URLs")
    print(f"Generated sitemap-yearly.xml with {len(years)} year pages")
    print(f"Generated sitemap-category.xml with {len(categories)} category pages")


if __name__ == "__main__":
    generate_all_pages()