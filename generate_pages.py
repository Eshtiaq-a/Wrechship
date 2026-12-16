#!/usr/bin/env python3
"""
Wreckship Programmatic Page Generator
Generates 5,600+ SEO-optimized wreck pages with rich content, images, and external links.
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

# Category mapping for color coding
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

def get_wreck_image_url(wreck: Dict) -> str:
    """Get or generate image URL for wreck."""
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
    """Generate complete HTML page for a wreck."""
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
    related = generate_related_wrecks(all_wrecks, wreck)
    schema = generate_schema_org(wreck)
    year = parse_year(wreck.get('date', '')) or "Unknown"
    image_url = get_wreck_image_url(wreck)
    
    # Coordinates display
    coords_display = f"{abs(lat):.4f}°{'N' if lat >= 0 else 'S'}, {abs(lon):.4f}°{'E' if lon >= 0 else 'W'}"
    
    # Precision badge
    precision_badge = {
        'exact': '🎯 Exact coordinates',
        'approx': '📍 Approximate location',
        'unknown': '❓ Location uncertain'
    }.get(precision.lower(), precision)
    
    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{name} — Shipwreck Details | Wreckship</title>
  <meta name="description" content="Explore the {name} shipwreck ({year}). Details: {deaths} casualties, location: {coords_display}, {sea}. Interactive map, sources, and historical data.">
  <link rel="canonical" href="{BASE_URL}/wreck/{slug}/">
  <meta name="robots" content="index,follow,max-image-preview:large">
  
  <!-- Open Graph -->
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
  
  <!-- Twitter Card -->
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{name} — Shipwreck Details">
  <meta name="twitter:description" content="{desc[:160]}...">
  <meta name="twitter:image" content="{image_url}">
  <meta name="twitter:image:alt" content="{name} shipwreck">
  
  <!-- Schema.org JSON-LD -->
  <script type="application/ld+json">
{json.dumps(schema, indent=2)}
  </script>
  
  <!-- Preconnect -->
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="preconnect" href="https://cdnjs.cloudflare.com">
  <link rel="preconnect" href="https://threejs.org">
  
  <!-- Fonts -->
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;600;700;800&family=Source+Sans+3:ital,wght@0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
  
  <!-- Styles -->
  <link rel="stylesheet" href="/pages.css">
  <style>
    :root {{
      --wreck-color: {category_color};
      --wreck-color-rgb: {hex_to_rgb(category_color)};
    }}
    
    .wreck-header {{
      border-left: 4px solid var(--wreck-color);
    }}
    
    .category-badge {{
      background: var(--wreck-color);
      color: #000;
    }}
    
    .detail-grid .cell .k {{
      color: var(--wreck-color);
    }}
    
    .source-link:hover {{
      color: var(--wreck-color);
    }}
    
    .related-wreck:hover {{
      border-color: var(--wreck-color);
    }}
  </style>
</head>
<body>
  <a href="#main-content" class="skip-link">Skip to main content</a>
  
  <header class="site-header">
    <div class="brand-group">
      <a href="/" class="brand" aria-label="Wreckship Home">
        <span class="dot" style="background: var(--wreck-color);"></span>
        <span class="brand-title">WRECKSHIP</span>
      </a>
      <span class="brand-tagline">| {name}</span>
    </div>
    <nav aria-label="Main Navigation">
      <ul class="site-nav">
        <li><a href="/">Map</a></li>
        <li><a href="/wrecks/">All Wrecks</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/contact/">Contact</a></li>
      </ul>
    </nav>
  </header>

  <main id="main-content" class="page-container">
    <article class="content-card wreck-header">
      <!-- Header Section -->
      <header class="wreck-header-section">
        <div class="wreck-meta-top">
          <span class="category-badge">{category_label}</span>
          <span class="precision-badge">{precision_badge}</span>
        </div>
        <h1>{name}</h1>
        <div class="wreck-subtitle">
          <time datetime="{year}-01-01">{date}</time>
          <span class="separator">•</span>
          <span class="casualties">{deaths} casualties</span>
          <span class="separator">•</span>
          <span class="location">{sea}</span>
        </div>
      </header>

      <!-- Image/Map Section -->
      <div class="wreck-media">
        <img src="{image_url}" alt="{name} shipwreck" loading="lazy" class="wreck-image" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
        <div class="wreck-map-placeholder" style="display:none;">
          <svg viewBox="0 0 24 24" width="48" height="48" fill="none" stroke="currentColor" stroke-width="1.5">
            <circle cx="12" cy="12" r="10"/>
            <path d="M12 2v20M2 12h20"/>
          </svg>
          <p>Interactive map available on <a href="/" data-track-event="click_map_link">main globe</a></p>
        </div>
        <div class="wreck-coords">
          <span class="coord-label">Coordinates:</span>
          <span class="coord-value">{coords_display}</span>
        </div>
      </div>

      <!-- Key Details Grid -->
      <div class="detail-grid">
        <div class="cell">
          <div class="k">Date</div>
          <div class="v">{date}</div>
        </div>
        <div class="cell">
          <div class="k">Lives Lost</div>
          <div class="v">{deaths}</div>
        </div>
        <div class="cell">
          <div class="k">Coordinates</div>
          <div class="v">{coords_display}</div>
        </div>
        <div class="cell">
          <div class="k">Body of Water</div>
          <div class="v">{sea}</div>
        </div>
        <div class="cell">
          <div class="k">Vessel Type</div>
          <div class="v">{category_label}</div>
        </div>
        <div class="cell">
          <div class="k">Position Accuracy</div>
          <div class="v">{precision_badge}</div>
        </div>
      </div>

      <!-- Description -->
      <div class="wreck-description">
        <h2>Incident Details</h2>
        <div class="desc">{desc}</div>
      </div>

      <!-- Sources -->
      <div class="wreck-sources">
        <h2>Sources &amp; References</h2>
        <ul class="source-list">
'''
    
    for source in sources:
        html += f'''          <li>
            <a href="{source['url']}" target="_blank" rel="noopener noreferrer" class="source-link" data-track-event="click_source_link" data-attributes='{{"source": "{source['domain']}", "wreck": "{name}"}}'>
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
                <polyline points="15 3 21 3 21 9"/>
                <line x1="10" y1="14" x2="21" y2="3"/>
              </svg>
              <span>{source['title']} ({source['domain']})</span>
            </a>
          </li>
'''
    
    html += '''        </ul>
      </div>

      <!-- Related Wrecks -->
      <div class="wreck-related">
        <h2>Related Incidents</h2>
        <div class="related-grid">
'''
    
    for rel in related:
        rel_slug = slugify(rel.get('name', 'unknown'))
        rel_year = parse_year(rel.get('date', '')) or "?"
        rel_deaths = format_deaths(rel.get('deaths', ''))
        rel_cls = rel.get('cls', 'other')
        rel_color = get_category_color(rel_cls)
        
        html += f'''          <a href="/wreck/{rel_slug}/" class="related-wreck" style="border-left-color: {rel_color};" data-track-event="click_related_wreck" data-attributes='{{"related_wreck": "{rel.get('name', '')}"}}'>
            <span class="related-color" style="background: {rel_color};"></span>
            <div class="related-info">
              <span class="related-name">{rel.get('name', 'Unknown')}</span>
              <span class="related-meta">{rel_year} • {rel_deaths} casualties</span>
            </div>
          </a>
'''
    
    html += f'''        </div>
      </div>

      <!-- Data Export -->
      <div class="wreck-exports">
        <h2>Export Data</h2>
        <div class="export-buttons">
          <a href="/api/wreck/{slug}.json" class="export-btn" data-track-event="click_export" data-attributes='{{"format": "json"}}'>
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
              <polyline points="7 10 12 15 17 10"/>
              <line x1="12" y1="15" x2="12" y2="3"/>
            </svg>
            <span>JSON</span>
          </a>
          <a href="/api/wreck/{slug}.csv" class="export-btn" data-track-event="click_export" data-attributes='{{"format": "csv"}}'>
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
              <polyline points="7 10 12 15 17 10"/>
              <line x1="12" y1="15" x2="12" y2="3"/>
            </svg>
            <span>CSV</span>
          </a>
          <a href="/api/wreck/{slug}.kml" class="export-btn" data-track-event="click_export" data-attributes='{{"format": "kml"}}'>
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10"/>
              <path d="M12 2v20M2 12h20"/>
            </svg>
            <span>KML</span>
          </a>
          <a href="/api/wreck/{slug}.gpx" class="export-btn" data-track-event="click_export" data-attributes='{{"format": "gpx"}}'>
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
              <polyline points="15 3 21 3 21 9"/>
              <line x1="10" y1="14" x2="21" y2="3"/>
            </svg>
            <span>GPX</span>
          </a>
        </div>
      </div>

      <!-- Share -->
      <div class="wreck-share">
        <h2>Share This Wreck</h2>
        <div class="share-buttons">
          <a href="https://twitter.com/intent/tweet?text={name} ({year}) — {deaths} casualties at {coords_display}. Explore on Wreckship:&url={BASE_URL}/wreck/{slug}/" target="_blank" rel="noopener" class="share-btn twitter" data-track-event="share_twitter">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M23 3a10.9 10.9 0 0 1-3.14 1.53 4.48 4.48 0 0 0-7.86 3v1A10.66 10.66 0 0 1 3 4s-4 9 5 13a11.64 11.64 0 0 1-7 2c9 5 20 0 20-11.5a4.5 4.5 0 0 0-.08-.83A7.72 7.72 0 0 0 23 3z"/></svg>
            <span>Twitter</span>
          </a>
          <a href="https://www.facebook.com/sharer/sharer.php?u={BASE_URL}/wreck/{slug}/" target="_blank" rel="noopener" class="share-btn facebook" data-track-event="share_facebook">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/></svg>
            <span>Facebook</span>
          </a>
          <a href="https://www.linkedin.com/sharing/share-offsite/?url={BASE_URL}/wreck/{slug}/" target="_blank" rel="noopener" class="share-btn linkedin" data-track-event="share_linkedin">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 6-6z"/><rect x="2" y="9" width="4" height="12"/><circle cx="4" cy="4" r="2"/></svg>
            <span>LinkedIn</span>
          </a>
          <button class="share-btn copy" onclick="navigator.clipboard.writeText('{BASE_URL}/wreck/{slug}/')" data-track-event="share_copy">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
            <span>Copy Link</span>
          </button>
        </div>
      </div>

    </article>

    <!-- Sidebar: Quick Actions -->
    <aside class="sidebar-card" aria-label="Quick actions">
      <h3>Quick Actions</h3>
      <ul class="action-list">
        <li><a href="/wrecks/?search={slugify(name)}" class="action-link" data-track-event="click_search_similar"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg> Find Similar Wrecks</a></li>
        <li><a href="/year/{year}/" class="action-link" data-track-event="click_year_page"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg> Browse {year} Disasters</a></li>
        <li><a href="/category/{cls}/" class="action-link" data-track-event="click_category_page"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg> View All {category_label} Wrecks</a></li>
        <li><a href="/" class="action-link" data-track-event="click_globe"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg> Explore on 3D Globe</a></li>
      </ul>
    </aside>

  </main>

  <footer class="site-footer">
    <nav aria-label="Footer Navigation">
      <ul class="footer-nav">
        <li><a href="/">Home</a></li>
        <li><a href="/wrecks/">All Wrecks</a></li>
        <li><a href="/about/">About</a></li>
        <li><a href="/contact/">Contact</a></li>
        <li><a href="/privacy/">Privacy Policy</a></li>
        <li><a href="/cookies/">Cookie Policy</a></li>
      </ul>
    </nav>
    <div class="footer-copy">&copy; 2026 Wreckship. All rights reserved. Data for educational purposes only.</div>
  </footer>

  <!-- Analytics -->
  <script defer src="/analytics.js"></script>
  
  <!-- Page-specific tracking -->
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
    
    main_sitemap.append('</urlset>')
    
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
    
    print(f"Generated sitemap.xml with {len([w for w in wrecks if w.get('name') and w.get('name').strip().lower() != 'unknown'])+1} URLs")
    print(f"Generated sitemap-yearly.xml with {len(years)} year pages")
    print(f"Generated sitemap-category.xml with {len(categories)} category pages")


def generate_year_pages(wrecks: List[Dict]):
        year = parse_year(wreck.get('date', ''))
        if year:
            years.add(year)
    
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
    categories = set()
    for wreck in wrecks:
        cls = wreck.get('cls', '')
        if cls:
            categories.add(cls)
    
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
    
    print(f"Generated sitemap.xml with {len([w for w in wrecks if w.get('name') and w.get('name').strip().lower() != 'unknown'])+1} URLs")
    print(f"Generated sitemap-yearly.xml with {len(years)} year pages")
    print(f"Generated sitemap-category.xml with {len(categories)} category pages")


def generate_year_pages(wrecks: List[Dict]):
    """Generate year browse pages."""
    years = sorted(set(parse_year(w.get('date', '')) for w in wrecks if parse_year(w.get('date', ''))))
    
    for year in years:
        year_wrecks = [w for w in wrecks if parse_year(w.get('date', '')) == year and w.get('name') and w['name'].strip().lower() != 'unknown']
        
        year_dir = Path('year') / str(year)
        year_dir.mkdir(parents=True, exist_ok=True)
        
        html = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{year} Maritime Disasters | Wreckship</title>
  <meta name="description" content="Browse {len(year_wrecks)} shipwrecks and maritime incidents that occurred in {year}. Explore locations, casualties, and historical details.">
  <link rel="canonical" href="{BASE_URL}/year/{year}/">
  <meta name="robots" content="index,follow">
  
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Wreckship">
  <meta property="og:locale" content="en_US">
  <meta property="og:url" content="{BASE_URL}/year/{year}/">
  <meta property="og:title" content="{year} Maritime Disasters | Wreckship">
  <meta property="og:description" content="Browse {len(year_wrecks)} shipwrecks that occurred in {year}.">
  <meta property="og:image" content="{BASE_URL}/assets/social/og-default.png">
  
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{year} Maritime Disasters | Wreckship">
  <meta name="twitter:description" content="Browse {len(year_wrecks)} shipwrecks that occurred in {year}.">
  
  <link rel="icon" href="/favicon.png">
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;600;700&family=Source+Sans+3:wght@400;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/pages.css">
</head>
<body>
  <a href="#main" class="skip-link">Skip to content</a>
  <header class="site-header">
    <a href="/" class="brand"><span class="dot"></span>WRECKSHIP</a>
    <nav><a href="/">Map</a> <a href="/wrecks/">Wrecks</a> <a href="/year/{year}/" class="active">{year}</a></nav>
  </header>
  
  <main id="main" class="page-container">
    <h1>Maritime Disasters in {year}</h1>
    <p>{len(year_wrecks)} shipwrecks and incidents documented in our catalogue.</p>
    
    <div class="grid">
'''
        
        # Sort wrecks by name for consistent display
        year_wrecks.sort(key=lambda w: w.get('name', ''))
        
        for wreck in year_wrecks[:50]:  # Limit to 50 per page for performance
            name = wreck.get('name', 'Unknown')
            wreck_slug = slugify(name)
            cls = wreck.get('cls', 'other')
            sea = wreck.get('sea', 'Unknown location')
            deaths = format_deaths(wreck.get('deaths', ''))
            color = get_category_color(cls)
            
            html += f'''      <a href="/wreck/{wreck_slug}/" class="card" style="border-left-color: {color};">
        <h3>{name}</h3>
        <p class="meta">{deaths} casualties • {sea}</p>
      </a>
'''
        
        if len(year_wrecks) > 50:
            html += f'      <p class="more">...and {len(year_wrecks) - 50} more wrecks in {year}. <a href="/wreck/{year_wrecks[50].get("name", "unknown")}/">See more →</a></p>\n'
        
        html += '''    </div>
  </main>
  <footer>&copy; 2026 Wreckship</footer>
</body>
</html>
'''
        
        with open(f'year/{year}/index.html', 'w') as f:
            f.write(html)
    
    print(f"Generated {len(years)} year browse pages")


def generate_category_pages(wrecks: List[Dict]):
    """Generate category browse pages."""
    categories = set(w.get('cls', '') for w in wrecks if w.get('cls'))
    
    for cls in categories:
        cat_wrecks = [w for w in wrecks if w.get('cls') == cls and w.get('name') and w['name'].strip().lower() != 'unknown']
        
        cat_dir = Path('category') / cls
        cat_dir.mkdir(parents=True, exist_ok=True)
        
        label = CATEGORY_LABELS.get(cls, cls.title())
        color = get_category_color(cls)
        
        html = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{label} Wrecks | Wreckship</title>
  <meta name="description" content="Browse {len(cat_wrecks)} {label} shipwrecks and maritime incidents. Explore locations, casualties, and historical details.">
  <link rel="canonical" href="{BASE_URL}/category/{cls}/">
  <meta name="robots" content="index,follow">
  
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Wreckship">
  <meta property="og:locale" content="en_US">
  <meta property="og:url" content="{BASE_URL}/category/{cls}/">
  <meta property="og:title" content="{label} Wrecks | Wreckship">
  <meta property="og:description" content="Browse {len(cat_wrecks)} {label} shipwrecks.">
  <meta property="og:image" content="{BASE_URL}/assets/social/og-default.png">
  
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{label} Wrecks | Wreckship">
  <meta name="twitter:description" content="Browse {len(cat_wrecks)} {label} shipwrecks.">
  
  <link rel="icon" href="/favicon.png">
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;600;700&family=Source+Sans+3:wght@400;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/pages.css">
  <style>
    :root {{
      --cat-color: {color};
    }}
  </style>
</head>
<body>
  <a href="#main" class="skip-link">Skip to content</a>
  <header class="site-header">
    <a href="/" class="brand"><span class="dot" style="background: var(--cat-color);"></span>WRECKSHIP</a>
    <nav><a href="/">Map</a> <a href="/wrecks/">Wrecks</a> <a href="/category/{cls}/" class="active">{label}</a></nav>
  </header>
  
  <main id="main" class="page-container">
    <h1>{label} Shipwrecks</h1>
    <p>{len(cat_wrecks)} incidents in this category.</p>
    
    <div class="grid">
'''
        
        # Sort wrecks by year for consistent display
        cat_wrecks.sort(key=lambda w: parse_year(w.get('date', '')) or 0)
        
        for wreck in cat_wrecks[:50]:  # Limit to 50 per page
            name = wreck.get('name', 'Unknown')
            wreck_slug = slugify(name)
            sea = wreck.get('sea', 'Unknown location')
            deaths = format_deaths(wreck.get('deaths', ''))
            year = parse_year(wreck.get('date', '')) or '?'
            
            html += f'''      <a href="/wreck/{wreck_slug}/" class="card" style="border-left-color: var(--cat-color);">
        <h3>{name}</h3>
        <p class="meta">{year} • {deaths} casualties • {sea}</p>
      </a>
'''
        
        if len(cat_wrecks) > 50:
            html += f'      <p class="more">...and {len(cat_wrecks) - 50} more. <a href="/wreck/{cat_wrecks[50].get("name", "unknown")}/">See more →</a></p>\n'
        
        html += '''    </div>
  </main>
  <footer>&copy; 2026 Wreckship</footer>
</body>
</html>
'''
        
        with open(f'category/{cls}/index.html', 'w') as f:
            f.write(html)
    
    print(f"Generated {len(categories)} category browse pages")


if __name__ == "__main__":
    print("Starting Wreckship page generation...")
    generate_all_pages()
    generate_year_pages(json.load(open('data/wrecks_combined.json')))
    generate_category_pages(json.load(open('data/wrecks_combined.json')))
    print("Done!")
