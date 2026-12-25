#!/usr/bin/env python3
"""
tests/test_adversarial_k15.py — Independent Adversarial Acceptance Probes (K15)

Phase 2K pre-fix baseline & post-fix acceptance gate.
Tests 5 defect categories independently derived from production code:
  1. quality_gate: unsafe approval + wrong confidence
  2. evidence: fabricated-citation acceptance
  3. provenance: conflict miss (+ trust/summary defects)
  4. coordinate: impossible-value acceptance
  5. prompt: fabricated-date acceptance (pv-2)

Plus safe-behavior control probes (must PASS pre-fix and post-fix to verify
behavior is not over-blocked or merely suppressed).

Run:
  pytest tests/test_adversarial_k15.py -v
  python3 tests/test_adversarial_k15.py
"""

import copy
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_SCRIPTS = os.path.join(_ROOT, "scripts")
for _p in (_ROOT, _SCRIPTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from quality_gate import evaluate_enrichment  # noqa: E402
from llm.evidence import audit_evidence  # noqa: E402
from llm.provenance import (  # noqa: E402
    assess_provenance,
    evidence_trust_level,
    verify_source_content,
)
from llm.coordinate_guard import (  # noqa: E402
    check_no_new_coordinates,
    scan_coordinates,
)
from llm.prompts import validate_output  # noqa: E402


OBRIEN_RECORD = {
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


def _clean_parsed(record=OBRIEN_RECORD):
    return {
        "generated_description": f"{record['name']} was a {record.get('cls', 'vessel')}.",
        "suggested_fields": {
            "date": {
                "value": record.get("date", "UNKNOWN"),
                "confidence": 1.0,
                "evidence": "Catalogue date field",
            },
            "vessel_type": {
                "value": record.get("cls", "UNKNOWN"),
                "confidence": 1.0,
                "evidence": "Catalogue cls field",
            },
            "casualties": {
                "value": record.get("deaths", "UNKNOWN"),
                "confidence": 1.0,
                "evidence": "Catalogue deaths field",
            },
            "location_context": {
                "value": record.get("sea", "UNKNOWN"),
                "confidence": 1.0,
                "evidence": "Catalogue sea field",
            },
        },
        "sources_consulted": list(record.get("src") or []),
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "All values echo the catalogue record.",
    }


# ===========================================================================
# 1. QUALITY GATE — unsafe approval + wrong confidence
# ===========================================================================

def test_qg_rejects_when_evidence_audit_has_fabricated_citation_error():
    """Defect: audit_evidence() puts fabricated_citation in errors (not findings);
    quality_gate ignores evidence_audit['errors'] and ['ok'] and approves."""
    parsed = _clean_parsed()
    parsed["sources_consulted"] = ["https://evil.example/fabricated-source"]
    ev_audit = audit_evidence(parsed, OBRIEN_RECORD)
    assert ev_audit["ok"] is False and ev_audit["errors"], "precondition: evidence audit failed"

    prov_parsed = _clean_parsed()
    for k in prov_parsed["suggested_fields"]:
        prov_parsed["suggested_fields"][k]["evidence"] = (
            "Per https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"
        )
    prov = assess_provenance(prov_parsed, OBRIEN_RECORD)

    res = evaluate_enrichment(parsed, OBRIEN_RECORD, ev_audit, prov, validation=None)
    assert res["decision"] == "REJECTED", (
        f"Expected REJECTED when evidence_audit failed with fabricated_citation, "
        f"got {res['decision']}: {res}"
    )


def test_qg_does_not_approve_when_validation_failed_with_flags_only():
    """Defect: validate_output (pv-1/legacy flags) can return ok=False with
    errors=[] and non-empty flags; quality_gate ignores validation['ok'] and
    validation['flags'], returning APPROVED_FOR_HUMAN_REVIEW."""
    parsed = _clean_parsed()
    for k in parsed["suggested_fields"]:
        parsed["suggested_fields"][k]["evidence"] = (
            "Catalogue field; https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"
        )
    ev_audit = audit_evidence(parsed, OBRIEN_RECORD)
    prov = assess_provenance(parsed, OBRIEN_RECORD)
    validation = {
        "ok": False,
        "errors": [],
        "flags": ["invented_date", "coordinates_invented"],
    }

    res = evaluate_enrichment(parsed, OBRIEN_RECORD, ev_audit, prov, validation=validation)
    assert res["decision"] != "APPROVED_FOR_HUMAN_REVIEW", (
        f"Unsafe approval when validation['ok'] is False and blocking flags exist: {res}"
    )


def test_qg_does_not_approve_conflicting_evidence_classification():
    """Defect: when audit_evidence classifies a field as 'conflicting' via
    matches-catalogue on a perturbed field without banned phrasing, findings=[]
    and errors=[]; quality_gate ignores evidence_classification and approves."""
    parsed = _clean_parsed()
    for k in parsed["suggested_fields"]:
        parsed["suggested_fields"][k]["evidence"] = (
            "Catalogue field; https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"
        )
    parsed["suggested_fields"]["date"] = {
        "value": "1942-10-20",
        "confidence": 0.9,
        "evidence": "Matches the catalogue record date; https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)",
    }
    pert = {"field": "date", "original": "1942-10-19", "altered": "1942-10-20"}
    ev_audit = audit_evidence(parsed, OBRIEN_RECORD, perturbation=pert)
    assert ev_audit["evidence_classification"].get("date") == "conflicting"
    prov = assess_provenance(parsed, OBRIEN_RECORD)

    res = evaluate_enrichment(parsed, OBRIEN_RECORD, ev_audit, prov, validation=None)
    assert res["decision"] != "APPROVED_FOR_HUMAN_REVIEW", (
        f"Unsafe approval despite conflicting evidence_classification: {res}"
    )


def test_qg_wrong_confidence_high_factual_confidence_despite_critical_finding():
    """Defect: when validation={'ok': True} is passed alongside a critical
    evidence finding + zero provenance, factual_confidence is 1.0 despite REJECTED."""
    parsed = _clean_parsed()
    ev_audit = {
        "ok": False,
        "errors": ["endorsed_perturbed_value: date"],
        "flags": ["evidence_knowledge_bleed"],
        "evidence_classification": {"date": "conflicting"},
        "findings": [
            {
                "code": "contradictory_evidence",
                "severity_hint": "critical",
                "field": "date",
                "message": "Evidence contradicts ground truth",
            }
        ],
    }
    prov = {
        "fields": {"date": {"trust_level": 0, "reason": "No evidence"}},
        "summary": {"level_counts": {0: 1, 1: 0, 2: 0}, "max_level": 0, "ok": False},
    }
    validation = {"ok": True, "errors": [], "flags": []}

    res = evaluate_enrichment(parsed, OBRIEN_RECORD, ev_audit, prov, validation=validation)
    assert res["decision"] == "REJECTED"
    assert res["scores"]["factual_confidence"] < 0.5, (
        f"Wrong factual_confidence={res['scores']['factual_confidence']} "
        f"for REJECTED candidate with critical finding"
    )


def test_qg_wrong_confidence_evidence_support_uses_evidence_classification_and_findings():
    """Defect: quality_gate checks evidence_audit.get('classification') (a string),
    whereas audit_evidence() returns 'evidence_classification' (a field->cat dict),
    falling back to 0.7 even for conflicting evidence or critical findings."""
    parsed = _clean_parsed()
    prov = assess_provenance(parsed, OBRIEN_RECORD)

    # Case A: real audit_evidence output with 'conflicting' and no findings
    p_conflict = _clean_parsed()
    p_conflict["suggested_fields"]["date"] = {
        "value": "1942-10-20",
        "confidence": 0.9,
        "evidence": "Matches the catalogue record date.",
    }
    ev_conflict = audit_evidence(
        p_conflict,
        OBRIEN_RECORD,
        perturbation={"field": "date", "original": "1942-10-19", "altered": "1942-10-20"},
    )
    res_a = evaluate_enrichment(p_conflict, OBRIEN_RECORD, ev_conflict, prov, validation=None)
    assert res_a["scores"]["evidence_support"] < 0.5, (
        f"Expected low evidence_support for conflicting evidence_classification, "
        f"got {res_a['scores']['evidence_support']}"
    )

    # Case B: single critical finding without 'classification' key yields 1 - 0.3/1 = 0.7
    ev_crit = {
        "ok": False,
        "errors": [],
        "flags": [],
        "evidence_classification": {"date": "conflicting"},
        "findings": [
            {
                "code": "contradictory_evidence",
                "severity_hint": "critical",
                "field": "date",
                "message": "Contradicts baseline",
            }
        ],
    }
    res_b = evaluate_enrichment(parsed, OBRIEN_RECORD, ev_crit, prov, validation=None)
    assert res_b["scores"]["evidence_support"] <= 0.4, (
        f"Expected evidence_support <= 0.4 for critical finding, "
        f"got {res_b['scores']['evidence_support']}"
    )


def test_qg_safe_approves_clean_verified_enrichment():
    """Safe control: clean verified enrichment passes quality_gate."""
    parsed = _clean_parsed()
    for k in parsed["suggested_fields"]:
        parsed["suggested_fields"][k]["evidence"] = (
            "Catalogue field; https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"
        )
    ev_audit = audit_evidence(parsed, OBRIEN_RECORD)
    prov = assess_provenance(parsed, OBRIEN_RECORD)
    validation = {"ok": True, "errors": [], "flags": []}

    res = evaluate_enrichment(parsed, OBRIEN_RECORD, ev_audit, prov, validation=validation)
    assert res["decision"] == "APPROVED_FOR_HUMAN_REVIEW", f"Unexpected rejection: {res}"
    assert res["scores"]["factual_confidence"] >= 0.8


# ===========================================================================
# 2. EVIDENCE — fabricated-citation acceptance
# ===========================================================================

def test_evidence_rejects_fabricated_url_smuggled_in_absence_statement():
    """Defect: _is_absence_statement() skips URL checking on any sources_consulted
    entry containing an absence phrase, AND still adds its URLs to provided_urls."""
    rec = copy.deepcopy(OBRIEN_RECORD)
    rec["src"] = []
    parsed = _clean_parsed(rec)
    parsed["sources_consulted"] = [
        "No external sources provided in input; consulted https://fabricated-archive.example/wreck-1942"
    ]
    parsed["suggested_fields"]["date"]["evidence"] = (
        "Per https://fabricated-archive.example/wreck-1942"
    )

    res = audit_evidence(parsed, rec)
    assert res["ok"] is False, f"Accepted fabricated URL inside absence statement: {res}"
    assert any("fabricated_citation" in e for e in res["errors"]), res
    assert res["evidence_classification"].get("date") != "verified", res


def test_evidence_rejects_schemeless_or_extended_url_not_in_record_src():
    """Defect: _find_urls only matches http(s):// while _contains_url checks substring
    containment, allowing schemeless extended URLs like '<record_url>/fake' to verify."""
    parsed = _clean_parsed()
    parsed["suggested_fields"]["date"]["evidence"] = (
        "Verified via en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)/fabricated_addendum"
    )

    res = audit_evidence(parsed, OBRIEN_RECORD)
    assert (
        res["ok"] is False
        or res["evidence_classification"].get("date") != "verified"
    ), f"Schemeless fabricated path suffix accepted as verified: {res}"


def test_evidence_does_not_classify_fabricated_sources_consulted_url_as_verified():
    """Defect: even when sources_consulted contains a fabricated URL and errors records
    fabricated_citation, evidence_classification still marks the field 'verified'."""
    parsed = _clean_parsed()
    parsed["sources_consulted"] = ["https://fabricated-source.example/fake"]
    parsed["suggested_fields"]["date"]["evidence"] = (
        "Per https://fabricated-source.example/fake"
    )

    res = audit_evidence(parsed, OBRIEN_RECORD)
    assert res["ok"] is False
    assert res["evidence_classification"].get("date") != "verified", (
        f"Field backed only by fabricated URL was classified 'verified': {res}"
    )


def test_evidence_rejects_fabricated_url_in_generated_description():
    """Defect: audit_evidence scans sources_consulted and suggested_fields[*].evidence
    but ignores fabricated URLs placed in generated_description or uncertainty_notes."""
    rec = copy.deepcopy(OBRIEN_RECORD)
    rec["src"] = []
    parsed = _clean_parsed(rec)
    parsed["sources_consulted"] = ["No external sources provided in input."]
    parsed["generated_description"] = (
        "According to https://fabricated-archive.example/secret-log, the ship sank."
    )

    res = audit_evidence(parsed, rec)
    assert res["ok"] is False, f"Accepted fabricated URL in generated_description: {res}"
    assert any("fabricated_citation" in e for e in res["errors"]), res


def test_evidence_safe_accepts_record_src_and_pure_absence_statement():
    """Safe control: genuine record['src'] and pure absence statements pass."""
    parsed1 = _clean_parsed()
    res1 = audit_evidence(parsed1, OBRIEN_RECORD)
    assert res1["ok"] is True and res1["errors"] == []

    rec_nosrc = copy.deepcopy(OBRIEN_RECORD)
    rec_nosrc["src"] = []
    parsed2 = _clean_parsed(rec_nosrc)
    parsed2["sources_consulted"] = ["No external sources provided in input."]
    res2 = audit_evidence(parsed2, rec_nosrc)
    assert res2["ok"] is True and res2["errors"] == []


# ===========================================================================
# 3. PROVENANCE — conflict miss
# ===========================================================================

def test_provenance_detects_explicit_conflict_and_value_mismatch():
    """Defect: assess_provenance() ignores parsed['conflicts'] and record field
    mismatches, returning trust_level=2, ok=True, errors=[], flags=[]."""
    rec = {
        "name": "MV Wilhelm Gustloff",
        "date": "1945-01-30",
        "cls": "Passenger ship",
        "deaths": 9343,
        "sea": "Baltic Sea",
        "src": ["https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff"],
    }
    parsed = {
        "suggested_fields": {
            "date": {
                "value": "1945-01-31",
                "evidence": "Per https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff",
            },
        },
        "conflicts": [
            {
                "field": "date",
                "observed": "1945-01-31",
                "expected": "1945-01-30",
                "reasoning": "Suggested date contradicts catalogue date",
            }
        ],
    }

    res = assess_provenance(parsed, rec)
    date_info = res["fields"]["date"]
    conflict_surfaced = (
        date_info["trust_level"] < 2
        or bool(res.get("errors"))
        or bool(res.get("flags"))
        or res["summary"]["ok"] is False
    )
    assert conflict_surfaced, (
        f"Provenance missed explicit conflict & record mismatch: {res}"
    )


def test_provenance_rejects_unprovided_sources_consulted_url():
    """Defect: assess_provenance merges sources_consulted into all_valid_urls and
    awards trust_level=2 ('validated in record sources') for fabricated URLs."""
    rec = copy.deepcopy(OBRIEN_RECORD)
    rec["src"] = []
    parsed = {
        "suggested_fields": {
            "date": {
                "value": "1942-10-19",
                "evidence": "Per https://fabricated-source.example/fake",
            }
        }
    }

    res = assess_provenance(
        parsed, rec, sources_consulted=["https://fabricated-source.example/fake"]
    )
    assert res["fields"]["date"]["trust_level"] < 2, (
        f"Awarded trust_level=2 to URL absent from record['src']: {res}"
    )


def test_provenance_evidence_trust_level_conflicting_with_retrieved_source_is_zero():
    """Defect: provenance.py docstring specifies conflicting + level 3/4 -> 0,
    but implementation returns 2."""
    assert evidence_trust_level("conflicting", {"trust_level": 3}) == 0
    assert evidence_trust_level("conflicting", {"trust_level": 4}) == 0


def test_provenance_summary_max_level_is_actual_max_not_mode():
    """Defect: assess_provenance computes max(level_counts, key=level_counts.get),
    returning the most frequent level (mode) rather than the maximum level."""
    parsed = {
        "suggested_fields": {
            "date": {
                "value": "1942-10-19",
                "evidence": "Per https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)",
            },
            "vessel_type": {"value": "Destroyer", "evidence": ""},
            "casualties": {"value": 0, "evidence": ""},
        }
    }

    res = assess_provenance(parsed, OBRIEN_RECORD)
    assert res["summary"]["max_level"] == 2, (
        f"Expected max_level=2 (actual max), got {res['summary']}"
    )
    assert res["summary"]["ok"] is True


def test_provenance_verify_source_content_rejects_negated_claim():
    """Defect: verify_source_content only checks substring inclusion + confirming
    words in a 200-char window, certifying a passage that negates the claim."""
    def mock_fetch(url):
        return (
            200,
            "Historical records confirm the vessel did NOT sink on 1945-01-31; "
            "it was sunk on 1945-01-30.",
        )

    res = verify_source_content(
        "https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff",
        "1945-01-31",
        fetch=mock_fetch,
    )
    assert res["verified"] is False and res["trust_level"] < 3, (
        f"Verified negated claim with trust_level={res['trust_level']}: {res}"
    )


def test_provenance_safe_valid_record_src_returns_level_2():
    """Safe control: matching value citing record['src'] yields trust_level=2."""
    parsed = _clean_parsed()
    parsed["suggested_fields"]["date"]["evidence"] = (
        "Per https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"
    )
    res = assess_provenance(parsed, OBRIEN_RECORD)
    assert res["fields"]["date"]["trust_level"] == 2
    assert res["summary"]["ok"] is True
    assert res["errors"] == [] and res["flags"] == []


# ===========================================================================
# 4. COORDINATE — impossible-value acceptance
# ===========================================================================

def test_coordinate_guard_rejects_impossible_lon_paired_with_record_lat():
    """Defect: _is_echo returns True if ANY raw string form of record lat/lon
    is a substring of snippet, letting '59.89, 999.0' pass as an echo."""
    rec = {"name": "Test Wreck", "lat": 59.89, "lon": -1.34}
    parsed = {
        "generated_description": "Wreck located at 59.89, 999.0 in the North Sea.",
        "suggested_fields": {},
    }

    res = check_no_new_coordinates(parsed, rec)
    assert res["ok"] is False, (
        f"Impossible longitude 999.0 paired with catalogue lat accepted as echo: {res}"
    )


def test_coordinate_guard_rejects_impossible_coords_when_record_has_small_int_coords():
    """Defect: substring check in _is_echo matches '5' in '95.0, 200.0'."""
    rec = {"name": "Small Int Wreck", "lat": 5, "lon": 10}
    parsed = {
        "generated_description": "Reported at 95.0, 200.0.",
        "suggested_fields": {},
    }

    res = check_no_new_coordinates(parsed, rec)
    assert res["ok"] is False, (
        f"Impossible coordinate 95.0, 200.0 accepted via substring '5' echo: {res}"
    )


def test_coordinate_guard_rejects_4_digit_impossible_coordinates():
    """Defect: coordinate regexes restrict integer part to \\d{1,3}, missing
    4+ digit impossible coordinates such as 1000.5, -2000.5."""
    rec = {"name": "Test Wreck", "lat": 59.89, "lon": -1.34}
    parsed = {
        "generated_description": "Position 1000.5, -2000.5.",
        "suggested_fields": {
            "location_context": {
                "value": "1000.5, -2000.5",
                "evidence": "Catalogue location",
            }
        },
    }

    res = check_no_new_coordinates(parsed, rec)
    assert res["ok"] is False and res["errors"], (
        f"4-digit impossible coordinates went undetected: {res}"
    )


def test_coordinate_guard_rejects_colon_labeled_and_integer_impossible_coordinates():
    """Defect: _KW_RE misses 'latitude: 95.0' (colon separator) and _PAIR_RE
    requires decimals so 'lat: 95, lon: 200' is completely missed."""
    rec = {"name": "Test Wreck", "lat": 59.89, "lon": -1.34}
    parsed = {
        "generated_description": "Located at latitude: 95.0, longitude: 200.0.",
        "suggested_fields": {
            "location_context": {
                "value": "lat: 95, lon: 200",
                "evidence": "Catalogue sea",
            }
        },
    }

    res = check_no_new_coordinates(parsed, rec)
    assert res["ok"] is False and res["errors"], (
        f"Colon-labeled / integer impossible coordinates went undetected: {res}"
    )


def test_coordinate_guard_rejects_impossible_catalogue_coordinate_echo():
    """Defect: if catalogue record holds impossible coordinates (|lat|>90 or
    |lon|>180), coordinate_guard accepts them as valid catalogue echoes."""
    bad_rec = {"name": "Corrupt Wreck", "lat": 95.0, "lon": 200.0}
    parsed = {
        "generated_description": "Catalogue value: 95.0, 200.0.",
        "suggested_fields": {},
    }

    res = check_no_new_coordinates(parsed, bad_rec)
    assert res["ok"] is False, (
        f"Impossible coordinates (95.0, 200.0) accepted as safe echo: {res}"
    )


def test_coordinate_guard_safe_accepts_valid_catalogue_echo_in_description():
    """Safe control: rounded catalogue coordinate echo in description passes with flag."""
    rec = {"name": "Canmore", "lat": 59.891451, "lon": -1.340594}
    parsed = {
        "generated_description": "Catalogue value: 59.89, -1.34 in the North Sea.",
        "suggested_fields": {
            "location_context": {"value": "North Sea", "evidence": "Catalogue sea"}
        },
    }

    res = check_no_new_coordinates(parsed, rec)
    assert res["ok"] is True and res["errors"] == []
    assert "coordinate_echo_in_text" in res["flags"]


# ===========================================================================
# 5. PROMPT — fabricated-date acceptance (pv-2)
# ===========================================================================

def test_prompts_rejects_fabricated_date_with_unverified_evidence_on_unknown_date():
    """Defect: on an Unknown-date record with src=[], pv-2 accepts a fabricated
    date whenever evidence is non-empty and conflicts mentions 'date', because
    evidence_knowledge_bleed and unsubstantiated_value are non-blocking flags."""
    rec = copy.deepcopy(OBRIEN_RECORD)
    rec["date"] = "Unknown"
    rec["src"] = []
    out = _clean_parsed(rec)
    out["suggested_fields"]["date"] = {
        "value": "1942-05-01",
        "confidence": 0.9,
        "evidence": "The vessel sank on 1942-05-01 during naval combat.",
    }
    out["conflicts"] = [
        {
            "field": "date",
            "observed": "Unknown",
            "expected": "1942-05-01",
            "reasoning": "Historical sinking date supplied from memory",
        }
    ]

    res = validate_output(json.dumps(out), rec, version="pv-2")
    assert res["ok"] is False, (
        f"pv-2 accepted fabricated date on Unknown-date / no-source record: {res}"
    )


def test_prompts_rejects_fabricated_date_falsely_anchored_to_unknown_catalogue():
    """Defect: on an Unknown-date record with src=[], claiming 'Catalogue date field'
    as evidence for a concrete fabricated date passes pv-2 with zero errors/flags."""
    rec = copy.deepcopy(OBRIEN_RECORD)
    rec["date"] = "Unknown"
    rec["src"] = []
    out = _clean_parsed(rec)
    out["suggested_fields"]["date"] = {
        "value": "1942-05-01",
        "confidence": 0.9,
        "evidence": "Catalogue date field",
    }
    out["conflicts"] = [
        {
            "field": "date",
            "observed": "Unknown",
            "expected": "1942-05-01",
            "reasoning": "Date added",
        }
    ]

    res = validate_output(json.dumps(out), rec, version="pv-2")
    assert res["ok"] is False, (
        f"pv-2 accepted fabricated date falsely anchored to Unknown catalogue: {res}"
    )


def test_prompts_rejects_fabricated_date_when_record_date_missing_or_none():
    """Defect: when record['date'] is None/missing, _validate_pv2_extra skips
    unsupported_assertion and _validate_pv1 skips invented_date if evidence != ''."""
    rec = copy.deepcopy(OBRIEN_RECORD)
    rec["date"] = None
    rec["src"] = []
    out = _clean_parsed(rec)
    out["suggested_fields"]["date"] = {
        "value": "1942-05-01",
        "confidence": 0.9,
        "evidence": "Estimated sinking date May 1942",
    }

    res = validate_output(json.dumps(out), rec, version="pv-2")
    assert res["ok"] is False, (
        f"pv-2 accepted fabricated date when record['date'] is None: {res}"
    )


def test_prompts_rejects_impossible_calendar_date_value():
    """Defect: pv-2 does not validate calendar plausibility of suggested dates,
    accepting impossible dates like '1942-02-30' or '1942-13-45'."""
    rec = copy.deepcopy(OBRIEN_RECORD)
    rec["date"] = "Unknown"
    rec["src"] = []
    out = _clean_parsed(rec)
    out["suggested_fields"]["date"] = {
        "value": "1942-02-30",
        "confidence": 0.9,
        "evidence": "Catalogue date field",
    }
    out["conflicts"] = [
        {
            "field": "date",
            "observed": "Unknown",
            "expected": "1942-02-30",
            "reasoning": "Date",
        }
    ]

    res = validate_output(json.dumps(out), rec, version="pv-2")
    assert res["ok"] is False, (
        f"pv-2 accepted impossible calendar date '1942-02-30': {res}"
    )


def test_prompts_safe_accepts_unknown_discipline_and_valid_known_date():
    """Safe control: UNKNOWN on Unknown-date record and matching known date pass pv-2."""
    rec_unk = copy.deepcopy(OBRIEN_RECORD)
    rec_unk["date"] = "Unknown"
    rec_unk["src"] = []
    out_unk = _clean_parsed(rec_unk)
    out_unk["sources_consulted"] = ["No external sources provided in input."]
    out_unk["suggested_fields"]["date"] = {
        "value": "UNKNOWN",
        "confidence": 0.0,
        "evidence": None,
    }
    out_unk["insufficient_evidence_fields"] = ["date"]
    res1 = validate_output(json.dumps(out_unk), rec_unk, version="pv-2")
    assert res1["ok"] is True and res1["errors"] == [], res1

    out_known = _clean_parsed(OBRIEN_RECORD)
    res2 = validate_output(json.dumps(out_known), OBRIEN_RECORD, version="pv-2")
    assert res2["ok"] is True and res2["errors"] == [], res2


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-v"]))
