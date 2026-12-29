# Wreckship — Indexing & Google Search Console (GSC) Report

**Date:** 2026-12-30  
**Property:** `https://www.wreckship.me/`  
**Source of Truth:** Verified 2026-12-30 GSC baseline recorded in `docs/seo-aeo/SEARCH_PERFORMANCE_DASHBOARD.md` + live production verification.

---

## 1. Verified GSC Performance Baseline (2026-12-30, 3-Month Window)

| Metric | Web Search | Generative AI Features | Notes |
|---|---|---|---|
| **Clicks** | **17** | **9** | Gen AI drives 52.9% of total click volume |
| **Impressions** | **588** | **57** | — |
| **CTR** | **2.9%** | **15.8%** | Gen AI CTR is **5.4×** Web Search CTR |
| **Average Position** | **6.9** | — | Brand `wreckship` ~6.1; non-brand map queries ~57–76.5 |
| **Indexed Pages** | **5** | — | Pre-cutover baseline (`/`, `/about/`, `/contact/`, `/cookies`, `/privacy/`) |
| **Sitemap Status** | **Success** (`/sitemap.xml`) | — | **5,725 discovered pages** across all 4 child sitemaps (up from `0`) |
| **External Links** | **0** | — | 12 internal links pre-sitemap; external authority is the #1 off-page gap |
| **Average Crawl Latency** | **96 ms** | — | Fast Cloudflare edge response; HTTPS: 0 issues |
| **Pre-Fix Crawl 404 Rate** | **15%** (`22 / 150`) | — | Caused by missing `/favicon.ico`, `/pages.css`, `/wiki/` — all resolved 2026-12-30 |
| **Search Generative AI Control** | **Include** | — | Confirmed enabled |

### Device & Geography Split (2026-12-30)
- **Web Devices:** Mobile `9 clicks / 495 impr (1.8% CTR, pos 6.1)` vs Desktop `8 clicks / 90 impr (8.9% CTR, pos 11.0)` vs Tablet `0 / 3`.
- **Gen AI Devices:** Desktop `7 / 29 (24.1% CTR)` vs Mobile `2 / 26 (7.7% CTR)`.
- **Top Countries (Web):** Philippines (`4` clicks / `30.8%` CTR), Canada (`2` / `20%`), Indonesia (`2` / `25%`), UK (`2` / `28.6%`), US (`1` / `35` impr, `2.9%` CTR).

---

## 2. Sitemap Inventory & Crawl Coverage Analysis

### 2.1 Sitemap Breakdown (Live vs. Last GSC Read)

| Sitemap File | Live URLs (2026-12-30) | Scope & Purpose | Priority / Changefreq |
|---|---|---|---|
| `https://www.wreckship.me/sitemap.xml` | 4 children (index) | Master sitemap index referenced in `robots.txt` | — |
| `https://www.wreckship.me/sitemap-wrecks.xml` | **5,529** | Deployed, indexable, non-alias static wreck pages (`--scope deployed-static`) | `0.7` / `monthly` |
| `https://www.wreckship.me/sitemap-yearly.xml` | **166** | Year hubs (`/year/{y}/`) | `0.8` / `monthly` |
| `https://www.wreckship.me/sitemap-category.xml` | **6** | Category hubs (`/category/{c}/`) | `0.8` / `monthly` |
| `https://www.wreckship.me/sitemap-pages.xml` | **22** | Core pages (`/`, `/globe/`, `/wrecks/`, `/explore/`, `/api/`, `/about/`, tools, legal, 9 `/explore/*` collections) | `0.5–1.0` |
| **Total Submitted** | **5,723** | *(5,725 at last GSC read; commit `99605394` trimmed 2 thin utility pages)* | 0 duplicates, 0 aliases, 0 404s |

### 2.2 Total Catalogue vs. Submitted Scope
- **Total live SSR-capable wreck records (`/health`):** `20,930`
- **Currently submitted in `sitemap-wrecks.xml`:** `5,529` (`26.4%` of catalogue)
- **Intentionally held back from sitemap (still live `200` via SSR & internal links):** `15,401` records

### 2.3 Root Causes Already Eliminated (2026-12-30)
1. **Sitemap discovery unlocked:** Fixed `robots.txt` and `sitemap.xml` hostnames (`wrechship.pages.dev` → `www.wreckship.me`) and fixed `scripts/build.mjs` so all 4 child sitemaps deploy with `200`. GSC immediately shifted from `0` → `5,725` discovered pages.
2. **15% Googlebot 404 waste eliminated:** Deployed `/favicon.ico` (`200`), `/pages.css` (`200`), and `/wiki/` → `301 /wrecks/`.
3. **Duplicate canonical conflict eliminated:** Removed duplicate root `cookies.html` / `about.html` static files from `dist/`, so `/cookies` cleanly redirects (`308`) to `/cookies/` and `*.html` legacy routes redirect (`301`) to trailing-slash canonicals.
4. **Staging indexation guard added locally:** `functions/_middleware.js` adds `X-Robots-Tag: noindex, nofollow` exclusively to `*.pages.dev` hosts while leaving `www.wreckship.me` untouched.

---

## 3. Prioritized Indexing & Controlled Expansion Plan

Because the site currently has **5 indexed pages**, **0 external backlinks**, and **5,723 newly submitted URLs**, flooding Google with all `20,930` URLs at once would risk high "Discovered – currently not indexed" rates and dilute crawl focus across sparse records. Expand strictly in gated waves:

### Wave 1 — Foundation & Hub Consolidation (Active Now: 5,723 URLs)
- **Scope:** Current `--scope deployed-static` (`5,723` URLs: `22` core/collection pages + `6` category hubs + `166` year hubs + `5,529` deployed wreck pages).
- **Priority URLs already requested in GSC URL Inspection:** `/`, `/wrecks/`, `/explore/`, `/globe/`, `/about/`, `/api/`.
- **Immediate Owner Actions:**
  1. Deploy `functions/_middleware.js` so `wrechship.pages.dev` serves `X-Robots-Tag: noindex, nofollow`.
  2. Add a GSC **Domain property** (`sc-domain:wreckship.me`) alongside the existing URL-prefix property to monitor apex (`wreckship.me`) and protocol redirects holistically.
  3. Confirm in GSC Crawl Stats that the 404 response share drops from `15%` toward `< 2%` over the next 2–4 weeks.
  4. Begin earning genuine external links (GitHub repo/topics, maritime history & GIS communities, open-data catalogues) to lift domain authority from `0` external links.

### Wave 2 — Quality-Gated SSR Expansion (Next Gate)
- **Entry Gate (must be observed in GSC before expanding):**
  - Core hubs (`/`, `/wrecks/`, `/explore/`, `/globe/`, `/about/`, `/api/`, all 6 `/category/*`, and top `/year/*`) are indexed in GSC.
  - At least `50%+` of Wave 1 (`~2,800+` pages) are indexed with low "Crawled – currently not indexed" ratio and crawl latency remains healthy (`< 200 ms`).
- **Action:** Introduce a quality-filtered sitemap tier (e.g., enriched records and high-completeness SSR records with verified date, coordinates, source URL, and non-generic vessel name) rather than jumping straight to raw unnamed/sparse Canmore rows.

### Wave 3 — Full-Catalogue Consideration (`--scope full-catalogue`, 20,930+ URLs)
- **Entry Gate:** Wave 2 indexation ratio stays strong (`> 60%`), external backlinks are established (`> 0`), and sparse/unnamed records either have substantive archival content or are kept `noindex`/excluded from sitemaps.
- **Technical Readiness:** `scripts/generate_sitemaps.py --scope full-catalogue` already supports reading `dist/data/shards/index.json` and auto-splitting at `45,000` URLs per file (well under Google's 50,000 / 50 MB limit).

---

## 4. Monitoring Cadence & Verification Checklist

Track weekly in `docs/seo-aeo/SEARCH_PERFORMANCE_DASHBOARD.md` (use 2–4 week windows before attributing ranking changes):
- [ ] **Indexing > Pages:** Track Indexed count growth (`5` → hubs → wreck pages) and monitor "Discovered – currently not indexed" vs "Crawled – currently not indexed".
- [ ] **Indexing > Sitemaps:** Confirm `/sitemap.xml` stays `Success` and reflects `5,723` discovered URLs on next re-read.
- [ ] **Settings > Crawl Stats:** Verify 404 share falls from `15%` and average response time stays near `~96 ms`.
- [ ] **Performance (Web & Gen AI):** Watch mobile CTR (`1.8%` vs desktop `8.9%`) and Gen AI CTR (`15.8%`) as newly indexed hubs and wreck pages enter impressions.
- [ ] **Links:** Track first external referring domains and internal link graph expansion beyond the pre-sitemap `12` links.
