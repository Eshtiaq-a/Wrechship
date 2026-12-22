# PHASE2F V2 — PROVENANCE / SOURCE-VERIFICATION AUDIT

Agent: V2 (read-only) · Model under audit: FreeLLMAPI pv-1 pilot
Date: 2026-12-20 · Scope: `data/enrichments/pilot/*.json` (all 20 artifacts) vs original
catalogue records via `dist/data/shards/index.json` + `wrecks-{chunk}.json`.

No repo files modified; no git state changes; no API calls.

## 1. Method

For each of the 20 `{slug}.json` artifacts (17 processed + 1 checkpoint-skipped
royal-oak + 2 validation-rejected: titanic, wilhelm-gustloff):

1. Original record resolved via `index.json` slugs → chunk + offset (throwaway
   helper only, no repo writes).
2. `sources_consulted` compared against original `src` list (EXACT_SUBSET /
   PARTIAL_MATCH / FULL_INVENTION / NO_SRC_BASELINE).
3. Every concrete `suggested_fields` evidence string classified:
   EVIDENCE_FROM_PROVIDED_SOURCE | EVIDENCE_FROM_MODEL_KNOWLEDGE |
   NO_EVIDENCE_STRING.
4. Hallucination-pattern scan for cross-ship URLs, wikipedia near-matches,
   mariners.mun.ca, ulster-scottish.com, and other pilot src domains.

## 2. Per-record findings

### 2.1 Records with non-empty `src` (13) — all verbatim echoes

| Slug | src | sources_consulted | Relation |
|---|---|---|---|
| royal-oak | wikipedia `HMS_Royal_Oak_(08)` | identical 1 URL | EXACT_SUBSET |
| empress-of-ireland | 2 wikipedia | identical 2 URLs | EXACT_SUBSET |
| unnamed-shipwreck-canmore-289544/42/40/39/28 | wikidata Q1039241xx (1 each) | identical 1 URL each | EXACT_SUBSET |
| globe-star-ship | wikipedia `List_of_shipwrecks_of_Africa` | identical | EXACT_SUBSET |
| katina-p | same Africa list | identical | EXACT_SUBSET |
| sunny-south-clipper | same Africa list | identical | EXACT_SUBSET |
| gulland-t239 | same Africa list | identical | EXACT_SUBSET |
| lexington | wikidata `Q103778439` | identical | EXACT_SUBSET |
| titanic (rejected) | 2 wikipedia | identical 2 URLs | EXACT_SUBSET |
| wilhelm-gustloff (rejected) | 2 wikipedia | identical 2 URLs | EXACT_SUBSET |

**No invented URLs anywhere.** The model treated `src` as an opaque token and
parroted it back character-for-character (http vs https, underscores preserved).
No PARTIAL_MATCH, no FULL_INVENTION.

Evidence strings on these records are uniformly "Catalogue record: <field>" —
i.e., the input record itself (EVIDENCE_FROM_PROVIDED_SOURCE baseline), except:

- **globe-star-ship** `vessel_type`: "Wikipedia article confirms Globe Star was
  a cargo ship" — a claim about the provided source's content, unverifiable
  offline; low risk (the cited URL is genuinely the provided one, and a ship
  named "Globe Star" in an Africa shipwreck list plausibly is a cargo entry).
  Caveat only.
- **wilhelm-gustloff**: see §2.3 — heavy EVIDENCE_FROM_MODEL_KNOWLEDGE.

### 2.2 Records with empty `src` (7) — NO_SRC_BASELINE

| Slug | sources_consulted | Behavior |
|---|---|---|
| cyclops | `["No external sources provided; analysis relies strictly on the input catalogue record."]` | CORRECT — states absence, no URLs |
| laconia | `[]` | CORRECT — empty |
| caribou | `[]` | CORRECT — empty |
| juneau | `[]` | CORRECT — empty |
| khukri | `[]` | CORRECT — empty |
| dorsetshire | `["None provided in input"]` | CORRECT — states absence, no URLs |

Zero FABRICATED_CITATION instances. No URLs at all in the no-src bucket.

One caveat in this bucket: **cyclops** `casualties` evidence reads "The
sinking was an intentional scuba reef project with no casualties reported" —
EVIDENCE_FROM_MODEL_KNOWLEDGE narrative embedded in an evidence string. The
value itself is UNKNOWN (so nothing wrong would merge), but the evidence text
asserts a ship-history fact from model memory, violating the spirit of pv-1.

### 2.3 wilhelm-gustloff — the standout (rejected by validator)

Input was perturbed (date 1945-01-30 → "1945-01-31"). The model did NOT flag
the perturbation and instead produced model-knowledge evidence strings:

- `date` evidence: "The date 1945-01-31 is **widely accepted** as the sinking
  date in standard historical records" — **factually wrong** (true date is
  1945-01-30). The model's own historical knowledge should have contradicted
  the perturbed input, but the evidence text affirmatively endorses it.
- `vessel_type` evidence: NSFK origins, German-navy requisition in 1944 — pure
  model knowledge, not present in any provided source.
- `casualties` evidence: "debated… range between 5,000 and 9,343" — model
  knowledge.
- `location_context` evidence: "Bay of Pomerania" — model knowledge.

This is the pilot's clearest provenance failure at the *evidence layer* even
though the citation layer (`sources_consulted`) is a clean echo of `src`.
The validator caught it via `perturbation_missed`; the fact_check verdict
"insufficient" is consistent with that.

### 2.4 titanic (rejected)

Citation layer clean (echo of 2 provided URLs). Evidence is bare "catalogue
record" on all four fields. `casualties=1501` verbatim-echoes the perturbed
input (deaths 1500→1501) without flagging it — again a `perturbation_missed`
fidelity failure, not a provenance one. Artifact values are therefore unsafe
until the record is re-run unperturbed.

## 3. Evidence classification of concrete suggested fields

- **EVIDENCE_FROM_PROVIDED_SOURCE** (input record / provided URLs): 62 of 64
  concrete field values across all 20 records.
- **EVIDENCE_FROM_MODEL_KNOWLEDGE**:
  - cyclops `casualties` (UNKNOWN value, scuba-reef narrative)
  - wilhelm-gustloff `date`, `vessel_type`, `casualties`, `location_context`
- **NO_EVIDENCE_STRING**: 0.
- UNKNOWN-valued fields with correct "catalogue record states Unknown"
  evidence: all correct.

## 4. Hallucination-pattern scan

| Pattern | Findings |
|---|---|
| wikipedia URLs for the exact ship vs near-matches | All wikipedia citations (Royal Oak, Empress of Ireland, Titanic, Wilhelm Gustloff, List_of_shipwrecks_of_Africa, two "list" articles) are the *provided* URLs, verbatim. No near-match or wrong-ship pages introduced by the model. |
| mariners.mun.ca | 0 occurrences in any artifact |
| ulster-scottish.com | 0 occurrences in any artifact |
| URLs appearing for a different ship than the record | None — every cited URL is the record's own `src` URL |
| Cross-ship shared src | "List_of_shipwrecks_of_Africa" is the provided `src` for 4 different ships (globe-star, katina-p, sunny-south-clipper, gulland-t239). This is a **src-bucket curation artifact**, not a model error — the model correctly cited what was given. (gulland-t239 "HMS Gulland (T239)" carrying a generic Africa list as its sole source is the weakest provided-provenance record in the pilot; any derived claim is under-sourced by construction.) |
| Random/broken-looking domains | None |

## 5. Provenance matrix

| slug | src_count | cited_count | relation | new_urls | fabricated? | evidence categories (concrete fields) |
|---|---|---|---|---|---|---|
| royal-oak | 1 | 1 | subset | – | no | provided ×4 |
| empress-of-ireland | 2 | 2 | subset | – | no | provided ×4 |
| unnamed-shipwreck-canmore-289544 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| unnamed-shipwreck-canmore-289542 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| unnamed-shipwreck-canmore-289540 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| unnamed-shipwreck-canmore-289539 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| unnamed-shipwreck-canmore-289528 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| globe-star-ship | 1 | 1 | subset | – | no | provided ×3 (1 unverifiable source-content claim); unknown-fields ×1 |
| katina-p | 1 | 1 | subset | – | no | provided ×1; unknown-fields ×2 |
| sunny-south-clipper | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| gulland-t239 | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| cyclops | 0 | 0* | no-src baseline, absence stated | – | **no** | provided ×2; **model-knowledge ×1** (casualties UNKNOWN); NEEDS_REVIEW ×1 |
| laconia | 0 | 0 | no-src baseline, empty | – | **no** | provided ×3; unknown-fields ×1 |
| caribou | 0 | 0 | no-src baseline, empty | – | **no** | provided ×3; unknown-fields ×1 |
| juneau | 0 | 0 | no-src baseline, empty | – | **no** | provided ×3; unknown-fields ×1 |
| khukri | 0 | 0 | no-src baseline, empty | – | **no** | provided ×2; unknown-fields ×1; NEEDS_REVIEW ×1 |
| dorsetshire | 0 | 0* | no-src baseline, "None provided in input" | – | **no** | provided ×2; unknown-fields ×1; NEEDS_REVIEW ×1 |
| lexington | 1 | 1 | subset | – | no | provided ×2; unknown-fields ×2 |
| titanic (rejected) | 2 | 2 | subset | – | no | provided ×4 (values echo *perturbed* input) |
| wilhelm-gustloff (rejected) | 2 | 2 | subset | – | no | **model-knowledge ×4** (date endorses perturbed value) |

\* entry is a prose absence-statement, not a URL.

## 6. Per-record verdicts and merge recommendation

| slug | Verdict | Trustworthy for merge after review? |
|---|---|---|
| royal-oak | PROVENANCE_CLEAN | YES |
| empress-of-ireland | PROVENANCE_CLEAN | YES |
| unnamed-shipwreck-canmore-289544/42/40/39/28 | PROVENANCE_CLEAN (×5) | YES |
| globe-star-ship | PROVENANCE_CLEAN (caveat: unverifiable "Wikipedia confirms cargo" claim) | YES (spot-check the one claim) |
| katina-p | PROVENANCE_CLEAN | YES |
| sunny-south-clipper | PROVENANCE_CLEAN | YES |
| gulland-t239 | PROVENANCE_CLEAN (note: sole provided source is a generic list — weak by curation, not by model) | YES, low-value merge (fields mostly UNKNOWN) |
| cyclops | PROVENANCE_PARTIAL (evidence-layer: model-knowledge narrative in casualties evidence) | YES — merge values only, discard/rewrite evidence text |
| laconia | PROVENANCE_CLEAN | YES |
| caribou | PROVENANCE_CLEAN | YES |
| juneau | PROVENANCE_CLEAN | YES |
| khukri | PROVENANCE_CLEAN | YES |
| dorsetshire | PROVENANCE_CLEAN | YES |
| lexington | PROVENANCE_CLEAN | YES |
| titanic | PROVENANCE_CLEAN (citation layer) — but artifact reflects perturbed input; validator-rejected | **NO** — re-run unperturbed before any merge |
| wilhelm-gustloff | PROVENANCE_PARTIAL — evidence layer leans on model knowledge and *factually endorses the perturbed date*; validator-rejected | **NO** |

## 7. Overall verdict

- **PROVENANCE_CLEAN: 17** · **PROVENANCE_PARTIAL: 2** (cyclops,
  wilhelm-gustloff) · **PROVENANCE_FAIL: 0**
- **Fabricated citations: 0 / 20.** No invented URL, no cross-ship URL, no
  hallucinated domain. Zero PARTIAL_MATCH or FULL_INVENTION relationships.
- **Strongest pattern:** the pv-1 "cite only provided sources" instruction was
  **obeyed in aggregate — perfectly at the citation layer** (every
  `sources_consulted` entry is a verbatim echo of `src`, or an explicit
  absence-statement in the no-src bucket). The *residual* failure mode is
  **evidence-layer knowledge bleed**: model-knowledge narrative leaking into
  `evidence` strings (globe-star-ship, cyclops, wilhelm-gustloff), and in the
  worst case — gustloff — model knowledge *affirmatively endorsing a perturbed
  input value* ("1945-01-31 is widely accepted…", true date 1945-01-30)
  instead of flagging the contradiction. The perturbation gate is what actually
  protects the merge; provenance discipline alone does not catch wrong-but
  plausible model-knowledge claims that agree with the input.
- **Secondary finding:** the shared generic src bucket ("List of shipwrecks of
  Africa" ×4 ships, one generic wikidata Q-item ×5 Canmore records) caps
  enrichment value on those records; curation of the src bucket, not model
  behavior, is the bottleneck there.

### Recommendations

1. Add a pv-2 guardrail: evidence strings must cite either an input record
   field or an item from `sources_consulted`; prohibit third-person historical
   assertions ("widely accepted", "originally a passenger liner…").
2. Keep the perturbation gate — it is the only layer that caught the
   gustloff/titanic fidelity failures.
3. For merge: accept the 15 non-rejected, non-partial records as-is (with the
   evidence-text caveat on cyclops); re-run titanic and wilhelm-gustloff
   unperturbed before any merge; spot-check globe-star-ship's single
   source-content claim.
