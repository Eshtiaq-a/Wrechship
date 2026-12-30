# 03 — Autonomous Enrichment Architecture Specification (v3)

Covers Deliverables 4 (PASS/FAIL Specification), 5 (Research & Source Retrieval Architecture), 6 (Evidence Reconciliation Design), and 7 (Autonomous Integration Architecture).

---

## 1. Authoritative Binary PASS/FAIL Decision Contract (`A7`)

There are **strictly two final outcomes**:

- `PASS`
- `FAIL`

Obsolete states (`QUARANTINE`, `QUARANTINED`, `APPROVED_FOR_HUMAN_REVIEW`, `PENDING_HUMAN_REVIEW`, `human_approval_required`, `auto_approved`, `REVIEW_SHEET`) are **prohibited** in v3 contracts, decision logic, and outputs.

### Required Output Schema (Every Record)

```json
{
  "schema_version": "enrichment-v3.0",
  "slug": "rms-titanic",
  "outcome": "PASS",
  "research_status": "RESOLVED",
  "identity_status": "VERIFIED",
  "evidence_status": "CORROBORATED",
  "verification_status": "RECONCILED",
  "decision_reason": "Incident existence, vessel identity, and core historical facts verified by Tier 1-3 sources with zero unresolved material contradictions.",
  "sources_consulted": [ ... ],
  "unresolved_issues": [],
  "research_attempts": 1,
  "final_confidence": 0.94,
  "before_values": { ... },
  "after_values": { ... },
  "field_provenance": { ... },
  "reconciliation_notes": [ ... ],
  "geo_assessment": { ... },
  "audit_findings": [ ... ],
  "failure_diagnostics": null
}
```

### PASS Conditions (All 7 Must Hold)

1. **Incident existence established**: Credible Tier 1–3 evidence (or corroborated catalogue + retrieved record) confirms the maritime incident occurred.
2. **Vessel/incident identity reasonably established**: `identity_status` is `VERIFIED` or `PROBABLE` (not `AMBIGUOUS` or `MISMATCH`).
3. **Core factual information supported**: At least one retrieved Tier 1–3 source passage supports the core incident description/date/location.
4. **Reasonable research performed**: Research engine ran its planned iterations (or resolved early) without skipping missing fields.
5. **Material contradictions resolved or demonstrably explainable**: No unresolved `MATERIAL_CONTRADICTION` remains after `A5` historical reconciliation.
6. **Zero fabricated/misleading claims**: `A6` independent evidence audit reports zero `FABRICATED_CITATION`, `UNRETRIEVED_SOURCE_CLAIM`, or `FABRICATED_COORDINATE` critical findings.
7. **Geographic uncertainty represented honestly**: Coordinate precision is explicitly classified (`EXACT_WRECK_SITE`, `VERIFIED_NEARBY`, `APPROXIMATE_SEA_AREA`, `REGION_ESTIMATE`, or `UNKNOWN`). Missing exact coordinates never cause `FAIL`.

### Explicit Non-Failure Allowances (Never Cause FAIL)

- Year-only or approximate historical dates (`1912` vs `1912-04-15` -> `PRECISION_REFINEMENT`).
- Casualty estimate ranges & reporting conventions (`1500` vs `1501` vs `1517` -> `COMPATIBLE_ESTIMATE_VARIANCE`).
- Compatible vessel classifications (`ocean liner` / `passenger ship` / `ferry`; `battleship` / `destroyer` / `military`; `U-boat` / `submarine`; `freighter` / `tanker` / `cargo`).
- Missing optional metadata (depth, builder, tonnage, IMO number, photo URL).
- Approximate or unknown historical coordinates when documented honestly.

### FAIL Conditions & Required Diagnostics

`FAIL` occurs **only after autonomous research iterations are exhausted** and at least one of the following holds:

| `failure_category` | Trigger |
|---|---|
| `FABRICATION` | Fabricated citation URL, unretrieved source claimed as verified, or fabricated/impossible coordinates (`|lat|>90`, `|lon|>180`, `(0,0)` claimed exact). |
| `IDENTITY` | `identity_status` is `MISMATCH` or `AMBIGUOUS` (cannot distinguish vessel or distinct incidents of same vessel). |
| `INCIDENT_EXISTENCE` | Zero credible Tier 1–3 evidence supports that the maritime incident occurred. |
| `EVIDENCE` | Only Tier 4 (forum/blog) or circular mirror citations exist for critical claims, or retrieved passages fail to support core claims. |
| `CONTRADICTION` | Unresolved `MATERIAL_CONTRADICTION` (e.g. multi-year date clash `1912` vs `1945` or incompatible casualty magnitude `0` vs `1500` with no historical explanation). |

Every `FAIL` record populates `failure_diagnostics`:
- `what_was_missing`
- `what_was_searched`
- `sources_consulted`
- `why_insufficient`
- `what_prevented_pass`
- `failure_category`

---

## 2. 13-Step Research-First & Source Retrieval Architecture (`A1`, `A2`, `A3`, `A4`)

```
STEP 1  Load original catalogue record
STEP 2  Diagnose missing fields & questionable values (null dates, 0/0 coords, vague desc)
STEP 3  Generate incident-specific research plan (aliases, prefixes, year+name, existing URLs)
STEP 4  Search multiple independent free sources (Wikipedia, Wikidata, catalogue URLs, Nominatim)
STEP 5  Retrieve actual source passages via HTTP (with disk cache & polite rate limits)
STEP 6  Extract grounded claims & bind each claim to retrieved passage + URL + timestamp
STEP 7  Independently verify vessel identity (A3: alias/prefix/year/maritime-context scoring)
STEP 8  Research missing geographic info (A4: Wikidata P625 + Nominatim geocoding + precision tier)
STEP 9  Reconcile historical differences (A5: date precision, casualty ranges, vessel ontology)
STEP 10 Run independent evidence audit (A6: verify URLs, grounding, tier rules, circularity)
STEP 11 If material gaps/ambiguity remain & attempts < max_iterations (3), run next search cycle
STEP 12 Run single authoritative binary decision engine (A7 -> PASS or FAIL)
STEP 13 Atomically persist enrichment artifact, provenance, and diagnostic report (A8/A10)
```

### 4-Tier Source Hierarchy (`A2`)

- **Tier 1 (Official / Primary)**: `.gov`, `.mil`, `noaa.gov`, `archives.gov`, `nationalarchives.gov.uk`, `emodnet`, `rmg.co.uk`, `iwm.org.uk`, `wrecksite.eu` official hydrographic records, maritime museums.
- **Tier 2 (Academic / Institutional)**: `.edu`, `.ac.uk`, `jstor.org`, `doi.org`, `britannica.com`, `uboat.net`, `miramarshipindex`, `navsource.org`, `combinedfleet.com`, established maritime history institutions.
- **Tier 3 (Encyclopedic / Reference)**: `en.wikipedia.org`, `wikidata.org`, `wikimedia.org`, `wrecksite.eu`, `shipwrecks.com`.
- **Tier 4 (Community / Leads Only)**: Forums, blogs, Reddit, Quora, social media, unknown personal sites. **May generate search leads but cannot independently establish critical claims.**

**Anti-Circularity Rule**: Known Wikipedia mirrors (`alchetron`, `dbpedia`, `ipfs`, `wand`, `wikiwand`, `academic.com`, `revolvy`, `everything2`, or passages with >85% n-gram overlap to an already-collected Wikipedia extract) are flagged as `CIRCULAR_MIRROR` and do **not** count as independent corroboration.

---

## 3. Evidence Reconciliation Design (`A5`)

1. **Dates**:
   - `1912` vs `1912-04-15` -> `PRECISION_REFINEMENT` (upgrades date to `1912-04-15`, preserves `before_values.date = "1912"`).
   - `1912-04-14` vs `1912-04-15` (within `±2 days` — e.g. collision night vs sinking morning / timezone) -> `MINOR_REPORTING_VARIANCE` (compatible).
   - `1912` vs `1945` (>2 years apart) -> `MATERIAL_CONTRADICTION` (triggers identity/incident re-check or `FAIL`).
2. **Casualties**:
   - `1500` vs `1501` or `1517` (within `max(15, 20% of larger)` when historical estimates vary) -> `COMPATIBLE_ESTIMATE_VARIANCE` (records consensus estimate & documented range in `reconciliation_notes`).
   - `0` vs `1500` or `>3x` discrepancy with >50 difference and no historical range overlap -> `MATERIAL_CONTRADICTION`.
3. **Vessel Classification Ontology**:
   - Maps maritime terminology families (`ferry`, `military`, `submarine`, `cargo`, `enviro`, `other`) so `"ocean liner"` / `"steamship"` / `"cruise ship"` is 100% compatible with `"ferry"` (`Passenger/Ferry`), `"battleship"` / `"cruiser"` / `"destroyer"` / `"corvette"` with `"military"`, `"U-boat"` / `"submersible"` with `"submarine"`, `"freighter"` / `"tanker"` / `"collier"` / `"trawler"` with `"cargo"`.

---

## 4. Autonomous Integration Architecture (`A8`)

- **Separate auditable enrichment layer**: All v3 runs write to `data/enrichments/v3/<run_id>/`:
  - `passed_records.json` (only `outcome == "PASS"` records)
  - `failed_records.json` (only `outcome == "FAIL"` records with full `failure_diagnostics`)
  - `records/<slug>.json` (full per-record research, provenance, audit, and decision artifact)
  - `checkpoint.json` (atomic crash-safe resume state)
  - `run_summary.json` (counts, timings, cache hits, token telemetry)
- **Migration engine (`migration.py`)**:
  - Consumes `passed_records.json` exclusively.
  - Enforces duplicate & identity-collision checks before staging any change.
  - Writes deterministic before/after field diffs + per-field provenance + backup snapshot + rollback manifest.
  - Defaults to `--dry-run`; never mutates `data/incidents.js` without explicit `--apply` and owner authorization.
