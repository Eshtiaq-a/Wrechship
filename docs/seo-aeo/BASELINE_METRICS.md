# Wreckship — Baseline Metrics (2026-12-29 GSC & 2026-12-30 Live Crawl)

## 1. Historical GSC Baseline (2026-12-29, 3-month window)

Property: `https://www.wreckship.me/` (URL-scoped)

| Metric | Web Search | Generative AI Features (Beta) |
|---|---|---|
| Clicks | 17 | 9 |
| Impressions | 588 | 57 |
| CTR | 2.9% | 15.79% |
| Average Position | 6.9 | — |
| Indexed Pages | 5 (`/`, `/about/`, `/contact/`, `/cookies`, `/privacy/`) | 1 (`/`) |
| Not Indexed Pages | 3 (1× 404, 1× Alternative canonical, 1× Duplicate Google-chosen canonical) | — |
| Submitted Sitemaps | 0 | — |
| Last Crawl Date (indexed pages) | 2026-11-30 | — |
| Manual Actions / Security Issues | 0 / 0 | — |
| Core Web Vitals (Field) | No field data (insufficient traffic) | — |

## 2. Live Technical Baseline (Verified 2026-12-30)

### Host & Server Matrix
- `https://www.wreckship.me/` → `HTTP/2 200`, `server: Vercel`, `content-length: 30512`, `ld+json=0`
- `https://wreckship.me/` → `HTTP/2 308` → `https://www.wreckship.me/`, `server: Vercel`
- `https://wrechship.pages.dev/` → `HTTP/2 200`, `server: cloudflare`, full CSP/HSTS headers, `ld+json=0`

### Sitemap & Robots Status (Live 2026-12-30)
- `https://www.wreckship.me/robots.txt` → `200`, points to `https://wrechship.pages.dev/sitemap.xml`, `Disallow: /api/`, `Crawl-delay: 1`
- `https://www.wreckship.me/sitemap.xml` → `200`, 4 child sitemaps all pointing to `https://wrechship.pages.dev/...`
- `https://www.wreckship.me/sitemap-pages.xml` → **404**
- `https://www.wreckship.me/sitemap-wrecks.xml` → **404**
- `https://wrechship.pages.dev/sitemap-pages.xml` → `200`
- `https://wrechship.pages.dev/sitemap-wrecks.xml` → `200`

### Alias & Orphan Check (Live 2026-12-30)
| Path | `www.wreckship.me` (Vercel) | `wrechship.pages.dev` (CF Pages) | Expected |
|---|---|---|---|
| `/wreck/titanic/` | 200 (weak record: "Titanic", Unknown year) | 200 (`RMS Titanic`, canon=`pages.dev`) | 200 (`RMS Titanic`, canon=`www.wreckship.me`) |
| `/wreck/1142-possibly/` | **404** | 200 (canon=`pages.dev`) | 200 (on CF Pages SSR) |
| `/wreck/kursk/` | **200** (self-canon) | **200** (canon=`pages.dev/wreck/k-141-kursk/`) | **301** → `https://www.wreckship.me/wreck/k-141-kursk/` |
| `/wreck/steuben/` | **200** (self-canon) | **200** (canon=`pages.dev/wreck/general-von-steuben/`) | **301** → `https://www.wreckship.me/wreck/general-von-steuben/` |
| `/wreck/dongfang-zhi-xing/` | **200** (self-canon) | **200** (canon=`pages.dev/wreck/dong-fang-zhi-xing/`) | **301** → `https://www.wreckship.me/wreck/dong-fang-zhi-xing/` |

### Repository & Build Baseline (2026-12-30)
- `data/incidents.js` SHA-256: `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`
- Catalogue records: 20,930
- Static `wreck/` directories: 5,534
- Static `year/` directories: 127
- Static `category/` directories: 6
- Static `explore/` subdirectories: 9 (+ index)
- `dist/` total files: 7,725 (limit: 20,000)
- Largest `dist/` file: `dist/data/quality/records.json` at 22 MiB (limit: 25 MiB)
