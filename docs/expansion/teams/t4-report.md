# T4 Compare — team report

Role: T4 dev / team lead  
Branch: `expansion/t4-dev` (requested `expansion/t4/dev`; Git cannot store both `expansion/t4` and `expansion/t4/dev`)  
Base: `expansion/t4`  
Commit: `33734d7b5327341ca5dc31c6fc7a0c463ee59e46`  
PR: https://github.com/Eshtiaq-a/Wrechship/pull/14

## Files changed

- `compare/index.html` — upgraded in place
- `assets/expansion/features/compare/**` — query, URL, UI, boot, format, CSS
- `docs/expansion/contracts/t4-query.md`
- `docs/expansion/teams/t4-report.md`
- `tests/expansion/t4/*.test.mjs`
- `tests/expansion/t4/fixtures/index.json` and `meta.json` (tests only; not deployed)

## Contracts used

- `compareQuery(index, ids) -> { rows, missing, distances, charts }`
- Shared `deathsKind`: `integer | range | text | unknown`
- Index `columns-v1` plus `meta.json` label tables from PR #13
- Shared formatter contract: `formatNumber`, `formatYear`, `formatDate`, `formatRange`
- URL keys `ids`, `a`, `b`
- Homepage palette and classes from `index.html` / `system.css` / `cards.css` until the design-system tokens land

## What changed vs the old page

The old page compared exactly two wrecks from `wrecks_combined.json` (5,603 rows), treated Unknown deaths as 0 in charts, crowned winners from those zeros, wrote `slugify(name)` into `?a=&b=`, and injected wreck fields with `innerHTML`.

The upgraded page:

- Loads `/data/expansion/index.json` and `/data/expansion/meta.json`. It never fetches a test fixture.
- Compares 2–6 wrecks
- Keeps `?a=&b=` and adds `?ids=`
- Resolves wreck-page slugs (`titanic`) and legacy name slugs (`rms-titanic`)
- Shows Unknown casualties with an Unknown badge; ranges stay ranges; text figures stay verbatim; recorded 0 stays 0
- Restores Haversine great-circle distance in km and nautical miles for every pair, with a precision caveat when either record is not exact
- Restores casualty and year charts with known values only: integer bars, range bars, text labels, Unknown slots with no bar
- Formats counts with thousands separators (`1,500`, `4,800–7,000`)
- Shows catalogue dates unchanged (`1912-04-15`, `9 December 1971`)
- Shows human labels from the meta tables (`North Atlantic, off Newfoundland`, `Atlantic Ocean`, `Europe (derived)`)
- Highlights a higher casualty count only when every compared value is a known integer
- Marks region/ocean Derived; country only if labelled derived, otherwise Unavailable
- Cause/conflict Unavailable; significance only from notable/deadliest membership
- Links each wreck to `/wreck/<slug>/`
- Accessible combobox search
- Table at 1440; stacked cards at 390
- Builds result DOM with `textContent` / `createElement`
- Uses homepage colours, surfaces, type, and radii for the table and cards

## Fixture move

`fixture-index.json` no longer lives under `assets/`. Tests read `tests/expansion/t4/fixtures/`. Runtime `compat.js` fetches only `/data/expansion/meta.json` and `/data/expansion/index.json`. Chrome smoke asserts the page never requests a URL containing `fixture`.

## Header / nav / footer

The compare page keeps the original `/compare/` header, nav destinations, and footer markup:

```html
<header class="site-header">
  <a href="/" class="brand"><span class="dot"></span>WRECKSHIP</a>
  <nav aria-label="Main Navigation">Home Globe Wrecks Explore API About</nav>
</header>
```

`/deadliest/` uses a different header (`brand-group` + `ul.site-nav` and different destinations). Changing compare to that markup would drop API/About and add Deadliest/Map. The original compare nav was already underlined because `pages.css` styles `.site-nav a`, not bare `nav a`. `page.css` now gives those original links the same no-underline, wrapping treatment.

Before/after 390px header shots:

- `/opt/cursor/artifacts/t4-compare-390-header-before.png`
- `/opt/cursor/artifacts/t4-compare-390-header-after.png`

## SEO preservation

Original `/compare/` on `expansion/t4` vs this branch.

### `<head>` tags

| Tag | Before | After |
|---|---|---|
| charset UTF-8 | present | present |
| viewport | present | present |
| `<title>` Compare Shipwrecks Side by Side \| Wreckship | present | present, unchanged |
| meta description | two wrecks, great-circle distance | updated: two to six wrecks, great-circle distance, visual charts, Unknown stays Unknown |
| meta keywords | present | present, unchanged |
| canonical `https://www.wreckship.me/compare/` | present | present, unchanged |
| robots index,follow,max-image-preview:large | present | present, unchanged |
| og:type, site_name, locale, url, title, image, width, height, alt | present | present |
| og:description | same old two-wreck / great-circle text | updated with the meta description |
| twitter:card, title, image | present | present |
| twitter:description | same old text | updated with the meta description |
| favicon `/favicon.png` | present | present |
| Google fonts link | present | present, plus Funnel faces used by the homepage |
| `/pages.css` | present | present |
| inline compare CSS | ~900 lines in `<style>` | moved to `page.css`; not indexable copy |

### JSON-LD

Before: one `@graph` with `WebPage` (`https://www.wreckship.me/compare/#page`) and `BreadcrumbList` (Home → Compare Shipwrecks).  
After: same `@graph`, same URLs and names. The `WebPage` description matches the updated meta description.

No FAQPage block existed before or after.

### Indexable text

| Section | Before | After |
|---|---|---|
| H1 Compare Shipwrecks | present | present |
| Hero subtitle | two wrecks, visual charts | two to six wrecks, visual charts, great-circle distance, Unknown stays Unknown |
| Guide H2 How Side-by-Side Shipwreck Comparison Works | present | present |
| Guide intro | two wrecks, bar charts, Haversine km | full-catalogue search, charts, Haversine km and nmi, `?a=&b=` and `?ids=`, Unknown never treated as zero |
| Shareable URL paragraph | `?a=&b=` | kept, plus `?ids=` |
| H3 Key Metrics Compared + metrics table | date, casualties, class, location/distance, primary sources | date, casualties, class, location/distance, dossier links. Source lists are not on the upgraded page. |
| H3 Continue Exploring | wrecks, explore, globe, API links | present, same links |
| Empty-state H2 | Select two shipwrecks | Select at least two shipwrecks (runtime UI) |

## Visual reference

The owner asked for the homepage look. `page.css` is structural. Surfaces use `.card`, buttons use `.btn`, badges use `.badge`, and colours come from the homepage `--p-*` values (`#0a0d14`, `#131824`, `#e9edf3`, `#8891a1`, `#5ab9fc`). No new colour values were added. When the design-system tokens merge, those `--p-*` assignments can be swapped.

Homepage next to compare:

- `/opt/cursor/artifacts/t4-homepage-1440.png`
- `/opt/cursor/artifacts/t4-compare-1440-titanic-bismarck.png`
- `/opt/cursor/artifacts/t4-homepage-390.png`
- `/opt/cursor/artifacts/t4-compare-390-cards.png`

## URL compatibility proof

- Parse `?a=titanic&b=bismarck` → `titanic`, `bismarck`
- Parse `?a=rms-titanic&b=bismarck` → `/wreck/titanic/`
- Parse `?ids=titanic,lusitania,estonia` → three columns
- Write two wrecks as `?a=&b=`; write three as `?ids=`

## Tests run + results

```
node --test tests/expansion/                 # Node 20 discovers the *.test.mjs files
node --test tests/expansion/**/*.test.mjs    # 22 passed (15 query + 5 URL + 2 Chrome)
```

On this VM (Node 24) the directory form does not recurse; the glob runs the same files.

Screenshots:

- `/opt/cursor/artifacts/t4-compare-1440-titanic-bismarck.png`
- `/opt/cursor/artifacts/t4-compare-1440-three.png`
- `/opt/cursor/artifacts/t4-compare-1440-unknown.png`
- `/opt/cursor/artifacts/t4-compare-1440-distance-charts.png`
- `/opt/cursor/artifacts/t4-compare-1440-unknown-charts.png`
- `/opt/cursor/artifacts/t4-compare-390-cards.png`
- `/opt/cursor/artifacts/t4-compare-390-distance-charts.png`
- `/opt/cursor/artifacts/t4-compare-390-header-before.png`
- `/opt/cursor/artifacts/t4-compare-390-header-after.png`
- `/opt/cursor/artifacts/t4-homepage-1440.png`
- `/opt/cursor/artifacts/t4-homepage-390.png`

Catalogue SHA-256 unchanged: `1657f9cd9412ddebbc75b0e8e9f61c1695ddba4bde943535cd8aa258a20cd1dd`

## Known limitations

- Shared index, shared JS, UI kit, and design-system tokens are not merged yet. Compare uses homepage values now.
- Significance and derived country appear only when the index row carries those flags.
- Titanic’s derived region is Unknown because longitude −49.9469 sits outside the PR #13 north-america box.
- Git cannot store both `expansion/t4` and `expansion/t4/dev`. This work stays on `expansion/t4-dev`.

## Handoff to lead

Review fixes are on `expansion/t4-dev`. After shared PRs land, merge `expansion/integration` and swap homepage `--p-*` values for the published tokens.
