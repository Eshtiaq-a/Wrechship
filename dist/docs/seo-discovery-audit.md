# SEO / discovery architecture audit

Baseline for organic discovery work. Static site; no application database.

## Stack and deploy

| Area | Finding |
| --- | --- |
| Framework | Vanilla HTML/CSS/JS. No bundler, no `package.json`. |
| Hosting | Netlify/Vercel-style static hosting (`netlify.toml`, `_headers`). |
| Routing | Filesystem routes: `/`, `/wrecks/`, `/wreck/{slug}/`, `/about/`, etc. HTML→pretty-URL `301` redirects in `netlify.toml`. |
| Source data | `data/incidents.js` (`INCIDENTS`) + `emodnet_data.js` (`EMODNET_INCIDENTS`). |
| Runtime normalize | `worker.js` dedupes/filters for the globe; does not rewrite source files. |
| Page generation | `scripts/generate_wreck_pages.py` (+ `scripts/incidents_io.mjs`) builds top-N SEO pages, `/wrecks/`, `sitemap.xml`. |
| Ingest | Python scripts + GitHub Actions (`ingest-wikidata.yml`, `auto-ingest-new-wrecks.yml`). |
| Tests | Browser QA: `scripts/qa/tests.html`, `scripts/qa/validate_data.html` (blocked from public via Netlify redirects). No CI lint/typecheck. |
| Analytics | Consent Mode v2 + GTM/`G-9R3LR5SSL3`. Tags boot only after `analytics_storage=granted` (`cookie-consent.js` → `analytics.js`). Ads denied. |
| Storage | None beyond static files + localStorage consent key. |

## SEO generation today

- **Canonicals:** self-referencing on homepage, `/wrecks/`, and each `/wreck/{slug}/`.
- **Titles/descriptions:** template-generated; unique titles observed across 200 wreck pages.
- **JSON-LD:** `Article` + nested `Ship` + `Place`/`GeoCoordinates` on records; homepage has `WebSite`/`WebApplication`. No `BreadcrumbList`.
- **OG/Twitter:** present but `og:image` / `twitter:image` point at `/favicon.png` (misnamed JPEG ~1024×1024, ~385KB — not a 1200×630 card).
- **Sitemap:** 207 URLs (7 static + 200 wrecks). `lastmod` set to generator run date (`TODAY`), not source-record change dates.
- **robots.txt:** allows site; disallows `/data/incoming/`; sitemap absolute URL.
- **Slugs:** `slugify()` strips vessel prefixes and punctuation; collision suffix `-2`. Unicode (e.g. `doña-paz`) kept when present in the name.

## Indexable IA gaps

- `/wrecks/` is a single 200-item ordered list (no pagination/segments, no category/theme hubs).
- No thematic, wartime, category, or “on this day” collection pages.
- Record pages lack visual + JSON-LD breadcrumbs, related-incident modules, and field uncertainty callouts beyond a global disclaimer.
- Homepage is JS-heavy globe; meta description exists, but little crawlable body copy / Explore links for bots without JS.
- No custom `404.html`.

## Alias / duplicate candidates (provenance inspected; not merged in this audit)

| Cluster | Pages / records | Notes |
| --- | --- | --- |
| Doña Paz | `/wreck/doña-paz/` vs `/wreck/dona-paz/` | Same date (1987-12-20), same casualty figure; slightly different lat/lon and sources. **Same incident, ASCII vs ñ alias.** Prefer Unicode/canonical Wikipedia entity `MV Doña Paz`. |
| Kursk | `/wreck/k-141-kursk/`, `/wreck/kursk-k-141/`, `/wreck/kursk/` | First two share Kursk submarine disaster sources/date/coords (~same). Third (“Kursk”, cls cargo, deaths Unknown, year `2000`) is a weaker/misclassified duplicate of the same sinking — not a distinct cargo wreck. |
| Steuben | catalogue has `SS General von Steuben`, `General von Steuben`, `Steuben` | Same WWII sinking; SEO pages include overlapping aliases. |
| USS Arizona | two catalogue rows (same Pearl Harbor event; one richer) + unrelated `Arizona 1981` cargo leak | Keep Arizona 1981 distinct; consolidate Pearl Harbor aliases carefully. |

Do **not** merge on name similarity alone. Stage 2 encodes verified alias → canonical redirects in `data/seo_aliases.json`, regenerates ASCII-folded canonical slugs, writes `noindex` redirect stubs, Netlify `301`s, sitemap exclusion of aliases, and visible “Also known as” on the canonical record.

## Performance / CWV risks

| Surface | Risk |
| --- | --- |
| Homepage | Loads `data/incidents.js` (~1.3MB) + `emodnet_data.js` (~436KB) + deferred Three.js from CDN + Earth/Moon textures. Large JS parse before interactivity. |
| `/wrecks/`, `/wreck/*/` | Light HTML + `pages.css` + fonts + consent/analytics scripts. **No Three.js** (good). Still pull Google Fonts + consent JS. |
| Social image | Oversized favicon-as-OG image hurts share previews and LCP-ish share crawlers. |
| Globe | Already deferred until after list boot; keep SEO pages free of map-only JS. |

## Accessibility snapshot

- Skip link + semantic header/nav on static pages.
- Homepage is canvas-first; keyboard list/search exists but 3D picking is pointer-oriented.
- No sitewide `prefers-reduced-motion` audit completed in this pass.

## Privacy / measurement

- Consent defaults to denied; banner required before analytics tags load.
- No product event taxonomy yet (`record_view`, `map_open_from_record`, etc.).
- Consent UI copy mentions “vessel searches”; ensure future events never send raw query text.

## Baseline metrics to capture (manual GSC/Bing)

Indexed pages, impressions, CTR, non-branded organic landing share, record→map click rate, CWV for `/`, `/wrecks/`, sample `/wreck/{slug}/`. Review at 30/60/90 days after collections + sharing cards ship.

## Stage map

1. This audit + SEO baseline checker.
2. Verified alias canonicalization + redirects.
3. Record metadata / breadcrumbs / related incidents.
4. Allowlisted discovery collections.
5. Sharing cards + consent-gated events.
6. Indexable-page / globe loading perf.
7. Expanded automated coverage.
