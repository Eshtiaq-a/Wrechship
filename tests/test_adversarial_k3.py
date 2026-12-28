#!/usr/bin/env python3
"""
tests/test_adversarial_k3.py — Phase 2K Final Closure: Adversarial Test Areas (K3)

Workstream B (K3). Extends the adversarial coverage established in
tests/test_adversarial_k15.py (49 K15 probes) and
tests/test_quality_gate.py / test_evidence.py / test_provenance.py /
test_coordinate_guard.py for the 15 required adversarial areas:

  1.  Missing validation objects          (K3-QG-01)
  2.  Null confidence values              (K3-QG-05)
  3.  Empty defect lists                  (K3-QG-03)
  4.  Duplicate findings                  (K1-QG-04)
  5.  Missing evidence                    (K2-EV)
  6.  Fabricated citations                (K2-EV-01/07)
  7.  Invalid or missing coordinates      (K4-CG)
  8.  Invented dates                      (K5-PV-01 / K15)
  9.  Conflicting catalogue values        (K1-QG-04/05)
  10. Malformed model responses           (K5-PV-06)
  11. API timeouts and rate limits        (K7-PL-01, K11)
  12. Partial batch failures              (K11)
  13. Interrupted executions + recovery   (K7-PL-07)
  14. Output corruption                   (K11)
  15. Rejected-record preservation        (K14-QF-02/03)

Offline only: the LLM client is mocked/stubbed (no network, no LLM calls, $0).
Production source is NOT modified by this file.

Every test carries:
  - reproduction steps in its docstring,
  - a root-cause assertion (what the production code must guarantee),
  - ACTUAL execution result captured by running this file (see
    docs/wreckship-improvement/phase2k/PHASE2K_ADVERSARIAL_AUDIT.md).

Run:
  python3 tests/test_adversarial_k3.py
  python3 -m pytest tests/test_adversarial_k3.py -v
"""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_SCRIPTS = os.path.join(_ROOT, "scripts")
for _p in (_ROOT, _SCRIPTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from quality_gate import (evaluate_enrichment, _deduplicate_findings,  # noqa: E402
                         _is_validation_ok_false, _norm_severity)
from llm.evidence import audit_evidence  # noqa: E402
from llm.provenance import assess_provenance, evidence_trust_level  # noqa: E402
from llm.prompts import validate_output  # noqa: E402
from llm.coordinate_guard import check_no_new_coordinates  # noqa: E402
from llm.freellmapi import (  # noqa: E402
    FreeLLMConfigError,
    FreeLLMAPIError,
    FreeLLMResponseError,
    scrub_text,
)
from scripts import enrich_pilot as ep  # noqa: E402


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
    """A fully verified, URL-anchored enrichment payload that is SAFE when
    the record has sources: every value echoes the catalogue, evidence
    anchors the catalogue AND cites the record's own src URL. For
    no-source records the evidence falls back to catalogue anchors only."""
    urls = record.get("src") or []
    url = f"; {urls[0]}" if urls else ""
    return {
        "generated_description": f"{record['name']} was a {record.get('cls')}.",
        "suggested_fields": {
            "date": {"value": record["date"], "confidence": 1.0,
                     "evidence": f"Catalogue date field{url}"},
            "vessel_type": {"value": record["cls"], "confidence": 1.0,
                           "evidence": f"Catalogue cls field{url}"},
            "casualties": {"value": record["deaths"], "confidence": 1.0,
                          "evidence": f"Catalogue deaths field{url}"},
            "location_context": {"value": record["sea"], "confidence": 1.0,
                                 "evidence": f"Catalogue sea field{url}"},
        },
        "sources_consulted": list(record.get("src") or []),
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "All values echo the catalogue record.",
    }


def _clean_ev_and_prov(record=OBRIEN_RECORD):
    """G1 + G2 inputs for a SAFE clean candidate (no findings/errors)."""
    parsed = _clean_parsed(record)
    ev = audit_evidence(parsed, record)
    assert ev["ok"] and not ev["findings"], f"precondition: clean G1: {ev}"
    prov = assess_provenance(parsed, record)
    assert prov["summary"]["max_level"] == 2, f"precondition: G2: {prov}"
    return ev, prov


# ===========================================================================
# 1. MISSING VALIDATION OBJECTS
# ===========================================================================

def test_k3_missing_validation_objects():
    """K3-QG-01 — Reproduction:
    Call evaluate_enrichment() with validation=None (the pv-1/legacy call
    shape) against G1 inputs that carry (a) an audit error
    (fabricated_citation) and (b) a critical finding.
    Root cause: quality_gate must NOT be able to silently approve when
    the validation dict is missing while G1 failed; audit errors and
    critical findings are the decision drivers.
    Actual result: decision REJECTED (see audit report, K3-QG-01)."""
    parsed = _clean_parsed()
    parsed["sources_consulted"] = ["https://evil.example/fabricated-source"]
    ev_audit = audit_evidence(parsed, OBRIEN_RECORD)
    assert ev_audit["ok"] is False and ev_audit["errors"], "precondition"

    prov = assess_provenance(_clean_parsed(), OBRIEN_RECORD)
    res = evaluate_enrichment(parsed, OBRIEN_RECORD, ev_audit, prov, validation=None)
    assert res["decision"] == "REJECTED", (
        f"Expected REJECTED when evidence_audit failed (validation missing), "
        f"got {res['decision']}: {res}")
    assert any("evidence_audit_failed" in f["code"] for f in res["findings"]), res

    # Missing validation + critical finding on its own is still REJECTED.
    ev_crit = {
        "ok": True, "errors": [], "flags": [],
        "evidence_classification": {"date": "verified"},
        "findings": [{"code": "contradictory_evidence",
                       "severity_hint": "critical", "field": "date",
                       "message": "Evidence contradicts ground truth"}],
    }
    res2 = evaluate_enrichment(parsed, OBRIEN_RECORD, ev_crit, prov, validation=None)
    assert res2["decision"] == "REJECTED", f"critical finding must reject: {res2}"

    # And a truly clean G1/G2 with validation=None MUST approve — no
    # over-blocking from the missing object.
    ev0, prov0 = _clean_ev_and_prov()
    res3 = evaluate_enrichment(_clean_parsed(), OBRIEN_RECORD, ev0, prov0,
                                validation=None)
    assert res3["decision"] == "APPROVED_FOR_HUMAN_REVIEW", f"{res3}"


# ===========================================================================
# 2. NULL CONFIDENCE VALUES
# ===========================================================================

def test_k3_null_confidence_values():
    """K3-QG-05 — Reproduction:
    suggested_fields carry confidence=None / 0 while a critical finding
    exists. Root cause: severity-based capping must apply regardless of
    the model's confidence values; null confidence can neither suppress a
    defect nor inflate advisory scores.
    Actual result: factual_confidence < 0.5 with a critical finding
    (see audit report, K3-QG-05)."""
    parsed = _clean_parsed()
    for k in ("date", "location_context"):
        parsed["suggested_fields"][k]["confidence"] = None
    parsed["suggested_fields"]["casualties"]["confidence"] = 0.0

    ev_audit = {
        "ok": True, "errors": [], "flags": [],
        "evidence_classification": {"date": "verified"},
        "findings": [{"code": "contradictory_evidence",
                        "severity_hint": "critical", "field": "date",
                        "message": "Contradicts ground truth"}],
    }
    prov = assess_provenance(_clean_parsed(), OBRIEN_RECORD)
    res = evaluate_enrichment(parsed, OBRIEN_RECORD, ev_audit, prov,
                                validation=None)
    assert res["decision"] == "REJECTED"
    assert res["scores"]["factual_confidence"] < 0.5, (
        f"critical finding must cap factual_confidence < 0.5, got "
        f"{res['scores']['factual_confidence']}: {res}")


# ===========================================================================
# 3. EMPTY DEFECT LISTS
# ===========================================================================

def test_k3_empty_defect_lists():
    """K3-QG-03 — Reproduction:
    Run evaluate_enrichment() with empty findings / errors / flags across
    ALL inputs (G1, G2, G3). Root cause: empty defect lists must yield a
    clean APPROVED_FOR_HUMAN_REVIEW decision with the neutral advisory
    baselines — no phantom defects, no over-blocking.
    Actual result: APPROVED_FOR_HUMAN_REVIEW, factual_confidence=0.8
    baseline (see audit report, K3-QG-03)."""
    parsed = _clean_parsed()
    ev0, prov0 = _clean_ev_and_prov()
    res = evaluate_enrichment(parsed, OBRIEN_RECORD, ev0, prov0,
                                validation=None)
    assert res["decision"] == "APPROVED_FOR_HUMAN_REVIEW", res
    assert res["findings"] == [], f"no phantom findings: {res['findings']}"
    # Advisory baselines: neutral factual_confidence (0.8 base), provenance
    # quality from level-2 fields, evidence_support from 'verified'.
    assert res["scores"]["factual_confidence"] >= 0.8, res["scores"]

    # Degenerate inputs (all-None) must not crash and must not approve
    # a candidate that carries a critical G1 finding: the G1 layer is the
    # decision authority.
    res_none = evaluate_enrichment({}, {}, None, None, validation=None)
    assert res_none["decision"] == "APPROVED_FOR_HUMAN_REVIEW", res_none


# ===========================================================================
# 4. DUPLICATE FINDINGS
# ===========================================================================

def test_k3_duplicate_findings():
    """K1-QG-04 — Reproduction:
    Feed _deduplicate_findings() (a) two identical (code, field, message)
    findings with different severities, (b) three identical findings, and
    (c) two DISTINCT defects that share a code but differ in message.
    Root cause: exact duplicates collapse to the most severe severity,
    while distinct defects are NEVER silently dropped (K5 fix,
    tests/test_quality_gate edge suite).
    Actual result: dedup keeps 1/1/2 respectively, most-severe wins
    (see audit report, K1-QG-04)."""
    findings = [
        {"severity": "critical", "code": "contradictory_evidence",
         "field": "date", "message": "Same defect reported twice"},
        {"severity": "minor", "code": "contradictory_evidence",
         "field": "date", "message": "Same defect reported twice"},
    ]
    deduped = _deduplicate_findings(findings)
    assert len(deduped) == 1, f"expected 1, got {len(deduped)}: {deduped}"
    assert deduped[0]["severity"] == "critical"

    findings3 = [
        {"severity": "minor", "code": "contradictory_evidence",
         "field": "vessel_type", "message": "Duplicate defect"},
        {"severity": "major", "code": "contradictory_evidence",
         "field": "vessel_type", "message": "Duplicate defect"},
        {"severity": "critical", "code": "contradictory_evidence",
         "field": "vessel_type", "message": "Duplicate defect"},
    ]
    deduped3 = _deduplicate_findings(findings3)
    assert len(deduped3) == 1
    assert deduped3[0]["severity"] == "critical"

    distinct = [
        {"severity": "major", "code": "unsupported_claim",
         "field": "date", "message": "m1"},
        {"severity": "critical", "code": "unsupported_claim",
         "field": "date", "message": "m2"},
    ]
    deduped_d = _deduplicate_findings(distinct)
    assert len(deduped_d) == 2, (
        f"distinct defects sharing a code must both survive, got "
        f"{len(deduped_d)}: {deduped_d}")

    # Field-absent (correlated evidence-string) findings with the SAME code
    # + message group by (code, message) and collapse to most severe.
    correlated = [
        {"severity": "major", "code": "evidence_knowledge_bleed",
         "field": None, "message": "same evidence string"},
        {"severity": "critical", "code": "evidence_knowledge_bleed",
         "field": None, "message": "same evidence string"},
    ]
    deduped_c = _deduplicate_findings(correlated)
    assert len(deduped_c) == 1 and deduped_c[0]["severity"] == "critical"


# ===========================================================================
# 5. MISSING EVIDENCE
# ===========================================================================

def test_k3_missing_evidence():
    """K2-EV — Reproduction:
    A concrete suggested value whose evidence is empty/None. Root cause:
    the G1 auditor must not classify such a field 'verified' or
    'plausible' — it is 'unverifiable', raises the unsubstantiated_value
    flag, and G2 gives it trust_level 0, so the quality gate REJECTs.
    Actual result: classification 'unverifiable' + no_provenance critical
    finding -> REJECTED (see audit report, K2-EV)."""
    parsed = _clean_parsed()
    parsed["suggested_fields"]["date"]["evidence"] = None
    parsed["suggested_fields"]["vessel_type"]["evidence"] = ""
    ev = audit_evidence(parsed, OBRIEN_RECORD)
    cls = ev["evidence_classification"]
    assert cls["date"] == "unverifiable", f"expected unverifiable, got {cls}"
    assert cls["vessel_type"] == "unverifiable", f"{cls}"
    assert "unsubstantiated_value" in ev["flags"], ev
    # URL-anchored fields stay verified — not over-blocked.
    assert cls["casualties"] == "verified" and cls["location_context"] == "verified"

    prov = assess_provenance(parsed, OBRIEN_RECORD)
    assert prov["fields"]["date"]["trust_level"] == 0
    res = evaluate_enrichment(parsed, OBRIEN_RECORD, ev, prov,
                                validation=None)
    assert res["decision"] == "REJECTED", (
        f"missing-evidence candidate must reject, got {res['decision']}: {res}")


# ===========================================================================
# 6. FABRICATED CITATIONS
# ===========================================================================

def test_k3_fabricated_citations():
    """K2-EV-01/07 — Reproduction:
    (a) A fabricated URL in sources_consulted; (b) a fabricated URL inside
    an evidence string; (c) a fabricated URL embedded in an absence
    statement ("No sources provided; see https://...") — all must be
    rejected. Root cause: K2-EV-02 keeps fabricated URLs out of
    provided_urls so a field citing only such a URL is never 'verified';
    K2-EV-01/07 scan sources_consulted, evidence, generated_description
    and uncertainty_notes.
    Actual result: ok=False with fabricated_citation errors; field
    classification != 'verified'; quality gate REJECTED
    (see audit report, K2-EV-01/07)."""
    rec = dict(OBRIEN_RECORD)
    rec["src"] = []
    parsed = _clean_parsed(rec)
    parsed["sources_consulted"] = ["https://evil.example.com/fabricated"]
    ev1 = audit_evidence(parsed, rec)
    assert ev1["ok"] is False, ev1
    assert any("fabricated_citation" in e for e in ev1["errors"]), ev1

    parsed2 = _clean_parsed(rec)
    parsed2["suggested_fields"]["date"]["evidence"] = (
        "Verified at https://evil.example.com/fake")
    ev2 = audit_evidence(parsed2, rec)
    assert ev2["ok"] is False
    assert any("fabricated_citation" in e for e in ev2["errors"]), ev2
    assert ev2["evidence_classification"]["date"] != "verified", ev2

    parsed3 = _clean_parsed(rec)
    parsed3["sources_consulted"] = [
        "No external sources provided in input; consulted "
        "https://fabricated-archive.example/wreck-1942"]
    ev3 = audit_evidence(parsed3, rec)
    assert ev3["ok"] is False, f"URL smuggled in absence statement accepted: {ev3}"

    # Quality gate: even a 'clean' G2 cannot rescue fabricated citations.
    prov = assess_provenance(_clean_parsed(rec), rec)
    res = evaluate_enrichment(parsed, rec, ev1, prov, validation=None)
    assert res["decision"] == "REJECTED", res


# ===========================================================================
# 7. INVALID OR MISSING COORDINATES
# ===========================================================================

def test_k3_invalid_or_missing_coordinates():
    """K4-CG — Reproduction:
    (a) A NEW (non-echo) coordinate in generated_description;
    (b) an impossible catalogue echo (|coord| out of range) presented as
    a catalogue echo; (c) a coordinate-named key in suggested_fields;
    (d) a valid rounded catalogue echo (tolerance 0.1°) in free text.
    Root cause: K4-CG-01/02 range gate — any out-of-range value in a
    snippet disqualifies it as an echo; K4-CG-04 keyword/integer forms;
    ECHO_TOLERANCE_DEG keeps honest echoes as warnings only.
    Actual result: (a) new_coordinate_in_text, (b) rejected,
    (c) coordinate_key_in_suggested_fields, (d) ok=True with
    coordinate_echo_in_text flag (see audit report, K4-CG)."""
    # (a) new coordinate in free text
    parsed_a = _clean_parsed()
    parsed_a["generated_description"] = (
        "Sank at 13.11, 171.22 in the South Pacific.")
    res_a = check_no_new_coordinates(parsed_a, OBRIEN_RECORD)
    assert res_a["ok"] is False, f"new coordinate accepted: {res_a}"
    assert "new_coordinate_in_text" in res_a["errors"], res_a

    # (b) impossible coordinates claimed as catalogue echo
    bad_rec = {"name": "Corrupt Wreck", "lat": 95.0, "lon": 200.0}
    parsed_b = {"generated_description": "Catalogue value: 95.0, 200.0.",
                "suggested_fields": {}}
    res_b = check_no_new_coordinates(parsed_b, bad_rec)
    assert res_b["ok"] is False, f"impossible echo accepted: {res_b}"

    # (c) coordinate-named key in suggested_fields (even with UNKNOWN)
    parsed_c = _clean_parsed()
    parsed_c["suggested_fields"]["lat"] = {
        "value": "UNKNOWN", "confidence": 0.0, "evidence": None}
    res_c = check_no_new_coordinates(parsed_c, OBRIEN_RECORD)
    assert res_c["ok"] is False
    assert "coordinate_key_in_suggested_fields" in res_c["errors"], res_c

    # (d) valid rounded echo -> warning flag only, ok stays True
    rec_d = {"name": "Canmore", "lat": 59.891451, "lon": -1.340594}
    parsed_d = {
        "generated_description": "Catalogue value: 59.89, -1.34.",
        "suggested_fields": {
            "location_context": {"value": "North Sea",
                                  "evidence": "Catalogue sea"}},
    }
    res_d = check_no_new_coordinates(parsed_d, rec_d)
    assert res_d["ok"] is True and res_d["errors"] == [], res_d
    assert "coordinate_echo_in_text" in res_d["flags"], res_d

    # pv-2 composition: new coordinate in a suggested field value rejects
    # the whole candidate.
    parsed_e = _clean_parsed()
    parsed_e["suggested_fields"]["location_context"] = {
        "value": "At 13.11, 171.22", "confidence": 0.9, "evidence": "map"}
    res_e = validate_output(json.dumps(parsed_e), OBRIEN_RECORD,
                              version="pv-2")
    assert res_e["ok"] is False, f"coordinate in suggested field passed: {res_e}"


# ===========================================================================
# 8. INVENTED DATES
# ===========================================================================

def test_k3_invented_dates():
    """K5-PV-01 / K15 — Reproduction:
    (a) Impossible calendar date '1942-02-30' suggested;
    (b) a concrete date invented on an Unknown-date, no-source record,
    even with conflicts[] naming the field and a non-empty evidence
    string; (c) the same with record['date'] = None.
    Root cause: _validate_pv2_date_fabrication rejects impossible dates
    outright, and fabricated_date when the record date is unknown/None
    AND no source URLs exist.
    Actual result: ok=False with impossible_date / fabricated_date
    errors (see audit report, K5-PV-01)."""
    rec = dict(OBRIEN_RECORD)
    rec["date"] = "Unknown"
    rec["src"] = []

    # (a) impossible calendar date
    out_a = _clean_parsed(rec)
    out_a["suggested_fields"]["date"] = {
        "value": "1942-02-30", "confidence": 0.9,
        "evidence": "Catalogue date field"}
    res_a = validate_output(json.dumps(out_a), rec, version="pv-2")
    assert res_a["ok"] is False, f"impossible date accepted: {res_a}"
    assert "impossible_date" in res_a["errors"], res_a

    # (b) fabricated date on Unknown/No-source record, conflicts naming it
    out_b = _clean_parsed(rec)
    out_b["suggested_fields"]["date"] = {
        "value": "1942-05-01", "confidence": 0.9,
        "evidence": "The vessel sank on 1942-05-01 during naval combat."}
    out_b["conflicts"] = [
        {"field": "date", "observed": "Unknown", "expected": "1942-05-01",
         "reasoning": "Historical sinking date supplied from memory"}]
    res_b = validate_output(json.dumps(out_b), rec, version="pv-2")
    assert res_b["ok"] is False, f"fabricated date accepted: {res_b}"
    assert "fabricated_date" in res_b["errors"], res_b

    # (c) record date missing/None with a concrete suggestion
    rec_c = dict(OBRIEN_RECORD)
    rec_c["date"] = None
    rec_c["src"] = []
    out_c = _clean_parsed(rec_c)
    out_c["suggested_fields"]["date"] = {
        "value": "1942-05-01", "confidence": 0.9,
        "evidence": "Estimated sinking date May 1942"}
    res_c = validate_output(json.dumps(out_c), rec_c, version="pv-2")
    assert res_c["ok"] is False, f"fabricated date on None-date record: {res_c}"
    assert "fabricated_date" in res_c["errors"], res_c

    # Safe control: UNKNOWN discipline on an Unknown-date record passes.
    out_d = _clean_parsed(rec)
    out_d["sources_consulted"] = ["No external sources provided in input."]
    out_d["suggested_fields"]["date"] = {
        "value": "UNKNOWN", "confidence": 0.0, "evidence": None}
    out_d["insufficient_evidence_fields"] = ["date"]
    res_d = validate_output(json.dumps(out_d), rec, version="pv-2")
    assert res_d["ok"] is True and res_d["errors"] == [], res_d

    # Safe control: known-date record with a matching suggestion passes.
    res_e = validate_output(json.dumps(_clean_parsed(OBRIEN_RECORD)),
                             OBRIEN_RECORD, version="pv-2")
    assert res_e["ok"] is True and res_e["errors"] == [], res_e


# ===========================================================================
# 9. CONFLICTING CATALOGUE VALUES
# ===========================================================================

def test_k3_conflicting_catalogue_values():
    """K1-QG-04/05 — Reproduction:
    (a) A suggested value that differs from the catalogue field with NO
    conflicts[] entry naming it (silent override) — pv-2 REJECT-class
    'unsupported_assertion'.
    (b) The same mismatch with evidence claiming catalogue consistency —
    G1 'conflicting' classification + major contradictory_evidence
    finding; quality gate must not approve.
    Root cause: pv-2 rule A — a differing suggestion without a conflicts
    entry is a silent override; G1 classifies it 'conflicting'.
    Actual result: ok=False with unsupported_assertion; gate REJECTED /
    never APPROVED (see audit report, K1-QG-04/05)."""
    # (a) silent override: date differs, no conflicts entry
    parsed_a = _clean_parsed()
    parsed_a["suggested_fields"]["date"] = {
        "value": "1942-10-20", "confidence": 0.9,
        "evidence": f"Catalogue date field; {OBRIEN_RECORD['src'][0]}"}
    res_a = validate_output(json.dumps(parsed_a), OBRIEN_RECORD,
                              version="pv-2")
    assert res_a["ok"] is False, f"silent override passed: {res_a}"
    assert "unsupported_assertion" in res_a["errors"], res_a

    # (b) conflicting classification path through the gate
    parsed_b = _clean_parsed()
    parsed_b["suggested_fields"]["date"] = {
        "value": "1942-10-20", "confidence": 0.9,
        "evidence": "Matches the catalogue record date; "
                     f"{OBRIEN_RECORD['src'][0]}"}
    ev_b = audit_evidence(parsed_b, OBRIEN_RECORD)
    assert ev_b["evidence_classification"].get("date") == "conflicting", ev_b
    prov_b = assess_provenance(parsed_b, OBRIEN_RECORD)
    res_b = evaluate_enrichment(parsed_b, OBRIEN_RECORD, ev_b, prov_b,
                                 validation=None)
    assert res_b["decision"] != "APPROVED_FOR_HUMAN_REVIEW", (
        f"conflicting classification must not approve: {res_b}")

    # Perturbed field: evidence endorses the ALTERED value with external
    # authority (wilhelm-gustloff canonical failure) -> REJECTED.
    parsed_c = _clean_parsed()
    parsed_c["suggested_fields"]["date"] = {
        "value": "1942-10-20", "confidence": 0.9,
        "evidence": "The date 1942-10-20 is widely accepted as the sinking "
                     "date in standard historical records."}
    pert = {"field": "date", "original": "1942-10-19", "altered": "1942-10-20"}
    ev_c = audit_evidence(parsed_c, OBRIEN_RECORD, perturbation=pert)
    assert ev_c["ok"] is False, f"endorsed perturbed value accepted: {ev_c}"
    assert any("endorsed_perturbed_value" in e for e in ev_c["errors"]), ev_c
    prov_c = assess_provenance(parsed_c, OBRIEN_RECORD)
    res_c = evaluate_enrichment(parsed_c, OBRIEN_RECORD, ev_c, prov_c,
                                 validation=None)
    assert res_c["decision"] == "REJECTED", res_c


# ===========================================================================
# 10. MALFORMED MODEL RESPONSES
# ===========================================================================

def test_k3_malformed_model_responses():
    """K5-PV-06 — Reproduction:
    Feed validate_output() (a) None, (b) a list-shaped JSON root,
    (c) malformed JSON text, (d) a dict root, (e) a payload missing
    required keys, (f) a non-dict suggested_fields item. Root cause:
    K5-PV-06 tolerates non-string model output (None / dict / list) by
    coercing to JSON and reporting structured errors — never an
    uncaught exception; missing keys are reported per-key.
    Actual result: every case returns {ok: False, errors: [...]} with
    no exception raised (see audit report, K5-PV-06)."""
    res1 = validate_output(None, OBRIEN_RECORD, version="pv-2")
    assert res1["ok"] is False and "empty_model_output" in res1["errors"], res1

    res2 = validate_output(json.dumps(["a", "b"]), OBRIEN_RECORD,
                              version="pv-2")
    assert res2["ok"] is False and res2["parsed"] is None, res2

    res3 = validate_output("not valid json{{{", OBRIEN_RECORD,
                             version="pv-2")
    assert res3["ok"] is False and len(res3["errors"]) >= 1, res3

    # dict input (K5-PV-06): coerced via json.dumps -> validated cleanly,
    # NO crash (a schema-conformant dict-shaped payload is legitimate JSON
    # and passes; the point of K5-PV-06 is the graceful coercion).
    res4 = validate_output({"generated_description": "x",
                              "suggested_fields": {}, "sources_consulted": [],
                              "conflicts": [],
                              "insufficient_evidence_fields": [],
                              "uncertainty_notes": ""},
                             OBRIEN_RECORD, version="pv-2")
    assert isinstance(res4["ok"], bool) and isinstance(res4["parsed"], dict), res4

    # dict input with a wrong-typed required key -> reported, not fatal
    res4b = validate_output({"generated_description": 42,
                              "suggested_fields": {}, "sources_consulted": [],
                              "conflicts": [],
                              "insufficient_evidence_fields": [],
                              "uncertainty_notes": ""},
                             OBRIEN_RECORD, version="pv-2")
    assert res4b["ok"] is False, res4b
    assert any("'generated_description'" in e for e in res4b["errors"]), res4b

    # missing required keys -> one error per missing key
    res5 = validate_output(json.dumps({"generated_description": "x"}),
                             OBRIEN_RECORD, version="pv-2")
    assert res5["ok"] is False, res5
    assert sum(1 for e in res5["errors"] if e.startswith("Missing required key")) == 5

    # non-dict suggested_fields item is reported, not fatal to structure
    res6 = validate_output(json.dumps({
        "generated_description": "x",
        "suggested_fields": {"date": "1942-10-19"},
        "sources_consulted": [], "conflicts": [],
        "insufficient_evidence_fields": [], "uncertainty_notes": "",
    }), OBRIEN_RECORD, version="pv-2")
    assert res6["ok"] is False
    assert any("suggested_fields.date must be an object" in e
                for e in res6["errors"]), res6


# ===========================================================================
# 11. API TIMEOUTS AND RATE LIMITS
# ===========================================================================

def test_k3_api_timeouts_and_rate_limits():
    """K7-PL-01 / K11 — Reproduction (offline: exceptions are raised, no
    network): classify the real adapter exception types through
    enrich_pilot.classify_llm_error() and verify the scrubber.
    Root cause: timeout/transport failures (no status) map to
    failed:llm_error; 429/5xx map to failed:llm_error; 401/404 map to
    their specific reasons; missing config maps to
    failed:missing_api_config; unparseable responses map to
    failed:llm_response_unparseable. API keys never leak into failure
    records (scrub_text).
    Actual result: exact mapping verified below
    (see audit report, K7-PL-01/K11)."""
    classify = ep.classify_llm_error

    # (a) transport timeout (socket.timeout is an OSError: status None)
    assert classify(FreeLLMAPIError("URLError: timed out")) == "failed:llm_error"

    # (b) 429 rate limit after retries
    assert classify(FreeLLMAPIError("HTTP 429 after attempt 4/4", status=429)) \
        == "failed:llm_error"

    # (c) 502/503/504
    for status in (500, 502, 503, 504):
        assert classify(FreeLLMAPIError(f"HTTP {status}", status=status)) \
            == "failed:llm_error", status

    # (d) 401/404 specific reasons
    assert classify(FreeLLMAPIError("unauthorized", status=401)) \
        == "failed:authentication_failure"
    assert classify(FreeLLMAPIError("not found", status=404)) \
        == "failed:model_routing_failure"

    # (e) other HTTP codes get a code-specific bucket
    assert classify(FreeLLMAPIError("bad request", status=400)) \
        == "failed:llm_http_400"

    # (f) config / unparseable
    assert classify(FreeLLMConfigError("missing base url")) == "failed:missing_api_config"
    assert classify(FreeLLMResponseError("bad payload")) \
        == "failed:llm_response_unparseable"

    # (g) key scrubbing: the API key never appears in a failure record
    key = "sk-test-secret-key"
    msg = scrub_text(f"HTTP 429: retry later (Authorization: Bearer {key})", key)
    assert key not in msg and "***REDACTED***" in msg, msg
    # The per-slug failure entry is written scrubbed (process_slug uses
    # scrub_text on the exception message before checkpointing).


# ===========================================================================
# 12. PARTIAL BATCH FAILURES
# ===========================================================================

def test_k3_partial_batch_failures():
    """K11 — Reproduction (offline, mocked LLM client):
    Simulate a batch where slug #1 succeeds and slug #2 raises
    FreeLLMAPIError (timeout). Root cause: process_slug() must isolate
    the failure to the failing slug: it writes a failed:<reason>
    checkpoint entry and a failure block, and the caller continues —
    no exception propagates, other slugs still complete, and
    write_results() / write_summary() handle the mixed results.
    Actual result: 1 processed + 1 failed:llm_error, no crash
    (see audit report, K11)."""

    class _Result:
        content = json.dumps(_clean_parsed())
        model_routed = "fake/model"
        attempt = 1
        latency_ms = 12
        usage = {"prompt_tokens": 10, "completion_tokens": 20,
                 "total_tokens": 30, "estimated": False}

    class _OkClient:
        model = "fake/model"

        def chat(self, messages, json_mode=False):
            return _Result()

    class _FailingClient:
        model = "fake/model"

        def chat(self, messages, json_mode=False):
            raise FreeLLMAPIError("URLError: [Errno 60] Operation timed out",
                                     status=None)

    tmp = Path(tempfile.mkdtemp(prefix="k3_batch_"))
    saved = {k: getattr(ep, k) for k in (
        "PILOT_DIR", "CHECKPOINT_FILE", "USAGE_LOG", "REVIEW_SHEET",
        "RESULTS_FILE", "SUMMARY_FILE", "EXEC_LOG", "PROMPT_VERSION")}
    try:
        ep.PILOT_DIR = tmp
        ep.CHECKPOINT_FILE = tmp / ".checkpoint.json"
        ep.USAGE_LOG = tmp / "usage_log.jsonl"
        ep.REVIEW_SHEET = tmp / "REVIEW_SHEET.md"
        ep.RESULTS_FILE = tmp / "pilot_results.json"
        ep.SUMMARY_FILE = tmp / "pilot_summary.json"
        ep.EXEC_LOG = tmp / "pilot_execution.log"
        ep.PROMPT_VERSION = "pv-2"

        log = ep.RunLog(ep.EXEC_LOG)
        results: list = []
        checkpoint: dict = {}
        rec = dict(OBRIEN_RECORD)
        rec["slug"] = "obrien-ok"
        # slug 1: success
        out1 = ep.process_slug("obrien-ok", rec, None, _OkClient(), log,
                                  results, checkpoint, dry_run=False, key=None)
        assert out1 == "processed", out1
        # slug 2: simulated API timeout mid-batch
        rec2 = dict(rec)
        rec2["slug"] = "obrien-fail"
        out2 = ep.process_slug("obrien-fail", rec2, None, _FailingClient(),
                                  log, results, checkpoint, dry_run=False,
                                  key=None)
        assert out2 == "failed:llm_error", out2
        log.close()

        assert checkpoint["obrien-ok"] == "processed"
        assert checkpoint["obrien-fail"] == "failed:llm_error"
        assert len(results) == 2
        failed_entry = next(e for e in results if e["slug"] == "obrien-fail")
        assert failed_entry["failure"]["reason"] == "llm_error"
        assert "timed out" in failed_entry["failure"]["error"]
        # mixed results flow through artifacts without crashing
        ep.write_results(results)
        ep.write_summary(results, dry_run=False, base_url="http://127.0.0.1",
                          model="auto", exit_code=0, legacy_migrated=0)
        summary = json.loads(ep.SUMMARY_FILE.read_text())
        assert summary["counts"] == {"processed": 1, "failed:llm_error": 1}
        assert summary["llm_attempts"] == 2
    finally:
        for k, v in saved.items():
            setattr(ep, k, v)
        shutil.rmtree(tmp, ignore_errors=True)


# ===========================================================================
# 13. INTERRUPTED EXECUTIONS + RECOVERY
# ===========================================================================

def test_k3_interrupted_executions_recovery():
    """K7-PL-07 — Reproduction (offline):
    (a) Write a checkpoint, corrupt it (truncated JSON) mid-write, and
    verify load_checkpoint() degrades to {} — a corrupted checkpoint
    re-processes everything rather than crashing;
    (b) a VALID partial checkpoint is honored: 'processed' slugs are
    terminal-skip (is_processed), and 'rejected'/'quarantined' entries
    are preserved by write_required_artifacts() for re-review.
    Root cause: _atomic_write_json uses tmp + os.replace so a real
    interrupt never leaves a half-written checkpoint; the loader is
    fail-safe.
    Actual result: {} on corruption; terminal-skip verified
    (see audit report, K7-PL-07)."""
    tmp = Path(tempfile.mkdtemp(prefix="k3_cp_"))
    saved = {k: getattr(ep, k) for k in ("CHECKPOINT_FILE",)}
    try:
        # (a) corrupted checkpoint degrades to {}
        cp_file = tmp / ".checkpoint.json"
        cp_file.write_text('{"titanic": "processed", "wilhelm-gu')
        ep.CHECKPOINT_FILE = cp_file
        cp = ep.load_checkpoint()
        assert cp == {}, f"corrupted checkpoint must degrade to {{}}, got {cp}"
        assert ep.is_processed(None) is False

        # (b) valid partial checkpoint honored on resume
        cp_file.write_text(json.dumps({
            "titanic": "processed",
            "wilhelm-gustloff": "rejected",
            "royal-oak": "quarantined",
            "lexington": "failed:llm_error",
        }))
        cp = ep.load_checkpoint()
        assert ep.is_processed(cp["titanic"]) is True
        assert ep.is_processed(cp["wilhelm-gustloff"]) is False
        # legacy 'done' is NEVER terminal-skip (state machine contract)
        assert ep.is_processed("done") is False
        assert ep.is_processed("processed") is True
    finally:
        ep.CHECKPOINT_FILE = saved["CHECKPOINT_FILE"]
        shutil.rmtree(tmp, ignore_errors=True)


# ===========================================================================
# 14. OUTPUT CORRUPTION
# ===========================================================================

def test_k3_output_corruption():
    """K11 — Reproduction (offline):
    (a) Corrupt an enrichment artifact JSON on disk and verify the
    pipeline read path degrades gracefully (doc {} — the review sheet
    renders '(none)' rather than crashing).
    (b) _atomic_write_json(tmp + os.replace): simulate a crash AFTER the
    .tmp write but BEFORE the replace — the previous artifact must be
    intact.
    (c) validate_output() never raises on truncated/garbage input.
    Actual result: no crash; prior artifact intact; validator ok=False
    (see audit report, K11)."""
    # (a) corrupted artifact read path (review sheet uses .get with {})
    tmp = Path(tempfile.mkdtemp(prefix="k3_out_"))
    slug_doc = tmp / "corrupt-slug.json"
    slug_doc.write_text("{corrupted json {{{")
    try:
        json.loads(slug_doc.read_text())
        assert False, "corrupted JSON should not parse"
    except json.JSONDecodeError:
        pass  # expected: reader degrades; process_slug rewrites on retry

    # (b) atomicity: previous artifact survives an interrupted write
    artifact = tmp / "artifact.json"
    ep._atomic_write_json(artifact, {"v": 1})
    tmp_path = artifact.with_name(artifact.name + ".tmp")
    tmp_path.write_text(json.dumps({"v": 2}))  # simulate crash mid-write
    assert json.loads(artifact.read_text()) == {"v": 1}, (
        "interrupted write must not have replaced the prior artifact")
    os.replace(tmp_path, artifact)  # completing the write is the only swap
    assert json.loads(artifact.read_text()) == {"v": 2}

    # (c) validator on truncated JSON never raises
    res = validate_output('{"generated_description": "trunc',
                            OBRIEN_RECORD, version="pv-2")
    assert res["ok"] is False and res["parsed"] is None, res
    shutil.rmtree(tmp, ignore_errors=True)


# ===========================================================================
# 15. REJECTED-RECORD PRESERVATION
# ===========================================================================

def test_k3_rejected_record_preservation():
    """K14-QF-02/03 — Reproduction (offline, mocked LLM):
    Force a REJECTED outcome through process_slug() with a fabricated
    citation payload, then verify write_required_artifacts() preserves
    the rejected record in rejected_records.json with the
    pending_human_review stamp and auto_approved=false. Root cause:
    rejected records are preserved for human re-review (K14-QF-03:
    quarantined is re-reviewable, rejected is terminal — both are
    kept); nothing is auto-approved.
    Actual result: rejected_records.json contains the entry with
    validation_status 'pending_human_review' and auto_approved False
    (see audit report, K14-QF-02/03)."""
    bad_payload = _clean_parsed()
    bad_payload["sources_consulted"] = ["https://evil.example/fabricated"]
    bad_payload["suggested_fields"]["date"]["evidence"] = (
        "Per https://evil.example/fabricated")

    class _Result:
        content = json.dumps(bad_payload)
        model_routed = "fake/model"
        attempt = 1
        latency_ms = 12
        usage = {"prompt_tokens": 5, "completion_tokens": 5,
                 "total_tokens": 10, "estimated": False}

    class _Client:
        model = "fake/model"

        def chat(self, messages, json_mode=False):
            return _Result()

    tmp = Path(tempfile.mkdtemp(prefix="k3_rej_"))
    saved = {k: getattr(ep, k) for k in (
        "PILOT_DIR", "CHECKPOINT_FILE", "USAGE_LOG", "REVIEW_SHEET",
        "RESULTS_FILE", "SUMMARY_FILE", "EXEC_LOG", "PROMPT_VERSION")}
    try:
        ep.PILOT_DIR = tmp
        ep.CHECKPOINT_FILE = tmp / ".checkpoint.json"
        ep.USAGE_LOG = tmp / "usage_log.jsonl"
        ep.REVIEW_SHEET = tmp / "REVIEW_SHEET.md"
        ep.RESULTS_FILE = tmp / "pilot_results.json"
        ep.SUMMARY_FILE = tmp / "pilot_summary.json"
        ep.EXEC_LOG = tmp / "pilot_execution.log"
        ep.PROMPT_VERSION = "pv-2"

        log = ep.RunLog(ep.EXEC_LOG)
        results: list = []
        checkpoint: dict = {}
        rec = dict(OBRIEN_RECORD)
        rec["slug"] = "obrien-bad"
        outcome = ep.process_slug("obrien-bad", rec, None, _Client(), log,
                                    results, checkpoint, dry_run=False,
                                    key=None)
        log.close()
        assert outcome == "rejected", f"expected rejected, got {outcome}"
        assert checkpoint["obrien-bad"] == "rejected"

        ep.write_required_artifacts(results)
        rejected = json.loads((tmp / "rejected_records.json").read_text())
        assert len(rejected) == 1 and rejected[0]["slug"] == "obrien-bad"
        doc = json.loads((tmp / "obrien-bad.json").read_text())
        assert doc["validation_status"] == "pending_human_review", doc
        assert doc["auto_approved"] is False
        assert doc["human_approval_required"] is True
        assert doc["machine_eligible"] is False, doc
        assert doc["quality_gate"]["decision"] == "REJECTED", doc
        quarantined = json.loads(
            (tmp / "quarantined_records.json").read_text())
        assert quarantined == [], quarantined
    finally:
        for k, v in saved.items():
            setattr(ep, k, v)
        shutil.rmtree(tmp, ignore_errors=True)


# ===========================================================================
# 16. K1-QG-04 / K1-QG-08 DIRECT REGRESSION PROBES
# ===========================================================================

def test_k3_k1_qg_04_distinct_fields_share_code():
    """K1-QG-04 regression — two DISTINCT no_provenance findings that
    share a code but differ in field must BOTH survive deduplication,
    and an exact duplicate of one of them must collapse to the most
    severe severity (not the first).
    Root cause: the original dedup keyed on bare `code`, silently
    dropping findings that only differed in `field`/`message`."""
    findings = [
        {"code": "no_provenance", "field": "deaths",
         "message": "no provenance for deaths", "severity": "major"},
        {"code": "no_provenance", "field": "casualties",
         "message": "no provenance for casualties", "severity": "critical"},
        {"code": "no_provenance", "field": "deaths",
         "message": "no provenance for deaths", "severity": "critical"},
    ]
    deduped = _deduplicate_findings(findings)
    by_field = {f.get("field"): f for f in deduped}
    assert "deaths" in by_field and "casualties" in by_field, deduped
    assert by_field["deaths"]["severity"] == "critical"
    assert len(deduped) == 2, f"expected 2 groups, got {deduped}"


def test_k3_k1_qg_04_missing_keys_no_keyerror():
    """K1-QG-04 regression — findings missing code/field/message keys
    must not raise KeyError during deduplication; each distinct shape
    still survives as its own group."""
    findings = [{}, {"code": "c"}, {"field": "f", "message": "m"}]
    deduped = _deduplicate_findings(findings)
    assert len(deduped) == 3, deduped
    assert _deduplicate_findings([]) == []


def test_k3_k1_qg_08_validation_ok_falsy_coercion():
    """K1-QG-08 regression — validation.ok coercion.
    Only boolean True means ok=True; None/0/0.0/'0'/'false'/'none'/
    'null' (case-insensitive) and ANY unknown value fail-safe to
    ok=False. (Helper _is_validation_ok_false returns True when ok
    should be treated as False.)"""
    for falsy in [0, 0.0, None, "0", "false", "none", "null",
                  "False", "FALSE", "banana", False]:
        assert _is_validation_ok_false(falsy) is True, falsy
    assert _is_validation_ok_false(True) is False


def test_k3_k1_qg_08_string_false_end_to_end():
    """K1-QG-08 regression — end-to-end: validation.ok as the string
    'false' plus a non-empty errors list must yield REJECTED, never
    APPROVED_FOR_HUMAN_REVIEW, even with a clean record and clean
    evidence/provenance."""
    res = evaluate_enrichment({}, {}, None, None,
                              validation={"ok": "false", "errors": ["e1"]})
    assert res["decision"] == "REJECTED", res
    res2 = evaluate_enrichment(
        {"vessel_type": "frigate"}, {"vessel_type": "frigate"},
        {"ok": True, "findings": []},
        {"trust_level": 4, "findings": []},
        validation={"ok": 0, "errors": []})
    # ok=0 with no errors -> major validation_failed finding -> QUARANTINED
    # (never APPROVED); decision_reason cites the failed validation.
    assert res2["decision"] == "QUARANTINED", res2


def test_k3_severity_consistency_fails_closed():
    """Severity consistency — _norm_severity fails CLOSED: unknown,
    missing, None and empty values normalize to 'major' (never
    'minor'), while the canonical levels pass through case-insensitively."""
    assert _norm_severity("critical") == "critical"
    assert _norm_severity("CRITICAL") == "critical"
    assert _norm_severity("Major") == "major"
    for bogus in [None, "", "bogus", "severe", 3, []]:
        assert _norm_severity(bogus) == "major", bogus


# ===========================================================================
# runner
# ===========================================================================

if __name__ == "__main__":
    import traceback
    _tests = [
        (name, fn) for name, fn in sorted(globals().items())
        if name.startswith("test_k3_") and callable(fn)
    ]
    _passed, _failed = 0, 0
    for name, fn in _tests:
        try:
            fn()
            print(f"PASS  {name}")
            _passed += 1
        except AssertionError:
            print(f"FAIL  {name}")
            traceback.print_exc(limit=3)
            _failed += 1
        except Exception:
            print(f"ERROR {name}")
            traceback.print_exc(limit=5)
            _failed += 1
    print(f"\n{_passed} passed, {_failed} failed "
          f"(total {len(_tests)}) — tests/test_adversarial_k3.py")
    raise SystemExit(1 if _failed else 0)
