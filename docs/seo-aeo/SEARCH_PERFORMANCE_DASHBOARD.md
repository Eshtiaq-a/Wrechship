# Wreckship — Search Performance Dashboard

**Property:** `https://www.wreckship.me/`  
**Observation Cadence:** Weekly check; 2–4 week comparison windows before attributing ranking changes.

## 1. Performance Snapshots

| Date | Window | Web Clicks | Web Impr | Web CTR | Avg Pos | Gen AI Clicks | Gen AI Impr | Gen AI CTR | Indexed Pages | Sitemaps Read / Discovered | External Links | Crawl 404 % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-29 | 3 mo | 17 | 588 | 2.9% | 6.9 | 9 | 57 | 15.79% | 5 | 0 / 0 | — | — |
| 2026-12-30 | 3 mo (post-cutover) | 17 | 588 | 2.9% | 6.9 | 9 | 57 | 15.8% | 5 | **Success / 5,725** | **0** | **15%** (22/150) |

## 2. Device & Geography Breakdown (2026-12-30)

- **Web Devices:** Mobile `9 clicks / 495 impr (1.8% CTR, pos 6.1)` vs Desktop `8 clicks / 90 impr (8.9% CTR, pos 11.0)` vs Tablet `0 / 3`.
- **Gen AI Devices:** Desktop `7 / 29 (24.1% CTR)` vs Mobile `2 / 26 (7.7% CTR)`.
- **Top Countries (Web clicks):** Philippines (4 / 30.8% CTR), Canada (2 / 20%), Indonesia (2 / 25%), UK (2 / 28.6%), US (1 / 35 impr, 2.9% CTR).
- **Search Generative AI Control:** Confirmed **`Include`**.
- **Crawl Latency:** `96 ms` average response time; HTTPS: 0 issues.

## 3. Root Causes Resolved on 2026-12-30
1. **Sitemap discovery unlocked:** `0` → **`5,725` discovered URLs** (`Success`, all 4 child sitemaps read).
2. **15% Googlebot 404 crawl waste fixed:** Added `/favicon.ico` and `/pages.css` to `dist/`, redirected `/wiki/` → `/wrecks/` (301), removed duplicate root `*.html` utility files (`cookies.html`, etc.) to resolve `/cookies` vs `/cookies/` duplicate canonical conflict, and cleaned Cloudflare `_redirects` warnings.
3. **Priority indexing requested:** Submitted `/`, `/wrecks/`, `/explore/`, `/globe/`, `/about/`, `/api/` in URL Inspection.

## 4. Next Growth Lever: External Authority (Currently 0 Backlinks)
- GSC Links reports **0 external links** and **12 internal links** (pre-sitemap).
- Internal links will surge automatically as Googlebot crawls the 5,725 discovered pages.
- To lift average position on non-brand queries (`interactive shipwreck map` pos 57, `wreck map` pos 71, `map of sunken ships` pos 76.5) and brand (`wreckship` pos 6.1), earn genuine external links from GitHub README/topics, maritime history & GIS communities, data/map showcases, and open-data directories.
