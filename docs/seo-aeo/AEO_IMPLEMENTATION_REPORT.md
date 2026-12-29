# AEO & Structured Data Implementation Report

**Date:** 2026-12-30  
**Branch:** `seo/continuous-improvement-v2`  
**Owner:** Agent 03 & 04 (On-Page SEO & AEO / Structured Data Specialist)  
**Scope:** Site-wide audit of JSON-LD structured data, entity graph consistency, answer-first blocks, semantic fact tables, and on-page upgrades across the 7 static utility/legal/interactive pages flagged in the live Googlebot audit.

---

## 1. Executive Summary

All 7 pages previously flagged in the live `sitemap-pages.xml` Googlebot audit (`NO_JSONLD`, `FAVICON_OG`, relative/broken navigation links, and thin copy on `/near-me/`, `/compare/`, and `/contact/`) have been upgraded to match the site-wide `https://www.wreckship.me/#site` entity graph and 2026 Google Search / AEO standards:

- **100% JSON-LD `@graph` coverage** across homepage, 3D globe, all static hubs, all 127 year hubs, all 6 category hubs, SSR `/wreck/{slug}/` pages, and all 7 utility/legal/interactive pages.
- **Zero deprecated rich-result schemas:** No `FAQPage`, `HowTo`, or fabricated review/rating markup anywhere on the site.
- **Social card & image compliance:** All 7 upgraded pages now serve `https://www.wreckship.me/assets/social/og-default.png` (`1200×630`) for both `og:image` and `twitter:image`, with `max-image-preview:large` enabled.
- **Thin-content remediation:** `/near-me/` (136w → **382w**), `/compare/` (93w → **303w**), and `/contact/` (176w → **376w**) now include factual, answer-first explanatory sections and semantic fact tables without disrupting existing interactive JavaScript or forms.
- **Clean root-relative navigation:** All `../` and broken `.html` header/footer links on the 7 owned pages were replaced with root-relative `/` URLs linking directly to `/globe/`, `/wrecks/`, `/explore/`, `/api/`, and `/about/`.

---

## 2. Site-Wide Structured Data & Entity Consistency Matrix

Every JSON-LD `@graph` across `www.wreckship.me` anchors to the canonical entity identifiers defined on the homepage (`/`):

- **Organization:** `https://www.wreckship.me/#org` (`Wreckship`, `sameAs: ["https://github.com/Eshtiaq-a/Wrechship"]`)
- **WebSite:** `https://www.wreckship.me/#site` (`publisher: {"@id": "https://www.wreckship.me/#org"}`)
- **WebApplication:** `https://www.wreckship.me/#app` (root) / `https://www.wreckship.me/globe/#app` (`/globe/`)

| Template / Route | JSON-LD `@graph` Types | Anchors to `#site` / `#org` | Canonical & OG Image | Answer-First Block & Semantic Structure |
|---|---|---|---|---|
| `/` (Homepage) | `Organization`, `WebSite`, `WebApplication` | Defines `#org`, `#site`, `#app` | `https://www.wreckship.me/` · `og-default.png` (1200×630) | Hero value proposition + metric proof counters (`20,930` records, `1742–2024`) |
| `/globe/` | `WebSite`, `WebApplication`, `BreadcrumbList` | `#site`, `/globe/#app` | `https://www.wreckship.me/globe/` · `og-default.png` (1200×630) | Interactive 3D WebGL globe with accessible metadata & filter taxonomy |
| `/wrecks/` | `CollectionPage`, `ItemList` (200 items), `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/wrecks/` · `og-wrecks.png` (1200×630) | Curated directory lead + structured listing of notable maritime disasters |
| `/explore/` | `CollectionPage`, `ItemList` (9 collections), `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/explore/` · `og-explore.png` (1200×630) | Answer-first lead paragraph + thematic collection list + breadcrumbs |
| `/year/{y}/` (127 hubs) | `CollectionPage`, `ItemList`, `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/year/{y}/` · `og-default.png` (1200×630) | Year-specific summary + structured list of documented incidents |
| `/category/{c}/` (6 hubs) | `CollectionPage`, `ItemList`, `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/category/{c}/` · `og-default.png` (1200×630) | Category summary + structured vessel table/list by class |
| `/about/` | `Organization`, `AboutPage`, `BreadcrumbList` | Defines `#org`, `isPartOf: #site` | `https://www.wreckship.me/about/` · `og-default.png` (1200×630) | Answer-first definition of Wreckship + scope bullets + precision tiers |
| `/api/` | `TechArticle`, `BreadcrumbList` | `publisher: #org` | `https://www.wreckship.me/api/` · `og-default.png` (1200×630) | Answer-first API overview + endpoint blocks + schema field tables |
| `/wreck/{slug}/` (SSR via `functions/wreck/[slug].js`) | `Event` (`#event`, valid ISO `startDate`, `Place` + `GeoCoordinates`, verified `sameAs`), `BreadcrumbList` (`#breadcrumb`) | Canonical `https://www.wreckship.me/wreck/{slug}/` | Dynamic OG metadata + canonical alias 301s | Answer-first `.wreck-hero__lead` summary (`answerSummary`) + semantic fact grid + external citations |
| `/attribution/` *(upgraded)* | `WebPage`, `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/attribution/` · `og-default.png` (1200×630) | Breadcrumbs + primary source inventory (curated, EMODnet, Wikidata) |
| `/contact/` *(upgraded)* | `ContactPage`, `BreadcrumbList` | `isPartOf: #site`, `mainEntity: #org` | `https://www.wreckship.me/contact/` · `og-default.png` (1200×630) | Breadcrumbs + answer-first lead + structured correction/licensing/media channels |
| `/contribute/` *(upgraded)* | `WebPage`, `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/contribute/` · `og-default.png` (1200×630) | 6 structured contribution forms + 6-point editorial review guidelines |
| `/cookies/` *(upgraded)* | `WebPage`, `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/cookies/` · `og-default.png` (1200×630) | Breadcrumbs + clear breakdown of essential, analytics, and ad cookie policy |
| `/privacy/` *(upgraded)* | `WebPage`, `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/privacy/` · `og-default.png` (1200×630) | Breadcrumbs + structured data collection, retention, and GDPR/CCPA rights |
| `/near-me/` *(upgraded)* | `WebPage`, `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/near-me/` · `og-default.png` (1200×630) | Interactive geolocation tool + answer-first Haversine guide + Precision Tiers table |
| `/compare/` *(upgraded)* | `WebPage`, `BreadcrumbList` | `isPartOf: #site` | `https://www.wreckship.me/compare/` · `og-default.png` (1200×630) | Interactive side-by-side tool + answer-first methodology + Key Metrics table |

---

## 3. Detailed Verification of the 7 Upgraded Pages

All 7 owned pages were programmatically validated against on-page SEO, JSON-LD, social metadata, link hygiene, and content depth targets:

| Page | Title Length (≤60c) | Meta Description (135–158c) | Main Word Count | JSON-LD Types | OG/Twitter Image | Nav/Footer Links |
|---|---:|---:|---:|---|---|---|
| `attribution/index.html` | 38 chars | 153 chars | 233 words | `WebPage`, `BreadcrumbList` | `og-default.png` (1200×630) | Fixed broken `.html` links → root-relative `/` |
| `contact/index.html` | 52 chars | 151 chars | 376 words *(was 176w)* | `ContactPage`, `BreadcrumbList` | `og-default.png` (1200×630) | Fixed `../` links → root-relative `/` |
| `contribute/index.html` | 53 chars | 149 chars | 921 words | `WebPage`, `BreadcrumbList` | `og-default.png` (1200×630) | Added `/globe/`, `/explore/`, `/about/`, `/attribution/`, `/cookies/` |
| `cookies/index.html` | 25 chars | 147 chars | 203 words | `WebPage`, `BreadcrumbList` | `og-default.png` (1200×630) | Fixed `../` links → root-relative `/` |
| `privacy/index.html` | 26 chars | 150 chars | 572 words | `WebPage`, `BreadcrumbList` | `og-default.png` (1200×630) | Fixed `../` & `/cookies` → `/cookies/` |
| `near-me/index.html` | 56 chars | 141 chars | 382 words *(was 136w)* | `WebPage`, `BreadcrumbList` | `og-default.png` (1200×630) | Added `/globe/`, `/explore/`, `/api/`, `/about/`, legal links |
| `compare/index.html` | 43 chars | 153 chars | 303 words *(was 93w)* | `WebPage`, `BreadcrumbList` | `og-default.png` (1200×630) | Added `/globe/`, `/explore/`, `/api/`, `/about/`, legal links |

### Functional Preservation Confirmed
- **Consent & Analytics:** Google Consent Mode v2 default initialization, CSP headers, `/cookie-consent.js`, `/analytics.js`, and `.open-cookie-settings` triggers were preserved untouched on `attribution/`, `contact/`, `cookies/`, and `privacy/`.
- **Interactive Tools & Forms:**
  - `/near-me/`: Preserved geolocation lookup (`navigator.geolocation`), manual coordinate inputs (`#manualLat`, `#manualLon`, `#manualLat2`, `#manualLon2`), radius selectors (`50/100/250/500 km`), skeleton loaders, and Haversine client-side search against `/data/wrecks_combined.json`.
  - `/compare/`: Preserved dual wreck autocomplete selectors (`#searchA`, `#searchB`), animated casualty/year bar charts, comparative narrative generator, URL parameter sync (`?a=&b=`), and social/native share buttons.
  - `/contribute/`: Preserved all 6 submission tabs/forms (`wreck`, `photo`, `correction`, `citation`, `coordinates`, `narrative`), drag-and-drop file previews, validation, toast notifications, and success modal.

---

## 4. AEO Content & Semantic Fact Table Audit

### Answer-First Patterns
- **SSR Wreck Pages (`/wreck/{slug}/`):** Emit a concise, factual `answerSummary` in `.wreck-hero__lead` synthesizing vessel name, date, location/sea, recorded casualties, and vessel class without speculative filler.
- **Hub Pages (`/about/`, `/explore/`, `/api/`):** Lead immediately with bold entity definitions (`Wreckship`, `Wreckship Explore`) and concrete scope metrics (`20,930 documented shipwrecks`).
- **Interactive Tool Pages (`/near-me/`, `/compare/`):** Previously presented only an empty app shell to non-JS crawlers and answer engines. Both now include server-visible answer-first headings (`How Geographic Radius Lookup Works`, `How Side-by-Side Shipwreck Comparison Works`) plus structured HTML `<table>` reference blocks:
  - `/near-me/`: **Coordinate Precision Tiers** table (`Exact`, `Approximate`, `Uncertain / Estimated`) defining meaning and typical hydrographic/archival sources.
  - `/compare/`: **Key Metrics Compared** table (`Date & Year of Loss`, `Recorded Casualties`, `Vessel Category`, `Location & Distance`, `Primary Sources`).

### Remaining Minor Site-Wide Observations (Outside Owned Files — Read-Only Notes)
1. **`/year/1912/` meta description truncation:** In `year/1912/index.html`, the generated description ends mid-word (`"...and historical so"` at 160 chars). Recommend the template generator truncate cleanly on word boundaries in a future pass.
2. **`/globe/` JSON-LD `publisher` link:** `globe/index.html` defines `WebSite` (`#site`) and `WebApplication` (`/globe/#app`) but does not link `publisher: {"@id": "https://www.wreckship.me/#org"}`. Low priority, worth aligning on next globe edit.
3. **`/contribute/` legacy stat counter:** The animated stat counter in `contribute/index.html` displays `5,600` (`data-count="5600"`) from an earlier archive milestone; left untouched per strict preservation of existing JS/data, can be synchronized with the `20,930` catalogue figure when the contribute API backend is updated.
