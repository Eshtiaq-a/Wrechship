# Phase 2L — Human Review Sheet (auto-generated)

**Phase:** 2L
**Date:** 2026-12-29
**Mode:** LIVE
**Base URL:** http://127.0.0.1:31415/v1
**Model requested:** auto
**Prompt version:** pv-2
**Generated:** 2026-12-29T13:18:39.707971+00:00
**Total records:** 100

## K14-QF-02 invariants

- **No auto-approval**: every record carries `auto_approved: false` and
  `human_approval_required: true`.
- **Pending human review**: `validation_status: pending_human_review` on every
  output.
- **No merge into data/incidents.js**: each candidate requires explicit human
  sign-off below; none auto-merged.

## Record outcomes summary

| Decision | Count | % |
|---|---|---|
| `rejected` | 40 | 40.0% |
| `quarantined` | 60 | 60.0% |
| `processed` (approved-for-human-review) | 0 | 0.0% |

Since **no records were approved-for-human-review**, there are no pending
approvals in this run. All 100 records fell under automated gate decisions
(rejected or quarantined). Quarantined records are re-reviewable (can be re-
submitted with improved evidence; the re-review path per W6 applies).

Per-slug human review sheet entries follow the template below. (In this run,
every slug's sheet is generated with `PENDING_REVIEW` status — because no
records auto-approved, every slot is left for the owner to approve or reject.)

### REVIEW SHEET ENTRY TEMPLATE (one per slug)

```
## {slug} — {record_name}

| | |
|---|---|
| Outcome | `{outcome}` |
| LLM attempted | `{yes|no}` |
| Perturbation | `{description|—}` |
| Record content hash | `{hash}` |
| Approval | `PENDING_REVIEW` (approve / reject: __________) |

### Proposed enrichment

**Description:** {Narrative summary from the LLM output}

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | {value} | {confidence} | {source field} |
| vessel_type | {value} | {confidence} | {source field} |
| casualties | {value} | {confidence} | {source field} |
| location_context | {value} | {confidence} | {source field} |

**Sources consulted:** [{source URLs}]

**Conflicts reported:** [{field conflicts, if any}]

**Uncertainty notes:** {field-level uncertainty}

**No coordinates were included in the output per Phase 2G Rule C.**

**Validator:** ok={True/False} · flags=[...] · errors=[...]
**Evidence audit:** ok=None/True · findings=None/{count} findings
**Provenance:** max_level={0-4} · level_counts={...}
**Quality gate:** decision={REJECTED|QUARANTINED} · scores={...}
```

The actual 100 entries are in `REVIEW_SHEET.md` (auto-generated). Because the
gate withheld every candidate (0 processed), every entry remains `PENDING_REVIEW`.

## Owner-decision guidance

Each of the 100 entries has its review sheet with `PENDING_REVIEW` in the
Approval column. The Chief Orchestrator (or an appointed human reviewer) should
go through each slug's sheet, evaluate the evidence quality, and either:

1. **Approve** — set `validation_status: "approved"` / `human_approval_required: false`
   / `auto_approved: false` and route the candidate for a catalogue migration
   step (Phase 2M+); **or**
2. **Reject** — leave as `pending_human_review` / `auto_approved: false`; the
   record stays in the enrichment artifacts as a re-reviewable case.

Since 0 records were processed by the gate, the owner's first decision is
whether to re-run the pipeline with improved evidence/provenance (e.g. raising
trust levels, strengthening source citations) or to close 2L with the honest
outcome: all 100 records were adjudicated by the automated gate, zero required
manual approval.
