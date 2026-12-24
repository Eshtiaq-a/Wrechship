# PHASE 2G WAVE 2 — FILE OWNERSHIP & INTERFACE CONTRACT (coordinator, 2026-12-23)

This wave hardens evidence integrity (`evidence.py`), adds honest provenance
trust levels, integrates a quality decision gate, and wires everything into the
pilot pipeline. It builds on the committed Phase 2G wave 1 work (`2d2830e5`).

## Environment (CRITICAL)

- Repo root: `/Users/eshtiaqahmad/ship wrech ` — **trailing space, ALWAYS quote paths**.
- Branch: `phase2/security-and-ai-readiness`. Never `main`. Never deploy. Never push.
- Python: `python3` (3.15, framework build). **pytest is NOT installed** — every
  test file is a self-running script that prints `PASS/FAIL` lines and
  `N passed, M failed, N total`.
- FreeLLMAPI: `http://127.0.0.1:31415/v1`, key in gitignored `.env`
  (`FREELLMAPI_API_KEY`). NEVER print, log, or commit the key.
- Gate 10 baseline: `data/incidents.js` SHA-256 =
  `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`
  Verify before and after your work: `shasum -a 256 data/incidents.js`.

## Non-negotiable preservation rules

1. NEVER modify `data/incidents.js`, `main`, CI workflows, or deployed files.
2. NEVER run `git reset`, `git clean`, `git checkout --`, `git stash`, or delete
   any file. The working tree has pre-existing untracked files that MUST survive.
3. NEVER touch `data/enrichments/pilot/.checkpoint.json` or the existing
   per-slug artifacts (`titanic.json`, …) except where your ownership says so.
4. No agent commits. The coordinator commits after review.
5. No mass enrichment. No live LLM calls by implementation agents. Testing uses
   fixtures, fake fetchers, and `--dry-run` (zero API calls) only.
6. Secrets never appear in code, tests, fixtures, logs, or reports.

## Ownership table (exclusive — touch ONLY your files)

| Agent | Writable files | Read-only everything else |
|---|---|---|
| G1 Evidence Auditor | `scripts/llm/evidence.py`, `tests/test_evidence.py`, `docs/wreckship-improvement/phase2g/PHASE2G_EVIDENCE_AUDIT_REPORT.md` | |
| G2 Provenance | `scripts/llm/provenance.py` (new), `tests/test_provenance.py` (new), `docs/wreckship-improvement/phase2g/PHASE2G_PROVENANCE_REPORT.md` | |
| G3 Quality Gate | `scripts/quality_gate.py` (new), `tests/test_quality_gate.py` (new), `docs/wreckship-improvement/phase2g/PHASE2G_QUALITY_INTEGRATION_REPORT.md` | `scripts/quality_score.py` read-only this wave (see below) |
| G4 Pilot Integration | `scripts/enrich_pilot.py`, `tests/test_enrich_pilot_integration.py` (new), regenerates `data/enrichments/pilot/REVIEW_SHEET.md` | |
| G5 Adversarial | `tests/test_evidence_adversarial.py` (new), `docs/wreckship-improvement/phase2g/PHASE2G_ADVERSARIAL_TEST_REPORT.md` — read-only on ALL implementation files | |
| G6 Architecture Audit | `docs/wreckship-improvement/phase2g/PHASE2G_ARCHITECTURE_AUDIT_WAVE2.md` — strictly read-only on all code | |
| Coordinator | `PHASE2G_MASTER_CHANGELOG.md`, this file | everything |

Note on `scripts/quality_score.py`: G3 must NOT modify it this wave. Its batch
output (`data/quality/*.json`) is committed and must stay byte-identical. All
enrichment-side scoring lives in the NEW `scripts/quality_gate.py`.

## Locked interfaces

### CHECK_RESULT (unchanged)

```python
{"ok": bool, "errors": [str], "flags": [str]}
```
`errors` ⇒ reject. `flags` ⇒ warning/record. Existing `errors`/`flags`
semantics of `evidence.py` are FROZEN: `fabricated_citation`,
`endorsed_perturbed_value` (errors); `evidence_knowledge_bleed`,
`unsubstantiated_value` (flags). Classifications
`verified|plausible|unverifiable|conflicting` keep their current meaning.

### G1 — `scripts/llm/evidence.py` (additive only)

```python
def audit_evidence(parsed, record, sources_consulted=None,
                   perturbation=None, other_records=None) -> dict
```
- `other_records` is a NEW optional keyword (default `None`). Backward compatible.
- The returned dict KEEPS its existing keys (`ok`, `errors`, `flags`,
  `evidence_classification`) with unchanged semantics, and GAINS one additive
  key: `findings`: list of `{"code": str, "severity_hint": "critical|major|minor",
  "field": str|None, "message": str}`.
- New detections arrive ONLY as `findings` entries (never as new `errors`/`flags`),
  so `prompts.py` pv-2 composition behavior is bit-for-bit unchanged this wave.
- Never treat model-generated semantic judgments ("Wikipedia confirms…") as proof.

### G2 — `scripts/llm/provenance.py` (NEW)

```python
TRUST_LEVELS = (0, 1, 2, 3, 4)

def assess_provenance(parsed: dict, record: dict,
                      sources_consulted: list[str] | None = None) -> dict
# OFFLINE ONLY. Returns:
# {"fields": {field: {"trust_level": 0..2, "reason": str, "url": str|None,
#                     "url_valid": bool|None}},
#  "summary": {"level_counts": {0:n,1:n,2:n}, "max_level": int, "ok": bool},
#  "errors": [str], "flags": [str]}
# Offline runs can NEVER return trust_level 3 or 4.

def verify_source_content(url: str, claim: str, fetch=None) -> dict
# fetch: callable(url) -> (http_status:int, body:str) | None.
# fetch=None (default) -> {"verified": False, "trust_level": 2,
#   "reason": "retrieval_not_performed"} — honest, never fabricated.
# Retrieval success + relevant passage identified -> trust_level 3.
# + surrounding context checked against the claim -> trust_level 4.
# Records "retrieved_at" (ISO-8601 UTC) and "source_hash" (sha256 of body)
# whenever content is actually retrieved. Failures (404/timeout/invalid)
# recorded honestly; trust never silently upgraded.

def evidence_trust_level(evidence_classification: str | None,
                         provenance_field: dict | None) -> int
# Combines G1 classification + G2 provenance into the review-sheet LEVEL 0..4.
```

Trust hierarchy (documented in the module docstring):
- LEVEL 0 — no evidence.
- LEVEL 1 — model-provided citation/quotation, not independently verified.
- LEVEL 2 — source URL validated (well-formed, http(s), host in record `src` or
  `sources_consulted`), content NOT retrieved.
- LEVEL 3 — source content independently retrieved AND a relevant passage identified.
- LEVEL 4 — retrieved passage directly supports the claim AND its context checked.
Citation presence is NEVER citation verification. A model quotation can never
qualify beyond LEVEL 1 unless content was actually retrieved and checked.

### G3 — `scripts/quality_gate.py` (NEW)

```python
SEVERITIES = ("critical", "major", "minor")
DECISIONS = ("APPROVED_FOR_HUMAN_REVIEW", "QUARANTINED", "REJECTED")

def evaluate_enrichment(parsed: dict, record: dict,
                        evidence_audit: dict | None,
                        provenance: dict | None,
                        validation: dict | None = None) -> dict
# Returns:
# {"findings": [{"severity": str, "code": str, "field": str|None, "message": str}],
#  "scores": {"factual_confidence": 0..1, "provenance_quality": 0..1,
#             "evidence_support": 0..1, "overall": 0..1},
#  "decision": one of DECISIONS, "decision_reason": str}
```
Decision policy (severity-driven, never score-driven):
- any CRITICAL finding OR validation errors ⇒ `REJECTED`
- any MAJOR finding (no critical) ⇒ `QUARANTINED`
- only MINOR / none ⇒ `APPROVED_FOR_HUMAN_REVIEW`
- scores are advisory; a high score can never upgrade a decision.
Severity mapping (G3 implements; G1 `severity_hint`s respected):
- CRITICAL: fabricated/false provenance, contradictory evidence, unsupported
  critical factual assertion, evidence copied from an unrelated record.
- MAJOR: unsupported claim, material date/numeric discrepancy, source relevance
  uncertainty. MINOR: missing optional citation, incomplete metadata, formatting.
- Correlated signals (e.g. knowledge-bleed flag AND unsupported-claim finding
  from the same evidence string) must not double-penalize the same defect twice
  in `scores` (document how de-duplication works).

### G4 — `scripts/enrich_pilot.py` (integration)

- New CLI flag `--prompt-version {pv-1,pv-2}` (default `pv-1`; pv-1 behavior
  byte-for-byte unchanged).
- New CLI flag `--rebuild-review-sheet`: regenerate `REVIEW_SHEET.md` from
  existing checkpoint + per-slug artifacts WITHOUT any LLM call and WITHOUT
  touching the checkpoint file.
- After validation of every processed attempt (accepted OR rejected), run
  offline: `evidence.audit_evidence`, `provenance.assess_provenance`,
  `quality_gate.evaluate_enrichment`; store results additively in the per-slug
  artifact (`evidence_audit`, `provenance`, `quality_decision`) and in the
  results entry. A failed evidence audit NEVER silently disappears — rejected
  records keep their findings in artifacts + review sheet.
- Checkpoint state machine values are UNCHANGED (`processed`,
  `validation_rejected`, `failed:*`, `skipped:*`). APPROVED/QUARANTINED/REJECTED
  are pipeline decisions recorded in artifacts + review sheet, not checkpoint states.
- Review sheet per candidate shows: original catalogue info, proposed
  enrichment, individual claims, citations, quoted evidence, evidence trust
  level (0–4), audit findings, quality score, approval recommendation, and the
  reason for quarantine/rejection. Generated even when zero records process.

## Test matrix (each agent runs its own; coordinator re-runs all)

```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/test_evidence.py
python3 tests/test_provenance.py            # new, G2
python3 tests/test_quality_gate.py          # new, G3
python3 tests/test_prompts_pv2.py           # must stay 19/19
python3 tests/test_coordinate_guard.py      # must stay 43/43
python3 tests/test_quality_ids.py           # must stay green
python3 tests/test_source_quality.py        # must stay 15/15
python3 tests/test_enrich_pilot_integration.py  # new, G4
python3 tests/test_evidence_adversarial.py  # new, G5
python3 scripts/llm/evidence.py             # module self-test must stay green
node scripts/build.mjs                      # build verification (coordinator)
```

## Deliverables

1. `PHASE2G_EVIDENCE_AUDIT_REPORT.md` (G1)
2. `PHASE2G_PROVENANCE_REPORT.md` (G2)
3. `PHASE2G_QUALITY_INTEGRATION_REPORT.md` (G3)
4. `PHASE2G_ADVERSARIAL_TEST_REPORT.md` (G5)
5. `PHASE2G_ARCHITECTURE_AUDIT_WAVE2.md` (G6)
6. `PHASE2G_MASTER_CHANGELOG.md` (coordinator)
7. Updated `data/enrichments/pilot/REVIEW_SHEET.md` (G4, no LLM calls)

Each report states: what existed before, what changed, why, tests executed with
ACTUAL command output, remaining risks, known limitations.

## STOP condition

After your deliverables: STOP. Report to the coordinator. No mass enrichment,
no live pilot re-run, no deploy, no commit.
