# T6 query contract

Owner: `expansion/t6/data`  
Module: `assets/expansion/features/stats/query.js`  
Consumer: T6 charts/UI (`stats/index.html`, `ui.js`)

Pure functions only. No DOM. No `location.search` parsing. Unknown stays unknown. Missing deaths are not zero.

## Inputs

### `index`

Expansion index from data-index (`index.json`):

```
{ n, rows: [ { slug, name, year|null, date|null, lat, lon, cls,
               deaths|null, deathsText|null, seaId, precision,
               periodId, regionId, oceanId } ] }
```

Also accepted: a bare row array, or `{ n, records }`.

- `deaths: null` = Unknown, unless `deathsText` is a numeric range (`10-20`, `10–20`, `10 to 20`).
- `deaths: 0` = recorded zero. Counted as known. Included in the integer sum as 0.
- `year: null` = Unknown year. Never guessed.
- `n` is 20938 until the catalogue grows.

### `summary`

Optional `stats-summary.json` from data-index. Used when the index is missing or partial (`rows.length !== n`).

Minimum fields T6 reads (aliases in parentheses):

```
{
  n,
  year: { known, unknown },
  periods: [{ id, label, value|count }],
  cls: [{ id, label, value|count }],
  sea: { named, internationalWaters, unknown, unique, values? },
  region: { values: [...] } | [...],
  ocean: { values: [...] } | [...],
  deaths: {
    integer (knownIntegers, known),
    integerSum (sumKnownIntegers, sum),
    recordedZero (recordedZeros, zeros),
    range (ranges),
    text,
    unknown,
    rangeRecords?,
    textRecords?
  },
  largestKnownDeaths?: [{ slug, name, deaths, year }],
  grid?: { degrees, values: [{ id, label, value }] }
}
```

If a complete index is present, aggregates are computed from the index. Summary is then advisory.

## `statsViewModel(summary, index) → { n, source, sections, charts }`

Each section:

```
{
  id, title,
  value, values[],
  knownCount, unknownCount,
  methodology,   // plain sentence: how computed, which field, what is excluded
  derived,       // true for period, region, ocean, grid, trends
  linkTo,        // /discover/ URL using shared keys, or null
  series: [{ label, value }]
}
```

Unavailable sections also set `unavailable: true` and `reason`.

### Sections

| id | derived | methodology (short) |
|---|---|---|
| `total` | no | Count of index rows. Nothing dropped for missing year/deaths/sea. |
| `by-period` | yes | Period from parseable year, audit buckets. Unknown year stays Unknown. |
| `by-class` | no | Catalogue `cls`. Reports cargo share honestly (audit: 20,699 / 20,938 = 98.86%). |
| `by-sea` | no | Named `seaId` vs catalogue label `international waters`. |
| `by-region` | yes | `regionId`, else lat/lon boxes. Not a catalogue field. |
| `by-ocean` | yes | `oceanId` when present; else Unknown until polygons exist. |
| `casualties` | no | Sum of known integers only. Ranges listed apart. Unknown excluded, never imputed. Recorded zeros kept. |
| `largest-casualties` | no | Top N by known integer deaths. Unknown and ranges excluded. |
| `geographic-concentration` | yes | 10° lat/lon cells from catalogue coordinates. |
| `trends` | yes | Known-year counts by period. Catalogue coverage, not historical frequency. |
| `cause-unavailable` | no | No cause field. Keyword search ≠ fact. |
| `conflict-unavailable` | no | No conflict field. Period ≠ conflict. |
| `country-unavailable` | no | No country field. Not a census dimension on `/stats/`. |

Period ids: `pre-1800`, `1800-1869`, `1870-1913`, `1914-1918`, `1919-1938`, `1939-1945`, `1946-1999`, `2000-2026`, `unknown`, and `other-known` for parseable years outside those buckets.

## Discover links

`linkTo` uses shared URL keys only:

`q, yearFrom, yearTo, year, period, cls, deathsMin, deathsMax, deaths, sea, region, ocean, sort, page`

Unknown buckets use `unknown`. Examples:

- Unknown year: `/discover/?period=unknown`
- Known deaths including zeros: `/discover/?deathsMin=0`
- Unknown deaths: `/discover/?deaths=unknown`
- Range-only casualties: `/discover/?deaths=range`
- Text casualty figures: `/discover/?deaths=text`
- Class: `/discover/?cls=cargo`

Largest-event rows may link to `/wreck/<slug>/`.

A recorded range is known data. Range records must never be linked or counted as Unknown.

## Exports

- `exportStatsJson(viewModel) → string`
- `exportStatsCsv(viewModel) → string` with header `section,label,value,knownCount,unknownCount,derived,methodology`
- `charts[sectionId]` is the same `{label,value}` series as `section.series`

## Honesty rules

1. Do not sum Unknown deaths as 0.
2. Do not convert ranges or text figures to integers or midpoints. Do not link or count a range or text record as Unknown. Text figures link with `deaths=text`.
3. Keep recorded zeros in the known-integer count.
4. Keep Unknown year in its own bucket.
5. Label region, ocean, period, grid, and trends as derived.
6. Cause, conflict, and country stay Unavailable.
7. Trend copy must say the series is catalogue coverage, not true historical frequency.

## Audit cross-check (DATA-AUDIT.md)

When the census is the live catalogue, the view model must be able to show:

- n = 20938
- year known 4336 / unknown 16602
- deaths: 248 known integers, 20 recorded zeros, 8 ranges, 5 text figures, 20677 unknown, integer sum 209222
- cls cargo 20699
- sea: 932 named, 20006 `international waters`

Tests derive these figures from the fixture/summary, then compare the fixture to the audit.
