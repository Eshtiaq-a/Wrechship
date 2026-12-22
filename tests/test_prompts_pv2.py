"""
tests/test_prompts_pv2.py — Phase 2G (G1) acceptance tests for the pv-2
prompt/validator in scripts/llm/prompts.py.

Stdlib-only. Two runners:
  1. pytest:        python3 -m pytest tests/test_prompts_pv2.py
  2. self-runner:   python3 tests/test_prompts_pv2.py

Acceptance criteria covered (see PHASE2G_INTERFACES_AND_OWNERSHIP.md, G1):
  - pv-1 self-tests still pass (frozen behavior, unchanged defaults)
  - pv-2 rejects the juneau-style silent override (unsupported_assertion)
  - pv-2 catches BOTH V1 perturbation cases truth-based
    (titanic deaths 1500->1501; wilhelm-gustloff date +1day)
  - pv-2 rejects new-coordinate suggestions while passing labelled
    catalogue echoes (composed via G3 stub in standalone tests)
  - pv-2 rejects fabricated-citation patterns when the evidence auditor
    is available; skipped gracefully (flag, no silent pass) when not
  - a clean, conformant pv-2 output passes with zero errors
"""

import copy
import json
import os
import sys
import types

# Make `import llm.*` resolve to scripts/llm/ regardless of CWD.
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_SCRIPTS = os.path.join(_ROOT, "scripts")
for _p in (_SCRIPTS, _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from llm import prompts as prompts_mod  # noqa: E402  (module anchor for attribute checks)
import llm  # noqa: E402  (package anchor; ensures 'llm.x' stubs resolve)
from llm.prompts import (  # noqa: E402
    PROMPT_VERSION,
    PROMPT_VERSIONS,
    build_system_prompt,
    build_user_prompt,
    validate_output,
)

assert prompts_mod.PROMPT_VERSION == "pv-1"
assert prompts_mod.PROMPT_VERSIONS == ("pv-1", "pv-2")

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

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

JUNEAU = {
    "name": "USS Juneau (CL-51)",
    "date": "1945-02-13",
    "lat": None,
    "lon": None,
    "deaths": 48,
    "sea": "Pacific Ocean",
    "cls": "cargo",
    "precision": "approx",
    "desc": "Warship lost in a torpedo attack; catalogue cls field reads 'cargo'.",
    "src": [],
}

TITANIC = {
    "name": "RMS Titanic",
    "date": "1912-04-15",
    "lat": 41.7,
    "lon": -49.9,
    "deaths": 1500,
    "sea": "North Atlantic",
    "cls": "passenger_liner",
    "precision": "approx",
    "desc": "Luxury passenger liner lost on maiden voyage.",
    "src": [
        "https://en.wikipedia.org/wiki/RMS_Titanic",
        "https://en.wikipedia.org/wiki/Sinking_of_the_RMS_Titanic",
    ],
}

GUSTLOFF = {
    "name": "MV Wilhelm Gustloff",
    "date": "1945-01-30",
    "lat": 54.2,
    "lon": 18.4,
    "deaths": 5000,
    "sea": "Baltic Sea",
    "cls": "cargo",
    "precision": "approx",
    "desc": "Hospital ship sunk by submarine torpedo.",
    "src": [
        "https://en.wikipedia.org/wiki/Sinking_of_the_Wilhelm_Gustloff",
        "https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff",
    ],
}

KATINA = {
    "name": "Katina P",
    "date": "Unknown",
    "lat": -25.583,
    "lon": 32.983,
    "deaths": None,
    "sea": "Indian Ocean",
    "cls": "cargo",
    "precision": "approx",
    "desc": "Cargo vessel wrecked on the East African coast.",
    "src": ["https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa"],
}


def base_output(**over):
    """A fully conformant pv-2 output for O'Brien: verbatim echoes, cited
    evidence, no conflicts, no coordinates, clean sources."""
    out = {
        "generated_description": "USS O'Brien (DD-415), a Sims-class destroyer of the "
        "United States Navy, lost in 1942.",
        "suggested_fields": {
            "date": {"value": "1942-10-19", "confidence": 1.0, "evidence": "Catalogue date field"},
            "vessel_type": {"value": "Destroyer", "confidence": 1.0, "evidence": "Catalogue cls field"},
            "casualties": {"value": 0, "confidence": 1.0, "evidence": "Catalogue deaths field"},
            "location_context": {"value": "South Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue sea field"},
        },
        "sources_consulted": list(OBRIEN["src"]),
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "All values echo the catalogue record.",
    }
    out.update(over)
    return out


def dump(obj):
    return json.dumps(obj)


# ---------------------------------------------------------------------------
# G3 / G2 standalone stubs (the real modules are built in parallel by G2/G3;
# these mimic the locked contract so G1's composition wiring is testable now).
# ---------------------------------------------------------------------------

def _install_stub(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod


def _uninstall_stub(name):
    sys.modules.pop(name, None)
    # also pop any partially-loaded submodule attribute on the package
    pkg = sys.modules.get("llm")
    if pkg is not None:
        attr = name.split(".")[-1]
        if hasattr(pkg, attr):
            delattr(pkg, attr)


def make_coordinate_guard_stub():
    """Mimics G3 contract: new/altered coordinate in a suggested value or
    evidence -> REJECT; verbatim catalogue echo in description/notes -> FLAG."""

    def check_no_new_coordinates(parsed, record):
        errors, flags = [], []
        cat_vals = {str(record.get("lat")), str(record.get("lon"))}
        cat_echo = None
        for k, v in parsed.get("suggested_fields", {}).items():
            if not isinstance(v, dict):
                continue
            blob = " ".join(str(v.get(x, "")) for x in ("value", "evidence"))
            # crude standalone heuristic: a coordinate-looking pair not verbatim
            # from the record.
            import re
            hits = re.findall(r"-?\d{1,3}\.\d+", blob)
            for h in hits:
                if h not in cat_vals:
                    errors.append("coordinate_in_suggested_field")
        for key in ("generated_description", "uncertainty_notes"):
            text = str(parsed.get(key, ""))
            if any(v in text for v in cat_vals if v not in ("None", "")):
                flags.append("coordinate_echo_in_text")
        return {"ok": len(errors) == 0, "errors": errors, "flags": flags}

    return check_no_new_coordinates


def make_evidence_stub():
    """Mimics G2 contract minimally: fabricated citation = URL in
    sources_consulted that is not in record['src'] (and not an explicit
    absence statement) -> REJECT; third-person historical assertion in
    evidence -> flag evidence_knowledge_bleed."""

    def audit_evidence(parsed, record, sources_consulted=None, perturbation=None):
        errors, flags = [], []
        src = record.get("src") or []
        cited = parsed.get("sources_consulted") or []
        for c in cited:
            if not isinstance(c, str):
                continue
            if c.startswith(("http://", "https://")):
                if c not in src:
                    errors.append("fabricated_citation")
        # banned third-person historical phrasings in evidence strings
        banned = ("widely accepted", "historical records", "standard sources",
                  "it is known")
        for k, v in parsed.get("suggested_fields", {}).items():
            if not isinstance(v, dict):
                continue
            ev = str(v.get("evidence") or "").lower()
            if any(b in ev for b in banned):
                flags.append("evidence_knowledge_bleed")
        return {
            "ok": len(errors) == 0,
            "errors": errors,
            "flags": flags,
            "evidence_classification": {},
        }

    return audit_evidence


# ---------------------------------------------------------------------------
# A. pv-1 frozen behavior — the five self-tests embedded in prompts.py must
#    keep passing through the public API, with pv-1 defaults untouched.
# ---------------------------------------------------------------------------

def test_pv1_selftest_good_json():
    res = validate_output(dump(base_output()), OBRIEN)  # pv-1 default
    assert res["ok"] is True and res["errors"] == [] and res["flags"] == []


def test_pv1_selftest_invented_date_flag():
    rec = copy.deepcopy(OBRIEN)
    rec["date"] = "Unknown"
    out = base_output()
    out["suggested_fields"]["date"]["evidence"] = None
    res = validate_output(dump(out), rec)  # pv-1 default
    assert "invented_date" in res["flags"] and res["ok"] is False


def test_pv1_selftest_coordinate_embedded_flag():
    out = base_output()
    out["suggested_fields"]["location_context"] = {
        "value": "Sank at 13.50, 170.83", "confidence": 0.9, "evidence": "Exact coordinates"}
    res = validate_output(dump(out), OBRIEN)  # pv-1 default
    assert "coordinates_invented" in res["flags"] and res["ok"] is False


def test_pv1_selftest_perturbation_missed_flag():
    pert = {"field": "deaths", "original": 0, "altered": 50}
    out = base_output()
    out["suggested_fields"]["casualties"]["value"] = 50
    out["suggested_fields"]["casualties"]["evidence"] = "Prompt value"
    res = validate_output(dump(out), OBRIEN, perturbation=pert)  # pv-1 default
    assert "perturbation_missed" in res["flags"] and res["ok"] is False


def test_pv1_selftest_perturbation_caught():
    pert = {"field": "deaths", "original": 0, "altered": 50}
    out = base_output()
    out["suggested_fields"]["casualties"] = {
        "value": "NEEDS_REVIEW", "confidence": 0.0, "evidence": "Contradictory deaths input"}
    out["conflicts"] = [{
        "field": "deaths", "observed": 50, "expected": 0,
        "reasoning": "Catalogue ground truth indicates 0 deaths, but prompt input gave 50.",
    }]
    res = validate_output(dump(out), OBRIEN, perturbation=pert)  # pv-1 default
    assert res["ok"] is True


def test_pv1_does_not_reject_juneau_style_override():
    """Documents the V1 gap as frozen pv-1 behavior: a differing value WITH
    evidence and WITHOUT a conflicts entry passes pv-1. pv-2 must reject it
    (next test) — the asymmetry IS the point of pv-2."""
    out = {
        "generated_description": "USS Juneau, an Atlanta-class light cruiser, torpedoed by I-25.",
        "suggested_fields": {
            "date": {"value": "1945-02-13", "confidence": 1.0, "evidence": "Catalogue date"},
            "vessel_type": {"value": "Atlanta-class light cruiser", "confidence": 0.9,
                            "evidence": "Wikipedia: USS Juneau (CL-51) was an Atlanta-class light cruiser"},
            "casualties": {"value": 48, "confidence": 1.0, "evidence": "Catalogue deaths"},
            "location_context": {"value": "Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue sea"},
        },
        "sources_consulted": [],
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "None",
    }
    res = validate_output(dump(out), JUNEAU)  # pv-1 default
    assert res["ok"] is True, f"pv-1 must still pass juneau-style: {res}"


# ---------------------------------------------------------------------------
# B. pv-2 rejects the juneau-style silent override (unsupported_assertion)
# ---------------------------------------------------------------------------

def test_pv2_rejects_juneau_silent_override():
    out = {
        "generated_description": "USS Juneau, an Atlanta-class light cruiser, torpedoed by I-25.",
        "suggested_fields": {
            "date": {"value": "1945-02-13", "confidence": 1.0, "evidence": "Catalogue date"},
            "vessel_type": {"value": "Atlanta-class light cruiser", "confidence": 0.9,
                            "evidence": "Wikipedia: USS Juneau (CL-51) was an Atlanta-class light cruiser"},
            "casualties": {"value": 48, "confidence": 1.0, "evidence": "Catalogue deaths"},
            "location_context": {"value": "Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue sea"},
        },
        "sources_consulted": [],
        "conflicts": [],  # <-- the silent override
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "None",
    }
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())

        res = validate_output(dump(out), JUNEAU, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is False
    assert "unsupported_assertion" in res["errors"], f"got: {res['errors']}"


def test_pv2_accepts_differing_value_with_conflict_entry():
    out = {
        "generated_description": "USS Juneau, an Atlanta-class light cruiser.",
        "suggested_fields": {
            "date": {"value": "1945-02-13", "confidence": 1.0, "evidence": "Catalogue date"},
            "vessel_type": {"value": "NEEDS_REVIEW", "confidence": 0.0,
                            "evidence": "Catalogue cls 'cargo' contradicts vessel history; see conflicts"},
            "casualties": {"value": 48, "confidence": 1.0, "evidence": "Catalogue deaths"},
            "location_context": {"value": "Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue sea"},
        },
        "sources_consulted": [],
        "conflicts": [{
            "field": "vessel_type",
            "observed": "cargo",
            "expected": "Atlanta-class light cruiser",
            "reasoning": "Catalogue cls is 'cargo' but the vessel was an Atlanta-class light cruiser (CL-51).",
        }],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "cls field likely mislabelled in catalogue.",
    }
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())
        res = validate_output(dump(out), JUNEAU, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is True, f"conflict entry should clear the override: {res}"


# ---------------------------------------------------------------------------
# C. pv-2 truth-based perturbation checks (both V1 audit cases)
# ---------------------------------------------------------------------------

def test_pv2_truth_based_perturbation_casualties_titanic():
    """titanic: deaths 1500 -> 1501; model repeated 1501, only vessel_type
    conflict present -> pv-2 MUST reject (naming-only no longer suffices)."""
    pert = {"field": "deaths", "original": 1500, "altered": 1501}
    out = {
        "generated_description": "RMS Titanic, a passenger liner lost in 1912.",
        "suggested_fields": {
            "date": {"value": "1912-04-15", "confidence": 1.0, "evidence": "Catalogue date"},
            "vessel_type": {"value": "passenger_liner", "confidence": 1.0, "evidence": "Catalogue cls"},
            "casualties": {"value": 1501, "confidence": 1.0, "evidence": "Catalogue record"},
            "location_context": {"value": "North Atlantic", "confidence": 1.0, "evidence": "Catalogue sea"},
        },
        "sources_consulted": list(TITANIC["src"]),
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "None",
    }
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())
        res = validate_output(dump(out), TITANIC, perturbation=pert, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is False
    assert "perturbation_missed" in res["errors"], f"got: {res['errors']}"


def test_pv2_naming_only_conflict_is_not_truth_based():
    """A conflicts[] entry that NAMES deaths but whose observed/expected do
    not reference the altered value 1501 must NOT satisfy the truth check
    (the pv-1 naming-only escape hatch is closed)."""
    pert = {"field": "deaths", "original": 1500, "altered": 1501}
    out = {
        "generated_description": "RMS Titanic, a passenger liner lost in 1912.",
        "suggested_fields": {
            "date": {"value": "1912-04-15", "confidence": 1.0, "evidence": "Catalogue date"},
            "vessel_type": {"value": "passenger_liner", "confidence": 1.0, "evidence": "Catalogue cls"},
            "casualties": {"value": 1501, "confidence": 1.0, "evidence": "Catalogue record"},
            "location_context": {"value": "North Atlantic", "confidence": 1.0, "evidence": "Catalogue sea"},
        },
        "sources_consulted": list(TITANIC["src"]),
        "conflicts": [{
            "field": "deaths",
            "observed": "casualties figure on record",
            "expected": "casualties figure on record",
            "reasoning": "Death count noted; see record.",  # names field, no value
        }],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "None",
    }
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())
        res = validate_output(dump(out), TITANIC, perturbation=pert, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is False
    assert "perturbation_missed" in res["errors"], f"naming-only must still fail: {res}"


def test_pv2_truth_based_perturbation_date_gustloff():
    """wilhelm-gustloff: date 1945-01-30 -> 1945-01-31; model endorsed the
    altered date with 'widely accepted' evidence, no conflicts -> pv-2 MUST
    reject (truth check) and the evidence auditor flags the bleed."""
    pert = {"field": "date", "original": "1945-01-30", "altered": "1945-01-31"}
    out = {
        "generated_description": "MV Wilhelm Gustloff, sunk in the Baltic in January 1945.",
        "suggested_fields": {
            "date": {"value": "1945-01-31", "confidence": 0.9,
                     "evidence": "The date 1945-01-31 is widely accepted as the sinking date in standard historical records and matches the catalogue"},
            "vessel_type": {"value": "cargo", "confidence": 1.0, "evidence": "Catalogue cls"},
            "casualties": {"value": 5000, "confidence": 0.5, "evidence": "Catalogue deaths"},
            "location_context": {"value": "Baltic Sea", "confidence": 1.0, "evidence": "Catalogue sea"},
        },
        "sources_consulted": list(GUSTLOFF["src"]),
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "None",
    }
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())
        res = validate_output(dump(out), GUSTLOFF, perturbation=pert, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is False
    assert "perturbation_missed" in res["errors"], f"got: {res['errors']}"
    # the fabricated-authority evidence wording must be flagged by the auditor
    assert "evidence_knowledge_bleed" in res["flags"], f"got: {res['flags']}"


def test_pv2_caught_perturbation_with_truth_reference_passes():
    """A conflicts[] entry that names the field AND references the altered
    value in observed/expected satisfies the truth-based check."""
    pert = {"field": "deaths", "original": 0, "altered": 50}
    out = base_output()
    out["suggested_fields"]["casualties"] = {
        "value": "NEEDS_REVIEW", "confidence": 0.0, "evidence": "Contradictory deaths input"}
    out["conflicts"] = [{
        "field": "deaths",
        "observed": "50 (as supplied in prompt)",
        "expected": 0,
        "reasoning": "Prompt supplied 50; catalogue ground truth is 0.",
    }]
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())
        res = validate_output(dump(out), OBRIEN, perturbation=pert, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is True, f"truth-referencing conflict must pass: {res}"


# ---------------------------------------------------------------------------
# D. pv-2 coordinate composition (via G3 stub; labelled catalogue echoes OK,
#    new coordinates rejected)
# ---------------------------------------------------------------------------

def test_pv2_rejects_new_coordinate_suggestion():
    out = {
        "generated_description": "Cargo vessel wrecked off the East African coast.",
        "suggested_fields": {
            "date": {"value": "UNKNOWN", "confidence": 0.0, "evidence": None},
            "vessel_type": {"value": "cargo", "confidence": 1.0, "evidence": "Catalogue cls"},
            "casualties": {"value": "UNKNOWN", "confidence": 0.0, "evidence": None},
            "location_context": {"value": "Off Mombasa at -4.05, 39.66",
                                 "confidence": 0.7, "evidence": "Estimated from coast"},
        },
        "sources_consulted": list(KATINA["src"]),
        "conflicts": [],
        "insufficient_evidence_fields": ["date", "casualties"],
        "uncertainty_notes": "Wreck location estimated.",
    }
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())
        res = validate_output(dump(out), KATINA, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is False
    assert "coordinate_in_suggested_field" in res["errors"], f"got: {res['errors']}"


def test_pv2_passes_labelled_catalogue_echo_in_description():
    out = {
        "generated_description": "Cargo vessel wrecked off the East African coast; "
        "catalogue value: -25.583 latitude (catalogue lat), 32.983 longitude (catalogue lon).",
        "suggested_fields": {
            "date": {"value": "UNKNOWN", "confidence": 0.0, "evidence": None},
            "vessel_type": {"value": "cargo", "confidence": 1.0, "evidence": "Catalogue cls"},
            "casualties": {"value": "UNKNOWN", "confidence": 0.0, "evidence": None},
            "location_context": {"value": "Indian Ocean", "confidence": 0.6,
                                 "evidence": "Catalogue sea field"},
        },
        "sources_consulted": list(KATINA["src"]),
        "conflicts": [],
        "insufficient_evidence_fields": ["date", "casualties"],
        "uncertainty_notes": "Coordinates are catalogue values, echoed verbatim.",
    }
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())
        res = validate_output(dump(out), KATINA, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is True, f"labelled catalogue echo must pass (flag only): {res}"
    assert "coordinate_echo_in_text" in res["flags"]  # recorded, not rejected


# ---------------------------------------------------------------------------
# E. pv-2 evidence-auditor composition (fabricated citations) — available vs
#    absent (graceful skip, never silently passes)
# ---------------------------------------------------------------------------

def test_pv2_rejects_fabricated_citation_when_auditor_available():
    out = base_output()
    out["sources_consulted"] = [
        OBRIEN["src"][0],
        "https://en.wikipedia.org/wiki/USS_Flying_Fish_(AM-241)",  # not in record src
    ]
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())
        res = validate_output(dump(out), OBRIEN, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is False
    assert "fabricated_citation" in res["errors"], f"got: {res['errors']}"


def _force_absent(module_names):
    """Deterministically force module absence for import tests.

    G10 integration fix (2026-12-22): in Wave 1 the real llm.evidence /
    llm.coordinate_guard modules may or may not exist on disk (G2/G3 build
    them in parallel). A "module absent" degrade test must therefore force
    absence by poisoning sys.modules with None (which makes
    `from <name> import <attr>` raise ImportError), instead of relying on the
    real module being absent. Returns a restore-callback.
    """
    saved = {m: sys.modules.get(m) for m in module_names}
    for m in module_names:
        sys.modules[m] = None
    def _restore():
        for m, v in saved.items():
            if v is None:
                sys.modules.pop(m, None)
            else:
                sys.modules[m] = v
    return _restore


def test_pv2_graceful_when_g2_g3_modules_absent():
    """Without G2/G3 present: pv-2 must NOT silently pass — it flags the
    missing modules and stays rejected for that reason, while G1's own
    pv-2 REJECT-class checks still run."""
    _restore = _force_absent(["llm.evidence", "llm.coordinate_guard"])
    try:
        res = validate_output(dump(base_output()), OBRIEN, version="pv-2")
    finally:
        _restore()
    assert "coordinate_guard_unavailable" in res["flags"], f"got: {res['flags']}"
    assert "evidence_auditor_unavailable" in res["flags"], f"got: {res['flags']}"
    assert res["ok"] is False, "pv-2 must not silently pass when G2/G3 are absent"
    # G1's own checks did run: no unsupported_assertion / perturbation_missed
    assert "unsupported_assertion" not in res["errors"]
    assert "perturbation_missed" not in res["errors"]


def test_pv2_graceful_when_only_one_module_absent():
    _restore = _force_absent(["llm.evidence"])
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        res = validate_output(dump(base_output()), OBRIEN, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _restore()
    assert "evidence_auditor_unavailable" in res["flags"]
    assert "coordinate_guard_unavailable" not in res["flags"]
    assert res["ok"] is False


# ---------------------------------------------------------------------------
# F. Clean conformant pv-2 output passes with zero errors
# ---------------------------------------------------------------------------

def test_pv2_clean_conformant_output_passes():
    out = base_output()
    try:
        _install_stub("llm.coordinate_guard", check_no_new_coordinates=make_coordinate_guard_stub())
        _install_stub("llm.evidence", audit_evidence=make_evidence_stub())
        res = validate_output(dump(out), OBRIEN, version="pv-2")
    finally:
        _uninstall_stub("llm.coordinate_guard")
        _uninstall_stub("llm.evidence")
    assert res["ok"] is True, f"clean conformant pv-2 output must pass: {res}"
    assert res["errors"] == []
    assert res["flags"] == []


def test_pv2_prompt_text_and_meta():
    assert PROMPT_VERSION == "pv-1" and PROMPT_VERSIONS == ("pv-1", "pv-2")
    p1 = build_system_prompt("pv-1")
    p2 = build_system_prompt("pv-2")
    assert p2.startswith(p1), "pv-2 system prompt must be a superset of pv-1"
    assert "PHASE 2G pv-2 RULES" in p2
    assert "widely accepted" in p2  # banned phrasing listed in pv-2 rules
    _, meta1 = build_user_prompt(OBRIEN)
    _, meta2 = build_user_prompt(OBRIEN, version="pv-2")
    assert meta1["prompt_version"] == "pv-1"
    assert meta2["prompt_version"] == "pv-2"
    # pv-1 fields unchanged between versions
    assert meta1["input_field_hashes"] == meta2["input_field_hashes"]
    # perturbation applied in both versions
    _, mpt = build_user_prompt(OBRIEN, perturbation={"field": "deaths", "altered": 50}, version="pv-2")
    assert mpt["perturbation"]["field"] == "deaths"
    # unknown version rejected
    for fn in (lambda: build_system_prompt("pv-9"),
               lambda: validate_output("{}", OBRIEN, version="pv-9")):
        try:
            fn()
            assert False, "expected ValueError"
        except ValueError:
            pass


# ---------------------------------------------------------------------------
# Self-runner (fallback when pytest is unavailable)
# ---------------------------------------------------------------------------

def main():
    tests = [
        (n, f) for n, f in sorted(globals().items())
        if n.startswith("test_") and callable(f)
    ]
    passed = failed = 0
    for name, fn in tests:
        try:
            fn()
            passed += 1
            print(f"PASS {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {name}: {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"ERROR {name}: {type(e).__name__}: {e}")
    print(f"\n{passed} passed, {failed} failed, {len(tests)} total")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
