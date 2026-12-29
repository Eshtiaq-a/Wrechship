# Wreckship — Competitive Intelligence & SERP Authority Analysis ($0 Strategy)

**Date:** 2026-12-30  
**Scope:** Organic search, Answer Engine Optimization (AEO), and topical authority benchmarking against real maritime history, hydrographic, and shipwreck platforms.  
**Budget Constraint:** Strictly **$0** (no paid backlinks, no paid PR, no ad spend, no paid SEO suites).

---

## 1. Executive Summary

Wreckship (`www.wreckship.me`) competes in a specialized knowledge vertical dominated by legacy community databases, government hydrographic portals, encyclopedic wikis, and regional maritime museums. Crucially, **no single incumbent combines**:
1. A fast, un-paywalled **interactive 3D global shipwreck globe** (`/globe/`) with 20,930 plotted records;
2. Clean, answer-first **HTML entity & collection pages** with `CollectionPage`, `ItemList`, `BreadcrumbList`, and `Event`/`Dataset` structured data; and
3. Free, zero-auth **machine-readable per-wreck geospatial exports** (`.json`, `.csv`, `.kml`, `.gpx` via `/api/`).

GSC baseline data (`docs/seo-aeo/BASELINE_METRICS.md`) shows Wreckship already achieves **15.79% CTR in Google Generative AI features** (5.4× its 2.9% Web Search CTR) even with only 5 indexed pages. Closing technical indexing gaps and out-executing incumbents on structured summaries, geospatial usability, and open data exports represents the highest-leverage $0 growth path.

---

## 2. Competitor Landscape Matrix

| Competitor | Primary Focus & Coverage | Core Strengths | Key Gaps & Weaknesses | Wreckship Advantage |
|---|---|---|---|---|
| **WreckSite** (`wrecksite.eu`) | Global community shipwreck database (hundreds of thousands of losses; dense in Europe, UK/Ireland, North America) | Multi-decade domain authority (launched early 2000s); deep vessel metadata (IMO/O.N., builder, tonnage, depth, crew); UKHO/hydrographic chart integration; archival photos; "Wreck of the Day"; ranks strongly for long-tail vessel names | Legacy dense UI; deep search, map layers, and hydrographic details gated behind registration/paid tiers; no modern 3D globe; limited open geospatial API/downloads; minimal AEO answer-first summaries | Zero-auth interactive 3D globe; modern accessible HTML; free per-wreck GeoJSON/CSV/KML/GPX exports; structured `@graph` JSON-LD |
| **NOAA Office of National Marine Sanctuaries (ONMS) & Coast Survey (AWOIS / ENC)** | U.S. national marine sanctuaries (~3,000 estimated vessels, e.g., Thunder Bay, Monterey Bay, Mallows Bay Ghost Fleet) + U.S. charted wrecks & obstructions | Authoritative `.gov` trust; strong archaeological & legal context (NMSA, NHPA, Sunken Military Craft Act); educational curriculum guides; official ENC/AWOIS navigational hazard data | Strictly U.S. waters; fragmented across separate portals (`sanctuaries.noaa.gov` vs `nauticalcharts.noaa.gov`); no global comparative timeline or unified consumer 3D globe | Global 20,930-record scope; unified hub-and-spoke browsing across eras, vessel classes, and years; single-click 3D globe inspection |
| **EMODnet Human Activities** (`emodnet.ec.europa.eu`) | European & global charted shipwrecks (integrating SHOM, Historic England, Ireland NMS, OXREP Roman wrecks, and UKHO worldwide dataset) | Authoritative EU institutional GIS portal; open OGC WMS/WFS services and R/Python (`emodnet.wfs`) programmatic access; statutory protection & bathymetric attributes | Specialist GIS viewer with poor HTML discoverability for individual vessel queries; no narrative context, timelines, or editorial collections; minimal organic SERP footprint for vessel names | Crawl-friendly HTML pages for individual wrecks, years, categories, and collections; transparent attribution to EMODnet/open sources; accessible to non-GIS researchers |
| **Wikipedia & WikiProject Shipwrecks** | Global encyclopedic articles + chronological (`List of shipwrecks in...`) and regional (`Atlantic Ocean`, `Great Lakes`, etc.) lists | Dominant top-of-funnel SERP authority; extensive inline citations; dense cross-linking between vessels, wars, and maritime disasters | No interactive 3D geospatial visualization; no standardized GeoJSON/KML/GPX downloads; inconsistent metadata formatting across articles; no interactive filtering or side-by-side comparison | Interactive 3D spatial exploration; standardized machine-readable exports; clean semantic overview tables (`facts-table`) for rapid scanning and AI extraction |
| **Maritime Museums & Regional Archives** (National Maritime Museum Greenwich, Vasa Museum, Australian National Maritime Museum, Mariners' Museum, WA Museum Maritime Archaeology DB) | Physical artifact collections, regional wreck inventories (e.g., WA Museum's 1,650+ wrecks), flagship vessel exhibits (e.g., *Vasa*, USS *Monitor*) | High institutional `.org`/`.gov`/`.museum` authority; primary-source archival depth and artifact photography | Geographically or artifact-scoped; fragmented discovery across dozens of institutions; rarely built for global cross-era comparison or open geospatial reuse | Cross-era global index uniting passenger, military, submarine, cargo, and environmental disasters in one navigable architecture |

---

## 3. Search & AI Query Intent Mapping

| Intent Tier | Example Queries | Current SERP Winners | How Wreckship Wins ($0) |
|---|---|---|---|
| **Entity / Specific Wreck** | `"RMS Empress of Ireland wreck coordinates"`, `"USS Thresher sinking date"`, `"MV Doña Paz casualties"` | Wikipedia, WreckSite, Britannica | Answer-first lead summary + semantic `facts-table` + exact coordinates + 3D globe deep-link + verified external citations + `BreadcrumbList` & `Event` JSON-LD. |
| **Thematic / Era Collection** | `"World War II shipwrecks list"`, `"Titanic era ocean liner disasters"`, `"famous submarine wrecks"`, `"major oil spill shipwrecks"` | Wikipedia lists, maritime blogs, news roundups | Curated `/explore/<collection>/` hubs with `CollectionPage` + `ItemList` JSON-LD, semantic overview tables, historical scope context, and sibling hub cross-links. |
| **Geospatial / Interactive Map** | `"interactive shipwreck map"`, `"3D shipwreck globe"`, `"map of shipwrecks around the world"` | NOAA viewers, EMODnet geoviewer, niche ArcGIS maps | Direct product differentiation via `/globe/` + clean descriptive landing copy + fast Core Web Vitals + open map deep-links from every collection and wreck page. |
| **Data / Developer / GIS** | `"shipwreck dataset GeoJSON"`, `"shipwreck coordinates KML GPX download"`, `"maritime disaster CSV dataset"` | EMODnet WFS, NOAA Coast Survey, Kaggle/GitHub repos | Public, indexable `/api/` documentation for `GET /api/wreck/{slug}.json|.csv|.kml|.gpx` with `Dataset` / `WebAPI` schema and copy-paste usage examples. |
| **Chronological / Anniversary** | `"shipwrecks in 1915"`, `"maritime disasters in 1945"`, `"shipwrecks on this day"` | Wikipedia year lists, WreckSite "Wreck of the Day" | 127 `/year/{y}/` hubs with prev/next year navigation + curated thematic collections bridging notable years. |

---

## 4. Authority Signals & Strictly $0 Growth Levers

Because Wreckship operates with zero paid acquisition budget, authority must be earned through **data utility, structural clarity, and verifiable provenance**:

1. **Citation-Ready Open Exports (Natural Backlink Magnet):**
   - Journalists, maritime bloggers, GIS students, and educators frequently need clean KML/GPX/GeoJSON/CSV files for mapping tools (QGIS, Google Earth, Felt, Datawrapper). Keeping `/api/wreck/{slug}.{format}` free, un-gated, and clearly documented on `/api/` earns organic citations from tutorials, GitHub repos, and university syllabi.
2. **AEO / Generative AI Citation Capture:**
   - Wreckship's 15.79% Generative AI CTR proves AI engines already favor structured maritime facts. Pairing answer-first paragraphs with semantic `<table>` summaries and validated JSON-LD `@graph` (`CollectionPage` + `ItemList` + `BreadcrumbList`) maximizes inclusion in Google AI Overviews, Perplexity, and ChatGPT Search without spending a dollar.
3. **Transparent Provenance & Uncertainty Labeling (E-E-A-T):**
   - Unlike scraped aggregators that invent missing dates or casualty counts, Wreckship explicitly flags incomplete or disputed wartime/environmental casualty fields and links to primary archival sources (NOAA, EMODnet, Wikipedia/Wikidata, maritime inquiries). This honesty differentiates Wreckship for educators and researchers.
4. **Community & Open-Knowledge Synergy:**
   - Maintaining accurate `/attribution/` and `/contribute/` pages encourages corrections from maritime historians and divers, steadily improving record completeness without paid editorial staff.
   - Where Wreckship publishes unique geospatial visualizations or verified multi-source compilations, sharing non-promotional open data resources in maritime history, GIS, and open-data communities (e.g., OSGeo, r/gis, maritime history forums) generates natural referral traffic and editorial links.
5. **Zero-Waste Crawl Budget Discipline:**
   - Consolidating canonicals to `https://www.wreckship.me/`, 301-redirecting alias slugs, and indexing only curated, substance-rich hubs (never thin doorway pages) ensures Googlebot focuses crawl equity on high-value pages.
