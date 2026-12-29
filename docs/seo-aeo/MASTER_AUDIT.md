# Wreckship SEO, AEO & Google Indexing — Master Audit

**Date:** 2026-12-30  
**Branch:** `seo/aeo-indexing-foundation` (branched from `62b9fde3` / `origin/main`)  
**Protected Catalogue SHA-256 (`data/incidents.js`):** `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` (20,930 records — READ-ONLY)  
**Scope:** Independent verification of the 2026-12-29 GSC analysis and implementation spec against the live deployed hosts (`www.wreckship.me`, `wreckship.me`, `wrechship.pages.dev`) and the current repository.

---

## 1. Executive Verdict

Wreckship's organic growth bottleneck is **100% technical distribution and crawl architecture**, not lack of content. Google Search Console (`www.wreckship.me`) shows only **5 indexed pages** (`/`, `/about/`, `/contact/`, `/cookies`, `/privacy/`), **0 submitted sitemaps**, **588 web impressions / 17 clicks (2.9% CTR)**, and **57 Generative AI impressions / 9 clicks (15.79% CTR — 5.4× web CTR)**.

Independent live verification on 2026-12-30 confirmed **and refined** the Dec 29 findings:

| Finding | Dec 29 Report | Verified Live State (2026-12-30) | Severity |
|---|---|---|---|
| Production host split | `www.wreckship.me` old static vs `wrechship.pages.dev` new SSR | **CONFIRMED & CLARIFIED:** `www.wreckship.me` is served by **`server: Vercel`** (static `dist/` only, no Cloudflare Functions); `wrechship.pages.dev` is served by **`server: cloudflare`** (Cloudflare Pages + SSR Functions). | **CRITICAL** |
| Broken child sitemaps on production | Sitemap URLs point to `wrechship.pages.dev` | **WORSE THAN REPORTED:** `scripts/build.mjs` omits `sitemap-pages.xml` and `sitemap-wrecks.xml` from `rootFiles`, so both return **HTTP 404** on `www.wreckship.me`! Meanwhile `sitemap.xml` and `robots.txt` still point at `wrechship.pages.dev`. | **CRITICAL** |
| Staging canonical leak | `wrechship.pages.dev` self-canonicals | **CONFIRMED:** `functions/wreck/[slug].js` sets `canonical` to `new URL(request.url).origin` (fallback `https://wrechship.pages.dev`) and hardcodes `wrechship.pages.dev/wreck/${slug}/` in visible HTML. | **CRITICAL** |
| Alias soft duplicates | 3–4 alias groups return 200 | **CONFIRMED:** `functions/wreck/[slug].js` resolves `index.aliases[slug]` with **HTTP 200** instead of **301**. On Vercel (`www.wreckship.me`), static `/wreck/kursk/`, `/wreck/steuben/`, `/wreck/dongfang-zhi-xing/` return **200** with self-canonicals. No `_redirects` file exists for Cloudflare Pages. | **HIGH** |
| Missing JSON-LD on key templates | `/`, `/about/`, `/api/`, `/year/*`, `/category/*` have 0 JSON-LD | **CONFIRMED:** Live crawl verified `ld+json=0` on `/`, `/about/`, `/api/`, `/year/1912/`, `/category/ferry/`. Wreck pages lack `BreadcrumbList`. | **HIGH** |
| Synthetic/broken content in SSR renderer | Not flagged in Dec 29 report | **NEW FINDING:** `functions/wreck/[slug].js` emits fabricated "Latest news & updates" (`href="#"`) and bogus Wikidata links (`Special:EntityData/<sha256-8hex>`, 100% 404). Also emits `"startDate": "Unknown-01-01"` when year is missing. | **HIGH** |
| Broken internal links in browse hubs | Not flagged in Dec 29 report | **NEW FINDING:** `generate_browse_pages.py` emits dead nav anchors (`#product`, `#proof`), 404 footer links (`/year/`, `/category/`, `/sources/`, `/blog/`, `/careers/`, `/terms/`), wrong GitHub org (`github.com/wreckship`), and un-prefixed wreck slugs. | **HIGH** |
| Outdated `/api/` docs & inconsistent counts | `/api/` blocked by `robots.txt` + thin (231w) | **CONFIRMED + NEW:** `/api/index.html` documents nonexistent endpoints (`/api/wrecks`, `/api/search`, `/api/stats`) instead of the actual `GET /api/wreck/{slug}.json|.csv|.kml|.gpx` and `GET /health`. Homepage cites `22,950` in hero and `5,566` in proof vs actual `20,930` records. | **MEDIUM** |
| `🐴` emoji prefix in titles | Flagged in Dec 29 report | **DRIFT RESOLVED:** Live HTML on both `www.wreckship.me` and `wrechship.pages.dev` has **no `🐴` emoji** in `<title>`. | **INFO** |
| Cloudflare 25 MiB asset risk | Not flagged in Dec 29 report | **NEW FINDING:** `dist/data/quality/records.json` is **22 MiB** (only 3 MiB below Cloudflare Pages' 25 MiB hard per-file limit) and is not needed at runtime in `dist/`. Total `dist/` file count is 7,725 (under 20,000 limit). | **MEDIUM** |

---

## 2. Specialist Workstream Ownership

| Workstream | Owner Agent | Scope & Primary Files |
|---|---|---|
| WS1 & WS3 | Agent 1 — Technical SEO & Domain Architecture | `functions/wreck/[slug].js`, `functions/api/wreck/[slug].js`, `_redirects`, `scripts/build.mjs`, `vercel.json` |
| WS2 | Agent 2 — Google Indexing & Sitemaps | `scripts/generate_sitemaps.py`, `robots.txt`, `sitemap*.xml` |
| WS4 & WS6 | Agent 3 — On-Page SEO | `index.html`, `functions/wreck/[slug].js`, `wrecks/index.html`, `explore/index.html`, `globe/index.html` |
| WS4, WS5, WS8 | Agent 4 — AEO & Structured Data | JSON-LD across `index.html`, `about/index.html`, `api/index.html`, `explore/index.html`, `wrecks/index.html`, `generate_browse_pages.py`, `functions/wreck/[slug].js` |
| WS5, WS7, WS9 | Agent 5 — Content Architecture & Internal Linking | `generate_browse_pages.py`, `year/*`, `category/*`, `about/index.html`, `api/index.html`, `explore/index.html`, `wrecks/index.html` |
| WS10, WS11, QA | Agent 6 — Performance, Cloudflare & QA | `scripts/build.mjs`, `scripts/qa/seo_verify_all.mjs`, `scripts/test_functions.mjs`, `_headers`, dist budget verification |

---

## 3. Protected Files & Isolation Guarantee

The following are strictly **untouched** throughout this operation (owned by Claude Code's enrichment pipeline or owner-only infrastructure):
- `data/incidents.js` (SHA-256 verified before and after)
- `scripts/enrich_pilot.py`, `scripts/enrich_research.py`, `scripts/quality_gate.py`, `scripts/llm/*`, `scripts/research/*`
- `data/enrichments/*`
- `.claude/*`
- Pre-existing working-tree modifications (`package.json`, `package-lock.json`, `skills-lock.json`, `.agents/`)
- Production DNS / Cloudflare account settings / Vercel project settings (owner action required for DNS cutover)
