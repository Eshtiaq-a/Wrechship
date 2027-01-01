# T5 embeds report

Owner: T5 builder (`expansion/t5-dev` → `expansion/t5`).

## Shipped

- `/shipwreck-map/` keeps its URL, canonical, and existing SEO copy. Adds a tile-free canvas map, shared URL filters, hover card, precision labels, visible-wreck table, and an embed snippet panel.
- `/embeds/map.js` is a classic script widget. No iframe. No tiles. No eval.
- `/embeds/wreck-card.js` fetches `/api/wreck/<slug>.json`. Unknown casualties stay Unknown.
- Coastline: `data/expansion/ne-110m-coastline.json` (Natural Earth 110m, public domain).
- Docs: `/embeds/` explains the map snippet and the card.

## Security

Follows `docs/expansion/T5-SECURITY.md`. `X-Frame-Options: DENY` is unchanged. Catalogue strings in widgets go through `textContent`.

## Tests

`node --test tests/expansion/t5/*.test.mjs` plus `npm run test:globe-smoke`.
