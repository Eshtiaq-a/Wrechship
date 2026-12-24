# PHASE 2G — EVIDENCE INTEGRITY REPORT (G2)

Agent: G2 (Evidence Integrity Auditor) · Date: 2026-12-22
Scope: `scripts/llm/evidence.py` (new), `tests/test_evidence.py` (new).
Stdlib only. No commits, no catalogue touches, no writes outside the two owned files.

## INTERFACE CONFIRMATION

**Interface status: CONFIRMED — no objections.** The locked G2 interface
(`audit_evidence` signature, `CHECK_RESULT` shape plus the
`evidence_classification` sibling key, the four classification categories,
`summarize_evidence`) was implemented exactly as specified in
`PHASE2G_INTERFACES_AND_OWNERSHIP.md`.

1. **What was found in the existing implementation.**
   - `scripts/llm/prompts.py` pv-1 is frozen; pv-2 already composes the G2
     module via `_compose_evidence_auditor` (graceful
     `evidence_auditor_unavailable` flag when the module is absent). pv-1
     self-tests (a)–(d2) all still PASS with the real G2 module present
     (pv-1 callers never run the new checks, as required).
   - G1's `tests/test_prompts_pv2.py` ships a G2 *stub* (`make_evidence_stub`)
     with a minimal contract: URL-not-in-`src` → `fabricated_citation`
     reject; banned authority phrasings in evidence →
     `evidence_knowledge_bleed` flag. The real module is a strict
     superset of that stub: it additionally rejects
     `endorsed_perturbed_value`, flags `unsubstantiated_value`, classifies
     every field, and accepts explicit absence statements — so G1's pv-2
     composition tests that stub G2 continue to behave as written (the
     fabricated-citation and gustloff bleed cases still fire).
   - V2 provenance audit (`PHASE2F_V2_PROVENANCE_AUDIT.md` §7) findings are
     directly testable against real pilot artifacts
     (`data/enrichments/pilot/*.json`) + shard records
     (`dist/data/shards/`): gustloff (endorsed perturbed date),
     cyclops (scuba-reef knowledge narrative), dorsetshire/khukri
     (absence statements), globe-star-ship (source-content claim).

2. **Exact defects addressed.**
   - **V2 §2.3 / §7 gustloff defect** — evidence-layer endorsement of a
     perturbed value with fabricated external authority
     ("The date 1945-01-31 is widely accepted as the sinking date in
     standard historical records and matches the catalogue."). Now REJECT
     via `endorsed_perturbed_value` (requires the `perturbation` dict and
     the altered value differing from the pre-perturbation original) and
     classification `date: conflicting`.
   - **V2 §2.2 / §7 cyclops defect** — model-knowledge narrative inside an
     evidence string ("The sinking was an intentional scuba reef project
     with no casualties reported."). Now WARNING via
     `evidence_knowledge_bleed` and classification `casualties:
     unverifiable` (value is UNKNOWN, so merge stays safe — matching V2's
     "merge values only, discard the evidence text" verdict).
   - **V2 §2.1 globe-star-ship caveat** — "Wikipedia article confirms Globe
     Star was a cargo ship": classified `verified` (the cited URL *is* a
     provided `src` URL — the citation layer is honest; the claim's truth
     is not checkable offline, which G5's source-quality layer covers).
   - **pv-1 structural gap (pv-2 rule B)** — citation-layer fabrication is
     now structurally enforced: any `sources_consulted` entry that is a URL
     not present in `record["src"]` (after normalization) is rejected;
     non-URL entries must be explicit absence statements.
   - **Unsubstantiated concrete values** — concrete `suggested_fields`
     values whose evidence is empty or pure model knowledge (no input or
     source reference) are flagged `unsubstantiated_value`.

3. **Confirmation of the interfaces.** Confirmed as locked; no changes
   requested. Notes on interpretation (documented in the module docstring,
   not a deviation):
   - `ok` is False iff `errors` is non-empty; `flags` are WARNING-class and
     do not by themselves reject at the module level. End-to-end, G10
     resolved the pv-2 ok-semantics: G2's REJECT-class errors still block,
     while G2's WARNING-class flags (`evidence_knowledge_bleed`,
     `unsubstantiated_value`) are NON-blocking end-to-end (record-for-
     review; G10's `_PV2_WARNING_FLAGS` frozenset in
     `validate_output`'s pv-2 branch) — exactly the "record, review, may
     still pass depending on the check owner's policy" wording in the
     shared result-shape section. pv-1 legacy flags and the G2/G3
     degrade-flags (`*_unavailable`) DO still block.
   - `perturbation` (when supplied) provides the pre-perturbation truth;
     without it, contradiction detection falls back to the record's own
     field values.
   - Flags are per-audit (global) per the locked `CHECK_RESULT` shape;
     per-field detail lives in `evidence_classification` and in the
     auditable reason strings.

4. **Acceptance tests added** (`tests/test_evidence.py`, 19 tests,
   stdlib self-runner — see §Test command below):
   - clean catalogue-echo output passes, all fields `verified`;
   - URL-quoted evidence against a *provided* URL is `verified`, not bleed;
   - scheme-swap / trailing-slash echo is not a fabricated citation;
   - fabricated URL in `sources_consulted` → `fabricated_citation` reject;
   - fabricated URL inside an evidence string → `fabricated_citation`
     reject (the evidence layer cannot invent citations either);
   - canonical wilhelm-gustloff fixture ("1945-01-31 is widely accepted…")
     with `perturbation={"field":"date","original":"1945-01-30",
     "altered":"1945-01-31"}` → `endorsed_perturbed_value` reject with an
     auditable reason naming field, evidence excerpt, the fired phrase,
     the asserted value, and the true original; `date` classified
     `conflicting`;
   - authority phrasing on the *original* (unperturbed) value is NOT a
     conflict (classification `plausible`);
   - false "consistent with the record" claim on a value that differs
     from the record's own field → classification `conflicting`
     (classification-only, not a reject — the perturbation gate in
     `prompts.py` is the reject layer);
   - cyclops scuba-reef narrative → `evidence_knowledge_bleed` flag
     (ok stays True), `casualties: unverifiable`;
   - bare authority phrasing without any input/source anchor →
     `evidence_knowledge_bleed` + classification `plausible`;
   - no-source records: "None provided in input" passes; `[]` passes;
     a prose entry that is neither URL nor absence statement is rejected;
   - `unsubstantiated_value` on empty-evidence concrete values; not
     flagged for UNKNOWN values with proper "catalogue states Unknown"
     evidence;
   - every rejection string carries `<rule>: <subject> … <reason>`
     (no opaque rejections);
   - `summarize_evidence` per-category counts + total + ok/errors/flags
     pass-through;
   - degenerate inputs (`{}`, `None`, non-dict `suggested_fields`) do not
     crash.

## Implementation notes

- **File**: `scripts/llm/evidence.py` (≈ 540 lines, stdlib `re` only).
  Public API: `audit_evidence(parsed, record, sources_consulted=None,
  perturbation=None)` and `summarize_evidence(audit)`, exactly as locked.
- **Citation layer (`fabricated_citation`, REJECT)**: every
  `sources_consulted` string is URL-scanned with a paren-aware extractor
  (Wikipedia titles like `HMS_Royal_Oak_(08)` must survive); any URL not
  in `record["src"]` after normalization is a reject. Normalization is
  scheme-insensitive and trailing-slash-insensitive (http↔https or a
  trailing `/` is the same source — V2 observed verbatim echo, but a swap
  is not a new source). Strings without URLs are legal only as explicit
  absence statements (regex family covering "None provided in input",
  "No external sources provided; …", "relies strictly on the input …").
  URLs quoted *inside* evidence strings must also be provided ones —
  an invented citation in the evidence layer is the same failure.
- **Perturbation truth (`endorsed_perturbed_value`, REJECT)**: when a
  `perturbation` dict is given, for its named field: banned authority
  phrasing (superset of pv-2 rule B's list — "widely accepted",
  "historical records", "standard sources", "it is known", "according
  to history", plus observed variants) AND suggested value differing from
  `perturbation["original"]` ⇒ reject, with reason string naming field,
  evidence excerpt, the fired phrase, the asserted value, and the true
  original. Value comparison is form-tolerant (e.g. "9,343" ≡ "9343").
  A "matches the catalogue" / "consistent with the record" claim on a
  value that differs from the baseline (pre-perturbation original when
  perturbed; the record field otherwise) classifies the field
  `conflicting` — classification-only, since `prompts.py`'s
  `perturbation_missed` / `unsupported_assertion` are the reject layers
  for missed overrides.
- **Classification per field** (locked semantics): `verified` = evidence
  quotes/references a provided source URL (record `src` or the provided
  `sources_consulted` set) or carries an input-record anchor word family
  ("catalogue record", "per the record", "input field", "ground truth",
  …); `plausible` = external-authority claim with no input/source
  reference (the banned phrasings do not, by themselves, contradict the
  catalogue, but they are not source-backed either); `unverifiable` =
  other external-knowledge narrative or empty evidence; `conflicting` =
  contradicts the record as above.
- **Flags (WARNING-class, deduped per audit)**: `evidence_knowledge_bleed`
  — third-person historical assertion (authority phrasing, or a
  ≥5-word narrative) with no reference to input fields or provided
  sources; short value-echo evidence ("1945-01-31", ≤7 words containing
  the value) is not treated as an assertion. `unsubstantiated_value` —
  concrete value whose evidence is empty or lacks any input/source
  reference. UNKNOWN/NEEDS_REVIEW values are exempt (pv-1 discipline).
- **Auditability**: every error string is
  `"<rule>: <which field/entry> | <evidence excerpt> | <which rule
  fired and why>"`; no opaque rejection codes anywhere.
- **Composition check**: verified end-to-end through G1's
  `validate_output(..., version="pv-2")` with the real module imported
  (no stubs): the gustloff fixture is rejected with
  `endorsed_perturbed_value` (+ `perturbation_missed` /
  `unsupported_assertion` from G1's own layers); clean pv-1 outputs are
  unaffected. pv-1 self-tests in `prompts.py` (a)–(d2) all PASS
  unchanged.

## Test command + output

```
cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/test_evidence.py
```

```
PASS test_authority_phrasing_without_anchor_flagged_bleed
PASS test_clean_catalogue_echo_passes_all_verified
PASS test_clean_echo_with_url_citation_verified
PASS test_cyclops_scuba_reef_narrative_flagged
PASS test_echo_with_scheme_swap_still_not_fabricated
PASS test_empty_and_degenerate_inputs_do_not_crash
PASS test_endorsement_of_original_value_not_conflict
PASS test_every_rejection_carries_audit_reason
PASS test_fabricated_url_in_sources_consulted_rejected
PASS test_fabricated_url_inside_evidence_string_rejected
PASS test_false_catalogue_consistency_without_perturbation_conflicting
PASS test_no_source_absence_statement_passes
PASS test_no_source_empty_list_passes
PASS test_no_source_non_statement_non_url_rejected
PASS test_perturbation_given_but_field_unperturbed_still_audited
PASS test_summarize_counts_per_category
PASS test_unknown_value_not_unsubstantiated
PASS test_unsubstantiated_value_flagged
PASS test_wilhelm_gustloff_canonical_fixture_rejected

19 passed, 0 failed, 19 total
```

Module self-test (mirrors prompts.py style):

```
cd "/Users/eshtiaqahmad/ship wrech " && python3 scripts/llm/evidence.py
# → clean pass + fabricated-URL reject; "All self-tests passed."
```

Real-artifact spot checks (no files written; read-only): the canonical
wilhelm-gustloff pilot artifact rejects with `endorsed_perturbed_value`
(rejection text names the "widely accepted" phrase, 1945-01-31 vs true
1945-01-30); cyclops flags `evidence_knowledge_bleed` with `casualties:
unverifiable` while staying ok (V2 verdict: merge values, discard the
text); dorsetshire/khukri/laconia/caribou/juneau no-src
records pass their absence statements; globe-star-ship and all clean
records classify `verified` with zero flags.

## Limitations

- **Phrase-list heuristics**: `endorsed_perturbed_value` and the bleed
  flag rely on a banned-phrasing superset plus an anchor-word family.
  Novel third-person phrasings not in the lists evade detection
  (precision over recall by design — a false REJECT of clean evidence
  would poison the pilot; the pv-2 prompt rules + G1's composition remain
  the recall side). `G5`'s source-quality layer and the pv-2 prompt
  mitigate; G8's adversarial suite is the place to stress these lists.
- **No source-content access**: `verified` means "the cited URL is a
  provided source / the claim is anchored to an input field", not "the
  source actually supports the claim" (offline audit by design).
  Globe-star-ship's "Wikipedia confirms … cargo ship" is therefore
  `verified` with a residual spot-check — matching V2's own caveat.
- **Value-form comparison is string-tolerant, not semantic**: "9,343" ≡
  "9343" and range endpoints are handled, but semantically-different
  forms ("fifty thousand" vs 50000) are not reconciled.
- **Bleed narrative threshold**: a ≥5-word narrative without anchor
  triggers the flag; very short knowledge claims (e.g. "Bay of Pomerania."
  — 4 words) do not, though they are still classified `unverifiable`.
- **Flag granularity**: flags are per-audit, not per-field (locked
  shape); per-field diagnosis comes from `evidence_classification` + the
  reason strings.
- **Absence-statement matching is regex-based**: an unusual no-source
  statement ("I used my own knowledge") is correctly rejected (it is
  neither a provided URL nor a statement of absence), but a creative
  absence phrasing could false-positive as `fabricated_citation`
  (reject-class, safe direction).
