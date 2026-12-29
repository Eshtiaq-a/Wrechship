# Agent 1 & Agent 2 — Domain Architecture & Google Indexing Audit

**Date:** 2026-12-30

## 1. Domain Architecture Findings (Agent 1)

1. **Split Hosting Providers:**
   - `www.wreckship.me` and `wreckship.me` currently resolve to **Vercel** (`server: Vercel`).
   - `wrechship.pages.dev` resolves to **Cloudflare Pages** (`server: cloudflare`).
   - Vercel serves only static files from `dist/` and ignores `functions/` (Cloudflare Pages Functions) and `_headers`/`_redirects`.
   - Cloudflare Pages executes `functions/wreck/[slug].js`, `functions/api/wreck/[slug].js`, and `functions/health.js`, and enforces `_headers` + `_redirects`.
2. **Canonical Host Inconsistency:**
   - `functions/wreck/[slug].js` (`siteBaseUrl`) uses `new URL(request.url).origin` with fallback `'https://wrechship.pages.dev'`. This causes every SSR wreck page on `wrechship.pages.dev` to emit `<link rel="canonical" href="https://wrechship.pages.dev/wreck/...">` and `<meta property="og:url">` pointing at the staging domain.
   - `functions/api/wreck/[slug].js` has the same `siteBaseUrl` fallback to `wrechship.pages.dev`.
   - **Fix:** Pin `CANONICAL_BASE = 'https://www.wreckship.me'` in both Cloudflare Pages Functions so canonical URLs, `og:url`, JSON-LD `url`, and `image` ALWAYS use `https://www.wreckship.me`, regardless of whether the request hits `www.wreckship.me` or a Cloudflare preview/pages.dev URL.
3. **Alias Redirects & Cloudflare Pages Routing:**
   - Cloudflare Pages `_redirects` rules do **NOT** execute for paths handled by a matching Pages Function (`functions/wreck/[slug].js`).
   - Currently `functions/wreck/[slug].js` resolves `index.aliases[slug]` internally and returns **HTTP 200** (soft duplicate).
   - **Fix:**
     - In `functions/wreck/[slug].js`, when `index.aliases[slug]` matches (or when a normalized slug differs from the canonical slug), return **`Response.redirect(\`${CANONICAL_BASE}/wreck/${canonicalSlug}/\`, 301)`** (preserving security headers).
     - Add a root `_redirects` file (copied into `dist/` by `scripts/build.mjs`) for static legacy routes (`/about.html` → `/about/ 301`, `/contact.html` → `/contact/ 301`, `/privacy.html` → `/privacy/ 301`, `/cookies.html` → `/cookies/ 301`, `/attribution.html` → `/attribution/ 301`) and `wrechship.pages.dev` / apex safety rules.
     - Also keep `vercel.json` redirects for the 4 verified alias groups + legacy `.html` routes so even before DNS cutover to Cloudflare Pages, Vercel returns proper 301s!
4. **Owner-Gated DNS Cutover (Not Executed by Agent):**
   - Pointing `www.wreckship.me` and `wreckship.me` DNS from Vercel to Cloudflare Pages requires explicit owner action in DNS / Cloudflare dashboard (preserving MX/email records).

## 2. Google Indexing & Sitemap Audit (Agent 2)

1. **Why Only 5 Pages Are Indexed:**
   - 0 sitemaps submitted in GSC.
   - `robots.txt` points crawlers to `https://wrechship.pages.dev/sitemap.xml` (wrong domain).
   - `sitemap.xml` child references point to `wrechship.pages.dev`.
   - `scripts/build.mjs` failed to copy `sitemap-pages.xml` and `sitemap-wrecks.xml` into `dist/`, causing **404** on `www.wreckship.me`.
2. **Sitemap Inventory vs. Deployed Reality:**
   - `scripts/generate_sitemaps.py` previously dumped all 20,930 shard slugs into `sitemap-wrecks.xml` regardless of deployment mode.
   - **Critical distinction:**
     - On **Cloudflare Pages** (with `functions/wreck/[slug].js`), all 20,930 slugs return 200 via SSR. However, per WS11 ("Do not generate all remaining wreck pages as an immediate SEO operation. First fix domain, sitemap, canonical and internal-linking foundations"), submitting 20,930 URLs at once when only 5 pages are indexed risks massive "Discovered – currently not indexed" crawl-budget dilution.
     - On **static/current deployed inventory**, only the **5,534** static `wreck/` directories exist on `www.wreckship.me` right now (excluding alias stubs).
   - **Fix:** Add `--scope deployed-static` (default for Phase 1 safe indexing: only verified deployed, indexable, non-alias static wreck pages + hubs + static pages) AND `--scope full-catalogue` (for controlled WS9 expansion after Cloudflare cutover and indexation verification). Never include alias slugs or 404 URLs.
3. **`lastmod` Hygiene:**
   - Currently `generate_sitemaps.py` stamps every URL with `date.today().isoformat()`.
   - **Fix:** Derive `lastmod` from actual file modification dates or omit `lastmod` when no real content change date is known (per Google Search Central guidance).
4. **`robots.txt` Contradictions:**
   - Currently has `Disallow: /api/` while `/api/` is a public HTML documentation page listed in `sitemap-pages.xml`.
   - Currently has `Crawl-delay: 1` (ignored by Google, slows Bing).
   - **Fix:** Allow `/api/` (docs page), disallow only `/api/wreck/` (raw JSON/CSV/KML/GPX endpoints) if desired or allow with clean headers, disallow `/admin/`, `/data/incoming/`, `/data/quality/`. Remove `Crawl-delay: 1`. Re-point `Sitemap:` exclusively to `https://www.wreckship.me/sitemap.xml`.
   - Explicitly allow major search and AI-search crawlers (`Googlebot`, `Bingbot`, `OAI-SearchBot`, `PerplexityBot`, `ClaudeBot`, `GPTBot`) with documented rationale.
