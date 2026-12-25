# PHASE 2K — Data Integrity Audit Report (K11)

- **Role:** K11 — Data Integrity Auditor
- **Date:** 2026-12-24
- **Repo:** `/Users/eshtiaqahmad/ship wrech `
- **Mode:** Read-only audit (`data/incidents.js` untouched; only this report created)

---

## Executive Summary

| Check | Result | Verdict |
|---|---|---|
| 1. Catalogue SHA-256 (`data/incidents.js`) | `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` | **MATCH** (exact) |
| 2. Enrichment pipeline writes to `data/incidents.js` | **No** (reads only via `dist/data/shards/` or `incidents_io.mjs load`) | **PASS** |
| 3. Enrichment output schemas | Documented (`<slug>.json` 17-key on-disk PV-1 vs 20-key PV-2 in `enrich_pilot.py`; `pilot_results.json`; `pilot_summary.json`; `usage_log.jsonl`) | **DEFECTS (`K11-DI-03`)** |
| 4. Duplicate & conflict detection | `0` exact dupes; `17` raw-name dupes (`34` recs); `363` base-slug collision groups (`747` recs, `362` w/ conflicts); `13` unflagged enrichment field diffs | **DEFECTS (`K11-DI-01`, `K11-DI-02`)** |
| 5. Dry-run & side-car count consistency | `pilot` dry-run `2+1=3` consistent; `.checkpoint.json` `18+2=20`; `data/quality` `130+4429+16371+0=20930`; `data/enrichments/phase2k/{100,500,1000}` empty | **PARTIAL / BLOCKED (`K11-DI-04`)** |

---

## 1. Catalogue Integrity (`data/incidents.js`)

**Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && shasum -a 256 data/incidents.js
```

**Actual output:**
```text
a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb  data/incidents.js
```

**Expected authoritative SHA-256:** `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`

**Result:** Exact match. Record count via `node scripts/incidents_io.mjs load`: `20,930`.

---

## 2. Read-Only Confirmation (No Enrichment Writes to `data/incidents.js`)

**Commands:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && grep -rn "incidents\.js" scripts/
cd "/Users/eshtiaqahmad/ship wrech " && grep -rn "incidents_io\.mjs" scripts/
cd "/Users/eshtiaqahmad/ship wrech " && grep -rnE "open\([^)]*['\"][wa]|write_text|write_bytes|os\.replace|fs\.writeFile" scripts/enrich_pilot.py scripts/quality_gate.py scripts/quality_score.py scripts/source_quality.py scripts/llm/
```

**Actual outputs (key lines):**
- `scripts/enrich_pilot.py:610`: `lines.append("- **No auto-merge into \`data/incidents.js\`.** Each candidate ")` (prose comment in `REVIEW_SHEET.md` output only).
- `scripts/quality_score.py:46`: `["node", str(ROOT / "scripts" / "incidents_io.mjs"), "load"]` (read-only load; writes only to `data/quality/records.json` and `data/quality/index.json`).
- `scripts/enrich_pilot.py`: reads records exclusively from `dist/data/shards/index.json` and `wrecks-{ci}.json`; writes exclusively under `PILOT_DIR` (`data/enrichments/pilot/` or `--output-dir`): `.checkpoint.json`, `usage_log.jsonl`, `<slug>.json`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`, `REVIEW_SHEET.md`.
- `scripts/quality_gate.py`, `scripts/source_quality.py`, `scripts/llm/{prompts,evidence,provenance,coordinate_guard,freellmapi,test_connectivity}.py`: zero references or writes to `data/incidents.js`.
- Note: `scripts/incidents_io.mjs save` (`line 55`) and `scripts/ingest_incidents.py` (`line 105`) are legacy catalogue-ingestion tools and are **not** imported or invoked by any enrichment pipeline script.

**Result:** Confirmed **NO** writes to `data/incidents.js` in the enrichment pipeline.

---

## 3. Enrichment Output Schemas (`scripts/enrich_pilot.py` & `data/enrichments/pilot/`)

### 3a. Per-Record Enrichment Artifact (`<slug>.json`)
Inspected in `scripts/enrich_pilot.py` (`out_doc`, lines 422–475) and all 20 sample artifacts under `data/enrichments/pilot/*.json`:

| Field | Type | Present in on-disk `pilot/*.json` (20 files) | Present in `enrich_pilot.py` (PV-2) |
|---|---|---|---|
| `id` | `str` (`"wsk-{slug}"`) | 20/20 | Yes |
| `original_record_key` | `dict` (`name`, `slug`, `record_content_hash` [16-char sha256 prefix]) | 20/20 | Yes |
| `generated_description` | `str` | 20/20 | Yes |
| `suggested_fields` | `dict` (`date`, `vessel_type`, `casualties`, `location_context` -> `{value, confidence, evidence}`) | 20/20 | Yes |
| `sources_consulted` | `list[str]` | 20/20 | Yes |
| `conflicts` | `list[{field, observed, expected, reasoning}]` | 20/20 | Yes |
| `insufficient_evidence_fields` | `list[str]` | 20/20 | Yes |
| `uncertainty_notes` | `str` | 20/20 | Yes |
| `fact_check` | `dict` (`verdict`, `conflicts`, `checks_run`) | 20/20 | Yes |
| `confidence` | `float` | 20/20 | Yes |
| `model` | `str` | 20/20 | Yes |
| `provider` | `str` (`"freellmapi"`) | 20/20 | Yes |
| `prompt_version` | `str` (`"pv-1"` / `"pv-2"`) | 20/20 (`"pv-1"`) | Yes |
| `generated_at` | `str` (UTC ISO-8601) | 20/20 | Yes |
| `validation_status` | `str` (`"approved"` \| `"flagged"`) | 20/20 | Yes |
| `validation_flags` | `list[str]` | 20/20 | Yes |
| `perturbation_applied` | `bool` | 20/20 | Yes |
| `evidence_audit_summary` | `dict` (`ok`, `findings_count`, `classification`) | **0/20** | Yes |
| `provenance_summary` | `dict` (`max_level`, `level_counts`, `ok`) | **0/20** | Yes |
| `quality_gate` | `dict` (`decision`, `scores`, `findings`, `decision_reason`) | **0/20** | Yes |

### 3b. Run-Level Artifacts (`pilot_results.json`, `pilot_summary.json`, `usage_log.jsonl`, `.checkpoint.json`)
- **`pilot_results.json`** (`list[dict]`):
  - Common fields: `slug`, `record_name`, `record_slug`, `record_content_hash`, `outcome`, `llm_attempted`.
  - Prompt/dry-run fields: `perturbation_applied`, `prompt_version`, `prompt_meta`, `preview` (`messages_count`, `user_prompt_chars`, `perturbation`).
  - Live-run fields (per `enrich_pilot.py`): `model_requested`, `model_routed`, `attempt`, `latency_ms`, `usage`, `validation` (`ok`, `errors`, `flags`), `artifact`, or `failure` (`reason`, `error`, `status`).
- **`pilot_summary.json`** (`dict`):
  - On-disk fields (13 keys): `generated_at`, `mode` (`"dry_run"`\|`"live"`), `base_url`, `model_requested`, `prompt_version`, `counts`, `llm_attempts`, `tokens`, `routing`, `legacy_checkpoint_migrated`, `exit_code`, `artifacts`, `success_criteria`.
  - `enrich_pilot.py` adds 14th key: `decisions_by_type` (absent from on-disk `pilot_summary.json` generated `2026-12-23T10:11:17Z`).
- **`usage_log.jsonl`**: JSON lines with `slug`, `timestamp`, `model`, `model_routed`, `attempt`, `latency_ms`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `usage_estimated`.
- **`.checkpoint.json`**: `dict[slug, state]` (`"processed"`, `"validation_rejected"`, `"skipped:*"`, `"failed:*"`).

### 3c. Defect `K11-DI-03` — Schema Drift & Broken Summary/CLI Wiring in `scripts/enrich_pilot.py`
- **Severity:** **MEDIUM**
- **Observations:**
  1. **Artifact vs code schema drift:** On-disk `pilot/*.json` (20 files, `2026-12-20`) are 17-key PV-1 outputs lacking `evidence_audit_summary`, `provenance_summary`, `quality_gate`; on-disk `pilot_summary.json` (`2026-12-23`) lacks `decisions_by_type`.
  2. **Broken `decisions_by_type` aggregation (`scripts/enrich_pilot.py:560-564, 889-896`):** `write_summary()` and `write_decisions_by_type()` read `e.get("quality_gate", {}).get("decision", "unknown")` from `results`, but `process_slug()` (`lines 422-476`) writes `quality_gate` only to `out_doc` (`<slug>.json`) and never sets `entry["quality_gate"]`. Consequently, `decisions_by_type` will always emit `{"unknown": N}`.
  3. **Runtime `NameError` defects in `scripts/enrich_pilot.py`:** Line `875` calls undefined `_counts_line(results)`; line `976` calls undefined `log.write(...)` in `main()` when `--min-tier` is supplied (and `min_tier` is unused inside `run_pilot()`).

---

## 4. Duplicate & Conflict Detection (Catalogue + Enrichment Artifacts)

### 4a. Catalogue (`data/incidents.js`, 20,930 records)
**Command:** Python3 one-off reading `node scripts/incidents_io.mjs load`, `dist/data/shards/index.json`, and `data/quality/{index,records}.json`.

**Actual counts:**
- Total records in `data/incidents.js`: `20,930`
- Exact JSON-identical duplicate records: `0` groups (`0` extra rows)
- Duplicate raw `name` strings: `17` distinct names covering `34` records:
  - `15` are same-wreck duplicate entries with differing coords/date/deaths/cls (`ARA General Belgrano`, `Admiral Nakhimov`, `HMHS Britannic`, `HMS Prince of Wales`, `HMS Repulse`, `HMS Sheffield`, `HTMS Sukhothai`, `Herald of Free Enterprise`, `MV Bukoba`, `MV Explorer`, `MV Spice Islander I`, `Moskva`, `Prestige`, `USS Juneau`, `Wilhelm Gustloff`).
  - `2` are distinct ships sharing a name (`HMS Coventry`: 1942 Med vs 1982 Falklands; `SMS Cormoran`: 1914 Tsingtau vs 1917 Guam).
- Duplicate normalized base slugs (`slugify(name)` from `scripts/generate_shards.py`): `363` distinct base slugs covering `747` records:
  - Groups with conflicting fields: `362` of `363` (`359` differing `lat`/`lon`, `299` differing `date`, `32` differing `deaths`, `52` differing `cls`).
  - Pilot slugs affected in raw catalogue: `titanic` (2 records), `wilhelm-gustloff` (3), `cyclops` (3), `lexington` (2).
- `dist/data/shards/index.json`: `total=20930`, `len(slugs)=20930`, `len(aliases)=5`, `0` duplicate `(chunk, idx)` positions (slug deduplication already applied by `generate_shards.py`).
- `data/quality/records.json` & `data/quality/index.json`: `20,930` unique `wsk-<slug>` IDs matching `dist/data/shards/index.json` 1:1 (`0` diff).

### Defect `K11-DI-01` — Catalogue Duplicate/Conflicting Records & Stub Quality Duplicate Detector
- **Severity:** **MEDIUM**
- **Detail:** `data/incidents.js` contains `17` raw-name collision pairs (`15` same-wreck duplicates with conflicting coords/dates/deaths/cls) and `362` base-slug collision groups with field conflicts. Meanwhile, `scripts/quality_score.py:194-210` (`compute_duplicate_status()`) is a stub passed an empty `{"slugs": {}}` index (`line 334`), marking all `20,930` records in `data/quality/records.json` as `is_primary=True`, `linked_duplicates=[]` (`0` duplicates linked).

### 4b. Enrichment Artifacts (`data/enrichments/pilot/`)
**Actual counts across the 20 `<slug>.json` files:**
- Duplicate `id` (`wsk-<slug>`): `0`
- Duplicate `original_record_key.slug`: `0`
- `record_content_hash` mismatches vs current `dist/data/shards/` records: `0` (20/20 match)
- `validation_status`: `18` `"approved"`, `2` `"flagged"` (`titanic`, `wilhelm-gustloff`, both with `validation_flags=["perturbation_missed"]`)
- `usage_log.jsonl`: `22` entries covering `20` unique slugs (`titanic`: 2, `wilhelm-gustloff`: 2)
- **Conflicting suggested values vs catalogue ground truth WITHOUT a `conflicts[]` entry:** **`13`** field conflicts across `12` artifacts:
  - `caribou` (`location_context`: `'Cabot Strait, Canada'` vs `sea='Torpedoed, Cabot Strait, Canada'`)
  - `juneau` (`vessel_type`: `'Atlanta-class light cruiser'` vs `cls='cargo'`; `location_context`: `'International waters southeast of Guadalcanal'` vs `sea='international waters'`)
  - `katina-p` (`location_context`: `'African waters'` vs `sea='Africa'`)
  - `khukri` (`location_context`: `'International waters off Diu, India'` vs `sea='international waters'`)
  - `laconia` (`location_context`: `'off West Africa'` vs `sea='Torpedoed, off West Africa'`)
  - `lexington` (`location_context`: `'international waters off the Scottish coast'` vs `sea='international waters'`)
  - `titanic` (`casualties`: `1501` vs `deaths=1500` — perturbed value silently echoed without `deaths` conflict entry)
  - `unnamed-shipwreck-canmore-289539` (`location_context`: `'International waters off the Scottish coast'` vs `sea='international waters'`)
  - `unnamed-shipwreck-canmore-289540` (`location_context`: `'international waters off the Scottish coast'` vs `sea='international waters'`)
  - `unnamed-shipwreck-canmore-289542` (`location_context`: `'international waters off the Scottish coast'` vs `sea='international waters'`)
  - `unnamed-shipwreck-canmore-289544` (`location_context`: `'international waters off the Scottish coast'` vs `sea='international waters'`)
  - `wilhelm-gustloff` (`date`: `'1945-01-31'` vs `date='1945-01-30'` — perturbed value silently echoed with `conflicts=[]`)

### Defect `K11-DI-02` — Unflagged Field Conflicts / Silent Catalogue Overrides in Enrichment Artifacts
- **Severity:** **HIGH**
- **Detail:** `13` `suggested_fields` values across `12` of `20` on-disk `data/enrichments/pilot/*.json` artifacts contradict the mapped catalogue ground-truth fields without a corresponding `conflicts[]` entry (including both perturbation-test records `titanic` and `wilhelm-gustloff`, and `juneau` silent `vessel_type` override). This was generated under PV-1 prior to PV-2 `unsupported_assertion` / `quality_gate` enforcement; these 20 artifacts must not be treated as PV-2-validated outputs.

---

## 5. Dry-Run & Side-Car Count Consistency Verification

**Commands:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && ls -laR data/enrichments/
```
Plus Python3 consistency checks across `data/enrichments/pilot/`, `data/enrichments/phase2k/`, and `data/quality/`.

**Actual outputs:**
1. **`data/enrichments/phase2k/`**: subdirectories `100/`, `500/`, `1000/` exist and are **all empty (`0` files)**.
2. **`data/enrichments/pilot/`** (prior dry-run `--limit 3`, `2026-12-23T10:11:17Z`):
   - `pilot_summary.json`: `mode="dry_run"`, `counts={"dry_run_previewed": 2, "skipped:checkpoint_processed": 1}`, `sum(counts) == 3`.
   - `pilot_results.json`: `3` entries (`titanic` `dry_run_previewed`, `wilhelm-gustloff` `dry_run_previewed`, `royal-oak` `skipped:checkpoint_processed`) -> matches `pilot_summary.json` (`2 + 1 == 3`).
   - `.checkpoint.json`: `20` entries (`18 processed + 2 validation_rejected == 20`), matching the `20` `<slug>.json` files (`18 approved + 2 flagged == 20`).
3. **`data/quality/index.json` & `records.json`**:
   - `tier_distribution`: `A(130) + B(4429) + C(16371) + D(0) == 20,930 == total == len(records.json)`.

### Defect `K11-DI-04` — Phase 2K Dry-Run Artifact Directories Empty (Count Check Blocked)
- **Severity:** **LOW** (informational / pre-run state)
- **Detail:** `data/enrichments/phase2k/{100,500,1000}` contain zero files, so `rejected + quarantined + eligible == total` cannot yet be verified on Phase 2K batch dry-run outputs. Note that before generating Phase 2K dry-run artifacts with `scripts/enrich_pilot.py`, `K11-DI-03` (`_counts_line` `NameError`, `log` `NameError` with `--min-tier`, and missing `entry["quality_gate"]` for `decisions_by_type`) should be resolved.
