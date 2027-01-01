# T1 query contract — `discoverQuery`

Owner: `expansion/t1/data`  
Module: `assets/expansion/features/discover/query.js`  
Consumers: T1 UI, T1 lead (`/discover/`), T1 tests.

Data modules receive **decoded** state. They do not parse `location.search`. Shared `readState` / `writeState` own URL keys: `q, yearFrom, yearTo, year, period, cls, deathsMin, deathsMax, deaths, sea, region, ocean, sort, page`. Unknown uses the token `unknown`.

## Signature

```js
discoverQuery(index, state) -> {
  total, rows, unknownYear, unknownDeaths,
  page, pageSize, pageCount, facets
}
```

`index` is the expansion index (`{ n, rows }` or a row array). Row fields follow OWNERSHIP:

`slug, name, year|null, date|null, lat, lon, cls, deaths|null, deathsText|null, seaId, precision, periodId, regionId, oceanId`

- `deaths: null` = Unknown
- `deaths: 0` = recorded zero
- `year: null` = Unknown year (never guessed)

`total` is the filtered count **before** pagination. `rows` is the current page (50). `unknownYear` and `unknownDeaths` count Unknown buckets **inside the filtered set**.

`page` / `pageSize` / `pageCount` are included so the UI can render pagers without re-implementing bounds. `pageSize` is always `50`.

## Filters

| State | Rule |
|---|---|
| `q` | Name search. Case- and diacritic-insensitive substring (`Doña` matches `dona`). Empty `q` matches all. |
| `year` | Exact year. `year=unknown` keeps only Unknown-year rows. |
| `yearFrom` / `yearTo` | Inclusive range on **known** years. Unknown years are excluded. Used only when `year` is unset. Swapped if reversed. |
| `period` | Equality on `periodId`. Unknown-year rows use bucket `unknown`. Period is a year bucket, not a conflict. |
| `cls` | Equality on `cls`. |
| `deathsMin` / `deathsMax` | Inclusive range on **known** deaths only. `deathsMin >= 1` excludes Unknown. Recorded `0` matches `deathsMin=0` or `deathsMax` that includes 0. Any numeric deaths bound excludes Unknown. |
| `deaths=unknown` | Only Unknown deaths. Numeric min/max are ignored. |
| `sea` / `region` / `ocean` | Equality on `seaId` / `regionId` / `oceanId`. Token `unknown` matches null/unknown ids. |
| combined | All active filters AND together. |

Period ids expected from the data audit (index may emit the same strings):

`pre-1800`, `1800-1869`, `1870-1913`, `1914-1918`, `1919-1938`, `1939-1945`, `1946-1999`, `2000-2026`, plus `unknown`.

## Sort

Default: `relevance` when `q` is set, otherwise `name`.

| `sort` | Order |
|---|---|
| `relevance` | Exact name, prefix, word-prefix, substring; then folded name. |
| `name` / `name-asc` | Folded name A→Z |
| `name-desc` | Folded name Z→A |
| `year` / `year-asc` | Known years ascending; **Unknown year last** |
| `year-desc` | Known years descending; **Unknown year last** |
| `deaths` / `deaths-desc` | Known deaths descending; recorded `0` before Unknown; **Unknown last, never treated as 0** |

Ties break by `slug`, then original index order (stable).

## Pagination

50 rows per page. `page` is 1-based. `page < 1` clamps to 1. A page past the last page returns `rows: []` and keeps `total`. Empty result: `total: 0`, `pageCount: 0`, `rows: []`.

## Facets

Counts use **exclude-self**: each dimension is counted with every filter applied except that dimension’s own filter. That lets the UI show sibling buckets while a value is selected.

Supported dimensions (`available: true`):

- `cls`, `period`, `sea`, `region`, `ocean` → `{ available: true, values: [{ id, count }] }`
- `year` → known/unknown counts and min/max of known years in the exclude-self set
- `deaths` → known, unknown, and recorded-zero (recorded-zero is a subset of known, not a third disjoint bucket)
- Unknown ids are `unknown` and sort last in `values`

Unsupported dimensions (`DATA-AUDIT.md`): cause, conflict, disaster category. Exposed so the UI can show them as unavailable:

```js
facets.cause.available === false
facets.conflict.available === false
facets.disasterCategory.available === false
// each has a `reason` string
```

Country is not a T1 facet. Place association stays on `/places/`.

## Honesty

- Unknown deaths are never coerced to `0`.
- Unknown years are never placed inside a year range.
- `knownDeaths(row)` returns `null` for Unknown and `0` for recorded zero.

## Shared JS

When `assets/expansion/format.js` (or the file named in `docs/expansion/contracts/js-api.md`) exports `knownDeaths`, this module will import that function from the documented path. Until shared-JS is merged, the local `knownDeaths` implements the same OWNERSHIP contract so T1 can land in parallel.

`applyFilters(index, state)` is the shared generic filter. `discoverQuery` implements the T1-specific filter, sort, facet, and page pipeline on the same row contract.

## Performance

Target: ≤ 30 ms per `discoverQuery` on 20,938 rows on a mid laptop. The module precomputes folded names and buckets, then scans. Benchmark lives in `tests/expansion/t1/query.test.mjs` with a synthetic 21k fixture.
