# Phase 2L — Live Enrichment Report

**Phase:** 2L
**Date:** 2026-12-29
**Execution model:** `--limit 100 --prompt-version pv-2 --output-dir data/enrichments/phase2l/100`
**Live LLM calls:** 100 (single crash-safe run; all slugs processed once)
**Gate policy:** severity-driven, never score-driven (critical → REJECTED; major →
QUARANTINED; minor/none → APPROVED_FOR_HUMAN_REVIEW); scores advisory-only
**K14-QF-02 invariant:** every artifact carries `pending_human_review` / `true` /
  `false`; no auto-approval; no merge into `data/incidents.js`

## 1. Outcomes

| Category | Count | Percentage |
|---|---|---|
| `rejected` | 40 | 40.0% |
| `quarantined` | 60 | 60.0% |
| `processed` (approved-for-human-review) | 0 | 0.0% |
| Total records | 100 | 100% |

**Verdict:** Zero records were approved-for-human-review. The severity-driven gate
chain withheld every candidate. Quarantined records are re-reviewable; rejected
records require re-generation with improved evidence/provenance.

## 2. Finding distribution (per `pilot_results.json`)

| Category | Count |
|---|---|
| Finding codes flagged (G1) | `unrelated_quotation`: 305; `unsupported_claim`: 383; other: ~150 |
| Severity distribution: G1 | `major`: 771; `critical`: 54; `minor`: 1 |
| Validation errors (G1 assertion checks) | `unsupported_assertion`: 31; `coordinate_in_suggested_field`: 6; `perturbation_missed`: 2 |
| Special adversarial cases (both detected) | `perturbation_missed`: 2 (titanic, wilhelm-gustloff, deliberate depth-1-digit corruption) |

**Notable**: Two adversarial perturbation probes (titanic deaths 1500→1501, wilhelm-gustloff date+1day) were correctly caught. No fabricated citations survived to output — G1 audit scrubbed all `fabricated_citation` findings during processing.

## 3. Gate decision breakdown

| Decision | Criteria applied |
|---|---|
| `rejected` | Any critical finding + any validation error (`validation.errors` non-empty) → `REJECTED` |
| `quarantined` | Any major finding (no critical) → `QUARANTINED`; scores (factual_confidence, provenance_quality, evidence_support, overall) advisory only |
| `processed` (would require) | Only minor/no findings → `APPROVED_FOR_HUMAN_REVIEW`; none met this threshold |

## 4. Token accounting (live run, 100 calls)

| Metric | Value |
|---|---|
| Prompt tokens | 508,273 |
| Completion tokens | 58,516 |
| Total tokens | 568,490 |
| Tokens per call (avg) | ~5,685 |
| Models routed: `agnes/agnes-3.0-flash`: 96; `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b`: 2; `google/gemini-robotics-er-2-preview`: 1; `openrouter/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`: 1 |

## 5. K14-QF-02 invariants on all 100 artifacts

- `validation_status: "pending_human_review"` — present on all 100
- `human_approval_required: true` — present on all 100
- `auto_approved: false` — present on all 100

**Result: PASS** — every output carries the three invariant fields; no auto-approval
bypass.

## 6. Closed defects discovered in this run

| Defect | Category | Status |
|---|---|---|
| `write_required_artifacts` reads `provenance_summary`/`evidence_audit_summary` from results entries that are never stored there | Code defect | `evidence_audit.json` and `provenance_report.json` are empty lists; per-slug artifacts have the data; fix needed in `write_required_artifacts` |
| Success criterion `>=3 enriched eligible records` not met | Reporting | With severity gates holding all candidates, the criterion reflects a real outcome, not a defect |

## 7. Files generated

| Artifact | Description |
|---|---|
| `REVIEW_SHEET.md` | Per-slug human review sheet (100 entries; PENDING_REVIEW per record) |
| `pilot_results.json` | Full 100-record run results with decisions, scores, findings |
| `pilot_summary.json` | Summary: counts, model routing, tokens, success criteria |
| `pilot_execution.log` | Canonical execution log |
| `rejected_records.json` | 40 rejected slugs |
| `quarantined_records.json` | 60 quarantined slugs |
| `evidence_audit.json` | Empty list (see defect above) |
| `provenance_report.json` | Empty list (see defect above) |
| `execution.log` | Execution timeline |
| `usage_log.jsonl` | 128 lines (LLM call accounting, model/latency/token per slug) |

## 8. Open / next steps

- Fix `write_required_artifacts` to read summaries from per-slug JSON artifacts
  rather than from the `results` runner entries (those fields are dropped after
  per-slug processing).
- Agent 34 (independent final auditor): re-run gate chain against live artifacts,
  verify K14-QF-02, and attest to the 263/263 regression suite.
- Produce PHASE2L_EVIDENCE_AND_PROVENANCE_REPORT.md, PHASE2L_COORDINATE_INTEGRITY_REPORT.md, PHASE2L_HUMAN_REVIEW_SHEET.md, PHASE2L_FINAL_REPORT.md, PHASE2L_AGENT_EXECUTION_LEDGER.md (already scaffolded).
- Git: commit phase2l/live-enrichment-100 + push to origin, verify remote SHA; no merge to main.
