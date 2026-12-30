# Wreckship Cohort P0 — First 100 Shipwrecks Autonomous Enrichment Report

**Date:** 2026-12-30  
**Branch:** `main`  
**Enrichment Pipeline:** `scripts/enrichment_v3/` (Autonomous Research-First Multi-Agent Architecture v3)  
**Monetary Cost:** **`$0.00`** (100% local execution, `$0` public Wikipedia/Wikidata/web sources, `0` LLM calls)  
**Local-Only Cache Policy:** All raw research caches (`data/research_cache/v3/`) and intermediate run artifacts (`data/enrichments/v3/`) remain local only; only the verified production code, test suites, final enriched `data/incidents.js`, and documentation are pushed to GitHub.

---

## 1. Executive Summary

| Metric | Old Pipeline (Phase 2G/2L) | v3 Pass 1 (Initial) | v3 Pass 2 (Multi-Source Consensus Loop) |
|---|---|---|---|
| **Records Processed** | 100 | 100 | **100** |
| **PASS** | 0 (`0%`) | 81 (`81.0%`) | **98 (`98.0%`)** |
| **FAIL** | 40 Rejected + 60 Quarantined | 19 (`19.0%`) | **2 (`2.0%`)** |
| **Human-Review / Quarantine States** | 60 | 0 | **0** |
| **Verified Catalogue Updates Applied** | 0 | 72 (dry-run) | **86 applied atomically** (`0` collisions, `0` skipped) |
| **LLM Calls / Paid API Spend** | — | 0 / `$0.00` | **0 / `$0.00`** |
| **Catalogue Record Count** | 20,930 | 20,930 | **20,930** (preserved 100%) |

- **Pre-migration `data/incidents.js` SHA-256:** `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`
- **Post-migration `data/incidents.js` SHA-256:** `7e771d68acb1c10734a0628d1248b5286c4e61a2e5b0850df14ad340b357184b`
- **Local Rollback Manifest:** `data/enrichments/v3/cohort-p0-first-100/backups/rollback_manifest.20261230T131737Z.json` (verified byte-for-byte rollback tested and confirmed prior to final apply).

---

## 2. Step-by-Step Process & Methodology

1. **Catalogue Loading & Integrity Pinning (`A8`):** Loaded all 20,930 records from `data/incidents.js` in read-only mode with `catalogue_index` tracking and SHA-256 baseline pinning.
2. **Pass 1 — Research-First Verification (`A1`–`A7`, `A10`):**
   - Processed the first 100 wrecks concurrently (`--workers 4`) against live Wikipedia REST/MediaWiki APIs and Wikidata EntityData (`1,001` polite rate-limited HTTP requests, `261` cache hits, `4m 31s`, `$0.00`).
   - Result: **81 PASS / 19 FAIL** (zero human-review states, zero fabricated facts).
3. **Root-Cause Analysis & Step 11 Multi-Source Consensus Loop:**
   - Diagnosed all 19 Pass-1 failures into 4 concrete categories:
     1. **Genuine catalogue date error (`mv-sinar-bangun`)** (`2016-06-18` vs actual `2018-06-18`).
     2. **Full-article & sentence-year date extraction** (`tsms-lakonia`, `mv-princess-ashika`, `cap-arcona`, `tricolor`).
     3. **Wrong-year homonym filtering** (`uss-lexington` CV-2 vs CV-16, `akagi` vs `Akagi Maru`, `hms-eagle` 1918 vs R05).
     4. **Alternate naming, diacritics, hull codes & casualty ranges** (`junyo-maru`, `k-141-kursk`, `kursk-k-141`, `uss-squalus`, `km-zahro-express`, `hmhs-melbourne-hmas-voyager`, `lu-peng-yuan-yu-028`, `rms-lancastria`, `mv-le-joola`).
   - Implemented the **Step 11 Iterative Multi-Source Web Research & Consensus Self-Correction Loop** (`search_web_free` + deeper Wikipedia extracts + multi-source consensus `CORROBORATED_CORRECTION` with strict precision-preservation guard so a day-precision date is never downgraded to month-only).
4. **Pass 2 — `--retry-failed` Execution:**
   - Re-ran only the failed records using checkpoint resumability (`--retry-failed`).
   - Resolved **17 of 19** failures cleanly -> **98 PASS / 2 FAIL** (`98.0%`).
5. **Pre-Apply Diff Inspection & Rollback Verification:**
   - Audited every single staged `date`, `deaths`, `desc`, and `src` diff before committing.
   - Caught a stale month-only downgrade on `rena` (`2011-10-11 -> 2011-10`), executed `migration.py --rollback` (confirming exact SHA-256 restore to `a079589c...`), re-evaluated `rena` with the precision guard, and atomically applied the clean **86 verified updates**.

---

## 3. Exact Summary of the 86 Applied Catalogue Updates

| Field Updated | Records Modified | Highlights & Provenance |
|---|---|---|
| **Verified Source Links (`src`)** | **86** | Additive-only merge (zero original URLs destroyed), canonicalized Wikimedia URLs, circular mirrors excluded |
| **Grounded Descriptions (`desc`)** | **15** | Upgraded sparse `<80`-char stubs (e.g. `ss-cyclops`, `akagi`, `rms-laconia`, `ss-caribou`, `uss-juneau`) from retrieved Tier 1–3 passages |
| **Recovered Casualty Counts (`deaths`)** | **9** | `ss-cyclops` (`87`), `rms-laconia` (`1658`), `tsms-lakonia` (`128`), `marchioness` (`51`), `ms-express-samina` (`80`), `mv-sinar-bangun` (`3` confirmed), `lu-peng-yuan-yu-028` (`16`), `struma` (`792`), `k-278-komsomolets` (`42`) |
| **Multi-Source Date Correction (`date`)** | **1** | `mv-sinar-bangun`: **`2016-06-18` -> `2018-06-18`** (corroborated by Wikipedia `Sinking_of_MV_Sinar_Bangun` + Wikidata `Q55109076`) |

---

## 4. The 2 Remaining FAIL Records (Kept Untouched)

1. **`abg-5`** (`ABG 5`, `1993-10-10`, `deaths: 140`, `IDENTITY` fail):
   - Original catalogue points to `https://en.wikipedia.org/wiki/MV_Cebu_City` (a different 1994 sinking). Repeated web & archive searches found zero credible external records for a vessel named `ABG 5` sinking on `1993-10-10`. Left untouched to prevent fabrication.
2. **`rena`** (`Rena`, `2011-10-11`, `CONTRADICTION` fail):
   - Catalogue lists `2011-10-11` while Wikipedia lists `2011-10-05` (grounding date). Because precision downgrade to `2011-10` is strictly blocked, `rena` was left untouched pending multi-source day-precision confirmation (`2011-10-05`).

---

## 5. Post-Migration Verification Gates

- **v3 Automated Test Suite (`pytest`):** **39 / 39 PASSED** (`0.15s`)
- **Production Build (`npm run build`):** **PASSED**
- **SEO / AEO / Security / Cloudflare Suite (`node scripts/qa/seo_verify_all.mjs`):** **103 / 103 PASSED**
- **Cloudflare Pages Limits:** `dist/` contains **9,529 files** (< `20,000` free ceiling); largest single asset is **14.76 MiB** (< `25 MiB` ceiling).

---

## 6. Readiness for Next Enrichment Batches

The local disk cache (`data/research_cache/v3/`), checkpoint engine, and atomic migration/rollback pipeline are proven end-to-end at `$0.00` cost. Ready for **Cohort P1** (next batch of records) whenever authorized.
