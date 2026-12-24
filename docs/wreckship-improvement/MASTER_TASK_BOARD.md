# WRECKSHIP 24-Agent Improvement Mission — MASTER TASK BOARD

## Mission Overview
Transform Wreckship into a more **accurate, reliable, trustworthy, discoverable, performant and maintainable** maritime wreck discovery platform using 24 parallel specialized agents.

**Repository:** https://github.com/Eshtiaq-a/Wrechship
**Constraint:** Zero-budget (Cloudflare Pages Free tier only)
**Preservation Rule:** "If they had built any good thing, you must not delete those."

---

## Current Verified Baseline (All Checks PASS ✅)

| Metric | Value | Status |
|--------|-------|--------|
| **dist/ file count** | 7,596 (< 18,000 limit) | ✅ PASS |
| **Catalogue records** | 20,930 (data/incidents.js) | ✅ PASS |
| **Sitemap URLs** | 21,087 (21,086 expected + 5 static) | ✅ PASS |
| **Shard index** | 28 chunks, all < 20MB | ✅ PASS |
| **Cloudflare Functions** | `/wreck/[slug].js` + `/api/wreck/[slug].js` working | ✅ PASS |
| **Verification script** | `tests/verify_step1.py` — 15/15 checks PASS | ✅ PASS |

---

## Agent Roster (24 Specialized Agents)

| ID | Role | Specialization | Status | Blocking |
|----|------|----------------|--------|----------|
| **A1** | Lead Architect / Orchestrator | Coordination, roadmap, quality gates | ✅ COMPLETED | — |
| **A2** | Independent Principal Auditor | Cross-agent verification, truth checking | ✅ COMPLETED | — |
| **A3** | Dataset Profiler | Statistical profiling, distributions, outliers | ✅ COMPLETED | — |
| **A4** | Provenance Recovery Specialist | `src` arrays, QIDs, Wikidata traceability | ✅ COMPLETED | — |
| **A5** | Canmore / HES Specialist | Canmore bulk import analysis, OGL licensing | ✅ COMPLETED | — |
| **A6** | Duplicate Detection Specialist | Cross-dataset dedup, alias clusters | ✅ COMPLETED | — |
| **A7** | Historical Date Specialist | Date parsing, BCE, ranges, qualifiers | ✅ COMPLETED | — |
| **A8** | Vessel Classification Specialist | `cls` taxonomy, keyword mapping, EMODnet | ✅ COMPLETED | — |
| **A9** | Geographic Accuracy Specialist | Coordinates, precision, shared coords, Null Island | ✅ COMPLETED | — |
| **A10** | Globe Frontend Specialist | Three.js globe, filters, search, tour, accessibility | ✅ COMPLETED | — |
| **A11** | Narrative Generation Specialist | AI narratives (GROQ), thin record enrichment | ⏳ BLOCKED | **GROQ_API_KEY required** |
| **A12** | SEO / Discovery Specialist | Collections, breadcrumbs, sitemaps, sharing cards | ✅ COMPLETED | — |
| **A13** | Shards & Indexing Specialist | Chunk strategy, index.json, dynamic rendering | ✅ COMPLETED | — |
| **A14** | Cloudflare Functions Specialist | Edge rendering, GeoJSON API, 404 handling | ✅ COMPLETED | — |
| **A15** | Rendering Specialist | Static/dynamic parity, template quality | ✅ COMPLETED | — |
| **A16** | Performance & Core Web Vitals Specialist | LCP/INP/CLS, bundle sizes, texture loading | 🔄 READY | — |
| **A17** | Accessibility Specialist | WCAG 2.1, keyboard nav, screen readers | 🔄 READY | — |
| **A18** | Data Pipeline Engineer | SPARQL → schema → dedup → integrate automation | 🔄 READY | — |
| **A19** | Test Engineer | Unit, integration, browser QA, regression suite | 🔄 READY | — |
| **A20** | Documentation Specialist | Handover reports, runbooks, API docs | 🔄 READY | — |
| **A21** | Deployment & CI Specialist | GitHub Actions, deploy.yml, file-count asserts | 🔄 READY | — |
| **A22** | Internationalization Specialist | 10× multilingual, i18n architecture | 🔄 READY | — |
| **A23** | Content & Editorial Specialist | Copy, tone, disclaimers, provenance notices | 🔄 READY | — |
| **A24** | Security & Privacy Specialist | CSP, consent mode, data minimization | 🔄 READY | — |

---

## Phase Status

### Phase 1: Investigation & Audit (COMPLETED ✅)
All 10 investigation agents (A1-A10) have completed their audits and produced reports:
- `BASELINE_REPORT.md` — Verification baseline
- `WRECKSHIP_COMPLETE_PROJECT_CONTEXT.md` — Master handover
- `WRECKSHIP_DATASET_AUDIT.md` — Dataset analysis (20,930 records, 15,617 Canmore bulk, 3,364 empty src)
- `WRECKSHIP_ARCHITECTURE.md` — Stack, build, routing
- `WRECKSHIP_DATA_PIPELINE.md` — SPARQL→dedup→integrate pipeline
- `WRECKSHIP_DEPLOYMENT_AND_SEO.md` — Cloudflare Pages, hybrid rendering
- `COORDINATE_ACCURACY_REPORT.md` — Geographic accuracy (A9)
- `ARCHITECTURE_REGRESSION_REPORT.md` — Globe frontend (A10)
- `DATE_AND_CLASSIFICATION_REPORT.md` — Dates & classification (A7, A8)
- `CANMORE_ANALYSIS_REPORT.md` — Canmore bulk analysis (A5)
- `PROVENANCE_RECOVERY_REPORT.md` — QID/source traceability (A4)
- `artifacts/pipeline_week1.md` — Week 1 pipeline docs
- `artifacts/deduplication_algorithm.md` — Dedup algorithm
- `docs/seo-discovery-audit.md` — SEO baseline
- `docs/seo-implementation-report.md` — SEO changes
- `docs/measurement-plan.md` — Analytics plan

### Phase 2: Implementation (READY — Blocked on GROQ_API_KEY)

**Critical Blocker:** `GROQ_API_KEY` (free at console.groq.com) must be added as GitHub Actions secret for A11 (Narratives) and dependent agents.

**Key Implementation Areas (Preservation-First):**
1. **Narrative Generation** (A11) — AI enrichment for 15,617 thin Canmore records
2. **Classification Fixes** (A8) — Submarine false positives, vessel type taxonomy
3. **Date Parsing Improvements** (A7) — BCE, ranges, qualifier support
4. **Coordinate Quality Flags** (A9) — 327 Scottish-conflict records, 64-record clusters
5. **SEO Collections** (A12) — Thematic hubs, breadcrumbs, sharing cards
6. **Performance Optimization** (A16) — Core Web Vitals, texture lazy-loading
7. **Accessibility** (A17) — WCAG 2.1 compliance
8. **Test Coverage** (A19) — Browser QA, regression prevention

---

## Preservation Requirements (NON-NEGOTIABLE)

| Component | Must Preserve | Must NOT Do |
|-----------|---------------|-------------|
| **dist/ build** | Hybrid static + dynamic (7,596 files, < 18K) | Generate 20,930 static wreck pages |
| **Shard index** | `dist/data/shards/index.json` as single source of truth | Change shard structure without A1 approval |
| **Catalogue** | `data/incidents.js` (20,930 records) | Delete records; overwrite without pipeline |
| **Globe** | 3D globe, filters, search, tour, starfield | Simplify or replace Three.js implementation |
| **SEO** | `seo_aliases.json`, alias groups, canonical slugs | Merge aliases without provenance review |
| **Deploy** | `deploy.yml` file-count assert `< 18000` | Remove or weaken the assertion |
| **Functions** | Cloudflare Functions for dynamic wreck pages | Move to full static generation |
| **Pipeline** | `scripts/incidents_io.mjs` as canonical serialization | Replace with ad-hoc scripts |

---

## Next Actions Required

### Immediate (User Action Required)
1. **Add `GROQ_API_KEY`** to GitHub Actions secrets (free at https://console.groq.com)
2. **Decide Canmore bulk strategy:**
   - (a) AI enrich all 15,617 thin records
   - (b) Prioritize top 5,000 by notability
   - (c) Flag as "thin" with disclaimer, enrich on-demand
3. **Approve IMPLEMENTATION_ROADMAP.md** once A1 produces it

### Automated (After GROQ_API_KEY)
1. A1 reviews all Phase 1 reports → produces `IMPLEMENTATION_ROADMAP.md`
2. Agents A11-A24 begin implementation (non-destructive only)
3. Continuous verification: `tests/verify_step1.py` must pass before any deploy
4. Weekly commits with conventional messages; no force-push to main

---

## Report Inventory (docs/wreckship-improvement/)

| Report | Source | Status |
|--------|--------|--------|
| BASELINE_REPORT.md | A1 + Verification | ✅ Done |
| WRECKSHIP_COMPLETE_PROJECT_CONTEXT.md | A1 | ✅ Done |
| WRECKSHIP_DATASET_AUDIT.md | A3 | ✅ Done |
| WRECKSHIP_ARCHITECTURE.md | A1 | ✅ Done |
| WRECKSHIP_DATA_PIPELINE.md | A18 | ✅ Done |
| WRECKSHIP_DEPLOYMENT_AND_SEO.md | A12, A13, A14, A21 | ✅ Done |
| COORDINATE_ACCURACY_REPORT.md | A9 | ✅ Done |
| ARCHITECTURE_REGRESSION_REPORT.md | A10 | ✅ Done |
| DATE_AND_CLASSIFICATION_REPORT.md | A7, A8 | ✅ Done |
| CANMORE_ANALYSIS_REPORT.md | A5 | ✅ Done |
| PROVENANCE_RECOVERY_REPORT.md | A4 | ✅ Done |
| PIPELINE_WEEK1.md | A18 | ✅ Done |
| DEDUPLICATION_ALGORITHM.md | A6 | ✅ Done |
| SEO_DISCOVERY_AUDIT.md | A12 | ✅ Done |
| SEO_IMPLEMENTATION_REPORT.md | A12 | ✅ Done |
| MEASUREMENT_PLAN.md | A23, A24 | ✅ Done |
| IMPLEMENTATION_ROADMAP.md | A1 | 🔄 Pending |
| CHANGE_LOG.md | A1 | 🔄 Pending |

---

## Communication Protocol

- **Swarm board:** All agents post progress to shared message board
- **Coordination:** A1 (Orchestrator) posts daily summary and blockers
- **Escalation:** Any destructive change requires A1 approval + verification gate pass
- **Artifacts:** All reports saved to `docs/wreckship-improvement/` and brain artifacts directory

---

*Last Updated: 2026-12-18T08:30:00+06:00*
*Next Review: After GROQ_API_KEY is configured*