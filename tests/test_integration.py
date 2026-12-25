#!/usr/bin/env python3
"""
tests/test_integration.py — Phase 2K chained pipeline integration tests (K9).

Offline, no LLM API calls. Exercises the REAL module chain:
    prompts.validate_output (pv-2)
      -> llm.evidence.audit_evidence
      -> llm.provenance.assess_provenance / evidence_trust_level
      -> quality_gate.evaluate_enrichment

plus malformed-input rejection and catalogue-ingest sanitisation.
These verify that the G1/G2/G3 gates compose correctly end-to-end and that
malformed / adversarial inputs are rejected rather than silently approved.

Run:
    python3 tests/test_integration.py
    pytest tests/test_integration.py -v
"""

import json
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_SCRIPTS = os.path.join(_ROOT, "scripts")
for _p in (_ROOT, _SCRIPTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from quality_gate import evaluate_enrichment            # noqa: E402
from llm.prompts import validate_output                  # noqa: E402
from llm.evidence import audit_evidence                  # noqa: E402
from llm.provenance import assess_provenance, evidence_trust_level  # noqa: E402


OBRIEN = {
    "name": "USS O'Brien (DD-415)",
    "date": "1942-10-19",
    "lat": -13.50,
    "lon": 170.83,
    "deaths": 0,
    "sea": "South Pacific Ocean",
    "cls": "Destroyer",
    "precision": "approx",
    "desc": "American Sims-class destroyer torpedoed by Japanese submarine I-19.",
    "src": ["https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"],
}
_URL = OBRIEN["src"][0]


def _clean_parsed(description: str = None, date_evidence=None) -> dict:
    """A fully URL-backed parsed enrichment echoing the catalogue record.

    The default description echoes the catalogue coordinates so the pv-2
    chain emits the non-blocking `coordinate_echo_in_text` warning flag that
    spec B1 asserts (an echo of record lat/lon in the description is a
    warning, not a rejection)."""
    if description is None:
        description = f"USS O'Brien (DD-415) at {OBRIEN['lat']}, {OBRIEN['lon']}."
    date_evidence = date_evidence if date_evidence is not None else f"Catalogue date field; {_URL}"
    return {
        "generated_description": description,
        "suggested_fields": {
            "date": {"value": OBRIEN["date"], "confidence": 1.0, "evidence": date_evidence},
            "vessel_type": {"value": OBRIEN["cls"], "confidence": 1.0,
                            "evidence": f"Catalogue cls field; {_URL}"},
            "casualties": {"value": OBRIEN["deaths"], "confidence": 1.0,
                           "evidence": f"Catalogue deaths field; {_URL}"},
            "location_context": {"value": OBRIEN["sea"], "confidence": 1.0,
                                 "evidence": f"Catalogue sea field; {_URL}"},
        },
        "sources_consulted": list(OBRIEN["src"]),
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "All values echo the catalogue record.",
    }


def _chain(parsed: dict, record: dict, perturbation=None):
    """Run the full pv-2 chain and return every stage result."""
    validation = validate_output(json.dumps(parsed), record,
                                 perturbation=perturbation, version="pv-2")
    ev = audit_evidence(validation.get("parsed") or {}, record,
                       sources_consulted=list(OBRIEN.get("src", [])))
    prov = assess_provenance(validation.get("parsed") or {}, record,
                            sources_consulted=list(OBRIEN.get("src", [])))
    qg = evaluate_enrichment(validation.get("parsed") or {}, record, ev, prov,
                            validation)
    return validation, ev, prov, qg


class TestChainedApproval(unittest.TestCase):
    """Spec B1 / B2 — clean URL-backed record and coordinate echo vs new coord."""

    def test_clean_url_backed_record_approved(self):
        parsed = _clean_parsed()
        validation, ev, prov, qg = _chain(parsed, OBRIEN)

        self.assertTrue(validation["ok"], validation)
        self.assertEqual(validation["errors"], [])
        # coordinate echo in the description is a pv-2 *warning* flag (non-blocking)
        self.assertIn("coordinate_echo_in_text", validation["flags"])

        self.assertTrue(ev["ok"], ev)
        self.assertEqual(ev["findings"], [])
        for field in ("date", "vessel_type", "casualties", "location_context"):
            self.assertEqual(ev["evidence_classification"][field], "verified")

        self.assertEqual(prov["summary"]["max_level"], 2)
        self.assertEqual(prov["summary"]["level_counts"], {0: 0, 1: 0, 2: 4})
        self.assertTrue(prov["summary"]["ok"])
        for field, fld in prov["fields"].items():
            self.assertEqual(
                evidence_trust_level(
                    ev["evidence_classification"].get(field), fld),
                2,
                f"field {field} final trust level != 2")

        self.assertEqual(qg["decision"], "APPROVED_FOR_HUMAN_REVIEW")
        self.assertEqual(qg["findings"], [])

    def test_coordinate_echo_approved_vs_new_coordinate_rejected(self):
        # Echo of the catalogue coordinate in the description -> approved
        parsed_echo = _clean_parsed(f"USS O'Brien at -13.50, 170.83.")
        v_echo, _, _, qg_echo = _chain(parsed_echo, OBRIEN)
        self.assertTrue(v_echo["ok"])
        self.assertIn("coordinate_echo_in_text", v_echo["flags"])
        self.assertEqual(qg_echo["decision"], "APPROVED_FOR_HUMAN_REVIEW")

        # A NEW (non-catalogue) coordinate in the description -> rejected
        parsed_new = _clean_parsed("Sank near 45.0, -30.0.")
        v_new, _, _, qg_new = _chain(parsed_new, OBRIEN)
        self.assertFalse(v_new["ok"])
        self.assertIn("new_coordinate_in_text", v_new["errors"])
        self.assertEqual(qg_new["decision"], "REJECTED")
        self.assertTrue(any(f["code"] == "validation_error"
                            for f in qg_new["findings"]))


class TestCandidateQuarantineRejectPaths(unittest.TestCase):
    """Spec C1 — candidate / quarantine / reject routing through quality_gate."""

    def test_candidate_path_approved(self):
        qg = _chain(_clean_parsed(), OBRIEN)[3]
        self.assertEqual(qg["decision"], "APPROVED_FOR_HUMAN_REVIEW")
        self.assertEqual(qg["findings"], [])

    def test_quarantine_path_input_anchor(self):
        parsed = _clean_parsed(date_evidence="Catalogue date field")
        qg = _chain(parsed, OBRIEN)[3]
        self.assertEqual(qg["decision"], "QUARANTINED")
        codes = [f["code"] for f in qg["findings"]]
        self.assertIn("unsupported_claim", codes)
        self.assertTrue(qg["decision_reason"].startswith("Major defect detected"))

    def test_reject_path_empty_evidence(self):
        parsed = _clean_parsed(date_evidence="")
        qg = _chain(parsed, OBRIEN)[3]
        self.assertEqual(qg["decision"], "REJECTED")
        sevs = [f["severity"] for f in qg["findings"]]
        self.assertIn("critical", sevs)
        self.assertTrue(qg["decision_reason"].startswith("Critical defect detected"))

    def test_reject_path_fabricated_url_in_sources_consulted(self):
        parsed = _clean_parsed()
        parsed["sources_consulted"] = ["https://example.org/fake"]
        qg = _chain(parsed, OBRIEN)[3]
        self.assertEqual(qg["decision"], "REJECTED")
        self.assertTrue(any(f["severity"] == "critical" for f in qg["findings"]))


class TestMalformedOutputs(unittest.TestCase):
    """Spec D2 — malformed LLM outputs must chain-reject, never approve."""

    def test_bad_json_string_rejected(self):
        v = validate_output("{bad json", OBRIEN, version="pv-2")
        self.assertFalse(v["ok"])
        self.assertGreaterEqual(len(v["errors"]), 1)
        _, _, _, qg = _chain(self._from_raw(v), OBRIEN)
        self.assertEqual(qg["decision"], "REJECTED")
        self.assertTrue(any(f["code"] == "validation_error"
                            for f in qg["findings"]))

    def test_non_dict_root_rejected(self):
        v = validate_output(json.dumps(["a", "b"]), OBRIEN, version="pv-2")
        self.assertFalse(v["ok"])
        _, _, _, qg = _chain(self._from_raw(v), OBRIEN)
        self.assertEqual(qg["decision"], "REJECTED")

    def test_missing_required_keys_rejected(self):
        v = validate_output(json.dumps({"generated_description": "x"}),
                            OBRIEN, version="pv-2")
        self.assertFalse(v["ok"])
        self.assertGreaterEqual(len(v["errors"]), 1)
        _, _, _, qg = _chain(self._from_raw(v), OBRIEN)
        self.assertEqual(qg["decision"], "REJECTED")

    @staticmethod
    def _from_raw(validation) -> dict:
        # Reconstruct a minimal parsed dict for the gate (parsed is None on
        # malformed input); the gate must reject on validation["errors"] alone.
        return {}


class TestCatalogueIngestRejection(unittest.TestCase):
    """Spec D3 — ingest sanitisation rejects malformed catalogue records."""

    @classmethod
    def setUpClass(cls):
        import ingest_incidents as ing
        cls.ing = ing

    def test_missing_name_rejected(self):
        self.assertIsNone(self.ing.normalize_record({"lat": 10.0, "lon": 20.0}))

    def test_out_of_range_coords_rejected(self):
        self.assertIsNone(self.ing.normalize_record(
            {"name": "Bad Coords", "lat": 999.0, "lon": 20.0}))

    def test_dangerous_scheme_url_stripped(self):
        out = self.ing.normalize_record(
            {"name": "XSS Src", "lat": 10.5, "lon": -20.5,
             "src": ["javascript:alert(1)", "https://example.com/ship"]})
        self.assertIsNotNone(out)
        self.assertEqual(out["src"], ["https://example.com/ship"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
