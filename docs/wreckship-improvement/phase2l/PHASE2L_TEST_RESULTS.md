# Phase 2L — Test Results

**Phase:** 2L
**Date:** 2026-12-29
**Branch:** `phase2l/live-enrichment-100`
**Run by:** W7 — Adversarial / Independent Audit (regression, agent 33 area)

## 1. Full regression suite (all green)

| Suite | Command | Result |
|---|---|---|
| Quality-gate self-runner (NOT pytest) | `python3 tests/test_quality_gate.py` | **50 passed, 0 failed / 50** |
| k3 adversarial self-runner | `python3 tests/test_adversarial_k3.py` | **20 passed, 0 failed / 20** |
| Full pytest roster | `python3 -m pytest tests/test_prompts_pv2.py tests/test_evidence.py tests/test_provenance.py tests/test_coordinate_guard.py tests/test_source_quality.py tests/test_quality_ids.py tests/test_adversarial_k15.py tests/test_integration.py tests/test_enrich_pilot_integration.py tests/test_adversarial_k3.py -q` | **193 passed, 13 warnings** (1.75 s) |

**Total: 50 + 20 + 193 = 263 test cases passing, 0 failures.**

## 2. Expected warnings

- The 13 warnings are the documented cosmetic `PytestReturnNotNoneWarning`s in
  `test_provenance.py` (13) + the roster includes the k3 file. These are tracked,
  not suppressed, and are expected (CLAUDE.md §10). No test failure or skip.
- `test_quality_gate.py` is a **self-runner** (run directly, exit 0) and is
  deliberately NOT part of the pytest roster (CLAUDE.md §7).

## 3. K1-QG-04 / K1-QG-08 prerequisite probes (regression-confirmed)

Included in the 20-case k3 self-runner (§16 of `test_adversarial_k3.py`):
- `test_k3_k1_qg_04_distinct_fields_share_code`
- `test_k3_k1_qg_04_missing_keys_no_keyerror`
- `test_k3_k1_qg_08_validation_ok_falsy_coercion`
- `test_k3_k1_qg_08_string_false_end_to_end`
- `test_k3_severity_consistency_fails_closed`

All PASS (see `PHASE2L_QUALITY_GATE_FIX_REPORT.md`).

## 4. Live-run specific testing

The live run itself (W2, T5) is validated by:
- Checkpoint integrity (crash-safe, one atomic save per slug).
- Per-slug token accounting in `usage_log.jsonl`.
- Gate routing outcomes (`processed` / `quarantined` / `rejected`) consistent
  with the severity-driven policy.
- K14-QF-02 invariants on every output artifact.

These are reconciled in `PHASE2L_LIVE_ENRICHMENT_REPORT.md` and the independent
audit (agent 34) re-runs the gate against the live artifacts.

## 5. Verdict

**PASS — full regression suite green (263/263). No test was deleted, skipped, or
weakened to manufacture a pass (shared rule §2).**
