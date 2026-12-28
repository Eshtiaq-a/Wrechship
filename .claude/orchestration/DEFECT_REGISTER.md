# Wreckship — Defect Register (Phase 2K closure)

Owned by 00. Updated 2026-12-28 on
`migration/claude-code-agent-organisation`. Status values:
open / fixed-verified / accepted-risk (owner) / not-tested / blocked.
Evidence links point to files or commands, not to memory.

## D-01 — K1-QG-04: `_deduplicate_findings` dropped distinct findings sharing a code

- **Status:** fixed-verified (in place since the Phase 2K K1 fixes;
  regression-verified this session).
- **Fix:** dedup keys on `(code, field, message)` when a field is
  present; `(code, message)` for correlated same-evidence signals when
  field is absent; most-severe severity wins on exact duplicates
  (`scripts/quality_gate.py`, `_deduplicate_findings`).
- **Regression evidence:** `tests/test_adversarial_k3.py` —
  `test_k3_k1_qg_04_distinct_fields_share_code`,
  `test_k3_k1_qg_04_missing_keys_no_keyerror` (KeyError-safety:
  findings with missing `code`/`field`/`message` keys no longer crash;
  each distinct shape survives as its own group).

## D-02 — K1-QG-08: `validation.ok` falsy handling

- **Status:** fixed-verified.
- **Fix:** `_is_validation_ok_false` coerces: only boolean `True`
  means ok; `None`, `0`, `0.0`, strings `0/false/none/null`
  (case-insensitive) and ANY unknown value fail-safe to ok=False
  (`scripts/quality_gate.py`).
- **Regression evidence:** `tests/test_adversarial_k3.py` —
  `test_k3_k1_qg_08_validation_ok_falsy_coercion` (10 falsy inputs +
  True control) and `test_k3_k1_qg_08_string_false_end_to_end`
  (string `"false"` + errors → REJECTED; `ok=0` with no errors →
  QUARANTINED, never APPROVED).

## D-03 — Correlated-signal deduplication

- **Status:** fixed-verified (same mechanism as D-01: field-absent
  signals group by message content and collapse to the most severe).
- **Regression evidence:** covered by
  `test_k3_k1_qg_04_distinct_fields_share_code` group-2 assertion
  (correlated minor+major collapse to major, len==2 total).

## D-04 — Severity consistency (fail-closed normalization)

- **Status:** fixed-verified.
- **Fix:** `_norm_severity` normalizes known levels case-insensitively;
  unknown/missing/None/empty → `major` (never `minor`), so a malformed
  finding can never silently downgrade (K1-QG-02 lineage).
- **Regression evidence:** `tests/test_adversarial_k3.py` —
  `test_k3_severity_consistency_fails_closed` (6 bogus inputs, all →
  major).

## D-05 — Evidence and provenance live-response verification

- **Status:** not-tested (by design this session).
- **Reason:** live LLM responses are owner-gated and cost money at the
  provider level; the assignment forbids live enrichment execution.
  G1/G2 are verified OFFLINE against recorded evidence strings and the
  mocked-LLM integration tests (`tests/test_integration.py`,
  `tests/test_enrich_pilot_integration.py`, K15/K3 probe suites).
- **Disposition:** re-test with a live sample when Phase 2L opens
  (100-record controlled run); 08's retry/timeout paths are unit-tested
  with a stubbed gateway. Recorded here so "not tested" is explicit,
  not assumed.

## D-06 — Security findings documented in the Phase 2K report

- **Status:** fixed-verified.
- **Findings dispositioned:**
  - XSS in `functions/wreck/[slug].js` interpolations (K8-SEC-01):
    escaped via `escHtml` — verified in source.
  - Secret hygiene: `FREELLMAPI_API_KEY` lives only in `.env`
    (gitignored); grep of tracked files + reports finds no key values.
  - Catalogue-mutation paths: no script writes `data/incidents.js`
    except the owner-gated migration role (23); branch-merge rules
    enforced in CI check (26) and this register.
  - Auto-approval bypass: K14-QF-02 fields verified present on the
    100-record pilot artifacts and enforced by K3 area 15.
- **Regression evidence:** K3 area 15 probes; 32's audit scope
  (re-run triggers documented in `32-security-auditor.md`).

## D-07 — Git remote/main synchronization

- **Status:** verified.
- **Evidence:** `git rev-parse HEAD` == `git rev-parse origin/main` ==
  `ec5e6e0dd287a7c368badcc560d5234cd383ca32` (checked 2026-12-28);
  `git status --porcelain` clean at baseline. All 5 Phase 2K commits
  (3f5e41cb, e1bd8e06, 71abb122, 5873a77b, ec5e6e0d) are on main and
  pushed.

## Open items (non-blocking)

- D-05 live-response verification (owner-gated, Phase 2L).
- 13 cosmetic `PytestReturnNotNoneWarning`s in
  `tests/test_provenance.py` (expected, tracked; do not delete tests
  to silence them — see 29).
