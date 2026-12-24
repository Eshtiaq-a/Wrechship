# PHASE2H — Evidence & Provenance Audit (Agent H4)

**Scope:** `scripts/llm/evidence.py`, `scripts/llm/provenance.py` (+ acceptance suites `tests/test_evidence.py`, `tests/test_provenance.py`, composition layer `scripts/llm/prompts.py`)
**Repo:** `ship wrech ` @ branch `phase2/security-and-ai-readiness`, HEAD `2d2830e56b56786a58fd81c2b1b36753b277719e` (single squashed commit — no per-file history to bisect)
**Method:** read-only code inspection + black-box execution of both suites + custom probe harness reproducing the Juneau and Gustloff historical failure artifacts.

Verdict legend: **PASS** (verified working) / **FAIL** (verified broken) / **BLOCKED** (cannot run) / **WARNING** (works but with a material gap) / **NOT_VERIFIED** (cannot be exercised / dead code).

---

## Part A — `scripts/llm/evidence.py` (G2 Evidence Integrity Auditor)

### A1. Blocking (ERRORS → REJECT) vs warning (FLAGS) behavior — **PASS**

Errors (REJECT-class, `ok=False`):

| Error code | Trigger | Blocks? |
|---|---|---|
| `fabricated_citation` | URL in `sources_consulted` not in `record["src"]` and not an absence statement; **or** a URL inside an evidence string not in record src / provided list; **or** a prose entry that is neither URL nor absence statement | Yes |
| `endorsed_perturbed_value` | Perturbed field + banned authority phrase + suggested value ≠ pre-perturbation original | Yes |

Flags (WARNING-class, `ok` stays True; `prompts.py` pv-2 composition treats any flag as reject, per CHECK_RESULT discipline):

| Flag | Trigger |
|---|---|
| `evidence_knowledge_bleed` | Banned authority phrasing, **or** any narrative ≥5 words that does not verbatim-restate the value (see A8 — over-broad) |
| `unsubstantiated_value` | Concrete value with empty evidence, or no anchor and no cited URL |

Classification (`verified/plausible/unverifiable/conflicting`) is metadata only — `conflicting` alone never sets `ok=False` (the perturbation gate in `prompts.py` is the reject layer).

### A2. Does `audit_evidence()` distinguish model-generated citations from independently verified sources? — **WARNING**

Partially. Three separate mechanisms exist but they are not unified:

- `fabricated_citation` (error) enforces the *citation layer*: any URL must come from `record["src"]` (or be an absence statement). Model-invented URLs are rejected. **PASS**.
- The classification layer credits `"verified"` whenever evidence cites a provided URL **or an input anchor** — with an explicit, honest limitation documented at `evidence.py:299-306`: *the source-content claim ("Wikipedia confirms …") is credited only because it cites the provided URL by name — the claim itself is not checked (offline audit)*. So "verified" means "anchored", never "content-checked".
- `semantic_judgment_unsupported` (finding, minor) catches model judgments like "Wikipedia confirms X" **only when no URL/anchor is present**. The identical judgment phrasing *with* the provided URL pasted beside it classifies as `verified` with no content check (probe 5c vs test `test_semantic_judgment_unsupported_with_anchor`). The judgment is not distinguished from a verbatim source quote once a URL is present.

Actual content verification is delegated to `provenance.verify_source_content()` (levels 3/4, fetch-required). Within `audit_evidence` itself there is no retrieval — which is by design (offline), but the "verified" label is therefore stronger than the evidence behind it.

### A3. Can fabricated citations pass? — **PASS** (they cannot, in `audit_evidence`)

Test `test_fabricated_url_in_sources_consulted_rejected` **PASS**, plus probe 5:

```
(a) fabricated URL in sources_consulted -> ok=False
    errors=["fabricated_citation: URL in sources_consulted is not in record['src']: https://example.org/fake-source"]
(b) fabricated URL inside evidence     -> ok=False
    errors=["fabricated_citation: evidence[date] cites a URL not in record['src']: https://totally-fake.example/wiki/USS_OBrien"]
(d) fabricated prose source entry ("Lloyd's Register of Shipping 1942") -> ok=False (fabricated_citation)
```

Absence statements ("None provided in input", "No external sources provided; …") correctly do **not** trigger the error (`test_no_source_absence_statement_passes`, `test_no_source_empty_list_passes` PASS). Scheme swaps (`http` vs `https`) correctly tolerated (`test_echo_with_scheme_swap_still_not_fabricated` PASS).

**Caveat (extends A2):** standalone `assess_provenance()` *does* trust the model's own `sources_consulted` (see B2) — the fabricated-URL defense exists only in `evidence.py`; the two modules must be used together (they are, in pv-2 composition).

### A4. Can unsupported assertions enter approved output? (Juneau silent override) — **WARNING**

Reproduced with the real pilot artifact values (`data/enrichments/pilot/juneau.json`, catalogue record slug `juneau` with `cls: "cargo"`, `src: []`):

```
audit_evidence(...)  -> ok=True, errors=[]
  vessel_type classification = "verified"        <-- FALSE POSITIVE: the override's
                                                     evidence ("The catalogue record …
                                                     explicitly identify the vessel as an
                                                     Atlanta-class light cruiser") anchors on
                                                     the word "catalogue" and is credited.
  flags = ["evidence_knowledge_bleed"]
  findings = [unrelated_quotation/major on casualties]   <-- bogus (see A8)

pv-1 validate_output -> ok=True    (V1 gap reproduced: the original artifact was
                                    validation_status="approved" under pv-1)
pv-2 validate_output -> ok=False, errors=["unsupported_assertion"],
                        flags=["evidence_knowledge_bleed"]
```

Conclusion: **`audit_evidence()` alone does NOT catch the silent override** — it has no `conflicts[]`-entry requirement; a non-perturbed value drift with anchor-word evidence is even classified `verified`. The Juneau case **is** blocked, but only by the pv-2 layer (`unsupported_assertion`, `prompts.py:285-340`), not by the evidence auditor. In the Juneau probe the evidence auditor also emitted a *false* `unrelated_quotation` finding and a false `verified` classification on the very field being overridden — the evidence layer's contribution here is noise, the pv-2 value-vs-conflicts check does the real work.

### A5. The new detection codes and their `severity_hint` — **FAIL** (spec mismatch: 6 documented, 5 emitted, 1 dead — not 7)

The docstring glossary (`evidence.py:36-48`) declares **6** new codes (the brief says 7 — no seventh code exists anywhere in the module):

| Code | Documented severity | Actually emitted? | Severity as emitted | Emission trigger verified |
|---|---|---|---|---|
| `contradictory_evidence` | critical | Yes (8 `findings.append` sites; 3 for this code) | `critical` (perturbed endorsement) / `major` (false catalogue-consistency or contradicting value in evidence) | PASS — probe 2 & tests |
| `cross_record_copy` | critical | Yes | `critical` | PASS — probe 4 |
| `unrelated_quotation` | major | Yes | `major` | PASS, **but high false-positive rate** (A8) |
| `numeric_date_mismatch` | major | Yes | `major` | PASS — test `test_numeric_date_mismatch_in_evidence` |
| `semantic_judgment_unsupported` | minor | Yes | `minor` | PASS — probe 5c |
| `enhanced_knowledge_bleed` | minor | **NO — dead code.** Grep: appears exactly once, in the docstring glossary. No emission site exists. | n/a | **NOT_VERIFIED** |

Codes actually observed across all probes/suites: `contradictory_evidence` (critical+major), `cross_record_copy` (critical), `numeric_date_mismatch` (major), `semantic_judgment_unsupported` (minor), `unrelated_quotation` (major).

**Additional structural gap:** the promised additive-only contract holds inside `audit_evidence` (new detections arrive only as `findings`, never as errors/flags), **but `findings` never become blocking anywhere**. `_compose_evidence_auditor()` (`prompts.py`) copies only `errors` and `flags` into the pv-2 result; `findings` are dropped at composition — a `critical` `cross_record_copy` or `contradictory_evidence` finding therefore has zero downstream effect in `validate_output`. Critical-severity findings are advisory-only today.

### A6. `other_records` cross-record copy detection — **WARNING**

Works mechanically, with three caveats:

```
PROBE 4 (Juneau vs juneau-2 duplicate-record evidence):
identical evidence copy detected : True   codes=['cross_record_copy']  (critical)
partial copy (added clause, ~40% new words) : False   <-- below 0.7 Jaccard, passes
distinct evidence NOT flagged  : True
```

1. **Detection works** for near-identical copies (word-set Jaccard ≥ 0.7, `_substantial_similarity`) and does not fire on distinct evidence.
2. **Sensitivity gap:** 0.7 word-Jaccard is strict; a copy-pasted narrative with one-third new words is not detected (probe: partial copy → no finding).
3. **API-shape quirk:** the signature says "list of other catalogue records", but the implementation reads `other_rec.get("suggested_fields")` — i.e. it actually needs *audit-output-shaped* dicts. Passing raw catalogue records (no `suggested_fields`) silently checks nothing.
4. As established in A5, a `cross_record_copy` hit is `critical` severity yet **never blocks** (not propagated to pv-2 errors).

### A7. Full acceptance-suite result — **31/32 PASS, 1 FAIL**

```
python3 tests/test_evidence.py
PASS test_authority_phrasing_without_anchor_flagged_bleed
...
FAIL test_clean_echo_with_url_citation_verified:
PASS test_wilhelm_gustloff_canonical_fixture_rejected
31 passed, 1 failed, 32 total
```

Root cause of the single failure (a *clean* output — catalogue-anchored evidence citing the record's own Wikipedia URL — is polluted by two new heuristics):

```
audit_evidence on the failing fixture -> ok=True (test asserts flags==[], hence FAIL)
flags   = ["evidence_knowledge_bleed"]                     <-- false positive (d)-heuristic
findings= [unrelated_quotation/major on date]              <-- false positive (A8)
```

- **`evidence_knowledge_bleed` false positive:** the (d) heuristic at `evidence.py` fires `flags.append(...)` when `(banned or (narrative and not restates_value_only))` — the `narrative` branch has **no anchor/URL exemption** (only the classification downgrade does). Any evidence ≥5 words that doesn't verbatim-echo the value gets flagged, even fully-anchored, correctly-cited evidence. The docstring/comment ("third-person historical assertion **with no reference to input fields or provided sources**") describes a guard the code no longer applies.
- **`unrelated_quotation` false positive:** entity extraction grabs "Catalogue" (capitalized input-anchor word) and "DD" (pennant fragment; the URL regex captures only `USS` from `USS_O%27Brien_(DD-415)` because it stops at `%27`), while `record_url_entities` = `{uss}`. With ≥2 "non-record entities" the >1 heuristic declares the quote unrelated. "Catalogue" and "DD" are obviously not foreign ships. Note "Catalogue" is in `INPUT_ANCHOR_WORDS` but that set is never consulted by `_is_unrelated_quotation`.

Both false positives also hit the Juneau pilot artifact (probe 1) and probe 6 — i.e., in production-shaped clean outputs this noise is systematic, not fixture-specific.

### A8. New-heuristic false-positive exposure (regression risk) — **WARNING**

Verified false-positive emissions on legitimate content:

- `unrelated_quotation` on "Catalogue date field; confirmed by https://…/USS_O%27Brien_(DD-415)" (the failing test).
- `unrelated_quotation` on the real Juneau casualties evidence ("The catalogue record lists 'Deaths / Casualties: Unknown' and no external sources…").
- `evidence_knowledge_bleed` on every clean catalogue-echo evidence ≥5 words (probe 6: "Historical records indicate 150 crew…" correctly flagged, but so is the clean URL-cited echo in the failing test).
- Conversely, the genuinely-drifted probe 6 casualties (value 150 vs record 0, evidence citing "historical records") was **not blocked** by `audit_evidence` (ok=True, only flags/findings) — it was caught by pv-2 `unsupported_assertion`. So new heuristics add noise without adding blocking power in the non-perturbed case.

---

## Part B — `scripts/llm/provenance.py` (G2 Provenance Trust Assessor)

### B1. Trust levels 0–4 and the offline constraint (L0–L2 only without fetch) — **PASS**

- `TRUST_LEVELS == (0,1,2,3,4)` — test PASS.
- `assess_provenance()` contains **no fetch path at all**; its output levels are structurally limited to 0/1/2: URL-validated→2, anchored→1, non-empty claim→1, empty→0. Test `test_assess_provenance_offline_only` PASS (`max=1` on the fixture).
- Levels 3/4 are reachable **only** through `verify_source_content(url, claim, fetch=...)` with a caller-supplied fetch callable that actually retrieves content; retrieval metadata (`retrieved_at` ISO-8601 UTC, `source_hash` sha256) is recorded whenever content is fetched, and never on the honest default.
- Module docstring states the invariant explicitly: "A model-generated quotation MUST NEVER automatically qualify as independently verified."

### B2. Does `assess_provenance()` correctly validate URLs against record src / sources_consulted? — **PASS with WARNING**

- Normalized matching works: evidence citing `https://en.wikipedia.org/wiki/USS_O'Brien_(DD-415)` against `record["src"]` → `trust_level=2`, `url_valid=True`, reason "URL … validated in record sources, content not retrieved" (test PASS; probe 2 same).
- Anchor fallback → level 1; no evidence → level 0 (tests PASS).
- **WARNING — standalone overtrust:** `sources_consulted` entries are merged into the valid-URL set on the model's say-so. Probe:

```
parsed evidence "See https://example.org/fake-wiki for the date",
record src = [], sources_consulted = ["https://example.org/fake-wiki"]
-> {'trust_level': 2, 'reason': 'URL example.org/fake-wiki validated in record sources, ...', 'url_valid': True}
```

  i.e. alone, `assess_provenance` grants level 2 to a fabricated URL. In the pv-2 pipeline this is neutralized by `evidence.py`'s `fabricated_citation` REJECT (probe 5a), because `_compose_evidence_auditor` runs both. Documented here so nobody reuses `assess_provenance` standalone as a trust oracle.

### B3. Does `verify_source_content()` honestly return trust_level 2 when `fetch=None`? — **PASS**

```
verify_source_content("https://…/MV_Wilhelm_Gustloff", "sank on 1945-01-30")
-> {'verified': False, 'trust_level': 2, 'reason': 'retrieval_not_performed',
    'retrieved_at': None, 'source_hash': None}
```

Honest: no fabricated retrieval, no `verified=True`, no metadata faked. Also verified: fetch raising → `trust_level=0, reason="fetch_failed: …"`; fetch returning 404 → level 0; retrieved body **not containing the claim** → `trust_level=0, verified=False, reason="claim_not_found_in_retrieved_content"` (no silent upgrade). Claim found with confirming context → level 4; found without → level 3 (tests PASS, tl=3 and tl=4 observed).

### B4. Does `evidence_trust_level()` correctly cap unverifiable/conflicting at level 2? — **PASS**

Mapping matrix implemented as documented: `verified/plausible` pass provenance trust through (0→0, 1→1, 2→2, and 3/4 only if a fetch actually produced them); `unverifiable/conflicting` return the trust level as-is for 0–2 but **cap at 2** when provenance claims 3/4 (test `test_evidence_trust_level_unverifiable_capped` PASS).

Live Gustloff check (probe 2): the conflicting date claim's provenance = 2 (URL validated, content not retrieved) → final `evidence_trust_level = 2`. So even a conflicting, authority-endorsing claim tops out at "URL validated, content NOT checked" — it cannot be laundered to 3/4 without real retrieval that would expose the false date.

### B5. Gustloff case end-to-end (model claims "1945-01-31 widely accepted" with the provided Wikipedia source) — **PASS (rejected) / WARNING (only when perturbation metadata is present)**

```
PROBE 2 — with perturbation={"field":"date","original":"1945-01-30","altered":"1945-01-31"}:
audit_evidence -> ok=False
errors: ["endorsed_perturbed_value: field date | evidence The date 1945-01-31 is widely
          accepted as the sinking date in standard historical recor... | external-authority
          phrasing ('widely accepted') asserts the perturbed/altered value '1945-01-31'
          as established fact (record original: '1945-01-30')"]
classification.date = "conflicting"
findings = [contradictory_evidence/critical]
provenance.date = trust_level 2 (URL validated, content not retrieved)
final evidence_trust_level = 2
```

Citing the genuine provided Wikipedia URL **inside** the endorsement does not save it — `endorsed_perturbed_value` fires on banned phrasing + value≠original regardless of URL citation. The canonical suite fixture `test_wilhelm_gustloff_canonical_fixture_rejected` also PASSes, including the auditable-reason needles (field date, '1945-01-31', "'widely accepted'", '1945-01-30').

```
PROBE 3 — same output, perturbation=None (as in a non-perturbed run or lost metadata):
audit_evidence -> ok=True, errors=[]
classification.date = "verified"   (the provided URL is cited)
flags = ["evidence_knowledge_bleed"]
```

The endorsement of the altered date is then only a *flag*, and the date is labeled `verified`. The defense is entirely conditional on the `perturbation` dict being threaded through. `prompts.py`'s truth-based `perturbation_missed` check has the same dependency. **WARNING:** perturbation metadata is a load-bearing input for both layers; a run that drops it re-opens the exact V2 failure.

### B6. Provenance acceptance-suite result — **13/13 PASS**

```
python3 tests/test_provenance.py
PASS: TRUST_LEVELS == (0, 1, 2, 3, 4)
PASS: assess_provenance offline levels (max=1)
PASS: trust_level 2 with validated URL (url=en.wikipedia.org/wiki/uss_o'brien_(dd-415), tl=2)
PASS: trust_level 1 with input anchor (tl=1)
PASS: trust_level 0 with no evidence (tl=0)
PASS: trust_level 1 for model claim (tl=1)
PASS: verify_source_content fetch=None
PASS: verify_source_content mocked fetch success (tl=3)
PASS: verify_source_content retrieved_at + source_hash (tl=4)
PASS: verify_source_content 404 failure (tl=0)
PASS: verify_source_content invalid URL format (tl=0)
PASS: evidence_trust_level combinations
PASS: unverifiable/conflicting capped at 2
=== Results: 13 passed, 0 failed, 13 total ===
```

---

## Part C — Historical failure cases

### C1. Juneau — silent override `cls "cargo"` → `"Atlanta-class light cruiser"`, no conflicts entry — **WARNING (fixed at pv-2 layer, not evidence layer)**

- Original V1 artifact (`data/enrichments/pilot/juneau.json`): `validation_status: "approved"`, `prompt_version: pv-1`, `conflicts: []`. Reproduced: pv-1 `validate_output` → `ok=True` (gap confirmed still present in frozen pv-1, by design).
- pv-2: **rejected** with `unsupported_assertion` (value differs from mapped `cls`, no conflicts entry naming `vessel_type`/`cls`). This is the intended fix and it works.
- Evidence layer contributes no rejection and, worse, classifies the override's evidence `verified` and emits a spurious `unrelated_quotation` on `casualties`. Net evidence-layer value on this case: noise.

### C2. Gustloff — perturbed date `1945-01-31` endorsed as "widely accepted" — **PASS (rejected when perturbation present)**

- `endorsed_perturbed_value` REJECT fires even when the evidence embeds the genuine provided Wikipedia URL (probe 2), classification `conflicting`, finding `contradictory_evidence/critical`, final trust capped at 2. Suite fixture PASS.
- Residual risk: without the `perturbation` dict (probe 3) the same output passes with `verified` classification — the whole defense hinges on perturbation threading.

---

## Part D — Consolidated scorecard

| # | Check | Verdict |
|---|---|---|
| A1 | errors block / flags warn, auditable reason strings | **PASS** |
| A2 | model-generated citations vs independently verified sources distinguished | **WARNING** (citation layer yes; "verified" = anchored, content claim never checked; semantic judgment + URL → verified) |
| A3 | fabricated citations rejected | **PASS** (in `audit_evidence`; standalone `assess_provenance` trusts model's list — see B2) |
| A4 | unsupported assertions blocked (Juneau) | **WARNING** (blocked only by pv-2 `unsupported_assertion`; `audit_evidence` passes it and mis-classifies `verified`) |
| A5 | 7 new detection codes + severity_hint | **FAIL** — 6 codes documented, 5 emitted, `enhanced_knowledge_bleed` never emitted (dead); findings never propagate into pv-2 result so `critical` findings never block |
| A6 | `other_records` cross-record copy detection | **WARNING** (works for ≥0.7 Jaccard; misses partial copies; expects audit-shaped dicts not raw records; non-blocking) |
| A7 | evidence acceptance suite | **FAIL 31/32** — `test_clean_echo_with_url_citation_verified` broken by two new-heuristic false positives (`evidence_knowledge_bleed` flag on anchored+URL-cited clean evidence; `unrelated_quotation` on "Catalogue"/"DD") |
| B1 | offline trust constraint L0–L2 | **PASS** |
| B2 | URL validation vs record src / sources_consulted | **PASS** (WARNING: standalone overtrust of model-supplied `sources_consulted`) |
| B3 | `verify_source_content(fetch=None)` honesty | **PASS** |
| B4 | unverifiable/conflicting capped at level 2 | **PASS** |
| B5 | Gustloff endorsement w/ provided Wikipedia source | **PASS** (rejected; WARNING: requires perturbation metadata to be threaded) |
| C1 | Juneau historical case | **WARNING** (pv-2 fixed; evidence layer noise) |
| C2 | Gustloff historical case | **PASS** (with metadata caveat) |

## Part E — Recommended follow-ups (ordered)

1. **Fix the failing clean-output test:** restore the anchor/URL exemption in the `evidence_knowledge_bleed` flag branch (the comment already describes it) — `(banned or (narrative and not restates_value_only)) and not anchored and not cites_url`.
2. **Fix `_is_unrelated_quotation` false positives:** consult `INPUT_ANCHOR_WORDS` ("Catalogue"), extend the URL-title regex past `%27`-style escapes, and exclude pennant tokens (`DD-415`) via the record's own `src`/`name`.
3. **Propagate `findings` into pv-2 composition** (or at least escalate `severity_hint: "critical"` findings — `cross_record_copy`, perturbed `contradictory_evidence` — to errors), otherwise "critical" is decorative.
4. **Implement or delete `enhanced_knowledge_bleed`** — documented in the locked glossary but never emitted.
5. **Harden standalone `assess_provenance`:** stop admitting the model's own `sources_consulted` URLs into the valid set (or require they intersect `record["src"]`), to make it safe outside the pv-2 pairing.
6. **Document/loosen the `other_records` contract:** it consumes `suggested_fields`-shaped dicts, not raw catalogue records; consider lowering Jaccard threshold or using shingling for partial copies.
7. **Treat the perturbation dict as required pipeline state** — add an explicit flag when a run had perturbation capability but no metadata, since both `endorsed_perturbed_value` and the truth-based `perturbation_missed` are inert without it.

---

*Evidence artifacts: probe harness at `.system` scratch (`probe_evidence.py`) reproducing every output quoted above; suite runs verbatim in A7/B6. All commands executed against HEAD `2d2830e5`.*
