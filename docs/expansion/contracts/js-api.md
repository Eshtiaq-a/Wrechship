# Expansion shared JS API

Owner: shared-JS (`expansion/shared/shared-js`). Plain ES modules under `assets/expansion/`. No dependencies. CSP-safe (no `eval`, no inline handlers).

Consumers import published functions. Data modules receive decoded state from `readState`; they do not parse `location.search`.

## Modules

| File | Exports |
|---|---|
| `data.js` | `loadIndex`, `getBySlug`, `knownDeaths`, `deathsLabel`, `deathsKind`, `deathsBounds`, `normalizeIndex`, `rowsOf`, `clearIndexCache`, `IndexLoadError`, `CATALOGUE_N` |
| `url-state.js` | `readState`, `writeState`, `URL_KEYS`, `DEFAULT_SCHEMA` |
| `escape.js` | `escapeHtml`, `escapeAttr`, `safeUrl`, `escapeUrlAttr` |
| `facets.js` | `applyFilters`, `facetCounts`, `facetValue`, `rowMatches` |
| `format.js` | `formatNumber`, `formatYear`, `formatDate`, `formatRange`, `parseDeathsRange`, `UNKNOWN_LABEL`, `UNKNOWN_TOKEN` |

## Index contract

`loadIndex()` fetches `/data/expansion/meta.json` then `/data/expansion/index.json`.

Accepted `index.json` shapes (normalized to `{ n, rows, meta }`):

1. `columns-v1` as emitted by data-index (`format`, `fields`, `dicts`, `columns`, `slugExceptions`). Expanded to row objects once and cached.
2. `{ n, rows: Row[] }` for fixtures
3. `Row[]`
4. `{ n, index: Row[] }`

`meta.json` should include `{ n, generated }`. Session cache key: `wreckship:expansion:index:` + `meta.generated`. Cache misses, quota errors, and private-mode storage fall through to the network. Failures throw `IndexLoadError` with `code` of `network` | `http` | `parse` | `invalid` | `unsupported`.

Row fields: `slug, name, year|null, yearFrom|null, yearTo|null, yearApprox, date|null, lat, lon, cls, deaths|null, deathsText|null, seaId, precision, periodId, regionId, oceanId`. BCE years are negative. `formatYear(-1200)` is `1200 BCE`. A cross-decade range keeps `year` null and sets `yearFrom`/`yearTo`.

- `deaths: null` and empty / `Unknown` `deathsText` → Unknown
- `deaths: 0` → recorded zero (`deathsKind` = `integer`)
- `deathsText` like `4800-7000` or `100-200` with `deaths: null` → `range`
- other recorded `deathsText` (`470 (est. 1600)`, `1547 (est. 1800)`, `1500 (est.)`, `500+`, `58 (53 children)`) → `text`, shown verbatim, never used numerically

Production `n` is 20938 until the catalogue grows. Load validates `n === rows.length` and `meta.n` when present. Fixture indexes may use a smaller `n`.

## Signatures

```js
loadIndex(): Promise<Index>
getBySlug(index, slug): Row | null
knownDeaths(row): number | null
deathsLabel(row): string
readState(search, schema): object
writeState(state, schema): string
escapeHtml(v): string
escapeAttr(v): string
applyFilters(index, state): Row[]
facetCounts(index, state, opts?): Record<facet, Record<value, number>>
```

### Casualties

- `knownDeaths(row)` returns a finite integer, including `0`. Unknown, ranges, and text return `null`.
- `deathsKind(row)` → `'integer' | 'range' | 'text' | 'unknown'`
- `deathsBounds(row)` → `{ min, max }` for integers and true ranges, else `null`
- `deathsLabel(row)` → `'Unknown'`, `'0'`, `'1,500'`, `'4,800–7,000'`, or the verbatim text figure

Unknown is never labelled or counted as `0`.

### URL state

Whitelist (`URL_KEYS`, stable write order):

`q, yearFrom, yearTo, year, period, cls, deathsMin, deathsMax, deaths, sea, region, ocean, sort, page, ids, a, b, difficulty, challenge`

- `readState` accepts `location.search`, a query string, `URLSearchParams`, or a `URL`.
- Returned object has a null prototype. Keys `__proto__`, `constructor`, `prototype`, and any key outside the schema are dropped.
- Multi-value facets accept commas or repeated keys. Unknown buckets use `unknown`.
- Integers are clamped: years -1200–2149, deaths 0–100000, page 1–10000. Inverted ranges are swapped.
- `writeState` returns a query string without `?`. Default `page=1` is omitted.
- Pass `{ keys: { ... } }` or a field map to restrict a page to a subset of keys. Empty / omitted schema uses `DEFAULT_SCHEMA`.

T2 share links should use `yearFrom` / `yearTo` (published keys). `from` / `to` are not read.

### Filters

`applyFilters(index, state)`:

- AND across facets, OR within a facet
- `yearFrom` / `yearTo` exclude unknown years. A row with a known `yearFrom`/`yearTo` range matches when that range overlaps the filter.
- `year=unknown` selects the unknown-year bucket
- `deathsMin` or `deathsMax` exclude Unknown; ranges match on overlap
- `deathsMin >= 1` excludes Unknown and recorded zero
- `deathsMin = 0` keeps recorded zero and still excludes Unknown
- `deaths=unknown` selects Unknown only (not zero, not ranges, not text)
- `deaths=range` selects true numeric ranges only
- `deaths=text` selects recorded non-range figures only
- `deathsMin` / `deathsMax` exclude Unknown and text
- Does not paginate; UI slices with `page` (50 rows on T1)

`facetCounts` defaults to `excludeSelf: true` (a facet’s counts ignore that facet’s own selection). Unknown buckets are keyed `unknown`. Deaths facet values are `unknown` | `range` | `text` | `known`.

Sort keys: `name`, `-name`, `year`, `-year`, `deaths`, `-deaths`, `slug`. Unknown year/deaths sort last on ascending order.

### Escaping

- `escapeHtml` — text nodes (`& < >`)
- `escapeAttr` — quoted attributes (`& < > " ' \``)
- `safeUrl` — returns `''` for `javascript:`, `data:`, `vbscript:`, `file:`, `blob:`, protocol-relative URLs, and control characters
- `escapeUrlAttr` — `escapeAttr(safeUrl(v))`

Callers still assign with DOM APIs (`textContent`, `setAttribute`). Do not concatenate unescaped catalogue strings into HTML.

## Tests

```bash
node tests/test_expansion_modules.mjs
```

Fixture: `tests/fixtures/expansion/{index,meta,deaths-text}.json` (unknown year, unknown deaths, recorded 0, ranges, text figures, XSS name).
