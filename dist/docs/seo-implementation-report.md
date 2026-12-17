# SEO discovery implementation report

Branch: `cursor/seo-discovery-growth-17ce`  
Author commits: Eshtiaq_Ah `<eshtiaqahmad14@gmail.com>`

## Architecture found

Static vanilla site (no bundler/DB). Netlify headers/redirects. Catalogue in `data/incidents.js` + `emodnet_data.js`. SEO pages from `scripts/generate_wreck_pages.py`. Consent Mode v2 + GTM/GA4 after opt-in.

## Changes by stage

1. **Audit + baseline** — `docs/seo-discovery-audit.md`, `scripts/qa/seo_baseline.mjs`
2. **Aliases** — `data/seo_aliases.json`, ASCII canonical slugs, noindex stubs, Netlify 301s, “Also known as”
3. **Records** — breadcrumbs + BreadcrumbList, What happened, facts table, related incidents, safer coord display
4. **Collections** — allowlisted `/explore/*` hubs + sitemap
5. **Sharing + measurement** — 1200×630 cards, share control, `WreckshipAnalytics.track`, measurement plan
6. **Perf/a11y** — crawlable homepage intro, 404, reduced-motion rotation, Explore nav
7. **Tests** — baseline + `scripts/qa/seo_integrity_test.py`

## Validation

- `node scripts/qa/seo_baseline.mjs` → hard checks PASS, 0 known gaps
- `python3 scripts/qa/seo_integrity_test.py` → alias/related/sitemap/consent assertions PASS

## URLs added / canonicalized

- Canonicals: `/wreck/dona-paz/`, `/wreck/k-141-kursk/`, `/wreck/general-von-steuben/`, `/wreck/dong-fang-zhi-xing/`
- Redirects: `doña-paz`, `kursk`, `kursk-k-141`, `steuben`, `dongfang-zhi-xing`
- New: `/explore/`, category/theme collections, `/404.html`
- Social: `/assets/social/og-*.png`, `/assets/social/wrecks/{slug}.png`

## Data integrity

No speculative catalogue mutations. Alias decisions provenance-reviewed in `seo_aliases.json`. Unnamed/thin rows excluded from SEO ranking.

## Performance

SEO/Explore pages still avoid Three.js. Homepage data payload unchanged (globe still deferred after list boot). Social cards ~5MB static assets, optimized PNGs.

## Analytics events

`record_view`, `map_open_from_record`, `directory_to_record_click`, `share_initiated` (+ helpers for search/filter/on-this-day). Consent-gated; no raw queries/coords.

## 30/60/90 follow-ups

See `docs/measurement-plan.md`. Next: wire remaining globe funnel events in UI handlers, Bing/GSC manual verification, CWV field measurement, restore any high-intent wreck URLs if ranking churn remains a concern, publish on-this-day when calendar matches exist.
