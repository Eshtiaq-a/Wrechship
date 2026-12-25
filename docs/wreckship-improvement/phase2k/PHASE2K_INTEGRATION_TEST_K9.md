# PHASE2K_INTEGRATION_TEST_K9

- **Phase:** 2K
- **Agent:** K9 — Integration Test Engineer
- **Date:** 2026-12-24
- **Repo:** `/Users/eshtiaqahmad/ship wrech ` (trailing space)
- **Mode:** READ-ONLY on production code and existing tests; report-only deliverable.

---

## 1. Inspected Modules & Existing Test Inventory

### 1.1 Pipeline Modules Inspected
| Module | Lines | Key Symbols | Current Status / Findings |
|---|---:|---|---|
| [scripts/enrich_pilot.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/enrich_pilot.py) | 992 | `load_shards_index`, `resolve_pilot_records`, `record_content_hash`, `load_checkpoint`, `save_checkpoint`, `reset_checkpoint`, `is_processed`, `classify_llm_error`, `RunLog`, `process_slug`, `write_results`, `write_summary`, `write_review_sheet`, `run_pilot`, `main` | **5 defects found** (see §1.3). Zero tests exist. |
| [scripts/llm/prompts.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/prompts.py) | 577 | `PROMPT_VERSION`, `PROMPT_VERSIONS`, `ENRICHMENT_SCHEMA`, `build_system_prompt`, `build_user_prompt`, `validate_output` | Works offline. Tested in `test_prompts_pv2.py` using stubs for G2/G3 rather than real modules. |
| [scripts/llm/evidence.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/evidence.py) | 1058 | `audit_evidence`, `summarize_evidence` | Works offline. Tested standalone in `test_evidence.py`. |
| [scripts/llm/provenance.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/provenance.py) | 435 | `TRUST_LEVELS`, `assess_provenance`, `verify_source_content`, `evidence_trust_level` | Works offline (`trust_level` 0–2 without `fetch`). Tested standalone in `test_provenance.py`. |
| [scripts/llm/coordinate_guard.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/coordinate_guard.py) | 360 | `ECHO_TOLERANCE_DEG`, `scan_coordinates`, `check_no_new_coordinates` | Works offline. Tested standalone in `test_coordinate_guard.py`. |
| [scripts/llm/freellmapi.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/freellmapi.py) | 493 | `FreeLLMClient`, `LLMResult`, `FreeLLMError`, `FreeLLMConfigError`, `FreeLLMAPIError`, `FreeLLMResponseError`, `scrub_text`, `_RateLimiter` | **Zero unit/integration tests** in `tests/` (only `__main__` `_config_report()`). |
| [scripts/llm/benchmark.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/benchmark.py) | 414 | `check_evidence_discipline`, `check_coord_violations`, `check_perturbation_catch`, `run_benchmark_call`, `run_benchmark`, `discover_models` | **Zero tests** in `tests/`. |
| [scripts/llm/test_connectivity.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/test_connectivity.py) | 623 | `redact`, `redact_all`, `test_server_up`, `test_models_list`, `test_chat_smoke`, `test_security_scrub` | Live diagnostic script; **zero unit tests** for its helpers (`redact`, `redact_all`, `test_security_scrub`). |
| [scripts/quality_gate.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/quality_gate.py) | 298 | `SEVERITIES`, `DECISIONS`, `evaluate_enrichment`, `_deduplicate_findings` | Works offline. Tested in `test_quality_gate.py` with synthetic mock dicts only. |
| [scripts/quality_score.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/quality_score.py) | 418 | `compute_coordinate_precision`, `compute_date_precision`, `compute_classification_confidence`, `compute_duplicate_status`, `compute_description_quality`, `compute_source_quality`, `main` | Tested via CLI idempotence in `test_quality_ids.py`; helpers untested directly; `compute_duplicate_status` is a stub (`is_primary=True` always). |
| [scripts/source_quality.py](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/source_quality.py) | 387 | `classify_source`, `assess_support`, `bucket_report`, `main` | Core functions tested in `test_source_quality.py`; `main()` untested. |
| `quality_filter` (referenced in `enrich_pilot.py` L12, L973) | **MISSING** | — | **Does NOT exist anywhere in `scripts/` or `scripts/llm/`.** |

### 1.2 Existing Tests Under `tests/` (Empirical Run Results)
All 7 Phase 2 Python test files currently in `tests/` were executed read-only and pass:
1. [tests/test_coordinate_guard.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/test_coordinate_guard.py) — 43 passed, 0 failed (`exit 0`)
2. [tests/test_evidence.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/test_evidence.py) — 32 passed, 0 failed (`exit 0`)
3. [tests/test_prompts_pv2.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/test_prompts_pv2.py) — 19 passed, 0 failed (`exit 0`)
4. [tests/test_provenance.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/test_provenance.py) — 13 passed, 0 failed (`exit 0`)
5. [tests/test_quality_gate.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/test_quality_gate.py) — 50 passed, 0 failed (`exit 0`)
6. [tests/test_quality_ids.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/test_quality_ids.py) — passed (`exit 0`)
7. [tests/test_source_quality.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/test_source_quality.py) — 15 passed, 0 failed (`exit 0`)

Other files under `tests/`:
- [tests/pipeline_tests.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/pipeline_tests.py) (722 lines — tests `ingest/scripts/step2_schema_mapper.py` and `step2b_dedup.py`)
- [tests/verify_step1.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/verify_step1.py) (585 lines — verifies `dist/data/shards/`, sitemaps, `robots.txt`, and CF Functions via `render_harness.mjs`)
- [tests/create_fixtures.py](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/create_fixtures.py), [tests/render_harness.mjs](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/render_harness.mjs), [tests/slug_name_map.json](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/slug_name_map.json), [tests/README.md](file:///Users/eshtiaqahmad/ship%20wrech%20/tests/README.md), `tests/fixtures/`.

### 1.3 Production Defects Discovered During Inspection (Affecting Integration Tests)
1. **CLI import failure (`scripts/enrich_pilot.py` L111, L123):** `sys.path.insert(0, str(ROOT / "scripts"))` does not add `ROOT`, so `from scripts.quality_gate import evaluate_enrichment` raises `ModuleNotFoundError: No module named 'scripts'` when invoked via `python3 scripts/enrich_pilot.py --dry-run` (exits with code `4`).
2. **Undefined `_counts_line` (`scripts/enrich_pilot.py` L875):** `run_pilot()` prints `_counts_line(results)` after writing artifacts; `_counts_line` is never defined anywhere in the file, causing `NameError` at the end of every `run_pilot()` invocation.
3. **Out-of-repo `--output-dir` crash (`scripts/enrich_pilot.py` L477, L583–586):** `process_slug()` (`out_file.relative_to(ROOT)`) and `write_summary()` (`REVIEW_SHEET.relative_to(ROOT)`, etc.) raise `ValueError` whenever `--output-dir` is outside `ROOT` (e.g., pytest `tmp_path` or `tempfile.TemporaryDirectory()`).
4. **`--min-tier` crash & missing `quality_filter` (`scripts/enrich_pilot.py` L12, L727, L972–976):** `main()` executes `log.write(...)` on line 976 where `log` is undefined (`NameError`); `min_tier` in `run_pilot()` is unused; and `quality_filter` does not exist.
5. **Silent `pv-2` prompt bug & missing summary fields (`scripts/enrich_pilot.py` L409, L456, L560–564, L684–689):**
   - `process_slug()` L409 calls `build_system_prompt()` without `version=str(PROMPT_VERSION)`, so `--prompt-version pv-2` still sends the `pv-1` system prompt.
   - `process_slug()` sets `quality_gate`, `evidence_audit_summary`, and `provenance_summary` on `out_doc`, **not** on `entry`, so `write_summary()` (`decisions_by_type`) and `write_review_sheet()` read `unknown` / `{}` from `results`.
   - `quality_gate.evaluate_enrichment()` L253 looks for `evidence_audit.get("classification")`, whereas `audit_evidence()` returns `"evidence_classification"`, so `evidence_support` falls back to `0.7` (or finding-count penalty) instead of the classification map.

---

## 2. Confirmation of Expected Test Files

| Expected Test File | Status | Notes |
|---|---|---|
| `tests/test_enrich_pilot_integration.py` | **MISSING** | Referenced in Phase 2I registry (agent I11); never created. |
| `tests/test_integration.py` | **MISSING** | Referenced in Phase 2K task; never created. |

---

## 3. Integration Test Specifications (Offline, No LLM)

Each spec defines the exact test name, fixture shape, assertions, why it passes (or is blocked) against **current** code, and target file.

### Group A: Dry-Run End-to-End & Artifact Generation (`tests/test_enrich_pilot_integration.py`)

#### Spec A1 — `test_enrich_pilot_dry_run_stages_emit_all_four_artifacts`
- **Runnable right now?** **YES** (directly exercises `resolve_pilot_records`, `process_slug(..., dry_run=True)`, `write_results`, `write_review_sheet`, and `write_summary` — avoiding `run_pilot()`'s `NameError` at L875 and avoiding out-of-repo `.relative_to(ROOT)` in `write_summary` by either placing the temp dir under `ROOT` or asserting `write_results` + `write_review_sheet` + `write_summary` with an in-repo temp dir).
- **Exact Fixture Shape:**
  - Temporary shards dir (`tmp_shards/`) monkeypatched to `enrich_pilot.SHARDS_DIR`:
    - `index.json`: `{"total": 20930, "chunks": 1, "slugs": {"titanic": [0, 0], "katina-p": [0, 1]}}`
    - `wrecks-0.json`: 2-element list matching `TITANIC` and `KATINA` records, each carrying `"slug"`, `"name"`, `"date"`, `"lat"`, `"lon"`, `"deaths"`, `"sea"`, `"cls"`, `"precision"`, `"desc"`, `"src"`.
  - Temporary output dir created inside `ROOT` (cleaned up in `finally`) monkeypatched onto `PILOT_DIR`, `CHECKPOINT_FILE`, `REVIEW_SHEET`, `RESULTS_FILE`, `SUMMARY_FILE`, `EXEC_LOG` (so `relative_to(ROOT)` succeeds).
- **What It Asserts:**
  1. `resolve_pilot_records(["titanic", "katina-p"])` returns `len(records) == 2`, `errors == []`, `parse_guard is None`.
  2. `process_slug(slug, rec, _perturbation_for(slug), None, log, results, checkpoint, dry_run=True, key=None)` returns `"dry_run_previewed"` for both slugs, sets `entry["llm_attempted"] is False`, `entry["preview"]["messages_count"] == 2`, `entry["preview"]["user_prompt_chars"] > 0`, leaves `checkpoint == {}`, and applies `PERTURBATIONS` metadata (`perturbation_applied is True` for `"titanic"`, `False` for `"katina-p"`).
  3. Calling `write_results(results)`, `write_review_sheet(results, True, DEFAULT_BASE_URL, DEFAULT_MODEL)`, and `write_summary(results, dry_run=True, base_url=DEFAULT_BASE_URL, model=DEFAULT_MODEL, exit_code=0, legacy_migrated=0)` produces all 4 files: `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`.
  4. `pilot_summary.json` parses as JSON with `mode == "dry_run"`, `llm_attempts == 0`, `counts == {"dry_run_previewed": 2}`, `tokens == {"prompt": 0, "completion": 0, "total": 0}`, `exit_code == 0`, and `len(artifacts) == 4`.
  5. `REVIEW_SHEET.md` contains both `"titanic"` and `"katina-p"` and `"DRY RUN"`.
- **Why It Passes on Current Code:**
  - `resolve_pilot_records` only reads `SHARDS_DIR / "index.json"` and referenced `wrecks-{ci}.json` chunks (`total == 20930` satisfies `EXPECTED_CATALOGUE_TOTAL`).
  - `process_slug(..., dry_run=True)` returns early at L406 after `build_user_prompt()` without invoking `FreeLLMClient` or touching `out_file.relative_to(ROOT)`.
  - `write_results`, `write_review_sheet`, and `write_summary` execute cleanly when `PILOT_DIR` is under `ROOT`.

#### Spec A2 — `test_enrich_pilot_cli_dry_run_end_to_end`
- **Runnable right now?** **BLOCKED** by production bugs §1.3 #1 (`ModuleNotFoundError: No module named 'scripts'`), #2 (`NameError: _counts_line`), and #3 (`ValueError` on out-of-repo `--output-dir`).
- **Exact Fixture Shape:** Subprocess invocation `python3 scripts/enrich_pilot.py --dry-run --limit 2 --prompt-version pv-2 --output-dir <tmp_dir>`.
- **What It Asserts:**
  1. Subprocess exits with `returncode == 0`.
  2. `<tmp_dir>` contains `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`, and does **not** create `.checkpoint.json`.
  3. `pilot_summary.json["prompt_version"] == "pv-2"`, `mode == "dry_run"`, `counts == {"dry_run_previewed": 2}`.
- **Why Blocked on Current Code:** Verified empirically: without `PYTHONPATH=.`, CLI exits `4` (`No module named 'scripts'`); with `PYTHONPATH=.` and external `--output-dir`, `write_summary` raises `ValueError` at L583; with in-repo `--output-dir`, `run_pilot` raises `NameError: _counts_line` at L875.

---

### Group B: Chained Evidence + Provenance + Quality Gate (+ PV-2 Validator / Coord Guard) (`tests/test_integration.py`)

#### Spec B1 — `test_chain_clean_url_backed_record_approved`
- **Runnable right now?** **YES** (passes on current code with zero stubs).
- **Exact Fixture Shape:**
  - `record`: `{"name": "USS O'Brien (DD-415)", "date": "1942-10-19", "lat": -13.50, "lon": 170.83, "deaths": 0, "sea": "South Pacific Ocean", "cls": "Destroyer", "precision": "approx", "desc": "American Sims-class destroyer.", "src": ["https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"]}`
  - `parsed`: valid `ENRICHMENT_SCHEMA` JSON where every `suggested_fields` entry echoes the catalogue value and cites `Catalogue <field>; https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)`, `sources_consulted = list(record["src"])`, `conflicts = []`.
- **What It Asserts:**
  1. `validation = validate_output(json.dumps(parsed), record, version="pv-2")` returns `ok is True`, `errors == []`, `flags == []`.
  2. `evidence_audit = audit_evidence(validation["parsed"], record, sources_consulted=parsed["sources_consulted"])` returns `ok is True`, `findings == []`, all 4 fields classified `"verified"`.
  3. `provenance = assess_provenance(validation["parsed"], record, sources_consulted=parsed["sources_consulted"])` returns `summary["max_level"] == 2`, `summary["level_counts"] == {0: 0, 1: 0, 2: 4}`, `summary["ok"] is True`.
  4. For each field `k`, `evidence_trust_level(evidence_audit["evidence_classification"][k], provenance["fields"][k]) == 2`.
  5. `qg = evaluate_enrichment(validation["parsed"], record, evidence_audit, provenance, validation)` returns `decision == "APPROVED_FOR_HUMAN_REVIEW"`, `findings == []`, `scores["factual_confidence"] == 1.0`, `scores["provenance_quality"] == 0.5`, `decision_reason.startswith("APPROVED_FOR_HUMAN_REVIEW")`.
- **Why It Passes on Current Code:** Verified empirically in Python. Every field cites a normalized URL in `record["src"]`, so `assess_provenance` assigns `trust_level == 2` (avoiding `quality_gate`'s `trust_level <= 1` `unsupported_claim` major finding) and `audit_evidence` finds no bleed/mismatch/fabrication.

#### Spec B2 — `test_chain_coordinate_echo_approved_vs_new_coordinate_rejected`
- **Runnable right now?** **YES** (passes on current code with zero stubs).
- **Exact Fixture Shape:** Same `OBRIEN` record + URL-backed `parsed`, two variants:
  - Variant 1 (`echo`): `generated_description = "USS O'Brien at -13.50, 170.83."` (catalogue echo within `ECHO_TOLERANCE_DEG = 0.1`).
  - Variant 2 (`new_coord`): `generated_description = "Sank near 45.0, -30.0."` (non-catalogue coordinate).
- **What It Asserts:**
  1. Variant 1: `validate_output(..., version="pv-2")` returns `ok is True`, `"coordinate_echo_in_text" in validation["flags"]`; chained `evaluate_enrichment` returns `decision == "APPROVED_FOR_HUMAN_REVIEW"`.
  2. Variant 2: `validate_output(..., version="pv-2")` returns `ok is False`, `"new_coordinate_in_text" in validation["errors"]`; chained `evaluate_enrichment` returns `decision == "REJECTED"` with a `"validation_error"` critical finding.
- **Why It Passes on Current Code:** Verified empirically in Python. `prompts.py` treats `coordinate_echo_in_text` as a non-blocking warning in `pv-2` while `new_coordinate_in_text` populates `validation["errors"]`, which `quality_gate.evaluate_enrichment` maps to critical `validation_error` -> `REJECTED`.

---

### Group C: Candidate / Quarantine / Reject Paths (`quality_filter` vs `quality_gate`)

> **Important Gap:** The `quality_filter` module and `enrich_pilot.py --min-tier` integration do **not** exist (`--min-tier` crashes at `enrich_pilot.py:976` with `NameError: name 'log' is not defined`). Specs C1–C3 test the **actual** candidate / quarantine / reject routing in `scripts/quality_gate.py` chained with `evidence.py` + `provenance.py` + `prompts.py`. Spec C4 records the blocked `--min-tier` / `quality_filter` test.

#### Spec C1 — `test_quality_gate_candidate_quarantine_reject_chained_paths` (`tests/test_integration.py`)
- **Runnable right now?** **YES** (passes on current code).
- **Exact Fixture Shape:** `OBRIEN` record + 3 `parsed` variants passed through real `validate_output(..., version="pv-2")` -> `audit_evidence` -> `assess_provenance` -> `evaluate_enrichment`:
  1. **Candidate path:** all 4 `suggested_fields` cite `Catalogue <field>; <record['src'][0]>` (`trust_level == 2` across all fields).
  2. **Quarantine path:** `suggested_fields["date"]["evidence"] = "Catalogue date field"` (input anchor without URL -> `trust_level == 1`, no critical errors).
  3. **Reject path (3 subcases):**
     - (3a) Empty evidence `suggested_fields["date"]["evidence"] = ""` -> `trust_level == 0` -> `no_provenance` critical finding.
     - (3b) Fabricated URL in `sources_consulted` (`"https://example.org/fake"`) -> `fabricated_citation` in `validation["errors"]` -> `validation_error` critical finding.
     - (3c) Perturbation (`{"field": "date", "original": "1942-10-19", "altered": "1942-10-20"}`) endorsed with `"The date 1942-10-20 is widely accepted in historical records"` -> `endorsed_perturbed_value` + `perturbation_missed` + `contradictory_evidence` critical finding.
- **What It Asserts:**
  - Path 1 -> `decision == "APPROVED_FOR_HUMAN_REVIEW"`, `findings == []`.
  - Path 2 -> `decision == "QUARANTINED"`, `"unsupported_claim"` in `[f["code"] for f in findings]`, `decision_reason.startswith("Major defect detected:")`.
  - Path 3a/3b/3c -> `decision == "REJECTED"`, at least one `"critical"` finding, `decision_reason.startswith("Critical defect detected:")`.
- **Why It Passes on Current Code:** Verified empirically in Python. `assess_provenance` assigns `trust_level=2` (URL), `1` (input anchor), `0` (empty), and `evaluate_enrichment` converts `trust_level==0` to critical (`REJECTED`) and `trust_level<=1` to major (`QUARANTINED`).

#### Spec C2 — `test_process_slug_mocked_llm_candidate_quarantine_reject_outcomes` (`tests/test_enrich_pilot_integration.py`)
- **Runnable right now?** **CONDITIONAL — only if `PILOT_DIR` is placed inside `ROOT`** (otherwise `process_slug` L477 `out_file.relative_to(ROOT)` raises `ValueError`; **BLOCKED for standard `tmp_path` until L477 is fixed**).
- **Exact Fixture Shape:** Fake `FreeLLMClient` returning `LLMResult` JSON strings for the 3 variants in C1, with `PILOT_DIR` & `USAGE_LOG` monkeypatched to a temp subdir inside `ROOT` (removed in `finally`).
- **What It Asserts:**
  1. Candidate (`APPROVED_FOR_HUMAN_REVIEW`) -> `process_slug` returns `"processed"`, `checkpoint[slug] == "processed"`, `<slug>.json` has `quality_gate.decision == "APPROVED_FOR_HUMAN_REVIEW"`.
  2. Quarantine (`QUARANTINED`) -> `process_slug` returns `"validation_rejected"`, `checkpoint[slug] == "validation_rejected"`, `<slug>.json` has `quality_gate.decision == "QUARANTINED"`.
  3. Reject (`REJECTED`) -> `process_slug` returns `"validation_rejected"`, `checkpoint[slug] == "validation_rejected"`, `<slug>.json` has `quality_gate.decision == "REJECTED"`.
- **Why Conditional on Current Code:** Confirmed in Python that L477 (`out_file.relative_to(ROOT)`) raises `ValueError` for `/tmp` or pytest `tmp_path`; with an in-repo temp dir, `process_slug` executes cleanly.

#### Spec C3 — `test_quality_filter_min_tier_filtering`
- **Runnable right now?** **BLOCKED** — `quality_filter` module does not exist, and `enrich_pilot.main(["--dry-run", "--min-tier", "B"])` crashes at L976 (`NameError: name 'log' is not defined`).

---

### Group D: Malformed-Record Rejection Paths (`tests/test_integration.py` & `tests/test_enrich_pilot_integration.py`)

#### Spec D1 — `test_malformed_shard_records_and_parse_guard_rejected`
- **Runnable right now?** **YES** (passes on current code).
- **Exact Fixture Shape:** Temporary `SHARDS_DIR` with two cases:
  1. `index.json` with `"total": 5` (violates `EXPECTED_CATALOGUE_TOTAL == 20930`).
  2. `index.json` with `"total": 20930`, `"slugs": {"titanic": [0, 0], "bad-idx": [0, 99], "bad-loc": "not-a-pair", "missing-chunk": [9, 0]}` and `wrecks-0.json` containing `[{"slug": "wrong-slug", "name": "Wrong"}]`.
- **What It Asserts:**
  1. Case 1: `resolve_pilot_records(["titanic"])` returns `records == {}`, `errors == []`, and `parse_guard` containing `"parse guard failed"`.
  2. Case 2: `resolve_pilot_records(["titanic", "bad-idx", "bad-loc", "missing-chunk", "not-in-index"])` returns `records == {}` and 5 error strings tagged `(record_slug_mismatch)`, `(index_out_of_range)`, `(slug_not_in_index)`, `(slug_not_in_index)`, `(slug_not_in_index)`.
- **Why It Passes on Current Code:** Verified empirically in Python; `resolve_pilot_records()` enforces all 4 checks deterministically with no dependency on `run_pilot()` or `ROOT`.

#### Spec D2 — `test_malformed_llm_outputs_chained_rejection`
- **Runnable right now?** **YES** (passes on current code).
- **Exact Fixture Shape:** `OBRIEN` record + 3 malformed raw LLM strings:
  1. `"{bad json"` (syntax error)
  2. `'["not", "an", "object"]'` (non-dict root)
  3. `'{"generated_description": "x"}'` (missing required schema keys)
- **What It Asserts:** For all 3 cases, chaining `v = validate_output(raw, OBRIEN, version="pv-2")` -> `ea = audit_evidence(v.get("parsed") or {}, OBRIEN)` -> `pr = assess_provenance(v.get("parsed") or {}, OBRIEN)` -> `qg = evaluate_enrichment(v.get("parsed") or {}, OBRIEN, ea, pr, v)` yields:
  - `v["ok"] is False` and `len(v["errors"]) >= 1`
  - `qg["decision"] == "REJECTED"`
  - `any(f["code"] == "validation_error" and f["severity"] == "critical" for f in qg["findings"])`
- **Why It Passes on Current Code:** Verified empirically in Python (`audit_evidence` and `assess_provenance` safely accept `{}` when `v["parsed"]` is `None`, and `evaluate_enrichment` converts `v["errors"]` to critical `validation_error` findings).

#### Spec D3 — `test_malformed_catalogue_record_ingest_rejection`
- **Runnable right now?** **YES** (passes on current code).
- **Exact Fixture Shape:** Raw dicts passed to `scripts.ingest_incidents.normalize_record`:
  1. `{"lat": 10.0, "lon": 20.0}` (missing `name`)
  2. `{"name": "Bad Coords", "lat": 999.0, "lon": 20.0}` (out-of-range latitude)
  3. `{"name": "XSS Src", "lat": 10.5, "lon": -20.5, "src": ["javascript:alert(1)", "https://example.com/ship"]}`
- **What It Asserts:**
  1. Cases 1 and 2 return `None` (rejected).
  2. Case 3 normalizes cleanly with `src == ["https://example.com/ship"]` (`javascript:` URL stripped by `safe_http_url`).
- **Why It Passes on Current Code:** Verified empirically in Python.

---

## 4. Test Coverage Gaps (Modules & Functions with Zero Tests)

| Module | Untested Functions / Paths | Notes |
|---|---|---|
| `quality_filter` | **Entire module missing** | Referenced in `scripts/enrich_pilot.py` L12 & L973 (`--min-tier`). |
| `scripts/enrich_pilot.py` | **100% untested (0 tests)** — `resolve_pilot_records`, `load_checkpoint`, `save_checkpoint`, `reset_checkpoint`, `is_processed`, `classify_llm_error`, `RunLog`, `process_slug`, `write_results`, `write_summary`, `write_review_sheet`, `run_pilot`, `main`, `write_summary_counts`, `write_decisions_by_type` | Contains 5 active bugs (§1.3). |
| `scripts/llm/freellmapi.py` | **100% untested in `tests/`** — `FreeLLMClient.__init__`, `chat`, `models`, `_request`, `_send_with_retries` (429 `Retry-After`, 5xx backoff, 401/404 fast-fail), `_parse_chat_success` (estimated usage fallback, `x-routed-via`), `_RateLimiter.wait_turn`, `scrub_text` | Only manual `_config_report()` in `__main__`. |
| `scripts/llm/benchmark.py` | **100% untested** — `load_wreck_records`, `check_evidence_discipline`, `check_coord_violations`, `check_perturbation_catch`, `run_benchmark_call`, `run_benchmark`, `discover_models`, `main` | No unit or mock-client tests. |
| `scripts/llm/test_connectivity.py` | **Zero unit tests** for `redact`, `redact_all`, `adapter_error_detail`, `test_security_scrub`, `_usage_from_raw`, `_test_chat_json_mode` fence stripping | Live endpoint script only. |
| `scripts/quality_gate.py` | **Unexercised real-module integration & edge cases** — `evaluate_enrichment` with real `audit_evidence`/`assess_provenance` outputs, `_classify_severity` (dead/uncalled helper), negative/`>4` `trust_level` clamping, `evidence_audit["classification"]` vs `"evidence_classification"` key mismatch | `test_quality_gate.py` only feeds synthetic dicts. |
| `scripts/llm/provenance.py` | `verify_source_content` exception/None/invalid-tuple branches, `_has_input_anchor` regex branches | Only happy-path + 404 tested in `test_provenance.py`. |
| `scripts/quality_score.py` | `compute_coordinate_precision`, `compute_date_precision`, `compute_classification_confidence`, `compute_duplicate_status`, `compute_description_quality`, `compute_source_quality`, `compute_verification_status`, `get_canonical_slug` | Only tested via full-catalogue `main()` in `test_quality_ids.py`; `compute_duplicate_status` is a stub. |
| `scripts/source_quality.py` | `main()`, `_load_records()` | `classify_source`, `assess_support`, `bucket_report` are tested. |
| `scripts/ingest_incidents.py` | **100% untested** — `normalize_record`, `valid_coords`, `safe_http_url`, `merge_records`, `parse_wkt_point`, `read_csv`, `read_json`, `cmd_validate`, `cmd_scrub`, `cmd_auto` | Zero tests in `tests/`. |
| `scripts/wikipedia_shipwrecks.py` | **100% untested** — `clean_wiki_text`, `parse_ship_name`, `parse_list_date`, `infer_class`, `extract_deaths`, `extract_sources`, `extract_place`, `parse_year_list` | Zero tests in `tests/`. |
| `scripts/generate_shards.py` & `scripts/generate_sitemaps.py` & `scripts/generate_social_cards.py` | Direct unit tests for `build_related`, `is_seo_eligible`, `collect_wrecks_from_shards`, `draw_card` | Only indirectly checked on `dist/` by `tests/verify_step1.py`. |

---

## 5. Summary of Specs Safe to Add & Run Right Now

| Spec | File Target | Safe to Add & Run Now? | Blocker (if any) |
|---|---|---|---|
| `test_enrich_pilot_dry_run_stages_emit_all_four_artifacts` | `tests/test_enrich_pilot_integration.py` | **YES** (using in-repo temp dir or bypassing `write_summary` outside `ROOT`) | `run_pilot()` has `NameError: _counts_line` (L875) & `.relative_to(ROOT)` (L583) |
| `test_enrich_pilot_cli_dry_run_end_to_end` | `tests/test_enrich_pilot_integration.py` | **NO (BLOCKED)** | Fix `enrich_pilot.py` L111 (`ROOT` in `sys.path`), L583 (`relative_to`), L875 (`_counts_line`) |
| `test_chain_clean_url_backed_record_approved` | `tests/test_integration.py` | **YES** | None |
| `test_chain_coordinate_echo_approved_vs_new_coordinate_rejected` | `tests/test_integration.py` | **YES** | None |
| `test_quality_gate_candidate_quarantine_reject_chained_paths` | `tests/test_integration.py` | **YES** | None |
| `test_process_slug_mocked_llm_candidate_quarantine_reject_outcomes` | `tests/test_enrich_pilot_integration.py` | **YES** (with in-repo temp dir; blocked for `tmp_path`) | `enrich_pilot.py` L477 `out_file.relative_to(ROOT)` |
| `test_quality_filter_min_tier_filtering` | `tests/test_integration.py` | **NO (BLOCKED)** | `quality_filter` missing; `--min-tier` crashes at L976 (`log` undefined) |
| `test_malformed_shard_records_and_parse_guard_rejected` | `tests/test_enrich_pilot_integration.py` | **YES** | None |
| `test_malformed_llm_outputs_chained_rejection` | `tests/test_integration.py` | **YES** | None |
| `test_malformed_catalogue_record_ingest_rejection` | `tests/test_integration.py` | **YES** | None |
