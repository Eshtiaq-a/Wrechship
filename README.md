<div align="center">

# Wreckship

**An open global shipwreck database & interactive 4K 3D WebGL globe**

Explore **20,938** documented shipwrecks and maritime disasters worldwide (1615–2026) — search by vessel, year, or category, locate nearby coastal wrecks, inspect verified coordinates and primary archival sources, and export records in GeoJSON, CSV, KML, or GPX.

[Live Website](https://www.wreckship.me/) · [Interactive 3D Globe](https://www.wreckship.me/globe/) · [Notable Wrecks](https://www.wreckship.me/wrecks/) · [Explore Collections](https://www.wreckship.me/explore/) · [By Year](https://www.wreckship.me/year/) · [By Category](https://www.wreckship.me/category/) · [Public API](https://www.wreckship.me/api/)

[![Live Site](https://img.shields.io/badge/Live-www.wreckship.me-2548f5?logo=cloudflare&logoColor=white)](https://www.wreckship.me/)
[![Catalogue](https://img.shields.io/badge/Records-20%2C938%20Wrecks-0ea5e9)](https://www.wreckship.me/wrecks/)
[![4K WebGL Globe](https://img.shields.io/badge/3D%20Globe-4K%20PBR%20WebGL-38bdf8?logo=threedotjs&logoColor=white)](https://www.wreckship.me/globe/)
[![Budget](https://img.shields.io/badge/Infrastructure-%240%20Cloudflare%20Pages-F38020?logo=cloudflarepages&logoColor=white)](https://www.wreckship.me/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![GitHub last commit](https://img.shields.io/github/last-commit/Eshtiaq-a/Wrechship)](https://github.com/Eshtiaq-a/Wrechship/commits/main)

<br>

[![Wreckship 4K Interactive 3D Shipwreck Globe](docs/images/globe-terminator.jpg)](https://www.wreckship.me/globe/)

<sub><em>Interactive 4K WebGL globe featuring custom GLSL day/night terminator, ocean specular glint, independent rotating 3D clouds, Fresnel Rayleigh atmosphere, and 22,953 plotted shipwreck markers.</em></sub>

</div>

---

## Visual Showcase

### 4K Interactive 3D Globe — Lighting Modes & Space Shaders

Built in vanilla Three.js with custom GLSL shaders and self-hosted 4K NASA Blue Marble / Black Marble textures (automatically stepping down to lightweight 2K maps + `globe-slim.json` on mobile):

| Auto Day / Night Terminator (`◐`) | Full Day 4K Relief & Clouds (`☀`) | Night City Lights (`☾`) |
| :---: | :---: | :---: |
| ![Auto Day Night Terminator](docs/images/globe-terminator.jpg) | ![Full Day 4K Earth Relief](docs/images/globe-day-relief.jpg) | ![NASA Black Marble Night City Lights](docs/images/globe-night-lights.jpg) |
| Real-time twilight scatter, ocean specular glint & drifting cloud shadows | Crisp 4K topographic relief, bathymetry & Rayleigh horizon rim | Golden NASA Black Marble city lights with crisp wreck markers above clouds |

### Platform Pages & Editorial Dossiers

| Homepage | 200 Notable Wrecks Directory | Edge-Rendered Wreck Dossiers |
| :---: | :---: | :---: |
| ![Wreckship Homepage](docs/images/hero-desktop.jpg) | ![Notable Wrecks Directory](docs/images/wrecks-directory.jpg) | ![RMS Titanic Editorial Dossier](docs/images/wreck-dossier.jpg) |

### Mobile-First Experience

Tailored for phones (`<= 1023px`) without touching the desktop experience (`>= 1024px`): full 16:9 ship framing, zero-overflow dossiers, unobstructed 3D globe with bottom controls, native swipeable bottom sheets, pinch-to-zoom, and instant **Near Me** focus with one-tap rotation pause/resume.

<div align="center">

| Full-Ship Mobile Hero | Unobstructed 3D Globe | Near Me & Rotation Control |
| :---: | :---: | :---: |
| <img src="docs/images/mobile-hero.jpg" alt="Wreckship Mobile Hero" width="230"> | <img src="docs/images/mobile-globe.jpg" alt="Wreckship Mobile 3D Globe" width="230"> | <img src="docs/images/mobile-near-me.jpg" alt="Wreckship Mobile Near Me" width="230"> |

</div>

---

## About Wreckship

**Wreckship** ([www.wreckship.me](https://www.wreckship.me/)) is a free, open-source maritime history archive and interactive 3D map documenting **20,938 shipwrecks and maritime incidents** across the world's oceans, seas, straits, rivers, and lakes.

Maritime disaster records are often scattered across hydrographic archives, encyclopedias, and historical logs. Wreckship consolidates vessel names, dates, geographic coordinates, coordinate precision labels, casualty figures where documented, vessel classes, archival narratives, and external citations into one fast, searchable platform running on **$0 static + edge infrastructure**.

> **Educational & historical use only:** Wreckship is not a nautical chart, navigation aid, diving safety service, or official maritime authority. Coordinates and casualty figures can be approximate or disputed across historical sources.

---

## Key Features

| Feature | Description |
| --- | --- |
| **4K 3D WebGL Globe** | [`www.wreckship.me/globe/`](https://www.wreckship.me/globe/) — Custom GLSL Earth (4K Day/Night + rotating 3D clouds + ocean specular + Rayleigh Fresnel atmosphere), 22,953 plotted markers, **Near Me** geolocation finder, stacked-marker cluster picker, guided *On This Day* tour, Historical Coastline overlays, AIS traffic layer, and one-tap rotation pause/resume. |
| **Notable Wrecks Directory** | [`www.wreckship.me/wrecks/`](https://www.wreckship.me/wrecks/) — Visual directory of the 200 most famous and deadliest maritime disasters with archival photos, instant filtering, and `content-visibility` performance. |
| **Thematic, Year & Category Hubs** | [`/explore/`](https://www.wreckship.me/explore/), [`/year/`](https://www.wreckship.me/year/) (166 timelines), and [`/category/`](https://www.wreckship.me/category/) (6 vessel classes) for top-down historical discovery. |
| **20,938 Edge-Rendered Wreck Pages** | [`/wreck/titanic/`](https://www.wreckship.me/wreck/titanic/) — Dedicated SSR dossiers with coordinates, 1-click Copy Coordinates, Compare Wreck CTA, primary citations, related incidents, `WebPage` + `Place` + `FAQPage` + `BreadcrumbList` JSON-LD, and GIS exports. |
| **Free Public API & GIS Exports** | [`www.wreckship.me/api/`](https://www.wreckship.me/api/) — Unauthenticated, CORS-enabled per-wreck endpoints returning **GeoJSON**, **CSV**, **KML** (Google Earth), and **GPX** (GPS devices). |
| **$0 Edge Architecture** | Static-first `dist/` bundle + 28 sharded JSON chunks + compact mobile `globe-slim.json` served via Cloudflare Pages & Functions. |

---

## Public API & Data Exports

Every wreck in the 20,938-record catalogue is accessible via free, CORS-enabled endpoints documented at [www.wreckship.me/api/](https://www.wreckship.me/api/):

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
| **Frontend & 3D** | Semantic HTML5, CSS3, vanilla JavaScript, [Three.js](https://threejs.org/) WebGL + custom GLSL shaders, Web Worker (`worker.js`), self-hosted 4K/2K NASA Earth textures |
| **Build Pipeline** | `esbuild` (`scripts/build.mjs`), Python 3 shard generator (`scripts/generate_shards.py`), mobile `globe-slim` compiler (`scripts/generate_globe_slim.mjs`) → `dist/` |
| **Edge SSR & API** | Cloudflare Pages Functions (`functions/wreck/[slug].js`, `functions/api/wreck/[slug].js`, `functions/health.js`) |
| **Hosting & Security** | Cloudflare Pages Free (`_headers` CSP/HSTS/nosniff/immutable textures, `_redirects` 301s, zero paid databases or APIs) |
| **Data & QA** | Protected catalogue `data/incidents.js` (20,938 records) + automated Globe, SEO/AEO/GEO, SSR, and edge-case QA suites |

```mermaid
flowchart LR
  CAT["data/incidents.js (20,938 records)"] --> BUILD["npm run build (esbuild + shards + globe-slim)"]
  BUILD --> DIST["dist/ (static pages + 28 JSON shards + 4K/2K textures)"]
  DIST --> CF["Cloudflare Pages + Functions"]
  CF --> WEB["www.wreckship.me (HTML + 4K 3D Globe)"]
  CF --> API["/api/wreck/{slug}.json|csv|kml|gpx"]
```

---

## Dataset & Provenance

- **Protected Catalogue:** [`data/incidents.js`](data/incidents.js) — **20,938** maritime records across 6 primary vessel classes (`ferry`, `military`, `submarine`, `cargo`, `enviro`, `other`).
- **Primary Data Sources:** [EMODnet Human Activities](https://emodnet.ec.europa.eu/en/human-activities), [Wikipedia](https://www.wikipedia.org/), [Wikidata](https://www.wikidata.org/), NASA Visible Earth / Black Marble textures, and public maritime archives. Full credits: [www.wreckship.me/attribution/](https://www.wreckship.me/attribution/).
- **Coordinate Precision:** Every record explicitly labels position accuracy (`exact`, `approx`, `unknown`) rather than fabricating coordinates.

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

Open `http://localhost:8080` (homepage), `/globe/` (4K 3D globe), `/wrecks/` (directory), `/explore/` (collections), `/year/` (timelines), `/category/` (vessel classes), or `/api/` (API docs).

---

## Verification & Automated QA

```bash
# Full production build (static site + 28 SSR shards + mobile globe-slim chunks)
npm run build

# Verify 3D Globe initialization across 5 Desktop / iPad / Phone profiles
node scripts/qa/test_globe_init.mjs dist/globe/index.html

# Run automated SEO, AEO, GEO, canonical, 301 alias, and Cloudflare limits suite (114 checks)
node scripts/qa/seo_verify_all.mjs

# Run Cloudflare Pages Function & edge-case tests
node scripts/test_functions.mjs
node scripts/test_edge_cases.mjs
```

Full SEO/AEO architecture audits and tracking live in [`docs/seo-aeo/`](docs/seo-aeo/MASTER_AUDIT.md).

---

## Contributing

Contributions are welcome — bug fixes, UI/WebGL improvements, documentation updates, and sourced historical corrections.

1. Fork the repository and create a feature branch from `main`.
2. Keep `data/incidents.js` intact unless submitting a verified, sourced catalogue update via PR.
3. Run `npm run build`, `node scripts/qa/test_globe_init.mjs dist/globe/index.html`, and `node scripts/qa/seo_verify_all.mjs` before opening a pull request.
4. Report bugs or suggest features via [GitHub Issues](https://github.com/Eshtiaq-a/Wrechship/issues) or [www.wreckship.me/contribute/](https://www.wreckship.me/contribute/).

---

## License & Attribution

- **Software:** [MIT License](LICENSE) © 2026 Eshtiaq Ahmad.
- **Third-Party Data:** External datasets, NASA Earth imagery, and linked archival articles (EMODnet, Wikipedia, Wikidata, public archives) remain under their respective licenses. See [www.wreckship.me/attribution/](https://www.wreckship.me/attribution/).
