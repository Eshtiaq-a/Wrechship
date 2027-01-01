#!/usr/bin/env python3
"""Build five crawlable visitor pages from the catalogue.

Pages:
  /marchioness-disaster/
  /deadliest/
  /on-this-day/
  /places/ and country hubs
  /shipwreck-map/
"""

from __future__ import annotations

import json
import re
import subprocess
import unicodedata
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://www.wreckship.me"
TODAY = date.today()

PREFIX_RE = re.compile(
    r"^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|hmnas|rfa|ins|pns|ijn|sms|ssv|sv|rv)\s+",
    re.I,
)

PLACES = [
    {
        "slug": "philippines",
        "name": "Philippines",
        "bbox": (4.0, 21.5, 116.0, 127.5),
        "needles": ("philippin", "manila", "cebu", "mindanao", "luzon", "tablas", "visayan"),
        "blurb": "This hub lists catalogue wrecks in and around Philippine waters, with dates, casualty figures where recorded, and links to each record and the 3D globe.",
    },
    {
        "slug": "india",
        "name": "India",
        "bbox": (6.0, 24.5, 68.0, 90.0),
        "needles": ("india", "mumbai", "bombay", "bengal", "arabian sea", "chennai", "goa"),
        "blurb": "Documented wrecks off the Indian coast and nearby seas, drawn only from catalogue coordinates and place names.",
    },
    {
        "slug": "brazil",
        "name": "Brazil",
        "bbox": (-34.0, 5.5, -54.0, -32.0),
        "needles": ("brazil", "brasil", "rio de janeiro", "santos", "amazon"),
        "blurb": "This hub gathers catalogue records whose coordinates fall in Brazilian waters or whose waters field mentions Brazil.",
    },
    {
        "slug": "argentina",
        "name": "Argentina",
        "bbox": (-56.0, -34.0, -68.5, -53.0),
        "needles": ("argentin", "buenos aires", "patagonia", "rio de la plata"),
        "blurb": "Argentine waters hold catalogue wrecks that never received a dedicated landing page. This hub lists those records with coordinates and record links.",
    },
    {
        "slug": "bangladesh",
        "name": "Bangladesh",
        "bbox": (20.3, 23.8, 88.0, 92.8),
        "needles": ("bangladesh", "bengal", "chittagong", "dhaka", "meghna"),
        "blurb": "This page lists catalogue wrecks in the northern Bay of Bengal and Bangladeshi waters.",
    },
    {
        "slug": "united-states",
        "name": "United States",
        "bbox": (24.0, 49.5, -125.0, -66.5),
        "needles": ("united states", "u.s.a", "gulf of mexico", "great lakes", "chesapeake", "cape hatteras"),
        "blurb": "This hub lists catalogue records whose coordinates fall in a US coastal bounding box, or whose waters field names a US place.",
    },
    {
        "slug": "united-kingdom",
        "name": "United Kingdom",
        "bbox": (49.5, 61.0, -8.8, 2.0),
        "needles": ("united kingdom", "england", "scotland", "wales", "thames", "irish sea", "north sea"),
        "blurb": "This hub collects catalogue wrecks around Britain, including Thames disasters such as the Marchioness.",
    },
]


def ascii_fold(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(ch))


def slugify(name: str) -> str:
    n = ascii_fold(PREFIX_RE.sub("", (name or "").strip().lower()))
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"[\s_]+", "-", n).strip("-")
    n = re.sub(r"-{2,}", "-", n)
    return n[:80] or "wreck"


def deaths_num(val) -> int:
    if val is None:
        return 0
    s = str(val).strip().lower()
    if not s or s in {"unknown", "n/a", "-"}:
        return 0
    m = re.search(r"\d[\d,]*", s.replace(" ", ""))
    if not m:
        return 0
    try:
        return int(m.group(0).replace(",", ""))
    except ValueError:
        return 0


def load_records() -> list[dict]:
    raw = subprocess.check_output(["node", str(ROOT / "scripts" / "incidents_io.mjs"), "load"], cwd=ROOT)
    return json.loads(raw)


def page_shell(title: str, description: str, canonical: str, h1: str, body: str, og: str = "/assets/social/og-explore.png") -> str:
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
  <meta property="og:url" content="{canonical}">
  <meta property="og:title" content="{escape(title)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:image" content="{SITE}{og}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{escape(title)}">
  <meta name="twitter:description" content="{escape(description)}">
  <meta name="twitter:image" content="{SITE}{og}">
  <link rel="icon" type="image/png" href="/favicon.png">
  <link rel="stylesheet" href="/pages.css">
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    "name": {json.dumps(h1)},
    "url": {json.dumps(canonical)},
    "description": {json.dumps(description)},
    "isPartOf": {{"@type": "WebSite", "name": "Wreckship", "url": "{SITE}/"}}
  }}
  </script>
  <script defer src="/cookie-consent.js"></script>
  <script defer src="/analytics.js"></script>
</head>
<body>
  <a href="#main-content" class="skip-link">Skip to main content</a>
  <header class="site-header">
    <div class="brand-group">
      <a href="/" class="brand" aria-label="Wreckship Home"><span class="dot"></span><span class="brand-title">WRECKSHIP</span></a>
    </div>
    <nav aria-label="Main Navigation">
      <ul class="site-nav">
        <li><a href="/">Home</a></li>
        <li><a href="/globe/">Globe</a></li>
        <li><a href="/wrecks/">Wrecks</a></li>
        <li><a href="/explore/">Explore</a></li>
        <li><a href="/deadliest/">Deadliest</a></li>
        <li><a href="/on-this-day/">On this day</a></li>
        <li><a href="/places/">Places</a></li>
        <li><a href="/shipwreck-map/">Map</a></li>
      </ul>
    </nav>
  </header>
  <main id="main-content" class="page-container">
    <article class="content-card">
      <h1>{escape(h1)}</h1>
      {body}
      <p class="last-updated">Educational catalogue only. Not for navigation or diving safety. Updated {TODAY.isoformat()}.</p>
    </article>
  </main>
</body>
</html>
"""


def wreck_link(rec: dict) -> str:
    slug = slugify(str(rec.get("name") or "wreck"))
    name = escape(str(rec.get("name") or "Unknown"))
    date_s = escape(str(rec.get("date") or "Unknown"))
    sea = escape(str(rec.get("sea") or "Unknown waters"))
    deaths = rec.get("deaths")
    death_s = escape(str(deaths)) if deaths not in (None, "") else "Unknown"
    return (
        f'<li><a href="/wreck/{escape(slug)}/">{name}</a>'
        f' <span>— {date_s} · {sea} · casualties: {death_s}</span></li>'
    )


def in_bbox(rec: dict, bbox: tuple[float, float, float, float]) -> bool:
    try:
        lat = float(rec["lat"])
        lon = float(rec["lon"])
    except (KeyError, TypeError, ValueError):
        return False
    lat_min, lat_max, lon_min, lon_max = bbox
    return lat_min <= lat <= lat_max and lon_min <= lon <= lon_max


def place_matches(rec: dict, place: dict) -> bool:
    sea = str(rec.get("sea") or "").lower()
    name = str(rec.get("name") or "").lower()
    # Match place words in the waters field only. Vessel names such as
    # "United States" or "Chesapeake" are not location evidence.
    if any(n in sea for n in place["needles"]):
        return True
    if place["slug"] == "united-states":
        # The US box also covers nearby Canadian and Mexican waters, and many
        # catalogue rows are pinned to a generic point labelled international waters.
        if any(x in sea for x in ("canada", "toronto", "ontario", "quebec", "newfoundland", "nova scotia", "st. lawrence", "mexico", "cuba", "bahamas", "international waters")):
            return False
    return in_bbox(rec, place["bbox"])


def write(path: Path, html: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def build_marchioness(records: list[dict]) -> None:
    rec = next(r for r in records if str(r.get("name")) == "Marchioness")
    body = f"""
      <p class="subtitle">20 August 1989 · River Thames, London · 51 lives lost</p>
      <p>The Marchioness disaster was a collision on the River Thames in London in the early hours of 20 August 1989. The pleasure boat Marchioness sank after being struck by the dredger Bowbelle. Fifty-one people died. This page is the Wreckship landing page for people searching “marchioness disaster”, with the catalogue location, casualty figure, and links to the full record and the 3D map.</p>
      <h2>What the catalogue records</h2>
      <ul>
        <li><strong>Vessel:</strong> Marchioness</li>
        <li><strong>Date:</strong> {escape(str(rec.get("date")))}</li>
        <li><strong>Waters:</strong> {escape(str(rec.get("sea")))}</li>
        <li><strong>Coordinates:</strong> {float(rec["lat"]):.4f}, {float(rec["lon"]):.4f}</li>
        <li><strong>Casualties:</strong> {escape(str(rec.get("deaths")))}</li>
      </ul>
      <p>{escape(str(rec.get("desc") or ""))}</p>
      <h2>Open the record</h2>
      <p><a href="/wreck/marchioness/">Marchioness wreck record</a> · <a href="/globe/?wreck=marchioness">Show on the 3D globe</a> · <a href="/places/united-kingdom/">More UK wrecks</a></p>
      <h2>Why this page exists</h2>
      <p>The facts above come from the Wreckship catalogue entry for Marchioness. They are for historical education, not navigation. Open the wreck record for sources, or use the globe to see the Thames location in context.</p>
      <p>Related Thames and UK records are listed on the United Kingdom places hub. The notable wrecks directory and the interactive map remain the main ways to browse the rest of the catalogue.</p>
    """
    html = page_shell(
        "Marchioness Disaster (1989): 51 Dead on the Thames | Wreckship",
        "The Marchioness disaster: 20 August 1989 Thames collision, 51 lives lost, wreck coordinates, map, and sources.",
        f"{SITE}/marchioness-disaster/",
        "Marchioness disaster",
        body,
    )
    write(ROOT / "marchioness-disaster" / "index.html", html)


def build_deadliest(records: list[dict]) -> None:
    best: dict[str, dict] = {}
    for rec in records:
        n = deaths_num(rec.get("deaths"))
        if n < 100:
            continue
        key = slugify(str(rec.get("name") or ""))
        key = {"steuben": "general-von-steuben"}.get(key, key)
        prev = best.get(key)
        if not prev or n > deaths_num(prev.get("deaths")):
            best[key] = rec
    ranked = sorted(best.values(), key=lambda r: (-deaths_num(r.get("deaths")), str(r.get("name"))))[:25]
    items = "\n".join(
        f"<li><strong>{deaths_num(r.get('deaths')):,}</strong> — {wreck_link(r)[4:]}"
        for r in ranked
    )
    body = f"""
      <p class="subtitle">Ranked by the casualty figure stored in the catalogue</p>
      <p>This list ranks the deadliest shipwrecks in the Wreckship catalogue, including the losses people look up as the top 10 deadliest shipwrecks. The ranking uses only numeric casualty values from the catalogue. Duplicate spellings of the same vessel are collapsed to the highest recorded figure. Estimates differ across historical sources, so treat every number as a documented catalogue value, not a final historical verdict.</p>
      <h2>Deadliest recorded wrecks</h2>
      <ol>
        {items}
      </ol>
      <h2>How to read the ranking</h2>
      <p>Wilhelm Gustloff, Goya, and other 1945 evacuation sinkings dominate the top of this list because the catalogue stores very large death tolls for those losses. Passenger disasters such as Doña Paz appear when their recorded casualties clear the same threshold. Open any record for coordinates, sources, and the 3D map. Wreckship does not invent missing casualty figures, and unknown values are excluded from this ranking.</p>
      <p><a href="/wrecks/">Notable wrecks directory</a> · <a href="/shipwreck-map/">Interactive shipwreck map</a> · <a href="/on-this-day/">On this day</a></p>
    """
    html = page_shell(
        "Deadliest Shipwrecks: Top Catalogue Casualty List | Wreckship",
        "Top deadliest shipwrecks ranked by catalogue casualty figures, with dates, waters, and links to each wreck record and map.",
        f"{SITE}/deadliest/",
        "Deadliest shipwrecks",
        body,
    )
    write(ROOT / "deadliest" / "index.html", html)


def build_on_this_day(records: list[dict]) -> None:
    data = json.loads((ROOT / "data" / "on-this-day.json").read_text(encoding="utf-8"))
    key = TODAY.strftime("%m-%d")
    todays = data.get(key) or []
    # Prefer catalogue rows when the name matches, else use the JSON stub.
    by_name = {str(r.get("name")): r for r in records}
    rows = []
    for item in todays:
        rec = by_name.get(item.get("name"), item)
        rows.append(wreck_link(rec))
    listing = "\n".join(rows) if rows else "<li>No catalogue wrecks are tagged for today’s calendar date.</li>"
    body = f"""
      <p class="subtitle">{TODAY.strftime("%-d %B")}</p>
      <p>On this day in maritime history, Wreckship lists catalogue incidents whose recorded month and day match today’s date. The globe already has an On this day panel. This page makes that list crawlable, shareable, and readable without opening the 3D map. Dates come from the catalogue. Years differ. Open a record for the full summary, coordinates, and sources.</p>
      <h2>Wrecks recorded on {TODAY.strftime("%-d %B")}</h2>
      <ul>
        {listing}
      </ul>
      <h2>Use this page</h2>
      <p>Come back tomorrow for a new list, or open the interactive globe and use the On this day control while you browse. If a vessel name is missing a year, the catalogue date was incomplete and the record still appears only when the month and day are known. This page is rebuilt from <code>data/on-this-day.json</code> and the protected catalogue. It does not add wrecks that are absent from those files.</p>
      <p><a href="/globe/">Open the 3D globe</a> · <a href="/deadliest/">Deadliest wrecks</a> · <a href="/places/">Wrecks by place</a></p>
    """
    html = page_shell(
        f"On This Day in Shipwreck History: {TODAY.strftime('%-d %B')} | Wreckship",
        f"Shipwrecks and maritime incidents recorded on {TODAY.strftime('%-d %B')} in the Wreckship catalogue, with links to records and the 3D map.",
        f"{SITE}/on-this-day/",
        "On this day in shipwreck history",
        body,
    )
    write(ROOT / "on-this-day" / "index.html", html)


def build_places(records: list[dict]) -> None:
    cards = []
    for place in PLACES:
        matched = [r for r in records if place_matches(r, place)]
        matched.sort(key=lambda r: (-deaths_num(r.get("deaths")), str(r.get("name") or "")))
        # Keep pages useful and bounded.
        shown = matched[:40]
        items = "\n".join(wreck_link(r) for r in shown) or "<li>No catalogue records matched this place filter.</li>"
        body = f"""
          <p class="subtitle">{len(matched)} catalogue records matched · showing {len(shown)}</p>
          <p>{escape(place["blurb"])}</p>
          <p>Matching uses catalogue coordinates inside a coastal bounding box, or a place name in the waters field. Positions can be approximate. This is not a complete national wreck inventory and not a dive guide.</p>
          <h2>Documented wrecks</h2>
          <ul>
            {items}
          </ul>
          <p><a href="/places/">All place hubs</a> · <a href="/near-me/">Shipwrecks near me</a> · <a href="/globe/">3D globe</a></p>
          <h2>About this hub</h2>
          <p>Each listed wreck links to its own record. Casualty figures and coordinates are copied from the catalogue and may be incomplete or disputed. Use the record page for sources before citing a figure.</p>
        """
        html = page_shell(
            f"Shipwrecks in {'the ' if place['slug'] in {'united-states', 'united-kingdom'} else ''}{place['name']}: Map & Catalogue | Wreckship",
            f"Documented shipwrecks in {'the ' if place['slug'] in {'united-states', 'united-kingdom'} else ''}{place['name']} from the Wreckship catalogue, with dates, waters, casualty figures, and map links.",
            f"{SITE}/places/{place['slug']}/",
            f"Shipwrecks in {'the ' if place['slug'] in {'united-states', 'united-kingdom'} else ''}{place['name']}",
            body,
        )
        write(ROOT / "places" / place["slug"] / "index.html", html)
        cards.append(
            f'<li><a href="/places/{place["slug"]}/">Shipwrecks in {"the " if place["slug"] in {"united-states", "united-kingdom"} else ""}{escape(place["name"])}</a> — {len(matched)} matched records</li>'
        )

    index_body = f"""
      <p class="subtitle">Country hubs for browsing wrecks by waters and place name</p>
      <p>These place pages help people who search for shipwrecks in a country rather than a single vessel. Each hub lists catalogue records only. It does not claim to include every wreck in that country’s waters.</p>
      <h2>Place hubs</h2>
      <ul>
        {''.join(cards)}
      </ul>
      <h2>Other ways to browse</h2>
      <p>Use <a href="/near-me/">Shipwrecks near me</a> for a distance search, <a href="/shipwreck-map/">the shipwreck map</a> for the global view, and <a href="/year/">year timelines</a> for chronological browsing. Coordinates on every record are educational. They are not for navigation.</p>
      <p>If a country is missing, the catalogue either lacks enough clearly located records or the place name is too ambiguous to publish a hub. New hubs should be added only when the match list is real and the page can explain its limits.</p>
    """
    write(
        ROOT / "places" / "index.html",
        page_shell(
            "Shipwrecks by Place: Country Hubs | Wreckship",
            "Browse Wreckship catalogue wrecks by country, including the Philippines, India, Brazil, Argentina, Bangladesh, the United States, and the United Kingdom.",
            f"{SITE}/places/",
            "Shipwrecks by place",
            index_body,
        ),
    )


def build_map(records: list[dict]) -> None:
    body = f"""
      <p class="subtitle">{len(records):,} catalogue records · interactive 3D globe</p>
      <p>Wreckship’s shipwreck map is an interactive 3D globe of documented maritime incidents. Use it to find a wrecked ship on a map, open a sunken ship’s record, and see where catalogue coordinates place each incident. This page explains what the globe shows, how to open a wreck, and where the coordinates come from.</p>
      <h2>Open the map</h2>
      <p><a href="/globe/">Launch the interactive 3D shipwreck map</a></p>
      <p>The globe plots catalogue coordinates, lets you filter by vessel class and year, and opens a record when you select a marker. Stacked markers use a picker so overlapping wrecks stay selectable. On phones, Near Me can focus wrecks around a location you choose. The map is for exploration and teaching. It is not a nautical chart.</p>
      <h2>What you can do on the map</h2>
      <ul>
        <li>Search a vessel or incident name and fly to its catalogue position.</li>
        <li>Filter military, ferry, submarine, cargo, and environmental records.</li>
        <li>Limit the view by year, then open the matching wreck page.</li>
        <li>Use On this day to see incidents that share today’s calendar date.</li>
        <li>Export a record as GeoJSON, CSV, KML, or GPX from the wreck page or API.</li>
      </ul>
      <h2>Map coverage and limits</h2>
      <p>The catalogue currently holds {len(records):,} records. Not every historical wreck has a reliable coordinate, and some positions are approximate. Duplicate spellings can exist until they are reviewed. Place hubs, year timelines, and the notable wrecks directory are the text alternatives if you do not want to use the globe. Start with <a href="/places/">places</a>, <a href="/deadliest/">deadliest wrecks</a>, or <a href="/wrecks/">notable wrecks</a>.</p>
    """
    write(
        ROOT / "shipwreck-map" / "index.html",
        page_shell(
            "Interactive Shipwreck Map: 3D Globe of Documented Wrecks | Wreckship",
            "Open the Wreckship interactive shipwreck map. Browse documented wreck locations on a 3D globe, filter by year and vessel class, and open each record.",
            f"{SITE}/shipwreck-map/",
            "Interactive shipwreck map",
            body,
            og="/assets/social/og-default.png",
        ),
    )


def main() -> int:
    records = load_records()
    build_marchioness(records)
    build_deadliest(records)
    build_on_this_day(records)
    build_places(records)
    build_map(records)
    print("wrote visitor pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
