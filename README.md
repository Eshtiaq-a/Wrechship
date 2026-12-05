<div align="center">

# Wreckship

**An interactive 3D catalogue of shipwrecks and major maritime incidents**

Explore thousands of documented maritime events on a WebGL globe — search, filter, and open source-backed records for education and historical research.

[Live Demo](https://www.wreckship.me) · [Repository](https://github.com/Eshtiaq-a/Wrechship) · [Attribution](https://www.wreckship.me/attribution/) · [Notable Wrecks](https://www.wreckship.me/wrecks/) · [Explore](https://www.wreckship.me/explore/)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-Vanilla-F7DF1E?logo=javascript&logoColor=black)](index.html)
[![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)](scripts/)
[![Three.js](https://img.shields.io/badge/Three.js-WebGL-000000?logo=threedotjs&logoColor=white)](https://threejs.org/)
[![GitHub last commit](https://img.shields.io/github/last-commit/Eshtiaq-a/Wrechship)](https://github.com/Eshtiaq-a/Wrechship/commits/main)

</div>

---

## Preview

| 3D globe | Notable wrecks | Record page |
| :---: | :---: | :---: |
| ![Wreckship 3D map](docs/images/map-desktop.png) | ![Notable wrecks directory](docs/images/wrecks-directory.png) | ![Wreck detail page](docs/images/wreck-detail.png) |

> **Screenshot backlog (optional):** add captures of `/explore/` collections and the multi-wreck picker overlay when convenient. Place files under `docs/images/` and link them here.

---

## Table of contents

- [About](#about)
- [Features](#features)
- [Technology stack](#technology-stack)
- [Dataset and data sources](#dataset-and-data-sources)
- [Architecture](#architecture)
- [Getting started](#getting-started)
- [Data ingestion and maintenance](#data-ingestion-and-maintenance)
- [SEO and discovery tooling](#seo-and-discovery-tooling)
- [Contributing](#contributing)
- [Roadmap](#roadmap)
- [License and attribution](#license-and-attribution)
- [Security](#security)
- [Acknowledgements](#acknowledgements)

---

## About

**Wreckship** (repository: *Wrechship*) is a static educational web application that maps shipwrecks and major maritime incidents worldwide.

Maritime history is often scattered across encyclopedias, hydrographic datasets, and news archives. Wreckship gathers catalogue entries — name, date, approximate location, vessel class, casualties where known, a short summary, and source links — into one searchable geographic interface.

It is useful for students, journalists, divers researching historical context (not dive planning), hobbyist historians, and anyone exploring how disasters and losses are distributed across the world’s oceans and inland waters.

> **Not for navigation or safety.** Coordinates and casualty figures can be incomplete, approximate, or disputed. Do not use Wreckship for navigation, diving safety, legal decisions, or emergency response.

---

## Features

Verified against the current codebase:

| Feature | What it does |
| --- | --- |
| **Interactive 3D globe** | WebGL scene (Three.js) plotting incidents as selectable markers on a textured Earth. |
| **Search** | Type-ahead search over vessel / incident names in the sidebar. |
| **Class filters** | Chip filters for Military, Passenger/Ferry, Submarine, Submersible, Cargo/Merchant, Environmental, and related classes. |
| **Year range** | Dual sliders limit the visible catalogue by year. |
| **On this day** | Highlights incidents whose calendar month/day match today. |
| **Incident detail panel** | Shows summary, date, waters, coordinates, casualties, class, and source links. |
| **Stacked-marker handling** | Overlapping coordinates are fanned out visually; a multi-wreck picker lets you select each record in a cluster. |
| **Guided tour controls** | Optional tour UI to step through incidents; globe auto-rotate respects `prefers-reduced-motion`. |
| **Deep links** | Open a wreck on the map via `/?wreck=<slug>`. |
| **Notable wreck directory** | [`/wrecks/`](https://www.wreckship.me/wrecks/) lists **200** curated, indexable record pages. |
| **Record pages** | [`/wreck/<slug>/`](https://www.wreckship.me/wreck/titanic/) — facts, provenance, breadcrumbs, related incidents, share control, map CTA. |
| **Explore collections** | Allowlisted thematic hubs under [`/explore/`](https://www.wreckship.me/explore/) (categories and wartime / modern themes). |
| **Background normalization** | A Web Worker (`worker.js`) merges curated + EMODnet feeds, parses dates, and deduplicates for display. |
| **Automated discovery** | Daily GitHub Action proposes new catalogue entries via pull request (never auto-merges to `main`). |
| **Consent-gated analytics** | Optional analytics load only after the visitor grants analytics storage consent. |

---

## Technology stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | HTML5, CSS3, vanilla JavaScript (no bundler / no `package.json` app build) |
| **Visualization** | [Three.js](https://threejs.org/) (CDN), WebGL, canvas globe |
| **Data processing** | Web Worker (`worker.js`); Node helper `scripts/incidents_io.mjs` for catalogue load/save |
| **Automation** | Python 3 ingest scripts; GitHub Actions workflows |
| **Hosting** | Static hosting configured for Netlify (`netlify.toml`, `_headers`); works with any static host |
| **Fonts / assets** | Google Fonts (Bricolage Grotesque, Source Sans 3, JetBrains Mono); Three.js example textures |

There is **no application database** and **no server-side runtime** for the public site — pages and data files are served as static assets.

---

## Dataset and data sources

### Catalogue contents (repository snapshot)

| Source | Approx. records | File |
| --- | --- | --- |
| Curated catalogue | **3,768** | [`data/incidents.js`](data/incidents.js) |
| EMODnet-derived wreck points | **2,049** | [`emodnet_data.js`](emodnet_data.js) |

The browser worker normalizes and deduplicates these feeds before plotting. Counts above are raw file lengths; the map’s “Logged / Shown” counters reflect the post-process set and active filters.

### Record fields

| Field | Meaning |
| --- | --- |
| `name` | Vessel or incident name |
| `date` | Event date (ISO or free-text historical forms) |
| `lat` / `lon` | Geographic coordinates |
| `cls` | Vessel / incident class |
| `deaths` | Casualty figure or `Unknown` |
| `sea` | Waters / region label |
| `precision` | Coordinate quality (`exact`, `approx`, …) |
| `desc` | Short narrative summary |
| `src` | List of source URLs |

### Vessel classes

`military`, `ferry` / `passenger_ferry`, `submarine`, `submersible`, `cargo` / `cargo_merchant`, `enviro` / `environmental`, `other`, `unknown`.

### Provenance and limits

- **Curated rows** are maintained in-repo and may cite Wikipedia, museums, hydrographic, or news links per record.
- **EMODnet Human Activities — Heritage Ship Wrecks** contributes European coastal points (notably France/Ireland coverage in this import). Cite EMODnet / originators when reusing those rows; licences follow each originator’s metadata (often CC BY 4.0 for EMODnet products).
- **Wikidata / Wikipedia** feeds support optional automated ingest (Wikidata typically CC0; Wikipedia text/media under their own licences, commonly CC BY-SA).
- Not every historical wreck is present. Not every field is independently verified. Positions may be approximate.

CSV template for contributions: [`samples/incidents.example.csv`](samples/incidents.example.csv).

Full site-facing notes: [Attribution](https://www.wreckship.me/attribution/).

---

## Architecture

```mermaid
flowchart LR
  subgraph sources [Data sources]
    W[Wikipedia year lists]
    WD[Wikidata]
    CSV[CSV / JSON drops]
    EMO[EMODnet export]
  end

  subgraph ingest [Ingest & generation]
    PY[Python ingest scripts]
    GEN[generate_wreck_pages.py]
    CAT[data/incidents.js]
  end

  subgraph browser [Static site]
    IDX[index.html + Three.js]
    WRK[worker.js]
    SEO["/wrecks /wreck /explore"]
  end

  W --> PY
  WD --> PY
  CSV --> PY
  PY --> CAT
  EMO --> IDX
  CAT --> IDX
  CAT --> GEN
  GEN --> SEO
  IDX --> WRK
  WRK --> IDX
```

### Project layout (simplified)

```text
├── index.html                 # 3D map application
├── pages.css                  # Shared styles for content pages
├── worker.js                  # Catalogue normalize / dedupe worker
├── analytics.js               # Consent-gated analytics bootstrap
├── cookie-consent.js
├── emodnet_data.js            # EMODnet-derived points
├── data/
│   ├── incidents.js           # Curated catalogue
│   ├── seo_aliases.json       # Verified URL alias map
│   ├── seo_collections.json   # Allowlisted Explore hubs
│   └── incoming/              # Drop folder for CSV/JSON imports
├── wrecks/                    # Notable wreck directory
├── wreck/<slug>/              # Generated record pages (+ alias redirects)
├── explore/                   # Thematic collection pages
├── scripts/
│   ├── ingest_incidents.py
│   ├── wikipedia_shipwrecks.py
│   ├── generate_wreck_pages.py
│   ├── generate_social_cards.py
│   ├── incidents_io.mjs
│   └── qa/                    # SEO baseline & integrity checks
├── samples/incidents.example.csv
├── assets/social/             # Open Graph cards
├── docs/images/               # README screenshots
├── netlify.toml / _headers
└── .github/workflows/         # Scheduled ingest → review PRs
```

---

## Getting started

### Prerequisites

- [Git](https://git-scm.com/)
- [Python 3](https://www.python.org/) (stdlib HTTP server is enough for local browsing)
- [Node.js](https://nodejs.org/) **20+** if you run catalogue I/O helpers or SEO QA scripts
- Optional: `Pillow` only if regenerating social cards (`scripts/generate_social_cards.py`)
- Optional: `PyPDF2` only if using `analyze_pdf.py` (see `requirements.txt`)

No `npm install` is required to view the site.

### Run locally

```bash
git clone https://github.com/Eshtiaq-a/Wrechship.git
cd Wrechship
python3 -m http.server 8080
```

Open [http://localhost:8080](http://localhost:8080).

Useful paths:

| Path | Content |
| --- | --- |
| `/` | Interactive globe |
| `/wrecks/` | Notable directory |
| `/explore/` | Collections hub |
| `/wreck/titanic/` | Example record page |
| `/about/`, `/attribution/`, `/privacy/`, `/cookies/` | Site pages |

---

## Data ingestion and maintenance

Catalogue writes go through [`scripts/ingest_incidents.py`](scripts/ingest_incidents.py). Prefer **`--dry-run`** until you are ready to modify `data/incidents.js`.

### Preview vs write

```bash
# Preview automatic discovery (Wikipedia year lists + Wikidata + incoming drops)
python3 scripts/ingest_incidents.py auto --dry-run

# Apply automatic discovery (writes the catalogue)
python3 scripts/ingest_incidents.py auto

# Validate catalogue structure
python3 scripts/ingest_incidents.py validate
```

### Manual imports

```bash
python3 scripts/ingest_incidents.py from-csv samples/incidents.example.csv --dry-run
python3 scripts/ingest_incidents.py from-csv path/to/file.csv

python3 scripts/ingest_incidents.py from-wikidata --since 2025-01-01 --dry-run

# Drop files into data/incoming/ then:
python3 scripts/ingest_incidents.py from-incoming --dry-run
```

### Automated GitHub workflow

[`.github/workflows/auto-ingest-new-wrecks.yml`](.github/workflows/auto-ingest-new-wrecks.yml) runs on a schedule, discovers candidates, and opens a **review pull request**. It does not push directly to `main`.

Geocode lookups used during Wikipedia discovery are cached in `data/geocode_cache.json`.

---

## SEO and discovery tooling

Static record / collection pages are generated from the catalogue:

```bash
python3 scripts/generate_wreck_pages.py --limit 200
python3 scripts/generate_social_cards.py   # requires: pip install pillow
node scripts/qa/seo_baseline.mjs
python3 scripts/qa/seo_integrity_test.py
```

Design notes live under [`docs/`](docs/): [`seo-discovery-audit.md`](docs/seo-discovery-audit.md), [`measurement-plan.md`](docs/measurement-plan.md), [`seo-implementation-report.md`](docs/seo-implementation-report.md).

---

## Contributing

Contributions are welcome: bug reports, UX fixes, documentation, dataset corrections, and carefully sourced new incidents.

1. Fork the repository and create a feature branch from `main`.
2. Make focused changes.
3. Validate what you touched:
   - Browse the site via `python3 -m http.server`
   - For catalogue edits: `python3 scripts/ingest_incidents.py validate`
   - For SEO page changes: run the QA commands above
4. Open a pull request describing the change and linking sources for any data updates.

**Dataset submissions** should include credible public sources and clear attribution. Do not contribute proprietary hydrographic extracts or other material you are not licensed to share.

Please use [GitHub Issues](https://github.com/Eshtiaq-a/Wrechship/issues) for public discussion. Review timing is not guaranteed.

---

## Roadmap

Ideas under consideration (not commitments):

- Additional Explore screenshots and mobile UI polish documentation
- Broader coverage of remaining globe analytics funnel events
- Continued alias / duplicate cleanup as new ingest PRs land
- Stronger contributor guides for CSV imports

Feature requests are welcome via Issues.

---

## License and attribution

- **Software:** [MIT License](LICENSE) © 2026 Eshtiaq Ahmad
- **Third-party data, imagery, and linked articles** remain under their own licences and terms. See [Attribution](https://www.wreckship.me/attribution/) and each record’s `src` links.
- The MIT licence covers this repository’s code and original project files; it does **not** re-license Wikipedia, EMODnet originators, or other external content.

---

## Security

If you believe you have found a security issue in Wreckship:

1. Prefer a private report via GitHub’s [private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability) when enabled for the repository, or open a high-level Issue **without** sharing exploit details publicly.
2. Do not open public issues that include secrets, tokens, or personal data.

This project is a static site. Treat any credential found in Git history as compromised and rotate it — removing a file from `main` does not erase history.

---

## Acknowledgements

- [Three.js](https://threejs.org/) — WebGL rendering
- [EMODnet Human Activities](https://emodnet.ec.europa.eu/en/human-activities) — heritage wreck points used in the European import
- [Wikidata](https://www.wikidata.org/) / [Wikipedia](https://www.wikipedia.org/) — optional discovery sources and many per-record citations
- [cdnjs](https://cdnjs.com/) — script CDN
- Font authors of Bricolage Grotesque, Source Sans 3, and JetBrains Mono

Thanks to everyone who files corrections and carefully sourced catalogue improvements.
