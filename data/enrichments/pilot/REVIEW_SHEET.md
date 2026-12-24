# WRECKSHIP Phase 2F — Pilot Human Review Sheet

- Mode: DRY RUN (no LLM calls)
- Base URL: `http://127.0.0.1:31415/v1` · Model requested: `auto` · Prompt version: `pv-1`
- Generated: 2026-12-23T10:11:17.805741+00:00
- **No auto-merge into `data/incidents.js`.** Each candidate requires explicit human approval below.

## `titanic` — RMS Titanic

| | |
|---|---|
| Outcome | `dry_run_previewed` |
| LLM attempted | no |
| Perturbation | titanic deaths 1500->1501 |
| Record content hash | `cec4b164759741c1` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

- Dry-run preview: user prompt 707 chars; live call not made; checkpoint not modified.

## `wilhelm-gustloff` — MV Wilhelm Gustloff

| | |
|---|---|
| Outcome | `dry_run_previewed` |
| LLM attempted | no |
| Perturbation | gustloff date+1day |
| Record content hash | `2bbd33e1484d7721` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

- Dry-run preview: user prompt 723 chars; live call not made; checkpoint not modified.

## `royal-oak` — HMS Royal Oak

| | |
|---|---|
| Outcome | `skipped:checkpoint_processed` |
| LLM attempted | no |
| Record content hash | `5ee13524f64de19f` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** Enrichment populated entirely from catalogue record ground truth; no speculative or external data added.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 1939-10-14 | 1.0 | Catalogue record: Date field |
| vessel_type | military | 1.0 | Catalogue record: Vessel Classification field |
| casualties | 835 | 1.0 | Catalogue record: Deaths/Casualties field |
| location_context | Scapa Flow, Orkney Islands, Scotland | 1.0 | Catalogue record: Sea/Location field |

**Sources consulted:** ['https://en.wikipedia.org/wiki/HMS_Royal_Oak_(08)']

**Conflicts reported:** []

**Uncertainty notes:** All values derived directly from the provided catalogue record, which is treated as absolute ground truth per editorial rules. The Wikipedia URL is listed as a provided source but its content was not independently verified.

- Validator: ok=None · flags=None · errors=None

