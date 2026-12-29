# Phase 2L — Quality Gate Prerequisite Fix Report (K1-QG-04 / K1-QG-08)

**Phase:** 2L
**Date:** 2026-12-29
**Wings:** W6 — Provenance / Quality Gate; W7 — Adversarial / Independent Audit
**Status of prerequisites:** FIXED (Phase 2K commit `66cf25db`), re-verified green on
`phase2l/live-enrichment-100` before any live run.

## 1. Why these are prerequisites

The live pipeline (`evaluate_enrichment` → `process_slug` routing) depends on two
gate helpers that previously had defects. Live enrichment must not run on a
gate with known defects:

- **K1-QG-04** — `_deduplicate_findings` raised `KeyError` when two distinct
  findings shared the same `code` but had different `field` values (the dedup
  key must be composite, and must tolerate missing `field`).
- **K1-QG-08** — falsy/unknown `validation.ok` values (e.g. `0`, `"false"`,
  `None`, `0.0`, `"null"`) were sometimes treated as passing, inverting the
  gate. The rule is: **only `True` is ok; every other value fails closed.**

## 2. Fixes (in `scripts/quality_gate.py`)

- `_norm_severity` (line ~44): unknown / `None` / empty severity → `"major"`
  (fails CLOSED; never upgrades severity).
- `_is_validation_ok_false` (line ~54): returns `True` only for a genuine `True`;
  `None`, `0`, `0.0`, strings `"0"`/`"false"`/`"none"`/`"null"` (case-insensitive)
  and ANY unknown value → `ok = False`.
- `_deduplicate_findings` (line ~82): key = `(code, str(field), message)` when a
  `field` is present, else `(code, message)`; most-severe finding wins; distinct
  fields sharing a code no longer collide. No `KeyError` path remains.

## 3. Regression coverage (`tests/test_adversarial_k3.py`, §16)

| Probe | Asserts |
|---|---|
| `test_k3_k1_qg_04_distinct_fields_share_code` | distinct fields sharing a code survive dedup without KeyError |
| `test_k3_k1_qg_04_missing_keys_no_keyerror` | findings with no `field`/`message` keys do not raise |
| `test_k3_k1_qg_08_validation_ok_falsy_coercion` | 10 falsy/unknown inputs + `True` control all coerce correctly |
| `test_k3_k1_qg_08_string_false_end_to_end` | string `"false"` + errors → `REJECTED`; `ok=0` no errors → `QUARANTINED` |
| `test_k3_severity_consistency_fails_closed` | unknown severity normalizes to `major` |

## 4. Re-verification on this branch (W7)

```bash
python3 tests/test_quality_gate.py    # 50/50 PASS
python3 tests/test_adversarial_k3.py  # 20/20 PASS
python3 -m pytest <roster> -q         # 193 passed (14 expected cosmetic warnings)
```

**Verdict:** Prerequisites satisfied. The quality gate is defect-free for
severity-driven decisioning and falsy-`ok` handling; live enrichment may proceed
against it. No gate was weakened to make a build pass (shared rule §2).
