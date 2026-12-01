# Wreckship

Interactive 3D map and catalogue of documented shipwrecks and major maritime incidents.

**Live site:** [https://www.wreckship.me](https://www.wreckship.me)

![Wreckship 3D map](docs/images/map-desktop.png)

## What it is

Wreckship is a static web app that plots thousands of maritime incidents on a WebGL globe. Visitors can search, filter by vessel class and year, open source-backed records, and browse curated SEO pages for notable wrecks.

| Surface | What you get |
| --- | --- |
| `/` | 3D globe, search, filters, incident detail panel |
| `/wrecks/` | Directory of 200 curated wreck pages |
| `/wreck/<slug>/` | Per-wreck facts, coordinates, sources, map deep link |

![Notable wrecks directory](docs/images/wrecks-directory.png)

![RMS Titanic wreck page](docs/images/wreck-detail.png)

## Dataset

- **~5,660** incidents shown on the map (curated catalogue + EMODnet-derived records)
- Fields: name, date, lat/lon, class, casualties, waters, precision, description, sources
- **200** indexable wreck pages for major incidents
- Catalogue file: [`data/incidents.js`](data/incidents.js)
- CSV import template: [`samples/incidents.example.csv`](samples/incidents.example.csv)

Vessel classes: Military, Passenger/Ferry, Submarine, Submersible, Cargo/Merchant, Environmental, Other, Unknown.

## Stack

- Vanilla HTML / CSS / JS (no framework build step)
- [Three.js](https://threejs.org/) (WebGL globe)
- Web Worker for catalogue normalize / dedupe (`worker.js`)
- Netlify / Vercel static hosting
- Google Analytics 4 + Tag Manager (consent-gated)
- Optional ingest from Wikidata via Python (`scripts/ingest_incidents.py`)

## Run locally

```bash
git clone https://github.com/Eshtiaq-a/Wrechship.git
cd Wrechship
python3 -m http.server 8080
```

Open [http://localhost:8080](http://localhost:8080).

## Project layout

```text
├── index.html              # 3D map app
├── pages.css               # Shared styles for content pages
├── analytics.js            # GA4 / GTM (loads after analytics consent)
├── cookie-consent.js
├── worker.js               # Incident processing worker
├── emodnet_data.js         # EMODnet-derived records
├── data/incidents.js       # Curated catalogue
├── wrecks/                 # Wreck directory
├── wreck/<slug>/           # Generated wreck SEO pages
├── about/ attribution/ contact/ privacy/ cookies/
├── scripts/
│   ├── ingest_incidents.py
│   ├── generate_wreck_pages.py
│   └── incidents_io.mjs
├── samples/incidents.example.csv
├── netlify.toml / _headers
└── docs/images/            # README screenshots
```

## Catalogue ingest

```bash
# Validate
python3 scripts/ingest_incidents.py validate

# Import a CSV
python3 scripts/ingest_incidents.py from-csv samples/incidents.example.csv --dry-run

# Pull recent Wikidata shipwrecks
python3 scripts/ingest_incidents.py from-wikidata --since 2025-01-01 --dry-run

# Regenerate SEO wreck pages + sitemap
python3 scripts/generate_wreck_pages.py
```

Drop files into `data/incoming/` and run `from-incoming` when batching imports. The weekly GitHub Action opens a **pull request** for Wikidata updates — review before merge.

## License

[MIT](LICENSE)

## Contact

- Product / research: eshtiaqahmad27@gmail.com
- Technical: eshtiaqahmad14@gmail.com
