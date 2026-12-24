# PHASE2J_TEST_RESULTS

Phase: 2J | Role: J7/J14 — Test Suite Auditor | Date: 2026-12-24
Repository: `/Users/eshtiaqahmad/ship wrech ` (trailing space)
Branch at execution: `main` at `4fc4d46f` (post-merge). Suites also re-run on `phase2/security-and-ai-readiness` (`ae2bd933`) pre-merge; results identical.
Interpretation key: PASS = all assertions green, exit 0. FAIL = assertion mismatch or crash.

## 1. Suite matrix (post-merge `main`)
| Suite | Command | Result | Counts | Exit |
|---|---|---|---|---|
| prompts PV-2 | `python3 tests/test_prompts_pv2.py` | PASS | 19 passed / 0 failed | 0 |
| quality_gate | `python3 tests/test_quality_gate.py` | PASS | 50 passed / 0 failed | 0 |
| evidence | `python3 tests/test_evidence.py` | PASS | 32 passed / 0 failed | 0 |
| provenance | `python3 tests/test_provenance.py` | PASS | 13 passed / 0 failed | 0 |
| coordinate_guard | `python3 tests/test_coordinate_guard.py` | PASS | 43 passed / 0 failed | 0 |
| source_quality | `python3 tests/test_source_quality.py` | PASS | 15 passed / 0 failed | 0 |
| quality_ids | `python3 tests/test_quality_ids.py` | PASS | 0 checks / 0 failures ("All checks passed") | 0 |

**Total: 172 assertions passed, 0 failed. 7/7 suites green. Exit 0 across all.**

## 2. Per-suite details
- **prompts (19/19)**: all 19 assertions pass — 5 prompt-shape checks + 14 validation checks (PV-2 prompt, evidence schema, confidence clamping, severity dedup, fictional penalty, decision_reason prefix).
- **quality_gate (50/50)**: 50/50 after the Phase 2J fix. The 3 previously-failing assertions now pass:
  - "Decision reason mentions approval" (2 tests) — `quality_gate.py` APPROVED `decision_reason` now begins with the `APPROVED_FOR_HUMAN_REVIEW` literal.
  - "Fictional confidence low due to deduplicated critical defect" — `quality_gate.py` now applies the severity penalty to `factual_confidence` when `validation` is `None` (dedup'd critical defect).
- **evidence (32/32)**, **provenance (13/13)**, **coordinate_guard (43/43)**, **source_quality (15/15)**: all green, no changes needed.
- **quality_ids**: standalone integrity check ("All checks passed"), no numeric assertion count.

## 3. Exit codes
- `echo $?` after `test_quality_gate.py` on `main` → `0` (confirmed in this session).
- All 7 suites exit `0` individually. No suite exits non-zero.

## 4. Previously-failing tests (now passing)
- `test_quality_gate.py`: 3/50 assertions failing pre-fix → **50/50 passing post-fix** (both fixes in `scripts/quality_gate.py`).
- `test_prompts_pv2.py`: reported 16/19 in the desynced non-git copy; **19/19 in the git repo** (the 3 "phantom" failures were an artifact of the desynced copy's divergent `prompts.py`; the git repo's version passes fully).

## 5. Catalogue integrity (pre- and post-fix/post-merge)
- Pre-fix `data/incidents.js` SHA-256 = `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`
- Post-fix `data/incidents.js` SHA-256 = `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`
- Post-merge `main` catalogue SHA-256 = `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`
- **Catalogue unchanged across all three points.** (The `0f453c75…` figure reported by a previous Wave 2 source came from the desynced non-git copy and is not the authoritative baseline; the security subagent independently confirmed `a079589c…`.)

## 6. Test files modified
- `tests/test_quality_gate.py`: **NOT modified** — the 3 assertions are left as written; the fix was made in `scripts/quality_gate.py` (production code), not by weakening the tests.
- No test files deleted or skipped.

## 7. Gaps / not done
- Adversarial probes on `quality_gate.py` (edge cases: missing `validation` object, null `confidence`, empty `defects`) were **not** fully enumerated by the subagent before it went idle; the standard 50/50 suite is green, but a dedicated adversarial pass is still outstanding. This is recorded as a residual, non-blocking gap.
