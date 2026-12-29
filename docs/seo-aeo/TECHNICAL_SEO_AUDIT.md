# Technical & On-Page SEO Audit (Post-Cutover Verification)

**Date:** 2026-12-30  
**Branch:** `seo/continuous-improvement-v2`  
**Owner:** Agent 01 & 02 (Technical SEO, Indexing & GSC Specialist)  
**Scope:** Live read-only post-cutover verification across all 4 hostnames (`http://wreckship.me`, `https://wreckship.me`, `https://www.wreckship.me`, `https://wrechship.pages.dev`) + implementation of `functions/_middleware.js` staging noindex guard.

---

## 1. Live Post-Cutover HTTP Verification Matrix (2026-12-30)

All probes executed read-only with redirect-following disabled (`NoRedirect`) to inspect exact hop status codes, `Server`, `Location`, `X-Robots-Tag`, canonical tags, and JSON-LD counts.

### 1.1 Host Consolidation & Protocol Redirects

| Request URL | Status | Server | `Location` | `X-Robots-Tag` (Live) | Verdict |
|---|---|---|---|---|---|
| `http://wreckship.me/` | `301` | `cloudflare` | `https://www.wreckship.me/` | — | **PASS** (single-hop HTTPS + www) |
| `https://wreckship.me/` | `301` | `cloudflare` | `https://www.wreckship.me/` | — | **PASS** (apex → www 301) |
| `https://www.wreckship.me/` | `200` | `cloudflare` | — | *(none — indexable)* | **PASS** (`canon=https://www.wreckship.me/`, `ld=1`) |
| `https://wrechship.pages.dev/` | `200` | `cloudflare` | — | **NONE (GAP)** | **FIXED LOCALLY** via `functions/_middleware.js` |

### 1.2 Crawl Infrastructure, Assets & Legacy Redirects (`www.wreckship.me`)

| Path | Status | Content-Type | `Location` / Details | Verdict |
|---|---|---|---|---|
| `/robots.txt` | `200` | `text/plain` | Points to `https://www.wreckship.me/sitemap.xml`, AI crawlers allowed | **PASS** |
| `/sitemap.xml` | `200` | `application/xml` | Sitemap index with 4 children (all `www.wreckship.me`) | **PASS** |
| `/sitemap-pages.xml` | `200` | `application/xml` | `22` URLs | **PASS** |
| `/sitemap-wrecks.xml` | `200` | `application/xml` | `5,529` URLs | **PASS** |
| `/sitemap-yearly.xml` | `200` | `application/xml` | `166` URLs | **PASS** |
| `/sitemap-category.xml` | `200` | `application/xml` | `6` URLs | **PASS** |
| `/favicon.ico` | `200` | `image/vnd.microsoft.icon` | Resolves prior GSC 404 | **PASS** |
| `/pages.css` | `200` | `text/css` | `26,453` bytes; resolves prior GSC 404 | **PASS** |
| `/wiki/` | `301` | `text/plain` | `Location: /wrecks/` (resolves prior GSC 404) | **PASS** |
| `/cookies` | `308` | — | `Location: /cookies/` (resolves duplicate canonical) | **PASS** |
| `/cookies/` | `200` | `text/html` | `canon=https://www.wreckship.me/cookies/`, `ld=0` | **PASS** |
| `/about.html` | `301` | `text/plain` | `Location: /about/` | **PASS** |
| `/nonexistent-seo-probe-404` | `404` | `text/html` | Returns true 404 (`404.html` emits canonical to `/404.html` — minor hygiene note) | **PASS (minor note)** |

### 1.3 SSR Wreck Pages, Aliases, API & Health

| URL | Status | `Location` / Canonical | JSON-LD / Details | Verdict |
|---|---|---|---|---|
| `https://www.wreckship.me/wreck/titanic/` | `200` | `canon=https://www.wreckship.me/wreck/titanic/` | `ld=1`, title: `RMS Titanic (1912) Shipwreck: Location & History \| Wreckship` | **PASS** |
| `https://wrechship.pages.dev/wreck/titanic/` | `200` | `canon=https://www.wreckship.me/wreck/titanic/` | `ld=1` (needs `X-Robots-Tag` from `_middleware.js`) | **FIXED LOCALLY** |
| `https://www.wreckship.me/wreck/1142-possibly/` | `200` | `canon=https://www.wreckship.me/wreck/1142-possibly/` | `ld=1` (SSR working — previously 404 on Vercel) | **PASS** |
| `https://wrechship.pages.dev/wreck/1142-possibly/` | `200` | `canon=https://www.wreckship.me/wreck/1142-possibly/` | `ld=1` | **FIXED LOCALLY** |
| `https://www.wreckship.me/wreck/kursk/` | `301` | `https://www.wreckship.me/wreck/k-141-kursk/` | Function-level 301 | **PASS** |
| `https://www.wreckship.me/wreck/steuben/` | `301` | `https://www.wreckship.me/wreck/general-von-steuben/` | Function-level 301 | **PASS** |
| `https://www.wreckship.me/wreck/dongfang-zhi-xing/` | `301` | `https://www.wreckship.me/wreck/dong-fang-zhi-xing/` | Function-level 301 | **PASS** |
| `https://www.wreckship.me/wreck/do%C3%B1a-paz/` | `301` | `https://www.wreckship.me/wreck/dona-paz/` | Unicode alias 301 | **PASS** |
| `https://wrechship.pages.dev/wreck/kursk/` | `301` | `https://www.wreckship.me/wreck/k-141-kursk/` | Cross-host canonical 301 | **PASS** |
| `https://www.wreckship.me/api/wreck/titanic.json` | `200` | `application/geo+json` | Live SSR GeoJSON API | **PASS** |
| `https://wrechship.pages.dev/api/wreck/titanic.json` | `200` | `application/geo+json` | Live SSR GeoJSON API | **PASS** |
| `https://www.wreckship.me/health` | `200` | `application/json` | `{"ok":true,"wrecks":20930,"version":"1.0.0"}` | **PASS** |
| `https://wrechship.pages.dev/health` | `200` | `application/json` | `{"ok":true,"wrecks":20930,"version":"1.0.0"}` | **PASS** |

---

## 2. Template-by-Template Post-Cutover Status

| Template | Live Status | Canonical | JSON-LD | Notes |
|---|---|---|---|---|
| `/` (`index.html`) | `200` | `https://www.wreckship.me/` | `1` (`Organization`, `WebSite`, `WebApplication`) | Answer-first summary, accurate `20,930` count, hub links live |
| `/wrecks/` | `200` | `https://www.wreckship.me/wrecks/` | `1` (`CollectionPage`, `ItemList`, `BreadcrumbList`) | `34,531` bytes |
| `/explore/` | `200` | `https://www.wreckship.me/explore/` | `1` (`CollectionPage`, `ItemList`, `BreadcrumbList`) | `10,940` bytes |
| `/globe/` | `200` | `https://www.wreckship.me/globe/` | `1` (`WebSite`, `WebApplication`) | `129,245` bytes |
| `/about/` | `200` | `https://www.wreckship.me/about/` | `1` (`AboutPage`, `Organization`, `BreadcrumbList`) | `10,568` bytes |
| `/api/` | `200` | `https://www.wreckship.me/api/` | `1` (`TechArticle`, `Organization`, `BreadcrumbList`) | `11,551` bytes; unblocked in `robots.txt` |
| `/year/{y}/` (166 pages) | `200` | `https://www.wreckship.me/year/{y}/` | `1` (`CollectionPage`, `ItemList`, `BreadcrumbList`) | `/year/1912/` verified `26,779` bytes |
| `/category/{c}/` (6 pages) | `200` | `https://www.wreckship.me/category/{c}/` | `1` (`CollectionPage`, `ItemList`, `BreadcrumbList`) | `/category/ferry/` verified `120,526` bytes (down from 3.4 MiB on cargo) |
| `/wreck/{slug}/` (SSR) | `200` | `https://www.wreckship.me/wreck/{slug}/` | `1` (`Event`, `BreadcrumbList`) | Valid ISO dates only, fallback OG/hero images, answer-first summary + fact table |

---

## 3. Staging Noindex Middleware (`functions/_middleware.js`)

### Problem Identified
Even though `wrechship.pages.dev` emits `<link rel="canonical" href="https://www.wreckship.me/...">`, canonical tags are hints rather than directives. Cloudflare Pages preview URLs (`wrechship.pages.dev` and `<branch>.wrechship.pages.dev`) also serve `/robots.txt` (which allows crawling), creating a risk of staging URLs being crawled or indexed alongside production.

### Solution Implemented
Created `functions/_middleware.js` at the root of Cloudflare Pages Functions:
- Intercepts every Cloudflare Pages response (static assets and Pages Functions alike) via `export async function onRequest(context)`.
- Checks `new URL(context.request.url).hostname.toLowerCase().endsWith('.pages.dev')`.
- **On `*.pages.dev`:** Clones headers, sets `X-Robots-Tag: noindex, nofollow`, preserves all security headers, `Location`, status code, and null-body semantics (`204`/`304`).
- **On `www.wreckship.me`, `wreckship.me`, and all non-`.pages.dev` hosts:** Returns `response` untouched (zero header mutation, zero impact on production indexing).

### Local Verification Results (10/10 PASS)
Tested with Node ESM against `functions/_middleware.js`:
1. `https://wrechship.pages.dev/` (200) → `X-Robots-Tag: noindex, nofollow`, preserves `X-Frame-Options: DENY` and body.
2. `https://seo-v2.wrechship.pages.dev/wreck/titanic/` (200) → `X-Robots-Tag: noindex, nofollow`.
3. `https://WRECHSHIP.PAGES.DEV/robots.txt` (uppercase) → `X-Robots-Tag: noindex, nofollow`.
4. `https://wrechship.pages.dev/wreck/kursk/` (301) → preserves `301` + `Location` + adds `X-Robots-Tag: noindex, nofollow`.
5. `https://wrechship.pages.dev/assets/app.js` (304) → preserves `304` null-body + adds `X-Robots-Tag: noindex, nofollow`.
6. `https://www.wreckship.me/` → exact pass-through, `X-Robots-Tag: null`.
7. `https://www.wreckship.me/wreck/titanic/` → exact pass-through, `X-Robots-Tag: null`.
8. `https://wreckship.me/` → exact pass-through, `X-Robots-Tag: null`.
9. `http://localhost:8788/` → exact pass-through, `X-Robots-Tag: null`.
10. `https://pages.dev.example.com/` (lookalike) → exact pass-through, `X-Robots-Tag: null`.

---

## 4. Remaining Minor Technical Hygiene Items

| Priority | Item | Detail |
|---|---|---|
| Low | `404.html` canonical tag | Live 404 responses emit `<link rel="canonical" href="https://www.wreckship.me/404.html">`. Safe to remove canonical from `404.html` in a future HTML pass so error pages do not declare a canonical. |
| Low | Legacy QA scripts | `scripts/qa/seo_baseline.mjs` and `scripts/qa/seo_integrity_test.py` still assert against a flat `sitemap.xml`; update or archive them in a QA cleanup pass (covered by `scripts/qa/seo_verify_all.mjs` today). |
| Low | Deploy `functions/_middleware.js` | Once merged and deployed, re-run `curl -I https://wrechship.pages.dev/` and `curl -I https://www.wreckship.me/` to confirm `X-Robots-Tag: noindex, nofollow` appears ONLY on `*.pages.dev`. |
