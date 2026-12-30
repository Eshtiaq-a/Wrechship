# Cohort P1 (500-Record) Execution Specification — GATED (DO NOT EXECUTE YET)

**Status:** **BLOCKED PENDING P0 REMEDIATION & OWNER AUTHORIZATION**  
**Target Slice:** `catalogue[100:600]` (500 records: `75.0%` empty `src`, `25.0%` Wikipedia, `90.4%` missing `deaths`)  
**Budget:** Strictly `$0.00` (local execution only; zero paid APIs/hosting; zero caches committed to Git).

---

## 1. Mandatory Pre-P1 Entry Gate (Must All Be Green Before P1 Starts)
1. **Owner-authorized rollback of P0** (`data/incidents.js` restored to `a079589c...`) and re-run of P0 (`0..99`) after fixing **D2–D5, D8–D10** with:
   - `0` wrong-entity/bay/song/disambiguation `desc` or `src` contaminations
   - `0` understated confirmed-bodies-only casualty distortions (`mv-sinar-bangun`, `lu-peng-yuan-yu-028`)
   - `0` incident-erasing `desc` overwrites
2. **Build & Cloudflare hygiene fixed (D6–D7):**
   - `dist/data/research_cache/` = **0 files**
   - `dist/docs/` = **0 internal audit files**
   - Static wreck/year/browse pages regenerated in sync with `data/incidents.js`, and prefix-slug routing fixed in `functions/wreck/[slug].js`
   - `seo_verify_all.mjs` updated with automated `dist/` leak + static-freshness checks
3. **Scale & reliability fixes landed (D11):**
   - `--offset 100 --limit 500` supported natively in `pipeline.py`
   - Per-record `try/except` isolation in `_worker`
   - Append-only `checkpoint.jsonl` + `run_history.jsonl`
   - Wikidata switched to `wbgetentities` (`languages=en`, `props=labels|descriptions|claims`, including `P31`)
   - HTTP 202/429 handling fixed (no CAPTCHA caching; `Retry-After` backoff)
4. **At least 1–2 `$0` Tier 1/2 non-Wikimedia connectors active** (e.g., NOAA AWOIS + EMODnet/Canmore or Chronicling America) so P1 achieves genuine `CORROBORATED` multi-publisher evidence rather than 100% Wikimedia-only `SINGLE_CREDIBLE`.

---

## 2. Two-Stage P1 Execution Protocol (Once Authorized)

### Stage P1-A: 50-Record Canary (`--offset 100 --limit 50`)
- **Command:**
  ```bash
  python3 -m scripts.enrichment_v3.pipeline --run-id cohort-p1-canary-50 --offset 100 --limit 50 --workers 3
  python3 -m scripts.enrichment_v3.migration --run-dir data/enrichments/v3/cohort-p1-canary-50
  ```
- **Expected runtime:** ~5–10 minutes (`$0.00`).
- **Canary Exit Gate:** Manual + automated audit of 100% of `date`, `deaths`, `desc` diffs and a 20% random sample of `src` diffs -> **0 critical factual/entity corruptions**, `0` unhandled worker crashes, `0` `dist/` leaks.

### Stage P1-B: Full 500-Record Cohort (`--offset 100 --limit 500`)
- **Command:**
  ```bash
  python3 -m scripts.enrichment_v3.pipeline --run-id cohort-p1-500 --offset 100 --limit 500 --workers 3
  python3 -m scripts.enrichment_v3.migration --run-dir data/enrichments/v3/cohort-p1-500
  ```
- **Expected runtime:** **45–90 minutes** (realistic for 75% `no_src` distribution; `$0.00`).
- **Expected disk:** ~40–80 MB (after switching Wikidata to `wbgetentities`).
- **Post-Run Gate (Before `--apply` or Git Push):**
  1. Independent factual audit of ALL `date`, `deaths`, and `desc` changes + random sample of `src` additions.
  2. Dry-run `migration_plan.json` shows `0` unaddressed duplicate-slug collisions.
  3. Explicit owner approval before `--apply`, full `npm run build`, `pytest`, `seo_verify_all.mjs`, and `git push origin main`.
