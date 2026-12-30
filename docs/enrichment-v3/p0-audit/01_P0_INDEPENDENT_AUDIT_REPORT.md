# Wreckship Cohort P0 — Independent Multi-Agent Audit Report

**Audit Date:** 2026-12-30  
**Audit Team:** 6 Independent Specialist Auditors (**Agents A–F**) + 2 Independent Adversarial Reviewers (**Reviewers G & H**)  
**Target Audited:** Cohort P0 (`data/enrichments/v3/cohort-p0-first-100/`), `scripts/enrichment_v3/`, `data/incidents.js` (SHA `7e771d68...`), `dist/`, `scripts/build.mjs`, `functions/wreck/[slug].js`.

---

## Executive Verdict: **BLOCK P1 — ROLL BACK COHORT P0 & REMEDIATE FIRST**

Independent code, data, and adversarial inspection established that **Cohort P0's `98 PASS / 86 updated` headline masks serious factual corruptions in `data/incidents.js` and critical build/routing/scale defects**.

- **Do NOT authorize Cohort P1 (500 records)** until the blocking defects in [06_REMAINING_DEFECTS_AND_RECOMMENDATIONS.md](06_REMAINING_DEFECTS_AND_RECOMMENDATIONS.md) are resolved.
- **Recommended immediate owner action:** Authorize rolling back `data/incidents.js` to pre-migration SHA-256 `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` (`incidents.pre_migration.20261230T131737Z.js`), patching the v3 identity/geo/casualty/build/scale defects, and re-running Cohort P0 + a 50-record P1 canary (`100..149`).

---

## 10 Required Acceptance Conditions — Independent Scoreboard

| # | Acceptance Condition | Verdict | Independent Evidence |
|---|---|---|---|
| **1** | All 20,930 original records accounted for | **PASS** | Verified via exact backup-vs-current diff (`20,930` before == `20,930` after, `0` added/removed, JS wrapper byte-identical). |
| **2** | All 86 reported modifications reconciled against actual catalogue | **PASS** | Exactly `86` records differ between `incidents.pre_migration.20261230T131737Z.js` and `data/incidents.js` (all `src` additive, `15 desc`, `9 deaths`, `1 date`). See [02_ACTUAL_86_RECORD_MIGRATION_DIFF.md](02_ACTUAL_86_RECORD_MIGRATION_DIFF.md). |
| **3** | No unrelated records silently modified | **PASS (with collision caveat)** | `0` records modified outside indices `0..99`. However, `catalogue_index` bypassed `by_slug` collision detection, allowing duplicate rows `idx=27` & `idx=96` (`Al Salam Boccaccio 98`) to both mutate with `collisions: 0`. |
| **4** | Rollback independently verified | **FAIL (Portability & Clobber Risk)** | Backup SHA-256 matches `a079589c...` and rollback works from repo root, **but** `rollback_manifest.20261230T131737Z.json` stores a relative `backup_path` (breaks outside repo root) and `rollback_migration()` never checks `current_sha == sha256_after` (can silently clobber newer batches). |
| **5** | The 98 PASS records have a defensible evidence trail | **FAIL** | **98/98** are `SINGLE_CREDIBLE` (`0` non-Wikimedia URLs); **22/98** have wrong-entity/disambiguation/song/bay `src` URLs (**31 bad URLs**); **7/15** `desc` overwrites are corrupted (`mt-terra-nova` -> Antarctic `Terra Nova Bay`, `uss-juneau` -> disambiguation page, `ss-caribou` truncated at `"St."`, 4 others erased the sinking); **3/9** `deaths` recoveries are factually wrong (`mv-sinar-bangun=3` vs ~167, `lu-peng-yuan-yu-028=16` vs 39, `struma=792` vs 791). |
| **6** | The two FAIL records retain their original values | **PASS** | `rena` (`idx=31`) and `abg-5` (`idx=86`) are byte-for-byte unchanged in `data/incidents.js`, and both FAIL decisions were historically justified. |
| **7** | Production build & regression suites pass | **PASS (with blind-spot caveat)** | `pytest`: `39/39 PASS`; `seo_verify_all.mjs`: `103/103 PASS`; `npm run build` exits 0 — **but** `seo_verify_all.mjs` missed leaked `dist/data/research_cache/` (1,757 files / 21 MiB) and `dist/docs/` (146 files / 3.4 MiB). |
| **8** | Catalogue, generated shards, and website data agree | **FAIL** | `data/incidents.js` == `dist/data/shards/` (0 diffs), **but** `dist/wreck/` has **85/86** stale pre-P0 static HTML pages (`20` stale on date/deaths/desc), `dist/year/2016/index.html` still lists `MV Sinar Bangun` under 2016, and **51/86** prefix-slugs (`/wreck/mv-sinar-bangun/`) 404 under `functions/wreck/[slug].js`. *(Live Chrome browser check was blocked because Chrome remote debugging `DevToolsActivePort` was inactive.)* |
| **9** | No secrets or local research caches entered Git | **PASS (Git clean; `dist/` leaked)** | `git ls-files` and full `git log` confirm **0** `.env`, secrets, `data/research_cache/`, or `data/enrichments/v3/` files in Git. **However**, `scripts/build.mjs` leaked `data/research_cache/` into `dist/` and `.gitignore` does not yet ignore `data/research_cache/` or `data/enrichments/v3/`. |
| **10** | No critical unresolved migration or data-integrity defect remains | **FAIL** | Live `data/incidents.js` currently holds the `mt-terra-nova` Antarctic bay corruption, `uss-juneau` disambiguation scrape, 3 wrong `deaths` counts, 31 polluted `src` URLs, and unguarded scale/build leaks. |

**Overall Acceptance Score:** **5 PASS / 5 FAIL** (P1 **BLOCKED**).

---

## Independent Agent & Adversarial Reviewer Summary

- **Agent A (Migration):** Verified exact 20,930 count, 86 modified records, 0 out-of-scope changes, additive `src`, and SHA-256 integrity; flagged `catalogue_index` collision bypass and relative `backup_path`.
- **Agent B (Historical Accuracy):** Audited all 9 `deaths`, 15 `desc`, 1 `date`, and `src` diffs; uncovered `mt-terra-nova`, `uss-juneau`, `ss-caribou`, `mv-sinar-bangun=3`, `lu-peng-yuan-yu-028=16`, `struma=792`, and wrong-ship URLs.
- **Agent C (Research Architecture):** Proved P0 was 100% Wikimedia-only (`0` non-Wikimedia URLs), `12/12` DuckDuckGo HTTP 202 CAPTCHAs were cached as `ok: True` for 30 days, `CORROBORATED_CORRECTION` self-triggered on Wikipedia+Wikidata, and `P31` was never extracted.
- **Agent D (Quality Gate):** Proved `geo_intelligence.py` silently ignored 15 offsets >150 km (up to 10,388 km on `mt-terra-nova`), `PRECISION_REFINEMENT` ignores month mismatches, and Step 11 never triggers on missing fields or `SINGLE_CREDIBLE`.
- **Agent E (Reliability & Scale):** Measured actual disk/throughput, exposed the catalogue composition shift (`75%` empty `src` in P1 `100..599`; `99%` in `500..999`), `O(N^2)` checkpoint write amplification, missing `--offset`, unhandled `pool.map` exceptions, and 250 KB Wikidata truncation.
- **Agent F (Production Integration — Build + Live Browser):** Caught `dist/data/research_cache/` leak (1,757 files / 21 MiB) and stale `dist/wreck/` HTML; live Chrome browser check blocked (`DevToolsActivePort` not active).
- **Reviewer G (Adversarial Factual):** Proved Agents A/B *understated* the damage (actual total: **31 bad URLs across 22 PASS records**, including 7 wrong-entity Wikidata Q-IDs & Gordon Lightfoot's song; **7/15** broken/incident-erasing `desc` overwrites; **3 duplicate pairs** inside P0) and recommended immediate rollback.
- **Reviewer H (Adversarial Migration/Scale/Production):** Uncovered **5 additional defects** (`dist/docs/` 146-file leak, live-stale `/year/2016/` browse page, 51/86 prefix-slug 404s under Cloudflare Functions, rollback clobber hazard, and tautological name guard in `migration.py:98`) and issued **BLOCK P1**.
