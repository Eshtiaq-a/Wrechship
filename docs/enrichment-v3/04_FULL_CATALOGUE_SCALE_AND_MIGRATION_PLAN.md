# 04 — Full-Catalogue Execution Plan, $0 Cost Model & Migration/Rollback Plan

Covers Deliverables 8 (Full-Catalogue Execution Plan), 9 (Cost & Rate-Limit Model), and 10 (Migration & Rollback Plan).

---

## 1. Full-Catalogue Scale Plan (All 20,930+ Records)

### 1.1 Priority Cohorts (Deterministic, Resumable)

| Priority Cohort | Selection Criteria | Approx. Count | Strategy |
|---|---|---|---|
| **Cohort P0 — Notable & High-Traffic** | Top 250 famous / high-casualty / curated wrecks (Titanic, Lusitania, Bismarck, Andrea Doria, Wilhelm Gustloff, Doña Paz, Estonia, Kursk, Yamato, etc.) | ~250 | Run first to verify zero false rejections and establish high-value baseline. |
| **Cohort P1 — Missing Core Fields** | Records missing valid date, missing description (`<40 chars`), or missing/invalid coordinates | ~4,800 | Multi-iteration research (up to 3 cycles) with Wikipedia + Wikidata + Nominatim geocoding. |
| **Cohort P2 — Moderate-Detail Records** | Records with year + coords + brief summary needing source corroboration & date/casualty precision | ~10,500 | Single-pass cached research; second iteration only if gaps remain. |
| **Cohort P3 — Long-Tail / Obscure / EMODnet Stubs** | Minimal hydrographic stubs (`Unknown`, `Possibly ...`, unnamed fishing/cargo hulls) | ~5,380 | Bounded 2-iteration search; honest `FAIL` with structured diagnostics when no external historical record exists (eligible for future retry as new sources appear). |

### 1.2 Batching, Concurrency & Resumability

- **Batch size**: `200` records per batch, flushed atomically to `checkpoint.json`, `passed_records.json`, and `failed_records.json`.
- **Concurrency**: Bounded worker pool (`max_workers = 4` default for HTTP research; `max_llm_concurrency = 2` for local FreeLLMAPI gateway) so host rate limits are never violated.
- **Idempotent Resume**: Re-running with the same `--run-id` automatically skips slugs already recorded in `checkpoint.json`.
- **Failed-Record Retry**: `--retry-failed` re-queues `FAIL` records (e.g., after adding new archive adapters or clearing expired cache entries) without re-processing `PASS` records.
- **Cloudflare Pages Ceiling**: All enrichment artifacts live under `data/enrichments/v3/` which `scripts/build.mjs` explicitly excludes (`new Set(['quality', 'enrichments', 'incoming'])`), keeping `dist/` well under the 20,000-file Cloudflare Free ceiling (currently ~8,336 files).

---

## 2. $0 Cost & Rate-Limit Model (`A10`)

| Resource | Cost | Rate Limit Policy | Caching Strategy |
|---|---|---|---|
| **Wikipedia REST / MediaWiki API** | `$0` | `0.35s` min interval per host (~2.8 req/s) | 30-day SHA-256 disk cache (`data/research_cache/v3/`) |
| **Wikidata EntityData / Search API** | `$0` | `0.35s` min interval per host | 30-day disk cache; shared across duplicate aliases |
| **Nominatim (OpenStreetMap) Geocoding** | `$0` | `1.15s` min interval (strictly honors OSM 1 req/s usage policy) | 90-day disk cache keyed by normalized sea/location string (only ~271 unique seas in catalogue!) |
| **Direct Catalogue Source URLs** | `$0` | `0.50s` min interval per host, `12s` timeout, max `2` retries | 30-day disk cache |
| **FreeLLMAPI Local Gateway (`127.0.0.1:31415`)** | `$0` | Optional grounded synthesis ONLY when deterministic extraction leaves narrative gaps (`max_llm_concurrency = 2`, exponential backoff on 429) | Deterministic-first architecture reduces LLM calls by **~70–85%** across the 20,930-record catalogue! |

**Estimated Full-Catalogue Runtime (20,930 records):**
- Deterministic HTTP research + caching (with 271 shared sea geocodes): ~3.5–5.5 hours total across resumable batches (can pause/resume at any time with zero lost progress).
- Total monetary cost: **`$0.00`**.

---

## 3. Migration & Rollback Plan (`A8` — `migration.py`)

### 3.1 Strict Pre-Migration Gates
1. `data/incidents.js` SHA-256 verified before any staging (`a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`).
2. Only records with `outcome == "PASS"` AND valid `field_provenance` AND `schema_version == "enrichment-v3.0"` are eligible.
3. Duplicate slug & vessel identity collision detection runs across the entire batch before any write.
4. No coordinate is overwritten unless the new coordinate has verified `EXACT_WRECK_SITE` or `VERIFIED_NEARBY` provenance and existing coordinates were missing/invalid `(0, 0)`.

### 3.2 Atomic Apply & Rollback Procedure
1. **Dry-Run (default)**: `python3 -m scripts.enrichment_v3.migration --run-dir <dir> --dry-run`
   - Outputs `migration_plan.json` (exact before/after field diffs + provenance for every changed field) without touching `data/incidents.js`.
2. **Apply (explicit owner authorization only)**: `python3 -m scripts.enrichment_v3.migration --run-dir <dir> --apply`
   - Copies `data/incidents.js` to `data/enrichments/v3/<run_id>/backups/incidents.pre_migration.<timestamp>.js` with SHA-256 manifest (`rollback_manifest.json`).
   - Writes updated catalogue via temporary file + atomic `os.replace()`.
   - Verifies JSON/JS syntax, record count (`>= 20,930`), and zero duplicate slugs.
3. **Instant Rollback**: `python3 -m scripts.enrichment_v3.migration --rollback <rollback_manifest.json>`
   - Restores exact pre-migration `data/incidents.js` byte-for-byte and verifies SHA-256 matches the backup manifest.
