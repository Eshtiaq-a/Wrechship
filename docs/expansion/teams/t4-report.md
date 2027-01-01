# T4 Compare — team report

Role: T4 dev / team lead  
Branch: `expansion/t4-dev` (requested `expansion/t4/dev`; Git cannot store both `expansion/t4` and `expansion/t4/dev`)  
Base: `expansion/integration` (`3bc769fb7`)  
Commit: `f15bb0f491bc14a36a387c25e4a099738bf33d6f`  
PR: https://github.com/Eshtiaq-a/Wrechship/pull/14

## Files changed

- `compare/index.html` — upgraded in place
- `assets/expansion/features/compare/**` — query, URL, UI, boot, CSS, phase-1 fixture
- `docs/expansion/contracts/t4-query.md`
- `docs/expansion/teams/t4-report.md`
- `tests/expansion/t4/dev_compare_query.mjs`
- `tests/expansion/t4/dev_url_compat.mjs`
- `tests/expansion/t4/dev_chrome_smoke.mjs`

## Contracts used

- `compareQuery(index, ids) -> { rows, missing }`
- Index row fields from `OWNERSHIP.md`
- URL keys `ids`, `a`, `b`
- Data modules receive decoded ids and do not parse `location.search`
- Shared `loadIndex` / `escapeHtml` used when those modules exist; otherwise T4 compat stubs

## What changed vs the old page

The old page compared exactly two wrecks from `wrecks_combined.json` (5,603 rows), treated Unknown deaths as 0 in charts, crowned winners from those zeros, wrote `slugify(name)` into `?a=&b=`, and injected wreck fields with `innerHTML`.

The upgraded page:

- Loads `/data/expansion/index.json` (full catalogue index; fixture used until shared data-index lands)
- Compares 2–6 wrecks
- Keeps `?a=&b=` and adds `?ids=`
- Resolves wreck-page slugs (`titanic`) and legacy name slugs (`rms-titanic`)
- Shows Unknown casualties with an Unknown badge; ranges stay ranges; recorded 0 stays 0
- Highlights a higher casualty count only when every compared value is a known integer
- Marks region/ocean Derived; country only if labelled derived, otherwise Unavailable
- Cause/conflict Unavailable; significance only from notable/deadliest membership
- Links each wreck to `/wreck/<slug>/`
- Accessible combobox search
- Table at 1440; stacked cards at 390
- Preserves canonical `https://www.wreckship.me/compare/` and existing SEO tags
- Builds result DOM with `textContent` / `createElement`

## URL compatibility proof

- Parse `?a=titanic&b=bismarck` → `titanic`, `bismarck` (wreck-page Compare links)
- Parse `?a=rms-titanic&b=bismarck` → resolves to `/wreck/titanic/`
- Parse `?ids=titanic,lusitania,estonia` → three columns
- Write two wrecks as `?a=&b=`; write three as `?ids=`
- Headless Chrome loaded those URLs and rendered the named wrecks

## Tests run + results

```
node tests/expansion/t4/dev_compare_query.mjs   # 32 passed
node tests/expansion/t4/dev_url_compat.mjs      # 12 passed
node tests/expansion/t4/dev_chrome_smoke.mjs    # 18 passed (1440 and 390)
```

Screenshots:

- `/opt/cursor/artifacts/t4-compare-1440-titanic-bismarck.png`
- `/opt/cursor/artifacts/t4-compare-1440-three.png`
- `/opt/cursor/artifacts/t4-compare-1440-unknown.png`
- `/opt/cursor/artifacts/t4-compare-390-cards.png`

Catalogue SHA-256 unchanged: `1657f9cd9412ddebbc75b0e8e9f61c1695ddba4bde943535cd8aa258a20cd1dd`

## Known limitations

- Shared foundation (`index.json`, shared JS, UI kit) is not merged yet. Phase 1 stubs the published contracts. Smoke serves the T4 fixture at `/data/expansion/index.json`.
- Significance and derived country appear only when the index row carries those flags. The shared index schema may omit them; the page then shows Unavailable.
- UI kit (`ui-kit.js`, `expansion.css`) is linked/ready to wire after `expansion/shared/*` merges into `expansion/integration`.
- Test specialist branch `expansion/t4/test` is not merged yet.
- Git cannot store both `expansion/t4` and `expansion/t4/dev`. Sibling teams already use hyphen specialist branches (`expansion/t1-data`, `expansion/t6-data`). This work is on `expansion/t4-dev` and the PR targets `expansion/t4`.

## Handoff to lead

Dev work is on `expansion/t4-dev`. After the test specialist finishes, merge their branch into `expansion/t4`. When shared PRs land, merge `expansion/integration` into this branch and switch boot to the published modules.

Specialist branches merged: none yet  
Page wired: yes, against contracts + fixture  
Remaining blockers: shared index/JS/UI kit; T4 test specialist
