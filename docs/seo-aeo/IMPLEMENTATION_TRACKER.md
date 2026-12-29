# Wreckship SEO/AEO Implementation Tracker

**Branch:** `seo/aeo-indexing-foundation`  
**Updated:** 2026-12-30

| Workstream | Description | Owner | Status | Local Build | Local Tests | Preview | Production |
|---|---|---|---|---|---|---|---|
| Audit | Evidence-based initial audit & `docs/seo-aeo/` | Chief Orchestrator | **DONE** | N/A | N/A | N/A | Verified read-only |
| WS1 | Domain consolidation (pin `www.wreckship.me` canonicals, `_redirects`, `build.mjs` fixes) | Agent 1 | **DONE (Local)** | PASS | PASS | Pending owner preview | Pending owner DNS cutover |
| WS2 | Robots & sitemap repair (custom domain, deployed inventory, real mtime `lastmod`, `/api/` unblocked) | Agent 2 | **DONE (Local)** | PASS | PASS | Pending owner preview | Pending deploy + GSC submit |
| WS3 | Alias 301 redirects (Function 301s + `_redirects` + `vercel.json`) | Agent 1 | **DONE (Local)** | PASS | PASS | Pending owner preview | Pending deploy |
| WS4 | Homepage optimization (`Organization`+`WebSite`+`WebApplication` JSON-LD, OG/Twitter, accurate `20,930` count, hub links) | Agent 3 & 4 | **DONE (Local)** | PASS | PASS | Pending owner preview | Pending deploy |
| WS5 | Hub optimization (`/wrecks/`, `/explore/`, `/year/*` 166 pages, `/category/*` 6 pages, `/about/`, `/api/`, `/globe/`) | Agent 3, 4, 5 | **DONE (Local)** | PASS | PASS | Pending owner preview | Pending deploy |
| WS6 | Wreck-page SSR optimization (titles, descriptions, `BreadcrumbList`, valid ISO dates, removed synthetic news & bogus Wikidata 404s) | Agent 3 & 4 | **DONE (Local)** | PASS | PASS (50/50 sample) | Pending owner preview | Pending deploy |
| WS7 | Internal linking & orphan/404 link fixes (`pages.css` in `dist/`, canonical slug linking, prev/next years, sibling categories) | Agent 5 | **DONE (Local)** | PASS | PASS (0 broken links) | Pending owner preview | Pending deploy |
| WS8 | AEO & AI crawler readiness (explicit search + AI crawler allow rules, factual summaries, conservative schema) | Agent 4 | **DONE (Local)** | PASS | PASS | Pending owner preview | Pending deploy |
| WS10 | Cloudflare Free compatibility & `dist/` hygiene (excluded 22 MiB `data/quality/`, capped massive category HTML) | Agent 6 | **DONE (Local)** | PASS (7,755 files; max 6.08 MiB) | PASS | Pending owner preview | Pending deploy |
| WS11 | Controlled gradual expansion readiness (`--scope deployed-static` default; `--scope full-catalogue` ready post-indexing) | Agent 2 & 6 | **READY** | PASS | PASS | Pending owner preview | Gated on GSC indexing |
| QA | Automated SEO verification suite + existing function/edge-case tests + catalogue SHA check | Agent 6 | **DONE (Local)** | PASS | PASS (100%) | Pending owner preview | Pending deploy |
