# Expansion progress

**Stage:** Wave 1. Shared-JS and data-index merged. Design-system PR #16 reviewed, not merged. Globe gate required.  
**Branch:** `expansion/integration` @ `00df9c4ec` (wiring commit follows on `cursor/wire-expansion-build-80bf`)  
**Base:** `main` `79014478230d98e5827d12db4a3d420d3a664320`  
**Staffing:** 25 agents (lean roster). Shared foundation = 3.

## Measurements

| Item | Value |
|---|---|
| Catalogue | 20,938 |
| `data/incidents.js` SHA-256 | `1657f9cd9412ddebbc75b0e8e9f61c1695ddba4bde943535cd8aa258a20cd1dd` |
| `dist/` files | 7,684 |
| `dist/` size | 335 MiB |
| Headroom to 18,000 | 10,316 |
| Expansion index | columns-v1, n=20,938, gzip 311,627 |
| Deaths | integer 248 (20 zeros) + range 8 + text 5 + unknown 20,677; integerSum 209,222 |
| Canonical host | `https://www.wreckship.me` |

## Baseline tests (after PR #9, PR #13, and wired build)

| Suite | Result |
|---|---|
| `npm run build` + shards + sitemaps | pass |
| catalogue guard | 20,938 OK |
| quality gate | 50/50 |
| CLAUDE.md pytest roster | 193 passed, 13 warnings |
| expansion modules / index | 203/203 / 10 passed |
| k3 self-runner | 20/20 |
| pipeline | 82 OK |
| verify_step1 | pass |
| functions / edge / globe / SEO | pass / 40 / 5 / 126 |
| discovery+v3 pytest | 55 passed |
| globe smoke gate `npm run test:globe-smoke` | required before and after every merge into `expansion/integration` |

`enrich_pilot.py --dry-run` rewrote pilot artifacts; those files were restored. Feature teams must not run it.

## Wave 1 roster

Launched in parallel off `expansion/integration`. Foundation PRs target `expansion/integration`. Integration merges only after contract review + tests.

| Role | Branch | Status |
|---|---|---|
| data-index | `expansion/shared/data-index` | PR #13 merged `00df9c4ec` |
| shared-JS | `expansion/shared/shared-js` | PR #9 merged `44f3bfc28` |
| design-system | `expansion/shared/design-system` | PR #16 open at `904a93ae`; homepage-theme review done, not merged |
| T1 data | `expansion/t1-data` | launched; stub against contracts |
| T2 lead | `expansion/t2-lead` | launched; stub against contracts |
| T3 historian | `expansion/t3-historian` | launched; `expansion/t3` exists |
| T4 dev | `expansion/t4-dev` | launched; stub against contracts |
| T6 data | `expansion/t6-data` | launched; stub against contracts |
| T7 question generator | `expansion/t7-data` | launched; stub against contracts |

Idle this wave: T1 lead/UI+test, T2 UI+test, T3 fact-check/template, T4 UI+test, T5, T6 UI+test, T7 UI+test, T8, Review, QA.

## Team status

| Team | Agents | Status |
|---|---:|---|
| Integration | 1 | reviewing foundation PRs; globe gate on |
| Shared foundation | 3 | #9 and #13 merged; #16 reviewed, open |
| T1 Explorer | 3 | data launched; rest blocked on shared |
| T2 Timeline | 2 | lead launched; rest blocked on shared |
| T3 Stories | 3 | historian launched |
| T4 Compare | 2 | dev launched |
| T5 Embeds | 2 | security note published; CORS on `/data/expansion/*` |
| T6 Stats | 2 | data launched |
| T7 Quiz | 2 | question generator launched |
| T8 Challenges | 1 | blocked on index |
| Review | 2 | after feature pages exist |
| QA Alpha | 1 | after integration candidate |
| QA Beta | 1 | after integration candidate |

## Globe regression gate

Hard gate. Headless Chrome (`/usr/local/bin/google-chrome`) against built `dist/` served locally. `/globe/` must load with zero console errors, a non-blank WebGL canvas, and wreck markers/data. `/`, `/wreck/titanic/`, `/explore/`, and `/deadliest/` must still render. Command: `npm run test:globe-smoke`. Run before and after every merge into `expansion/integration`. If a merge breaks the gate, `git revert` that merge (never reset) and report. No feature PR may touch `globe/**`, globe data files, or shared globe scripts without explicit owner approval.

## Risks

1. 16,602 unknown dates and 20,677 unknown deaths. Filters and stats must keep Unknown buckets.
2. `cls` is 98.86% `cargo`. Class filters are weak.
3. No country/cause/conflict fields. Cause and conflict stay unavailable.
4. `/compare/` and `/near-me/` still use 5,603-row `wrecks_combined.json`.
5. `wreck-card.js` calls missing `/api/wrecks/<slug>`.
6. CSP blocks map tiles; `X-Frame-Options: DENY` blocks iframes.
7. `/compare/` charts treat Unknown deaths as 0.
8. Stale 20,930 copy remains on about/explore/api/year/wrecks.
9. `phase2-tests.yml` is shorter than the local baseline roster.
10. Duplicate catalogue rows for famous wrecks; T3 must pin canonical slugs.

## Brief vs live repo

| Brief / old note | Live | Recommendation |
|---|---|---|
| 20,930 records | 20,938 | Use 20,938 everywhere new. |
| SHA `a079589c…` in `CLAUDE.md` | `1657f9cd…` | Treat `CLAUDE.md` as stale. |
| `wrechship.pages.dev` as the site | staging, noindex | Canonical `https://www.wreckship.me`. |
| PR #6 pending | merged | `/places/`, `/deadliest/`, `/on-this-day/`, `/shipwreck-map/`, `/marchioness-disaster/` are existing. |
| Country/cause/conflict filters | unsupported as fields | Ship T1 without fake facets. |
| Shared foundation “2” in the last staffing note | three named engineers | Keep 3. Lean roster is 25. |

## Next

`npm run build` now emits `dist/data/expansion/*`. PR #16 stays open pending owner merge. Re-measure `dist/` after each merge. Ignore Vercel `Deployment was blocked`.
