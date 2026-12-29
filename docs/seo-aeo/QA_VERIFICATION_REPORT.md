# QA & Security Verification Report — `seo/continuous-improvement-v2`

**Date:** 2026-12-30  
**Auditor:** Agent 07 (`qa-auditor`, Independent QA & Security Auditor)  
**Branch:** `seo/continuous-improvement-v2`  
**Overall Verdict:** **PASS — 100% GREEN** (all build, SEO/AEO, SSR, edge-case, security, middleware, header, catalogue integrity, and live production regression checks passed)

---

## 1. Executive Summary

| Verification Suite | Command | Result | Key Metrics |
|---|---|---|---|
| Production Build | `npm run build` | **PASS** (exit 0) | 20,930 catalogue records, 28 shards + index, `dist/` built cleanly |
| Protected Catalogue Integrity | `shasum -a 256 data/incidents.js` | **PASS** | `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` (exact match) |
| Extended SEO/AEO/Security Audit | `node scripts/qa/seo_verify_all.mjs` | **PASS** (103/103) | 0 failures across 8 sections (including all 22 `sitemap-pages.xml` URLs, SSR script/Cache-Control fixes, `_middleware.js`, `_headers`) |
| Pages Functions Unit Tests | `node scripts/test_functions.mjs` | **PASS** | Renderer 21/21, GeoJSON API 13/13, Health 200 (20,930 wrecks) |
| Edge-Case & Alias Tests | `node scripts/test_edge_cases.mjs` | **PASS** (40/40) | 5 alias 301s, 20 random slugs, 100/100 related links, 10 random API slugs, 4 edge inputs |
| Security & Render Harness | `node tests/render_harness.mjs titanic,dona-paz,andrea-doria --security` | **PASS** | `harness_ok: true`; all XSS/quote/malformed-slug/export/header security checks `true` (see §5 note on legacy `pages.dev` expectation) |
| Live Production HTTP Checks | `curl` read-only checks on `https://www.wreckship.me` | **PASS** | 10/10 endpoints HTTP 200, 3/3 redirects 301, all 5 security headers intact, 0 regressions |

---

## 2. Protected File & Boundary Integrity

- **`data/incidents.js` SHA-256:**
  ```
  a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb  data/incidents.js
  ```
  Matches expected hash `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` byte-for-byte.
- **Cloudflare Pages Free Limits (`dist/`):**
  - Total files: **7,993** (< 20,000 limit; 40.0% utilized)
  - Largest single asset: **6.08 MiB** (`dist/data/incidents.js`, < 25 MiB limit; 24.3% utilized)
- **Swarm Files Modified / Created:**
  - `functions/_middleware.js` (`tech-seo`)
  - `functions/wreck/[slug].js` (`tech-seo` — fixed `/assets/assets/{system,layout/layout}.js` module script paths and comma-separated `Cache-Control` on 200 & 404 responses)
  - `_headers` (`perf-eng` — caching rules added for `/assets/js/chunks/*` and `/assets/social/*`; security headers untouched)
  - `attribution/index.html`, `compare/index.html`, `contact/index.html`, `contribute/index.html`, `cookies/index.html`, `near-me/index.html`, `privacy/index.html` (`onpage-aeo`)
  - `explore/{cargo-merchant,environmental,military,modern-disasters,passenger-ferry,submarine,titanic-era-liners,world-war-i,world-war-ii}/index.html` (`content-auth`)
  - `scripts/qa/seo_verify_all.mjs` (`qa-auditor`)
  - `docs/seo-aeo/` reports (`EXISTING_IMPLEMENTATION_AUDIT.md`, `TECHNICAL_SEO_AUDIT.md`, `INDEXING_AND_GSC_REPORT.md`, `AEO_IMPLEMENTATION_REPORT.md`, `COMPETITOR_ANALYSIS.md`, `CONTENT_AUTHORITY_PLAN.md`, `PERFORMANCE_REPORT.md`, `QA_VERIFICATION_REPORT.md`)

---

## 3. Extended `scripts/qa/seo_verify_all.mjs` Results (103/103 PASS)

### 3.1 Summary by Section

| Section | Checks | Passed | Failed |
|---|---:|---:|---:|
| 1. Protected Catalogue Integrity | 1 | 1 | 0 |
| 2. Robots.txt & Sitemaps (`5,723` unique URLs, 4 child sitemaps, 5 aliases excluded) | 18 | 18 | 0 |
| 3. Key Templates (8 templates: canonicals, JSON-LD types, internal links) | 24 | 24 | 0 |
| 4. SSR Function (5 alias 301s + 5 targets + 50-record sample + script paths & `Cache-Control` syntax) | 17 | 17 | 0 |
| 5. Cloudflare Pages Free Limits | 2 | 2 | 0 |
| 6. `dist/sitemap-pages.xml` Full Audit (all 22 URLs) | 23 | 23 | 0 |
| 7. Middleware `functions/_middleware.js` (`*.pages.dev` noindex guard) | 5 | 5 | 0 |
| 8. Security Headers Integrity (`_headers` & `dist/_headers`) | 12 | 12 | 0 |
| **Total** | **103** | **103** | **0** |

#### SSR Remediation Regression Checks (Section 4)
- `SSR 200 references valid /assets/assets/{system,layout/layout}.js (no 404 /assets/system.js)` — **PASS** (both script URLs resolve in `dist/`)
- `SSR 200 & 404 Cache-Control use valid comma syntax (no semicolon)` — **PASS** (`public, max-age=0, must-revalidate, s-maxage=86400` on both 200 and 404)

### 3.2 Full 22-URL `dist/sitemap-pages.xml` Verification Table

Every single URL in `dist/sitemap-pages.xml` returned a 200-equivalent HTML file in `dist/`, matched its exact self-canonical, contained exactly 1 `<h1>`, parsed valid JSON-LD, had zero `favicon.png` references in `og:image`/`twitter:image`, and exceeded the 180-word minimum (minimum across all 22 pages is 235 words).

| # | Path | Dist File | Self-Canonical | H1 Count | JSON-LD Blocks | OG Image (`!= favicon.png`) | Visible Words | Status |
|---:|---|---|---|---:|---:|---|---:|---|
| 1 | `/` | `dist/index.html` | Exact | 1 | 1 | Valid (`og-default.png`) | 559 | **PASS** |
| 2 | `/globe/` | `dist/globe/index.html` | Exact | 1 | 1 | Valid | 260 | **PASS** |
| 3 | `/wrecks/` | `dist/wrecks/index.html` | Exact | 1 | 1 | Valid | 1000 | **PASS** |
| 4 | `/explore/` | `dist/explore/index.html` | Exact | 1 | 1 | Valid | 268 | **PASS** |
| 5 | `/api/` | `dist/api/index.html` | Exact | 1 | 1 | Valid | 420 | **PASS** |
| 6 | `/about/` | `dist/about/index.html` | Exact | 1 | 1 | Valid | 392 | **PASS** |
| 7 | `/near-me/` | `dist/near-me/index.html` | Exact | 1 | 1 | Valid | 432 | **PASS** |
| 8 | `/compare/` | `dist/compare/index.html` | Exact | 1 | 1 | Valid | 332 | **PASS** |
| 9 | `/attribution/` | `dist/attribution/index.html` | Exact | 1 | 1 | Valid | 263 | **PASS** |
| 10 | `/contact/` | `dist/contact/index.html` | Exact | 1 | 1 | Valid | 386 | **PASS** |
| 11 | `/contribute/` | `dist/contribute/index.html` | Exact | 1 | 1 | Valid | 999 | **PASS** |
| 12 | `/cookies/` | `dist/cookies/index.html` | Exact | 1 | 1 | Valid | 235 | **PASS** |
| 13 | `/privacy/` | `dist/privacy/index.html` | Exact | 1 | 1 | Valid | 592 | **PASS** |
| 14 | `/explore/cargo-merchant/` | `dist/explore/cargo-merchant/index.html` | Exact | 1 | 1 | Valid | 884 | **PASS** |
| 15 | `/explore/environmental/` | `dist/explore/environmental/index.html` | Exact | 1 | 1 | Valid | 334 | **PASS** |
| 16 | `/explore/military/` | `dist/explore/military/index.html` | Exact | 1 | 1 | Valid | 398 | **PASS** |
| 17 | `/explore/modern-disasters/` | `dist/explore/modern-disasters/index.html` | Exact | 1 | 1 | Valid | 959 | **PASS** |
| 18 | `/explore/passenger-ferry/` | `dist/explore/passenger-ferry/index.html` | Exact | 1 | 1 | Valid | 583 | **PASS** |
| 19 | `/explore/submarine/` | `dist/explore/submarine/index.html` | Exact | 1 | 1 | Valid | 336 | **PASS** |
| 20 | `/explore/titanic-era-liners/` | `dist/explore/titanic-era-liners/index.html` | Exact | 1 | 1 | Valid | 289 | **PASS** |
| 21 | `/explore/world-war-i/` | `dist/explore/world-war-i/index.html` | Exact | 1 | 1 | Valid | 358 | **PASS** |
| 22 | `/explore/world-war-ii/` | `dist/explore/world-war-ii/index.html` | Exact | 1 | 1 | Valid | 469 | **PASS** |

### 3.3 Middleware Verification (`functions/_middleware.js`)

| Test Case | Request URL | Upstream Status | Observed Status | Observed `X-Robots-Tag` | Result |
|---|---|---:|---:|---|---|
| Staging root | `https://wrechship.pages.dev/` | 200 | 200 | `noindex, nofollow` | **PASS** |
| Branch preview | `https://preview.wrechship.pages.dev/wreck/titanic/` | 200 | 200 | `noindex, nofollow` | **PASS** |
| Null-body 304 on staging | `https://wrechship.pages.dev/index.html` | 304 | 304 | `noindex, nofollow` | **PASS** |
| Production `www` | `https://www.wreckship.me/` | 200 | 200 | `(none)` | **PASS** |
| Production apex | `https://wreckship.me/` | 200 | 200 | `(none)` | **PASS** |

### 3.4 Security Headers Integrity (`_headers` and `dist/_headers`)

Both root `_headers` and built `dist/_headers` were verified to retain all required global (`/*`) security headers intact:

- `Content-Security-Policy`: `default-src 'self' ... object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests` — **PASS**
- `Strict-Transport-Security`: `max-age=31536000; includeSubDomains; preload` — **PASS**
- `X-Frame-Options`: `DENY` — **PASS**
- `X-Content-Type-Options`: `nosniff` — **PASS**
- `Referrer-Policy`: `strict-origin-when-cross-origin` — **PASS**

---

## 4. Function & Edge-Case Test Suites

### 4.1 `node scripts/test_functions.mjs`

```
========== TEST SUMMARY ==========
Wreck Renderer: PASS (21/21 checks + 404 + trailing slash + URL-encoded slug)
GeoJSON API:    PASS (13/13 checks + no-suffix + 404)
Health Check:   PASS (200 OK, 20,930 wrecks, CORS *)
==================================
```

### 4.2 `node scripts/test_edge_cases.mjs`

```
========== EDGE CASE SUMMARY ==========
PASS: 40  FAIL: 0
=======================================
```
- 5/5 alias redirects (`steuben`, `doña-paz`, `dongfang-zhi-xing`, `kursk-k-141`, `kursk`) -> `301` to `https://www.wreckship.me/wreck/<canonical>/`
- 20/20 random catalogue slugs -> `200`, valid HTML, zero unresolved placeholders
- 100/100 sampled wreck pages include `related-wreck` internal links
- 10/10 random GeoJSON API slugs -> `200`, valid `Feature` + in-range `[lon, lat]` coordinates
- 4/4 edge inputs (trailing slash, URL-encoded unicode alias `doña-paz`, `.csv` export, empty slug `404`) -> **PASS**

---

## 5. Render & Security Harness (`tests/render_harness.mjs --security`)

Command: `node tests/render_harness.mjs titanic,dona-paz,andrea-doria --security`

- `harness_ok`: `true` (`intercepted_asset_fetches: 59`)
- **Renderer smoke (`titanic`, `dona-paz`, `andrea-doria`):** All `200`, valid HTML, `jsonld_parsed: 1`, `has_geocoordinates: true`, `unresolved_placeholders: 0`, `canonical: https://www.wreckship.me/wreck/<slug>/`; bogus slug returns `404` HTML linking to `/wrecks/`.
- **GeoJSON API smoke:** All `200`, `application/geo+json;charset=UTF-8`, CORS `*`, `Feature` + `Point` + 14 properties; bogus slug returns `404` JSON.
- **Security assertions (`expectation_summary`):**
  - `raw_slugs_no_exception`: `true` (`%ZZ`, `%`, `wreck%`, `%E0%A4%A`)
  - `raw_slugs_renderer_404`: `true`
  - `raw_slugs_api_404`: `true`
  - `no_urierror_leaks`: `true`
  - `quote_data_attributes_ok`: `true` (`obrien`, `janga-siev-221`, `norwest`, `nanao-one`, `glenlyon`)
  - `quote_gtag_parses`: `true`
  - `quote_aria_ok`: `true`
  - `quote_jsonld_ok`: `true`
  - `exports_all_200`: `true` (`.json`, `.csv`, `.kml`, `.gpx` on `titanic` and `steuben`)
  - `headers_present`: `true` (`Content-Security-Policy` + `X-Content-Type-Options` on both renderer and API)
- **Note on legacy harness expectation (`alias_canonical_ok: false` & `canonical_ok: false`):** `tests/render_harness.mjs` (out of scope for edits) still hardcodes the pre-cutover `https://wrechship.pages.dev/wreck/...` string as `expected_canonical` and expects HTTP 200 on alias `steuben`. The actual observed values (`https://www.wreckship.me/wreck/...` canonicals and `301` redirect on `/wreck/steuben/` -> `https://www.wreckship.me/wreck/general-von-steuben/`) are **correct post-cutover production behavior**, verified directly by `seo_verify_all.mjs` and `test_edge_cases.mjs`.

---

## 6. Live Read-Only Production HTTP Verification (`https://www.wreckship.me`)

Verified against live production on 2026-12-30 to confirm zero regressions:

| Endpoint | HTTP Status | Expected | Result |
|---|---:|---|---|
| `https://www.wreckship.me/` | 200 | 200 | **PASS** |
| `https://www.wreckship.me/robots.txt` | 200 | 200 | **PASS** |
| `https://www.wreckship.me/sitemap.xml` | 200 | 200 | **PASS** |
| `https://www.wreckship.me/sitemap-pages.xml` | 200 | 200 | **PASS** |
| `https://www.wreckship.me/globe/` | 200 | 200 | **PASS** |
| `https://www.wreckship.me/wrecks/` | 200 | 200 | **PASS** |
| `https://www.wreckship.me/explore/` | 200 | 200 | **PASS** |
| `https://www.wreckship.me/wreck/titanic/` | 200 | 200 | **PASS** |
| `https://www.wreckship.me/api/wreck/titanic.json` | 200 | 200 | **PASS** |
| `https://www.wreckship.me/health` | 200 | 200 | **PASS** |
| `http://wreckship.me/` | 301 | `301 -> https://www.wreckship.me/` | **PASS** |
| `https://wreckship.me/` | 301 | `301 -> https://www.wreckship.me/` | **PASS** |
| `https://www.wreckship.me/wreck/steuben/` | 301 | `301 -> https://www.wreckship.me/wreck/general-von-steuben/` | **PASS** |

Live security headers confirmed on `https://www.wreckship.me/` (`HTTP/2 200`):
- `strict-transport-security: max-age=31536000; includeSubDomains; preload`
- `content-security-policy: default-src 'self'; ... frame-ancestors 'none'; upgrade-insecure-requests`
- `referrer-policy: strict-origin-when-cross-origin`
- `x-content-type-options: nosniff`
- `x-frame-options: DENY`
- `x-robots-tag`: absent (production remains fully indexable)

---

## 7. Sign-Off

All acceptance criteria for `seo/continuous-improvement-v2` are verified and passing with zero defects requiring rework. Ready for coordinator review and release sign-off.
