# Shared infrastructure

Read `AGENT-BRIEF-TEMPLATE.md` and `OWNERSHIP.md` first. Shared foundation owners: data-index, shared-JS, design-system.

## Index

Do not use `incidents.js`, shards, `wrecks_combined.json` (5,603), or `globe-slim.json` (22,962, includes EMODnet) as the expansion census.

`scripts/generate_expansion_index.py` reads the catalogue + shard slugs and writes:

- `dist/data/expansion/index.json`
- `dist/data/expansion/meta.json`

`scripts/generate_expansion_stats.py` writes `stats-summary.json` and `.csv`.

Row: slug from shard index; `year`/`deaths` null if unknown; recorded `0` stays `0`; derived period/region/ocean null if undecidable. No `desc`/`src` in the hot index.

Budget: index ≤ 1.8 MB raw / ≤ 450 KB gzip. Prototype was ~411–462 KB gzip. Lazy-load only on expansion pages. Cache in `sessionStorage` by `meta.generated`.

Natural Earth 110m is accepted for the T5 tile-free map (`docs/expansion/T5-SECURITY.md`). It is public domain. Ocean and country fields on the catalogue index stay named-`sea` or Unknown; country stays the seven `/places/` hubs.

## JS (`assets/expansion/`)

`data.js`, `url-state.js`, `escape.js`, `facets.js`, `format.js`. Signatures in `OWNERSHIP.md`. `knownDeaths()` returns `null` for Unknown.

## UI

Hub pages keep `pages.css` tokens (`--bg #0a0b10`, `--accent #4fa8ff`, `--ferry #2dd4bf`). Expansion pages follow the homepage taste-skill theme (`#0a0d14`, `#5ab9fc`, Funnel) via homepage CSS plus `assets/expansion/expansion.css` and optional `ui-kit.js`. Do not restyle the homepage itself.

## Build / SEO

Only Integration edits `build.mjs`, sitemaps, `index.html` nav/footer, `_headers`. Canonical `https://www.wreckship.me/<route>/`. JSON-LD only for honest CollectionPage/WebPage. Filter query strings are not sitemap URLs.

## File budget

Baseline `dist/` 7,673. Programme adds ≤ 50 files. Projected ≈ 7,723. No per-year/country/wreck expansion pages. T3 ships 6 HTML files. Re-measure after every integration merge.

## Tests

Keep the baseline roster green (`PROGRESS.md`). Add `tests/test_expansion_index.py`, `tests/test_expansion_modules.mjs`, and per-team `tests/expansion/<team>/`. Honesty tests: Unknown year/deaths excluded from ranges and sums; recorded 0 stays 0; compare does not crown Unknown casualties.

Playwright is optional. Chrome exists at `/usr/local/bin/google-chrome`. Until Playwright is a locked devDependency, QA uses Node tests + headless Chrome at 1440 and 390.
