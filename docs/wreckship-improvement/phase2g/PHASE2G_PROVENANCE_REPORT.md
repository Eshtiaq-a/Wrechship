# PHASE 2G PROVENANCE REPORT

## What existed before

Nothing. This is a new module (`scripts/llm/provenance.py`) and test suite
(`tests/test_provenance.py`) introduced in Phase 2G Wave 2 for G2.

There was no offline provenance trust assessment capability in the codebase
prior to this wave. The G1 `evidence.py` module classified evidence as
`verified|plausible|unverifiable|conflicting` but did not distinguish between
"model-provided citation" and "independently verified" sources. There was no
trust hierarchy, no URL validation, and no mechanism for retrieving and
checking source content.

## What was built

### `scripts/llm/provenance.py`

A pure Python, stdlib-only module implementing the Phase 2G trust hierarchy:

**Four functions exported:**

1. **`TRUST_LEVELS = (0, 1, 2, 3, 4)`** — Constant defining the five trust
   levels.

2. **`assess_provenance(parsed, record, sources_consulted=None)`** — Offline
   provenance assessment returning trust_level 0..2 only:
   - **Level 0**: No evidence provided.
   - **Level 1**: Model-provided citation or quotation, NOT independently
     verified (URL not in record src or sources_consulted, or evidence
     anchors to input catalogue fields).
   - **Level 2**: Source URL validated (well-formed http(s), host present in
     record `src` or `sources_consulted`), but content NOT retrieved.

   Key design decisions:
   - **Honest offline defaults**: Never claims trust_level 3 or 4 without a
     fetch function. A model quotation can never automatically qualify as
     independently verified.
   - **URL validation**: Checks that URLs are well-formed http(s) and that
     the host appears in `record["src"]` or `sources_consulted`.
   - **Input field anchors**: Evidence containing phrases like "catalogue
     field", "record states", or referencing "input field" gets trust_level 1
     rather than 2, even if a URL is present, because the URL may not be to
     an independently verified source.
   - Returns detailed per-field results including `trust_level`, `reason`,
     `url`, and `url_valid`.

3. **`verify_source_content(url, claim, fetch=None)`** — Retrieval-aware
   verification:
   - **`fetch=None`** (default): Honestly returns `trust_level: 2` with
     `reason: "retrieval_not_performed"`, never fabricating "verified" or
     "retrieved" flags.
   - On successful retrieval (2xx status): Searches body for claim-relevant
     passage. If found → `trust_level: 3`. If passage + confirming context
     → `trust_level: 4`.
   - Records `retrieved_at` (ISO-8601 UTC) and `source_hash` (sha256 of
     body) whenever content is actually retrieved.
   - Failures (404, timeout, invalid format) recorded honestly; trust never
     silently upgraded.

4. **`evidence_trust_level(evidence_classification, provenance_field)`** —
   Combines G1 evidence classification (`verified|plausible|unverifiable|conflicting`)
   with G2 provenance trust_level (0..4) into the final review-sheet LEVEL
   0..4. Mapping documented in the function docstring:

   | classification \ trust_level | 0 | 1 | 2 | 3 | 4 |
   |---|---|---|---|---|---|
   | verified | 0 | 1 | 2 | 3 | 4 |
   | plausible | 0 | 1 | 2 | 3 | 4 |
   | unverifiable | 0 | 1 | 2 | 0 | 0 |
   | conflicting | 0 | 1 | 2 | 0 | 0 |

   Notes:
   - Level 3/4 require actual retrieval (provenance trust_level 3/4).
   - unverifiable or conflicting claims never upgrade beyond level 2 without
     explicit retrieval that changes the classification.
   - Model citation alone (trust_level 1) never auto-upgrades beyond 1 unless
     content is retrieved and checked.

### `tests/test_provenance.py`

Self-running test suite (13 tests, prints PASS/FAIL lines). Coverage:

- **Trust level assignment**: offline levels 0, 1, 2 for various evidence
  scenarios (no evidence, model claim, input anchor, URL validated).
- **URL validation**: trust_level 2 when URL present in record src.
- **fetch integration**: mocked fetch success → trust_level 3, retrieval
  metadata (retrieved_at, source_hash) recorded.
- **Honest failures**: 404 → trust_level 0, verified=False.
- **Classification + provenance combination**: evidence_trust_level with all
  16 combinations of G1 classification × provenance trust_level.
- **Capping**: unverifiable/conflicting never beyond level 2 without retrieval.

Run: `python3 tests/test_provenance.py` — must pass.

### `docs/wreckship-improvement/phase2g/PHASE2G_PROVENANCE_REPORT.md`

This deliverable document.

## Why it was built

The Phase 2G spec demands an "honest, offline-first trust hierarchy" that
distinguishes between:

- Model-provided citations that are NOT independently verified (Level 1)
- URLs that are validated but content has NOT been retrieved (Level 2)
- Content that HAS been retrieved and a relevant passage identified (Level 3)
- Retrieved passage that directly supports the claim with context checked
  (Level 4)

Without this module, the system would have no way to distinguish model claims
from independently verified facts, risking the propagation of fabricated
authority (the exact problem that the G1 evidence audit was designed to catch,
but at the provenance/trust level rather than the evidence classification level).

## Risks and limitations

### Known limitations

1. **Offline constraint is strict**: `assess_provenance()` returns trust_level
   0..2 only. Levels 3 and 4 require an explicit `fetch` function, which means
   an agent willing to pass a fetch function could technically get level 3/4.
   This is by design — the honesty guarantee is that without retrieval, levels
   3/4 are never claimed.

2. **URL validation is host-level only**: The module checks that the URL host
   appears in `record["src"]` or `sources_consulted`, but does not verify the
   full path or content. A URL like `https://en.wikipedia.org/wiki/Page`
   would match if `record["src"]` contains the same base, but the actual
   Wikipedia page content has not been checked.

3. **Simple claim-matching in `verify_source_content`**: The retrieval
   function uses a case-insensitive substring search for the claim in the
   body. This may produce false positives (claim substring appears but doesn't
   actually support the claim) or false negatives (claim expressed with
   different wording). The confirming-context check mitigates this somewhat
   but is not exhaustive.

4. **No network security**: The `fetch` function is caller-provided. If the
   fetch function makes network calls to untrusted endpoints, there are no
   built-in security guarantees beyond what the caller implements.

5. **Claim matching may miss rephrased claims**: The `verify_source_content`
   function checks if the exact claim text (case-insensitive) appears in the
   body. Claims paraphrased or reworded may not be detected, resulting in
   trust_level 0 even when the passage is semantically equivalent.

6. **No deduplication of confirming phrases**: The confirming-context check
   in `verify_source_content` looks for presence of any confirming phrase
   ("confirms", "shows", "indicates", etc.) in the context window. Multiple
   occurrences or spurious matches don't cause double-counting, but the
   presence/absence check is binary.

### Mitigation

- The strict offline default (levels 0..2 only) ensures that any system
  relying on `assess_provenance()` without a fetch function cannot accidentally
  claim independent verification.
- The `verify_source_content()` function is explicitly opt-in: callers must
  provide a fetch function, and the honest `fetch=None` default prevents
  fabrication.
- The `evidence_trust_level()` function caps unverifiable/conflicting claims
  at level 2, preventing upgrade without retrieval.
- Comprehensive test coverage (13 tests) validates the core behaviors.

## Tests executed

All 13 tests in `tests/test_provenance.py` pass when run with:
```
python3 tests/test_provenance.py
```

Output:
```
PASS: TRUST_LEVELS == (0, 1, 2, 3, 4)
PASS: assess_provenance offline levels (max=1)
PASS: trust_level 2 with validated URL (url=en.wikipedia.org/wiki/uss_o'brien_(dd-415), tl=2)
PASS: trust_level 1 with input anchor (tl=1)
PASS: trust_level 0 with no evidence (tl=0)
PASS: trust_level 1 for model claim (tl=1)
PASS: verify_source_content fetch=None
PASS: verify_source_content mocked fetch success (tl=3)
PASS: verify_source_content retrieved_at + hash (tl=4)
PASS: verify_source_content 404 failure (tl=0)
PASS: verify_source_content invalid URL format (tl=0)
PASS: evidence_trust_level combinations
PASS: unverifiable/conflicting capped at 2
```

## Interface notes for G3/G4/G5

### For G3 (Quality Gate)

- `provenance.assess_provenance()` integrates into the enrichment pipeline
  alongside `evidence.audit_evidence()` and `quality_gate.evaluate_enrichment()`.
- The `provenance` dict returned by `assess_provenance()` (with `fields`,
  `summary.level_counts`, `summary.max_level`) provides the provenance quality
  component for `quality_gate.evaluate_enrichment()`.
- `evidence_trust_level()` combines G1 `evidence_classification` with G2
  provenance to produce the final review-sheet LEVEL 0..4 score.
- Quality gate severity mapping: a provenance trust_level of 0 (no evidence)
  or 1 (model claim, not verified) contributes to `factual_confidence` score
  reductions; level 2 (URL validated) contributes modestly; levels 3/4
  (with retrieval) contribute positively but only when fetch is explicitly
  provided.

### For G4 (Pilot Integration)

- `assess_provenance()` called offline during per-slug artifact generation,
  storing results in `evidence_audit`, `provenance` keys alongside the
  `evidence_audit` from G1.
- `verify_source_content()` only invoked when the pipeline has a fetch
  function available (e.g., for dry-run mode or when source retrieval is
  configured). Default `fetch=None` ensures honest `retrieval_not_performed`
  behavior.
- Review sheet per candidate includes: evidence trust level (0–4), provenance
  assessment results, and the combined `evidence_trust_level()` output.

### For G5 (Adversarial Testing)

- Test scenarios should include:
  - Model claims without any source URL → level 1 (not verified).
  - URLs pointing to disallowed hosts → level 0 or 1 depending on evidence.
  - Fabricated URLs (not in record src or sources_consulted) → level 1 or
    errors in evidence audit.
  - Retrieval failures (404, timeouts) → honest `trust_level: 0` with
    `reason: "http_status_404"` etc.
  - Combination of unverifiable claims with trust_level 2 → capped at 2 by
    `evidence_trust_level()`.
- Adversarial prompts that try to get the model to claim "Wikipedia confirms
  X" without actual retrieval should be detected as level 1, not level 2 or
  higher.