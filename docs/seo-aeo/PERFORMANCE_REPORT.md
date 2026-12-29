# Wreckship — Performance & Core Web Vitals Report

**Date:** 2026-12-30  
**Scope:** Live production (`https://www.wreckship.me`, Cloudflare Pages) + local production build (`dist/`)  
**Branch:** `seo/continuous-improvement-v2`  
**Hosting Budget:** $0/mo (Cloudflare Pages Free tier)

---

## 1. Executive Summary

- **Live delivery is fast and Brotli-compressed (`content-encoding: br`):** All 8 representative templates return `HTTP 200` on Cloudflare Pages with warm TTFB between **25 ms and 85 ms** (cold edge/SSR misses range 352–747 ms; GSC crawl latency averages **96 ms**).
- **Cloudflare Pages Free tier headroom is healthy:** `dist/` contains **7,834 files** (39.2% of the 20,000-file limit) and its largest file is **6.08 MiB** (`dist/data/incidents.js`, 24.3% of the 25 MiB single-asset limit) — down sharply from the pre-v1 baseline of **22 MiB** (`dist/data/quality/records.json`).
- **Three.js is cleanly isolated to `/globe/`:** The homepage (`/`) does **not** load Three.js, `incidents.js` (6.38 MB raw / 843 KB Brotli), or `emodnet_data.js` (436 KB raw / 56 KB Brotli).
- **`_headers` hardened for immutable caching:** Added explicit `public, max-age=31536000, immutable` rules for content-hashed `/assets/js/chunks/*` and `/assets/social/*` (using `! Cache-Control` detach to avoid duplicate headers with `/*.png`), without altering any security headers (CSP, HSTS, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`).
- **Primary bottlenecks identified for the $0 roadmap:**
  1. `/globe/` synchronously blocks on `incidents.js` (6.38 MB raw / 843 KB `br`, 1.82 s cold TTFB) and `emodnet_data.js` (436 KB raw / 56 KB `br`) before booting the globe, plus fetches two uncached remote textures from `threejs.org` (751 KB total).
  2. `/` and `/globe/` load **6–9 separate render-blocking CSS files** (~147–157 KB raw / ~33–36 KB `br`), **5 Google Fonts families**, and a synchronous `<script src="/assets/assets/backgrounds/backgrounds.js">` in `<head>`.
  3. `dist/assets/assets/` contains **1,594 files / 41 MB** of design-system assets including unused `_demo/` and `-2400.webp` files (largest asset bloat in `dist/`).
  4. `/favicon.png` referenced by `/wrecks/`, `/explore/`, and `/api/` is **384.8 KB**.
  5. `/wreck/titanic/` (Cloudflare Pages Function SSR) emits a malformed semicolon in `cache-control: public, max-age=0, must-revalidate; s-maxage=86400`, omits `Strict-Transport-Security` (not present in `functions/_security-headers.js`), and references `/assets/system.js` & `/assets/layout/layout.js` (missing the `/assets/assets/` prefix).

---

## 2. Live Template Measurements (`https://www.wreckship.me`)

Measured via `curl -sS -o /dev/null -H "Accept-Encoding: br, gzip"` (2 passes per URL) and `--compressed` for uncompressed HTML byte counts on 2026-12-30.

| Template | HTTP | Cold TTFB | Warm TTFB | Transfer (`br`) | Raw HTML | Compression | `cf-cache-status` | `cache-control` |
|---|---:|---:|---:|---:|---:|---|---|---|
| `/` | 200 | 356 ms | **35 ms** | 9.8 KB | 38.6 KB | `br` (74.6%) | `DYNAMIC` | `public, max-age=0, must-revalidate` |
| `/globe/` | 200 | 399 ms | **25 ms** | 30.2 KB | 129.0 KB | `br` (76.6%) | `DYNAMIC` | `public, max-age=0, must-revalidate` |
| `/wrecks/` | 200 | 67 ms | **55 ms** | 7.1 KB | 34.6 KB | `br` (79.4%) | `DYNAMIC` | `public, max-age=0, must-revalidate` |
| `/explore/` | 200 | 360 ms | **44 ms** | 2.9 KB | 10.6 KB | `br` (73.0%) | `DYNAMIC` | `public, max-age=0, must-revalidate` |
| `/wreck/titanic/` | 200 | 452 ms | **85 ms** | 7.8 KB | 35.8 KB | `br` (78.2%) | `DYNAMIC` | `public, max-age=0, must-revalidate; s-maxage=86400` *(note semicolon)* |
| `/year/1912/` | 200 | 37 ms | **34 ms** | 4.2 KB | 26.4 KB | `br` (84.2%) | `DYNAMIC` | `public, max-age=0, must-revalidate` |
| `/category/ferry/` | 200 | 65 ms | **61 ms** | 8.9 KB | 120.2 KB | `br` (92.6%) | `DYNAMIC` | `public, max-age=0, must-revalidate` |
| `/api/` | 200 | 352 ms | **55 ms** | 3.4 KB | 11.2 KB | `br` (69.2%) | `DYNAMIC` | `public, max-age=0, must-revalidate` |

*Note: All 7 static HTML routes return full security headers (`Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, CSP). `/wreck/titanic/` (Pages Function SSR) returns CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `Referrer-Policy`, but omits `Strict-Transport-Security`.*

### Live Static Asset Caching & Compression Sample

| Asset | HTTP | Transfer (`br`/raw) | Encoding | `cf-cache-status` | `cache-control` |
|---|---:|---:|---|---|---|
| `/pages.css` | 200 | 5.3 KB | `br` | `HIT` (`age: 2817`) | `public, max-age=86400, must-revalidate` |
| `/assets/assets/system.css` | 200 | 13.0 KB | `br` | `MISS` | `public, max-age=86400, must-revalidate` |
| `/assets/assets/system.js` | 200 | 12.8 KB | `br` | `MISS` | `public, max-age=14400, must-revalidate` |
| `/assets/js/system.js` | 200 | 6.5 KB | `br` | `MISS` | `public, max-age=14400, must-revalidate` |
| `/assets/js/layout.js` | 200 | 9.1 KB | `br` | `MISS` | `public, max-age=14400, must-revalidate` |
| `/assets/social/og-default.png` | 200 | 31.8 KB | raw PNG | `HIT` (`age: 676`) | `public, max-age=31536000, immutable` |
| `/assets/social/wrecks/titanic.png` | 200 | 23.8 KB | raw PNG | `MISS` | `public, max-age=31536000, immutable` |
| `/assets/photos/maritime-researcher.jpg` | 200 | 219.5 KB | raw JPG | `MISS` | `public, max-age=14400, must-revalidate` |
| `/assets/photos/globe-closeup.jpg` | 200 | 165.9 KB | raw JPG | `MISS` | `public, max-age=14400, must-revalidate` |
| `/favicon.png` | 200 | **384.8 KB** | raw PNG | `MISS` | `public, max-age=31536000, immutable` |
| `/data/incidents.js` | 200 | **843.2 KB** (1.82 s TTFB) | `br` | `MISS` | `public, max-age=14400, must-revalidate` |
| `/data/shards/index.json` | 200 | 179.0 KB (58 ms TTFB) | `br` | `DYNAMIC` | `public, max-age=3600, must-revalidate` |
| `/emodnet_data.js` | 200 | 56.2 KB (1.13 s TTFB) | `br` | `MISS` | `public, max-age=14400, must-revalidate` |

---

## 3. Local `dist/` Build & Cloudflare Free Tier Audit

### Before vs. After (v1 Baseline → Current `seo/continuous-improvement-v2`)

| Metric | Limit (CF Free) | Baseline (2026-12-30 v1) | Current `dist/` | Status |
|---|---|---|---|---|
| Total `dist/` file count | 20,000 files | 7,725 files | **7,834 files** (39.2%) | PASS |
| Total `dist/` size | — | — | **269 MB** | INFO |
| Largest single asset | 25 MiB | 22.0 MiB (`data/quality/records.json`) | **6.08 MiB** (`data/incidents.js`, 24.3%) | **PASS (-72.4%)** |
| `dist/category/cargo/index.html` | — | 3.4 MiB | **159 KB** | **PASS (-95.4%)** |
| `_headers` `/assets/js/chunks/*` | — | Missing (default 4h `max-age=14400`) | `public, max-age=31536000, immutable` | **FIXED** |
| `_headers` `/assets/social/*` | — | Implicit via `/*.png` only | Explicit `! Cache-Control` + `public, max-age=31536000, immutable` | **FIXED** |

### `dist/` Composition by Top-Level Directory

| Directory | Files | Disk Size | Notes |
|---|---:|---:|---|
| `dist/wreck/` | 5,534 | 187 MB | Pre-rendered canonical wreck pages |
| `dist/assets/` | 1,821 | 48 MB | Includes `dist/assets/assets/` (**1,594 files / 41 MB**) and `dist/assets/social/` (203 PNGs / 5.2 MB) |
| `dist/data/` | 123 | 21 MB | `incidents.js`, `wrecks_combined.json`, `incidents_curated.json`, `emodnet_all.json`, `shards/` |
| `dist/year/` | 166 | 6.9 MB | Yearly index pages |
| `dist/docs/` | 131 | 3.3 MB | Internal docs (including 792 KB `map-desktop.png`) copied into `dist/` |
| `dist/category/` | 6 | 620 KB | Category pages (18 KB – 159 KB each) |

### Largest 15 Assets in `dist/` (vs. 25 MiB Limit)

| # | File | Size (Bytes) | Size (Human) | % of 25 MiB Limit | Used on Public Pages? |
|---:|---|---:|---:|---:|---|
| 1 | `dist/data/incidents.js` | 6,380,037 | 6.08 MiB | 24.3% | Yes (`/globe/`) |
| 2 | `dist/data/wrecks_combined.json` | 2,197,583 | 2.10 MiB | 8.4% | Data export / API |
| 3 | `dist/data/incidents_curated.json` | 1,629,366 | 1.55 MiB | 6.2% | Data export / API |
| 4 | `dist/sitemap-wrecks.xml` | 967,809 | 945 KiB | 3.7% | Sitemap |
| 5 | `dist/assets/assets/scenes/_demo/photo-c391.jpg` | 870,090 | 850 KiB | 3.3% | **No (unused demo)** |
| 6 | `dist/docs/images/map-desktop.png` | 792,019 | 773 KiB | 3.0% | Docs only |
| 7 | `dist/assets/assets/photos/img/m37164269-2400.webp` | 772,450 | 754 KiB | 2.9% | **No (unused stock)** |
| 8 | `dist/assets/assets/scenes/_demo/photo-c393.jpg` | 682,553 | 667 KiB | 2.6% | **No (unused demo)** |
| 9 | `dist/assets/assets/photos/img/m44931831-2400.webp` | 671,448 | 656 KiB | 2.6% | **No (unused stock)** |
| 10 | `dist/data/emodnet_all.json` | 634,943 | 620 KiB | 2.4% | Data export |
| 11 | `dist/data/shards/index.json` | 575,908 | 562 KiB | 2.2% | Yes (SSR/search index) |
| 12 | `dist/assets/assets/photos/img/m155271467-2400.webp` | 544,292 | 532 KiB | 2.1% | **No (unused stock)** |
| 13 | `dist/assets/assets/layout/img/photo-d540.jpg` | 523,701 | 511 KiB | 2.0% | **No (unused demo)** |
| 14 | `dist/assets/assets/layout/img/photo-d534.jpg` | 516,491 | 504 KiB | 2.0% | **No (unused demo)** |
| 15 | `dist/assets/assets/photos/img/m33603558-2400.webp` | 505,560 | 494 KiB | 1.9% | **No (unused stock)** |

### JS/CSS Bundle Weights & Three.js Loading Strategy

- **Homepage (`/`):**
  - **Three.js:** Not loaded (0 KB).
  - **CSS:** 9 stylesheet requests (`/assets/assets/system.css`, `cards.css`, `motion.css`, `backgrounds.css`, `layout.css`, `icon.css`, `search/fragment.css`, `window/fragment.css`, `code/fragment.css`) = **156.9 KB raw** (~36 KB `br`) + Google Fonts stylesheet (5 families).
  - **JS:** Synchronous `backgrounds.js` (9.1 KB raw / 3.8 KB `br`) + ES modules `system.js` (35.7 KB raw / 12.8 KB `br`), `layout.js` (15.1 KB raw / 5.5 KB `br`), `fx.js` (41.4 KB raw), and modulepreloaded `moments/*` (~22.6 KB raw). Total JS ~124 KB raw.
  - **Images:** 2 lazy-loaded JPEGs (`maritime-researcher.jpg` 219 KB, `globe-closeup.jpg` 166 KB) + 1 SVG icon (`mark-initial.svg` 194 B).
- **Interactive 3D Globe (`/globe/`):**
  - **Three.js Strategy:** `<link rel="preload" as="script" href="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js" ...>` in `<head>` (120.9 KB `br`, 42 ms TTFB from cdnjs), then dynamically appended inside `boot()` after `INCIDENTS_CLEAN` and UI controls initialize, followed by `initGlobe()`. Textures are fetched from `threejs.org` (`earth_atmos_2048.jpg` 512.6 KB, 844 ms TTFB; `moon_1024.jpg` 238.1 KB, 355 ms TTFB).
  - **Data Payloads (Primary Bottleneck):** Synchronous `<script src="/data/incidents.js">` (**6.38 MB raw / 843 KB `br`**) + `<script src="/emodnet_data.js">` (**436 KB raw / 56 KB `br`**) execute before `boot()`.
  - **Feature Modules:** 6 ES modules under `/globe/features/` (`collections.js` 15.4 KB, `ais-traffic.js` 14.0 KB, `historical-overlays.js` 10.5 KB, `animations.js` 9.1 KB, `near-me.js` 8.1 KB, `performance.js` 1.1 KB — 58.2 KB raw total).
- **Content/Directory Templates (`/wrecks/`, `/explore/`, `/api/`):**
  - Ultra-lightweight: single `/pages.css` (26.5 KB raw / 5.3 KB `br`), `/cookie-consent.js` (6.7 KB raw), `/analytics.js` (4.2 KB raw). Only outlier is `/favicon.png` (384.8 KB).
- **Image Formats in `dist/` (excluding unused `dist/assets/assets/`):**
  - `207 PNG` (203 social OG cards averaging ~26 KB each + `favicon.png` 385 KB + docs PNGs)
  - `10 JPG` (3 homepage/editorial photos 166–219 KB each — no WebP/AVIF variants yet)
  - `1 SVG` (`mark-initial.svg` 194 B)

---

## 4. Core Web Vitals & Field Data Status

- **CrUX / GSC Core Web Vitals Field Status (as of 2026-12-28 / 2026-12-30):** **No field data available (insufficient traffic)** — property had 17 web clicks / 588 impressions over the 3-month window prior to the 2026-12-30 sitemap cutover (5,725 URLs now discovered).
- **Mobile vs. Desktop Traffic Context (GSC 2026-12-30):**
  - **Mobile accounts for 84.2% of Web impressions** (495 of 588) but has a much lower CTR (**1.8%**) than Desktop (**8.9%** on 90 impressions). Improving mobile LCP/INP directly protects the majority traffic segment once indexing expands.

### Mobile vs. Desktop Bottleneck Matrix

| CWV Metric | Primary Mobile Bottleneck | Primary Desktop Bottleneck | Severity |
|---|---|---|---|
| **LCP** (Target ≤ 2.5 s) | 9 render-blocking CSS files + 5 Google Font families + sync `backgrounds.js` on `/`, `/year/*`, `/category/*`, `/wreck/*`; on `/globe/`, 843 KB `br` `incidents.js` parse + 513 KB remote `earth_atmos_2048.jpg` (844 ms TTFB). | Same render-blocking CSS chain on `/` and remote `threejs.org` textures on `/globe/` (faster CPU/network reduces parse pain, but RTT waterfall remains). | **High on `/globe/`, Medium on `/`** |
| **INP** (Target ≤ 200 ms) | Main-thread parse/execution of 6.38 MB `incidents.js` + `annotateStacks()` over 20,930 records on `/globe/` blocks input on mid-tier mobile CPUs; WebGL shader/point-cloud setup runs immediately on load. | Noticeable initial jank during `incidents.js` eval + Three.js scene init, smooth afterward. | **High on `/globe/`, Low elsewhere** |
| **CLS** (Target ≤ 0.1) | 5 Google Fonts families (`display=swap`) can cause font-swap reflow if fallback metrics differ; images on `/` (`maritime-researcher.jpg`, `globe-closeup.jpg`) should declare explicit `width`/`height` or `aspect-ratio`. | Minimal; layout containers are stable once fonts settle. | **Low–Medium** |

---

## 5. `_headers` Changes Applied

Updated `/_headers` to add explicit immutable caching for content-hashed JS chunks and social OG assets while keeping **every security header byte-identical**:

```text
/assets/js/chunks/*
  Cache-Control: public, max-age=31536000, immutable

/assets/social/*
  ! Cache-Control
  Cache-Control: public, max-age=31536000, immutable
```

- **Why `! Cache-Control` on `/assets/social/*`:** `/*.png` already sets `Cache-Control: public, max-age=31536000, immutable`. Detaching first prevents duplicate `Cache-Control` headers on `.png` files under `/assets/social/` while ensuring any future `.webp`/`.jpg` social cards also receive immutable caching.
- **Security headers verified intact:** `X-Frame-Options: DENY`, `X-XSS-Protection: 1; mode=block`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`, and `Content-Security-Policy` were not modified.

---

## 6. $0 Optimization Roadmap (Prioritized)

| Priority | Action | Est. Impact | Effort | Cost |
|---|---|---|---|---|
| **P0** | **Load `/globe/` data via existing `data/shards/` + Web Worker (`worker.js`) instead of synchronous `<script src="/data/incidents.js">`** — stream initial summary shard (~179 KB `br`) first, hydrate full dataset asynchronously off-main-thread. | Cuts `/globe/` blocking JS by **~660 KB `br`** and eliminates 6.38 MB main-thread parse spike (major mobile LCP & INP win). | Medium | $0 |
| **P0** | **Self-host & compress Three.js Earth/Moon textures as WebP** (resize to 2048×1024 / 1024×512 WebP, ~120 KB total vs. 751 KB remote JPGs from `threejs.org`). | Eliminates cross-origin RTT (844 ms TTFB) and saves **~630 KB** on `/globe/`. | Low | $0 |
| **P1** | **Concatenate/minify the 6–9 `/assets/assets/*.css` files into 1 bundled stylesheet** in `scripts/build.mjs` and mark `backgrounds.js` `defer`. | Eliminates 8 render-blocking HTTP requests and ~1 RTT on mobile 4G across `/`, `/globe/`, `/year/*`, `/category/*`, `/wreck/*`. | Medium | $0 |
| **P1** | **Prune unused `_demo/`, `_lab/`, and `-2400.webp` files from `dist/assets/assets/`** (and exclude `docs/` from `dist/`). | Shrinks `dist/` by **~40 MB and ~1,500 files**, speeding up Cloudflare Pages deployments. | Low | $0 |
| **P1** | **Compress `/favicon.png` (385 KB → <15 KB)** or standardize all pages on `/assets/icons/mark-initial.svg` (194 B) + tiny 32×32/180×180 PNG. | Saves **~370 KB** on `/wrecks/`, `/explore/`, `/api/`. | Low | $0 |
| **P1** | **Fix `/wreck/[[slug]].js` SSR response issues** (out of scope for this PR): replace semicolon with comma in `Cache-Control: public, max-age=0, must-revalidate, s-maxage=86400`, add `Strict-Transport-Security` to `functions/_security-headers.js`, and fix `/assets/system.js` & `/assets/layout/layout.js` paths on wreck templates. | Restores Cloudflare edge caching (`s-maxage`), HSTS parity on SSR routes, and eliminates 404 script requests on 5,534+ wreck pages. | Low | $0 |
| **P2** | **Convert editorial JPEGs (`maritime-researcher.jpg`, `globe-closeup.jpg`, `shipwreck-archive.jpg`, 583 KB total) to WebP/AVIF** with `<picture>` and explicit `width`/`height`, and trim unused Google Font families (5 → 2–3 families). | Saves ~250–350 KB on `/` and reduces font-swap CLS risk. | Low | $0 |
| **P2** | **Extend `_headers` caching for `/assets/photos/*`** (`max-age=604800, stale-while-revalidate=86400`) once filenames are versioned or stable. | Improves repeat-visit cache hit rate from 4h default (`max-age=14400`). | Low | $0 |
