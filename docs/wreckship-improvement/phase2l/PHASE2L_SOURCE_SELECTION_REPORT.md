# Phase 2L — Source Selection Report (100-Record Cohort)

**Phase:** 2L
**Date:** 2026-12-29
**Owner (wing):** W1 — Data Intelligence / Source Research (agent 01), executed by 00
**Method:** Deterministic, reproducible, no "first 100", no duplicates, no fabrication

## 1. Objective

Select exactly 100 unique eligible catalogue records for the first controlled live
enrichment run, with a documented and reproducible methodology.

## 2. Methodology

The cohort is the deterministic output of the pipeline runner's own selection
mechanism (`scripts/enrich_pilot.py`, K7-PL-04), which is the methodology already
validated in Phase 2K:

1. **Designed pilot set (20 slugs)** — `PILOT_SLUGS` in `enrich_pilot.py`:
   the 20 slugs hand-designed for the Phase 2F pilot, retained as the anchor
   subset so Phase 2K pilot results remain comparable against live runs.
2. **Deterministic extension (80 slugs)** — `_deterministic_extension_slugs(80)`:
   walks `dist/data/shards/index.json` in `(chunk, row)` order and takes the next
   80 slugs **not already in the pilot set**. The shards index is generated from
   the protected catalogue (`python3 scripts/generate_shards.py`), so the
   extension is fully reproducible from `data/incidents.js`.
3. **Eligibility / tier mix** — the runner's `_record_tier` (advisory quality-tier
   from coordinate/date/class/source/description completeness) is computed for
   each selected record. No `--min-tier` filter was applied in this phase so the
   tier mix reflects natural catalogue variance (A/B/C). Records with
   resolution errors become `skipped:<tag>` checkpoint entries (none expected —
   the shards index is generated from the same catalogue).

Selection is **record-evidence driven at gate time, not at selection time**:
the LLM (pv-2 prompt) must cite only evidence present in the record or
verifiable public sources; G1 (`audit_evidence`) rejects fabricated citations.
Selection deliberately mixes quality tiers and, via the shards' chronological /
regional catalogue ordering, gives a regional and period mixture rather than a
"first 100" or cherry-picked set.

## 3. Resulting cohort (verified)

Computed on branch `phase2l/live-enrichment-100` (shards index total = 20,930, parse guard OK):

| Property | Value |
|---|---|
| Total unique slugs | **100** (20 designed + 80 extension) |
| Duplicates | **0** (verified: `len(set(total)) == 100`) |
| Resolution against catalogue | **100/100 resolved, 0 errors** |
| Tier distribution (advisory) | A = 22, B = 68, C = 10 |
| Full manifest | `data/enrichments/phase2l/100/selection_manifest.json` (pilot slugs + extension slugs, tier counts) |

Reproduce:

```bash
python3 - <<'EOF'
import sys; sys.path.insert(0, "scripts")
import enrich_pilot as ep
ext = ep._deterministic_extension_slugs(80)
total = list(ep.PILOT_SLUGS) + ext
recs, errs, guard = ep.resolve_pilot_records(total)
from collections import Counter
print(len(set(total)), len(errs), Counter(ep._record_tier(recs[s]) for s in total))
EOF
```

## 4. Batching

Live runs are executed in controlled internal batches of ~20 records
(`--limit 20/40/60/80/100` against the deterministic 100-slug cohort), each
batch checkpointed atomically after every slug (`data/enrichments/phase2l/100/.checkpoint.json`),
idempotent and resumable; per-record token accounting written to `usage_log.jsonl`;
failure isolation via per-slug outcomes (a failed slug is quarantined/failed,
the batch continues; no batch aborts the whole run).

## 5. No fabrication statement

- No record was invented; every slug resolves to a real catalogue record.
- No source evidence was fabricated at selection time; evidence verification
  happens inside the pipeline (G1/G2) and is reported per record in the
  human review sheet.
