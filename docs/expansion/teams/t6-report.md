# T6 Statistics Observatory report

Role: T6 UI+test (`expansion/t6-ui`)
Route: `/stats/`
Contracts: `stats-schema.json`, `t6-query.md`, `ui-kit.md`, `js-api.md`

## Change requests (Integration-owned)

1. Copy `stats/` in `scripts/build.mjs` page list so `/stats/` ships in `dist/`.
2. Add `/stats/` to sitemap sources.
3. Optional homepage/nav link to `/stats/` on `index.html`.

Until (1) lands, local smoke copies `stats/` into `dist/` after `npm run build`.

## Honesty

Deaths kinds: integer 248 (20 zeros) + range 8 + text 5 + unknown 20,677. Integer sum 209,222. Text figures link to `/discover/?deaths=text`. Cause, conflict, and country stay Unavailable.
