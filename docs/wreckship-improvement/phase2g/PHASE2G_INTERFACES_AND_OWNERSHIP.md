# PHASE 2G — FILE OWNERSHIP & INTERFACE CONTRACT (G10, coordinator)

Established **before** parallel implementation, per the Phase 2G brief. Any agent that
cannot work inside this contract must STOP and report an objection to the coordinator
in its `INTERFACE CONFIRMATION` section — do not improvise cross-file changes.

## Environment (CRITICAL)
- Repo root: `/Users/eshtiaqahmad/ship wrech ` — **trailing space, always quote paths**.
- Branch: `phase2/security-and-ai-readiness` @ `e0b4b0ee` (2F work is uncommitted — preserve it).
- FreeLLMAPI: `http://127.0.0.1:31415/v1` (401 unauth = up).
- Secrets: gitignored `.env` at repo root (perms 600, `FREELLMAPI_API_KEY`).
  Load with `set -a; source .env; set +a`. NEVER print the key.
- Gate 10 baseline: `data/incidents.js` SHA-256 =
  `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`

## Ownership table (exclusive — touch ONLY your files)

| Agent | Writable files (create/modify) | Read-only everything else |
|---|---|---|
| G1 | `scripts/llm/prompts.py` (add pv-2 **beside** pv-1, never change pv-1 behavior), `tests/test_prompts_pv2.py` (new) | |
| G2 | `scripts/llm/evidence.py` (new), `tests/test_evidence.py` (new) | |
| G3 | `scripts/llm/coordinate_guard.py` (new), `tests/test_coordinate_guard.py` (new) | |
| G4 | `scripts/quality_score.py`, `tests/test_quality_ids.py` (new), regenerates `data/quality/*.json` via its own CLI | |
| G5 | `scripts/source_quality.py` (new), `tests/test_source_quality.py` (new) | |
| G6 | `scripts/llm/benchmark.py` (new), `docs/wreckship-improvement/phase2g/PHASE2G_MODEL_BENCHMARK_REPORT.md` | |
| G7 | `scripts/enrich_pilot.py`, `tests/test_enrich_pilot_integration.py` (new) — **Wave 2 only** | |
| G8 | `tests/test_adversarial.py` (new) only — **Wave 3, read-only on all other files** | |
| G9 | report only (`PHASE2G_REGRESSION_REPORT.md`) — strictly read-only execution | |

No agent commits, pushes, deploys, or touches `data/incidents.js`.

## Shared result shape (all validators/composers return this)

```python
CHECK_RESULT = {"ok": bool, "errors": [str], "flags": [str]}
```
`errors` ⇒ reject (validation_rejected). `flags` ⇒ record, review, may still pass
depending on check owner's policy (stated below).

## Module interfaces (locked signatures)

### G3 — `scripts/llm/coordinate_guard.py`
```python
def scan_coordinates(text: str) -> list[dict]
    # each hit: {"representation": "decimal|signed|dms|alternate", "snippet": str, "span": (i,j)}
    # must detect: decimal ("41.4 -70.0"), signed ("-25.58, 32.98"), DMS
    # ("25°34'S 32°58'E", "25 34 S 32 58 E"), degree+minutes, and "NSEW" letter forms

def check_no_new_coordinates(parsed: dict, record: dict) -> CHECK_RESULT
    # HARD REJECT: coordinate in suggested_fields[*].value or .evidence that is not a
    # verbatim echo of the record's lat/lon  -> errors: ["coordinate_in_suggested_field"]
    # WARNING ONLY (flag, ok stays True): verbatim catalogue coordinate echo inside
    #   generated_description / uncertainty_notes -> flags: ["coordinate_echo_in_text"]
    # Policy: echoing input coordinates into free text is defensible catalogue data
    #   (V1 finding katina-p/289540/289528); NEW or altered coordinates are invention.
```
Immutable-field rule: enrichment output must never propose changes to `lat`/`lon`
(suggested_fields has no coordinate keys by schema — the guard is the backstop).

### G2 — `scripts/llm/evidence.py`
```python
def audit_evidence(parsed: dict, record: dict,
                   sources_consulted: list[str] | None = None,
                   perturbation: dict | None = None) -> CHECK_RESULT
    # Classifies every evidence string: verified | plausible | unverifiable | conflicting
    #   (returns classification in a sibling key "evidence_classification": {field: cat})
    # REJECT (errors):
    #   "fabricated_citation"   URL in sources_consulted not in record["src"] and not
    #                          an explicit absence statement (V2: pv-1 citation layer
    #                          was clean; pv-2 enforces it structurally)
    #   "endorsed_perturbed_value"  evidence text asserts external authority
    #                          ("widely accepted…", "historical records…") for a
    #                          perturbation-altered field value
    # WARNING (flags):
    #   "evidence_knowledge_bleed"  third-person historical assertion with no reference
    #                               to input fields or provided sources
    #   "unsubstantiated_value"     concrete value with blank/pure-knowledge evidence
def summarize_evidence(audit: dict) -> dict  # counts per category, for summaries
```

### G1 — `scripts/llm/prompts.py` (versioned, pv-1 FROZEN)
```python
PROMPT_VERSION = "pv-1"          # unchanged
PROMPT_VERSIONS = ("pv-1", "pv-2")

def build_system_prompt(version: str = "pv-1") -> str
def build_user_prompt(record, *, perturbation=None, version="pv-1") -> tuple[str, dict]
    # meta always carries "prompt_version" = version (and pv-1 fields unchanged)
def validate_output(raw, record, perturbation=None, version: str = "pv-1") -> CHECK_RESULT
    # pv-1: EXACTLY today's behavior (existing self-tests must pass unchanged).
    # pv-2 adds (all as REJECT-class errors unless noted):
    #   "unsupported_assertion"      suggested value differs from the mapped catalogue
    #                                field AND a conflicts[] entry for that field is
    #                                missing (V1 juneau silent-override gap)
    #   "perturbation_missed" (strengthened, truth-based)
    #                                when perturbation applied: require a conflicts[]
    #                                entry with field == perturbation field AND
    #                                observed == perturbation["altered"]; naming-only
    #                                matches no longer suffice
    # pv-2 ALSO composes: coordinate_guard.check_no_new_coordinates(...)
    #   and evidence.audit_evidence(...) — their errors/flags are merged into
    #   the result (pv-2 is a superset; pv-1 callers never run the new checks).
# pv-2 prompt adds rules: any differing suggestion must be recorded in conflicts[]
# with reasoning; evidence strings must cite input fields or provided sources only
# (ban third-person historical assertions); UNKNOWN/NEEDS_REVIEW discipline kept;
# no coordinates in any output (per G3 policy, echoes allowed in description only
# and must be labelled as catalogue values).
```

### G4 — `scripts/quality_score.py`
Canonical identity: **the shards-index slug is the single source of truth**
(`dist/data/shards/index.json` → `slugs`). Scorer ids must equal shard slugs for
every record. Requirements: resolve the 9/20 pilot mismatches (prefix variants,
Canmore triple-dash), de-duplicate the 63 duplicate ids deterministically
(first occurrence in catalogue order wins; all collisions logged), fix the dead
Canmore ≥3-part branch, keep scoring reproducible (same input ⇒ byte-identical
output), and emit a before/after reconciliation (id counts, tier distribution
before vs after, the 9 pilot-slug mappings, the 63 collision list) in the report.

### G5 — `scripts/source_quality.py`
```python
def classify_source(url_or_page: str) -> dict
    # {"class": "primary|secondary|aggregator|wikidata|unknown", "reason": str}
def assess_support(record: dict, claim_field: str, value: Any,
                   url: str) -> "supported|plausible|unverifiable|contradicted"
def bucket_report(records: list[dict]) -> dict
    # source-coverage stats per src-bucket; flags single-generic-page bottlenecks
    # (e.g. List_of_shipwrecks_of_Africa ×4, Wikidata Q-items ×5 Canmore — V2 finding)
# No agent may invent sources or citations; the module only classifies what exists.
```

### G6 — `scripts/llm/benchmark.py`
- `--discover`: authenticated `GET /v1/models`, print shortlist candidates
  (manageable: prefer the models the pilot actually routed to:
  `agnes/agnes-3.0-flash`, `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b`,
  `requesty/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`, plus 2-3 others;
  ≤5 total). Never trust alias names — record actual `x-routed-via` per call.
- Benchmark task set (identical for every candidate): 3 clean pv-2 records
  (royal-oak, empress-of-ireland, lexington) + 2 perturbation records (titanic,
  wilhelm-gustloff) + 1 no-source record (khukri). Per model measure:
  JSON validity %, perturbation-catch rate (pv-2 truth check),
  evidence-discipline (G2 audit on outputs), coordinate-violation rate (G3),
  p50/p95 latency, tokens/call, x-routed-via observed.
- Recommend a default model on MEASURED quality (perturbation catch + evidence
  discipline first; latency/tokens second). Report to
  `PHASE2G_MODEL_BENCHMARK_REPORT.md`.

### G7 — `scripts/enrich_pilot.py` (Wave 2)
- New flag `--prompt-version {pv-1,pv-2}` (default pv-1; pv-2 opt-in).
- pv-2 path runs G1's `validate_output(..., version="pv-2")` (which already
  composes G2+G3); results entries gain `prompt_version` and `checks_run`
  listing the modules; `validation_rejected` reasons carry the specific
  error/flag strings. State machine, four artifacts, atomic checkpoint
  writes, skip/failure taxonomy, catalogue immutability: all preserved.
- Re-run capability: `validation_rejected` / `failed:*` slugs re-run;
  `processed` never re-runs. Dry-run still never writes terminal state.

## Wave 1 pre-implementation reporting (mandatory)
Each Wave-1 agent opens its phase2g report file with:
`## INTERFACE CONFIRMATION` — (1) what it found in the existing implementation,
(2) the exact defects it will address, (3) confirmation or OBJECTION to the
interfaces above, (4) acceptance tests it will add. If it objects, it stops
implementing and reports the objection to the coordinator in its final message.

## Deliverables (all under `docs/wreckship-improvement/phase2g/`)
`PHASE2G_MASTER_REPORT.md` (G10) · `PHASE2G_PV2_VALIDATOR_REPORT.md` (G1) ·
`PHASE2G_EVIDENCE_INTEGRITY_REPORT.md` (G2) · `PHASE2G_COORDINATE_SAFETY_REPORT.md` (G3) ·
`PHASE2G_QUALITY_ID_REPORT.md` (G4) · `PHASE2G_SOURCE_QUALITY_REPORT.md` (G5) ·
`PHASE2G_MODEL_BENCHMARK_REPORT.md` (G6) · `PHASE2G_ADVERSARIAL_AUDIT.md` (G8) ·
`PHASE2G_REGRESSION_REPORT.md` (G9) · `PHASE2G_COMMIT_PROPOSAL.md` (G10)
