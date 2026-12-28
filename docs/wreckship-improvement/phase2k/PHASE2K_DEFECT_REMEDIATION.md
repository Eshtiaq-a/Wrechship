# Phase 2K — Defect Remediation Report (Deliverable 9)

Date: 2026-12-28 · Branch: `migration/claude-code-agent-organisation`
· Author: Chief Orchestrator (00), with Quality (13) + Adversarial
(31) regression probes. Machine-readable mirror:
`.claude/orchestration/DEFECT_REGISTER.md` (D-01…D-07).

Method (per assignment §6): each outstanding issue was **reproduced or
re-verified, not assumed** — targeted probes were written into
`tests/test_adversarial_k3.py` (§16 "K1-QG-04 / K1-QG-08 direct
regression probes", 5 new cases), and each probe was run against the
current gate code.

## 1. K1-QG-04 — `_deduplicate_findings` KeyError / dropped distinct findings

- **Reproduction:** findings with missing `code`/`field`/`message` keys
  and two distinct `no_provenance` findings sharing a code.
- **Verified behavior (fixed in place during Phase 2K):**
  dedup keys on `(code, field, message)` when a field is present and
  `(code, message)` for correlated same-evidence signals when the field
  is absent; most-severe severity wins on exact duplicates; missing
  keys no longer raise `KeyError`.
- **Regression probes (new this session):**
  `test_k3_k1_qg_04_distinct_fields_share_code`,
  `test_k3_k1_qg_04_missing_keys_no_keyerror`.
- **Status: PASSED** (both probes green; no code change needed — fix
  was already committed, this session adds the missing direct probes).

## 2. K1-QG-08 — `validation.ok` handling for `0`, `None`, string `"false"`

- **Reproduction:** `_is_validation_ok_false` fed `0`, `0.0`, `None`,
  `"0"`, `"false"`, `"none"`, `"null"`, `"False"`, `"banana"`,
  `False`; control `True`.
- **Verified behavior:** only boolean `True` means ok; every other
  value (including unknown strings) fails safe to ok=False.
  End-to-end: `validation={"ok": "false", "errors": ["e1"]}` →
  REJECTED; `ok=0` with no errors → major `validation_failed` →
  QUARANTINED, never APPROVED.
- **Regression probes (new this session):**
  `test_k3_k1_qg_08_validation_ok_falsy_coercion`,
  `test_k3_k1_qg_08_string_false_end_to_end`.
- **Status: PASSED.**

## 3. Correlated-signal deduplication

- **Reproduction:** two correlated findings (same code+message, no
  field, minor vs major).
- **Verified behavior:** collapse to one finding, most-severe wins;
  distinct defects (different field or message) never dropped.
- **Coverage:** group-2 assertion inside
  `test_k3_k1_qg_04_distinct_fields_share_code`.
- **Status: PASSED.**

## 4. Severity consistency

- **Reproduction:** `_norm_severity` fed `"CRITICAL"`, `"Major"`,
  `None`, `""`, `"bogus"`, `3`, `[]`.
- **Verified behavior:** known levels normalize case-insensitively;
  everything unknown fails CLOSED to `major` (never `minor`).
- **Regression probe (new this session):**
  `test_k3_severity_consistency_fails_closed`.
- **Status: PASSED.**

## 5. Evidence and provenance live-response verification

- **Status: NOT TESTED (by design).** Live LLM responses are
  owner-gated and the assignment forbids live enrichment execution.
  G1 (`scripts/llm/evidence.py`) and G2
  (`scripts/llm/provenance.py`) are verified offline: recorded
  evidence strings, mocked-LLM integration tests
  (`tests/test_integration.py`, `tests/test_enrich_pilot_integration.py`),
  and the K15 (49) + K3 probe suites. 08's retry/timeout/429 paths are
  unit-tested against a stubbed gateway.
- **Disposition:** re-verify with a live sample when Phase 2L opens
  (100-record controlled run). Tracked in the defect register as
  D-05.

## 6. Security findings from the Phase 2K report

- **Re-verified this session:**
  - K8-SEC-01 XSS escaping (`escHtml` on interpolations in
    `functions/wreck/[slug].js`) — present in source.
  - `FREELLMAPI_API_KEY` appears only in `.env` (gitignored) and
    env-reading code — grep over tracked files + reports: no key
    values committed.
  - Catalogue mutation paths: no tracked script writes
    `data/incidents.js` outside the owner-gated migration role (23);
    `chore/auto-wrecks-*` / `chore/wikidata-ingest-*` merge ban in
    `.claude/rules/SHARED-RULES.md` + CI check spec (26).
  - K14-QF-02 fields (`pending_human_review` / `human_approval_required:
    true` / `auto_approved: false`) verified present on the 100-record
    pilot artifacts and enforced by K3 area 15.
- **Status: PASSED** (no new security findings this session).

## 7. Git remote/main synchronization

- **Evidence (re-checked this session):** `git rev-parse HEAD` ==
  `git rev-parse origin/main` == `ec5e6e0dd287a7c368badcc560d5234cd383ca32`;
  working tree clean at baseline.
- **Status: VERIFIED.**

## Summary

| Issue | Status |
|---|---|
| K1-QG-04 dedup + KeyError safety | PASSED (2 new probes) |
| K1-QG-08 falsy `ok` coercion | PASSED (2 new probes) |
| Correlated-signal dedup | PASSED (covered) |
| Severity consistency (fail-closed) | PASSED (1 new probe) |
| Live-response verification | NOT TESTED (owner-gated; Phase 2L) |
| Security findings | PASSED (re-verified) |
| Git remote/main sync | VERIFIED |

Full suite after changes: 50/50 self-runner, 193 passed pytest, 20/20
k3 self-runner, 14 warnings (13 known-cosmetic provenance + 1
cosmetic). No failures, no suppressed tests.
