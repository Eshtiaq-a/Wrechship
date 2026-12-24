# Phase 2J — Security, Catalogue Integrity & Deployment Audit

**Auditor:** J8/J9/J10 (Security, Catalogue Integrity & Deployment)
**Branch verified:** `phase2/security-and-ai-readiness`
**Mode:** Read-only (no files modified, no deploys, no writes)
**Date:** 2026-12-24

---

## 1. Catalogue Integrity

### 1.1 Authoritative hash

```text
shasum -a 256 data/incidents.js
a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb  data/incidents.js
```

| Check | Expected | Observed | Result |
|---|---|---|---|
| SHA-256 of `data/incidents.js` | `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` | `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` | **MATCH** |

### 1.2 Commit history of `data/incidents.js`

```
e1cd6760 Data quality: remove 4 duplicate records (20,930 unique wrecks, 100% valid coords)
b12e35a5 Week 1: Complete shipwreck data pipeline from Wikidata
a9d47e5a Add automatic pipeline for newly documented shipwrecks
06ff1655 Add automated incident ingest pipeline and scrub bad coordinates
c79d3736 Extract curated INCIDENTS catalogue into data/incidents.js
```

The most recent commit to touch the catalogue is `e1cd6760`, which removed 4 duplicate
records. The catalogue is stable since then — no uncommitted changes to `incidents.js`.

### 1.3 Working-tree state of `data/`

Four files are modified (uncommitted), all confined to the pilot enrichment area:

```
 M data/enrichments/pilot/REVIEW_SHEET.md
 M data/enrichments/pilot/pilot_execution.log
 M data/enrichments/pilot/pilot_results.json
 M data/enrichments/pilot/pilot_summary.json
```

`data/incidents.js` itself is **clean** — the catalogue hash is not at risk from
working-tree drift.

---

## 2. Secrets Exposure

| Check | Result |
|---|---|
| `git ls-files .env` | Empty — **`.env` is NOT tracked** |
| `git check-ignore -v .env` | `.gitignore:2:.env` — **ignored** |
| `.gitignore` rules | `.env`, `.env.*` (with `!.env.example`), `*.pem`, `*.key`, `credentials*.json`, `service-account*.json` |
| `git grep -iE "AKIA…\|ghp_…\|sk-…\|xoxb-\|BEGIN PRIVATE KEY" -- .` | **No matches** — no tracked file contains a secret pattern |
| `git log --all -S "sk-" -- .` | Only commit-message matches (e.g. "security hardening"); no tracked content introduced secrets |

**Finding:** No secrets found in tracked files. `.env` is correctly git-ignored.
The `.env` contents were deliberately **not** reproduced in this report.

---

## 3. Security Protection Inventory

### 3.1 Output escaping — `functions/wreck/[slug].js`

- `escHtml` definition: **line 32** (`const escHtml = (s) => String(s ?? '') …`)
- `escAttr` alias: **line 36**; `escJsonAttr` wrapper: **line 43** (11 call sites)
- `escHtml` **call sites: 22** (lines 267, 274, 309, 310, 328, 538, 539, 576, 608, 760, 761, 780, 784, 792, 796, 800, 805, plus internal uses)
- Every user/data-derived value rendered into the dynamic wreck page goes through `escHtml`/`escAttr`.

### 3.2 CSP

- **`functions/_security-headers.js`** — `export const CSP` (defined at top, applied via `securityHeaders()` at **line 18**):
  `default-src 'self'; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com …; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests`
- **Root `/_headers`** — CSP header is **byte-identical** to the helper's CSP (confirmed by inspection).
- **Static pages** — CSP also embedded as `<meta http-equiv="Content-Security-Policy">` in `scripts/generate_wreck_pages.py` at **lines 543, 808, 1050** (with a per-page variant).
- `health.js` applies `securityHeaders()` to its response.

### 3.3 `X-Content-Type-Options: nosniff`

- `functions/_security-headers.js` **line 19** (`securityHeaders()` includes `'x-content-type-options': 'nosniff'`)
- Root `/_headers` — `X-Content-Type-Options: nosniff`
- Static pages — `<meta http-equiv="X-Content-Type-Options" content="nosniff">` (e.g. `generate_wreck_pages.py` line 544)
- Additional hardening present: `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Strict-Transport-Security`, `Permissions-Policy`, `X-XSS-Protection: 1; mode=block`.

---

## 4. Deployment Workflow Analysis

### 4.1 Workflows present

```
.github/workflows/deploy.yml
.github/workflows/auto-ingest-new-wrecks.yml
.github/workflows/ingest-wikidata.yml
.github/workflows/phase2-tests.yml
```

### 4.2 `deploy.yml` — Deploy to Cloudflare Pages

- **Trigger:** `push` on **`main`** → pushing main **would auto-deploy**.
- Steps: `actions/checkout` → Node 20 setup (`npm ci`) → `npm run build` → `python3 scripts/generate_shards.py` → `python3 scripts/generate_sitemaps.py --dist-only` → **file-count gate** → **shard smoke check** → `wrangler-action@v3 pages deploy dist --project-name=wrechship`.

### 4.3 Build config (`package.json`)

```
"build": "node scripts/build.mjs"
```
Dependencies: `esbuild`, `glob`, `terser` (dev only). No runtime dependencies — free-tier friendly.

### 4.4 Cloudflare config

- **No `wrangler.toml` / `wrangler.json`** — deployment is driven entirely by the GitHub Action (`wrangler-action` with `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID` secrets).
- `dist/` is **not tracked** in git (`git ls-files dist/` = 0) and is git-ignored; it is generated fresh in CI.
- **Free-tier only:** static site + Pages Functions (health, wreck detail, api) on Cloudflare Pages; no paid services, no paid Workers config, no external paid APIs referenced.

### 4.5 Gates & safety threshold

- **File-count gate:** `assert dist/ file count < 18000` (configured limit **18000**).
- **Shard smoke check:** asserts `dist/data/shards/index.json` has `total == 20930` and `slugs == 20930`.
- Build must succeed; sitemap/robots generation runs before the gate.

### 4.6 Current state

```text
find dist -type f | wc -l   →   7678   (44% of the 18000 limit)
```

Current `dist/` is well under the threshold, so the gate would pass today.

---

## 5. Verdict

| Domain | Status |
|---|---|
| Catalogue hash | **MATCH** |
| Secrets exposed | **None** |
| `escHtml` escaping | **Present** (22 call sites) |
| CSP + nosniff | **Present** (helper + `_headers` + static meta) |
| Deploy trigger | Pushing `main` triggers auto-deploy |
| Gates | File-count < 18000 + shard smoke check |
| Free-tier only | **Yes** |

### GO / NO-GO

> ## ✅ GO
>
> Pushing `main` is safe from a security, catalogue-integrity, and deployment-gate
> standpoint. The catalogue hash matches, no secrets are tracked, output is escaped,
> CSP/nosniff are enforced in all three layers, and the auto-deploy has a hard
> file-count gate (limit 18000, current 7678) plus a shard integrity smoke check.
>
> **Note (non-blocking):** the 4 modified pilot-enrichment files under
> `data/enrichments/pilot/` are uncommitted working-tree changes. They do not affect
> the catalogue hash, but confirm they are intended before committing alongside main.
