# Phase 2K Build & Deployment Verification Report (K13)

- **Role:** K13 — Build and Deployment Engineer
- **Scope:** Read-only verification of the `$0` build/deploy path (no `wrangler` execution, no deploy triggered, no build config modified)
- **Repository:** `/Users/eshtiaqahmad/ship wrech ` (`HEAD` = `a3d075c1` on `main`)
- **Verdict:** **DEPLOY-READY** (with non-blocking operational warnings noted below)

---

## 1. Cloudflare Pages Deployment Workflow Inspection (`.github/workflows/*`)

Four workflow files exist under `.github/workflows/`:

| Workflow | File | Triggers | Purpose |
|---|---|---|---|
| `Deploy to Cloudflare Pages` | [deploy.yml](file:///Users/eshtiaqahmad/ship%20wrech%20/.github/workflows/deploy.yml#L1-L63) | `push` to `main` (`L3-L6`) | Builds `dist/`, generates shards & sitemaps, checks `< 18000` files & `20930` shards, deploys via `cloudflare/wrangler-action@v3` |
| `Phase 2 security & data-quality tests` | [phase2-tests.yml](file:///Users/eshtiaqahmad/ship%20wrech%20/.github/workflows/phase2-tests.yml#L1-L162) | `push` to `phase2/**`, `workflow_dispatch`, `pull_request` (`L17-L22`) | Builds `dist/` + runs `pipeline_tests.py`, `verify_step1.py`, `quality_score.py`, `enrich_pilot.py --dry-run`, `render_harness.mjs --security` |
| `Auto-ingest new wrecks` | [auto-ingest-new-wrecks.yml](file:///Users/eshtiaqahmad/ship%20wrech%20/.github/workflows/auto-ingest-new-wrecks.yml#L1-L81) | Daily cron `15 5 * * *`, `workflow_dispatch` (`L6-L10`) | Discovers wrecks from Wikipedia/Wikidata and opens a review PR against `main` |
| `Ingest Wikidata shipwrecks` | [ingest-wikidata.yml](file:///Users/eshtiaqahmad/ship%20wrech%20/.github/workflows/ingest-wikidata.yml#L1-L65) | Weekly cron `0 6 * * 1`, `workflow_dispatch` (`L6-L10`) | Weekly Wikidata ingest opening a review PR against `main` |

### What `deploy.yml` Builds and Deploys
On `ubuntu-latest` (`deploy.yml:10`) with Node.js 20 (`deploy.yml:14-18`):
1. `npm ci` (`deploy.yml:21`)
2. `npm run build` (`deploy.yml:24`) — invokes `node scripts/build.mjs`
3. `python3 scripts/generate_shards.py` (`deploy.yml:27`) — builds `dist/data/shards/wrecks-0..27.json` + `index.json`
4. `python3 scripts/generate_sitemaps.py --dist-only` (`deploy.yml:30`) — builds `dist/sitemap*.xml` + `dist/robots.txt`
5. `Assert dist/ file count < 18000` (`deploy.yml:32-41`) — `find dist -type f | wc -l`
6. `Smoke check shards index exists` (`deploy.yml:43-56`) — asserts `dist/data/shards/index.json` has `total == 20930` and `len(slugs) == 20930`
7. `Deploy dist to Cloudflare Pages` (`deploy.yml:58-63`) — `cloudflare/wrangler-action@v3` running `pages deploy dist --project-name=wrechship` with `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` secrets.

---

## 2. Build Scripts & Configuration Verification

- **No Nuxt / Framework Config:** There is no `nuxt.config.*` and no `wrangler.toml` in the repository root. The site is a custom static + Cloudflare Pages Functions application. (`netlify.toml` and `vercel.json` exist as legacy/alternate host configs.)
- **`package.json` ([package.json](file:///Users/eshtiaqahmad/ship%20wrech%20/package.json#L1-L17)):**
  - `"type": "module"` (`L4`)
  - `"dependencies": {}` (`L11`) — **zero** runtime npm dependencies.
  - `"devDependencies"` (`L12-L16`): `esbuild` (`^0.23.0`), `glob` (`^11.0.0`), `terser` (`^5.34.0`).
  - `package-lock.json`: 55 lockfile entries, all open-source licenses (`BSD-2-Clause`, `BSD-3-Clause`, `BlueOak-1.0.0`, `ISC`, `MIT`).
  - `"build": "node scripts/build.mjs"` (`L7`) is the production build command. Note: `"dev"`, `"preview"`, and `"analyze"` (`L6, L8-L9`) reference `scripts/dev.mjs`, `scripts/preview.mjs`, and `scripts/analyze.mjs`, which do not exist on disk (non-blocking for CI deploy).
- **`scripts/build.mjs` ([scripts/build.mjs](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/build.mjs#L1-L353)):**
  - Uses only `esbuild`, `glob`, and Node.js built-ins (`fs`, `path`, `zlib`).
  - Cleans `dist/` (`L14-L21`), copies static directories (`assets`, `data`, `photos`, `globe/features`, `wreck`, and 18 page directories including `about`, `year`, `category`, `api`, `explore`, `wrecks`, `docs`, etc. at `L37-L80`), copies root HTML/JS/XML/header files (`L43-L68`), bundles 7 ESM JS entrypoints with `esbuild` (`L83-L202`), minifies CSS under `assets/assets/**/*.css` (`L204-L220`), injects `<link rel="modulepreload">` tags into `dist/index.html` (`L239-L253`), and generates `dist/sw.js` (`L256-L341`).
  - `compressDir` is a no-op (`L230-L233`), avoiding duplicate `.gz`/`.br` asset bloat in `dist/`.
- **Python Dependencies:** `requirements.txt` contains `PyPDF2>=3.0.0` (`requirements.txt:1`), which is **not** installed or used by `deploy.yml` or `phase2-tests.yml`. Both `scripts/generate_shards.py` and `scripts/generate_sitemaps.py` use Python 3 standard library + `node scripts/incidents_io.mjs load` only.

---

## 3. Sitemap & Shard Generation Logic Verification

### Shards ([scripts/generate_shards.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/generate_shards.py#L1-L426))
- Loads `data/incidents.js` via `node scripts/incidents_io.mjs load` (`L41-L51`): verified `20,930` records.
- Deduplicates and assigns canonical slugs in score order using `data/seo_aliases.json` (`L248-L343`), producing `20,930` unique slugs and `5` alias redirects (`L345-L347`).
- Computes up to 6 deterministic related links (`rel`) per wreck (`build_related`, `L172-L238`).
- Splits records into `CHUNK_SIZE = 750` (`L25`), producing `28` chunk files (`dist/data/shards/wrecks-0.json`..`wrecks-27.json`) and `dist/data/shards/index.json` (`L369-L418`).
- Verified in `dist/data/shards/`: `index.json` is `575,908` bytes (`total: 20930`, `chunks: 28`, `slugs: 20930`, `aliases: 5`); max chunk file size is `446,231` bytes (~`0.43 MB`, well below the 20 MB test threshold and 25 MiB Cloudflare limit).

### Sitemaps ([scripts/generate_sitemaps.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/generate_sitemaps.py#L1-L600))
- Uses `dist/data/shards/index.json` as the single source of truth when present (`collect_wrecks_from_index`, `L253-L294`, called at `L532-L535`).
- Splits wreck URLs at `CHUNK_SIZE = 45_000` (`L54`) under Google's 50,000 URL cap.
- Generates:
  - `dist/sitemap.xml` (`607` bytes, `<sitemapindex>` with `4` child sitemaps)
  - `dist/sitemap-wrecks.xml` (`3,851,416` bytes, `20,930` `<loc>` URLs)
  - `dist/sitemap-yearly.xml` (`21,827` bytes, `127` `<loc>` URLs)
  - `dist/sitemap-category.xml` (`1,174` bytes, `6` `<loc>` URLs)
  - `dist/sitemap-pages.xml` (`4,267` bytes, `24` `<loc>` URLs)
  - `dist/robots.txt` (`678` bytes, pointing `Sitemap:` directives to `https://wrechship.pages.dev`)
- Built-in `verify()` (`L395-L510`) asserts URL counts, zero duplicates, `https://wrechship.pages.dev` host prefix, exclusion of alias redirect slugs, XML well-formedness (`ET.parse`), index completeness, and `< 50 MB` file sizes.

### Read-Only Verification Harness Results (Executed Against Current `dist/`)
- `python3 tests/verify_step1.py`: **ALL CHECKS PASSED** (`7,678` files `< 18,000`; `20,930` slugs in `index.json`; `28` chunks max `0.43 MB < 20 MB`; `21,091` `<loc>` entries across sitemaps [`21,087` content URLs + `4` index refs]; `robots.txt` OK; 10-slug renderer + bogus 404 smoke tests PASS; 10-slug GeoJSON API + bogus 404 smoke tests PASS).
- `node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security`: `harness_ok: true`, `sec_error: null`, all `expectation_summary` assertions `true` (raw malformed slugs return `404` with no `URIError` leaks; quote-bearing records pass `data-attributes` JSON & `gtag` JS parsing; alias canonical & export formats `200`; CSP/security headers present).

---

## 4. `dist/` File Count vs. Cloudflare Pages Limit (`18,000`)

Command: `find dist -type f | wc -l` → **`7,678` files** (from the existing local `dist/` built `2026-12-23`):

| Directory / Group | File Count (`dist/`) | Tracked in Git |
|---|---:|---:|
| `dist/wreck/` | 5,534 | 5,534 |
| `dist/assets/` | 1,821 | 1,813 (+8 built JS bundles) |
| `dist/year/` | 127 | 127 |
| `dist/data/` | 79 | 42 (+29 shards + untracked local files) |
| `dist/docs/` | 57 | 70 (grown in Phase 2H–2K) |
| Root files (`dist/*`) | 21 | — |
| `dist/explore/` | 10 | 10 |
| `dist/globe/` | 7 | 6 (+`globe/index.html`) |
| `dist/category/` | 6 | 6 |
| Other page dirs (`about`, `api`, `attribution`, `compare`, `contact`, `contribute`, `cookies`, `embeds`, `library`, `near-me`, `newsletter`, `privacy`, `samples`, `wrecks`) | 16 | 16 |
| **Total** | **7,678** | — |

- **Comparison against CI gate (`18,000` files):** `7,678 / 18,000` = **42.66%** used (**10,322 files** of headroom).
- **Comparison against Cloudflare Pages limit (`20,000` files):** `7,678 / 20,000` = **38.39%** used (**12,322 files** of headroom).
- **Clean CI build projection from `HEAD` (`a3d075c1`):** ~`7,680–7,690` files (tracked `docs/` +13 files since Dec 23 build, offset by untracked `data/` files absent on clean checkout).
- **Per-file size headroom warning:** Cloudflare Pages caps individual assets at **25 MiB** (`26,214,400` bytes). Tracked file `data/quality/records.json` is **`22,818,066` bytes (`21.76 MiB`)** and is copied into `dist/data/quality/records.json` by `build.mjs:39`, leaving **~3.24 MiB** headroom. (Local `dist/data/quality/records.json.backup` at `23,933,396` bytes is excluded from git by `.gitignore:50` `data/quality/*.backup`, so clean CI checkouts will not copy it.)

---

## 5. `push` to `main` Trigger & Gate Confirmation

- **Confirmed:** A `push` to `main` triggers `.github/workflows/deploy.yml` (`deploy.yml:3-6`) and runs all 4 deployment gates before `wrangler-action@v3` deploys:
  1. `npm ci` + `npm run build` exit status (`deploy.yml:21-24`)
  2. `generate_shards.py` + `generate_sitemaps.py --dist-only` exit status + `verify()` (`deploy.yml:27-30`)
  3. `find dist -type f | wc -l` strictly `< 18000` (`deploy.yml:32-41`)
  4. `dist/data/shards/index.json` exists with `total == 20930` and `len(slugs) == 20930` (`deploy.yml:43-56`)
- **CI Gate Gaps / Observations (Non-Blocking for `deploy.yml`, Worth Tracking):**
  1. **`phase2-tests.yml` does not run on `push` to `main`:** [phase2-tests.yml](file:///Users/eshtiaqahmad/ship%20wrech%20/.github/workflows/phase2-tests.yml#L17-L22) triggers on `push: branches: ['phase2/**']`, `workflow_dispatch`, and `pull_request`, NOT `push: branches: [main]`. Direct pushes to `main` bypass `pipeline_tests.py`, `verify_step1.py`, `quality_score.py`, `enrich_pilot.py --dry-run`, and `render_harness.mjs --security`.
  2. **Hardcoded `20930` smoke-check count (`deploy.yml:51-52`):** If `auto-ingest-new-wrecks.yml` merges new wrecks into `data/incidents.js` via PR to `main`, `deploy.yml` will fail at `Smoke check shards index exists` until `20930` is updated or made dynamic.
  3. **Python setup implicit in `deploy.yml`:** `deploy.yml` invokes `python3` without `actions/setup-python@v5` (relies on `ubuntu-latest` system Python 3, which is fine for stdlib-only scripts).
  4. **No `concurrency` or `permissions` block in `deploy.yml`:** Unlike `phase2-tests.yml` and `auto-ingest-new-wrecks.yml`, `deploy.yml` lacks `permissions:` and `concurrency:`.
  5. **`docs/` copied publicly (`scripts/build.mjs:71`):** `docs/wreckship-improvement/...` audit reports are copied into `dist/docs/`.

---

## 6. Dependency Cost Audit (`$0` Check)

### Paid Dependencies in the Build / Deploy / Runtime Path: **NONE**

| Layer | Component / Dependency | License / Tier | Cost |
|---|---|---|---|
| **Build (Node)** | `esbuild` (`^0.23.0`), `glob` (`^11.0.0`), `terser` (`^5.34.0`) | MIT / ISC (`package.json:12-16`) | `$0` |
| **Build (Python)** | Python 3 stdlib (`generate_shards.py`, `generate_sitemaps.py`) | PSF | `$0` |
| **CI/CD** | GitHub Actions (`ubuntu-latest`, `actions/checkout@v4`, `setup-node@v4`, `cloudflare/wrangler-action@v3`) | Free tier (unlimited on public repos; 2,000 min/mo if private) | `$0` |
| **Hosting & Edge** | Cloudflare Pages + Pages Functions (`functions/wreck/[slug].js`, `functions/api/wreck/[slug].js`, `functions/health.js`) | Cloudflare Pages Free Plan (unlimited static reqs/bandwidth; 100k Functions reqs/day; 20k files; 25 MiB/file) | `$0` |
| **Client CDN / Fonts** | Three.js `r128` (`cdnjs.cloudflare.com`), `threejs.org` texture, Google Fonts (`Funnel Display`, `Funnel Sans`, `DM Mono`) | Open CDN / OFL | `$0` |
| **Analytics** | Google Tag Manager (`GTM-MBNTN2HP`) + GA4 (`G-9R3LR5SSL3`) via `analytics.js` (consent-gated) | Free tier | `$0` |
| **Offline LLM Tooling** | `scripts/llm/freellmapi.py`, `scripts/enrich_pilot.py` (`127.0.0.1:31415/v1`) | Not invoked by `deploy.yml`; `phase2-tests.yml` runs `--dry-run` only | `$0` |
| **Legacy / Unused** | `premium/index.html` (excluded by `build.mjs:71`), `requirements.txt` (`PyPDF2`, unused in CI), `netlify.toml`, `vercel.json` | Not part of Cloudflare deploy path | `$0` |

### Free-Tier Scale Thresholds to Monitor
- **Cloudflare Pages Functions:** Free tier allows `100,000` requests/day across Workers/Pages Functions; static `/wreck/<slug>/` (`5,534` pre-rendered pages) and `/data/shards/*.json` are served as static assets at zero Function invocation cost.
- **Cloudflare Pages File Size:** `data/quality/records.json` (`21.76 MiB`) approaches the `25 MiB` single-file cap.
