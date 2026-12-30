# Remaining Defects & Prioritized Remediation Register

Compiled from **Agents A–F** and **Adversarial Reviewers G & H**.

---

## P0 — Critical Blockers (MUST Fix & Roll Back Before Any P1 Run)

| ID | Area | Defect | Concrete Fix |
|---|---|---|---|
| **D1** | Data Integrity | Live `data/incidents.js` contains corrupted P0 records (`mt-terra-nova` -> Antarctic bay, `uss-juneau` -> disambiguation page, `ss-caribou` truncated, 4 incident-erasing `desc`, 3 wrong `deaths`, 31 polluted `src` URLs across 22 records). | Roll back `data/incidents.js` to pre-migration SHA `a079589c...` via `rollback_manifest.20261230T131737Z.json` after owner authorization. |
| **D2** | Identity (`A3`) | `vessel_identity.py` accepts geographic features (`Terra_Nova_Bay`), Wikipedia ship set-index pages (`"ships ... have been named"`), ship-class pages (`*-class`), songs (`The_Wreck_of_the_Edmund_Fitzgerald`), and wrong-era homonyms (`HMS_Hood`, `CV-16`, `R09`, `CL-91`). | Extract Wikidata `P31` (`instance_of`) in `source_retrieval.py`; reject non-ship/non-disaster `P31` (bay, song, human, ship class, disambiguation/set-index); match incident year strictly against sinking-context sentences. |
| **D3** | Geo (`A4/A6`) | `geo_intelligence.py` silently ignores >500 km offsets (10,388 km on `mt-terra-nova`, 2,259 km on `hms-hood`, 2,224 km on `admiral-nakhimov`). | Flag >500 km catalogue-vs-source offsets as an identity/geo contradiction in `A4`/`A6`; tighten `EXACT_WRECK_SITE` threshold (`<= 2 km` or Tier 1/2 hydrographic). |
| **D4** | Casualties (`A5`) | Scalar-only `deaths` strips `"missing / presumed dead"` qualifiers, causing `mv-sinar-bangun=3` (vs ~167) and `lu-peng-yuan-yu-028=16` (vs 39). | Parse `"missing"` / `"presumed dead"` clauses; store `deaths_qualifier` (`confirmed | missing_presumed_dead | estimated | range`); never overwrite `Unknown` with a confirmed-bodies-only subset when a larger missing/presumed-dead figure is in the passage. |
| **D5** | Prose (`A1`) | `build_grounded_description()` overwrote incident summaries with ship-build trivia (4 records), disambiguation pages, and mid-sentence `"St."` truncations. | Require upgraded `desc` to contain at least one incident/sinking verb, reject disambiguation/set-index leads, fix abbreviation-safe sentence splitting (`St.`, `Mt.`, `U.S.`, `SS.`), and strip `\xa0`/`\n`. |
| **D6** | Build Leaks (`F/H`) | `scripts/build.mjs` leaked **1,757** `data/research_cache/` files (21 MiB) and **146** internal `docs/` files (3.4 MiB) into `dist/`. | Exclude `'research_cache'`, `'raw'`, `'processed'` from `data/` copy in `build.mjs`; stop copying internal `docs/` into `dist/docs/`; add `data/research_cache/` and `data/enrichments/v3/` to `.gitignore`. |
| **D7** | Site Consistency (`F/H`) | `dist/wreck/` has 85/86 stale static HTML pages, `dist/year/2016/` still lists `MV Sinar Bangun`, and 51/86 prefix-slugs 404 under `functions/wreck/[slug].js`. | Regenerate static wreck/browse/year/sitemap pages during `npm run build` (or add explicit `_routes.json` + prefix-slug alias/redirect resolution in `functions/wreck/[slug].js`). Add `dist/` leak & freshness assertions to `seo_verify_all.mjs`. |

---

## P1 — High-Priority Fixes (Required Before 500-Record P1 / 2,000-Record P2)

| ID | Area | Defect | Concrete Fix |
|---|---|---|---|
| **D8** | Research (`A2/C`) | `12/12` DuckDuckGo HTTP 202 CAPTCHAs cached as `ok: True` for 30 days; Nominatim caches transient timeouts as `found: False`; `CORROBORATED_CORRECTION` counts raw URLs instead of `_publisher_family()`. | Reject non-200 (`status != 200`) and CAPTCHA pages from `ok: True` cache; never negative-cache transient Nominatim errors; enforce `>= 2` distinct `_publisher_family` in `CORROBORATED_CORRECTION`; add Tier 1–2 free maritime APIs (NOAA AWOIS, EMODnet/Canmore, Chronicling America). |
| **D9** | Dates (`A5`) | `PRECISION_REFINEMENT` ignores month mismatch (`April 1912` vs `1912-08-20`); `day` vs different `month` falls through; `parse_historical_date` lacks ISO `YYYY-MM`. | Verify `best_ext["month"] == orig["month"]` in `PRECISION_REFINEMENT`; handle `day` vs `month` mismatch; add ISO `YYYY-MM` regex and calendar validation. |
| **D10** | Migration (`A8`) | `catalogue_index` bypasses `by_slug` duplicate-row collision check; tautological fallback on `migration.py:98`; relative `backup_path`; rollback doesn't check `current_sha == sha256_after`. | Always check duplicate base slugs + require explicit dedup policy for the 61 pairs; remove tautological `or` fallback; store `.resolve()` absolute `backup_path`; verify `current_sha == sha256_after` in `rollback_migration()`. |
| **D11** | Scale (`A10/E`) | Missing `--offset` CLI flag; unhandled `pool.map` worker exceptions; 250 KB Wikidata truncation; `O(N^2)` checkpoint rewrites; `run_summary.json` overwritten on retry; no HTTP 429 `Retry-After` backoff. | Add `--offset` + `--limit`; wrap `_worker` in `try/except`; switch Wikidata to `wbgetentities` (en, labels/descriptions/claims); use append-only `checkpoint.jsonl` + `run_history.jsonl`; honor `Retry-After` in `HostRateLimiter`. |
