# T5 embed security

Owner: Integration. T5 implements `embeds/map.js` and the `wreck-card.js` fix. Do not weaken `X-Frame-Options: DENY` or CSP `frame-ancestors 'none'`.

## What `/embeds/map.js` may do

Ship a classic script widget. The host page loads `https://www.wreckship.me/embeds/map.js` and mounts a map in the host DOM.

Allowed:
- Read public catalogue JSON and `/api/wreck/<slug>.json` with a simple `GET` (no custom request headers, no credentials).
- Draw points on canvas or inline SVG.
- Show attribution and a back-link to `https://www.wreckship.me/wreck/<slug>/` or `/shipwreck-map/`.
- Read config from `data-*` attributes or the script URL.

Not allowed:
- An iframe of any Wreckship page. `X-Frame-Options: DENY` stays.
- Third-party tile, geocoder, or map-SDK hosts.
- `eval`, `new Function`, or unescaped catalogue strings in HTML.
- `incidents.js`, shards, `wrecks_combined.json`, or `globe-slim.json` as the embed census.
- Treating missing casualties as `0`. Unknown stays Unknown. Recorded ranges and text figures stay non-numeric.

`/embeds/wreck-card.js` stays a script widget under the same rules.

## CORS

Static `/data/expansion/*` is public read-only catalogue data. `_headers` now sets:

```
Access-Control-Allow-Origin: *
```

on `/data/expansion/*`, including `/data/expansion/index.json` and `/data/expansion/meta.json`. No `Access-Control-Allow-Credentials`. The widget must use a simple GET so the browser does not preflight.

`/api/wreck/<slug>.json` already returns `access-control-allow-origin: *`. Do not add that header to HTML responses. `functions/_security-headers.js` stays unchanged: it is the CSP and frame helper for Functions, and the wreck API already sets CORS on its own responses.

A slim embed JSON is allowed later at `/data/expansion/embed.json` under the same CORS rule. Until that file exists, the widget may read `index.json`. Prefer the slim file for third-party pages: the production index is 1,706,523 bytes raw and 311,627 bytes gzip.

## CSP

First-party pages keep the current CSP. Do not add tile hosts to `connect-src` or `img-src`.

A third-party host page is governed by its own CSP. That host must allow `script-src` and `connect-src` for `https://www.wreckship.me`. Wreckship cannot relax the host page.

The widget must not inject a frame, and must not ask Integration to add `frame-src` hosts.

## Tile-free map

No third-party tiles.

Preferred coastline: Natural Earth 110m. Natural Earth is public domain. Integration accepts one simplified coastline file under `data/geo/` or `dist/data/expansion/`, drawn on canvas. Credit is optional.

Fallback, if the coastline file is not shipped: equirectangular canvas projection of catalogue `lat`/`lon` only. No basemap image.

Do not call OpenStreetMap, Mapbox, Google, or any other tile host.

## Size budget

- Programme `dist/` stays under 18,000 files. Current integration build is 7,684. T5 adds the map script, and at most one coastline file.
- `embeds/map.js` ≤ 20 KB gzip.
- Coastline file ≤ 250 KB raw.
- Do not add per-wreck embed HTML pages.
- Cache the chosen JSON in memory for the page lifetime. Do not refetch the full index on every marker hover.

## `wreck-card.js` fix

Current bug: the card fetches `https://www.wreckship.me/api/wrecks/<slug>`. That route does not exist.

Required fetch:

```
https://www.wreckship.me/api/wreck/<encodeURIComponent(slug)>.json
```

The JSON body is a GeoJSON Feature. Read:
- `properties.name`
- `properties.date`
- `properties.category` (not `cls`)
- `properties.bodyOfWater` (not `sea`)
- `properties.casualties` (`null` means Unknown, never `0`)
- `properties.canonicalUrl`

Escape every catalogue string before it enters HTML. The current `innerHTML` path is not safe for untrusted names. Link with `rel="noopener"`.

## Header change in this note

`_headers` adds `Access-Control-Allow-Origin: *` for `/data/expansion/*` only. CSP, HSTS, and `X-Frame-Options: DENY` are unchanged.
