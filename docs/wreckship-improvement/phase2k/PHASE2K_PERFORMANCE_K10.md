# Phase 2K Performance & Scalability Report (K10)

**Role:** K10 — Performance Engineer  
**Date:** 2026-12-24  
**Repo:** `/Users/eshtiaqahmad/ship wrech ` (read-only audit; no production code modified)  
**Scope:** Offline dry-run timing, memory (RSS) footprint, batch/algorithmic complexity inspection, bottleneck identification, offline feasibility for N = 100 / 500 / 1,000 records, and live-mode FreeLLMAPI RPS lower bounds.

---

## 1. Executive Summary

- **Offline (dry-run and full post-LLM validation/gating) is trivially fast and low-memory** at N = 100, 500, and 1,000 records: **0.16–0.21 s** wall-clock (`40.56–42.91 MiB` peak RSS) in `dry_run` mode, and **0.23–2.51 s** wall-clock (`40.56–49.31 MiB` peak RSS) in full offline validation + `fsync` mode.
- **No Haversine $O(N^2)$ scan** exists in the enrichment pipeline (0 matches for `haversine` across `scripts/`, `functions/`, `tests/`).
- **One real $O(N^2)$ I/O + serialization bottleneck exists in `scripts/enrich_pilot.py`**: `save_checkpoint(checkpoint)` rewrites and `os.fsync()`s the entire `.checkpoint.json` after every single slug (`O(N^2)` JSON serialization + `O(N)` `fsync` syscalls). At N = 500→1,000, this caused loop time to jump **3.71×** (`601.7 ms` → `2,232.7 ms`) and instructions retired to jump from `5.79B` to `12.27B`.
- **Direct `scripts/enrich_pilot.py --dry-run` is currently capped at N = 20** (`len(PILOT_SLUGS) == 20`) and exhibits **4 CLI bugs** in `main()`/`run_pilot()`/`write_summary()` (missing `PYTHONPATH=.` support, `--output-dir` outside repo `ValueError`, missing `_counts_line()` causing `NameError` at exit, and `--min-tier` referencing undefined `log`).
- **Live enrichment time is strictly gated by FreeLLMAPI client rate-limiting** (`_DEFAULT_RPS = 0.5` in `scripts/llm/freellmapi.py`, i.e., `2.0 s` minimum between request starts) and sequential execution: live lower bounds are **~198–200 s (3.3 min)** for 100, **~998–1,000 s (16.7 min)** for 500, and **~1,998–2,000 s (33.3 min)** for 1,000 records.

---

## 2. Direct Dry-Run Measurements of `scripts/enrich_pilot.py`

### 2.1 Observed CLI Behavior & Blockers
1. **Default invocation without `PYTHONPATH=.` fails (exit 4):**
   - Command:
     ```sh
     /usr/bin/time -l python3 scripts/enrich_pilot.py --dry-run --prompt-version pv-2 --limit 10 --output-dir "$SCRATCH/dry10"
     ```
   - Output: `ERROR: LLM module import failed: ModuleNotFoundError: No module named 'scripts'` (`0.75 real`, `31,883,264` bytes max RSS). Cause: `scripts/enrich_pilot.py:114` executes `from scripts.quality_gate import evaluate_enrichment`, but `sys.path` only receives `ROOT / "scripts"` at line 101, not `ROOT`.
2. **`--output-dir` outside `ROOT` crashes `write_summary()`:**
   - Command (with `PYTHONPATH=.`):
     ```sh
     /usr/bin/time -l env PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --prompt-version pv-2 --limit 10 --output-dir "/Users/.../scratch/dry10"
     ```
   - Output: `ValueError: '.../dry10/REVIEW_SHEET.md' is not in the subpath of '/Users/eshtiaqahmad/ship wrech '` at `scripts/enrich_pilot.py:583` (`0.37 real`, `44,630,016` bytes max RSS).
3. **`NameError: name '_counts_line' is not defined` at line 875:**
   - Even when `--output-dir` is inside `ROOT` (`"/Users/eshtiaqahmad/ship wrech /scratch/dry10"`), all 4 output artifacts (`REVIEW_SHEET.md`, `pilot_execution.log`, `pilot_results.json`, `pilot_summary.json`) are written, and then `run_pilot()` crashes on line 875 (`print(f"... {_counts_line(results)}")`) with exit code 1.
4. **Hardcoded 20-record ceiling (`PILOT_SLUGS`):**
   - `scripts/enrich_pilot.py:56-80` defines `PILOT_SLUGS` with 20 slugs. Passing `--limit 100` executes `PILOT_SLUGS[:100]`, which still processes only **20** records.

### 2.2 Timed Dry-Runs of `scripts/enrich_pilot.py` (with `PYTHONPATH=.` and repo-local gitignored `scratch/`)

Commands:
```sh
/usr/bin/time -l env PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --prompt-version pv-2 --limit 10  --output-dir "/Users/eshtiaqahmad/ship wrech /scratch/dry10"
/usr/bin/time -l env PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --prompt-version pv-2 --limit 20  --output-dir "/Users/eshtiaqahmad/ship wrech /scratch/dry20"
/usr/bin/time -l env PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --prompt-version pv-2 --limit 100 --output-dir "/Users/eshtiaqahmad/ship wrech /scratch/dry100"
```

| Requested `--limit` | Actual Records (`N`) | Wall-Clock (`real`) | `user` / `sys` | Loop Time (from log timestamps) | Per-Record (wall / loop) | Peak RSS (`/usr/bin/time -l`) | Peak Memory Footprint |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 10 | `0.11 s` | `0.09 s` / `0.01 s` | `0.387 ms` | `11.0 ms` / `0.039 ms` | `43,859,968 B` (**41.83 MiB**) | `31,457,736 B` |
| 20 | 20 | `0.11 s` | `0.09 s` / `0.01 s` | `0.724 ms` | `5.5 ms` / `0.036 ms` | `44,793,856 B` (**42.72 MiB**) | `32,391,624 B` |
| 100 | **20** (capped) | `0.11 s` | `0.09 s` / `0.01 s` | `0.750 ms` | `5.5 ms` / `0.038 ms` | `44,843,008 B` (**42.77 MiB**) | `32,457,184 B` |

*(Note: All three exited with status 1 solely due to the missing `_counts_line` helper at line 875 after writing all 4 artifacts.)*

---

## 3. Scaled Offline Pipeline Benchmarks (N = 10, 100, 500, 1,000)

Because `scripts/enrich_pilot.py` caps `PILOT_SLUGS` at 20 and `--dry-run` skips post-LLM stages (`validate_output`, `audit_evidence`, `assess_provenance`, `evaluate_enrichment`, per-record JSON write, and `save_checkpoint`), we ran a read-only harness (`/Users/.../scratch/bench_offline.py`) importing the exact production functions over real records from `dist/data/shards/index.json` across three offline modes:
- **`dry_run`**: index + shard resolve + `build_user_prompt(pv-2)` + summary/review artifacts.
- **`full_no_fsync`**: full `pv-2` prompt build + synthetic JSON `validate_output(pv-2)` + `audit_evidence` + `assess_provenance` + `evaluate_enrichment` + `<slug>.json` write (no `os.fsync`, no per-slug checkpoint rewrite).
- **`full_with_fsync`**: same full pipeline + production `_atomic_write_json` (`os.fsync` + `os.replace`) and per-slug `save_checkpoint(checkpoint)` matching `scripts/enrich_pilot.py` live behavior.

Command:
```sh
for m in dry_run full_no_fsync full_with_fsync; do
  for n in 10 100 500 1000; do
    /usr/bin/time -l python3 "$BENCH" --n "$n" --mode "$m" --out-dir "$SCRATCH/b_${m}_${n}"
  done
done
```

### 3.1 Measured Results

| Mode | `N` | `index_ms` | `resolve_ms` | `loop_ms` | `artifacts_ms` | Total In-Proc (`ms`) | Wall-Clock (`real`) | Per-Record (loop / wall) | Peak RSS (`/usr/bin/time -l`) | Instructions Retired |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `dry_run` | 10 | 9.27 | 13.94 | 0.57 | 2.30 | 26.08 | `0.24 s` | `0.057 ms` / `24.0 ms` | `42,565,632 B` (40.59 MiB) | 765,647,099 |
| `dry_run` | 100 | 12.26 | 15.93 | 2.79 | 2.15 | 33.13 | `0.16 s` | `0.028 ms` / `1.60 ms` | `42,532,864 B` (40.56 MiB) | 778,928,168 |
| `dry_run` | 500 | 10.64 | 13.08 | 13.52 | 3.65 | 40.89 | `0.17 s` | `0.027 ms` / `0.34 ms` | `42,582,016 B` (40.61 MiB) | 887,105,956 |
| `dry_run` | 1000 | 11.82 | 19.81 | 36.29 | 7.14 | 75.06 | `0.21 s` | `0.036 ms` / `0.21 ms` | `44,990,464 B` (42.91 MiB) | 1,073,519,882 |
| `full_no_fsync` | 10 | 7.85 | 11.66 | 9.32 | 2.49 | 31.32 | `0.13 s` | `0.932 ms` / `13.0 ms` | `42,745,856 B` (40.76 MiB) | 820,290,547 |
| `full_no_fsync` | 100 | 8.55 | 11.68 | 58.44 | 10.75 | 89.43 | `0.19 s` | `0.584 ms` / `1.90 ms` | `42,893,312 B` (40.91 MiB) | 1,277,679,734 |
| `full_no_fsync` | 500 | 12.26 | 18.59 | 549.75 | 40.22 | 620.83 | `0.74 s` | `1.100 ms` / `1.48 ms` | `46,104,576 B` (43.97 MiB) | 3,191,164,705 |
| `full_no_fsync` | 1000 | 7.52 | 15.47 | 648.82 | 69.12 | 740.94 | `0.85 s` | `0.649 ms` / `0.85 ms` | `53,886,976 B` (51.39 MiB) | 5,510,552,113 |
| `full_with_fsync` | 10 | 9.86 | 12.10 | 14.37 | 4.26 | 40.59 | `0.14 s` | `1.437 ms` / `14.0 ms` | `42,319,872 B` (40.36 MiB) | 877,175,379 |
| `full_with_fsync` | 100 | 7.43 | 10.96 | 102.87 | 11.39 | 132.64 | `0.23 s` | `1.029 ms` / `2.30 ms` | `42,532,864 B` (40.56 MiB) | 1,635,973,166 |
| `full_with_fsync` | 500 | 8.38 | 12.03 | 601.72 | 67.31 | 689.43 | `0.80 s` | `1.203 ms` / `1.60 ms` | `45,350,912 B` (43.25 MiB) | 5,793,215,094 |
| `full_with_fsync` | 1000 | 8.06 | 17.45 | 2,232.69 | 115.08 | 2,373.28 | `2.51 s` | `2.233 ms` / `2.51 ms` | `51,707,904 B` (49.31 MiB) | 12,273,474,409 |

### 3.2 Full-Catalogue Memory Check (All 28 Shards / 20,930 Records)
Loading `dist/data/shards/index.json` + all 28 `wrecks-*.json` files (`20,930` records) in Python:
- Command: `python3 -c '... json.loads ...'` across all 28 chunks
- Result: `load_all_ms=81.52 rss_bytes=58441728 rss_mib=55.73` (`chunks_for_first_1000=2`).

---

## 4. Code Inspection: Batching, Sequential Execution & Algorithmic Complexity

1. **Per-record sequential execution:**  
   `scripts/enrich_pilot.py:813-851` iterates `for slug in slugs_to_process:` synchronously, calling `process_slug()` -> `client.chat()` -> `validate_output()` -> `audit_evidence()` -> `assess_provenance()` -> `evaluate_enrichment()` -> `_atomic_write_json()` -> `save_checkpoint()`. There is no async I/O, worker pool, or batch API request support.
2. **Haversine / catalogue-wide distance scan check:**  
   `grep -rn -i "haversine" scripts/ functions/ tests/` returned **0 matches**.  
   - `scripts/quality_score.py:192-208` defines `compute_duplicate_status()` (`"name-fold+coords<5km+date-window"`), which is currently a stub returning `is_primary: True, linked_duplicates: []` without scanning `all_records`.  
   - `scripts/qa/validate_data.html:120-145` performs a browser-side duplicate check only within normalized-name buckets (`dupeMap`), not an all-pairs Haversine scan.
3. **Identified $O(N^2)$ and superlinear bottlenecks:**
   - **B1 (Critical at scale) — $O(N^2)$ checkpoint rewrite + `fsync` per slug (`scripts/enrich_pilot.py:216-237, 850`):** `save_checkpoint(checkpoint)` calls `_atomic_write_json()` (`json.dump(indent=2)` + `flush` + `os.fsync` + `os.replace`) after every single record. Rewriting a dict of size $k$ for $k=1 \dots N$ costs $\Theta(N^2)$ serialization work and $N$ `fsync` syscalls. Measured impact: 500→1,000 records increased loop time **3.71×** (`601.7 ms` → `2,232.7 ms`) and instructions **2.12×** (`5.79B` → `12.27B`), whereas `full_no_fsync` remained ~linear (`549.8 ms` → `648.8 ms`, `3.19B` → `5.51B`). Extrapolated to 20,930 records, this would serialize ~219M dict entries across 20,930 `fsync` calls.
   - **B2 (Latent $O(N^2)$) — `audit_evidence(..., other_records=...)` (`scripts/llm/evidence.py:396-434`):** Builds `other_evidence_signatures` from all `other_records` and runs `_substantial_similarity()` against each signature per field. Currently called with `other_records=None` (`O(1)` per record), but passing the batch as `other_records` would introduce quadratic $O(N^2)$ string similarity work.
   - **B3 (Redundant CPU work) — Double `audit_evidence()` call per record (`scripts/enrich_pilot.py:410, 424`):** `validate_output(..., version="pv-2")` invokes `_compose_evidence_auditor()` -> `audit_evidence()`, and `process_slug()` immediately invokes `audit_evidence()` a second time on identical inputs.
   - **B4 (Redundant I/O + unbounded lists) — `write_review_sheet()` and `results` accumulation (`scripts/enrich_pilot.py:645-647, 848`):** `write_review_sheet()` re-reads every `<slug>.json` file from disk at end-of-run (`N` extra file reads + JSON parses), and `results` + `chunk_cache` retain all processed records in memory (bounded at ~56 MiB for all 20,930 shard records, negligible for $\le 1,000$).
   - **B5 (Offline CLI bugs in `scripts/enrich_pilot.py`):** (a) `from scripts.quality_gate` fails without `PYTHONPATH=.` (line 114); (b) `--output-dir` outside `ROOT` raises `ValueError` at `REVIEW_SHEET.relative_to(ROOT)` (line 583); (c) undefined `_counts_line` raises `NameError` at line 875; (d) `--min-tier` references undefined `log` at line 975; (e) `PILOT_SLUGS` is hardcoded to 20 slugs.

---

## 5. Feasibility Estimates (Offline vs. Live)

### 5.1 Offline Feasibility (Dry-Run & Full Post-LLM Validation)
Based directly on the measured benchmarks in Section 3:

| Batch Size (`N`) | Dry-Run Wall Time | Full Offline (No `fsync`) | Full Offline (With `fsync` + Checkpoint) | Peak RSS | Offline Verdict |
|---:|---:|---:|---:|---:|---|
| **100** | **0.16 s** | **0.19 s** | **0.23 s** | ~40.6–40.9 MiB | **FEASIBLE (sub-second)** |
| **500** | **0.17 s** | **0.74 s** | **0.80 s** | ~43.3–44.0 MiB | **FEASIBLE (sub-second)** |
| **1,000** | **0.21 s** | **0.85 s** | **2.51 s** | ~49.3–51.4 MiB | **FEASIBLE (< 3 s)** |

*(Caveat: `scripts/enrich_pilot.py` itself requires fixing the 20-slug `PILOT_SLUGS` limit and the CLI bugs in §2.1 before running N = 100/500/1,000 directly via the script.)*

### 5.2 Live Enrichment Time Lower Bound (FreeLLMAPI RPS Throttle)
In `scripts/llm/freellmapi.py:65, 130-149`, `FreeLLMClient` enforces a module-wide `_RateLimiter` with default `WRECKSHIP_LLM_RPS = 0.5`, giving `min_interval = 1.0 / 0.5 = 2.0 s` between consecutive HTTP request **starts**. Because `enrich_pilot.py` processes records sequentially, each request waits $\ge 2.0\text{ s}$ from the previous request start (if LLM latency $L \le 2.0\text{ s}$), or takes $L$ if $L > 2.0\text{ s}$:

$$\text{Lower Bound (to last request start)} = (N - 1) \times 2.0\text{ s}$$
$$\text{Lower Bound (incl. final response } L \approx 2.0\text{ s)} \approx N \times 2.0\text{ s}$$

| Batch Size (`N`) | Minimum Start-to-Last-Start (`(N-1)*2s`) | Minimum Total Wall-Clock (`L ≈ 2s`) | Realistic Sequential (`L = 5s`, 0 retries) | Notes / Failure Modes |
|---:|---:|---:|---:|---|
| **100** | **198 s** (3m 18s) | **200 s** (3m 20s) | ~500 s (8m 20s) | Fits comfortably in single CI/local run |
| **500** | **998 s** (16m 38s) | **1,000 s** (16m 40s) | ~2,500 s (41m 40s) | Needs stable checkpointing (JSONL append vs $O(N^2)$ rewrite) |
| **1,000** | **1,998 s** (33m 18s) | **2,000 s** (33m 20s) | ~5,000 s (1h 23m) | Any HTTP 429 (`Retry-After` up to 60 s) or 4-attempt backoff (`min(2^a, 30)`) extends total time substantially |

*(For reference, full-catalogue live enrichment of 20,930 records at 0.5 RPS has a strict lower bound of $(20930-1) \times 2.0 = 41,858\text{ s} \approx 11.63\text{ hours}$.)*
