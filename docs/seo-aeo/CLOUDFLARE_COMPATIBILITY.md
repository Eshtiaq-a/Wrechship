# Agent 6 — Performance, Cloudflare Compatibility & Build Audit

**Date:** 2026-12-30

## 1. Cloudflare Pages Free Tier Limits Check

| Constraint | Hard Limit | Current `dist/` Baseline | Status |
|---|---|---|---|
| Deployed file count | 20,000 files | 7,725 files | PASS (38.6% of limit) |
| Max single asset size | 25 MiB | **22 MiB** (`dist/data/quality/records.json`) | **WARNING (88% of limit)** |
| Hosting / DB / APIs | \$0 free tier | \$0 (Cloudflare Pages Free + static shards) | PASS |

## 2. Build Pipeline Findings (`scripts/build.mjs`)

1. **Missing Sitemaps & Redirects in `dist/`:**
   - `rootFiles` in `scripts/build.mjs` copies `sitemap.xml`, `sitemap-category.xml`, `sitemap-yearly.xml`, `robots.txt` — it **omits** `sitemap-pages.xml`, `sitemap-wrecks.xml`, and `_redirects`!
   - This directly caused `/sitemap-pages.xml` and `/sitemap-wrecks.xml` to return **404** on `www.wreckship.me`!
2. **Unnecessary 22 MiB Build Artifact in `dist/`:**
   - `copyDir(ROOT/data, OUT_DIR/data)` blindly copies `data/quality/records.json` (22 MiB) and `data/enrichments/` (internal pipeline artifacts) into `dist/data/`!
   - Neither `data/quality/` nor `data/enrichments/` is needed by the public frontend or Cloudflare Functions. Excluding `quality/` and `enrichments/` from `dist/data/` drops the largest deployed asset from **22 MiB → 6.1 MiB** (`data/incidents.js`) and keeps `dist/` cleanly under both file-count and asset-size limits!
3. **Oversized Category HTML:**
   - `dist/category/cargo/index.html` is **3.4 MiB** because `generate_browse_pages.py` renders thousands of cards inline on one page. Capping/summarizing or cleanly structuring large category pages reduces payload dramatically for mobile/LCP.
4. **Security Headers & Caching (`_headers`):**
   - `_headers` has strong CSP, HSTS preload, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`.
   - `functions/_security-headers.js` mirrors these headers on SSR responses.
   - Must preserve all existing security headers intact.
