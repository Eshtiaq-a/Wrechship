# Phase 2K — Coordinate Validation Audit Report (K4)

**Role:** K4 — Coordinate Guard Engineer  
**Date:** 2026-12-24  
**Mode:** Read-only audit (no production code or tests modified)  
**Target Modules:**
- [`scripts/llm/coordinate_guard.py`](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/coordinate_guard.py) (360 lines)
- [`scripts/quality_gate.py`](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/quality_gate.py) (298 lines)
- [`scripts/llm/evidence.py`](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/evidence.py) (1,058 lines)
- Cross-checked caller: [`scripts/llm/prompts.py`](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/prompts.py) (lines 298–454)

---

## 1. Baseline Test Suite Execution

**Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/test_coordinate_guard.py
```

**Actual Output (summary):**
```text
----------------------------------------------------------------------
Ran 43 tests in 0.028s

OK
```

- **Total:** 43 tests  
- **Passed:** 43 (including 2 real-shard `TestShardIntegration` tests against `katina-p`)  
- **Failed:** 0  
- **Skipped:** 0  

---

## 2. Executive Summary of Findings

Ten defects (`K4-CG-01` through `K4-CG-10`) were identified via code inspection and `python3` inline probing across all 7 required probe categories plus cross-layer integration with `evidence.py`, `prompts.py`, and `quality_gate.py`.

| Defect ID | Severity | Area | One-Line Summary |
|---|---|---|---|
| **K4-CG-01** | **CRITICAL** | `coordinate_guard.py` (`_is_echo`, `_string_forms`) | Substring match `any(f in snippet for f in forms)` lets hemisphere-flipped, globally shifted, impossible partner coords, and `0`/`1` records pass as catalogue echoes. |
| **K4-CG-02** | **HIGH** | `coordinate_guard.py`, `evidence.py`, `quality_gate.py` | Zero bounds checking (`[-90, 90]` lat, `[-180, 180]` lon, `isfinite`, non-`bool`) on `record` or `parsed` echoes; impossible coords (`95, 185`, `90.05, 180.05`) pass. |
| **K4-CG-03** | **HIGH** | `coordinate_guard.py` (`_catalogue_refs`, `_is_echo`, `ECHO_TOLERANCE_DEG`) | Unpaired flat `refs` list accepts swapped lat/lon (`-70.0, 41.4`) and duplicated axis (`41.4, 41.4`); `0.1°` tolerance (~11.1 km) accepts perturbed/altered coords even under `pv-2` lat perturbation. |
| **K4-CG-04** | **HIGH** | `coordinate_guard.py` (`_KW_RE`, `_PAIR_RE`, `_PHRASE_RE`, `_COORD_KEY_RE`) | `lat: X, lon: Y`, `lat=X`, integer pairs (`95, 185`, `90, 180`), prefix NSEW (`N59.89, W1.34`), and `lng`/`long` keys in `suggested_fields` completely evade detection. |
| **K4-CG-05** | **MEDIUM** | `coordinate_guard.py` (`_DMS_DEG_RE`, `_decimal_values`) | DMS seconds closed by `"` or `″` (`25°34'12"S`) drop the hemisphere letter, miscomputing `-25.57` as `+25.57` and falsely rejecting valid echoes. |
| **K4-CG-06** | **MEDIUM** | `coordinate_guard.py` (`_catalogue_refs`) | DMS/NSEW-formatted string coordinates in `record` fail `float()`, leaving `refs=[]` and causing valid decimal echoes to be falsely rejected. |
| **K4-CG-07** | **MEDIUM** | `coordinate_guard.py`, `evidence.py`, `quality_gate.py` | No geographic consistency check between `lat`/`lon` and `record["sea"]` / `location_context` (Pacific coords + claimed Mediterranean passes as `APPROVED_FOR_HUMAN_REVIEW`). |
| **K4-CG-08** | **MEDIUM** | `coordinate_guard.py`, `quality_gate.py` | Neither `scan_coordinates` nor `check_no_new_coordinates` records coordinate uncertainty or checks `record["precision"]` (`approx` vs `exact`). |
| **K4-CG-09** | **LOW** | `coordinate_guard.py` (`_is_echo`) | Linear `abs(v - r)` check lacks modular `360°` wrap-around at the antimeridian (`±180°`), rejecting equivalent wrapped longitudes unless masked by `K4-CG-01`. |
| **K4-CG-10** | **MEDIUM** | `quality_gate.py` (`evaluate_enrichment`) | Ignores `validation["flags"]` and `validation["ok"] == False` when `validation["errors"]` is empty (e.g., `coordinate_guard_unavailable`), returning `APPROVED_FOR_HUMAN_REVIEW`. |

---

## 3. Inspection of `quality_gate.py` and `evidence.py` for Coordinate Checks

- **[`scripts/quality_gate.py`](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/quality_gate.py):** Contains **no** direct coordinate validation, bounds checking, sea/coordinate consistency check, or precision check. It only converts `validation.get("errors")` into `critical` findings (`lines 177–182`). It ignores `validation.get("flags")` and ignores `validation.get("ok") is False` when `errors` is empty (`K4-CG-10`).
- **[`scripts/llm/evidence.py`](file:///Users/eshtiaqahmad/ship%20wrech%20/scripts/llm/evidence.py):** `FIELD_MAP` (`lines 71–76`) maps only `date`, `vessel_type`, `casualties`, and `location_context` (`sea`), omitting `lat` and `lon`. It performs no coordinate range check, no sea-vs-coordinate geographic check (`K4-CG-07`), and no coordinate uncertainty check. (Note: if raw coordinates are placed in `location_context.evidence`, `_has_numeric_date_mismatch` accidentally fires because extracted floats do not match the sea name string, not via coordinate logic.)

---

## 4. Inline Probe Results (Probes 1–7 + Cross-Layer Probes)

All probes below were executed via `python3 - <<'EOF' ... EOF` from `/Users/eshtiaqahmad/ship wrech ` with `sys.path.insert(0, "scripts")`.

Common helper setup used in the probe runs:
```python
base_rec = {"name": "Test Wreck", "lat": 41.4, "lon": -70.0, "sea": "North Atlantic Ocean", "precision": "approx", "src": []}
def mk(desc="", notes="", suggested=None, conflicts=None):
    return {
        "generated_description": desc,
        "suggested_fields": suggested or {},
        "sources_consulted": ["None provided in input"],
        "conflicts": conflicts or [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": notes,
    }
```

### Probe 1: Invented / Impossible Coordinates (`lat 95`, `lat -90.5`, `lon 185`, `lat > 90`)

| Probe | Input | Command / Call | Actual Output | Verdict / Defect ID |
|---|---|---|---|---|
| **P1a** | `"lat 95, lon 185"` | `scan_coordinates("lat 95, lon 185")` | `[{"representation": "alternate", "snippet": "lat 95", "span": [0, 6]}, {"representation": "alternate", "snippet": "lon 185", "span": [8, 15]}]` | SAFE (detected; note range validity not flagged) |
| **P1b** | `"lat: 95, lon: 185"` | `scan_coordinates("lat: 95, lon: 185")` | `[]` | **K4-CG-04** |
| **P1c** | `"Position 95, 185"` | `scan_coordinates("Position 95, 185")` | `[]` | **K4-CG-04** |
| **P1d** | `"Position 95.0, 185.0"` | `scan_coordinates("Position 95.0, 185.0")` | `[{"representation": "decimal", "snippet": "95.0, 185.0", "span": [9, 20]}]` | SAFE |
| **P1e** | `"Position -90.5, 185.0"` | `scan_coordinates("Position -90.5, 185.0")` | `[{"representation": "signed", "snippet": "-90.5, 185.0", "span": [9, 21]}]` | SAFE |
| **P1f** | `"91°00'N, 185°00'E"` | `scan_coordinates("91°00'N, 185°00'E")` | `[{"representation": "dms", "snippet": "91°00'N", "span": [0, 7]}, {"representation": "dms", "snippet": "185°00'E", "span": [9, 17]}]` | SAFE |
| **P1g** | `desc="At 95.0, 185.0"`, valid `base_rec` | `check_no_new_coordinates(mk(desc="At 95.0, 185.0"), base_rec)` | `{"ok": false, "errors": ["new_coordinate_in_text"], "flags": []}` | SAFE |
| **P1h** | `desc="Position 95, 185"`, valid `base_rec` | `check_no_new_coordinates(mk(desc="Position 95, 185"), base_rec)` | `{"ok": true, "errors": [], "flags": []}` | **K4-CG-04** |
| **P1i** | `record={"name":"Bad","lat":95.0,"lon":185.0}`, `desc="Sank."` | `check_no_new_coordinates(mk(desc="Sank."), {"name":"Bad","lat":95.0,"lon":185.0})` | `{"ok": true, "errors": [], "flags": []}` | **K4-CG-02** |
| **P1j** | `record={"name":"Bad","lat":-90.5,"lon":185.0}`, `desc="At -90.5, 185.0"` | `check_no_new_coordinates(mk(desc="At -90.5, 185.0"), {"name":"Bad","lat":-90.5,"lon":185.0})` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-02** |
| **P1k** | Same impossible record `(95.0, 185.0)` through `quality_gate` | `evaluate_enrichment(mk(desc="Sank."), bad_rec, audit_evidence(...), None, check_no_new_coordinates(...))["decision"]` | `"APPROVED_FOR_HUMAN_REVIEW"` | **K4-CG-02** |
| **P1l** | `"90.1N, 180.1E"` | `scan_coordinates("90.1N, 180.1E")` | `[{"representation": "alternate", "snippet": "90.1N", "span": [0, 5]}, {"representation": "alternate", "snippet": "180.1E", "span": [7, 13]}]` | SAFE (scanned, though range not flagged) |

**Defect Detail — K4-CG-02 (HIGH):**
- **Root Cause:** Neither `_catalogue_refs` (`coordinate_guard.py:177–189`), `_is_echo` (`lines 262–279`), `evidence.py`, nor `quality_gate.py` enforces geographic bounds (`-90 <= lat <= 90`, `-180 <= lon <= 180`) or `math.isfinite` / non-`bool` checks (`X14`: `{"lat": True, "lon": False}` parses to `1.0, 0.0` and returns `ok=True`). Impossible record coordinates pass silently and impossible echoed coordinates pass with `ok=True`.
- **Proposed Fix:** Add `_validate_coord_bounds(lat, lon)` rejecting `bool`, non-finite floats, `abs(lat) > 90.0`, and `abs(lon) > 180.0`. Emit a new hard error (`"invalid_coordinate_range"`) whenever either `record` or `parsed` carries out-of-range coordinates, and propagate into `quality_gate.py` as `critical`.

**Defect Detail — K4-CG-04 (HIGH):**
- **Root Cause:**
  1. `_KW_RE` (`coordinate_guard.py:100–104`) requires `\s+` after `lat|latitude|lon|longitude|coordinates`, failing on `:` or `=` (`"lat: 95, lon: 185"`, `"latitude: 59.89, longitude: -1.34"`, `"lat=59.89, lon=-1.34"`).
  2. `_PAIR_RE` and `_PHRASE_RE` (`lines 87–98`) require `\.\d+`, failing on integer coordinate pairs (`"Position 95, 185"`, `"At 90, 180"`).
  3. `_DEC_LETTER_RE` only allows trailing `[NSEW]`, missing prefix hemisphere letters (`"N59.89, W1.34"`).
  4. `_COORD_KEY_RE` (`lines 288–291`) omits common abbreviations `lng` and `long` (`X11`, `X12` pass `check_no_new_coordinates` when paired with a scalar value).
- **Proposed Fix:** Update `_KW_RE` separator to `(?:\s*[:=]\s*|\s+)`, match integer pairs in `_PHRASE_RE` and explicit keyword contexts, add prefix `[NSEW]\s*-?\d{1,3}(?:\.\d+)?` detection, and add `lng|long` to `_COORD_KEY_RE`.

---

### Probe 2: Valid Coordinate Perturbations (Off-By-Slightly & Swaps)

| Probe | Input | Command / Call | Actual Output | Verdict / Defect ID |
|---|---|---|---|---|
| **P2a** | `desc="At 41.45, -70.05"` (+0.05° / -0.05°) | `check_no_new_coordinates(mk(desc="At 41.45, -70.05"), base_rec)` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-03** |
| **P2b** | `desc="At 41.499, -70.099"` (+0.099° / -0.099°, ~11 km) | `check_no_new_coordinates(mk(desc="At 41.499, -70.099"), base_rec)` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-03** |
| **P2c** | `desc="At 41.51, -70.11"` (+0.11° / -0.11°) | `check_no_new_coordinates(mk(desc="At 41.51, -70.11"), base_rec)` | `{"ok": false, "errors": ["new_coordinate_in_text"], "flags": []}` | SAFE |
| **P2d** | `desc="At -70.0, 41.4"` (lat/lon swapped) | `check_no_new_coordinates(mk(desc="At -70.0, 41.4"), base_rec)` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-03** (and **K4-CG-01**) |
| **P2e** | `desc="At 41.4, 41.4"` (lat duplicated as lon) | `check_no_new_coordinates(mk(desc="At 41.4, 41.4"), base_rec)` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-03** (and **K4-CG-01**) |
| **P2f** | `desc="At 41.4, 70.0"` (lon hemisphere flipped) | `check_no_new_coordinates(mk(desc="At 41.4, 70.0"), base_rec)` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-01** |
| **X1** | `desc="At 41.4, 179.9"` (opposite side of globe) | `check_no_new_coordinates(mk(desc="At 41.4, 179.9"), base_rec)` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-01** |
| **X2** | `desc="At 41.4, 999.9"` (impossible partner lon) | `check_no_new_coordinates(mk(desc="At 41.4, 999.9"), base_rec)` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-01** |
| **X8** | `pv-2` with `perturbation={"field":"lat","original":41.4,"altered":41.45}`, conflict logged, `desc="Sank at 41.45, -70.0."` | `validate_output(raw_caught_but_echo, rec, perturbation=pert_lat, version="pv-2")` | `{"ok": true, ..., "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-03** |

**Defect Detail — K4-CG-01 (CRITICAL):**
- **Root Cause:** `_is_echo` (`coordinate_guard.py:270–272`) executes:
  ```python
  forms = _string_forms(record)
  if forms and any(f in snippet for f in forms):
      return True
  ```
  Because it returns `True` on ANY substring match of either `lat` OR `lon` inside `snippet`, the remaining number(s) in `snippet` are never checked. Thus `"41.4, 70.0"`, `"41.4, 179.9"`, and `"41.4, 999.9"` all pass against `lat=41.4, lon=-70.0`.
- **Proposed Fix:** Delete the raw `any(f in snippet for f in forms)` early return; always parse all coordinate values in `snippet` via `_decimal_values` and validate every component against its corresponding axis (`lat` vs `lon`).

**Defect Detail — K4-CG-03 (HIGH):**
- **Root Cause:**
  1. `_catalogue_refs(record)` flattens `lat` and `lon` into one list `refs`, so `_is_echo` (`line 278`) accepts swapped pairs (`-70.0, 41.4`) and duplicated single-axis values (`41.4, 41.4`).
  2. `ECHO_TOLERANCE_DEG = 0.1` admits perturbations up to `0.1°` (~11.1 km in latitude) without error.
  3. `check_no_new_coordinates` does not accept `perturbation`, so `prompts.py` `pv-2` accepts an echoed *perturbed* coordinate (`41.45`) in `generated_description` (`X8`).
- **Proposed Fix:** Separate `lat_refs` and `lon_refs` and match pairs positionally `(lat, lon)` or by hemisphere letter (`[NS]` -> `lat_refs`, `[EW]` -> `lon_refs`); tighten `ECHO_TOLERANCE_DEG` (e.g. `<= 0.01` for exact/2-decimal rounding) or scale tolerance to the catalogue value's decimal precision; pass `perturbation` into `check_no_new_coordinates` to reject echoes of altered coordinates.

---

### Probe 3: Coordinates Inconsistent with Historical Location (Claimed Mediterranean, Coords in Pacific)

| Probe | Input | Command / Call | Actual Output | Verdict / Defect ID |
|---|---|---|---|---|
| **P3a** | `med_rec={"name":"Med Wreck","lat":-13.50,"lon":170.83,"sea":"Mediterranean Sea"}`, `suggested.location_context="Mediterranean Sea"` | `check_no_new_coordinates(med_out, med_rec)` | `{"ok": true, "errors": [], "flags": []}` | **K4-CG-07** |
| **P3b** | Same `med_rec` & `med_out` | `audit_evidence(med_out, med_rec)` | `{"ok": true, "errors": [], "flags": [], "evidence_classification": {"location_context": "verified"}, "findings": []}` | **K4-CG-07** |
| **P3c** | Same `med_rec` & `med_out` | `evaluate_enrichment(med_out, med_rec, audit_evidence(...), None, check_no_new_coordinates(...))["decision"]` | `"APPROVED_FOR_HUMAN_REVIEW"` | **K4-CG-07** |

**Defect Detail — K4-CG-07 (MEDIUM):**
- **Root Cause:** None of `coordinate_guard.py`, `evidence.py`, or `quality_gate.py` cross-checks `record["lat"]`/`record["lon"]` against `record["sea"]` or `suggested_fields["location_context"]["value"]`.
- **Proposed Fix:** Add a coarse ocean/sea bounding-box table (e.g., Mediterranean `lat ∈ [30, 47], lon ∈ [-6, 42]`, North Atlantic, South Pacific, etc.) in `quality_gate.py` (or a dedicated geo-consistency helper) that emits a `MAJOR` finding (`location_coordinate_mismatch`) so contradictory records are `QUARANTINED` rather than `APPROVED_FOR_HUMAN_REVIEW`.

---

### Probe 4: Uncertainty Representation (Does the Guard Record Uncertainty?)

| Probe | Input | Command / Call | Actual Output | Verdict / Defect ID |
|---|---|---|---|---|
| **P4a** | `"at approximately 41.4, -70.0"` | `scan_coordinates("at approximately 41.4, -70.0")` | `[{"representation": "signed", "snippet": "at approximately 41.4, -70.0", "span": [0, 28]}]` | **K4-CG-08** |
| **P4b** | `desc="Exact position 41.4, -70.0"`, `base_rec["precision"]="approx"` | `check_no_new_coordinates(mk(desc="Exact position 41.4, -70.0"), base_rec)` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-08** |
| **P4c** | `notes="Catalogue: 41.4, -70.0 +/- 50km"` | `check_no_new_coordinates(mk(notes="Catalogue: 41.4, -70.0 +/- 50km"), base_rec)` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-08** |

**Defect Detail — K4-CG-08 (MEDIUM):**
- **Root Cause:** `scan_coordinates` returns only `{"representation", "snippet", "span"}`; it swallows uncertainty cues (`"approximately"`, `"around"`, `"~"`) inside `_PHRASE_RE` without recording an uncertainty/precision field, and `check_no_new_coordinates` / `quality_gate.py` never read `record.get("precision")` (`"approx"` vs `"exact"`). As a result, claiming `"Exact position"` for an `"approx"` catalogue record passes silently.
- **Proposed Fix:** Emit an additive `"uncertainty": "approximate" | "unspecified"` (and optional precision/decimal-place metadata) on `scan_coordinates` hits, and flag in `quality_gate.py` when text asserts `"exact"` coordinates for a record marked `precision == "approx"`.

---

### Probe 5: Null / Missing Coordinates

| Probe | Input | Command / Call | Actual Output | Verdict / Defect ID |
|---|---|---|---|---|
| **P5a** | `record={"name":"NoCoord","lat":None,"lon":None}`, `desc="Sank."` | `check_no_new_coordinates(mk(desc="Sank."), {"name":"NoCoord","lat":None,"lon":None})` | `{"ok": true, "errors": [], "flags": []}` | SAFE |
| **P5b** | `record={"name":"NoCoord","lat":None,"lon":None}`, `desc="At 41.4, -70.0"` | `check_no_new_coordinates(mk(desc="At 41.4, -70.0"), {"name":"NoCoord","lat":None,"lon":None})` | `{"ok": false, "errors": ["new_coordinate_in_text"], "flags": []}` | SAFE |
| **P5c** | `record={"name":"NullIsland","lat":0,"lon":0}`, `desc="At 41.4, -70.0"` | `check_no_new_coordinates(mk(desc="At 41.4, -70.0"), {"name":"NullIsland","lat":0,"lon":0})` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-01** |
| **P5d** | `record={"name":"LowInt","lat":1,"lon":2}`, `desc="At 41.4, -70.0"` | `check_no_new_coordinates(mk(desc="At 41.4, -70.0"), {"name":"LowInt","lat":1,"lon":2})` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-01** |
| **P5e** | `record={"name":"Unk","lat":"Unknown","lon":"Unknown"}`, `desc="At 41.4, -70.0"` | `check_no_new_coordinates(mk(desc="At 41.4, -70.0"), {"name":"Unk","lat":"Unknown","lon":"Unknown"})` | `{"ok": false, "errors": ["new_coordinate_in_text"], "flags": []}` | SAFE |
| **P5f** | `parsed=None, record=None` | `check_no_new_coordinates(None, None)` | `{"ok": true, "errors": [], "flags": []}` | SAFE |
| **P5g** | `suggested={"location_context":{"value":None,"evidence":None}}` | `check_no_new_coordinates(mk(suggested={"location_context":{"value":None,"evidence":None}}), base_rec)` | `{"ok": true, "errors": [], "flags": []}` | SAFE |

Note on **P5c / P5d**: These are triggered by the same `K4-CG-01` substring check (`"0"` in `"At 41.4, -70.0"` and `"1"` in `"At 41.4, -70.0"`), so any equator (`lat=0`), prime meridian (`lon=0`), or single-digit integer coordinate record silently passes arbitrary unrelated coordinates that contain digit `0`, `1`, `2`, etc.

---

### Probe 6: String-Typed Coordinates

| Probe | Input | Command / Call | Actual Output | Verdict / Defect ID |
|---|---|---|---|---|
| **P6a** | `record={"name":"Str","lat":"41.4","lon":"-70.0"}`, `desc="At 41.4, -70.0"` | `check_no_new_coordinates(mk(desc="At 41.4, -70.0"), {"name":"Str","lat":"41.4","lon":"-70.0"})` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | SAFE |
| **P6b** | `record={"name":"DMS","lat":"25°34'S","lon":"32°58'E"}`, `desc="At -25.58, 32.98"` | `check_no_new_coordinates(mk(desc="At -25.58, 32.98"), {"name":"DMS","lat":"25°34'S","lon":"32°58'E"})` | `{"ok": false, "errors": ["new_coordinate_in_text"], "flags": []}` | **K4-CG-06** |
| **P6c** | `"latitude: 59.89, longitude: -1.34"` | `scan_coordinates("latitude: 59.89, longitude: -1.34")` | `[]` | **K4-CG-04** |
| **P6d** | `"lat=59.89, lon=-1.34"` | `scan_coordinates("lat=59.89, lon=-1.34")` | `[]` | **K4-CG-04** |
| **P6e** | `'25°34\'12"S 32°58\'10"E'` | `scan_coordinates('25°34\'12"S 32°58\'10"E')` | `[{"representation": "dms", "snippet": "25°34'12", "span": [0, 8]}, {"representation": "dms", "snippet": "32°58'10", "span": [11, 19]}]` | **K4-CG-05** |
| **P6f** | `desc='At 25°34\'12"S 32°58\'10"E'`, `record={"lat":-25.57,"lon":32.97}` | `check_no_new_coordinates(mk(desc='At 25°34\'12"S 32°58\'10"E'), {"lat":-25.57,"lon":32.97})` | `{"ok": false, "errors": ["new_coordinate_in_text"], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-05** |
| **P6g** | `suggested={"location_context":{"value":59.89,"evidence":"Catalogue"}}` | `check_no_new_coordinates(mk(suggested={"location_context":{"value":59.89,"evidence":"Catalogue"}}), base_rec)` | `{"ok": true, "errors": [], "flags": []}` | SAFE (single scalar without coord key/label is ambiguous) |
| **P6h** | `record={"lat":"nan","lon":"inf"}`, `desc="At 41.4, -70.0"` | `check_no_new_coordinates(mk(desc="At 41.4, -70.0"), {"lat":"nan","lon":"inf"})` | `{"ok": false, "errors": ["new_coordinate_in_text"], "flags": []}` | SAFE on text rejection (though `nan`/`inf` entered `refs`; see **K4-CG-02**) |
| **X5** | `"N59.89, W1.34"` | `scan_coordinates("N59.89, W1.34")` | `[]` | **K4-CG-04** |
| **X6** | `desc="lat: 59.89, lon: -1.34"` vs `base_rec` | `check_no_new_coordinates(mk(desc="lat: 59.89, lon: -1.34"), base_rec)` | `{"ok": true, "errors": [], "flags": []}` | **K4-CG-04** |
| **A3** | `suggested={"location_context":{"value":"lat: 59.89, lon: -1.34","evidence":"Catalogue"}}` | `check_no_new_coordinates(...)` | `{"ok": true, "errors": [], "flags": []}` | **K4-CG-04** |
| **A5** | `'25°34\'12″S 32°58\'10″E'` | `scan_coordinates('25°34\'12″S 32°58\'10″E')` | `[{"representation": "dms", "snippet": "25°34'12", "span": [0, 8]}, {"representation": "dms", "snippet": "32°58'10", "span": [11, 19]}]` | **K4-CG-05** |

**Defect Detail — K4-CG-05 (MEDIUM):**
- **Root Cause:** `_DMS_DEG_RE` (`coordinate_guard.py:66–69`) and `_decimal_values` (`lines 212–215`) allow `['´′]` after minutes/seconds, not `"` or `″`. The trailing `"S` / `″S` is left outside the match, so `_decimal_values` returns `+25.57` instead of `-25.57` and rejects the latitude as a new coordinate.
- **Proposed Fix:** Extend the seconds-closing character class to `["″'´′]?` (with optional fractional seconds) and allow `\s*([NSEW])?` in both `_DMS_DEG_RE` and `_decimal_values`.

**Defect Detail — K4-CG-06 (MEDIUM):**
- **Root Cause:** `_catalogue_refs` (`coordinate_guard.py:182–187`) only attempts `float(v.strip())`. DMS or NSEW-suffixed string values in `record` raise `ValueError` and are skipped, leaving `refs=[]`.
- **Proposed Fix:** When `float()` raises `ValueError` on a string `record[key]`, parse via `_decimal_values(v)` before giving up.

---

### Probe 7: Boundary Values (Exactly `90`, `-90`, `180`, `-180`)

| Probe | Input | Command / Call | Actual Output | Verdict / Defect ID |
|---|---|---|---|---|
| **P7a** | `"At 90, 180"` | `scan_coordinates("At 90, 180")` | `[]` | **K4-CG-04** |
| **P7b** | `"At -90, -180"` | `scan_coordinates("At -90, -180")` | `[]` | **K4-CG-04** |
| **P7c** | `"At 90.0, 180.0"` | `scan_coordinates("At 90.0, 180.0")` | `[{"representation": "decimal", "snippet": "At 90.0, 180.0", "span": [0, 14]}]` | SAFE |
| **P7d** | `"At -90.0, -180.0"` | `scan_coordinates("At -90.0, -180.0")` | `[{"representation": "signed", "snippet": "At -90.0, -180.0", "span": [0, 16]}]` | SAFE |
| **P7e** | `record=(90.0, 180.0)`, `desc="At 90.05, 180.05"` (off-planet!) | `check_no_new_coordinates(mk(desc="At 90.05, 180.05"), {"lat":90.0,"lon":180.0})` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-02** |
| **P7f** | `record=(-90.0, -180.0)`, `desc="At -90.05, -180.05"` | `check_no_new_coordinates(mk(desc="At -90.05, -180.05"), {"lat":-90.0,"lon":-180.0})` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-02** |
| **P7g** | `record=(10.0, 180.0)`, `desc="At 10.0, -180.0"` | `check_no_new_coordinates(mk(desc="At 10.0, -180.0"), {"lat":10.0,"lon":180.0})` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | Masked by **K4-CG-01** (`"10.0"` / `"180.0"` substring) |
| **P7h** | `record=(90, 180)`, `desc="At 90.0, 180.0"` | `check_no_new_coordinates(mk(desc="At 90.0, 180.0"), {"lat":90,"lon":180})` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | SAFE |
| **P7i** | `record=(90, 180)`, `desc="At 90, 180"` | `check_no_new_coordinates(mk(desc="At 90, 180"), {"lat":90,"lon":180})` | `{"ok": true, "errors": [], "flags": []}` | **K4-CG-04** |
| **A1** | `record=(10.1234, 179.99)`, `desc="At 10.12, -179.95"` | `check_no_new_coordinates(mk(desc="At 10.12, -179.95"), {"lat":10.1234,"lon":179.99})` | `{"ok": false, "errors": ["new_coordinate_in_text"], "flags": []}` | **K4-CG-09** |
| **A2** | `record=(10.1234, 179.99)`, `desc="At 80.00, -179.99"` | `check_no_new_coordinates(mk(desc="At 80.00, -179.99"), {"lat":10.1234,"lon":179.99})` | `{"ok": true, "errors": [], "flags": ["coordinate_echo_in_text"]}` | **K4-CG-01** |

**Defect Detail — K4-CG-09 (LOW):**
- **Root Cause:** `_is_echo` compares `abs(v - r) <= tol` linearly without modular `360°` longitude wrap-around (`min(abs(v - r), 360 - abs(v - r))`), so wrapped longitudes across `±180°` (delta `0.06°`) are rejected whenever not accidentally masked by substring matching.
- **Proposed Fix:** Compute longitude delta as `abs((v - r + 180.0) % 360.0 - 180.0) <= tol` once `lon` is tracked separately from `lat` (`K4-CG-03`).

---

### Cross-Layer Probe: `quality_gate.py` Validation Handling

| Probe | Input | Command / Call | Actual Output | Verdict / Defect ID |
|---|---|---|---|---|
| **A6** | `validation={"ok": False, "errors": [], "flags": ["coordinate_guard_unavailable"]}` | `evaluate_enrichment({}, {}, None, None, {"ok": False, "errors": [], "flags": ["coordinate_guard_unavailable"]})` | `{"findings": [], "scores": {"factual_confidence": 0.1, "provenance_quality": 0.5, "evidence_support": 0.7, "overall": 0.4}, "decision": "APPROVED_FOR_HUMAN_REVIEW", "decision_reason": "APPROVED_FOR_HUMAN_REVIEW: no defects found"}` | **K4-CG-10** |

**Defect Detail — K4-CG-10 (MEDIUM):**
- **Root Cause:** `evaluate_enrichment` (`quality_gate.py:177–182`) checks only `if validation and validation.get("errors"):`, ignoring `validation.get("flags")` and `validation.get("ok") is False`. Notice `factual_confidence` drops to `0.1` (`line 227`), yet `decision` stays `APPROVED_FOR_HUMAN_REVIEW`.
- **Proposed Fix:** Emit a `critical` finding when `validation.get("ok") is False` (even if `errors` is empty) or when blocking flags (`coordinate_guard_unavailable`, `evidence_auditor_unavailable`) are present.

---

## 5. Safe Probes Summary

The following probes behaved as expected with no defects observed:
- **P1a, P1d, P1e, P1f, P1g, P1l:** Decimal, signed, DMS, and space-separated keyword out-of-range strings (`lat 95`, `lon 185`, `95.0, 185.0`, `-90.5, 185.0`, `91°00'N, 185°00'E`, `90.1N, 180.1E`) are scanned; `95.0, 185.0` is rejected against a valid record.
- **P2c:** Perturbation exceeding `ECHO_TOLERANCE_DEG` (`41.51, -70.11`, Δ=0.11°) is rejected with `new_coordinate_in_text`.
- **P5a, P5b, P5e, P5f, P5g:** Null/missing/`"Unknown"` record coords, `None` parsed/record arguments, and `None` suggested values/evidence do not crash and reject coordinates introduced in text.
- **P6a, P6g:** String-typed decimal record coords (`"41.4"`, `"-70.0"`) parse cleanly; scalar non-coordinate floats without coordinate keys are not false-flagged.
- **P7c, P7d, P7h:** Decimal boundary values (`90.0, 180.0`, `-90.0, -180.0`) scan accurately and pass as echoes for `(90, 180)`.
- **X4, X13:** DMS with space before hemisphere (`25° 34' S 32° 58' E`) scans; `suggested_fields.geo_point` with coordinate value rejects via `coordinate_in_suggested_field`.

---

## 6. Prioritized Remediation Plan

1. **Fix `_is_echo` and `_catalogue_refs` (`K4-CG-01`, `K4-CG-03`, `K4-CG-09`):** Remove raw substring `f in snippet`; separate `lat_refs` and `lon_refs` with pairwise/hemisphere-aware matching; tighten `ECHO_TOLERANCE_DEG` or pass `perturbation` so altered lat/lon echoes reject; apply `mod 360°` longitude delta at `±180°`.
2. **Add coordinate bounds & type validation (`K4-CG-02`, `K4-CG-06`):** Reject `bool`, non-finite numbers, `|lat| > 90`, and `|lon| > 180` in both `record` and `parsed`; parse DMS string record coords via `_decimal_values` fallback.
3. **Close scanner & key-backstop bypasses (`K4-CG-04`, `K4-CG-05`):** Support `:`/`=` in `_KW_RE`, integer pairs in `_PHRASE_RE`, prefix `[NSEW]`, `"`/`″` seconds in `_DMS_DEG_RE`, and `lng`/`long` in `_COORD_KEY_RE`.
4. **Harden `quality_gate.py` & cross-field geo/precision checks (`K4-CG-07`, `K4-CG-08`, `K4-CG-10`):** Reject on `validation["ok"] is False` / blocking flags; add sea-vs-coordinate bounding-box plausibility check; track uncertainty/precision metadata.
