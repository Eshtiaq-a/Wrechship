# 01 — Current Architecture Audit & Old vs. New Comparison

**Branch:** `arch/autonomous-enrichment-v3`  
**Baseline HEAD (`main`):** `4db7a5989`  
**Protected Catalogue:** `data/incidents.js` (`20,930` records, SHA-256 `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` — untouched)  
**Local LLM Gateway:** `http://127.0.0.1:31415` (FreeLLMAPI, `$0` budget, authenticated via local env)

---

## 1. Current-Architecture Audit (Root-Cause Diagnosis)

Inspection of the existing Phase 2G/2L enrichment codebase (`scripts/enrich_pilot.py`, `scripts/enrich_research.py`, `scripts/quality_gate.py`, `scripts/llm/evidence.py`, `scripts/llm/provenance.py`, `scripts/llm/prompts.py`, `scripts/research/engine.py`, and `docs/wreckship-improvement/phase2l/PHASE2L_COMBINED_REPORT.md`) revealed **6 structural root causes**:

| # | Defect | Concrete Evidence in Repository | Impact |
|---|---|---|---|
| 1 | **Gate-first instead of research-first** | `scripts/enrich_pilot.py` runs `LLM -> pv-2 -> G1 -> G2 -> G3` with zero external retrieval. In Phase 2L (100 records), G1 emitted `383 unsupported_claim` and `305 unrelated_quotation` findings, yielding **0/100 approved**, `60 QUARANTINED`, `40 REJECTED`. | System punishes records for missing catalogue text instead of researching missing historical facts. |
| 2 | **Human-review architecture still embedded in execution path** | `scripts/enrich_pilot.py` (`L42, L188, L585-587, L633-647`) and `scripts/enrich_research.py` (`L67, L342-344, L392-394, L454-464, L492-493`) still stamp `validation_status: "pending_human_review"`, `human_approval_required: True`, `auto_approved: False`, and `REVIEW_SHEET.md`. | Violates autonomous operation; blocks unattended progression of verified records. |
| 3 | **Conflicting multi-layer decision engines** | `scripts/quality_gate.py` outputs 3-valued `APPROVED_FOR_HUMAN_REVIEW / QUARANTINED / REJECTED`, while `scripts/enrich_research.py` remaps `QUARANTINED` into `FAIL` or `internal_quarantine_diagnostic`, and `scripts/llm/semantic.py` runs separately from `evidence.py`. | Different modules disagree on whether a record passes or fails. |
| 4 | **False rejections on resolvable historical precision & terminology** | Famous historical wrecks (e.g., RMS Titanic) failed because `1912` vs `1912-04-15` (date precision), `1500` vs `1501`/`1517` (casualty estimate conventions), or `ocean liner` vs `passenger/ferry` (historical vessel class) were treated as `MAJOR`/`CRITICAL` contradictions. | High-confidence historical wrecks fail falsely. |
| 5 | **Single-pass shallow research & missing geocoding** | `scripts/research/engine.py` performs a single-pass Wikipedia/Wikidata search without alias expansion (`RMS`/`SS`/`HMS`/`MV`), without direct verification of existing catalogue source URLs, without free geocoding (`Nominatim`) or coordinate precision tiers, and without circular-citation detection. | Research runs without resolving identity, dates, or geographic gaps. |
| 6 | **Disconnected audit & empty consolidated artifacts** | `write_required_artifacts` in `enrich_pilot.py` produced empty consolidated `evidence_audit.json` and `provenance_report.json`; no independent evidence auditor (`A6`) separated research from verification. | Self-certification blind spots and incomplete audit trails. |

---

## 2. Repository-Wide Human-Review Inventory (Part 6)

Full scan of `scripts/` and `tests/` located human-review / quarantine dependencies in:
- `scripts/enrich_pilot.py`: `REVIEW_SHEET`, `quarantined_records.json`, `pending_human_review`, `human_approval_required`, `auto_approved`, `APPROVED_FOR_HUMAN_REVIEW`, `QUARANTINED`
- `scripts/enrich_research.py`: `pending_human_review`, `human_approval_required`, `auto_approved`, `internal_quarantine_diagnostic`, `QUARANTINED`, `APPROVED_FOR_HUMAN_REVIEW`
- `scripts/quality_gate.py`: `DECISIONS = ("APPROVED_FOR_HUMAN_REVIEW", "QUARANTINED", "REJECTED")`

In **Enrichment Architecture v3 (`scripts/enrichment_v3/`)**, **zero** human-review or quarantine states exist in the authoritative execution path, contracts, or outputs. Legacy scripts remain untouched only for backward compatibility with existing Phase 2G/2L unit tests until owner-approved deprecation.

---

## 3. Old vs. New Architecture Comparison

| Dimension | Old Architecture (Phase 2G / 2L) | New Architecture (`scripts/enrichment_v3/`) |
|---|---|---|
| **Execution Order** | Prompt LLM from sparse catalogue -> reject for missing evidence | **13-step Research-First**: diagnose gaps -> multi-iteration external search -> retrieve passages -> verify identity -> geocode -> reconcile history -> independent audit -> single `PASS`/`FAIL` decision |
| **Final Decision States** | 3-valued (`APPROVED_FOR_HUMAN_REVIEW`, `QUARANTINED`, `REJECTED`) + `pending_human_review` flags | Strictly **2-valued binary**: `PASS` or `FAIL` (zero `QUARANTINE`, zero human-approval flags) |
| **Decision Authority** | Split across `prompts.py`, `evidence.py`, `provenance.py`, `quality_gate.py`, `enrich_research.py` | **One authoritative decision engine** (`decision_engine.py`, `A7`) with one shared contract (`contracts.py`) |
| **Source Evidence Policy** | Treated URL strings as weak provenance; no live passage retrieval or tier hierarchy | **4-Tier source hierarchy** (Tier 1 official/museum -> Tier 4 forums), live HTTP passage retrieval, circular-citation & mirror detection |
| **Historical Reconciliation** | Treated date precision (`1912` vs `1912-04-15`), casualty estimates (`1500` vs `1517`), and liner/ferry labels as errors | Dedicated **Historical Verification Agent (`A5`)** distinguishes precision refinements & estimate ranges from genuine material contradictions |
| **Geographic Intelligence** | Binary reject on any new coordinate | Dedicated **Geographic Intelligence Agent (`A4`)**: Wikidata `P625` + free Nominatim geocoding + honest precision tiers (`EXACT_WRECK_SITE` -> `UNKNOWN`); rejects fabricated coordinates without punishing honest uncertainty |
| **Audit Independence** | Research & grading tightly coupled | Dedicated **Independent Evidence Auditor (`A6`)** verifies every retrieved URL, passage grounding, tier sufficiency, and identity match |
| **Scale & Resumability** | 100-record pilot with un-cached repeated calls | **Full 20,930+ catalogue runner**: persistent disk cache, per-host rate limits, atomic checkpoints, failed-record retry, priority cohorts, `$0` cost telemetry |
| **Catalogue Integration** | Manual `REVIEW_SHEET.md` approval | **Autonomous auditable migration layer** (`migration.py`) with before/after diffs, per-field provenance, collision detection, dry-run default, and full rollback |
