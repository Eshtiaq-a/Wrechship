<div align="center">

# Wreckship

**An open global shipwreck database & interactive 3D WebGL globe**

Explore **20,930** documented shipwrecks and maritime disasters worldwide (1742–2024) — search by vessel, year, or category, inspect coordinates and primary archival sources, and export records in GeoJSON, CSV, KML, or GPX.

[Live Website](https://www.wreckship.me/) · [Interactive 3D Globe](https://www.wreckship.me/globe/) · [Notable Wrecks](https://www.wreckship.me/wrecks/) · [Explore Collections](https://www.wreckship.me/explore/) · [Public API & Exports](https://www.wreckship.me/api/) · [About & Attribution](https://www.wreckship.me/about/)

[![Live Site](https://img.shields.io/badge/Live-www.wreckship.me-2548f5?logo=cloudflare&logoColor=white)](https://www.wreckship.me/)
[![Catalogue](https://img.shields.io/badge/Records-20%2C930%20Wrecks-0ea5e9)](https://www.wreckship.me/wrecks/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Three.js](https://img.shields.io/badge/Three.js-WebGL-000000?logo=threedotjs&logoColor=white)](https://threejs.org/)
[![Cloudflare Pages](https://img.shields.io/badge/Hosted%20on-Cloudflare%20Pages-F38020?logo=cloudflarepages&logoColor=white)](https://www.wreckship.me/)
[![GitHub last commit](https://img.shields.io/github/last-commit/Eshtiaq-a/Wrechship)](https://github.com/Eshtiaq-a/Wrechship/commits/main)

</div>

---

## Preview

| 3D Globe | Notable Wrecks Directory | Individual Wreck Page |
| :---: | :---: | :---: |
| ![Wreckship 3D Globe](docs/images/map-desktop.png) | ![Notable Wrecks Directory](docs/images/wrecks-directory.png) | ![Wreck Detail Page](docs/images/wreck-detail.png) |

---

## About Wreckship

**Wreckship** ([www.wreckship.me](https://www.wreckship.me/)) is a free, open-source maritime history archive and interactive 3D map documenting **20,930 shipwrecks and maritime incidents** across the world's oceans, seas, straits, rivers, and lakes.

Maritime disaster records are often scattered across hydrographic archives, encyclopedias, and historical logs. Wreckship consolidates vessel names, dates, geographic coordinates, coordinate precision labels, casualty figures where documented, vessel classes, narrative summaries, and external archival citations into one fast, searchable platform built on **$0 static + edge infrastructure**.

> **Educational & historical use only:** Wreckship is not a nautical chart, navigation aid, diving safety service, or official maritime authority. Coordinates and casualty figures can be approximate or disputed across historical sources.

---

## Key Features

| Feature | Description |
| --- | --- |
| **Interactive 3D Globe** | [`www.wreckship.me/globe/`](https://www.wreckship.me/globe/) — Three.js WebGL globe plotting 20,930 documented wrecks with real-time filtering, stacked-marker cluster picker, guided *On This Day* tour, and deep links (`/?wreck=<slug>`). |
| **Notable Wrecks Directory** | [`www.wreckship.me/wrecks/`](https://www.wreckship.me/wrecks/) — Curated directory of 200 major historical maritime disasters. |
| **Curated Explore Collections** | [`www.wreckship.me/explore/`](https://www.wreckship.me/explore/) — Thematic maritime history hubs (World War I, World War II, Titanic-era liners, modern disasters) plus 6 vessel category hubs and 166 yearly disaster timelines. |
| **20,930 Edge-Rendered Wreck Pages** | [`www.wreckship.me/wreck/titanic/`](https://www.wreckship.me/wreck/titanic/) — Dedicated pages with coordinates, casualty records, primary citations, related incidents, `Event` + `BreadcrumbList` JSON-LD, and one-click data exports. |
| **Free Public API & GIS Exports** | [`www.wreckship.me/api/`](https://www.wreckship.me/api/) — Unauthenticated, CORS-enabled per-wreck endpoints returning **GeoJSON**, **CSV**, **KML** (Google Earth), and **GPX** (GPS devices). |
| **Fast Edge Architecture** | Static-first `dist/` bundle + 28 sharded JSON data chunks served via Cloudflare Pages Functions (~96 ms average crawl response time). |

---

## Public API & Data Exports

Every wreck in the 20,930-record catalogue is accessible via free, CORS-enabled endpoints documented at [www.wreckship.me/api/](https://www.wreckship.me/api/):

```bash
# GeoJSON Feature
curl -s "https://www.wreckship.me/api/wreck/titanic.json"

# Flat CSV
curl -s "https://www.wreckship.me/api/wreck/titanic.csv"

# Google Earth KML / GPS GPX
curl -s "https://www.wreckship.me/api/wreck/titanic.kml"
curl -s "https://www.wreckship.me/api/wreck/titanic.gpx"

# Service & catalogue health
curl -s "https://www.wreckship.me/health"
```

---

## Technology Stack & Architecture

| Layer | Technologies |
| --- | --- |
| **Frontend** | Semantic HTML5, CSS3, vanilla JavaScript, [Three.js](https://threejs.org/) WebGL globe, Web Worker (`worker.js`) |
| **Build Pipeline** | `esbuild` (`scripts/build.mjs`) + Python 3 shard generator (`scripts/generate_shards.py`) → `dist/` |
| **Edge SSR & API** | Cloudflare Pages Functions (`functions/wreck/[slug].js`, `functions/api/wreck/[slug].js`, `functions/health.js`) |
| **Hosting & Security** | Cloudflare Pages Free (`_headers` CSP/HSTS/nosniff, `_redirects` 301s, zero paid databases or APIs) |
| **Data & QA** | Protected catalogue `data/incidents.js` (20,930 records) + automated SEO/AEO/function verification suites |

```mermaid
flowchart LR
  CAT["data/incidents.js (20,930 records)"] --> BUILD["npm run build (esbuild + shards)"]
  BUILD --> DIST["dist/ (static pages + 28 JSON shards)"]
  DIST --> CF["Cloudflare Pages + Functions"]
  CF --> WEB["www.wreckship.me (HTML + 3D Globe)"]
  CF --> API["/api/wreck/{slug}.json|csv|kml|gpx"]
```

---

## Dataset & Provenance

- **Protected Catalogue:** [`data/incidents.js`](data/incidents.js) — **20,930** maritime records across 6 primary vessel classes (`ferry`, `military`, `submarine`, `cargo`, `enviro`, `other`).
- **Primary Data Sources:** [EMODnet Human Activities](https://emodnet.ec.europa.eu/en/human-activities), [Wikipedia](https://www.wikipedia.org/), [Wikidata](https://www.wikidata.org/), and public maritime archives. Full credits: [www.wreckship.me/attribution/](https://www.wreckship.me/attribution/).
- **Coordinate Precision:** Every record explicitly labels position accuracy (`exact`, `approx`, `unknown`) rather than inventing coordinates.

---

## Getting Started (Local Development)

### Prerequisites
- [Node.js](https://nodejs.org/) 20+
- [Python 3](https://www.python.org/)

### Build & Run Locally

```bash
git clone https://github.com/Eshtiaq-a/Wrechship.git
cd Wrechship
npm install
npm run build
python3 -m http.server 8080 --directory dist
```

Open `http://localhost:8080` (homepage), `/globe/` (3D globe), `/wrecks/` (directory), `/explore/` (collections), or `/api/` (API docs).

---

## Verification & SEO/AEO QA

```bash
# Full production build (includes 28 data shards for Cloudflare Pages Functions)
npm run build

# Regenerate XML sitemaps & robots.txt for www.wreckship.me
python3 scripts/generate_sitemaps.py --base-url https://www.wreckship.me --scope deployed-static

# Run automated SEO, AEO, canonical, 301 alias, and Cloudflare limits verification
node scripts/qa/seo_verify_all.mjs

# Run Cloudflare Pages Function & edge-case tests
node scripts/test_functions.mjs
node scripts/test_edge_cases.mjs
```

Full SEO/AEO architecture audits and tracking live in [`docs/seo-aeo/`](docs/seo-aeo/MASTER_AUDIT.md).

---

## Contributing

Contributions are welcome — bug fixes, UI improvements, documentation updates, and sourced historical corrections.

1. Fork the repository and create a feature branch from `main`.
2. Keep `data/incidents.js` intact unless submitting a verified, sourced catalogue update via PR.
3. Run `npm run build` and `node scripts/qa/seo_verify_all.mjs` before opening a pull request.
4. Report bugs or suggest features via [GitHub Issues](https://github.com/Eshtiaq-a/Wrechship/issues) or [www.wreckship.me/contribute/](https://www.wreckship.me/contribute/).

---

## License & Attribution

- **Software:** [MIT License](LICENSE) © 2026 Eshtiaq Ahmad.
- **Third-Party Data:** External datasets and linked archival articles (EMODnet, Wikipedia, Wikidata, public archives) remain under their respective licenses. See [www.wreckship.me/attribution/](https://www.wreckship.me/attribution/).
