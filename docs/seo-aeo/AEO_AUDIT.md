# Agent 4 — AEO & Structured Data Audit

**Date:** 2026-12-30

## 1. Current Structured Data Matrix (Verified Live 2026-12-30)

| Template | Current JSON-LD | Gaps & Defects | Target Schema |
|---|---|---|---|
| `/` (Homepage) | **None (0 blocks)** | No entity identity for Google Knowledge Graph or AI Overviews. | `@graph`: `Organization` (`#org`) + `WebSite` (`#site`) + `WebApplication` (`#app`). Omit `SearchAction` unless a crawlable search results URL exists (currently `/?q=` redirects to JS-rendered `/globe/?q=`, so omit `SearchAction` to stay conservative). |
| `/globe/` | `WebSite` + `WebApplication` | Inconsistent `22,950+` count; no `publisher` link to `#org`. | Link `WebApplication` to `#org`, align accurate `20,930` record count. |
| `/wrecks/` | `BreadcrumbList` only | Missing `CollectionPage` + `ItemList` for the 200 listed wrecks. | `@graph`: `CollectionPage` + `ItemList` (top visible items) + `BreadcrumbList`. |
| `/explore/` | `BreadcrumbList` only | Missing `CollectionPage` + `ItemList` for the 9 curated collections. | `@graph`: `CollectionPage` + `ItemList` + `BreadcrumbList`. |
| `/year/{y}/` (127) | **None (0 blocks)** | No structured data at all. | `@graph`: `CollectionPage` + `ItemList` (visible records, capped at top 50 in JSON-LD) + `BreadcrumbList`. |
| `/category/{c}/` (6) | **None (0 blocks)** | No structured data at all. | `@graph`: `CollectionPage` + `ItemList` + `BreadcrumbList`. |
| `/about/` | **None (0 blocks)** | No `AboutPage` or `Organization` identity. | `@graph`: `AboutPage` + `Organization` (`#org`) + `BreadcrumbList`. |
| `/api/` | **None (0 blocks)** | No `TechArticle` / `WebPage` markup. | `@graph`: `TechArticle` + `Organization` (`#org`) + `BreadcrumbList`. |
| `/wreck/{slug}/` (SSR) | `Event` only | Invalid `startDate: "Unknown-01-01"` when year missing; missing `BreadcrumbList`; missing `sameAs` for real source URLs; `url` leaks `wrechship.pages.dev`. | `@graph`: `Event` (valid ISO `startDate` only when present, `Place` + `GeoCoordinates` only when valid numeric lat/lon, `sameAs` only for verified `wreck.src` URLs) + `BreadcrumbList` (Home → Category/Year → Wreck). |

## 2. AEO Content & Crawler Readiness

- **Why AEO matters most for Wreckship:** GSC Generative AI report shows **15.79% CTR** (5.4× normal web CTR) and **53% of all clicks** coming solely from the homepage.
- **Google 2026 Guidance Alignment:**
  - Do **NOT** add `FAQPage` or `HowTo` schema expecting rich results (deprecated).
  - Do **NOT** rely on `llms.txt` as a Google ranking tactic.
  - **DO** provide direct, factual, answer-first summaries (30–60 words) at the top of key pages, structured HTML tables/lists, verifiable source links, and clean semantic headings.
  - **DO** eliminate fabricated/synthetic filler (specifically the fake "Latest news & updates" and fake SHA-256 Wikidata URLs in `functions/wreck/[slug].js`).
- **AI Crawler Policy (`robots.txt`):**
  - Explicitly allow `Googlebot`, `Bingbot`, `OAI-SearchBot`, `PerplexityBot`, `GPTBot`, `ClaudeBot` on public HTML content while disallowing `/admin/`, `/data/incoming/`, `/data/quality/`.
