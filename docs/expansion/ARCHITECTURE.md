# Architecture map

Verified on `expansion/integration` at `79014478230d98e5827d12db4a3d420d3a664320`. `CLAUDE.md` 20,930 / `a079589c…` figures are stale. Agents: do not re-audit; read `AGENT-BRIEF-TEMPLATE.md`.

## Git

- PR #7 merged: catalogue guard derives count from `data/incidents.js`, floor 20,000.
- PR #6 merged: `/marchioness-disaster/`, `/deadliest/`, `/on-this-day/`, `/places/` + 7 hubs, `/shipwreck-map/`.
- Catalogue **20,938**. SHA-256 `1657f9cd9412ddebbc75b0e8e9f61c1695ddba4bde943535cd8aa258a20cd1dd`.
- Do not merge `chore/auto-wrecks-*` or `chore/wikidata-ingest-*`. Do not touch enrichment/discovery pipelines.

## Hosts

- Canonical: `https://www.wreckship.me`
- Staging `https://wrechship.pages.dev` is noindex via `functions/_middleware.js`

## Runtime

Vanilla HTML/JS. `data/incidents.js` → shards (28×750 + index) → Pages Functions SSR for slugs without a static page. `npm run build` writes `dist/`, shards, `globe-slim.json`, `wreck-graph.json`. CI then runs `generate_sitemaps.py --dist-only`.

Catalogue fields only: `name, date, lat, lon, cls, deaths, sea, precision, desc, src`.

Other payloads: `wrecks_combined.json` (5,603; used by `/compare/` and `/near-me/`), `globe-slim.json` (22,962; catalogue+EMODnet), `notable_histories.json` (1,150), `on-this-day.json`.

`build.mjs` copies hub dirs including the PR #6 pages. New routes need an Integration edit to that list.

## dist baseline

7,673 files, 333 MiB, no file ≥ 25 MiB. Headroom 10,327 under the 18,000 gate. Breakdown: `wreck/` 5,534, `assets/` 1,834, `year/` 167, `data/` 66.

Sitemaps: 36 page URLs, 166 years, 6 categories, 3,906 wrecks.

## Existing overlap

| Route | Overlap |
|---|---|
| `/globe/` | T1/T2/T5. Keep. Has year/class/search. |
| `/compare/` | T4. Upgrade in place. 2 wrecks, 5,603-row file, Unknown deaths parsed as 0. |
| `/near-me/` | T5 geo. Same 5,603-row file. |
| `/embeds/` + `wreck-card.js` | T5. Card calls missing `/api/wrecks/<slug>`. Real API: `/api/wreck/<slug>`. |
| `/shipwreck-map/` | T5 first-party map landing. |
| `/year/` 166 pages | T2. Do not add yearly HTML. |
| `/explore/`, `/category/` | T1/T8. Reuse. |
| `/places/` | T1 country. 7 derived hubs, not a catalogue field. |
| `/deadliest/`, `/wrecks/` | T3/T6/T7. |
| `/on-this-day/` | T2. |
| `/marchioness-disaster/` | T3 pattern. Catalogue deaths = 51. |

Functions: `/wreck/<slug>/`, `/api/wreck/<slug>.*`, `/health`. CSP in `_headers` has no tile hosts. `X-Frame-Options: DENY`.

Two CSS systems: hub pages use `pages.css`; homepage uses taste-skill. Expansion pages follow the homepage taste-skill theme and must not restyle the homepage.

## Tests recorded here

Build, shards, catalogue guard, quality gate 50/50, pytest 193, k3 20/20, pipeline 82, verify_step1, functions, edge 40, globe 5/5, SEO 126/126, discovery/v3 55. `phase2-tests.yml` currently stops at the renderer security gate.

## Stale copy

`about/`, `explore/`, `api/`, many `year/` pages, `wrecks/`, `CLAUDE.md` still say 20,930. Homepage/README say 20,938.
