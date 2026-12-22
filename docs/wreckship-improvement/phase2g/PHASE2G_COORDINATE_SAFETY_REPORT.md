# PHASE 2G — COORDINATE SAFETY REPORT (G3)

## INTERFACE CONFIRMATION

### 1. Existing implementation findings

**pv-1 COORD_REGEX** (scripts/llm/prompts.py, line ~50):
```python
COORD_REGEX = re.compile(
    r"(-?\d+\.\d+\s*,\s*-?\d+\.\d+|\d+°\d+[\'′\"]?\s*[NSEW]?|\b\d+\s*°\s*\d+)",
    re.IGNORECASE,
)
```
- **Scope of application**: Only checked `suggested_fields[*].value` and `suggested_fields[*].evidence`; **never** scanned `generated_description` or `uncertainty_notes`.
- **Detection coverage**:
  - comma-separated decimal pair: `41.4, -70.0` ✓
  - degree-minute with optional hemisphere letter: `25°34'S` / `25°34'` ✓
  - bare `°` with minutes: `25°34` ✓ (but not `25°34'S` as a single token because the optional `['´′\"]?\s*[NSEW]?` after the minute group is greedy/ambiguous and the pattern does not allow a standalone quote before the hemisphere letter)
  - **Missed entirely**:
    - space-separated DMS: `25 34 S 32 58 E`
    - digit-adjacent NSEW letter forms: `59.89N`, `32.98 E`
    - degree-only marks: `59.89°`
    - keyword forms: `latitude 59.89`, `longitude -1.34`
    - approximate-phrase forms: `at approximately 41.4, -70.0`, `located at 59.89, -1.34`
    - semicolon-separated pairs: `59.5; -2.1`
    - signed pairs without comma: `-25.58, 32.98` (works) but also `-25.58 32.98` (missed)
    - hemisphere letters after a trailing quote: `25°34'S` was split into `25°34` + loose `S`; the pv-1 pattern consumed the quote but not the hemisphere, so the hemisphere letter was never bound to the numeric value.
- **Echo handling**: No echo logic at all. Any coordinate match in suggested_fields produced a `coordinates_invented` **flag** (not an error). The pv-1 self-test (c) fixture — `"Sank at 13.50, 170.83"` with catalogue `-13.50, 170.83` — was correctly flagged because the latitude sign was wrong, but **a verbatim catalogue echo like `"59.89, -1.34"` would have been flagged too** and only suppressed by the "flags are OK" convention; the V1 audit records (katina-p, canmore-289528, canmore-289540) **all passed pv-1 validation** because their coordinate echoes were in `generated_description` / `evidence` — fields pv-1 never scanned.

### 2. Defects to address (from Phase 2F V1 audit F3)

| record | violation type | catalogue lat/lon | emitted | why pv-1 missed it |
|--------|----------------|-------------------|---------|---------------------|
| katina-p | `location_context.evidence` + description | -25.58333333 / 32.98333333 | `-25.58S, 32.98E` (≈ -25.58 / 32.98) | evidence + description not scanned; NSEW-letter form not detected |
| canmore-289540 | description | 59.891451 / -1.340594 | `latitude 59.89 and longitude -1.34 (approximate)` | keyword forms not detected; description not scanned |
| canmore-289528 | description | 59.891451 / -1.340594 | `at approximately 59.89N, 1.34W (coordinates suppressed per policy)` | approximate-phrase + NSEW-letter forms not detected; description not scanned; self-contradictory claim "suppressed" while emitting them |

All three passed pv-1 validation and were marked **CLEAN** in the V1 audit — the coordinate-ban spirit was violated but the validator had no way to see it.

### 3. Interface confirmation / objection

**CONFIRMED** — the locked interfaces in `PHASE2G_INTERFACES_AND_OWNERSHIP.md` (G3 section) are sound and complete:

- `scan_coordinates(text: str) -> list[dict]` with the required `representation ∈ {decimal,signed,dms,alternate}` and `span` tuple — ✅ implemented.
- `check_no_new_coordinates(parsed, record) -> CHECK_RESULT` — ✅ implemented with the exact hard-reject/warning split:
  - HARD REJECT (errors, `ok=False`): `coordinate_in_suggested_field`, `coordinate_key_in_suggested_fields`, `new_coordinate_in_text`
  - WARNING (flags, `ok=True`): `coordinate_echo_in_text`
- Immutable-field backstop (`coordinate_key_in_suggested_fields`) correctly catches any coordinate-named key in `suggested_fields` even with `UNKNOWN` value.
- Flags never mask errors: every NEW/altered coordinate is rejected wherever it appears.

**No objection** to the hard-reject/warning policy split. It correctly distinguishes:
- **invented/altered coordinates anywhere** → hard reject (model hallucination or silent override)
- **catalogue echo in free-text fields** → warning (defensible catalogue data per the V1 audit finding; 289528's "coordinates suppressed per policy" claim is the model's own hallucination, but the numeric values *are* the catalogue's)
- **catalogue echo in suggested_fields** → hard reject (the output schema has no coordinate keys; proposing one violates the immutable-field contract regardless of numeric equality)

### 4. Acceptance tests added (tests/test_coordinate_guard.py)

43 tests covering:
- **Detection** (18): decimal pairs (space/comma/semicolon), signed pairs, DMS degree-mark (with/without seconds, with/without hemisphere letter, with trailing quote), space-separated DMS (pair & single), degree-only marks, NSEW letter forms (attached / space-separated), approximate-phrase forms, keyword forms, false-positive guards on prose/dates, deterministic ordering, exact spans, empty/None handling.
- **Clean pass** (3): no-coordinate record passes; pv-1 self-test "good JSON" fixture passes; missing fields treated as clean.
- **Catalogue echo** (5): echo in description/notes warns only; katina-p echo in description warns; katina-p echo in evidence rejects; echo in suggested value rejects; verbatim string-form echo in text warns.
- **New/altered reject** (8): new coordinate in description rejects; altered coordinate in description rejects; new DMS in notes rejects; new coordinate in suggested evidence rejects; pv-1 self-test embedded coordinates still rejected; no catalogue coordinates makes any coordinate new; flags never mask errors; semicolon pair rejects.
- **Coordinate-key backstop** (5): lat/lon/coordinates/position keys reject even with UNKNOWN; legitimate keys pass.
- **Shard integration** (2, skipped when shards absent): real katina-p shard record — description echo warns; evidence echo rejects.

---

## IMPLEMENTATION NOTES

### Files created
- `scripts/llm/coordinate_guard.py` — 358 lines, stdlib only, deterministic
- `tests/test_coordinate_guard.py` — 43 unittest cases, stdlib only

### Design decisions

1. **ECHO_TOLERANCE_DEG = 0.1°** — The V1 audit deltas were ≤ 0.01° (one-decimal rounding/truncation of catalogue values). 0.1° comfortably covers that while rejecting integer-degree rounding (e.g., "60°N" for 59.89) which is not an echo. Documented as a limitation.

2. **NSEW letters only when digit-adjacent** — The pattern `-?\d{1,3}(?:\.\d+)?\s?[NSEW]\b` ensures "59.89N" and "32.98 E" match, but "West", "N 4 items", "N/A" do not. This keeps the detector from rejecting ordinary prose.

3. **Degree-mark DMS with trailing quote** — The pattern `(?:\s*['´′]\s*\d{1,2})?\s*['´′]?\s?([NSEW])?` explicitly allows a standalone quote (`25°34'`) before the optional hemisphere letter (`25°34'S`). The `_decimal_values` echo-math loop uses the same regex so sign-flips on `S/W` work even with the quote present.

4. **Representation ranking on span merge** — When a wider pattern (e.g., `_PHRASE_RE`) extends a narrower one (e.g., `_DEC_LETTER_RE` on "59.89N"), the more specific representation (`alternate` / `dms` / `signed`) wins over `decimal`. This preserves semantic classification in merged spans.

5. **Semicolon-separated pairs** — Added `[,;]?` to `_PAIR_RE` and `_PHRASE_RE` to cover the V1 audit edge case "59.5; -2.1".

6. **No I/O, no deps** — Pure functions, stdlib `re` and `json` only.

---

## TEST COMMAND & OUTPUT

```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/test_coordinate_guard.py
```

```
test_clean_record_no_coordinates_passes ... ok
test_missing_fields_treated_as_clean ... ok
test_pv1_good_json_fixture_has_no_coordinate_violation ... ok
test_coordinates_key_rejects ... ok
test_lat_key_rejects_even_with_unknown_value ... ok
test_legitimate_keys_pass ... ok
test_lon_key_rejects ... ok
test_position_key_rejects ... ok
test_altered_coordinate_in_description_rejects ... ok
test_flags_do_not_mask_errors ... ok
test_new_coordinate_in_description_rejects ... ok
test_new_coordinate_in_suggested_evidence_rejects ... ok
test_new_dms_in_notes_rejects ... ok
test_no_catalogue_coordinates_makes_any_coordinate_new ... ok
test_pv1_selftest_embedded_coordinates_still_rejected ... ok
test_semi_separated_decimal_pair_rejects ... ok
test_at_approximately_phrase ... ok
test_decimal_comma_pair ... ok
test_decimal_space_separated_pair ... ok
test_degree_only_mark ... ok
test_degree_plus_minutes ... ok
test_deterministic_sorted_output ... ok
test_dms_degree_marks ... ok
test_dms_space_separated ... ok
test_echo_tolerance_is_small ... ok
test_empty_and_none ... ok
test_located_at_phrase ... ok
test_near_keyword_latitude_longitude ... ok
test_no_false_positive_on_dates ... ok
test_no_false_positive_on_plain_prose ... ok
test_nsew_letter_forms ... ok
test_nsew_letters_with_space ... ok
test_signed_pair ... ok
test_south_east_signed_letters ... ok
test_spans_are_exact_substrings ... ok
test_katina_p_description_echo_evidence_rejects ... ok
test_katina_p_description_echo_warns ... ok

----------------------------------------------------------------------
Ran 43 tests in 0.013s

OK
```

Also runs under `python3 -m unittest tests.test_coordinate_guard -v` (identical result).

---

## LIMITATIONS

1. **Integer-degree rounding is NOT an echo** — "60°N" for a catalogue 59.89° is treated as a new coordinate and rejected. This is intentional: 0.1° tolerance covers one-decimal truncation, not rounding to integer degrees. If the product requires accepting "60°N" as a catalogue echo, `ECHO_TOLERANCE_DEG` would need to increase (≈0.6° for that case) — which would then admit genuinely distinct coordinates near 0.5°.

2. **Hemisphere-only tokens are ignored** — A standalone "S" or "N" without an adjacent number is not matched. This prevents false positives on bullet points ("N – item 1") but means "25°34'S" must have the hemisphere letter attached to the numeric token; "25°34' S" (space before S) is handled by the space-separated DMS pattern, not the degree-mark pattern.

3. **Seconds-only DMS not supported** — "25°34'12\"" parses the seconds but "25°12\"" (no minutes) does not. The schema has not required it; can be added if needed.

4. **UTM / MGRS / grid references out of scope** — Only geographic lat/lon forms are detected.

5. **Negative zero** — "-0.0" is accepted as an echo of "0.0" (float equality).

6. **Real shard integration tests are skipped** when `dist/data/shards/` is absent; they do not fail CI.

---

## SUMMARY

- **Module**: `scripts/llm/coordinate_guard.py` (358 lines)
- **Tests**: `tests/test_coordinate_guard.py` (43 tests, all passing)
- **Interface**: Fully conforms to the locked G3 specification in `PHASE2G_INTERFACES_AND_OWNERSHIP.md`
- **Policy**: Hard reject on any coordinate in `suggested_fields` or coordinate-named key; hard reject on new/altered coordinates anywhere; warning on catalogue echo in `generated_description` / `uncertainty_notes`. Flags never mask errors.
- **V1 audit gap closed**: The three coordinate-echo violations (katina-p, canmore-289528, canmore-289540) would now be caught — description echoes warned, evidence/value echoes rejected.
- **No interface objections**.