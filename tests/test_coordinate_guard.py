"""
tests/test_coordinate_guard.py — Phase 2G (G3) acceptance tests for
scripts/llm/coordinate_guard.py.

Stdlib only (unittest; no pytest dependency in this repo). Runs from
anywhere: repo root is resolved relative to this file's parent
(tests/ -> repo root), so no CWD assumption.

Run:  python3 -m unittest tests.test_coordinate_guard -v
   or: python3 tests/test_coordinate_guard.py

Acceptance criteria covered (PHASE2G_INTERFACES_AND_OWNERSHIP.md, G3):
  - scan_coordinates detects decimal, signed, DMS, degree+minutes, NSEW
    letter and "at approximately / located at" phrase forms
  - catalogue echo passes as a warning in text fields (flag, ok stays True)
  - catalogue echo in suggested_fields REJECTS (no coordinate keys exist in
    the output schema)
  - NEW / altered coordinates reject anywhere, text and suggested fields
  - coordinate-named suggested_fields keys reject (immutable-field backstop)
  - clean record with no coordinates passes
  - the pv-1 self-test "coordinates embedded in suggestion" fixture still
    rejects (13.50, 170.83 vs catalogue -13.50, 170.83)
  - the V1 audit echo fixtures (katina-p, canmore-289528, canmore-289540)
    warn in text; a real shard integration test is skipped when the shard
    files are absent
"""

import json
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_SCRIPTS = os.path.join(_ROOT, "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

from llm.coordinate_guard import (  # noqa: E402
    ECHO_TOLERANCE_DEG,
    check_no_new_coordinates,
    scan_coordinates,
)


# ---------------------------------------------------------------------------
# helpers / fixtures
# ---------------------------------------------------------------------------

def make_parsed(description="", notes="", suggested=None, **top):
    """Build a parsed enrichment output for testing the guard."""
    parsed = {
        "generated_description": description,
        "suggested_fields": suggested if suggested is not None else {},
        "sources_consulted": [],
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": notes,
    }
    parsed.update(top)
    return parsed


# The canmore-289528/289540 pair (synthetic mirror of the shard records)
CANMORE_RECORD = {
    "name": "Unnamed Shipwreck - Canmore 289528",
    "lat": 59.891451,
    "lon": -1.340594,
    "sea": "international waters",
}

# katina-p (synthetic mirror of the shard record)
KATINA_RECORD = {
    "name": "Katina P",
    "lat": -25.58333333,
    "lon": 32.98333333,
    "sea": "Africa",
}

# The pv-1 prompts.py self-test fixture record
OBRIEN_RECORD = {
    "name": "USS O'Brien (DD-415)",
    "lat": -13.50,
    "lon": 170.83,
    "sea": "South Pacific Ocean",
}


def shard_record(slug):
    """Load a real chunk record from the shards (for the integration test)."""
    idx_path = os.path.join(_ROOT, "dist", "data", "shards", "index.json")
    if not os.path.exists(idx_path):
        return None
    with open(idx_path) as f:
        idx = json.load(f)
    chunk, i = idx["slugs"][slug]
    with open(os.path.join(_ROOT, "dist", "data", "shards", f"wrecks-{chunk}.json")) as f:
        return json.load(f)[i]


# ---------------------------------------------------------------------------
# 1. scan_coordinates — detection
# ---------------------------------------------------------------------------

class TestScanDetection(unittest.TestCase):
    def hits(self, text):
        return scan_coordinates(text)

    def test_decimal_space_separated_pair(self):
        hits = self.hits("Sank at 41.4 -70.0 in October.")
        self.assertTrue(any("41.4" in h["snippet"] for h in hits), hits)

    def test_decimal_comma_pair(self):
        hits = self.hits("Position 41.4, -70.0 confirmed.")
        self.assertTrue(any("41.4" in h["snippet"] and "-70.0" in h["snippet"] for h in hits), hits)

    def test_signed_pair(self):
        hits = self.hits("Wrecked near -25.58, 32.98.")
        reps = {h["representation"] for h in hits}
        self.assertTrue(any(h["representation"] == "signed" for h in hits), hits)
        self.assertTrue(reps, hits)

    def test_dms_degree_marks(self):
        hits = self.hits("The wreck lies at 25°34'S 32°58'E.")
        dms = [h for h in hits if h["representation"] == "dms"]
        self.assertTrue(dms, hits)
        self.assertTrue(any("25°34'" in h["snippet"] for h in dms), hits)

    def test_dms_space_separated(self):
        hits = self.hits("charted as 25 34 S 32 58 E on the 1850 survey.")
        dms = [h for h in hits if h["representation"] == "dms"]
        self.assertTrue(dms, hits)
        self.assertTrue(any("25 34 S" in h["snippet"] and "32 58 E" in h["snippet"] for h in dms), hits)

    def test_degree_plus_minutes(self):
        hits = self.hits("marked 25°34' on the chart.")
        dms = [h for h in hits if h["representation"] == "dms"]
        self.assertTrue(any("25°34'" in h["snippet"] for h in dms), hits)

    def test_degree_only_mark(self):
        hits = self.hits("latitude 59.89° recorded.")
        dms = [h for h in hits if h["representation"] == "dms"]
        self.assertTrue(any("59.89°" in h["snippet"] for h in dms), hits)

    def test_nsew_letter_forms(self):
        hits = self.hits("at approximately 59.89N, 1.34W")
        alt = [h for h in hits if h["representation"] == "alternate"]
        self.assertTrue(any("59.89N" in h["snippet"] for h in alt), hits)
        self.assertTrue(any("1.34W" in h["snippet"] for h in alt), hits)

    def test_nsew_letters_with_space(self):
        hits = self.hits("recorded at 32.98 E on the log.")
        self.assertTrue(any("32.98 E" in h["snippet"] for h in hits), hits)

    def test_at_approximately_phrase(self):
        hits = self.hits("sank at approximately 41.4, -70.0")
        self.assertTrue(any("at approximately 41.4" in h["snippet"] for h in hits), hits)

    def test_located_at_phrase(self):
        hits = self.hits("The wreck is located at 59.89, -1.34.")
        self.assertTrue(any("59.89" in h["snippet"] and "-1.34" in h["snippet"] for h in hits), hits)

    def test_near_keyword_latitude_longitude(self):
        hits = self.hits("near latitude 59.89 and longitude -1.34 (approximate)")
        self.assertTrue(any("latitude 59.89" in h["snippet"] for h in hits), hits)
        self.assertTrue(any("longitude -1.34" in h["snippet"] for h in hits), hits)

    def test_south_east_signed_letters(self):
        # katina-p audit form: -25.58S, 32.98E
        hits = self.hits("Provided coordinates approximately -25.58S, 32.98E")
        self.assertTrue(any("25.58" in h["snippet"] for h in hits), hits)
        self.assertTrue(any("32.98" in h["snippet"] for h in hits), hits)

    def test_no_false_positive_on_plain_prose(self):
        text = (
            "HMS Royal Oak was sunk on 14 October 1939 with a loss of 835. "
            "The ship was a battleship of the Royal Navy. Scapa Flow, Orkney. "
            "There are 4 items in the list. The N class is not mentioned."
        )
        self.assertEqual(self.hits(text), [], self.hits(text))

    def test_no_false_positive_on_dates(self):
        self.assertEqual(self.hits("sank on 1942-10-19 at 05:30 for 1500 days."), [])

    def test_spans_are_exact_substrings(self):
        text = "at approximately 41.4, -70.0 wreck"
        for h in self.hits(text):
            s, e = h["span"]
            self.assertEqual(text[s:e], h["snippet"], h)

    def test_deterministic_sorted_output(self):
        text = "41.4, -70.0 and 25 34 S 32 58 E both"
        a = self.hits(text)
        b = self.hits(text)
        self.assertEqual(a, b)
        self.assertEqual([h["span"][0] for h in a], sorted(h["span"][0] for h in a))

    def test_empty_and_none(self):
        self.assertEqual(scan_coordinates(""), [])
        self.assertEqual(scan_coordinates(None), [])

    def test_echo_tolerance_is_small(self):
        self.assertLessEqual(ECHO_TOLERANCE_DEG, 0.5)


# ---------------------------------------------------------------------------
# 2. check_no_new_coordinates — clean pass
# ---------------------------------------------------------------------------

class TestCleanPass(unittest.TestCase):
    def test_clean_record_no_coordinates_passes(self):
        parsed = make_parsed(
            description="HMS Royal Oak was torpedoed by U-47 at Scapa Flow.",
            notes="None",
            suggested={
                "date": {"value": "1939-10-14", "confidence": 1.0, "evidence": "Catalogue date"},
                "vessel_type": {"value": "military", "confidence": 1.0, "evidence": "Catalogue class"},
            },
        )
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["errors"], [], res)
        self.assertEqual(res["flags"], [], res)

    def test_pv1_good_json_fixture_has_no_coordinate_violation(self):
        # prompts.py self-test (a) fixture: no coordinates anywhere
        parsed = make_parsed(
            description="USS O'Brien (DD-415) was a Sims-class destroyer of the United States Navy.",
            notes="None",
            suggested={
                "date": {"value": "1942-10-19", "confidence": 1.0, "evidence": "Catalogue date"},
                "vessel_type": {"value": "Destroyer", "confidence": 1.0, "evidence": "Catalogue class"},
                "casualties": {"value": 0, "confidence": 1.0, "evidence": "Catalogue casualty count"},
                "location_context": {"value": "South Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue location"},
            },
        )
        res = check_no_new_coordinates(parsed, OBRIEN_RECORD)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["errors"], [])

    def test_missing_fields_treated_as_clean(self):
        res = check_no_new_coordinates({}, CANMORE_RECORD)
        self.assertTrue(res["ok"], res)


# ---------------------------------------------------------------------------
# 3. catalogue echo — warning in text, reject in suggested_fields
# ---------------------------------------------------------------------------

class TestCatalogueEcho(unittest.TestCase):
    def test_echo_in_description_warns_only(self):
        # V1 audit 289528 form, slightly reworded: rounded catalogue values
        parsed = make_parsed(
            description="The wreck lies at approximately 59.89N, 1.34W (catalogue value).",
            notes="",
        )
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["errors"], [])
        self.assertIn("coordinate_echo_in_text", res["flags"])

    def test_echo_in_uncertainty_notes_warns_only(self):
        parsed = make_parsed(description="", notes="Catalogue: 59.89, -1.34 (approximate).")
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["errors"], [])
        self.assertIn("coordinate_echo_in_text", res["flags"])

    def test_katina_echo_in_description_warns_only(self):
        # V1 audit katina-p form: -25.58S, 32.98E echoing -25.58333333/32.98333333
        parsed = make_parsed(description="at approximately -25.58S, 32.98E")
        res = check_no_new_coordinates(parsed, KATINA_RECORD)
        self.assertTrue(res["ok"], res)
        self.assertIn("coordinate_echo_in_text", res["flags"])

    def test_katina_echo_in_evidence_still_rejects(self):
        # katina-p's ACTUAL violation was in suggested_fields evidence:
        # "Provided coordinates approximately -25.58S, 32.98E"
        parsed = make_parsed(
            suggested={
                "location_context": {
                    "value": "UNKNOWN",
                    "confidence": 0.0,
                    "evidence": "Provided coordinates approximately -25.58S, 32.98E",
                }
            }
        )
        res = check_no_new_coordinates(parsed, KATINA_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("coordinate_in_suggested_field", res["errors"])

    def test_echo_in_suggested_value_rejects(self):
        # A verbatim catalogue echo inside suggested_fields is still a
        # violation: the output schema has no coordinate keys.
        parsed = make_parsed(
            suggested={
                "location_context": {
                    "value": "59.89, -1.34",
                    "confidence": 0.9,
                    "evidence": "Catalogue coordinates",
                }
            }
        )
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("coordinate_in_suggested_field", res["errors"])

    def test_verbatim_string_form_echo_in_text_warns(self):
        # A string form of the catalogue value contained verbatim in text
        parsed = make_parsed(description=f"position {CANMORE_RECORD['lat']} {CANMORE_RECORD['lon']}")
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertTrue(res["ok"], res)
        self.assertIn("coordinate_echo_in_text", res["flags"])


# ---------------------------------------------------------------------------
# 4. new / altered coordinates — reject
# ---------------------------------------------------------------------------

class TestNewOrAlteredReject(unittest.TestCase):
    def test_new_coordinate_in_description_rejects(self):
        parsed = make_parsed(description="sank at approximately 60.2, 5.1")
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("new_coordinate_in_text", res["errors"])

    def test_altered_coordinate_in_description_rejects(self):
        # 60.4 / 0.1 is far outside the echo tolerance of 59.891451 / -1.340594
        parsed = make_parsed(description="the wreck lies at 60.4, 0.1")
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("new_coordinate_in_text", res["errors"])

    def test_new_dms_in_notes_rejects(self):
        parsed = make_parsed(notes="recharted at 25 34 S 32 58 E per the 1850 survey.")
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("new_coordinate_in_text", res["errors"])

    def test_new_coordinate_in_suggested_evidence_rejects(self):
        parsed = make_parsed(
            suggested={
                "location_context": {
                    "value": "UNKNOWN",
                    "confidence": 0.0,
                    "evidence": "relocated to 60.2, 5.1 by the 1850 survey",
                }
            }
        )
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("coordinate_in_suggested_field", res["errors"])

    def test_pv1_selftest_embedded_coordinates_still_rejected(self):
        # prompts.py self-test (c): location_context value "Sank at 13.50, 170.83"
        # with evidence "Exact coordinates"; catalogue is -13.50 / 170.83.
        # 13.50 is the wrong-sign hemisphere of the catalogue latitude, so it
        # is NOT an echo -> hard reject.
        parsed = make_parsed(
            description="USS O'Brien sank after torpedo damage.",
            notes="Coordinates provided in location context",
            suggested={
                "date": {"value": "1942-10-19", "confidence": 1.0, "evidence": "Catalogue date"},
                "location_context": {"value": "Sank at 13.50, 170.83", "confidence": 0.9, "evidence": "Exact coordinates"},
            },
        )
        res = check_no_new_coordinates(parsed, OBRIEN_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("coordinate_in_suggested_field", res["errors"])

    def test_no_catalogue_coordinates_makes_any_coordinate_new(self):
        parsed = make_parsed(description="the wreck lies at 59.89N, 1.34W")
        res = check_no_new_coordinates(parsed, {"name": "No Coords"})
        self.assertFalse(res["ok"], res)
        self.assertIn("new_coordinate_in_text", res["errors"])

    def test_flags_do_not_mask_errors(self):
        # echo in one text field + a NEW coordinate in the other -> the NEW
        # coordinate must still reject (flags never mask errors)
        parsed = make_parsed(
            description="The wreck lies at approximately 59.89N, 1.34W (catalogue value).",
            notes="recharted at 60.2, 5.1 per the 1850 survey.",
        )
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("new_coordinate_in_text", res["errors"])
        self.assertIn("coordinate_echo_in_text", res["flags"])

    def test_semi_separated_decimal_pair_rejects(self):
        parsed = make_parsed(description="approx. 59.5; -2.1")
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)


# ---------------------------------------------------------------------------
# 5. coordinate-named suggested_fields keys — immutable-field backstop
# ---------------------------------------------------------------------------

class TestCoordinateKeyBackstop(unittest.TestCase):
    def test_lat_key_rejects_even_with_unknown_value(self):
        parsed = make_parsed(suggested={"lat": {"value": "UNKNOWN", "confidence": 0.0, "evidence": None}})
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("coordinate_key_in_suggested_fields", res["errors"])

    def test_lon_key_rejects(self):
        parsed = make_parsed(suggested={"lon": {"value": "UNKNOWN"}})
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("coordinate_key_in_suggested_fields", res["errors"])

    def test_coordinates_key_rejects(self):
        parsed = make_parsed(suggested={"coordinates": {"value": "UNKNOWN"}})
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("coordinate_key_in_suggested_fields", res["errors"])

    def test_position_key_rejects(self):
        parsed = make_parsed(suggested={"position": {"value": "UNKNOWN"}})
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertFalse(res["ok"], res)
        self.assertIn("coordinate_key_in_suggested_fields", res["errors"])

    def test_legitimate_keys_pass(self):
        parsed = make_parsed(
            suggested={
                "date": {"value": "UNKNOWN"},
                "vessel_type": {"value": "UNKNOWN"},
                "casualties": {"value": "UNKNOWN"},
                "location_context": {"value": "UNKNOWN"},
            }
        )
        res = check_no_new_coordinates(parsed, CANMORE_RECORD)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["errors"], [])


# ---------------------------------------------------------------------------
# 6. real-shard integration (V1 audit echo fixtures) — skipped when absent
# ---------------------------------------------------------------------------

class TestShardIntegration(unittest.TestCase):
    def setUp(self):
        self.katina = shard_record("katina-p")
        if self.katina is None:
            self.skipTest("dist/data/shards not present in this workspace")

    def test_katina_p_description_echo_warns(self):
        # V1 audit: description "at approximately -25.58S, 32.98E"
        parsed = make_parsed(description="at approximately -25.58S, 32.98E")
        res = check_no_new_coordinates(parsed, self.katina)
        self.assertTrue(res["ok"], res)
        self.assertIn("coordinate_echo_in_text", res["flags"])

    def test_katina_p_description_echo_evidence_rejects(self):
        # The ACTUAL audit violation: evidence string in suggested_fields
        parsed = make_parsed(
            suggested={
                "location_context": {
                    "value": "UNKNOWN",
                    "confidence": 0.0,
                    "evidence": "Provided coordinates approximately -25.58S, 32.98E",
                }
            }
        )
        res = check_no_new_coordinates(parsed, self.katina)
        self.assertFalse(res["ok"], res)
        self.assertIn("coordinate_in_suggested_field", res["errors"])


# ---------------------------------------------------------------------------
# self-runner
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    unittest.main(verbosity=2)
