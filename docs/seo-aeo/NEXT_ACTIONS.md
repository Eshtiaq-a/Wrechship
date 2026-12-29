# Wreckship SEO & AEO — Prioritized Next Actions

**Updated:** 2026-12-30  
**Branch:** `seo/continuous-improvement-v2` (ready for owner review & merge authorization)

---

## 1. Immediate Owner-Gated Actions (Deployment)
1. **Authorize merge of `seo/continuous-improvement-v2` → `main`** to deploy:
   - `functions/_middleware.js` (`X-Robots-Tag: noindex, nofollow` on `*.pages.dev` so staging/preview URLs never compete with `www.wreckship.me`).
   - `functions/wreck/[slug].js` SSR fixes (fixed 404 `/assets/assets/system.js` & `/assets/assets/layout/layout.js` script paths and `Cache-Control` comma syntax across all 20,930 wreck pages).
   - Upgraded 7 `sitemap-pages.xml` pages (`attribution`, `contact`, `contribute`, `cookies`, `privacy`, `near-me`, `compare`) with `og-default.png`, `WebPage`/`ContactPage` + `BreadcrumbList` JSON-LD, root-relative links, and substantive copy (all ≥ 200 words).
   - Upgraded all 9 `/explore/*/` collection hubs with `CollectionPage` + `ItemList` + `BreadcrumbList` JSON-LD, semantic overview tables, and enriched context on the 3 formerly thin hubs.
   - Immutable cache headers in `_headers` for `/assets/js/chunks/*` and `/assets/social/*`.
2. **Post-deploy live verification (5 minutes after merge):**
   - Confirm `curl -sI https://wrechship.pages.dev/` emits `x-robots-tag: noindex, nofollow` while `https://www.wreckship.me/` does **not**.
   - Confirm `https://www.wreckship.me/wreck/titanic/` returns valid `cache-control: public, max-age=0, must-revalidate, s-maxage=86400` and zero 404 module script requests.

## 2. Short-Term Authority & Indexing Actions (Weeks 1–4, Strictly \$0)
1. **External Backlink Seeding (Currently `0` External Links in GSC):**
   - Set GitHub repo About **Website** to `https://www.wreckship.me` and add topics (`shipwrecks`, `maritime-history`, `threejs`, `geojson`, `open-data`, `cloudflare-pages`).
   - Share the interactive 3D globe and free GeoJSON/CSV API authentically on Show HN, `r/dataisbeautiful`, `r/MapPorn`, `r/Shipwrecks`, `r/GIS`, and open-data/GIS awesome-lists.
2. **Google Search Console Weekly Monitoring:**
   - Track weekly snapshots in `docs/seo-aeo/SEARCH_PERFORMANCE_DASHBOARD.md`: Indexed pages (5 → hundreds), Crawl 404 % (15% → < 2%), Web & Generative AI CTR, and Rich Results / Enhancements (`BreadcrumbList`, `Event`).
   - Optional: verify a Domain property (`sc-domain:wreckship.me`) via Cloudflare DNS TXT for consolidated reporting.
3. **Controlled Sitemap Expansion Gate (WS3 / Wave 2–3):**
   - Keep `--scope deployed-static` (5,723 URLs) until GSC indexed pages climb past **250–500+** with healthy crawl-to-index ratios.
   - Only then expand to `--scope full-catalogue` (all 20,930 SSR wrecks) in monitored batches.

## 3. Medium-Term Performance & Content Wins (Next Cycle)
1. **Trim `dist/` asset bloat (from `PERFORMANCE_REPORT.md`):**
   - Exclude unused `assets/assets/scenes/_demo/` and unused `-2400.webp` demo files from `scripts/build.mjs` (saves ~41 MB and ~1,500 files from `dist/`).
   - Compress `/favicon.png` (currently 384.8 KB → < 20 KB).
2. **Build High-Value Geographic & Historical Collections (from `CONTENT_AUTHORITY_PLAN.md`):**
   - Only after current hubs index cleanly, add allowlisted regional hubs backed by strong catalogue density (e.g., North Atlantic, Baltic Sea, Mediterranean, Great Lakes, Pacific WWII) with zero doorway duplication.
3. **Coordinate with Claude Code Enrichment Pipeline:**
   - As Claude Code approves human-reviewed enriched records, surface verified historical depth and archival citations on SSR wreck pages to strengthen non-commodity E-E-A-T for Google AI Overviews.
