# Agent 5 — Content Architecture & Internal Linking Audit

**Date:** 2026-12-30

## 1. Current Hierarchy & Discovery Gaps

1. **Homepage (`/`) → Hubs:**
   - Top nav links to `/globe/`, `/wrecks/`, `/explore/`, `/api/`, `/about/`.
   - Footer links to `/wrecks/`, `/year/1912/`, `/category/military/`, `/attribution/`, `/contribute/`, `/about/`, `/newsletter/`, `/compare/`, `/contact/`.
   - **Gap:** Only 1 year (`/year/1912/`) and 1 category (`/category/military/`) are linked from the homepage; the other 5 categories and 126 years have no direct hub index linking them!
2. **Broken Links Found in Browse Hubs (`generate_browse_pages.py`):**
   - Nav links point to `#product` and `#proof` (anchors that do not exist on `/year/*` or `/category/*`).
   - Footer links point to **6 nonexistent 404 paths**: `/year/`, `/category/`, `/sources/`, `/blog/`, `/careers/`, `/terms/`, plus wrong GitHub URL `https://github.com/wreckship`.
   - Wreck card links use raw `slugify(name)` without vessel-prefix stripping (`rms-titanic` instead of `titanic`), causing broken internal links from year/category pages to wreck pages!
3. **Orphaned Records & Crawl Depth:**
   - `/wrecks/` lists 200 notable wrecks.
   - `/explore/` links 9 themed collections (covering ~200+ notable records).
   - 127 `/year/{y}/` pages and 6 `/category/{c}/` pages are orphaned from each other (no prev/next year links, no category cross-links, and no links to them from `/wrecks/` or `/explore/`).
4. **Thin Content Pages:**
   - `/explore/` (~183 words): needs clear maritime-history collection overview, category & era hub links, and methodology note.
   - `/api/` (~231 words): needs accurate documentation of real GeoJSON/CSV/KML/GPX endpoints, response schema table, and usage examples.
   - `/about/` (~337 words): needs data provenance breakdown (20,930 records, EMODnet, Wikipedia, Wikidata), coordinate precision legend, and editorial policy.

## 2. Target Crawl Architecture (≤ 3 Clicks to Hubs & Major Records)

```
Homepage (/)
├── /globe/ (Interactive 3D Globe)
├── /wrecks/ (Notable Shipwrecks Directory + Category & Decade Quick Links)
├── /explore/ (Curated Maritime History Collections + All 6 Category Hubs + Decade Highlights)
│   ├── /explore/{collection}/ (9 themed collections)
│   ├── /category/{category}/ (6 category hubs with cross-links to sibling categories)
│   └── /year/{year}/ (127 year hubs with prev/next year navigation)
├── /wreck/{slug}/ (Individual wreck pages with BreadcrumbList → Category/Year + Related Wrecks)
├── /api/ (Accurate API & Data Export Docs)
└── /about/ (Mission, Methodology & Provenance)
```
