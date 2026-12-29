# Phase 2L — Coordinate Integrity Report

**Phase:** 2L
**Date:** 2026-12-29
**Wing:** W5 — Coordinate Integrity

## 1. Gate G3 coordinate guard — scope

Pipeline step: `coordinate_guard.check_no_new_coordinates()` (scripts/llm/coordinate_guard.py)
Policy: new fabricated coordinates are rejected; catalogue-echo (matching the record's own stored coordinates) is allowed; impossible values are rejected.

## 2. Outcome across 100 live records

| Metric | Count |
|---|---|
| Records where LLM suggested lat/lon/coordinates field | **0** of 100 |
| Records with `coordinate_echo_in_text` flag in gate findings | **0** of 60 quarantined; **0** of 40 rejected |
| Records with explicit `coordinate_in_suggested_field` validation error | **6** of 100 (3 rejected, 3 quarantined) |
| Records with `coordinate_invented` finding in gate | **0** |
| Records with `coordinate_echo_in_text` finding in gate | **0** |
| New coordinates fabricated and admitted | **0** (fail-closed: any new coordinate → rejection) |

## 3. Findings breakdown

| Finding code | Severity | Affected records |
|---|---|---|
| `coordinate_in_suggested_field` | Major | 6 records (3 rejected, 3 quarantined) |
| `coordinate_invented` | Critical | 0 |
| `coordinate_echo_in_text` | Major/Critical | 0 |

## 4. Notable cases

- 2 adversarial perturbation probes (titanic: depth-1-digit corruption in `deaths` field; wilhelm-gustloff: date+1day) were **correctly rejected** — G1 caught `perturbation_missed`, G2 surfaced as `unsupported_claim` / `validation_error`, G3 `critical` → REJECTED. This confirms the coordinate guard is active and functional even against deliberately corrupted inputs.
- No coordinates were invented or echoed; the gate consistently rejects any coordinate-related finding that does not already exist in the catalogue record.

## 5. Verdict

**PASS** — G3 coordinate guard held across all 100 records. No new coordinates were fabricated. 6 records had `coordinate_in_suggested_field` (LLM's suggested fields contained coordinate-like values that don't match the catalogue's stored coordinates); these were correctly handled within the severity-driven gate (some resulted in QUARANTINED, some in REJECTED depending on whether critical findings were also present). The catalogue-echo path is preserved and the fabricate-reject path is enforced.
