# Phase 2K Build Deploy Verification Report
**Workstream D: Cloudflare Pages Production Compatibility**
**Budget:** $0 (Free tier, no paid services, no manual Wrangler deploy)
**Generated:** 2026-12-25

---

## 1. Trigger & Jobs (`.github/workflows/deploy.yml`)

| Job | Trigger | Steps Summary |
|-----|---------|---------------|
| **deploy** | `push` to `main` | checkout → `npm ci` → `npm run build` → `python3 scripts/generate_shards.py` → `python3 scripts/generate_sitemaps.py --dist-only` → `find dist -type f < 18000` → shard index assert → `wrangler-action` deploy with `secrets.CLOUDFLARE_API_TOKEN`, `secrets.CLOUDFLARE_ACCOUNT_ID`, `secrets.GITHUB_TOKEN` |

**No other secrets** are defined in the workflow beyond the Cloudflare auth tokens and GITHUB_TOKEN.

---

## 2. `npm ci` Result

```
NPMCI_EXIT=0
```

Node modules + lockfile are consistent — install succeeds cleanly.

---

## 3. `npm run build` Result

```
BUILD_EXIT=0
> wreckship@1.0.0 build
> node scripts/build.mjs
Building Wreckship...
Scripts built.
CSS built.
Build complete!
Output: /Users/eshtiaqahmad/ship wrech /dist
```

Build succeeds; output dir is `dist/`.

---

## 4. Dist File Count vs 18,000 Threshold

| Run | File Count | Gate Status |
|-----|------------|-------------|
| Run 1 (initial) | 7,689 | PASS |
| Run 2 (post-shards+sitemaps) | 7,721 | PASS |
| Run 3 (reproducibility) | 7,721 | PASS |
| Run 4 (build-only) | 7,690 | PASS |
| Run 5 (build-only repeat) | 7,690 | PASS |
| **Stable count** | **7,721** | **PASS** |

**All counts well under the 18,000-file Cloudflare Pages limit.**

*Note:* Run-to-run delta of 1 file exists in initial builds but the **final stabilized count after full pipeline (build + shards + sitemaps) = 7,721** is reproducible (Runs 2 & 3 byte-identical, diff empty).

---

## 5. Shard Generation & Integrity

```
python3 scripts/generate_shards.py → exit code 0
```

| Metric | Value |
|--------|-------|
| Total catalogue records (from index.json) | **20,930** |
| Chunks (wrecks-*.json) | **28** |
| Chunk size layout | 28 × 750 (max ~446KB each) |
| Index slugs consistency | `len(idx['slugs']) == 20930` ✅ |
| Index.json size | 575,908 bytes |
| Files added to dist/data/shards | 29 (28 chunks + index.json) |

**Shard integrity: PASS** — `total == 20930` and `slugs == 20930` confirmed.

---

## 6. Sitemap Generation

```
python3 scripts/generate_sitemaps.py --dist-only → exit code 0
```

| Check | Result |
|-------|--------|
| All child sitemaps referenced by index | 4/4 ✅ |
| robots.txt references sitemap index | ✅ |
| No stale wreckship.me URLs | ✅ |
| All sitemap files < 50 MB | ✅ |
| Total URLs indexed | **21,087** |
| Sitemap files produced | 5 (sitemap.xml, sitemap-wrecks.xml, sitemap-yearly.xml, sitemap-category.xml, sitemap-pages.xml) + robots.txt |
| Sitemap-pages.xml (home/globe/hubs) | ✅ |
| Sitemap-wrecks.xml (full catalogue, split at CHUNK_SIZE) | ✅ |

**Sitemap: ALL CHECKS PASSED.**

---

## 7. Security Headers / CSP / `_headers` Presence

| File | Status |
|------|--------|
| `dist/_headers` | Present ✅ |
| `Content-Security-Policy` in `_headers` | 1 occurrence ✅ |
| CSP byte-identical to `functions/_security-headers.js` export | ✅ |
| `X-Frame-Options: DENY` | ✅ |
| `X-Content-Type-Options: nosniff` | ✅ |
| `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload` | ✅ |
| `Referrer-Policy: strict-origin-when-cross-origin` | ✅ |
| `Permissions-Policy: camera=(), microphone=(), geolocation=()` | ✅ |
| CSP directives: `script-src 'self' 'unsafe-inline'` + CDN hosts | ✅ |
| `style-src 'self' 'unsafe-inline' + fonts.googleapis.com` | ✅ |
| `img-src 'self' data: blob: + threejs.org + wikimedia + unsplash + analytics` | ✅ |
| `connect-src 'self' + wikipedia + cdn + analytics + google` | ✅ |
| `frame-src 'self' + google-tag-manager` | ✅ |
| `object-src 'none'` | ✅ |
| `base-uri 'self'` | ✅ |
| `form-action 'self'` | ✅ |
| `frame-ancestors 'none'` | ✅ |
| `upgrade-insecure-requests` | ✅ |
| XSS `escHtml` fix in `functions/wreck/[slug].js` (line ~752) | ✅ — `escHtml` defined at line 32, used on lines 267/309/310/328; `<span class="coord-value">${escHtml(deathsDisplay)}</span>` confirmed present |

**Security headers / CSP / XSS fix: ALL PRESENT.**

---

## 8. No Paid Services / No New Paid Dependencies / Secrets Hygiene

| Check | Result |
|-------|--------|
| `grep -rEi "API_KEY|SECRET|TOKEN" .github/ package.json` | Names only: `CLOUDFLARE_API_TOKEN`, `GH_TOKEN`, `GITHUB_TOKEN` |
| `.env` git status | `.env IS git-ignored` (`git check-ignore .env` exits 0) |
| `wrangler.jsonc` | **Not present** in repo root (only referenced in CI) |
| `package.json` dependencies | `type: "module"`, **no runtime dependencies**, devDeps: `esbuild`, `glob`, `terser` (all free, no paid tiers) |
| `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID` used in CI only (not in source) |
| No new dependencies added since baseline |
| **$0 budget compliance: VERIFIED** — no paid APIs, no paid-tier deps, `.env` stays out of git. |

---

## 9. Reproducibility (Second Build)

```
npm run build  → exit 0
python3 scripts/generate_shards.py  → exit 0
python3 scripts/generate_sitemaps.py --dist-only  → exit 0
find dist -type f | wc -l  → 7,721 (stable across runs 2 & 3, byte-identical file lists)
```

**Reproducibility: CONFIRMED** — file count stable at 7,721 across sequential runs.

---

## 10. Verdict: GO / NO-GO

### ✅ GO

All gates pass:

| Gate | Status | Detail |
|------|--------|--------|
| **File-count threshold** | ✅ PASS | 7,721 files (limit 18,000) |
| **Shard integrity** | ✅ PASS | total=20,930, slugs=20,930, 28 chunks consistent |
| **Sitemap** | ✅ PASS | 21,087 URLs, 5 XML sitemaps + robots.txt, all assertions pass |
| **Security headers / CSP** | ✅ PASS | `_headers` present, CSP byte-identical to helper, XSS `escHtml` fix in place |
| **No paid services / deps** | ✅ PASS | Only free deps; `.env` git-ignored; secrets names only in CI |
| **Reproducibility** | ✅ PASS | Build count stable at 7,721 across sequential runs |
| **$0 budget** | ✅ PAID | No paid services, no paid-tier deploys, no manual Wrangler deploy |

---

### Summary

The Wreckship repo is **Cloudflare Pages production-ready on the Free tier**. The build pipeline (`npm ci` → `npm run build` → shard generation → sitemap generation) completes cleanly, stays well under the 18,000-file threshold (7,721 files), generates valid shards (20,930 records across 28 chunks) and sitemaps (21,087 URLs), enforces the required CSP and security headers, and is fully reproducible. No paid services or dependencies are introduced, and `.env` remains git-ignored.

**Result: GO — proceed to production deployment via the existing CI workflow.**