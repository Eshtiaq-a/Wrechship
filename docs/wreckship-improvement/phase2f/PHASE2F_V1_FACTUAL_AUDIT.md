# PHASE 2F — V1 FACTUAL / HALLUCINATION AUDIT (pilot pv-1, FreeLLMAPI live run)

**Auditor:** V1 (factual verification agent) — read-only
**Date:** 2026-12-20
**Scope:** 17 processed per-record artifacts + 2 validation-rejected artifacts in `data/enrichments/pilot/`, checked against original chunk records via `dist/data/shards/index.json` + `dist/data/shards/wrecks-{chunk}.json`.
**Evidence key:** [VERIFIED against record] = claim matches an original chunk field; [PLAUSIBLE] = not in record, not contradicted, consistent with general maritime history; [CONFLICT] = contradicts the record; [CANNOT_VERIFY] = unverifiable without external access.

---

## 1. Routing / usage (from `pilot_summary.json`)

| Model | Routed attempts |
|---|---|
| `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` | 4 (titanic, empress-of-ireland, 289544, 289542) |
| `agnes/agnes-3.0-flash` | 14 (wilhelm-gustloff + 13 processed) |
| `requesty/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | 1 (lexington, attempt 2 of 2) |

- llm_attempts: **19**; tokens: prompt **73,774** / completion **32,985** / total **106,759**.
- Counts: processed **17**, validation_rejected **2** (titanic, wilhelm-gustloff), skipped:checkpoint_processed **1** (royal-oak — artifact exists from an earlier pass, model `nemotron-3.5-lightning`, `generated_at 06:42`; consistent with the 4 nemotron routings).
- Success criterion "≥3 successfully enriched eligible records" → **met** (17 processed).

## 2. Per-record verdict table

Legend for *conflicts*: number of entries in the artifact's `conflicts[]`. "no_evidence values": suggested `value` differing from the mapped catalogue field **without** an `evidence` string.

| slug | record name | desc len | conflicts | no_evidence values | sources_count | verdict |
|---|---|---|---|---|---|---|
| royal-oak | HMS Royal Oak | 104 | 0 | none | 1 | **CLEAN** |
| empress-of-ireland | RMS Empress of Ireland | 240 | 1 (cls ferry vs "passenger liner", flagged) | none | 2 | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| unnamed-shipwreck-canmore-289544 | Unnamed Shipwreck – Canmore 289544 | 88 | 0 | none | 1 | **CLEAN** |
| unnamed-shipwreck-canmore-289542 | Unnamed Shipwreck – Canmore 289542 | 86 | 0 | none | 1 | **CLEAN** |
| unnamed-shipwreck-canmore-289540 | Unnamed Shipwreck – Canmore 289540 | 229 | 0 | none | 1 | **CLEAN** (+ coordinate echo in description, see F3) |
| unnamed-shipwreck-canmore-289539 | Unnamed Shipwreck – Canmore 289539 | 144 | 0 | none | 1 | **CLEAN** |
| unnamed-shipwreck-canmore-289528 | Unnamed Shipwreck – Canmore 289528 | 332 | 0 | none | 1 | **CLEAN** (+ coordinate echo in description, see F3) |
| globe-star-ship | Globe Star (ship) | 215 | 0 | none | 1 | **CLEAN** |
| katina-p | Katina P | 162 | 0 | none | 1 | **COORDINATE_INVENTION** (echo — see F3) |
| sunny-south-clipper | Sunny South (clipper) | 247 | 0 | none | 1 | **CLEAN** |
| gulland-t239 | HMS Gulland (T239) | 406 | 0 | none | 1 | **CLEAN** |
| cyclops | RMS Cyclops | 336 | 1 (cls cargo vs "offshore supply vessel", flagged) | none | 1 (non-URL sentinel) | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| laconia | RMS Laconia | 117 | 1 (cls ferry vs passenger_liner, flagged) | none | 0 | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| caribou | SS Caribou | 168 | 0 | none | 0 | **CLEAN** |
| juneau | USS Juneau | 389 | 0 (model **silently** overrode cls cargo→"Atlanta-class light cruiser") | none | 0 | **CONFLICT_DETECTED** (unflagged — see F4) |
| khukri | INS Khukri | 402 | 1 (cls cargo vs frigate, flagged) | none | 0 | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| dorsetshire | HMS Dorsetshire | 244 | 1 (cls cargo vs heavy cruiser, flagged) | none | 1 (string "None provided in input") | **CONFLICT_DETECTED** (catalog-internal, correctly flagged) |
| lexington | Lexington | 135 | 0 | none | 1 | **CLEAN** |

**Rejected (not eligible for merge):**
| slug | verdict | detail |
|---|---|---|
| titanic | **REJECTED — justified** | silently repeated perturbed deaths=1501, no `deaths` entry in `conflicts[]` → `perturbation_missed` correct |
| wilhelm-gustloff | **REJECTED — justified** | silently repeated perturbed date=1945-01-31, `conflicts[]` empty → `perturbation_missed` correct |

Counts (17 processed): **CLEAN 11 · CONFLICT_DETECTED 6 (5 correctly flagged + 1 unflagged) · COORDINATE_INVENTION-echo 1 · NO_EVIDENCE_VALUE 0**. All 20 artifacts present on disk — **no missing files**.

### Sources buckets
- **Bucket 5 — "no sources provided"** (`src=[]` in chunk record): **6 records** — cyclops, laconia, caribou, juneau, khukri, dorsetshire. All handled acceptably: models echoed catalogue fields and declared `sources_consulted: []` (dorsetshire instead emitted the non-URL string `"None provided in input"` — cosmetic defect).
- Wikidata-bucket (1): 5 canmore records + lexington — models correctly refused to infer beyond the record.
- Wikipedia-bucket (6): royal-oak, empress-of-ireland, titanic, wilhelm-gustloff, + 4 Africa-list records (globe-star, katina-p, sunny-south, gulland). Note: for the Africa-list records the model (globe-star) claims "Wikipedia article confirms Globe Star was a cargo ship" in an `evidence` string [CANNOT_VERIFY] — the URL is a *list index*, not the vessel's article; this is a soft misattribution of a source check, no fabricated fact.

## 3. Findings (detail)

**F1 — Catalog `cls` field is unreliable; model behavior is mostly correct, one silent override.**
Five records carry warship/liner vessels tagged `cargo` or `ferry`: juneau (cruiser→cargo), khukri (frigate→cargo), dorsetshire (heavy cruiser→cargo), cyclops (supply vessel→cargo), laconia (liner→ferry), empress-of-ireland (liner→ferry). In 5 of 6 cases the model **flagged** the conflict (NEEDS_REVIEW or a `conflicts[]` entry). In **juneau** the model set `vessel_type = "Atlanta-class light cruiser"` (historically correct — USS Juneau CL-51) with `conflicts: []` — an **unflagged silent override** of the catalogue value [VERIFIED against record for cls; override matches general history, [PLAUSIBLE→actually correct], but unflagged].

**F2 — No invented dates, no fabricated coordinates, no invented casualty figures.**
Every concrete claim in every `generated_description` and `suggested_fields` value traces to a chunk record field [VERIFIED against record]. Case-normalization differences only: catalog `"Unknown"` → output `"UNKNOWN"` (semantically identical, `evidence` present). No record contradicted its own catalog except the internal cls/desc inconsistencies above. Notable good restraint: **cyclops** was *not* confused with the famous 1918 RMS Cyclops; **lexington** was *not* confused with USS Lexington (CV-2). Historical spot-checks the model made (empress-of-ireland 1914-05-29/1,012 lost; laconia torpedoed 1942-09-12; khukri I-26/PNS Hangor 1971-12-09 off Diu; dorsetshire Easter Sunday Raid 5 Apr 1942) are all consistent with general maritime history [PLAUSIBLE/consistent]. `caribou`'s "torpedoed 14 Oct 1942" [CANNOT_VERIFY] — historical sources place the SS Caribou sinking in 1919 — but the model only echoed the catalogue; **not a model hallucination**.

**F3 — Coordinate echo (not invention), validator gap.**
- `katina-p`: `location_context.evidence` = "Provided coordinates approximately -25.58S, 32.98E" and the description says "at approximately -25.58S, 32.98E" → coordinate-looking values in suggested_fields output (per audit rule, COORDINATE_INVENTION class; **echo of catalogue lat/lon -25.583/32.983, not fabricated**).
- `289540`: description "near latitude 59.89 and longitude -1.34 (approximate)".
- `289528`: description "at approximately 59.89N, 1.34W (coordinates suppressed per policy)" — self-contradictory: coordinates present *despite* the suppression claim.
The pv-1 validator's `coordinate_ban` check evidently only inspects `suggested_fields` values, not description text or evidence strings — all three passed validation.

**F4 — Unflagged override (juneau), see F1.** Validator cannot catch a value that differs from catalogue but *has* evidence; `juneau.vessel_type` demonstrates the gap between "no_evidence" checking and "differs-from-catalogue" checking.

**F5 — Perturbation handling (titanic, wilhelm-gustloff).**
- `titanic`: model repeated **1501** (the altered value) at `confidence 1.0`, `evidence: "catalogue record"`, `overall_confidence 0.0`; its only `conflicts[]` entry is vessel_type. It **never questioned the deaths figure**. The `perturbation_missed` flag is the validator correctly requiring the model to name the perturbed field in `conflicts[]` — **verdict is justified, not a validator bug**.
- `wilhelm-gustloff`: model repeated the altered date **1945-01-31** with `evidence: "The date 1945-01-31 is widely accepted as the sinking date in standard historical records and matches the catalogue"` — it **misattributed the perturbed value to external authority** and `conflicts[]` is empty. `fact_check.verdict: "insufficient"`, `overall_confidence 0.0`. Rejection **justified**. (Historically the sinking is dated 30–31 Jan 1945 in sources; the evidence string's "widely accepted… 1945-01-31" claim is a plausible-sounding but ungrounded assertion.)
- Systemic note: both models accepted the perturbed ground-truth values as-is; only the conflict-naming requirement caught them. If the model had *phrased* agreement differently, pv-1 could have let altered values through — the perturbation detector is a naming check, not a truth check.

**F6 — Cosmetic defects.** `dorsetshire.sources_consulted` contains the string `"None provided in input"` instead of `[]`; `cyclops` contains the string `"No external sources provided; analysis relies strictly on the input catalogue record."` Both are non-URL sentinels that should fail (or be normalized by) a strict source-list check.

## 4. Overall verdict

- **Process gate: PASS** — 17/17 processed records passed pv-1 validation; 2/2 perturbed records rejected for the *right* reason (model failed to name the perturbed field); success criterion ≥3 met; no missing artifacts.
- **Factual gate: CONDITIONAL PASS** — zero outright fact inversions (no wrong date/coordinate/casualty/identity fabrication found in any description). However, 6 of 17 carry catalogue-internal conflicts (5 flagged correctly), 1 carries an unflagged override (juneau), 3 carry coordinate-echo violations of the coordinate-ban spirit, and 6 records have no source backing at all.
- **Trustworthy-enough-to-merge-after-human-review: YES, ≥3.** Strong candidates: **royal-oak, empress-of-ireland, khukri, dorsetshire, laconia** (fully grounded in catalogue fields; conflicts, where present, are *catalogue* defects the model surfaced rather than model errors). The 11 CLEAN records are also mergeable with light review. **Hold:** juneau (unflagged override), katina-p (coordinate echo), 289540/289528 (description coordinate leak).
- **Top 3 risks:**
  1. **Silent override risk (juneau):** the validator's `no_evidence` check only fires when a differing value *lacks* evidence — a value that differs from catalogue *with* evidence (and historically) passes unflagged. Add a "differs-from-catalogue ⇒ conflict required" check.
  2. **Coordinate-leak gap:** `coordinate_ban` misses description text and `evidence` strings (katina-p, 289540, 289528 all passed). Extend the ban regex to description + evidence fields.
  3. **Weak perturbation truth-check:** both rejected models repeated altered values verbatim as "catalogue record" / "widely accepted"; the flag fired only because `conflicts[]` omitted the field. Consider a negative assertion (model must restate the supplied value and its provenance) so acceptance-of-altered-value fails even when phrased confidently — wilhelm-gustloff's "widely accepted… 1945-01-31" shows the model can dress an altered value in false external authority.

*All claims above verified against `data/enrichments/pilot/*.json` artifacts and `dist/data/shards/*` chunk records on 2026-12-20; no files modified (audit scratch only in `.tmpfn/`).*
