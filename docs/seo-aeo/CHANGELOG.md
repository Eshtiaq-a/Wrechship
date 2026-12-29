# Wreckship SEO/AEO Changelog

## 2026-12-30 — Phase 1: Evidence-Based Audit & Branch Isolation
- Created isolated branch `seo/aeo-indexing-foundation` from `62b9fde3` (`origin/main`).
- Recorded baseline `data/incidents.js` SHA-256: `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`.
- Completed live read-only crawl of `www.wreckship.me` (Vercel), `wreckship.me` (Vercel 308), and `wrechship.pages.dev` (Cloudflare Pages).
- Created full audit documentation suite in `docs/seo-aeo/`.

## 2026-12-30 — Phase 2: WS1–WS10 Implementation & Local Verification
- **WS1 & WS3:** Pinned `CANONICAL_BASE = 'https://www.wreckship.me'` in `functions/wreck/[slug].js` and `functions/api/wreck/[slug].js`; implemented HTTP 301 permanent redirects for all verified alias slugs in `functions/wreck/[slug].js`, `_redirects`, and `vercel.json`.
- **WS2 & WS8:** Rewrote `robots.txt` (canonical `www.wreckship.me` sitemap, unblocked `/api/` docs, removed `Crawl-delay: 1`, explicit search + AI crawler allow policies). Upgraded `scripts/generate_sitemaps.py` to default to `https://www.wreckship.me` and `--scope deployed-static` (5,725 verified deployed URLs: 5,529 indexable non-alias wrecks + 166 year hubs + 6 category hubs + 24 static/explore pages) with real file-mtime `lastmod`.
- **WS4:** Added `Organization` + `WebSite` + `WebApplication` JSON-LD, complete OG/Twitter metadata, accurate `20,930` record count, fixed GitHub URL, and crawlable hub links to `index.html`.
- **WS5 & WS7:** Added `AboutPage`/`Organization` JSON-LD and methodology to `about/index.html`; rewrote `api/index.html` to document the real `/api/wreck/{slug}.json|.csv|.kml|.gpx` and `/health` endpoints with `TechArticle` JSON-LD; upgraded `explore/index.html`, `wrecks/index.html`, and `globe/index.html` with `CollectionPage`/`ItemList`/`BreadcrumbList` JSON-LD and hub cross-links; fixed `generate_browse_pages.py` (canonical slugify, zero broken nav/footer links, `CollectionPage`+`ItemList`+`BreadcrumbList` JSON-LD, prev/next year links, sibling category links, 200-card cap on massive categories) and regenerated all 166 year + 6 category hubs.
- **WS6:** Upgraded `functions/wreck/[slug].js` with search-intent titles & descriptions, `Event` + `BreadcrumbList` JSON-LD (valid ISO dates only, verified `sameAs` sources only), visible breadcrumb nav, and removed synthetic "Latest news" cards (`href="#"`) and broken SHA-256 Wikidata 404 links.
- **WS10:** Updated `scripts/build.mjs` to copy `_redirects`, `sitemap-pages.xml`, `sitemap-wrecks.xml`, `pages.css`, and `googled1ce53816b48a1c1.html` into `dist/`, and excluded internal `data/quality/`, `data/enrichments/`, and `data/incoming/` artifacts from `dist/data/` (reducing max deployed asset from 22 MiB to 6.08 MiB; total files 7,755 / 20,000 limit).
- **QA:** Added `scripts/qa/seo_verify_all.mjs` (61/61 PASS), updated `scripts/test_functions.mjs` (21/21 + 13/13 + Health PASS) and `scripts/test_edge_cases.mjs` (40/40 PASS). Verified `data/incidents.js` SHA-256 unchanged.
