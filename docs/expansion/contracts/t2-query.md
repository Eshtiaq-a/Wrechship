# T2 Timeline query contract

Route: `/timeline/`  
Owner: `expansion/t2/lead`  
Signature (OWNERSHIP): `timelineQuery(index, state) -> { dated, undated, significant }`

Data modules receive decoded state. They do not parse `location.search`.

## Index input

`index` is the shared expansion index (`{ n, rows }`) or a row array.

Row fields: `slug, name, year|null, date|null, lat, lon, cls, deaths|null, deathsText|null, seaId, precision, periodId, regionId, oceanId`.

- `year: null` → undated. The query never infers a year from `date`, name, or any other field.
- `deaths: null` → Unknown. Never coerced to `0`.
- `deaths: 0` → recorded zero.
- `deathsText` may hold a catalogue range string. A range without an integer `deaths` is not a known integer.

If `/data/expansion/index.json` (or shared `loadIndex()`) fails, the page shows a short error and hub links. It never renders test fixture rows. The 12-row fixture lives only under `tests/expansion/t2/fixtures/`.

Catalogue counts on the page come from index/meta at runtime (`censusFromMeta`).

## State

Canonical T2 keys: `from`, `to`, `period`, `cls`, `page`, `deathsMin`, `deathsMax`.

`readTimelineState(search)` also accepts OWNERSHIP aliases `yearFrom` / `yearTo`. `writeTimelineState(state)` emits `from` / `to`.

Optional non-URL fields the page may attach after loading published sets:

- `notableSlugs`: `string[]` or `Set` of `notable_histories` slugs
- `deadliestSlugs`: override for the `/deadliest/` hub set (default: the 25 slugs on that page)

`period` ids (DATA-AUDIT known-year buckets):

| id | label | known-year count |
|---|---|---:|
| `pre-1800` | Before 1800 | 68 |
| `1800-1869` | 1800–1869 | 77 |
| `1870-1913` | 1870–1913 | 377 |
| `1914-1918` | 1914–1918 (First World War years) | 270 |
| `1919-1938` | 1919–1938 | 616 |
| `1939-1945` | 1939–1945 (Second World War years) | 1107 |
| `1946-1999` | 1946–1999 | 1342 |
| `2000-2026` | 2000–2026 | 478 |
| `unknown` | Year unknown | 0 dated / 16,602 undated |

War labels are citable date spans for those year buckets. Period is not a conflict field. No auto-generated historical events.

## Filters

- `from` / `to`: inclusive known-year bounds. Undated rows stay out of `dated`.
- `period`: dated rows whose `periodId` (or year-derived id) matches. `period=unknown` returns an empty axis and the undated list. A dated period hides the undated list.
- `cls`: exact class match on dated and undated rows.
- `deathsMin` / `deathsMax`: known integers only. Unknown deaths are excluded. Recorded `0` stays in range when it matches.

## Return shape

```js
{
  dated: {
    total: number,
    decades: [
      {
        decade: 1910,          // Math.floor(year / 10) * 10
        label: "1910s",
        count: number,
        years: [
          { year: 1912, count: number, rows: Row[] }
        ]
      }
    ]
  },
  undated: {
    count: number,             // full filtered undated count
    page: number,              // 1-based
    pageSize: number,          // default 50
    pageCount: number,
    rows: Row[]                // current page only; year remains null
  },
  significant: {
    rule: string,
    threshold: 100,
    count: number,
    rows: Row[]
  }
}
```

Titanic (`year: 1912`) falls in decade `1910` / `1910s`.

## Significant rule

A filtered row is significant when **any** of these is true:

1. `knownDeaths(row)` is an integer `>= 100`
2. `slug` is in the `/deadliest/` hub set (25 slugs; lowest listed known figure on that page is 2,498)
3. `slug` is in `state.notableSlugs` when the page supplies that set

Unknown deaths never qualify through (1). Recorded `0` does not qualify through (1). Range-only `deathsText` does not qualify through (1).

When a year filter (`from`, `to`, or a dated `period`) is active, `significant` is drawn from the filtered dated rows. With no year filter, undated rows that meet the rule are included and keep `year: null`.

## Casualties in the view

UI must render `deathsLabel(row)` (or shared `deathsLabel`): `"Unknown"` when unknown, `"0"` when recorded zero. Do not display Unknown as `0`.

## URL helpers

- `readTimelineState(search) -> state`
- `writeTimelineState(state) -> string` (no leading `?`)
- `timelineHref(state) -> "/timeline/"` or `"/timeline/?…"`

Share example: `/timeline/?from=1910&to=1919&period=1870-1913`

## Mount contract (UI specialist)

```js
mountTimeline(root, viewModel, handlers): void
```

`root`: the `#timeline-root` element.

`viewModel`:

```js
{
  copy: TIMELINE_COPY,
  periods: PERIODS,
  state: TimelineState,
  result: { dated, undated, significant },
  source: "index",
  census: { n, knownYear, unknownYear }  // from index/meta at runtime
}
```

`handlers`:

```js
{
  onFilter(nextState): void,   // lead re-queries and remounts; UI does not parse the index
  onPage(page): void,          // undated pager
  hrefFor(state): string,      // share URL
  wreckHref(slug): string,     // "/wreck/<slug>/"
  yearHref(year): string,      // "/year/<yyyy>/" when that hub exists; otherwise omit the link
  deathsLabel(row): string
}
```

UI owns `ui.js` and `page.css`. UI must not invent years, events, or casualty figures. WWII chip text must use the period label `1939–1945 (Second World War years)`.

Lead boot calls `mountTimeline` when `ui.js` is present. Until then the shell renders a plain fallback list from the same view model.

## Out of scope

- Per-year HTML pages
- Guessed years for the 16,602 undated records
- Auto-generated historical events
- Editing `build.mjs` / sitemaps / homepage nav (Integration)
