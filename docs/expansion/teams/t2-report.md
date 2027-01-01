# T2 Timeline — team report

**Lead branch:** `expansion/t2-lead` (Git cannot create `expansion/t2/lead` while team branch `expansion/t2` exists)  
**Team branch:** `expansion/t2`  
**Route:** `/timeline/`  
**Phase:** 1 — query, contract, page shell

## Status

Phase 1 lead deliverable is on the lead branch, PR into `expansion/t2`. UI (`ui.js`, `page.css`) and independent test specialist have not joined. Shared index and shared JS have not landed on `expansion/integration`.

## Files

| Path | Role |
|---|---|
| `assets/expansion/features/timeline/query.js` | `timelineQuery` |
| `assets/expansion/features/timeline/url.js` | `from`/`to`/`period` URL state |
| `assets/expansion/features/timeline/copy.js` | page copy |
| `assets/expansion/features/timeline/seo.js` | canonical + JSON-LD helpers |
| `timeline/index.html` | page shell |
| `docs/expansion/contracts/t2-query.md` | query + `mountTimeline` contract |
| `tests/expansion/t2/lead_*.test.mjs` | lead unit tests |

## Contracts published for UI / test

- `timelineQuery(index, state) -> { dated, undated, significant }`
- `mountTimeline(root, viewModel, handlers)`
- Period ids from DATA-AUDIT, including `1939-1945` labelled `1939–1945 (Second World War years)`
- Significant rule: known integer deaths `>= 100`, and/or `/deadliest/` slug set, and/or `notableSlugs`
- Unknown year never guessed; Unknown deaths never `0`

## Decisions

1. Share keys are `from` and `to` (FEATURE-SPECS). Readers also accept `yearFrom` / `yearTo`.
2. Decade bucket is `Math.floor(year / 10) * 10`, so Titanic 1912 is in the 1910s.
3. Dated period chips hide the undated list. `from`/`to` keep undated listed apart.
4. Page shell falls back to `createTimelineFixture()` until `/data/expansion/index.json` exists.
5. Lead branch name is `expansion/t2-lead` because Git refs cannot hold both `expansion/t2` and `expansion/t2/lead`.

## Tests

```
node tests/expansion/t2/lead_query.test.mjs   # 12 passed
node tests/expansion/t2/lead_url.test.mjs     # 5 passed
node tests/expansion/t2/lead_page.test.mjs    # 6 passed
```

Local shell check at `http://127.0.0.1:8765/timeline/`: Titanic in 1910s; undated listed apart; Unknown deaths shown as Unknown; `?from=1910&to=1919` hides 1945 rows. Shared CSS/JS 404 until those branches land.

## Limitations

- Shared `loadIndex`, `expansion.css`, and `ui.js` are not on this branch; CSS links 404 until those owners land.
- Integration still needs to add `timeline` to `build.mjs` and sitemaps.
- Fixture is 12 rows, not the 20,938-row census.
- `notable_histories` is fetched at boot when `/data/shards/notable_histories.json` is present.
- Year links point at `/year/<yyyy>/`; not every year has a hub page.
- Independent QA/review have not verified this work.

## Specialists

- UI: implement `mountTimeline` per `t2-query.md`. Do not edit `query.js`.
- Test: own `tests/expansion/t2/**` beyond `lead_*`. Do not mark lead work verified from this report.
