# Wreckship — Existing SEO/AEO Implementation Audit (WS1 Recovery Inventory)

**Date:** 2026-12-30  
**Branch:** `seo/continuous-improvement-v2` (from `99605394` / `main`)  
**Owner:** Agent 01 & 02 (Technical SEO, Indexing & GSC Specialist)  
**Protected Catalogue SHA-256 (`data/incidents.js`):** `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` (verified unchanged)

---

## 1. Recovered Git History (`2c159a2a..99605394`)

Prior SEO/AEO work from `seo/aeo-indexing-foundation` was merged into `main` and deployed to Cloudflare Pages. Key commits in range:

| Commit | Summary | Key SEO/AEO Impact |
|---|---|---|
| `2e7a2199` | Driftmap-inspired dark obsidian pill navbar theme | Updated `index.html` and `globe/index.html` navigation styling |
| `a590617a` | Run `generate_shards.py` automatically in `npm run build` | Ensures `dist/data/shards/index.json` + 28 shards always exist for CF Pages SSR |
| `af1f79db` | Fix GSC 404s (`favicon.ico`, `/wiki/` 301), remove duplicate `*.html` in `dist`, clean `_redirects` | Resolved 15% Googlebot 404 crawl waste and `/cookies` vs `/cookies/` duplicate conflict |
| `e865a3b9` | Update `README.md` with 20,930-record catalogue & `www.wreckship.me` links | Documentation update (accidentally dropped `af1f79db` files) |
| `200a41b5` | Restore `favicon.ico`, `_redirects`, `build.mjs`, and dashboard | Restored `af1f79db` fixes cleanly |
| `073afcaa` | Prevent 404 hero/OG images via fallback; tighten wreck titles/descriptions | Fixed broken wreck OG/hero image 404s and trimmed SERP title/description length |
| `263f3700` | Add `binary_outcome` to `evaluate_enrichment` | Enrichment pipeline (outside SEO scope, untouched) |
| `99605394` | Answer-first summaries & semantic fact tables on all 20,930 wrecks + homepage; trim thin sitemap URLs | Upgraded AEO structure in `functions/wreck/[slug].js` and `index.html`; trimmed 2 thin URLs from `sitemap-pages.xml` (24 → 22; total 5,725 → 5,723) |

---

## 2. Implementation Status Matrix (Working / Partial / Broken / Missing)

### Working (Verified Live & Locally)
- **Cloudflare Pages Production Cutover:** `www.wreckship.me` and `wreckship.me` are now served by `server: cloudflare` (migrated off Vercel). Both `http://wreckship.me/` and `https://wreckship.me/` return `301` → `https://www.wreckship.me/`.
- **SSR Wreck Pages & API on Production:** `functions/wreck/[slug].js`, `functions/api/wreck/[slug].js`, and `functions/health.js` are live on `www.wreckship.me`. Previously-404 SSR slugs (e.g. `/wreck/1142-possibly/`) now return `200` with full HTML, `Event` + `BreadcrumbList` JSON-LD, and `https://www.wreckship.me` canonicals. `/health` reports `{"ok":true,"wrecks":20930,"version":"1.0.0"}`.
- **Canonical Pinning:** `CANONICAL_BASE = 'https://www.wreckship.me'` is pinned in `functions/wreck/[slug].js` and `functions/api/wreck/[slug].js`. Zero `wrechship.pages.dev` canonical leaks remain on tested pages.
- **301 Alias & Legacy Redirects:** All 4 alias groups (`/wreck/kursk/`, `/wreck/steuben/`, `/wreck/dongfang-zhi-xing/`, `/wreck/do%C3%B1a-paz/`) return `301` → canonical `https://www.wreckship.me/wreck/<canonical>/` on both `www.wreckship.me` and `wrechship.pages.dev`. Legacy `/wiki/` → `301 /wrecks/`, `/about.html` → `301 /about/`, `/cookies` → `308 /cookies/`.
- **Robots & Sitemap Index:** `robots.txt` points exclusively to `https://www.wreckship.me/sitemap.xml`, removes `Crawl-delay: 1`, allows `/api/$` docs, blocks `/admin/`, `/data/incoming/`, `/data/quality/`, `/data/enrichments/`, and explicitly allows `Googlebot`, `Bingbot`, `OAI-SearchBot`, `PerplexityBot`, `GPTBot`, and `ClaudeBot`. All 4 child sitemaps (`sitemap-wrecks.xml`, `sitemap-yearly.xml`, `sitemap-category.xml`, `sitemap-pages.xml`) return `200` with `application/xml`.
- **GSC 404 Crawl-Waste Fixes:** `/favicon.ico` (`200`, `image/vnd.microsoft.icon`), `/pages.css` (`200`, `text/css`), and `/wiki/` (`301` → `/wrecks/`) are all live.
- **Build & Cloudflare Free Tier Hygiene:** `scripts/build.mjs` excludes `data/quality/`, `data/enrichments/`, and `data/incoming/` from `dist/data/`. `dist/` has `7,834` files (< 20,000 limit) and max asset `6.08 MiB` (`data/incidents.js`, < 25 MiB limit).

### Partial (Implemented, Needs Follow-Up or Deployment)
- **`*.pages.dev` Staging Noindex Protection:** `wrechship.pages.dev` currently emits canonicals pointing to `https://www.wreckship.me/...`, which is a soft hint, NOT a hard block. Live `https://wrechship.pages.dev/` still returns `200` with **no `X-Robots-Tag` header**. **Remediated locally** via new `functions/_middleware.js` (`X-Robots-Tag: noindex, nofollow` on `*.pages.dev` only; 10/10 local tests passing); pending deployment.
- **Structured Data Coverage on Utility Pages:** Core templates (`/`, `/wrecks/`, `/explore/`, `/globe/`, `/about/`, `/api/`, `/year/1912/`, `/category/ferry/`, `/wreck/*`) all emit `1` valid JSON-LD block live, while `/cookies/` (and similar legal pages) emit `ld=0` (acceptable for legal boilerplate, low priority).
- **404 Page Hygiene:** Live `/nonexistent-seo-probe-404` correctly returns HTTP `404`, but its HTML body (`404.html`) emits `<link rel="canonical" href="https://www.wreckship.me/404.html">`. While HTTP `404` prevents indexing, removing the canonical tag from `404.html` is cleaner technical hygiene.
- **GSC Indexed Page Growth:** Sitemap discovery jumped from `0` → `5,725` (`Success`) on 2026-12-30, but indexed count is still at the baseline `5` pages while Googlebot processes the newly discovered queue.

### Broken (Legacy Test Scripts Only — No Live Site Breakage)
- **`scripts/qa/seo_baseline.mjs` (Legacy):** Pre-sitemap-index script that asserts `sitemap.xml` contains `>= 200` `<loc>` entries directly. Because `sitemap.xml` is now a `<sitemapindex>` with 4 child sitemaps, this legacy script is out of date and superseded by `scripts/qa/seo_verify_all.mjs`.
- **`scripts/qa/seo_integrity_test.py` (Legacy):** `test_sitemap_excludes_alias_stubs()` inspects `sitemap.xml` directly for `/wreck/dona-paz/` rather than reading `sitemap-wrecks.xml`. Superseded by `scripts/qa/seo_verify_all.mjs`.

### Missing (Opportunities / Future Workstreams)
- **External Backlinks / Authority:** GSC Links reports **0 external links** (the primary ranking bottleneck for non-brand terms).
- **Domain Property (`sc-domain:wreckship.me`):** Only URL-prefix property `https://www.wreckship.me/` is tracked in GSC baseline; adding a Domain property consolidates apex/protocol monitoring.
- **Controlled Expansion Pipeline:** 15,401 SSR-capable records beyond the 5,529 static wreck pages are live via SSR (`200`), but intentionally excluded from `sitemap-wrecks.xml` (`--scope deployed-static`) until Google indexes the initial 5,723-URL wave.

---

## 3. Automated Test Inventory

| Test Script | Status | Scope & Latest Run Evidence |
|---|---|---|
| `scripts/qa/seo_verify_all.mjs` | **ACTIVE — 61/61 PASS** | SHA-256 check, `robots.txt`, sitemap index + all 4 children, 0 missing `dist/` URLs, alias exclusions, canonicals/JSON-LD/internal links, 50/50 SSR records, Cloudflare Free limits (7,834 files, 6.08 MiB max) |
| `scripts/test_functions.mjs` | **ACTIVE — PASS** | Wreck SSR renderer (`21/21`), GeoJSON API (`13/13`), `/health` (`ok: true, wrecks: 20930`) |
| `scripts/test_edge_cases.mjs` | **ACTIVE — 40/40 PASS** | All aliases + URL-encoded `doña-paz` (`301`), 20 random slugs (`200`), 100/100 related links, 10 random API slugs, `.csv` export, empty slug `404` |
| `functions/_middleware.js` inline Node suite | **NEW — 10/10 PASS** | Verifies `X-Robots-Tag: noindex, nofollow` on `*.pages.dev` (root, preview subdomain, uppercase, 301, 304) and untouched pass-through on `www.wreckship.me`, `wreckship.me`, `localhost`, and lookalike hosts |
| `scripts/generate_sitemaps.py` built-in `verify()` | **ACTIVE — PASS** | Built-in 9-check XML well-formedness, uniqueness, alias exclusion, host check, and size (< 50 MB) verifier |
| `scripts/qa/seo_baseline.mjs` | **LEGACY (stale)** | Expects flat `sitemap.xml` (`>= 200` locs); superseded by `seo_verify_all.mjs` |
| `scripts/qa/seo_integrity_test.py` | **LEGACY (stale)** | Checks `sitemap.xml` directly for wreck URLs; superseded by `seo_verify_all.mjs` |
| `scripts/qa/tests.html`, `scripts/qa/validate_data.html` | **DEV UTILITIES** | Browser-based data validation harnesses (disallowed in `robots.txt`) |

---

## 4. Repository vs. Live Production Comparison (2026-12-30)

| Check | Local Repo (`seo/continuous-improvement-v2`) | Live `https://www.wreckship.me` | Match? |
|---|---|---|---|
| Hosting / Server | Cloudflare Pages + Functions | `server: cloudflare` (Functions active) | **MATCH** |
| `/health` wreck count | `20930` | `20930` (`200`, `application/json`) | **MATCH** |
| `robots.txt` | Canonical `www.wreckship.me/sitemap.xml`, AI crawlers allowed | Identical (`200`, `text/plain`) | **MATCH** |
| `sitemap.xml` children | 4 children (`lastmod` 2026-12-30 locally) | 4 children (`lastmod` 2026-12-29 live) | **MATCH** (date stamp only) |
| `sitemap-pages.xml` count | `22` URLs | `22` URLs (`200`) | **MATCH** |
| `sitemap-wrecks.xml` count | `5,529` URLs | `5,529` URLs (`200`) | **MATCH** |
| `sitemap-yearly.xml` count | `166` URLs | `166` URLs (`200`) | **MATCH** |
| `sitemap-category.xml` count | `6` URLs | `6` URLs (`200`) | **MATCH** |
| Total sitemap URLs | `5,723` URLs | `5,723` URLs (GSC last read: `5,725` pre-`99605394`) | **MATCH** |
| Alias 301s (`/wreck/kursk/`, etc.) | `301` → canonical `www.wreckship.me` | `301` → canonical `www.wreckship.me` | **MATCH** |
| `functions/_middleware.js` (`*.pages.dev` noindex) | **Implemented & tested (10/10 PASS)** | **Not yet deployed** (`wrechship.pages.dev` has no `X-Robots-Tag`) | **PENDING DEPLOY** |
