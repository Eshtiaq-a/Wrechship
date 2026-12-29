# Wreckship SEO/AEO Automated Verification Report

**Date:** 2026-12-30  
**Branch:** `seo/aeo-indexing-foundation`  
**Environment:** Local build (`dist/`) + Cloudflare Pages Functions local mock harness

## Test Results Summary

| Suite | Command | Result | Key Evidence |
|---|---|---|---|
| Sitemap & Robots Generator | `python3 scripts/generate_sitemaps.py --base-url https://www.wreckship.me --scope deployed-static` | **PASS** | 5,725 URLs across 4 XML files, 0 duplicates, 0 aliases, 0 `pages.dev` leaks |
| Comprehensive SEO/AEO/CF Suite | `node scripts/qa/seo_verify_all.mjs` | **61/61 PASS** | 0 missing sitemap URLs in `dist/`, 0 broken internal links across all key templates, 5/5 aliases 301→200, 50/50 SSR records valid, `dist/` = 7,755 files, max asset = 6.08 MiB |
| Cloudflare Functions Suite | `node scripts/test_functions.mjs` | **PASS (21/21 + 13/13 + Health)** | Canonical `https://www.wreckship.me`, `Event` + `BreadcrumbList`, GeoJSON API, Health `20930` |
| Extended Edge-Case Suite | `node scripts/test_edge_cases.mjs` | **40/40 PASS** | All 5 aliases + URL-encoded `doña-paz` return 301 → canonical; 20 random slugs 200; 100/100 related links; 10 random API slugs valid |
| Protected Catalogue Integrity | `shasum -a 256 data/incidents.js` | **PASS** | `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` (unchanged) |

## Deployment Verification Status
- **Completed & Tested Locally:** All code, template, sitemap, robots, redirect, and build hygiene changes verified locally.
- **Verified on Preview:** Pending owner authorization to push/preview on Cloudflare Pages.
- **Verified on Production:** Read-only pre-change audit completed; production cutover (DNS Vercel → Cloudflare Pages + merge to `main`) intentionally withheld pending owner approval.
- **Pending External GSC Actions:** Submit `https://www.wreckship.me/sitemap.xml`, verify Domain property `sc-domain:wreckship.me`, request indexing on key hubs, monitor weekly in `SEARCH_PERFORMANCE_DASHBOARD.md`.
