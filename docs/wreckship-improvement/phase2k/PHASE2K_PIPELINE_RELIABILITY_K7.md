# Phase 2K — Pipeline Reliability Audit (K7)

**Agent:** K7 (Pipeline Reliability Engineer)  
**Target:** `scripts/enrich_pilot.py` (992 lines) and supporting modules (`scripts/llm/freellmapi.py`, `scripts/llm/prompts.py`, `scripts/quality_gate.py`)  
**Mode:** Read-only on production code and tests; dry-run probes and local in-process HTTP stub only ($0, zero live LLM calls, `data/incidents.js` untouched).  
**Date:** 2026-12-24

---

## 1. Executive Summary

`scripts/enrich_pilot.py` is **not runnable out of the box** and has multiple high-severity reliability defects that block Phase 2K batch execution:

1. **Immediate import crash (`K7-PL-01`, Critical):** Running `python3 scripts/enrich_pilot.py ...` exits with code `4` (`ModuleNotFoundError: No module named 'scripts'`) because `sys.path` inserts `ROOT / "scripts"` instead of `ROOT`.
2. **Unconditional crash on completion (`K7-PL-02`, Critical):** Even with `PYTHONPATH=.`, every normal run (dry-run or live) crashes at line 875 with `NameError: name '_counts_line' is not defined` (`EXIT=1`), *after* writing `pilot_summary.json` with `"exit_code": 0`.
3. **Broken CLI flags & `--output-dir` (`K7-PL-03`, `K7-PL-04`, `K7-PL-05`, `K7-PL-08`, High/Medium):**
   - `--output-dir /tmp/...` and relative `--output-dir data/...` both crash in `write_summary()` with `ValueError: ... is not in the subpath of ...`.
   - `--min-tier` crashes immediately in `main()` with `NameError: name 'log' is not defined`, and tier filtering is unimplemented.
   - `--prompt-version pv-2` calls `build_system_prompt()` without `version`, silently sending the `pv-1` system prompt.
   - `--live` flag does not exist (exits `2`); there is no `--input` flag (hardcoded to 20 `PILOT_SLUGS`).
4. **Missing & inconsistent artifacts (`K7-PL-06`, `K7-PL-07`, High):** Only 4 of 8 requested Phase 2K artifacts are produced (`REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`). `rejected_records.json`, `quarantined_records.json`, `provenance_report.json`, and `evidence_audit.json` are never produced, `pilot_execution.log` does not match `execution.log`, and `pilot_summary.json`'s `decisions_by_type` is **always** `{"unknown": N}` even in live runs because `quality_gate` is not copied onto `pilot_results.json` entries.
5. **Checkpoint / Resume & Malformed Input gaps (`K7-PL-09`–`K7-PL-13`, Medium/Low):** `--dry-run --reset-checkpoint` mutates `.checkpoint.json`; resuming overwrites `pilot_results.json`/`pilot_summary.json`/`REVIEW_SHEET.md` with bare `skipped:checkpoint_processed` stubs and retries `validation_rejected` records; corrupt `index.json`, non-dict records, or non-string `src` items cause unhandled crashes.

---

## 2. Architecture & Flag Inspection (`scripts/enrich_pilot.py`)

| Flag / Feature | Actual Behavior in `scripts/enrich_pilot.py` | Status |
|---|---|---|
| `--dry-run` | Previews prompts without LLM calls (`lines 355–369`), emits artifacts, does not call `save_checkpoint` (`line 855`), **except** `--reset-checkpoint` still archives `.checkpoint.json` (`lines 736–741`) and crashes at `_counts_line` (`line 875`). | **FAIL** |
| `--live` | **Does not exist** in `argparse` (`lines 928–945`). Live mode is the implicit default when `--dry-run` is omitted and `FREELLMAPI_API_KEY` (or `--key`) is set. | **MISSING** |
| `--min-tier {A,B,C,D}` | Sets `os.environ["WRECKSHIP_MIN_TIER"]` then crashes at `log.write(...)` (`line 976`, `NameError`). `min_tier` param (`line 727`) is unused; no other file in `scripts/` reads `WRECKSHIP_MIN_TIER`. | **BROKEN** |
| `--output-dir PATH` | Fails on any path outside `ROOT` (e.g. `/tmp/...`) AND on relative paths inside `ROOT` (e.g. `data/enrichments/...`) because `PILOT_DIR` is not `.resolve()`d and `write_summary()`/`process_slug()` call `.relative_to(ROOT)` (`lines 477, 583–586`). | **BROKEN** |
| `--prompt-version {pv-1,pv-2}` | Passed to `build_user_prompt` (`line 350`) and `validate_output` (`line 403`), **omitted** in `build_system_prompt()` (`line 374`). | **BROKEN** |
| `--limit N` | `if limit:` (`line 744`) skips `0` (runs all 20); negative `N` slices `PILOT_SLUGS[:N]` (runs `20 + N`). | **BUGGY** |
| Checkpoint handling | Atomic temp-file + `fsync` + `os.replace` (`lines 234–241`), saved once per slug in live mode (`line 856`). Migrates legacy `"done"` to pending (`lines 820–825`). Only `"processed"` and `"skipped:*"` are skipped on resume; `"validation_rejected"` and `"failed:*"` are retried. | **PARTIAL** |

---

## 3. Dry-Run Verification & Artifact Consistency (5 Records)

### Test Run (into `data/enrichments/phase2k/scratch_k7` with `PYTHONPATH=.` and absolute `--output-dir`)

**Command:**
```bash
PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --limit 5 --output-dir "/Users/eshtiaqahmad/ship wrech /data/enrichments/phase2k/scratch_k7"
```

**Actual Output (truncated middle `DRY` lines):**
```text
2026-12-24T16:59:31.944610+00:00 DRY   titanic (RMS Titanic) prompt previewed; no API call; checkpoint untouched
... (5 DRY lines total) ...
2026-12-24T16:59:31.946470+00:00 SUMMARY {"counts": {"dry_run_previewed": 5}, "decisions_by_type": {"unknown": 5}}
Traceback (most recent call last):
  File "/Users/eshtiaqahmad/ship wrech /scripts/enrich_pilot.py", line 992, in <module>
    sys.exit(main())
  ...
  File "/Users/eshtiaqahmad/ship wrech /scripts/enrich_pilot.py", line 875, in run_pilot
    f"{_counts_line(results)}")
       ^^^^^^^^^^^^
NameError: name '_counts_line' is not defined
EXIT=1
```

### Artifact Inventory & Consistency Check

| Required Artifact | Produced? | Actual Filename / Notes | Consistency Result |
|---|---|---|---|
| `pilot_results.json` | Yes | `pilot_results.json` (2,951 B) | 5 records, all `outcome: "dry_run_previewed"`, `llm_attempted: false` |
| `pilot_summary.json` | Yes | `pilot_summary.json` (922 B) | `counts: {"dry_run_previewed": 5}` matches; `decisions_by_type: {"unknown": 5}`; **`exit_code: 0` contradicts actual process `EXIT=1`** |
| `REVIEW_SHEET.md` | Yes | `REVIEW_SHEET.md` (1,987 B) | 5 markdown sections matching the 5 slugs (header still says `Phase 2F`) |
| `execution.log` | **Renamed** | `pilot_execution.log` (886 B) | 5 `DRY` lines + `SUMMARY` line + `run finished` footer |
| `rejected_records.json` | **NO** | Not implemented in `enrich_pilot.py` | Missing |
| `quarantined_records.json` | **NO** | Not implemented in `enrich_pilot.py` | Missing |
| `provenance_report.json` | **NO** | Not implemented in `enrich_pilot.py` | Missing |
| `evidence_audit.json` | **NO** | Not implemented in `enrich_pilot.py` | Missing |

**Note on `/tmp` scratch run:** Running with `--output-dir /tmp/k7_scratch_tmp` (even with `PYTHONPATH=.`) crashed earlier in `write_summary()`, emitting only `REVIEW_SHEET.md`, `pilot_results.json`, and an unclosed `pilot_execution.log` (no `pilot_summary.json`).

---

## 4. Defect Log & Reliability Probes

### `K7-PL-01` — Unqualified `python3 scripts/enrich_pilot.py` fails import (`EXIT=4`)
- **Severity:** CRITICAL
- **Scenario:** Standard CLI invocation without `PYTHONPATH=.`.
- **Command:**
  ```bash
  python3 scripts/enrich_pilot.py --dry-run --limit 5 --output-dir /tmp/k7_scratch_tmp
  ```
- **Actual Output:**
  ```text
  ERROR: LLM module import failed: ModuleNotFoundError: No module named 'scripts'
  EXIT_CODE=4
  ```
- **Root Cause:** `scripts/enrich_pilot.py:106` executes `sys.path.insert(0, str(ROOT / "scripts"))` instead of `ROOT`, while line `124` executes `from scripts.quality_gate import evaluate_enrichment`.
- **Proposed Fix:** Insert `str(ROOT)` into `sys.path` (`sys.path.insert(0, str(ROOT))`), or import `from quality_gate import evaluate_enrichment`.

---

### `K7-PL-02` — Undefined `_counts_line()` causes `NameError` (`EXIT=1`) on every normal run
- **Severity:** CRITICAL
- **Scenario:** Every dry-run or live run that reaches the end of `run_pilot()`.
- **Command:**
  ```bash
  PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --limit 5 --output-dir "/Users/eshtiaqahmad/ship wrech /data/enrichments/phase2k/scratch_k7"
  ```
- **Actual Output:**
  ```text
  NameError: name '_counts_line' is not defined
  EXIT=1
  ```
  Meanwhile `pilot_summary.json` recorded `"exit_code": 0`.
- **Root Cause:** `scripts/enrich_pilot.py:875` calls `_counts_line(results)` which is never defined in the file.
- **Proposed Fix:** Define `def _counts_line(results): return ", ".join(f"{k}={v}" for k, v in sorted(write_summary_counts(results).items()))`.

---

### `K7-PL-03` — `--output-dir` crashes on `/tmp/...` and relative repo paths
- **Severity:** HIGH
- **Scenario:** Passing `--output-dir /tmp/k7_scratch_tmp` or relative `--output-dir data/enrichments/phase2k/scratch_k7`.
- **Command:**
  ```bash
  PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --limit 5 --output-dir /tmp/k7_scratch_tmp
  PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --limit 5 --output-dir data/enrichments/phase2k/scratch_k7
  ```
- **Actual Output:**
  ```text
  ValueError: '/tmp/k7_scratch_tmp/REVIEW_SHEET.md' is not in the subpath of '/Users/eshtiaqahmad/ship wrech '
  EXIT_CODE=1
  ```
  (Identical `ValueError` for relative `'data/enrichments/phase2k/scratch_k7/REVIEW_SHEET.md'`; `pilot_summary.json` is never written.)
- **Root Cause:** `main()` (`line 949`) stores `Path(args.output_dir)` unresolved, and `write_summary()` (`lines 583–586`) + `process_slug()` (`line 477`) call `.relative_to(ROOT)` unconditionally.
- **Proposed Fix:** Resolve `PILOT_DIR = Path(args.output_dir).resolve()` and use a helper `_rel_or_abs(p, ROOT)` that falls back to `str(p)` on `ValueError`.

---

### `K7-PL-04` — `--min-tier` crashes immediately with `NameError` and has no filtering implementation
- **Severity:** HIGH
- **Scenario:** Passing `--min-tier A` (or `B`/`C`/`D`).
- **Command:**
  ```bash
  PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --limit 1 --min-tier A --output-dir "/Users/eshtiaqahmad/ship wrech /data/enrichments/phase2k/scratch_k7"
  ```
- **Actual Output:**
  ```text
  File "/Users/eshtiaqahmad/ship wrech /scripts/enrich_pilot.py", line 976, in main
      log.write(f"MIN_TIER configured: {args.min_tier}")
      ^^^
  NameError: name 'log' is not defined
  EXIT=1
  ```
- **Root Cause:** `log` is local to `run_pilot()`, not `main()`. Furthermore, `run_pilot(..., min_tier=...)` (`line 727`) never reads `min_tier`, and repo-wide grep shows no module reads `WRECKSHIP_MIN_TIER` or provides `quality_filter`.
- **Proposed Fix:** Remove `log.write` from `main()`, log `min_tier` inside `run_pilot()` after `RunLog` creation, and wire tier filtering to `data/quality/records.json` / `scripts/quality_score.py`.

---

### `K7-PL-05` — `--prompt-version pv-2` silently sends `pv-1` system prompt
- **Severity:** HIGH
- **Scenario:** Live-mode probe against local in-process HTTP stub with `--prompt-version pv-2`.
- **Command:** Local Python stub (`ep.PROMPT_VERSION = "pv-2"`, `ep.run_pilot(...)` for `royal-oak`).
- **Actual Output:**
  ```text
  pv-2 selected -> system prompt has 'PHASE 2G pv-2 RULES': False
  ```
- **Root Cause:** `process_slug()` (`line 374`) calls `build_system_prompt()` with no arguments (default `"pv-1"` in `scripts/llm/prompts.py:92`), whereas `build_user_prompt()` (`line 350`) and `validate_output()` (`line 403`) pass `version=str(PROMPT_VERSION)`.
- **Proposed Fix:** Change line 374 to `build_system_prompt(version=str(PROMPT_VERSION))`.

---

### `K7-PL-06` — 5 of 8 required Phase 2K artifacts missing or misnamed; summary schema drift
- **Severity:** HIGH
- **Scenario:** Checking produced artifacts in `scratch_k7` after dry-run and live-stub runs.
- **Actual Output:** Produced only `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log` (plus `{slug}.json` and `usage_log.jsonl` in live mode). Missing: `rejected_records.json`, `quarantined_records.json`, `provenance_report.json`, `evidence_audit.json`, `execution.log`. Additionally, docstring (`line 10`) specifies `total_records`, `timestamp`, `exit_status`, which are absent from `pilot_summary.json`.
- **Root Cause:** `enrich_pilot.py` was never updated to emit the Phase 2K split/audit JSONs or `execution.log` filename.
- **Proposed Fix:** Add writers for `rejected_records.json`, `quarantined_records.json`, `provenance_report.json`, `evidence_audit.json`, and standardize on `execution.log` (or symlink/dual-write for backward compatibility).

---

### `K7-PL-07` — `decisions_by_type` in `pilot_summary.json` is always `"unknown"` even in live mode
- **Severity:** HIGH
- **Scenario:** Live-stub run where `royal-oak` / `khukri` / `dorsetshire` / `lexington` ran through `evaluate_enrichment()` and received `QUARANTINED` or `REJECTED` in `{slug}.json`.
- **Actual Output:**
  ```text
  Run1 royal-oak.json decision: {'decision': 'QUARANTINED', ...}
  Run1 summary: ... 'decisions_by_type': {'unknown': 1}
  ```
  (Same in `pilot_execution.log`: `SUMMARY {"counts": {"validation_rejected": 3}, "decisions_by_type": {"unknown": 3}}`.)
- **Root Cause:** `process_slug()` writes `quality_gate`, `evidence_audit_summary`, and `provenance_summary` to `out_doc` (`lines 455–470`), never to `entry` (`results` list). `write_summary()` (`line 565`), `write_decisions_by_type()` (`line 893`), and `write_review_sheet()` (`lines 681–687`) read `e.get("quality_gate", {})` from `results` entries.
- **Proposed Fix:** Copy `quality_gate`, `evidence_audit_summary`, and `provenance_summary` onto `entry` in `process_slug()`.

---

### `K7-PL-08` — Missing `--live` and `--input` CLI flags; missing API key exits `3` without artifacts
- **Severity:** MEDIUM
- **Scenario:** Calling `--live` or invoking live mode with `FREELLMAPI_API_KEY=""`.
- **Command:**
  ```bash
  PYTHONPATH=. python3 scripts/enrich_pilot.py --live --output-dir "/Users/eshtiaqahmad/ship wrech /data/enrichments/phase2k/scratch_k7"
  FREELLMAPI_API_KEY="" PYTHONPATH=. python3 scripts/enrich_pilot.py --limit 1 --output-dir "/Users/eshtiaqahmad/ship wrech /data/enrichments/phase2k/scratch_k7"
  ```
- **Actual Output:**
  ```text
  enrich_pilot.py: error: unrecognized arguments: --live
  EXIT=2
  ERROR: FREELLMAPI_API_KEY not set (live mode requires the key; ...)
  EXIT=3
  ```
- **Root Cause:** `argparse` (`lines 928–945`) omits `--live` and `--input`, and hardcodes `PILOT_SLUGS` (20 records). `main()` also checks `if not args.dry_run and not key:` twice (`lines 967–970, 978–982`).
- **Proposed Fix:** Add `--live` (mutually exclusive with `--dry-run`) and `--input` for batch runs; deduplicate the key check.

---

### `K7-PL-09` — `--dry-run --reset-checkpoint` mutates `.checkpoint.json` on disk
- **Severity:** MEDIUM
- **Scenario:** Running dry-run alongside `--reset-checkpoint` when a checkpoint file exists.
- **Command:**
  ```bash
  echo '{"titanic": "processed"}' > data/enrichments/phase2k/scratch_k7/.checkpoint.json
  PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run --reset-checkpoint --limit 1 --output-dir "/Users/eshtiaqahmad/ship wrech /data/enrichments/phase2k/scratch_k7"
  ```
- **Actual Output:**
  ```text
  2026-12-24T16:58:29.331602+00:00 RESET checkpoint reset (archived as .checkpoint.json.stale-20261224T165829Z)
  ```
  `.checkpoint.json` was renamed to `.checkpoint.json.stale-20261224T165829Z`.
- **Root Cause:** `run_pilot()` (`lines 736–741`) calls `reset_checkpoint()` regardless of `dry_run`.
- **Proposed Fix:** Guard `if reset and not dry_run:`.

---

### `K7-PL-10` — Checkpoint corruption & resume reliability gaps
- **Severity:** MEDIUM
- **Scenarios & Actual Outputs:**
  1. **Corrupted `.checkpoint.json` (`{truncated json`):** `ep.load_checkpoint()` silently returned `{}` with zero warning or backup, risking duplicate LLM spend.
  2. **Legacy `"done"` in dry-run:** Logged `MIGR khukri legacy 'done' checkpoint migrated to pending` while leaving `'khukri': 'done'` on disk (dry-run), and skipped `'dorsetshire': 'processed'` as `skipped:checkpoint_processed`.
  3. **Interrupted mid-run (`KeyboardInterrupt` during 2nd slug) & resume:**
     - After interrupt: `.checkpoint.json` saved `{'khukri': 'validation_rejected'}` and `usage_log.jsonl` had 1 line; `pilot_results.json`, `pilot_summary.json`, and `REVIEW_SHEET.md` were NOT written.
     - On resume (bucket 5, 3 slugs): `LLM calls on resume (should be 2 for dorsetshire+lexington): 3` — `khukri` (`validation_rejected`) was **retried** and re-billed!
     - When a slug IS `"processed"`, `run_pilot()` (`lines 827–836`) appends a bare `skipped:checkpoint_processed` stub (`llm_attempted: False`) and overwrites `pilot_results.json`, `pilot_summary.json`, and `REVIEW_SHEET.md`, erasing prior enrichment metrics/tokens/review details.
- **Root Cause:** `load_checkpoint()` (`lines 244–252`) swallows `JSONDecodeError`; `run_pilot()` (`lines 827–850`) ignores `TERMINAL_OUTCOMES` (`validation_rejected`) and `is_processed()` (`line 269`, dead code), and rebuilds `results` from scratch instead of merging prior `{slug}.json`/`pilot_results.json`.
- **Proposed Fix:** Log and quarantine corrupt `.checkpoint.json`; load prior per-slug records into `results` on `skipped:checkpoint_processed`; add `--retry-rejected` instead of retrying `validation_rejected` unconditionally.

---

### `K7-PL-11` — Malformed, empty, and missing shard inputs cause unhandled crashes or wrong slugs
- **Severity:** MEDIUM
- **Scenarios & Actual Outputs (isolated `/tmp` shards dirs):**
  1. **Empty `index.json` (`{}`):** Caught by parse guard -> `EXIT=1`, `{'failed:parse_guard': 2}` (good).
  2. **Empty `slugs` map (`{"total": 20930, "slugs": {}}`):** All slugs skipped as `skipped:slug_not_in_index` (then crashes at `_counts_line`).
  3. **Missing `shards/index.json`:** Does NOT fail as parse guard; emits 1 entry `{'slug': 'unknown', 'outcome': 'skipped:slug_not_in_index', ...}`!
  4. **Corrupt JSON `shards/index.json` (`{corrupt`):** Unhandled `JSONDecodeError` crash in `load_shards_index()` (`line 161`).
  5. **Non-dict chunk record (`[None]`):** Unhandled `TypeError: 'NoneType' object is not iterable` in `dict(chunk[ri])` (`line 213`).
  6. **Malformed `src` (`{"slug": "titanic", "src": [123, None]}`):** Unhandled `TypeError: sequence item 0: expected str instance, int found` in `build_user_prompt()` (`prompts.py:124`), crashing whole run.
  7. **Negative chunk index (`[0, -1]`):** `if ri >= len(chunk):` (`line 208`) fails to reject `ri < 0`, indexing from the end of `chunk` and processing the wrong record if slug matches.
- **Root Cause:** Missing structural validation in `load_shards_index()`, `resolve_pilot_records()`, and `process_slug()`.
- **Proposed Fix:** Treat missing/corrupt `index.json` as `parse_guard` failure; validate `0 <= ri < len(chunk)` and `isinstance(chunk[ri], dict)`; catch per-record `TypeError`/`ValueError` in `process_slug()`.

---

### `K7-PL-12` — `--limit 0` / negative `--limit` and filter flag precedence bugs
- **Severity:** LOW
- **Command & Actual Output:**
  ```text
  --limit 0  => SUMMARY {"counts": {"dry_run_previewed": 20}, ...}  (ran all 20 instead of 0)
  --limit -1 => SUMMARY {"counts": {"dry_run_previewed": 19}, ...}  (ran 19 instead of rejecting)
  ```
- **Root Cause:** `if limit:` (`line 744`) treats `0` as falsy; negative integers slice from the end. `--slug` and `--only-bucket` silently overwrite `limit` (`lines 746, 753`).
- **Proposed Fix:** Use `if limit is not None:`, validate `limit >= 0`, and reject conflicting filter combinations.

---

### `K7-PL-13` — Uncaught post-LLM exceptions / interrupts leave `RunLog` open and omit artifacts
- **Severity:** LOW
- **Scenario:** Simulated `KeyboardInterrupt` inside `validate_output()` on slug 2 of 3.
- **Actual Output:** Slug 1 persisted (`.checkpoint.json`, `khukri.json`, `usage_log.jsonl`), but `pilot_results.json`, `pilot_summary.json`, `REVIEW_SHEET.md` were absent and `pilot_execution.log` had no `run finished` footer.
- **Root Cause:** `run_pilot()` has no `try/finally` around the processing loop, and `process_slug()` only catches `FreeLLM*` errors around `client.chat()`.
- **Proposed Fix:** Wrap loop in `try/finally` to flush artifacts and close `RunLog` even on partial runs/interrupts.

---

### `K7-PL-14` — Code hygiene & stale metadata
- **Severity:** LOW
- **Details:** Duplicate `if not args.dry_run and not key:` check (`lines 967–970, 978–982`); `REVIEW_SHEET.md` title says `Phase 2F` (`line 600`); `out_doc["confidence"]` divides by hardcoded `4.0` (`line 446`); `is_processed()` (`line 269`) is unused.

---

## 5. Retry Behavior Verification (`scripts/llm/freellmapi.py`)

Probed `FreeLLMClient` via `enrich_pilot.py` and directly against a local in-process `HTTPServer` stub (`WRECKSHIP_LLM_RPS=100`, backoff sleep captured):
- **Retryable errors (`429`, `503` -> `200`):** `429` (`Retry-After: 0`) + `503` + `200` executed `3` attempts with sleeps `[0, 4.81, 0.009]` and succeeded on attempt 3.
- **Non-retryable (`401`):** Aborted immediately on attempt `1/4` (`1` request), raising `FreeLLMAPIError: POST /chat/completions: non-retryable HTTP 401 (attempt 1/4)` with API key scrubbed from `body_excerpt` (`{"error": "unauthorized ***REDACTED***"}`).
- **Assessment:** `FreeLLMClient` retry/scrubbing logic works per spec (`max_retries=4`, `min(2**attempt, 30)+jitter`, `Retry-After` capped at 60s), though `enrich_pilot.py` hardcodes `timeout=180` (`line 795`) with no CLI override.

---

## 6. Readiness Verdict

**NOT READY for Phase 2K scale-up (100/500/1000)** until `K7-PL-01` through `K7-PL-07` are fixed (especially `sys.path`, `_counts_line`, `--output-dir` `relative_to`, `--min-tier`, `build_system_prompt(version=...)`, `decisions_by_type`, and missing Phase 2K artifacts + `--input` support).
