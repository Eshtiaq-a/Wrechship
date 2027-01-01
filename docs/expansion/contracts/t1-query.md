# T1 query contract — `discoverQuery`

Owner: `expansion/t1/data`  
Module: `assets/expansion/features/discover/query.js`  
Consumers: T1 UI, T1 lead (`/discover/`), T1 tests.

Data modules receive **decoded** state. They do not parse `location.search`. Shared `readState` / `writeState` own URL keys: `q, yearFrom, yearTo, year, period, cls, deathsMin, deathsMax, deaths, sea, region, ocean, sort, page`. Unknown uses the token `unknown`. Casualty ranges use `deaths=range`.

## Signature

```js
discoverQuery(index, state) -> {
  total, rows, unknownYear, unknownDeaths,
  page, pageSize, pageCount, facets
}
```

`index` is the expansion index (`{ n, rows }` or a row array). Row fields follow OWNERSHIP:

`slug, name, year|null, date|null, lat, lon, cls, deaths|null, deathsText|null, seaId, precision, periodId, regionId, oceanId`

- integer `deaths`, including `0`, is a known count (`0` = recorded zero)
- `deaths: null` with a parseable `deathsText` range (`10-20`, `4,800–7,000`) is a **known range**, not Unknown
- `deaths: null` with no parseable range is Unknown
- `year: null` = Unknown year (never guessed)

`total` is the filtered count **before** pagination. `rows` is the current page (50). `unknownYear` and `unknownDeaths` count Unknown buckets **inside the filtered set**.

`page` / `pageSize` / `pageCount` are included so the UI can render pagers without re-implementing bounds. `pageSize` is always `50`.

## Filters

| State | Rule |
|---|---|
| `q` | Name search. Case- and diacritic-insensitive. Names and queries are split on non-alphanumerics. Every query token must prefix-match some name token (`dona` and `dona paz` match `Doña Paz`; `estonia` matches `Estonia` and does not match `Prestonian`). Empty `q` matches all. |
| `year` | Exact year. `year=unknown` keeps only Unknown-year rows. |
| `yearFrom` / `yearTo` | Inclusive range on **known** years. Unknown years are excluded. Used only when `year` is unset. Swapped if reversed. |
| `period` | Equality on `periodId`. Unknown-year rows use bucket `unknown`. Period is a year bucket, not a conflict. |
| `cls` | Equality on `cls`. |
| `deathsMin` / `deathsMax` | Inclusive bounds on **known** casualties only. Unknown is excluded. Recorded `0` matches `deathsMin=0` or a max that includes 0. An integer matches when it lies inside the bounds. A **range matches only when it lies wholly within the bounds**: `deathsMin` ≤ range min and range max ≤ `deathsMax` (an omitted bound is open). Overlap alone is not enough: `10-20` matches `deathsMin=10&deathsMax=20`, and does not match `deathsMin=15` or `deathsMax=15`. `deathsMin >= 1` excludes Unknown and recorded zero. |
| `deaths=unknown` | Only Unknown deaths. Ranges are not Unknown. Numeric min/max are ignored. |
| `deaths=range` | Only recorded casualty ranges (the catalogue’s 13 range rows). Integers, recorded zeros, and Unknown are excluded. If `deathsMin` / `deathsMax` are also set, the range must still lie wholly within those bounds. |
| `sea` / `region` / `ocean` | Equality on `seaId` / `regionId` / `oceanId`. Token `unknown` matches null/unknown ids. |
| combined | All active filters AND together. |

Period ids expected from the data audit (index may emit the same strings):

`pre-1800`, `1800-1869`, `1870-1913`, `1914-1918`, `1919-1938`, `1939-1945`, `1946-1999`, `2000-2026`, plus `unknown`.

## Sort

Default: `relevance` when `q` is set, otherwise `name`.

| `sort` | Order |
|---|---|
| `relevance` | Exact name, then name starts with the query, then any token starts with a query token; then folded name. |
| `name` / `name-asc` | Folded name A→Z |
| `name-desc` | Folded name Z→A |
| `year` / `year-asc` | Known years ascending; **Unknown year last** |
| `year-desc` | Known years descending; **Unknown year last** |
| `deaths` / `deaths-desc` | Known casualties descending; ranges sort by the range maximum; recorded `0` before Unknown; **Unknown last, never treated as 0**. Ranges are known and do not sort as Unknown. |

Ties break by `slug`, then original index order (stable).

## Pagination

50 rows per page. `page` is 1-based. `page < 1` clamps to 1. A page past the last page returns `rows: []` and keeps `total`. Empty result: `total: 0`, `pageCount: 0`, `rows: []`.

## Facets

Counts use **exclude-self**: each dimension is counted with every filter applied except that dimension’s own filter. That lets the UI show sibling buckets while a value is selected.

Supported dimensions (`available: true`):

- `cls`, `period`, `sea`, `region`, `ocean` → `{ available: true, values: [{ id, count }] }`
- `year` → known/unknown counts and min/max of known years in the exclude-self set
- `deaths` → known, unknown, recorded-zero, and recorded-range (zero and range are subsets of known, not extra disjoint buckets)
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
- Recorded ranges are known casualties, not Unknown.
- Unknown years are never placed inside a year range.
- `knownDeaths(row)` returns `null` for Unknown and ranges, and `0` for recorded zero.
- `deathsKind(row)` is `unknown` \| `zero` \| `integer` \| `range`.

## Shared JS

When shared-JS is merged, this module will import `knownDeaths`, `deathsKind`, and `deathsBounds` from `assets/expansion/data.js` and `parseDeathsRange` from `assets/expansion/format.js`. Until then the local helpers follow the same published contract.

`applyFilters(index, state)` is the shared generic filter. Shared casualty bounds currently match ranges on **overlap**. T1 `discoverQuery` uses the stricter **wholly within** rule documented above. `discoverQuery` implements the T1-specific filter, sort, facet, and page pipeline on the same row contract.

## Performance

Target: ≤ 30 ms per `discoverQuery` on 20,938 rows on a mid laptop. The module precomputes folded names and buckets, then scans. Benchmark lives in `tests/expansion/t1/query.test.mjs` with a synthetic 21k fixture.
