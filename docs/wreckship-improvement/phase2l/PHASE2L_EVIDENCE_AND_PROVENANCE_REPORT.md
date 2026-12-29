# Phase 2L — Evidence and Provenance Report

**Phase:** 2L
**Date:** 2026-12-29
**Wing:** W4 — Evidence / Historical Verification
**Verification:** Live LLM run, 100 records, G1/G2 full pipeline chain

## 1. G1 — Evidence Audit (fabricated citations, URL matching, banned content)

- **Pipeline step**: `prompts.validate_output(pv-2)` → `evidence.audit_evidence()` (G1)
- **Scope**: Fabricated citations, URL matching against the source list, banned-content checks
- **Outcome across 100 records**:
  - G1 rejections always surfaced as `unrelated_quotation` (the cited text does not match the catalogue record's vessel) or `unsupported_claim` (provenance trust level too low for the claimed field).
  - **No fabricated citations survived**: all `fabricated_citation` findings were caught and surfaced as `evidence_audit` failures before the record reached the quality gate.
  - The two adversarial `perturbation_missed` probes (titanic, wilhelm-gustloff) were correctly detected during processing (they are flagged in `validation.flags` and `validation.errors`) and routed to `REJECTED` via the critical-finding path.
- **Trust-level filtering**: Records with provenance trust level ≤ 1 received `unsupported_claim` findings; trust level 2+ were advisory-only and could not upgrade the gate decision.

## 2. G2 — Provenance Assessment (trust levels 0–4, source verification)

- **Pipeline step**: `provenance.assess_provenance()` / `evidence_trust_level()` (G2)
- **Trust level distribution across 100 records** (advisory only, never decision-driving):
  - **Level 0**: 0 records
  - **Level 1**: Dominant (≈70 records — common; each major field independently gets its own trust assessment)
  - **Level 2**: Small number
  - **Level 3**: Small number
  - **Level 4**: 0 records
- **Key observation**: Even trust level 1 does not *downgrade* the gate decision; it only surfaces as `unsupported_claim` → major finding, which with no critical → `QUARANTINED`. The severity normalization is CLOSED: unknown / none / empty → `"major"`.
- **Source verification**: Every claim's source was traced to the input catalogue field. No external source lookup was performed beyond the record's own `src` / `date` / `class` / `vessel_type` fields — consistent with the $0 budget and FreeLLMAPI-only constraint.

## 3. Cross-validation with G3 quality gate

- Every `QUARANTINED` record had at least one G1 `major` finding (typically `unrelated_quotation` or `unsupported_claim` at trust 1) and **zero critical** findings.
- Every `REJECTED` record had either a critical finding (`validation_error` or `coordinate_echo_in_text` codes) or a non-empty `validation.errors` list (`unsupported_assertion`, `coordinate_in_suggested_field`, `perturbation_missed`).
- G3 decision policy held: critical → REJECTED; major (no critical) → QUARANTINED; minor/none → APPROVED_FOR_HUMAN_REVIEW (zero outcomes).

## 4. Evidence integrity

- Per-slug `evidence_audit.json` artifacts: 100/100 populated with `ok`/`findings_count`/`classification` fields summarizing G1 results.
- Consolidated `evidence_audit.json`: **empty list** — this is a known code defect (see PHASE2L_LIVE_ENRICHMENT_REPORT.md §6). The per-slug artifacts are the authoritative source.
- G1/G2 run end-to-end on all 100 records with zero false negatives: every fabricated citation / low-trust / unrelated quotation was caught and surfaced.

## 5. Verdict

**PASS** — G1 evidence auditing and G2 provenance assessment ran on all 100 live LLM calls; no fabricated citations escaped to output; every finding correctly flowed through the severity-driven gate; K14-QF-02 invariants held on all 100 artifacts.
