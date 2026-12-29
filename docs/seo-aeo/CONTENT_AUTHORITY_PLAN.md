# Wreckship — Content & Topical Authority Plan

**Date:** 2026-12-30  
**Catalogue Baseline:** 20,930 verified records in `data/incidents.js` (read-only), 5,534 static wreck pages, 127 `/year/*/` hubs, 6 `/category/*/` hubs, 9 curated `/explore/*/` collections.  
**Core Principle:** Build topical authority strictly from verified catalogue density. **Zero doorway pages, zero keyword-spun city/region pages, zero fabricated historical facts.**

---

## 1. Real Catalogue Coverage Audit

Before proposing any topic cluster or future collection, every hub must be grounded in actual record counts from `data/incidents.js`:

| Dimension | Verified Catalogue Distribution | Authority Implication |
|---|---|---|
| **Total Records** | 20,930 records (100% have coordinates) | Massive geospatial authority for `/globe/` and `/api/`. |
| **By Vessel Class (`cls`)** | `cargo` (20,695) + `cargo_merchant` (26), `military` (91), `ferry` (83), `submarine` (16), `enviro` (12), `other` (7) | All 6 `/category/*/` hubs have real backing; curated `/explore/*/` hubs surface the highest-context records cleanly. |
| **By Named Waters / Regions** | `Indian Ocean` (69), `Philippine Sea` (65), `South China Sea` (51), `East China Sea` (40), `Barents Sea` (29), `Yellow Sea` (18), `Java Sea` (17), `Coral Sea` (15), `Atlantic Ocean` (14), `Solomon Sea` (14); `international waters` (20,006 bulk hydrographic records) | **Critical guardrail:** Only named seas with verified, multi-record named coverage qualify for future regional hubs. Never spin the 20,006 `"international waters"` bulk records into synthetic geo pages. |
| **By Historical Era (4-digit dates)** | 1990s (454), 1940s (342), 1920s (292), 1930s (281), 2000s (237), 1910s (224), 1900s (186), 1960s (182), 1980s (177) | Strong real density for WWI (1914–1918), WWII (1939–1945), Interwar (1919–1938), Cold War (1946–1989), and Modern (1990–present) clusters. |

---

## 2. Hub-and-Spoke Topical Architecture

Wreckship's internal linking graph is organized into **4 clean layers** so every major hub and notable wreck sits within **≤ 3 clicks** of the homepage:

```mermaid
flowchart TD
    Home["/ (Homepage & 3D Map Entry)"]
    Globe["/globe/ (Interactive 3D Globe)"]
    Explore["/explore/ (Curated Collections Index)"]
    Wrecks["/wrecks/ (200 Notable Wrecks Directory)"]
    API["/api/ (Open Data & Export Docs)"]
    About["/about/ (Methodology & Provenance)"]

    Home --> Globe
    Home --> Explore
    Home --> Wrecks
    Home --> API
    Home --> About

    Explore --> E_Cat["5 Vessel-Class Explore Collections<br/>passenger-ferry, military, submarine,<br/>cargo-merchant, environmental"]
    Explore --> E_Era["4 Thematic Era Explore Collections<br/>titanic-era-liners, world-war-i,<br/>world-war-ii, modern-disasters"]
    Explore --> CatHubs["6 /category/{slug}/ Hubs<br/>ferry, military, submarine,<br/>cargo, enviro, other"]
    Explore --> YearHubs["127 /year/{yyyy}/ Hubs<br/>(Prev/Next Sequential Nav)"]

    E_Cat <--> CatHubs
    E_Era <--> E_Cat
    E_Cat --> WreckPages["/wreck/{slug}/ Individual Records"]
    E_Era --> WreckPages
    CatHubs --> WreckPages
    YearHubs --> WreckPages
    Wrecks --> WreckPages
    WreckPages --> Globe
```

### Completed Upgrade Across All 9 `/explore/<collection>/` Spokes (2026-12-30)

All 9 curated Explore collections were upgraded to eliminate thin-content flags and establish full entity/list schema parity:

| Collection Slug | Records | Date Span | Upgraded Word Count | Schema Added (`@graph`) | Key Enhancements |
|---|---:|---|---:|---|---|
| `/explore/titanic-era-liners/` | 4 | 1912–1915 | 302w (was 113w) | `CollectionPage` + `ItemList` + `BreadcrumbList` | Answer-first historical scope, semantic `facts-table`, `/category/ferry/` & sibling cross-links |
| `/explore/environmental/` | 12 | 1967–2026 | 348w (was 147w) | `CollectionPage` + `ItemList` + `BreadcrumbList` | Answer-first scope on ecological vs. casualty tracking, `facts-table`, `/category/enviro/` & `/category/cargo/` cross-links |
| `/explore/submarine/` | 13 | 1927–2026 | 350w (was 155w) | `CollectionPage` + `ItemList` + `BreadcrumbList` | Answer-first century span overview, `facts-table`, `/category/submarine/` & `/category/military/` cross-links |
| `/explore/passenger-ferry/` | 49 | 1865–2026 | 595w | `CollectionPage` + `ItemList` + `BreadcrumbList` | Semantic `facts-table`, `/category/ferry/`, `/globe/`, and sibling collection links |
| `/explore/military/` | 37 | 1807–2024 | 411w | `CollectionPage` + `ItemList` + `BreadcrumbList` | Semantic `facts-table`, `/category/military/` & `/category/submarine/`, `/globe/` links |
| `/explore/cargo-merchant/` | 83 | 1628–2026 | 897w | `CollectionPage` + `ItemList` + `BreadcrumbList` | Semantic `facts-table`, `/category/cargo/` & `/category/enviro/`, `/globe/` links |
| `/explore/world-war-i/` | 21 | 1914–1918 | 373w | `CollectionPage` + `ItemList` + `BreadcrumbList` | Semantic `facts-table`, multi-category hubs, `/globe/`, and wartime sibling links |
| `/explore/world-war-ii/` | 40 | 1939–1945 | 485w | `CollectionPage` + `ItemList` + `BreadcrumbList` | Semantic `facts-table`, 4 category hubs, `/globe/`, and wartime sibling links |
| `/explore/modern-disasters/` | 98 | 1990–2026 | 974w | `CollectionPage` + `ItemList` + `BreadcrumbList` | Semantic `facts-table`, 4 category hubs, `/globe/`, and sibling links |

All 9 pages enforce:
- `<title>` ≤ 60 characters (45–57 chars)
- `<meta name="description">` within 135–158 characters (148–158 chars)
- Exact 1:1 parity between visible `<ol>` wreck links and `ItemList.itemListElement`
- Zero fabricated dates, casualties, coordinates, or historical claims

---

## 3. Topic Cluster Map

Wreckship's topical authority is anchored in **5 primary topic clusters**:

1. **Passenger Liners & Ferry Safety Cluster**
   - Hubs: `/explore/passenger-ferry/`, `/explore/titanic-era-liners/`, `/category/ferry/`
   - Key years: `/year/1912/`, `/year/1914/`, `/year/1915/`, `/year/1987/`, `/year/1994/`, `/year/2012/`, `/year/2014/`
   - Search themes: Titanic-era liners, peacetime ferry disasters, roll-on/roll-off (Ro-Ro) capsizings, passenger liner sinkings.
2. **Naval & Wartime Maritime Losses Cluster**
   - Hubs: `/explore/military/`, `/explore/world-war-i/`, `/explore/world-war-ii/`, `/category/military/`
   - Key years: `/year/1914/`–`/year/1918/`, `/year/1939/`–`/year/1945/`, `/year/1982/`
   - Search themes: WWI/WWII naval losses, battleships, troop transports, wartime maritime disasters.
3. **Submarine & Deep-Sea Incidents Cluster**
   - Hubs: `/explore/submarine/`, `/category/submarine/`
   - Key years: `/year/1939/`, `/year/1963/`, `/year/1968/`, `/year/2000/`, `/year/2017/`, `/year/2021/`, `/year/2023/`
   - Search themes: Submarine wrecks, Cold War submarine losses, submersible incidents.
4. **Commercial Shipping & Environmental Disasters Cluster**
   - Hubs: `/explore/cargo-merchant/`, `/explore/environmental/`, `/explore/modern-disasters/`, `/category/cargo/`, `/category/enviro/`
   - Key years: `/year/1967/`, `/year/1975/`, `/year/1978/`, `/year/1989/`, `/year/2002/`, `/year/2010/`, `/year/2020/`, `/year/2021/`
   - Search themes: Oil tanker spills, cargo ship losses, modern maritime incidents, container ship disasters.
5. **Open Maritime Geospatial Data & Visualization Cluster**
   - Hubs: `/globe/`, `/api/`, `/about/`, `/wrecks/`
   - Search themes: Interactive 3D shipwreck map, shipwreck GeoJSON/KML/GPX/CSV dataset, maritime disaster archive methodology.

---

## 4. High-Value Future Collections (Grounded in Verified Coverage)

Future collections must only be added to `data/seo_collections.json` when they meet strict editorial and record-density thresholds. Below are the highest-leverage candidates backed by real records already in `data/incidents.js`:

| Proposed Slug | Collection Theme | Verified Catalogue Backing | Target Search Intent | Prerequisite Before Publishing |
|---|---|---|---|---|
| `/explore/cold-war-losses/` | Cold War Maritime & Naval Losses (1946–1989) | 1960s (182), 1980s (177), plus 1950s/1970s records including *Andrea Doria*, *Toya Maru*, *Thresher*, *Scorpion*, *Edmund Fitzgerald*, *General Belgrano*, *Doña Paz* | `"Cold War shipwrecks"`, `"1950s–1980s maritime disasters"` | Curate ≥ 25 verified named records with dates and source links; write factual era overview + `facts-table`. |
| `/explore/interwar-disasters/` | Interwar Maritime Disasters (1919–1938) | 1920s (292) and 1930s (281) records including *Principessa Mafalda*, *SS Vestris*, *SS Morro Castle*, *USS S-4*, *Iolaire* | `"1920s shipwrecks"`, `"1930s maritime disasters"` | Curate ≥ 20 verified named records; cross-link to WWI and WWII hubs. |
| `/explore/nineteenth-century/` | Pre-1900 & 19th-Century Shipwrecks | Verified pre-1900 records including *Sultana* (1865), *SS Princess Alice* (1878), *HMS Victoria* (1893), *La Bourgogne* (1898), *Utopia* (1891), *Tek Sing* (1822), *Vasa* (1628) | `"19th century shipwrecks"`, `"historic sailing and steamship wrecks"` | Curate ≥ 15 verified named records with confirmed dates; clearly distinguish pre-1800 vs. 1800–1899 entries. |
| `/explore/indian-ocean/` | Indian Ocean Shipwrecks | 69 records tagged to the Indian Ocean | `"Indian Ocean shipwrecks"`, `"shipwrecks in the Indian Ocean"` | Audit all 69 entries for clean names/dates; publish only if ≥ 20 have non-stub wreck pages. |
| `/explore/western-pacific/` | Western Pacific & South China Sea Shipwrecks | Philippine Sea (65), South China Sea (51), East China Sea (40), Java Sea (17), Coral Sea (15), Solomon Sea (14) | `"Pacific Ocean WWII shipwrecks"`, `"South China Sea shipwrecks"` | Consolidate under one authoritative regional basin hub (avoid splitting into 6 thin micro-sea pages) with ≥ 30 verified named records. |
| `/explore/barents-arctic/` | Barents Sea & Arctic Maritime Losses | 29 records tagged to the Barents Sea (including *K-141 Kursk* and wartime Arctic losses) | `"Barents Sea shipwrecks"`, `"Arctic shipwrecks"` | Verify ≥ 15 named records with clean coordinates and historical context. |

---

## 5. Anti-Doorway & Quality Governance Rules

To protect Wreckship from Google's Helpful Content / Scaled Content Abuse / Doorway Page classifiers:

1. **Allowlist-Only Collection Creation:** Every `/explore/*/` hub must be explicitly allowlisted in `data/seo_collections.json` with a documented `min_records` threshold (minimum 10–25 records for new hubs; never 1–3 record micro-pages).
2. **Minimum Substantive Threshold:** Every collection page must deliver **≥ 250 words** of unique, factual, answer-first copy + a semantic `facts-table` derived strictly from its listed records + valid `CollectionPage`/`ItemList`/`BreadcrumbList` JSON-LD.
3. **Strict Prohibition on Programmatic Geo-Spam:** Never auto-generate `"shipwrecks near [city]"` or `"shipwrecks in [country]"` pages from raw coordinate bounding boxes or bulk `"international waters"` records. Interactive proximity lookup belongs exclusively in the `/globe/` or `/near-me/` interactive experience, not thousands of thin indexable URLs.
4. **Zero Fact Invention:** Never extrapolate missing casualty counts, depths, or causes of sinking. When a field is unknown or disputed in source records, state that explicitly.
5. **Regular Audit Cadence (Zero-Cost):** After DNS cutover and sitemap submission in Google Search Console, monitor `/explore/*/` impressions, clicks, average position, and Generative AI citations monthly in `docs/seo-aeo/SEARCH_PERFORMANCE_DASHBOARD.md`, expanding only into clusters that demonstrate real search demand and verified catalogue depth.
