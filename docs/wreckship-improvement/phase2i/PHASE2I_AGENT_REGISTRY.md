# Phase 2I — Agent Registry

**Branch:** `phase2/security-and-ai-readiness`
**HEAD at start:** `e37de1c0fc5d11d46a06b1e2d47588a4ff3a754e`
**Date:** 2026-12-23

---

## Agent Definitions

| ID | Role | Type | File Ownership | Wave | Status |
|----|------|------|----------------|------|--------|
| I0 | Chief Engineering Orchestrator | self | — | All | ACTIVE |
| I1 | Repository Baseline Auditor | self | READ-ONLY | 0 | NOT_STARTED |
| I2 | Phase 2H Defect Traceability Auditor | self | READ-ONLY | 0 | NOT_STARTED |
| I3 | Integration Architect | self | READ-ONLY | 0 | NOT_STARTED |
| I4 | Dynamic Renderer Security Engineer | self | `functions/wreck/[slug].js` | 1 | NOT_STARTED |
| I5 | Health Endpoint Security Engineer | self | `functions/health.js` | 1 | NOT_STARTED |
| I6 | Pilot Integration Lead | self | `scripts/enrich_pilot.py` | 1 | NOT_STARTED |
| I7 | Prompt Validation Engineer | self | `scripts/llm/prompts.py` | 1 | NOT_STARTED |
| I8 | Evidence Auditor Engineer | self | `scripts/llm/evidence.py` | 1 | NOT_STARTED |
| I9 | Quality Gate Test Engineer | self | `tests/test_quality_gate.py` | 1 | NOT_STARTED |
| I10 | Adversarial Evidence Test Engineer | self | `tests/test_evidence_adversarial.py` (new) | 1 | NOT_STARTED |
| I11 | Pilot Integration Test Engineer | self | `tests/test_enrich_pilot_integration.py` (new) | 1 | NOT_STARTED |
| I12 | Provenance Specialist | self | `scripts/llm/provenance.py` (READ-ONLY) | 1 | NOT_STARTED |
| I13 | Adversarial XSS Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I14 | Evidence Integrity Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I15 | Provenance Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I16 | Quality Gate Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I17 | Pilot State-Machine Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I18 | Regression Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I19 | Data Integrity Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I20 | Security Headers Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I21 | CI/CD Auditor | self | `.github/workflows/phase2-tests.yml` | 2 | NOT_STARTED |
| I22 | Model Evaluation Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I23 | Static/Dynamic Rendering Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I24 | Independent Architecture Auditor | self | READ-ONLY | 2 | NOT_STARTED |
| I25 | Quality-Tier Filtering Engineer | self | `scripts/enrich_pilot.py` | 3 | NOT_STARTED |
| I26 | CI Test Integration Engineer | self | `.github/workflows/phase2-tests.yml` | 3 | NOT_STARTED |
| I27 | Model Confirmation Benchmark Engineer | self | READ-ONLY | 3 | NOT_STARTED |
| I28 | Source Curation Specialist | self | READ-ONLY | 3 | NOT_STARTED |
| I29 | Documentation and Roadmap Engineer | self | `IMPLEMENTATION_ROADMAP.md`, `CHANGE_LOG.md` | 3 | NOT_STARTED |

---

## Status Key

- **NOT_STARTED** — Agent not yet launched
- **IN_PROGRESS** — Agent actively working
- **BLOCKED** — Agent blocked on dependency
- **DELIVERED** — Agent submitted deliverable
- **UNDER_REVIEW** — Orchestrator reviewing deliverable
- **VERIFIED** — Deliverable independently verified
- **REJECTED** — Deliverable failed verification

---

## Exclusive File Ownership Rules

1. No two agents may write to the same file simultaneously
2. READ-ONLY agents may read any file but must not modify
3. Write ownership transfers only after orchestrator approval
4. Agents must declare intent before editing
5. Orchestrator coordinates handoffs explicitly

---

## Current File Ownership Map

```
scripts/enrich_pilot.py          → I6 (I25 after I6 complete)
scripts/llm/prompts.py           → I7
scripts/llm/evidence.py          → I8
scripts/llm/provenance.py        → I12 (READ-ONLY initially)
scripts/quality_gate.py          → (no owner - READ-ONLY for I9)
scripts/llm/coordinate_guard.py  → (no owner - READ-ONLY)
scripts/llm/freellmapi.py        → (no owner - READ-ONLY)
functions/wreck/[slug].js        → I4
functions/health.js              → I5
tests/test_quality_gate.py       → I9
tests/test_evidence_adversarial.py → I10 (new)
tests/test_enrich_pilot_integration.py → I11 (new)
.github/workflows/phase2-tests.yml → I26
```

---

## Dependencies

```
I1, I2, I3 (Wave 0) ──parallel──► must complete before Wave 1

I3 (Integration Contract) ──prerequisite──► I6, I7, I8

I6 (Pilot Integration) ──prerequisite──► I11, I25, I17

I7 (Prompt Validation) ──prerequisite──► I6 (uses pv-2 validator)

I8 (Evidence) ──prerequisite──► I6, I10, I14

I12 (Provenance Review) ──prerequisite──► I6, I15

I9 (Quality Gate Tests) ──prerequisite──► I16

I4, I5 (Security Fixes) ──prerequisite──► I13, I20, I23

I26 (CI Integration) ──prerequisite──► after I9, I10, I11 complete
```

---

## Deliverable Directory

All reports go to: `docs/wreckship-improvement/phase2i/`

Required final reports:

- `PHASE2I_MASTER_REPORT.md`
- `PHASE2I_AGENT_REGISTRY.md` (this file)
- `PHASE2I_SECURITY_REPORT.md`
- `PHASE2I_INTEGRATION_REPORT.md`
- `PHASE2I_TEST_REPORT.md`
- `PHASE2I_DATA_INTEGRITY_REPORT.md`
- `PHASE2I_MODEL_EVALUATION_REPORT.md`
- `PHASE2I_CHANGELOG.md`
- `PHASE2I_REMAINING_ISSUES.md`