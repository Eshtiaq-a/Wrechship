#!/usr/bin/env python3
"""
tests/test_quality_gate.py — Phase 2G Wave 2 acceptance tests for
scripts/quality_gate.py.

Self-running script (no pytest dependency). Prints PASS/FAIL lines.
Run:  python3 tests/test_quality_gate.py
"""

import json
import os
import sys

# Resolve repo root relative to this file's location
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from scripts.quality_gate import (
    SEVERITIES,
    DECISIONS,
    evaluate_enrichment,
)  # noqa: E402

passed = 0
failed = 0

def check(condition, description):
    global passed, failed
    if condition:
        print(f"PASS: {description}")
        passed += 1
    else:
        print(f"FAIL: {description}")
        failed += 1


# ---------------------------------------------------------------------------
# Helper: minimal evidence audit fixture
# ---------------------------------------------------------------------------

def make_evidence_audit(findings=None, classification="verified"):
    return {
        "findings": findings or [],
        "classification": classification,
    }


# Helper: minimal provenance fixture
def make_provenance(fields=None):
    return {"fields": fields or {}}


# Helper: minimal validation fixture
def make_validation(errors=None, ok=True, perturbation_caught=False):
    return {"errors": errors or [], "ok": ok, "perturbation_caught": perturbation_caught}


# ===========================================================================
# Test 1: Interface check - constants exist
# ===========================================================================
print("=" * 60)
print("Test 1: Constants exist and have correct values")
print("=" * 60)

check(SEVERITIES == ("critical", "major", "minor"), "SEVERITIES = ('critical', 'major', 'minor')")
check(DECISIONS == ("APPROVED_FOR_HUMAN_REVIEW", "QUARANTINED", "REJECTED"), "DECISIONS = ('APPROVED_FOR_HUMAN_REVIEW', 'QUARANTINED', 'REJECTED')")

# ===========================================================================
# Test 2: Critical finding => REJECTED
# ===========================================================================
print("\n" + "=" * 60)
print("Test 2: Critical finding => REJECTED")
print("=" * 60)

audit = make_evidence_audit(
    findings=[{"severity_hint": "critical", "code": "fabricated_provenance", "message": "Fabricated provenance detected"}]
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(result["decision"] == "REJECTED", "Critical finding => REJECTED")
check(result["decision_reason"].startswith("Critical"), "Decision reason mentions critical")
check(any(f["severity"] == "critical" for f in result["findings"]), "Finding severity is critical")

# ===========================================================================
# Test 3: Major finding (no critical) => QUARANTINED
# ===========================================================================
print("\n" + "=" * 60)
print("Test 3: Major finding (no critical) => QUARANTINED")
print("=" * 60)

audit = make_evidence_audit(
    findings=[{"severity_hint": "major", "code": "unsupported_claim", "message": "Unsupported claim detected"}]
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(result["decision"] == "QUARANTINED", "Major finding (no critical) => QUARANTINED")
check(result["decision_reason"].startswith("Major"), "Decision reason mentions major")

# ===========================================================================
# Test 4: Minor/none => APPROVED_FOR_HUMAN_REVIEW
# ===========================================================================
print("\n" + "=" * 60)
print("Test 4: Minor/none => APPROVED_FOR_HUMAN_REVIEW")
print("=" * 60)

audit = make_evidence_audit(
    findings=[{"severity_hint": "minor", "code": "missing_citation", "message": "Missing optional citation"}]
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(result["decision"] == "APPROVED_FOR_HUMAN_REVIEW", "Only minor findings => APPROVED_FOR_HUMAN_REVIEW")
check("APPROVED" in result["decision_reason"], "Decision reason mentions approval")

# Test with no findings at all
audit = make_evidence_audit(findings=None)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(result["decision"] == "APPROVED_FOR_HUMAN_REVIEW", "No findings => APPROVED_FOR_HUMAN_REVIEW")

# ===========================================================================
# Test 5: Score advisory - high score + critical => still REJECTED
# ===========================================================================
print("\n" + "=" * 60)
print("Test 5: Score advisory - high score + critical => still REJECTED")
print("=" * 60)

audit = make_evidence_audit(
    findings=[{"severity_hint": "critical", "code": "fabricated_provenance", "message": "Fabricated provenance"}]
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance={  # Even with good provenance
        "fields": {
            "field1": {"trust_level": 4, "reason": "Good", "url": None, "url_valid": None},
        }
    },
    validation={"ok": True},  # High validation score
)
check(result["decision"] == "REJECTED", "High score + critical => still REJECTED (decision not upgraded)")
check(result["scores"]["overall"] > 0.8, "But overall score can be high (advisory)")
check(result["scores"]["factual_confidence"] > 0.8, "factual_confidence can be high (advisory)")

# ===========================================================================
# Test 6: Validation errors => REJECTED
# ===========================================================================
print("\n" + "=" * 60)
print("Test 6: Validation errors => REJECTED")
print("=" * 60)

result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=make_evidence_audit(findings=None),
    provenance=make_provenance(),
    validation={"errors": ["Invalid date format", "Missing required field"], "ok": False},
)
check(result["decision"] == "REJECTED", "Validation errors => REJECTED even without findings")
check("validation_error" in result["findings"][0]["code"] if result["findings"] else False, "Validation error appears as finding")

# ===========================================================================
# Test 7: Correlated signal dedup - knowledge-bleed + unsupported-claim from
#         same evidence string counted once
# ===========================================================================
print("\n" + "=" * 60)
print("Test 7: Correlated signal dedup counted once in scores")
print("=" * 60)

# Simulate: G1 knowledge-bleed flag + unsupported-claim finding from same evidence
audit = make_evidence_audit(
    findings=[
        {"severity_hint": "critical", "code": "knowledge_bleed", "message": "Evidence knowledge bleed detected"},
        {"severity_hint": "major", "code": "unsupported_claim", "message": "Unsupported claim from same evidence"},
    ]
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
# Both findings should exist but dedup should affect scores
critical_found = any(f["severity"] == "critical" for f in result["findings"])
check(critical_found, "Critical knowledge-bleed finding present (triggers REJECTED)")

# Check that scores reflect dedup - only one critical defect counted
# factual_confidence should be very low (1 critical defect)
check(result["scores"]["factual_confidence"] < 0.5, "fictional confidence low due to deduplicated critical defect")

# ===========================================================================
# Test 8: Provenance quality from G2 trust levels
# ===========================================================================
print("\n" + "=" * 60)
print("Test 8: Provenance quality from G2 trust levels")
print("=" * 60)

# All fields have trust_level 4 (highest quality)
prov = make_provenance(
    fields={
        "field1": {"trust_level": 4, "reason": "Direct support", "url": "http://example.com", "url_valid": True},
        "field2": {"trust_level": 4, "reason": "Direct support", "url": "http://example.org", "url_valid": True},
    }
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=make_evidence_audit(findings=None),
    provenance=prov,
)
# avg trust = 4.0, quality = 4.0/4.0 = 1.0
check(result["scores"]["provenance_quality"] == 1.0, "All trust level 4 => provenance_quality = 1.0")

# All fields have trust_level 0 (no evidence)
prov = make_provenance(
    fields={
        "field1": {"trust_level": 0, "reason": "No evidence", "url": None, "url_valid": None},
        "field2": {"trust_level": 0, "reason": "No evidence", "url": None, "url_valid": None},
    }
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=make_evidence_audit(findings=None),
    provenance=prov,
)
# avg trust = 0.0, quality = 0.0/4.0 = 0.0
check(result["scores"]["provenance_quality"] == 0.0, "All trust level 0 => provenance_quality = 0.0")

# Mixed trust levels
prov = make_provenance(
    fields={
        "field1": {"trust_level": 2, "reason": "URL validated", "url": "http://example.com", "url_valid": True},
        "field2": {"trust_level": 4, "reason": "Direct support", "url": "http://example.org", "url_valid": True},
    }
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=make_evidence_audit(findings=None),
    provenance=prov,
)
# avg trust = (2+4)/2 = 3.0, quality = 3.0/4.0 = 0.75
check(result["scores"]["provenance_quality"] == 0.75, f"Mixed trust levels => provenance_quality = {result['scores']['provenance_quality']}")

# ===========================================================================
# Test 9: Evidence support from G1 classes
# ===========================================================================
print("\n" + "=" * 60)
print("Test 9: Evidence support from G1 classes")
print("=" * 60)

# verified classification
audit = make_evidence_audit(classification="verified")
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(result["scores"]["evidence_support"] == 1.0, "verified classification => evidence_support = 1.0")

# plausible classification
audit = make_evidence_audit(classification="plausible")
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(result["scores"]["evidence_support"] == 0.6, "plausible classification => evidence_support = 0.6")

# unverifiable classification
audit = make_evidence_audit(classification="unverifiable")
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(result["scores"]["evidence_support"] == 0.2, "unverifiable classification => evidence_support = 0.2")

# conflicting classification
audit = make_evidence_audit(classification="conflicting")
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(result["scores"]["evidence_support"] == 0.0, "conflicting classification => evidence_support = 0.0")

# ===========================================================================
# Test 10: Empty/edge cases
# ===========================================================================
print("\n" + "=" * 60)
print("Test 10: Empty/edge cases")
print("=" * 60)

# No evidence_audit, no provenance, no validation
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=None,
    provenance=None,
    validation=None,
)
check(result["decision"] == "APPROVED_FOR_HUMAN_REVIEW", "No inputs => APPROVED_FOR_HUMAN_REVIEW")
check("findings" in result, "Result has findings key")
check("scores" in result, "Result has scores key")
check("decision" in result, "Result has decision key")
check("decision_reason" in result, "Result has decision_reason key")
check(result["findings"] == [], "No findings when no inputs")

# No evidence_audit but validation errors
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=None,
    provenance=None,
    validation={"errors": ["test error"], "ok": False},
)
check(result["decision"] == "REJECTED", "Validation errors with no evidence_audit => REJECTED")

# No provenance but critical evidence finding
audit = make_evidence_audit(
    findings=[{"severity_hint": "critical", "code": "contradictory_evidence", "message": "Contradictory evidence"}]
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=None,
    validation=None,
)
check(result["decision"] == "REJECTED", "Critical finding with no provenance => REJECTED")

# ===========================================================================
# Test 11: Decision reason content
# ===========================================================================
print("\n" + "=" * 60)
print("Test 11: Decision reason content quality")
print("=" * 60)

# REJECTED reason should contain critical info
audit = make_evidence_audit(
    findings=[{"severity_hint": "critical", "code": "fabricated_provenance", "message": "Fabricated provenance detected"}]
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(len(result["decision_reason"]) > 0, "Decision reason has content")
check("critical" in result["decision_reason"].lower(), "Decision reason mentions critical")

# QUARANTINED reason should mention major
audit = make_evidence_audit(
    findings=[{"severity_hint": "major", "code": "unsupported_claim", "message": "Unsupported claim detected"}]
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(len(result["decision_reason"]) > 0, "Decision reason has content")
check("major" in result["decision_reason"].lower() or "major" in result["decision_reason"], "Decision reason mentions major")

# APPROVED reason
audit = make_evidence_audit(findings=[{"severity_hint": "minor", "code": "missing_citation", "message": "Missing optional citation"}])
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check("approved" in result["decision_reason"].lower() or "approval" in result["decision_reason"].lower(), "Decision reason mentions approval for minor/none")

# ===========================================================================
# Test 12: Finding structure
# ===========================================================================
print("\n" + "=" * 60)
print("Test 12: Finding structure integrity")
print("=" * 60)

audit = make_evidence_audit(
    findings=[
        {"severity_hint": "critical", "code": "fabricated_provenance", "field": "provenance", "message": "Fabricated provenance"},
        {"severity_hint": "major", "code": "unsupported_claim", "field": "claim", "message": "Unsupported claim"},
        {"severity_hint": "minor", "code": "missing_citation", "field": None, "message": "Missing citation"},
    ]
)
result = evaluate_enrichment(
    parsed={},
    record={},
    evidence_audit=audit,
    provenance=make_provenance(),
    validation=None,
)
check(len(result["findings"]) == 3, "All 3 findings present in output")
for f in result["findings"]:
    check("severity" in f, f"Finding has severity: {f}")
    check("code" in f, f"Finding has code: {f}")
    check("message" in f, f"Finding has message: {f}")
    check("field" in f, f"Finding has field: {f}")

# ===========================================================================
# Summary
# ===========================================================================
print("\n" + "=" * 60)
print(f"SUMMARY: {passed} passed, {failed} failed out of {passed + failed} total")
print("=" * 60)

if failed > 0:
    sys.exit(1)
else:
    print("All tests PASSED!")
    sys.exit(0)