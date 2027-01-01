# Expansion progress

**Stage:** Wave 1 in progress. Design docs approved. Integration owner on standby.  
**Branch:** `expansion/integration` @ `4b518ceca`  
**Base:** `main` `79014478230d98e5827d12db4a3d420d3a664320`  
**Staffing:** 37 agents. Shared foundation = 3 named engineers.

## Measurements

| Item | Value |
|---|---|
| Catalogue | 20,938 |
| `data/incidents.js` SHA-256 | `1657f9cd9412ddebbc75b0e8e9f61c1695ddba4bde943535cd8aa258a20cd1dd` |
| `dist/` files | 7,673 |
| `dist/` size | 333 MiB |
| Headroom to 18,000 | 10,327 |
| Canonical host | `https://www.wreckship.me` |

## Baseline tests (this branch, after PR #6)

| Suite | Result |
|---|---|
| `npm run build` + shards + sitemaps | pass |
| catalogue guard | 20,938 OK |
| quality gate | 50/50 |
| CLAUDE.md pytest roster | 193 passed, 14 warnings |
| k3 self-runner | 20/20 |
| pipeline | 82 OK |
| verify_step1 | pass |
| functions / edge / globe / SEO | pass / 40 / 5 / 126 |
| discovery+v3 pytest | 55 passed |

`enrich_pilot.py --dry-run` rewrote pilot artifacts; those files were restored. Feature teams must not run it.

## Wave 1 roster

Launched in parallel off `expansion/integration`. Foundation PRs target `expansion/integration`. Integration merges only after contract review + tests.

| Role | Branch | Status |
|---|---|---|
| data-index | `expansion/shared/data-index` | launched; PR pending |
| shared-JS | `expansion/shared/shared-js` | launched; PR pending |
| design-system | `expansion/shared/design-system` | launched; PR pending |
| T1 data | `expansion/t1/data` | launched; stub against contracts |
| T2 lead | `expansion/t2/lead` | launched; stub against contracts |
| T3 historian | `expansion/t3/historian` | launched; `expansion/t3` exists |
| T4 dev | `expansion/t4/dev` | launched; stub against contracts |
| T6 data | `expansion/t6/data` | launched; stub against contracts |
| T7 question generator | `expansion/t7/data` | launched; stub against contracts |

Idle this wave: T1 lead/UI/test, T2 UI/test, T3 fact-check/template/test, T4 test, T5, T6 charts/test, T7 UI/test, T8, Review, QA.

## Team status

| Team | Agents | Status |
|---|---:|---|
| Integration | owner | waiting on 3 foundation PRs |
| Shared foundation | 3 | in progress |
| T1 Explorer | 4 | data launched; rest blocked on shared |
| T2 Timeline | 3 | lead launched; rest blocked on shared |
| T3 Stories | 4 | historian launched |
| T4 Compare | 2 | dev launched |
| T5 Embeds | 3 | blocked on shared + security note |
| T6 Stats | 3 | data launched |
| T7 Quiz | 3 | question generator launched |
| T8 Challenges | 2 | blocked on index |
| Review | 4 | after feature pages exist |
| QA Alpha | 3 | after integration candidate |
| QA Beta | 3 | after integration candidate |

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
| Shared foundation “2” in the last staffing note | three named engineers | Keep 3 so total agents = 37. |

## Next

Merge foundation PRs after contract review. Apply data-index `build.mjs` request so `npm run build` emits `dist/data/expansion/*`. Re-measure `dist/` after each merge.
