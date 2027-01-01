# Ownership matrix (37 agents)

Integration owner merges team branches into `expansion/integration`. Team leads merge specialist branches into `expansion/<team>`. Specialists never merge. Nobody pushes `main`.

Shared foundation is **3** agents so the programme total is 37: data-index, shared-JS, design-system.

## Merge and file law

- Git cannot hold both `expansion/<team>` and `expansion/<team>/<role>`. Specialists use `expansion/<team>-<role>` (example: `expansion/t1-data`) and open a PR into `expansion/<team>`. A `cursor/*` head into the team branch is acceptable (PR #11).
- Shared roles keep `expansion/shared/<role>` and PR into `expansion/integration`. Do not create a branch named `expansion/shared`; that name collides with those refs.
- Edit only files listed for your role. Request other files from their owner.
- Review and QA write only their audit/test files.
- Do not touch `data/incidents.js`, `scripts/enrichment_v3/`, `scripts/discovery_v1/`, `data/enrichments/`, or enrichment workflows.
- One owner per shared file: `build.mjs`, `index.html` nav/footer, `_headers`, `functions/_security-headers.js`, `generate_sitemaps.py` → Integration. `pages.css` → design-system.

## Waves

1. Shared foundation in parallel (3).
2. After shared lands: T1 ∥ T2 ∥ T3 ∥ T4 ∥ T6. Inside a team, non-lead roles in parallel; lead wires last.
3. T5 after security notes. T7 ∥ T8 after T1 URL keys and T3 slugs exist.
4. Review (4) in parallel, read-only.
5. QA Alpha ∥ QA Beta, independent.
6. Integration measures `dist/` file count and updates this programme.

## Shared foundation — `expansion/shared`

No separate lead. Integration merges the three branches after contract tests pass.

| Role | Branch | Owns | Hands off |
|---|---|---|---|
| data-index | `expansion/shared/data-index` | `scripts/generate_expansion_index.py`, `scripts/generate_expansion_stats.py`, `data/geo/**` if approved, `tests/test_expansion_index.py`, `docs/expansion/contracts/index-schema.json`, `docs/expansion/contracts/stats-schema.json` | index + stats generators, schemas, tests |
| shared-JS | `expansion/shared/shared-js` | `assets/expansion/data.js`, `url-state.js`, `escape.js`, `facets.js`, `format.js`, `tests/test_expansion_modules.mjs`, `docs/expansion/contracts/js-api.md` | JS API + tests |
| design-system | `expansion/shared/design-system` | `pages.css`, `assets/expansion/expansion.css`, `assets/expansion/ui-kit.js`, `docs/expansion/contracts/ui-kit.md` | tokens, kit API |

## Feature teams

Pattern unless a team table overrides it: data owns `query.js`; UI owns `ui.js` + `page.css`; test owns `tests/expansion/<team>/`; lead owns the page HTML and `docs/expansion/teams/<team>-report.md`.

### T1 Explorer (4) — `expansion/t1` — route `/discover/`

| Role | Branch | Owns |
|---|---|---|
| lead | `expansion/t1-lead` | `discover/index.html`, `assets/expansion/features/discover/copy.js`, `seo.js`, `url.js`, team report |
| data | `expansion/t1-data` | `assets/expansion/features/discover/query.js`, `docs/expansion/contracts/t1-query.md` |
| UI | `expansion/t1-ui` | `assets/expansion/features/discover/ui.js`, `page.css` |
| test | `expansion/t1-test` | `tests/expansion/t1/**` |

### T2 Timeline (3) — `expansion/t2` — route `/timeline/`

| Role | Branch | Owns |
|---|---|---|
| lead/dev | `expansion/t2-lead` | `timeline/index.html`, `query.js`, `copy.js`, `seo.js`, `url.js`, `docs/expansion/contracts/t2-query.md`, team report |
| UI | `expansion/t2-ui` | `assets/expansion/features/timeline/ui.js`, `page.css` |
| test | `expansion/t2-test` | `tests/expansion/t2/**` |

### T3 Stories (4) — `expansion/t3` — `/stories/` + 5 slugs

Lead/integrator: template/UI developer.

| Role | Branch | Owns |
|---|---|---|
| historian | `expansion/t3-historian` | `data/expansion/stories/research/<slug>.json` |
| fact-checker | `expansion/t3-factcheck` | `data/expansion/stories/facts/<slug>.json`, `docs/expansion/contracts/t3-facts-schema.json` |
| template/UI | `expansion/t3-template` | `stories/**/index.html`, `assets/expansion/features/stories/template.js`, `ui.js`, `page.css`, team report |
| test | `expansion/t3-test` | `tests/expansion/t3/**` |

Canonical slugs: `titanic`, `wilhelm-gustloff`, `lusitania`, `estonia`, `dona-paz`.

### T4 Compare (2) — `expansion/t4` — upgrade `/compare/` in place

| Role | Branch | Owns |
|---|---|---|
| dev | `expansion/t4-dev` | `compare/index.html`, `assets/expansion/features/compare/**`, `docs/expansion/contracts/t4-query.md`, team report |
| test | `expansion/t4-test` | `tests/expansion/t4/**` |

Keep `?a=&b=`. Add `?ids=`. Use the full index, not `wrecks_combined.json`. Unknown deaths ≠ 0.

### T5 Embeds (3) — `expansion/t5` — build on `/shipwreck-map/`

| Role | Branch | Owns |
|---|---|---|
| lead/dev | `expansion/t5-lead` | `shipwreck-map/index.html`, `embeds/map.js`, `embeds/wreck-card.js`, `assets/expansion/features/embeds/query.js`, `copy.js`, `seo.js`, `url.js`, team report |
| map UI | `expansion/t5-ui` | `assets/expansion/features/embeds/ui.js`, `page.css` |
| test | `expansion/t5-test` | `tests/expansion/t5/**` |

Do not weaken `X-Frame-Options: DENY`. Prefer a script widget. Fix wreck-card to `/api/wreck/<slug>.json`.

### T6 Stats (3) — `expansion/t6` — route `/stats/`

Integrator: charts/UI.

| Role | Branch | Owns |
|---|---|---|
| data | `expansion/t6-data` | `assets/expansion/features/stats/query.js`, `docs/expansion/contracts/t6-query.md` |
| charts/UI | `expansion/t6-ui` | `stats/index.html`, `ui.js`, `page.css`, `copy.js`, `seo.js`, `url.js`, team report |
| test | `expansion/t6-test` | `tests/expansion/t6/**` |

Stats files are generated by data-index. T6 reads them.

### T7 Quiz (3) — `expansion/t7` — route `/quiz/`

Integrator: UI.

| Role | Branch | Owns |
|---|---|---|
| question generator | `expansion/t7-data` | `assets/expansion/features/quiz/query.js`, `data/expansion/quiz/bank.json`, `docs/expansion/contracts/t7-query.md` |
| UI | `expansion/t7-ui` | `quiz/index.html`, `ui.js`, `page.css`, `copy.js`, `seo.js`, `url.js`, team report |
| test | `expansion/t7-test` | `tests/expansion/t7/**` |

### T8 Challenges (2) — `expansion/t8` — route `/challenges/`

Reuse `/explore/` collections. Do not clone those hubs.

| Role | Branch | Owns |
|---|---|---|
| dev | `expansion/t8-dev` | `challenges/index.html`, `assets/expansion/features/challenges/**`, `data/expansion/challenges/definitions.json`, team report |
| test | `expansion/t8-test` | `tests/expansion/t8/**` |

## Review (4) — `expansion/review`

SEO+AEO merges the team branch. Read-only on product code.

| Role | Branch | Owns |
|---|---|---|
| SEO+AEO | `expansion/review-seo` | `docs/expansion/audits/seo.md`, `tests/expansion/review/seo/**` |
| performance | `expansion/review-perf` | `docs/expansion/audits/perf.md`, `tests/expansion/review/perf/**` |
| security | `expansion/review-security` | `docs/expansion/audits/security.md`, `tests/expansion/review/security/**` |
| accessibility | `expansion/review-a11y` | `docs/expansion/audits/a11y.md`, `tests/expansion/review/a11y/**` |

## QA Alpha (3) and QA Beta (3)

Independent. Functional specialist merges the team branch.

| Team | Functional | Data-correctness | Regression incl. mobile |
|---|---|---|---|
| Alpha | `expansion/qa-alpha-functional` → `tests/expansion/qa-alpha/functional/**`, `docs/expansion/qa/alpha-functional.md` | `expansion/qa-alpha-data` → `.../data/**`, `alpha-data.md` | `expansion/qa-alpha-regression` → `.../regression/**`, `alpha-regression.md` |
| Beta | `expansion/qa-beta-functional` → `tests/expansion/qa-beta/functional/**`, `beta-functional.md` | `expansion/qa-beta-data` → `.../data/**`, `beta-data.md` | `expansion/qa-beta-regression` → `.../regression/**`, `beta-regression.md` |

Do not copy the other QA team’s tests. Regression includes existing hubs, PR #6 pages, globe, compare, wreck dossiers, Functions.

## Integration owner

Owns `docs/expansion/{ARCHITECTURE,DATA-AUDIT,SHARED-INFRA,OWNERSHIP,FEATURE-SPECS,PROGRESS,AGENT-BRIEF-TEMPLATE}.md`, `scripts/build.mjs`, `index.html` nav/footer, `_headers`, `functions/_security-headers.js`, `scripts/generate_sitemaps.py`, sitemap sources, `phase2-tests.yml` additions.

## Handoff contracts

Index row fields: `slug, name, year|null, date|null, lat, lon, cls, deaths|null, deathsText|null, seaId, precision, periodId, regionId, oceanId`. `deaths: null` with no parseable range = Unknown. `deaths: 0` = recorded zero. A parseable `deathsText` range is known, never Unknown (13 catalogue rows). `n` must equal 20938 until the catalogue grows.

```js
loadIndex(): Promise<Index>
getBySlug(index, slug): Row | null
knownDeaths(row): number | null
deathsLabel(row): string
readState(search, schema): object
writeState(state, schema): string
escapeHtml(v): string
applyFilters(index, state): Row[]

discoverQuery(index, state): { total, rows, unknownYear, unknownDeaths }
timelineQuery(index, state): { dated, undated, significant }
compareQuery(index, ids): { rows, missing }
embedQuery(index, config): { points }
statsViewModel(summary, index): object
buildQuiz(index, difficulty, seed): { questions }
loadChallenges(): Challenge[]
mount*(root, viewModel, handlers): void
mountStory(root, factSheet): void
```

T3 fact sheet: `{ slug, catalogue, sourced[], events[], interpretation[], related[], factCheck:{status} }`. Publish only if `factCheck.status === "pass"`.

URL keys: `q, yearFrom, yearTo, year, period, cls, deathsMin, deathsMax, deaths, sea, region, ocean, sort, page, ids, a, b, difficulty, challenge`. Unknown uses `unknown`. `deaths=range` selects recorded-range rows only. Data modules receive decoded state; they do not parse `location.search`.

Page boot order: `pages.css` → `expansion.css` → feature `page.css` → shared JS → query → ui → url/copy/seo. Lead boot code only calls published functions.
