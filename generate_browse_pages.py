#!/usr/bin/env python3
"""
Generate year and category browse pages for Wreckship.
"""

import json
from pathlib import Path

DATA_FILE = Path("data/wrecks_combined.json")
BASE_URL = "https://www.wreckship.me"

# Category labels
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

def generate_year_pages(wrecks):
    """Generate year browse pages."""
    years = sorted(set(parse_year(w.get('date', '')) for w in wrecks if parse_year(w.get('date', ''))))
    
    for year in years:
        year_wrecks = [w for w in wrecks if parse_year(w.get('date', '')) == year and w.get('name') and w['name'].strip().lower() != 'unknown']
        
        year_dir = Path('year') / str(year)
        year_dir.mkdir(parents=True, exist_ok=True)
        
        year_wrecks.sort(key=lambda w: w.get('name', ''))
        
        html_parts = ['''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>''', str(year), ''' Maritime Disasters | Wreckship</title>
  <meta name="description" content="Browse ''', str(len(year_wrecks)), ''' shipwrecks and maritime incidents that occurred in ''', str(year), '''. Explore locations, casualties, and historical details.">
  <link rel="canonical" href="''', BASE_URL, '''/year/''', str(year), '''/">
  <meta name="robots" content="index,follow">
  
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Wreckship">
  <meta property="og:locale" content="en_US">
  <meta property="og:url" content="''', BASE_URL, '''/year/''', str(year), '''/">
  <meta property="og:title" content="''', str(year), ''' Maritime Disasters | Wreckship">
  <meta property="og:description" content="Browse ''', str(len(year_wrecks)), ''' shipwrecks that occurred in ''', str(year), '''.">
  <meta property="og:image" content="''', BASE_URL, '''/assets/social/og-default.png">
  
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="''', str(year), ''' Maritime Disasters | Wreckship">
  <meta name="twitter:description" content="Browse ''', str(len(year_wrecks)), ''' shipwrecks that occurred in ''', str(year), '''.">
  
  <link rel="icon" href="/favicon.png">
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;600;700&family=Source+Sans+3:wght@400;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/pages.css">
</head>
<body>
  <a href="#main" class="skip-link">Skip to content</a>
  <header class="site-header">
    <a href="/" class="brand"><span class="dot"></span>WRECKSHIP</a>
    <nav><a href="/">Map</a> <a href="/wrecks/">Wrecks</a> <a href="/year/''', str(year), '''/" class="active">''', str(year), '''</a></nav>
  </header>
  
  <main id="main" class="page-container">
    <h1>Maritime Disasters in ''', str(year), '''</h1>
    <p>''', str(len(year_wrecks)), ''' shipwrecks and incidents documented in our catalogue.</p>
    
    <div class="grid">
''']
        
        for wreck in year_wrecks[:50]:
            name = wreck.get('name', 'Unknown')
            wreck_slug = slugify(name)
            cls = wreck.get('cls', 'other')
            sea = wreck.get('sea', 'Unknown location')
            deaths = format_deaths(wreck.get('deaths', ''))
            color = get_category_color(cls)
            
            html_parts.append(f'''      <a href="/wreck/{wreck_slug}/" class="card" style="border-left-color: {color};">
        <h3>{name}</h3>
        <p class="meta">{deaths} casualties • {sea}</p>
      </a>
''')
        
        if len(year_wrecks) > 50:
            html_parts.append(f'      <p class="more">...and {len(year_wrecks) - 50} more wrecks in {year}.</p>\n')
        
        html_parts.append('''    </div>
  </main>
  <footer>&copy; 2026 Wreckship</footer>
</body>
</html>
''')
        
        with open(f'year/{year}/index.html', 'w') as f:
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
        
        html_parts = ['''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>''', label, ''' Wrecks | Wreckship</title>
  <meta name="description" content="Browse ''', str(len(cat_wrecks)), ''' ''' , label, ''' shipwrecks and maritime incidents. Explore locations, casualties, and historical details.">
  <link rel="canonical" href="''', BASE_URL, '''/category/''', cls, '''/">
  <meta name="robots" content="index,follow">
  
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Wreckship">
  <meta property="og:locale" content="en_US">
  <meta property="og:url" content="''', BASE_URL, '''/category/''', cls, '''/">
  <meta property="og:title" content="''', label, ''' Wrecks | Wreckship">
  <meta property="og:description" content="Browse ''', str(len(cat_wrecks)), ''' ''' , label, ''' shipwrecks.">
  <meta property="og:image" content="''', BASE_URL, '''/assets/social/og-default.png">
  
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="''', label, ''' Wrecks | Wreckship">
  <meta name="twitter:description" content="Browse ''', str(len(cat_wrecks)), ''' ''' , label, ''' shipwrecks.">
  
  <link rel="icon" href="/favicon.png">
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;600;700&family=Source+Sans+3:wght@400;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/pages.css">
  <style>
    :root {
      --cat-color: ''', color, ''';
    }
  </style>
</head>
<body>
  <a href="#main" class="skip-link">Skip to content</a>
  <header class="site-header">
    <a href="/" class="brand"><span class="dot" style="background: var(--cat-color);"></span>WRECKSHIP</a>
    <nav><a href="/">Map</a> <a href="/wrecks/">Wrecks</a> <a href="/category/''', cls, '''/" class="active">''', label, '''</a></nav>
  </header>
  
  <main id="main" class="page-container">
    <h1>''', label, ''' Shipwrecks</h1>
    <p>''', str(len(cat_wrecks)), ''' incidents in this category.</p>
    
    <div class="grid">
''']
        
        for wreck in cat_wrecks[:50]:
            name = wreck.get('name', 'Unknown')
            wreck_slug = slugify(name)
            sea = wreck.get('sea', 'Unknown location')
            deaths = format_deaths(wreck.get('deaths', ''))
            year = parse_year(wreck.get('date', '')) or '?'
            
            html_parts.append(f'''      <a href="/wreck/{wreck_slug}/" class="card" style="border-left-color: var(--cat-color);">
        <h3>{name}</h3>
        <p class="meta">{year} • {deaths} casualties • {sea}</p>
      </a>
''')
        
        if len(cat_wrecks) > 50:
            html_parts.append(f'      <p class="more">...and {len(cat_wrecks) - 50} more.</p>\n')
        
        html_parts.append('''    </div>
  </main>
  <footer>&copy; 2026 Wreckship</footer>
</body>
</html>
''')
        
        with open(f'category/{cls}/index.html', 'w') as f:
            f.write(''.join(html_parts))
    
    print(f"Generated {len(categories)} category browse pages")

if __name__ == "__main__":
    with open(DATA_FILE) as f:
        wrecks = json.load(f)
    
    print(f"Loaded {len(wrecks)} wrecks")
    generate_year_pages(wrecks)
    generate_category_pages(wrecks)
    print("Done!")