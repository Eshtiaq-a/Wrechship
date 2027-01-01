# T4 compare query contract

`compareQuery(index, ids) -> { rows, missing }`

The data module receives a decoded index and a decoded slug list. It does not parse `location.search`.

## Index

Phase 1 loads `/data/expansion/index.json` (shared data-index). The page does not fetch `wrecks_combined.json`, `globe-slim.json`, or `incidents.js`.

Accepted shapes:

- `{ n, rows, aliases? }`
- a bare array of rows

Row fields used: `slug, name, year|null, date|null, lat, lon, cls, deaths|null, deathsText|null, seaId, precision, periodId, regionId, oceanId`.

Optional honesty flags, read only when present:

- `notable: true` / `deadliest: true` — significance membership
- `country` plus `countryDerived: true` (or `countryLabel: "derived"`) — country shown as Derived
- `aliases` map on the index object — redirect slugs such as `kursk` → `k-141-kursk`

`deaths: null` = Unknown. `deaths: 0` = recorded zero. A range lives in `deathsText` (or a non-numeric `deaths` string) and is not converted to an integer.

Until the shared index lands, tests use `assets/expansion/features/compare/fixture-index.json`.

## `compareQuery(index, ids)`

- `ids`: array of decoded slugs, typically 2–6. Duplicates and blanks are dropped. Order is preserved.
- `rows`: decorated catalogue rows for resolved ids, in request order.
- `missing`: ids that did not resolve.

Resolution order for each id:

1. Exact `slug`
2. Index `aliases`
3. Legacy `/compare/` name slug (`rms-titanic` from `RMS Titanic`)
4. Shard-style name slug (`titanic` from `RMS Titanic`)

Each returned row includes `display` strings for the table. Cause and conflict are always `Unavailable`. Country is `Unavailable` unless labelled derived. Region and ocean are marked Derived. Significance is `Unavailable` unless the row is in the notable and/or deadliest sets.

## Casualty ranking

`casualtyHighlight(rows)` enables a highlight only when every compared row has a known integer death count, including recorded `0`. Unknown and range values never win. The UI never labels a wreck “deadliest” from this comparison.

## URL keys

Read (`parseCompareSearch`):

- `?ids=slug1,slug2,...` if `ids` is present and non-empty
- otherwise `?a=` and `?b=` (existing wreck-page links such as `/compare/?a=titanic&b=bismarck`)

Write (`writeCompareSearch`):

- 2 wrecks → `?a=<slug>&b=<slug>`
- 3–6 wrecks → `?ids=slug1,slug2,...`

Legacy bookmarks that stored `slugify(name)` (for example `rms-titanic`) still resolve.

## Limits

Minimum 2 wrecks to render a comparison. Maximum 6. Search is client-side over the loaded index.
