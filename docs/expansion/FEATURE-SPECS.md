# Feature specs

1–3 routes per feature. Canonical host `https://www.wreckship.me`. Verdicts: `DATA-AUDIT.md`. Contracts: `OWNERSHIP.md`. Unknown ≠ 0. Cause/conflict/disaster-category unavailable.

## T1 Explorer — `/discover/`

Client-side filters on the 20,938-row index: year/period, cls, known casualties, sea, region. Unknown buckets required. Sort, 50-row pages, shareable query, empty states, mobile. Do not download `incidents.js`. Link to `/globe/`, `/year/`, `/category/`, `/places/`, `/explore/`.

Accept: combined filters; `?year=1912&cls=ferry` restores; casualty `min=1` excludes Unknown; empty state; 390 and 1440; globe search unchanged.

## T2 Timeline — `/timeline/`

Dynamic axis for 4,336 dated rows. 16,602 undated listed apart. Period filters. Significant = known deaths and/or notable rank. Share `?from=&to=&period=`. Link `/year/<yyyy>/`, `/on-this-day/`, `/deadliest/`. No per-year HTML. No auto-generated historical events.

Accept: Titanic in 1910–1919; undated never guessed; Unknown deaths not shown as 0; WWII chip labelled as period.

## T3 Stories — `/stories/` + five slugs

Slugs: `titanic`, `wilhelm-gustloff`, `lusitania`, `estonia`, `dona-paz`. Template shows catalogue facts, sourced excerpts, interpretation, related wrecks, sources, `/wreck/<slug>/`. Deaths: 1500 / 9343 / 1198 / 852 / 4386. No AI articles. Estonia ≠ Prestonian.

## T4 Compare — `/compare/` in place

2+ wrecks on the full index. Keep `?a=&b=`; add `?ids=`. Show Unknown honestly. Stop using `wrecks_combined.json`.

Accept: old and new URLs; 3-wreck compare; two Unknown-death wrecks have no winner; a wreck missing from the 5,603-row file can be selected.

## T5 Embeds — `/shipwreck-map/` + `/embeds/map.js`

Script widget, attribution, back-link, URL/data-attr config. No paid maps. No iframe embeds (`X-Frame-Options: DENY`). Tile-free unless CSP is updated by Integration. Fix `wreck-card.js` to `/api/wreck/<slug>.json`.

## T6 Stats — `/stats/`

Computed from 20,938 rows. Known vs unknown splits. Methodology visible. Downloads JSON/CSV. Totals: year 4,336/16,602; deaths unknown 20,677; recorded zeros 20. Country/ocean/cause/conflict only if labelled derived or Unavailable.

## T7 Quiz — `/quiz/`

Questions from known fields only. Difficulty, explanations, wreck links, `localStorage` scores, no accounts. No country/cause/conflict answers unless quoting a sourced sentence.

## T8 Challenges — `/challenges/`

Guided journeys that reuse `/explore/` collections and existing hubs. `localStorage` progress, shareable URL, no accounts. No cause/conflict steps. Do not clone explore pages.

## Cross-feature

Preserve search, globe, wreck URLs, APIs, PR #6 pages. Integration wires new routes into `build.mjs` and sitemaps. Programme adds ≤ 50 `dist/` files.
