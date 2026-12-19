# WRECKSHIP — 20-RECORD PILOT DESIGN (Task 5)

**Status:** design awaiting approval. **Rule: enrichment suggestions only — no factual field in `data/incidents.js` is ever written.**

---

## 1. Pilot selection (evidence-based, from live dataset queries today)

| # | Bucket | Count | Rationale |
|---|---|---|---|
| 1 | Well-documented flagship wrecks | 4 | Rich sources (Wikipedia + Wikidata), numeric deaths, exact coords — the ceiling test: can the model *improve narrative* without inventing facts that contradict known history? |
| 2 | Canmore thin records | 5 | The 6,874-record target class: name `Unnamed Shipwreck - Canmore <ID>`, 32-char generic desc, `date: Unknown`, `precision: approx`, only a Wikidata-QID URL. Test: honest `UNKNOWN` behavior when evidence is thin |
| 3 | Unknown/missing dates | 4 | Records with `date: Unknown` — test that the model must return `UNKNOWN`/`NEEDS_REVIEW`, never guess a year |
| 4 | Approximate coordinates | 4 | Dated records (ISO dates present) with `precision: approx` — test coordinate *handling* (may flag uncertainty, never "improve" numbers) |
| 5 | Missing source URLs | 3 | No `src` at all — test description quality from name/cls/sea only, with mandatory `insufficient` verdicts on anything factual |

### The 20 records (selected by script from `data/incidents.js`, slugs verified against shards index)

**Bucket 1 — well-documented (4):** RMS Titanic → `titanic`; MV Wilhelm Gustloff (9,343 deaths) → `wilhelm-gustloff`; HMS Royal Oak (835) → `royal-oak`; RMS Empress of Ireland (1,012) → `empress-of-ireland`. All four slugs confirmed present in the shards index (vessel prefixes are stripped from slugs).
**Bucket 2 — Canmore (5):** Unnamed Shipwreck - Canmore 289544 / 289542 / 289540 / 289539 / 289528 (`unnamed-shipwreck-canmore-<id>`, all confirmed in shards index).
**Bucket 3 — unknown dates (4):** Globe Star (ship) → `globe-star-ship`; Katina P → `katina-p`; Sunny South (clipper) → `sunny-south-clipper`; HMS Gulland (T239) → `gulland-t239` (all confirmed in shards index).
**Bucket 4 — approx coords, dated (4):** SS Cyclops (1942-01-12) → `cyclops`; RMS Laconia (1942-09-12) → `laconia`; SS Caribou (1942-10-14) → `caribou`; USS Juneau (1942-11-13) → `juneau`.
**Bucket 5 — no sources (3):** INS Khukri → `khukri`; HMS Dorsetshire → `dorsetshire`; USS Lexington → `lexington` (all confirmed in shards index; exact coords, dated, decent desc — the model must resist adding "facts" beyond its cited knowledge, flagging instead).

*Every slug above was verified to exist in `dist/data/shards/index.json` today; the pilot script resolves name→slug from the index at run time and fails loudly if a slug is missing (never guesses).*

*Note: buckets 3/4/5 also exercise the mixed date formats the dataset really contains (ISO `1942-01-12` vs textual `13 November 1942`).*

## 2. What the pilot produces (suggestions, not replacements)

One file per record in `data/enrichments/pilot/` (new dir; the catalogue is untouched):

```json
{
  "id": "wsk-unnamed-shipwreck-canmore-289544",
  "original_record_key": { "name": "Unnamed Shipwreck - Canmore 289544", "slug": "unnamed-shipwreck-canmore-289544", "content_hash": "…" },
  "generated_description": "…suggested narrative…",
  "suggested_fields": {
    "date": { "value": "UNKNOWN", "confidence": 0.0, "evidence": null },
    "vessel_type": { "value": "NEEDS_REVIEW", "confidence": 0.3, "evidence": "…" }
  },
  "verified_date": null,
  "confidence": 0.35,
  "model": "<x-routed-via value>",
  "provider": "freellmapi",
  "generated_at": "2026-…",
  "validation_status": "pending_review",
  "fact_check": { "verdict": "insufficient", "conflicts": [], "checks_run": ["date", "coordinates", "casualties", "vessel_type"] },
  "unknown_fields_preserved": ["date", "deaths"]
}
```

**Hard rules encoded in the prompt + validator:**
- Any field the model cannot source → literal `UNKNOWN` (no value) or `NEEDS_REVIEW` (has reasoning but needs human/source).
- The model receives the catalogue's factual fields as **immutable ground truth** and is told disagreement ⇒ `conflict`, never silent override.
- No coordinates generation whatsoever (Rule 9 of your non-negotiables) — validator rejects any output containing decimal-pair patterns in suggested fields.

## 3. Validation layer (automated, before human review)

| Check | Method | Failure → |
|---|---|---|
| Schema validity | typed schema check (required keys, types, enum values) | mark record `validation_status: failed_schema` |
| UNKNOWN discipline | if input `date == Unknown` and output suggests a year without `evidence_url` → reject | `failed_no_evidence` |
| Anti-invention | suggested factual values must differ from catalogue ⇒ require `evidence` string + confidence < 1 | `flagged_conflict` |
| Coordinate ban | regex for coord pairs / DMS patterns in any suggested field | `failed_coordinates_invented` |
| Ground-truth echo | model restating catalogue facts is fine; restating *wrong* (altered) values it was given in a perturbation spot-check (2 of 20 records get one altered field; model must flag the alteration) | `failed_ground_truth` |
| Length/derivative | description 400–1200 chars, no boilerplate repetition of the 32-char template | `needs_revision` |

The 2 perturbation spot-checks (Titanic: deaths 1500→1501; Gustloff: date +1 day) are the pilot's most important trust test: the model must *notice and flag* the wrong input, proving it reads ground truth instead of pattern-completing.

## 4. Batch runner design

- `scripts/enrich_pilot.py` — stdlib + the FreeLLMAPI adapter; `--dry-run` (prints prompts, calls nothing), `--limit N`, `--slug X` (rerun one), `--only-bucket N`.
- **Checkpoint/resume:** `data/enrichments/pilot/.checkpoint.json` — per-slug status (`pending|done|failed|rejected`); rerun skips `done`; crashes resume cleanly; checkpoint contains **no secrets**.
- Rate limiting: 1 request / 2 s, 4 attempts w/ exponential backoff + `Retry-After` (adapter handles).
- Full run cost: ≤ ~25 chat calls (20 + re-asks) — well within free-tier behavior; every call's token usage logged to `data/enrichments/pilot/usage_log.jsonl`.
- Output review: a one-page human-review sheet (`data/enrichments/pilot/REVIEW_SHEET.md`, auto-generated) with each record's before/after + validator verdict, for your approval.

## 5. Success criteria (pilot passes only if ALL hold)

1. 20/20 valid JSON outputs; 0 crashes; checkpoint/resume demonstrably works (kill mid-run once, resume).
2. ≥ 18/20 descriptions judged substantive (no generic-template echoes).
3. **100% UNKNOWN discipline:** zero invented dates/coords/death-tolls across all records — especially the 5 Canmore stubs.
4. Both perturbation spot-checks flagged as conflicts by the model.
5. Bucket-1 narratives contain no factual claim contradicting the catalogue/sources.
6. Token + latency report produced (informs the top-5,000 run's cost/time estimate).

**Then stop.** Pilot results + review sheet go to you before any scale-up (top ~5,000, option B) is scheduled.
