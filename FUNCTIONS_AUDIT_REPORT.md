# Functions Audit Report — Wreckship Cloudflare Pages Functions

**Phase:** 1 — Investigation only  
**Generated:** 2026-12-18  
**Scope:** All Cloudflare Pages Functions in `/functions/`

## 1. Function Inventory and Code Paths

### 1.1 `functions/wreck/[slug].js` — Dynamic Wreck Renderer

**Path:** `functions/wreck/[slug].js`  
**Route:** `GET /wreck/[slug]/`  
**Purpose:** Server-renders full HTML wreck detail page, matching the static `wreck-template.html` structure. Handles slug resolution, alias lookup, shard fetching, and HTML rendering.

**Code path overview:**

| Step | Detail |
|------|--------|
| **1** | Extract raw slug from `params.slug`, normalize via `decodeURIComponent(rawSlug).replace(/\/+$/, '').toLowerCase()` |
| **2** | Fetch `/data/shards/index.json` via `env.ASSETS.fetch()` or global `fetch()`. If `ASSETS` binding is absent, falls back to global `fetch()`. |
| **3** | Parse index JSON. Contains `{ v, generated, base, chunkSize, chunks, total, slugs: {...}, aliases: {...} }`. |
| **4** | **Alias resolution**: if `index.aliases[slug]` exists, use it as `lookupSlug`; otherwise keep original slug. |
| **5** | Lookup `index.slugs[lookupSlug]` → returns `[shardId, recordIndex]`. |
| **6** | If no lookup found → 404. |
| **7** | Fetch shard: `/data/shards/wrecks-{shardId}.json`. Same ASSETS/global fetch dual path. |
| **8** | Parse shard → `shard[recordIndex]` → `wreck` record. |
| **9** | **Slug consistency check**: `!wreck || (wreck.slug && wreck.slug !== lookupSlug) || (!wreck.slug && slugify(wreck.name) !== lookupSlug)` → 404 on mismatch. |
| **10** | Call `renderWreckPage(wreck, lookupSlug, request.url)` → produces complete HTML document. |
| **11** | Return `new Response(html, { headers: { 'content-type': 'text/html;charset=UTF-8', 'cache-control': 'public, max-age=0, must-revalidate; s-maxage=86400', 'x-rendered-by': 'wreckship-function' } })`. |

**Error handling coverage:**
- **Missing `index.json`** → 404 (`notFoundResponse`)
- **`index.json` non-200** → 404
- **Missing shard file** → 404
- **Slug not found in index** → 404
- **Slug mismatch (record.sug ≠ lookupSlug)** → 404
- **Bogus slug (no index entry)** → 404
- **Missing `env.ASSETS`** → uses global `fetch()` (may succeed or throw depending on network)

**Cache headers:** `public, max-age=0, must-revalidate; s-maxage=86400` set on both 200 and 404 responses.

### 1.2 `functions/api/wreck/[slug].js` — GeoJSON/CSV/KML/GPX Exports

**Path:** `functions/api/wreck/[slug].js`  
**Route:** `GET /api/wreck/[slug].[json|csv|kml|gpx]`  
**Purpose:** Returns wreck data in negotiated format. Default `.json` returns a GeoJSON Feature; other extensions produce CSV, KML, or GPX output.

**Code path overview:**

| Step | Detail |
|------|--------|
| **1** | Extract and normalize slug: `decodeURIComponent(rawSlug).replace(/\.(json|csv|kml|gpx)$/i, '').replace(/\/+$/, '').toLowerCase()` |
| **2** | Fetch index via `env.ASSETS.fetch()` or global `fetch()`. Same dual-path as wreck function. |
| **3** | Parse index, resolve aliases (same logic as wreck function). |
| **4** | Lookup `index.slugs[lookupSlug]` → `[shardId, recordIndex]`. If not found → 404 JSON `{error: 'Wreck not found'}`. |
| **5** | Fetch shard: `/data/shards/wrecks-{shardId}.json`. |
| **6** | Validate record → same slug consistency check as wreck function. If mismatch → 404 JSON. |
| **7** | Build GeoJSON Feature object with `geometry: Point [lon, lat]` and `properties`. |
| **8** | Determine output format from request extension: `.json` (default), `.csv`, `.kml`, `.gpx`. |
| **9** | **Format routing**:<br>• `.json` → `jsonResponse(feature, 200)` with headers `access-control-allow-origin: *`, `cache-control: public, max-age=3600, s-maxage=86400`<br>• `.csv` → CSV row with header, `content-type: text/csv`, `content-disposition: attachment; filename="..."`, `access-control-allow-origin: *`<br>• `.kml` → KML document, `content-type: application/vnd.google-earth.kml+xml`<br>• `.gpx` → GPX XML, `content-type: application/gpx+xml`<br>All export formats also set `access-control-allow-origin: *`. |
| **10** | Return `new Response(...)` with format-specific headers and body. |

**Error handling coverage:**
- **Missing index / index non-200** → 404 JSON `{error: 'Not found'}`
- **Slug not found** → 404 JSON `{error: 'Wreck not found'}`
- **Shard missing / non-200** → 404 JSON
- **Slug mismatch** → 404 JSON `{error: 'Wreck not found'}`

### 1.3 `functions/health.js` — Health Check

**Path:** `functions/health.js`  
**Route:** `GET /health`  
**Purpose:** Returns basic status for smoke tests. Reports total wreck count and service metadata.

**Code path overview:**
1. Initialize `wrecks = 20930` (hardcoded default).
2. Attempt to fetch `/data/shards/index.json`. If successful, compute `wrecks = Object.keys(index.slugs || index).length`.
3. Return JSON: `{ ok: true, wrecks, ts: <ISO>, version: '1.0.0', service: 'wreckship-functions' }`.
4. Headers: `content-type: application/json`, `cache-control: no-cache, no-store, must-revalidate`, `access-control-allow-origin: *`.

**Fix note (commit `0d59c9c7`):** Previously read `Object.keys(index)` (top-level keys), which overcounted. Fixed to read `Object.keys(index.slugs || index).length` to count only actual slug entries.

---

## 2. Error Handling Coverage

### 2.1 Verified error paths (via test harness + dist integrity checks)

| Error scenario | `functions/wreck/[slug].js` | `functions/api/wreck/[slug].js` |
|---|---|---|
| Missing `index.json` | 404 HTML (`notFoundResponse`) | 404 JSON `{error: 'Not found'}` |
| Bogus slug (not in index) | 404 HTML | 404 JSON |
| Alias resolves to valid target | 200 renders target slug content (no 3xx redirect) | 200 resolves `properties.slug` to target, but `canonicalUrl` uses **requested** slug |
| Alias target `kursk` → `k-141-kursk` | Works; renders K-141-Kursk page | Works; `properties.slug` = `k-141-kursk`, `canonicalUrl` = `/wreck/kursk/` (uses original slug) |
| Shard file missing | 404 HTML | 404 JSON |
| Shard file non-200 | 404 HTML | 404 JSON |
| Slug consistency mismatch (record.slug ≠ lookupSlug) | 404 HTML | 404 JSON |
| Malformed `%` in URL (e.g. `titanic%`) | **CRASH** → `URIError: URI malformed` (uncaught) | **CRASH** → depends on where `decodeURIComponent` lands |
| `decodeURIComponent` throws | Not handled → 500 error | Not handled → 500 error |

### 2.2 Critical gaps

1. **`decodeURIComponent` not wrapped**: If a URL contains `%` not followed by two hex digits (e.g. `titanic%`, `%E0%A4`), the function throws `URIError` and returns a 500 instead of a graceful 404. The fix is to wrap the decode in a try/catch and fall back to the raw param.

2. **XSS surface in rendered HTML**: The `renderWreckPage` function interpolates record fields (`name`, `desc`, `src`) directly into HTML without escaping. The test confirms:
   - Raw `<script>` tags appear in output if `desc` or `src` contain them
   - Raw HTML tags (`<b>`) appear in output
   - Meta description tag may be prematurely terminated by unescaped quotes
   - JSON-LD schema parsing succeeded in the test only because of `JSON.stringify(schema, null, 2).replace(/</g, '\\u003c')`, but raw HTML attributes (e.g. `data-attributes`) could still break.

3. **API `canonicalUrl` uses requested slug**: In `functions/api/wreck/[slug].js`, line 118: `const canonicalUrl = \`https://wrechship.pages.dev/wreck/${slug}/\`` uses the original user-supplied slug (before alias resolution). This means for alias `kursk` → `k-141-kursk`, the API returns `canonicalUrl: https://wrechship.pages.dev/wreck/kursk/` even though the record's canonical identity is `k-141-kursk`. The wreck function (`functions/wreck/[slug].js`) correctly uses `lookupSlug` for the canonical URL, but the API does not.

### 2.3 CORS coverage

| Endpoint | `access-control-allow-origin` |
|---|---|
| `functions/wreck/[slug].js` (HTML) | `x-rendered-by` only — **no CORS headers** (expected for HTML page) |
| `functions/api/wreck/[slug].json` | `*` (all formats: json, csv, kml, gpx) |
| `functions/health.js` | `*` |
| Static `/wreck/` routes (via dist) | Not applicable — served from static assets |

All API exports include `access-control-allow-origin: *`, enabling cross-origin consumption from web, mobile, or GIS clients.

---

## 3. Caching Strategy

| File type | Cache header | Duration | Notes |
|---|---|---|---|
| Wreck HTML (`functions/wreck/[slug].js`) | `public, max-age=0, must-revalidate; s-maxage=86400` | 24 hours (s-maxage) + no-store for private | Browser and CDN cache for 24h; must-revalidate on each request |
| API GeoJSON (`functions/api/wreck/[slug].json`) | `public, max-age=3600, s-maxage=86400` | 1 hour browser / 24h CDN | Short browser cache; suitable for frequently updated data |
| API CSV/KML/GPX exports | `public, max-age=3600, s-maxage=86400` | 1 hour browser / 24h CDN | Same as JSON |
| Health endpoint (`functions/health.js`) | `no-cache, no-store, must-revalidate` | No caching | Correct for a smoke test endpoint |

**Strategy rationale:** Wreck detail pages are relatively static once the shard data is ingested; 24h caching reduces ASSET fetch latency. Export formats have shorter browser cache (1h) because clients may need fresh data for analysis. Health check must always be fresh.

---

## 4. Compatibility with Shard Index Structure

### 4.1 Index JSON schema

```
{
  "v": "1",
  "generated": "2026-12-18T00:00:00Z",
  "base": "https://wrechship.pages.dev",
  "chunkSize": 750,
  "chunks": 28,
  "total": 20930,
  "slugs": { "<slug>": [shardId, recordIndex], ... },      // 20,930 entries
  "aliases": { "<request-slug>": "<canonical-slug>", ... } // 5 entries
}
```

### 4.2 Shard files

- 28 files: `wrecks-0.json` through `wrecks-27.json`
- Each shard is a **JSON array** of wreck records
- `chunkSize = 750`, `chunks = 28`, `total = 20930` (750 × 28 = 21,000, but actual total is 20,930 — last shard has fewer records)
- Every record carries a `slug` field and optionally `rel` (related wrecks array)
- All 28 shard files present in `dist/data/shards/`; 0 missing

### 4.3 Backward compatibility risks

| Change type | Risk assessment |
|---|---|
| **Adding new shard** (e.g. `wrecks-28.json`) | Low risk — new chunk index automatically; existing lookups unchanged. Must ensure `chunks` and `chunkSize` are updated in `index.json`. |
| **Removing shards** | High risk — any record whose `[shardId, recordIndex]` points to a removed shard will 404. Would require re-indexing all slugs. |
| **Changing `chunkSize`** | Medium risk — offsets within shards shift; would break all existing `[shardId, recordIndex]` mappings. Would require full re-export of `index.json`. |
| **Adding new fields to records** | Low risk — function only reads fields it knows (`name`, `date`, `lat`, `lon`, `cls`, `deaths`, `sea`, `precision`, `desc`, `src`, `slug`, `rel`). Extra fields are ignored. |
| **Removing `slug` field from records** | Critical — the consistency check at line 369 of `wreck/[slug].js` and line 99 of `api/[slug].js` would fail. Currently verified: all 20,930 records carry `slug`. |
| **Changing alias format** | Low risk — aliases are simple string mappings. No structural dependency beyond key lookup. |
| **Changing `total` count in index** | Low risk — only used for informational display; code reads actual `slugs` object length. |

---

## 5. Risks of Any Changes to Shard Format

Any modification to the shard format or index structure requires re-verification of the following:

1. **All 20,930 slug lookups** must still resolve to valid `[shardId, recordIndex]` pairs.
2. **Every record's `slug` field** must exactly match the slug key under which it was looked up (case-sensitive, after lowercase normalization).
3. **Alias map** must remain bijective: each alias points to exactly one canonical slug, and each canonical slug has at most one alias entry.
4. **SHA-256 hash generation** (`hashName` in `wreck/[slug].js`, line 36-40) uses `TextEncoder + crypto.subtle.digest('SHA-256')`. If the runtime environment changes (e.g. Workers runtime upgrade), the first 8 hex chars of the hash must still match what the function generates, or Wikidata EntityData links will break.
5. **`TextEncoder` availability**: Both Cloudflare Workers and Cloudflare Pages Functions support `crypto.subtle.digest` and `TextEncoder`. If targeting a different runtime, verify compatibility.
6. **`crypto` globalsecurity**: The `hashName` function is defined inside the module scope and called during page render. It is not hoisted; ensure it remains in scope.

---

## 6. Preservation Requirements

If changes are ever made to the functions or shard format, the following must be preserved:

| Requirement | Why it matters |
|---|---|
| **`cache-control: public, max-age=0, must-revalidate; s-maxage=86400`** on wreck HTML | SEO and CDN caching behavior; changing this could cause stale pages or excessive re-renders. |
| **`cache-control: public, max-age=3600, s-maxage=86400`** on API exports | External clients (leaflet, QGIS, custom apps) rely on this TTL for data freshness. |
| **`access-control-allow-origin: *`** on all API endpoints | CORS policy; removing it would break JavaScript fetch from `wrechship.pages.dev` and third-party embeds. |
| **SHA-256 first-8-hex Wikidata hash link** | The `/w/special:EntityData/<hash>` link is the canonical Wikidata lookup. If hash generation changes, all existing bookmarks and external references break. |
| **Canonical domain hard-coded as `https://wrechship.pages.dev`** (line 91 of `wreck/[slug].js`, line 118 of `api/[slug].js`) | If the domain changes, every rendered page and API response needs updating. |
| **Error page `cache-control` matches 200** (`public, max-age=0, must-revalidate; s-maxage=86400`) | 404 pages should be cached the same way as valid pages to avoid mixed-cache issues. |
| **`x-rendered-by: wreckship-function`** header | Internal tracing/monitoring. Not user-visible but useful for debugging. |
| **`notFoundResponse` HTML structure** | The 404 page references `/assets/assets/system.css`, `/assets/assets/ui/cards.css`, etc. These asset paths must remain valid in the Cloudflare Pages deployment. |
| **`env.ASSETS` binding pattern** (dual: `env.ASSETS ? env.ASSETS.fetch : fetch`) | The Pages Functions runtime provides `env.ASSETS` for asset serving; falling back to global `fetch` is a compatibility layer. Both paths must remain functional. |
| **`health.js` default wreck count 20930** and fallback logic | The health endpoint is used by monitoring and CI. The default must remain accurate if the index is temporarily unavailable. |
