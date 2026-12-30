# Pipeline Performance, Reliability & Scale Report (500 / 2,000 / 20,930)

**Auditors:** Agent E (Reliability & Scale), Reviewer H (Adversarial Scale & Production Review).

---

## 1. Measured P0 Baseline (`n = 100`)
- **Cold Run:** `271.17s` (`4m 31s`), `1,001` HTTP requests (`10.01 req/rec`, `2.71 s/rec`, `22.13 rec/min`), `261` cache hits, `0` LLM calls, **`$0.00`**.
- **Disk Footprint Measured:**
  - `data/research_cache/v3/http/`: **1,185 files**, `15.36 MiB` logical / **17 MB on disk** (`www.wikidata.org` raw `Special:EntityData` dumps = **86.3%** of bytes).
  - `data/enrichments/v3/cohort-p0-first-100/` (excl. backups): `105` files / **1.15 MB** (`~11.5 KB/rec`).
  - `backups/`: `12 MB` (2× full `6.1 MB` snapshots of `data/incidents.js`).
- **Telemetry Overwrite Bug Confirmed:** Re-running `--retry-failed` overwrote `run_summary.json` (`elapsed_seconds: 2.442`, `http_requests: 5`), erasing cold-run metrics.

---

## 2. Critical Catalogue Composition Shift (Why P0 Is NOT Representative)

| Slice | Records | Empty `src` | Wikipedia `src` | Wikidata-Only Stubs | `desc < 40` chars | Missing `deaths` |
|---|---:|---:|---:|---:|---:|---:|
| **P0 (`0..99`)** | 100 | `1.0%` | `99.0%` | `0.0%` | `0.0%` | `30.0%` |
| **P1 (`100..599`)** | 500 | **`75.0%`** (`375`) | `25.0%` | `0.0%` | `16.6%` | **`90.4%`** |
| **Mid (`500..999`)** | 500 | **`99.0%`** (`495`) | `1.0%` | `0.0%` | — | — |
| **Tail (`600..20929`)** | 20,330 | `14.5%` | `4.6%` | **`80.9%`** | **`80.6%`** | **`99.6%`** |

Records with empty `src` that miss on Iteration 1 fire Iterations 2–3 + Step 11 (`35–70+` HTTP requests/record), multiplying both runtime and cache footprint by **3×–5×**.

---

## 3. Measured Scale Projections

| Scale | Optimistic Time (Linear P0) | Realistic Cold-Run Time | Projected Cache + Run Disk | Checkpoint Write Amplification |
|---|---|---|---|---|
| **500 (P1)** | 22.6 min | **45–90 min** | **90–175 MB** (`6k–10k` files) | ~16 MB |
| **2,000 (P2)** | 1.51 hrs | **4.5–9.0 hrs** | **380–900 MB** (`25k–55k` files) | ~255 MB |
| **20,930 (Full)** | 15.8 hrs | **25–50+ hrs (1–2+ days)** | **3.6–7.0 GB** (`240k–470k` inodes) | **~27.9 GB** (`O(N²)` rewrites!) |

---

## 4. Concrete Reliability & Scale Blockers
1. **O(N²) Checkpoint Rewrites (`cache_and_limits.py:131-139`):** Rewrites entire `checkpoint.json` on every single record under a global lock (~27.9 GB wasted writes at 20,930). **Fix:** Append-only `checkpoint.jsonl` or SQLite WAL.
2. **Missing `--offset` / Cohort Slicing (`pipeline.py:345-363`):** Only supports `--limit` (`catalogue[:limit]`), making P1 (`100..599`) impossible without re-scanning P0. **Fix:** Add `--offset` + `--limit`.
3. **Unhandled `pool.map` Exceptions (`pipeline.py:310-312`):** Any single-record exception aborts the entire multi-hour batch and skips writing summary/output files. **Fix:** Per-record `try/except` emitting structured error diagnostics.
4. **250 KB Wikidata Truncation (`source_retrieval.py:183`):** `resp.read(250_000)` silently truncates large `Special:EntityData/*.json` payloads (`Q1997` failed in P0) and wastes 86.3% of cache disk. **Fix:** Switch to `wbgetentities&languages=en&props=labels|descriptions|claims` (10×–20× smaller, zero truncation).
5. **No HTTP 429 `Retry-After` / Adaptive Host Backoff:** Fixed `0.8s` retry risks Wikimedia bans during sustained multi-hour runs.
6. **Telemetry Overwrite:** Append every run to `run_history.jsonl` with UTC timestamps, CLI args, and git SHA.
