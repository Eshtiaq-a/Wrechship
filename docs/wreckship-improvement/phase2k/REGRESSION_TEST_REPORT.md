# Phase 2K Closure — Complete Regression Test Report (Deliverable 10)

Date: 2026-12-28/29 · Branch: `migration/claude-code-agent-organisation`
· Runner: regression-tester battery (agent 33 protocol, run by 00)

## Environment

- Python 3.15 (`/Library/Frameworks/Python.framework/Versions/3.15`), Node 24.16.0
- `npm install` → `npm run build` (exit 0) → `python3 scripts/generate_shards.py`
  (28 chunks × 750, index.json 575,908 bytes, 29 files added to dist)
- Working directory: `/Users/eshtiaqahmad/ship wrech` (trailing-space path, quoted)

## Commands (exact, per SHARED-RULES §2)

```bash
npm run build
python3 scripts/generate_shards.py
python3 tests/test_quality_gate.py
python3 -m pytest tests/test_prompts_pv2.py tests/test_evidence.py \
  tests/test_provenance.py tests/test_coordinate_guard.py \
  tests/test_source_quality.py tests/test_quality_ids.py \
  tests/test_adversarial_k15.py tests/test_integration.py \
  tests/test_enrich_pilot_integration.py tests/test_adversarial_k3.py -q
python3 tests/test_adversarial_k3.py
find dist -type f | wc -l
shasum -a 256 data/incidents.js
```

## Results (final run, post K1-QG regression probes)

| Suite | Result | Detail |
|---|---|---|
| `tests/test_quality_gate.py` (self-runner, 50 cases) | **50/50 PASS** | not a pytest file; run directly per CLAUDE.md §7 |
| pytest roster (10 files) | **193 passed, 0 failed, 14 warnings** | baseline was 188 passed; +5 new K1-QG/04/08 + correlated-dedup + severity probes in `test_adversarial_k3.py` |
| `tests/test_adversarial_k3.py` (self-runner) | **20/20 PASS** | 15 original areas + 5 new regression probes |
| dist file count | **7,719** | under 18,000 operational target; well under 20,000 hard limit |
| `data/incidents.js` SHA-256 | **match** | `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` |

## Warning audit

- 13× `PytestReturnNotNoneWarning` in `tests/test_provenance.py` —
  known-cosmetic (test functions returning bool instead of assert),
  tracked in the defect register; tests NOT deleted or weakened.
- 1× additional cosmetic warning class (pytest deprecation) in the
  k3 self-runner context. No failure, no suppression.

## Failure/blocked/not-tested classification (assignment §6)

- **Passed:** all 50 self-runner + 193 pytest + 20 k3 cases.
- **Failed:** 0.
- **Blocked:** 0.
- **Advisory:** 14 warnings (cosmetic, tracked).
- **Not tested:** live-LLM response verification (D-05, owner-gated,
  deferred to Phase 2L); 500/1000-record scale runs (on-demand dirs,
  not yet executed by design).

## Newly added regression coverage (this session)

In `tests/test_adversarial_k3.py` §16:

1. `test_k3_k1_qg_04_distinct_fields_share_code` — K1-QG-04: distinct
   fields sharing a code survive; exact duplicates collapse to
   most-severe; correlated same-evidence signals collapse.
2. `test_k3_k1_qg_04_missing_keys_no_keyerror` — K1-QG-04: findings
   with missing keys no longer raise `KeyError`.
3. `test_k3_k1_qg_08_validation_ok_falsy_coercion` — K1-QG-08: 10
   falsy inputs + True control for `validation.ok`.
4. `test_k3_k1_qg_08_string_false_end_to_end` — K1-QG-08: string
   `"false"` + errors → REJECTED; `ok=0` no errors → QUARANTINED.
5. `test_k3_severity_consistency_fails_closed` — unknown/None/empty
   severity → `major`, never `minor`.

## Verdict

**ATTESTED.** All suites green, invariants intact (catalogue SHA
match, dist gate under target). No tests suppressed or deleted.
Branch ready for 34's final audit and owner-authorized integration.
