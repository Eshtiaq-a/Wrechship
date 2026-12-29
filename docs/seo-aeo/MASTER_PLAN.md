# Wreckship — SEO & AEO Continuous Improvement Master Plan

**Primary Domain:** `https://www.wreckship.me/`  
**Hosting:** Cloudflare Pages Free (\$0 budget, < 20,000 files, < 25 MiB max asset)  
**Working Branch:** `seo/continuous-improvement-v2` (isolated from `main` and Claude Code's enrichment branches)  
**Protected Catalogue (`data/incidents.js`):** SHA-256 `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` (READ-ONLY)  
**Updated:** 2026-12-30

---

## 1. Mission & Strategic Objectives

Build a technically sound, fast, authoritative, and discoverable maritime-history platform across Google Search, Google AI Overviews, and other search/answer engines under a strict **\$0 budget**, without inventing historical facts or touching the protected catalogue.

## 2. Specialist Agent Governance

| Role | Swarm Member | Exclusive File Ownership | Core Mandate |
|---|---|---|---|
| Chief Orchestrator | `coordinator` | `MASTER_PLAN.md`, `CHANGELOG.md`, `NEXT_ACTIONS.md` | Coordinate workstreams, enforce branch/catalogue isolation, integrate & report to owner |
| Agents 01 & 02 (Technical SEO, Indexing & GSC) | `tech-seo` | `functions/_middleware.js`, `functions/wreck/[slug].js` (SSR defect fixes), `EXISTING_IMPLEMENTATION_AUDIT.md`, `TECHNICAL_SEO_AUDIT.md`, `INDEXING_AND_GSC_REPORT.md` | Domain consolidation, `*.pages.dev` `X-Robots-Tag: noindex`, crawlability, GSC baseline & expansion gating |
| Agents 03 & 04 (On-Page SEO & AEO/Schema) | `onpage-aeo` | `attribution/`, `contact/`, `contribute/`, `cookies/`, `privacy/`, `near-me/`, `compare/` (`index.html`), `AEO_IMPLEMENTATION_REPORT.md` | Eliminate thin pages, replace `favicon.png` OG tags, add `WebPage`/`ContactPage` + `BreadcrumbList` JSON-LD |
| Agents 05 & 08 (Content Authority & Competitor Intel) | `content-auth` | All 9 `explore/*/index.html`, `CONTENT_AUTHORITY_PLAN.md`, `COMPETITOR_ANALYSIS.md` | Upgrade all 9 collection hubs with `CollectionPage`/`ItemList` + factual summary tables, competitor gap analysis |
| Agent 06 (Performance Engineer) | `perf-eng` | `_headers`, `PERFORMANCE_REPORT.md` | Measure live TTFB/payloads/compression/CWV, optimize immutable caching, preserve 3D globe & security headers |
| Agent 07 (Independent QA & Security Auditor) | `qa-auditor` | `scripts/qa/seo_verify_all.mjs`, `QA_VERIFICATION_REPORT.md` | Independently verify build, 101+ SEO/AEO/middleware/security gates, live prod checks, and catalogue SHA |

## 3. Workstream Status (WS1–WS8)

| WS | Workstream | Status | Evidence |
|---|---|---|---|
| WS1 | Existing Implementation Recovery | **DONE** | [EXISTING_IMPLEMENTATION_AUDIT.md](EXISTING_IMPLEMENTATION_AUDIT.md) |
| WS2 | Domain & Technical SEO (`pages.dev` noindex, SSR script/Cache-Control fixes) | **DONE (Local)** | `functions/_middleware.js`, `functions/wreck/[slug].js`, [TECHNICAL_SEO_AUDIT.md](TECHNICAL_SEO_AUDIT.md) |
| WS3 | Crawlability & Indexing (GSC `5,725` discovered, 3-wave expansion plan) | **DONE** | [INDEXING_AND_GSC_REPORT.md](INDEXING_AND_GSC_REPORT.md) |
| WS4 | On-Page SEO (all 22 `sitemap-pages.xml` URLs clean, ≥ 200w, OG cards, ≤ 60c titles) | **DONE (Local)** | 7 static/tool pages + 9 explore collections upgraded |
| WS5 | AEO & AI Search (answer-first summaries, semantic fact tables, full JSON-LD) | **DONE (Local)** | [AEO_IMPLEMENTATION_REPORT.md](AEO_IMPLEMENTATION_REPORT.md) |
| WS6 | Topical Authority & Competitive Research | **DONE** | [COMPETITOR_ANALYSIS.md](COMPETITOR_ANALYSIS.md), [CONTENT_AUTHORITY_PLAN.md](CONTENT_AUTHORITY_PLAN.md) |
| WS7 | Performance & Caching (`_headers` immutable rules, `dist/` budget) | **DONE (Local)** | [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md) |
| WS8 | Independent QA & Security Verification | **IN PROGRESS (Final Re-Verify)** | [QA_VERIFICATION_REPORT.md](QA_VERIFICATION_REPORT.md) |

## 4. Rollback Plan
All changes live exclusively on `seo/continuous-improvement-v2` (branched from `origin/main` `99605394`). `main` and live production are untouched until owner approval. Rollback after any future merge is a single `git revert` or Cloudflare Pages instant deployment rollback to `5ba2bf52`.
