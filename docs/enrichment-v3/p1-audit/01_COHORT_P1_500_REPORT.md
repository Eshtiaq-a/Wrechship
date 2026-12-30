# Wreckship Cohort P1 (500 Records, `indices 100..599`) — Execution & Audit Report

**Date:** 2026-12-30  
**Branch / Deployed HEAD:** `main` (`93892999f`, live on `https://www.wreckship.me`)  
**Run Mode:** Local `$0.00` Dry-Run (`data/incidents.js` SHA-256 unchanged at `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`)  
**Artifacts (local only, `.gitignore`d):** `data/enrichments/v3/cohort-p1-500/` (`7.7 MB`), `data/research_cache/v3/` (`124 MB`).

---

## 1. Live Production Site Verification (Chrome Browser — `93892999f`)
- **`https://www.wreckship.me/wreck/mv-sinar-bangun/`:** Confirmed **`301`** (`x-rendered-by: wreckship-function`) → `https://www.wreckship.me/wreck/sinar-bangun/` → **`200 OK`**, zero 404s, zero site console errors.
- **`https://www.wreckship.me/wreck/titanic/`:** Confirmed **`200 OK`**, valid `WebPage` + `Place` + `BreadcrumbList` JSON-LD (zero `Event`), zero console errors.

---

## 2. Cohort P1 (`indices 100..599`, n = 500) Execution Metrics

| Metric | Value |
|---|---|
| **Records Processed** | **500** (`75.0%` empty `src`, `90.4%` missing `deaths`) |
| **PASS** | **346 (`69.2%`)** (`320 VERIFIED`, `26 PROBABLE`; `344 SINGLE_CREDIBLE`, `2 CORROBORATED`) |
| **FAIL** | **154 (`30.8%`)** (`104 IDENTITY`, `50 CONTRADICTION`; 0 human-review/quarantine states) |
| **Elapsed Time** | **1h 23m 0s** (`4,980.5s`, `6.02 records/min`) |
| **HTTP Requests / Cache Hits** | `7,610` HTTP requests, `4,978` cache hits (`39.6%` hit rate) |
| **LLM Calls / Monetary Cost** | `0` LLM calls, **`$0.00`** |
| **Dry-Run Staged Updates** | **`337` records** (`337 src`, `131 desc`, `68 date`, `18 deaths`) |
| **Duplicate Collisions Caught** | **`3`** (`mv-spice-islander-i-146`, `hmhs-britannic-430`, `moskva-524`) |
| **Unhandled Worker Crashes** | **0** |

---

## 3. Quality Audit Findings (Caught Before `--apply`)

1. **Zero MediaWiki `==` headers**, zero `Terra Nova Bay` / song / `"St."` truncation regressions across all 337 staged records.
2. **3 tiny outliers caught during pre-apply diff inspection** (easy 10-line patches before applying P1):
   - **`beatrice`**: `deaths: 'Unknown' -> 2013` — calendar year `2013` parsed as a casualty count (add year-context guard when `1800 <= val <= 2030` in casualty extraction).
   - **`mv-explorer-342`** & **`arashio`**: `"A number of motor vessels have been named..."` and `"At least three warships of Japan have been named..."` — broaden set-index regex to cover `vessels?|warships?` in addition to `ships?`.
3. **3 duplicate-vessel collisions safely caught by `migration.py`** (`mv-spice-islander-i-146`, `hmhs-britannic-430`, `moskva-524`), preventing silent double-mutation until an explicit dedup/apply policy is chosen.

---

## 4. Next Steps (Awaiting Owner Authorization)
1. Patch the 2 tiny P1 audit outliers (`beatrice` year-as-deaths guard + `vessels?/warships? have been named` set-index regex) and exclude the 3 duplicate-collision rows.
2. Authorize `--apply` for clean **Cohort P0 (`cohort-p0-clean`)** and/or **Cohort P1 (`cohort-p1-500`)** to `data/incidents.js`, rebuild, verify `105/105` SEO checks, and push to `origin/main`.
