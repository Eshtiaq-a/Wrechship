# Wreckship — Search Performance Dashboard

**Property:** `https://www.wreckship.me/` (recommended: also verify Domain property `sc-domain:wreckship.me`)  
**Observation Cadence:** Weekly check; 2–4 week comparison windows before attributing changes.

## 1. Historical Baseline (2026-12-29 — Last 3 Months)

| Date | Window | Web Clicks | Web Impr | Web CTR | Avg Pos | Gen AI Clicks | Gen AI Impr | Gen AI CTR | Indexed Pages | Sitemaps Read | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-29 | 3 mo | 17 | 588 | 2.9% | 6.9 | 9 | 57 | 15.79% | 5 | 0 | Pre-remediation baseline. `www.wreckship.me` on Vercel; sitemaps pointed at `wrechship.pages.dev` and never submitted. |

## 2. Indexing Reasons Breakdown

| Reason | 2026-12-29 | Next Check |
|---|---|---|
| Indexed | 5 | Pending deploy & GSC submission |
| Not found (404) | 1 | Pending |
| Alternative page with proper canonical tag | 1 | Pending |
| Duplicate, Google chose different canonical than user | 1 | Pending |
| Discovered – currently not indexed | 0 | Monitor closely after sitemap submission |
| Crawled – currently not indexed | 0 | Monitor closely after sitemap submission |

## 3. Pending External Search Console Actions (Owner)

1. Complete DNS migration of `www.wreckship.me` and `wreckship.me` from Vercel → Cloudflare Pages (preserving MX/email records), then disable/rename `wrechship.pages.dev`.
2. Verify Domain property `sc-domain:wreckship.me` in Google Search Console.
3. Submit `https://www.wreckship.me/sitemap.xml` in GSC Sitemaps and verify `Last read` + `0 errors`.
4. Use URL Inspection to request indexing for `/`, `/wrecks/`, `/explore/`, `/globe/`, `/about/`, `/api/`.
5. Confirm Search Console → Settings → Search generative AI is set to **Include**.
6. Record fresh weekly snapshots in this table (never estimate or fabricate metrics).
