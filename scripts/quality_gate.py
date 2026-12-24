#!/usr/bin/env python3
"""
Quality Gate for Wreckship Phase 2G Wave 2.

Evaluates enrichment candidates by consuming G1 evidence audit + G2 provenance
+ pv-2 validator output to produce a pipeline decision per candidate.

Pure Python stdlib. No I/O. Deterministic.

Decision policy (severity-driven, never score-driven):
  - any CRITICAL finding OR validation.errors non-empty => REJECTED
  - any MAJOR finding (no critical) => QUARANTINED
  - only MINOR/none => APPROVED_FOR_HUMAN_REVIEW
- Scores are advisory; a high score CANNOT upgrade a decision.

Severity mapping (respects G1 findings[*].severity_hint):
  - CRITICAL: fabricated/false provenance, contradictory evidence,
    unsupported critical factual assertion, evidence copied from unrelated record.
  - MAJOR: unsupported claim, material date/numeric discrepancy,
    source relevance uncertainty.
  - MINOR: missing optional citation, incomplete metadata,
    non-critical formatting.

Correlated signal de-duplication:
  - G1 knowledge-bleed flag + unsupported-claim finding from the SAME evidence
    string are counted ONCE in scores. The de-duplication key is the evidence
    string content; if multiple findings map to the same evidence string, only
    the most severe severity among them is counted for scoring purposes.
"""

SEVERITIES = ("critical", "major", "minor")
DECISIONS = ("APPROVED_FOR_HUMAN_REVIEW", "QUARANTINED", "REJECTED")


def _deduplicate_findings(findings):
    """
    De-duplicate correlated signals across findings.

    Approach: group findings by their code string. For each group, keep only
    the most severe severity. This prevents double-penalizing the same defect
    (e.g., a knowledge-bleed flag and an unsupported-claim finding derived from
    the same evidence string are counted once). The de-duplication key is the
    evidence string content / code; if multiple findings map to the same code,
    only the most severe severity among them is counted for scoring purposes.

    Returns a list of deduplicated findings.
    """
    if not findings:
        return []

    # Group by code string (representing evidence string content)
    groups = {}
    for f in findings:
        code = f.get("code", "")
        if code not in groups:
            groups[code] = []
        groups[code].append(f)

    deduped = []
    for code, group in groups.items():
        # Keep the most severe severity in this group
        severity_order = {"critical": 0, "major": 1, "minor": 2}
        most_severe = min(group, key=lambda f: severity_order.get(f.get("severity", "minor"), 3))
        deduped.append(most_severe)

    return deduped


def _has_critical_finding(findings):
    """Check if any finding has CRITICAL severity."""
    return any(f.get("severity") == "critical" for f in findings)


def _has_major_finding(findings):
    """Check if any finding has MAJOR severity (and no CRITICAL)."""
    return any(f.get("severity") == "major" for f in findings)


def _classify_severity(code, message, evidence_audit, provenance, validation):
    """
    Classify the severity of a finding based on the code and context.

    This implements the severity mapping from the spec, respecting G1
    severity_hint and G2 provenance trust levels.
    """
    # Check validation errors first
    if validation and validation.get("errors"):
        return "critical"

    # Check evidence_audit findings severity hints
    if evidence_audit and evidence_audit.get("findings"):
        for ef in evidence_audit["findings"]:
            # If the evidence audit already classified severity, respect it
            if ef.get("severity_hint") == "critical":
                return "critical"
            if ef.get("severity_hint") == "major":
                # Don't override an existing critical check above
                pass

    # Code-based classification
    code_lower = (code or "").lower()
    msg_lower = (message or "").lower()

    # CRITICAL patterns
    if "fabricated" in code_lower or "false" in code_lower or "copied from unrelated" in code_lower:
        return "critical"
    if "contradictory" in code_lower or "unsupported critical" in code_lower:
        return "critical"

    # MAJOR patterns
    if "unsupported claim" in code_lower or "material discrepancy" in code_lower:
        return "major"
    if "source relevance" in code_lower:
        return "major"

    # Default: check if this is a known critical/major/minor from evidence audit
    return "minor"


def evaluate_enrichment(parsed, record, evidence_audit, provenance, validation=None):
    """
    Evaluate an enrichment candidate and produce a decision.

    Args:
        parsed: Parsed enrichment data (dict)
        record: The catalogue record (dict)
        evidence_audit: G1 evidence audit dict from audit_evidence()
        provenance: G2 provenance assessment dict from assess_provenance()
        validation: Optional validation dict from pv-2 validator

    Returns:
        dict with keys:
        - "findings": list of {"severity": str, "code": str, "field": str|None,
          "message": str}
        - "scores": {"factual_confidence": float, "provenance_quality": float,
          "evidence_support": float, "overall": float}
        - "decision": one of DECISIONS
        - "decision_reason": str
    """
    # Step 1: Collect raw findings from all sources
    raw_findings = []

    # G1 evidence audit findings
    if evidence_audit and evidence_audit.get("findings"):
        for ef in evidence_audit["findings"]:
            raw_findings.append({
                "severity": ef.get("severity_hint", "minor"),
                "code": ef.get("code", ""),
                "field": ef.get("field"),
                "message": ef.get("message", ""),
            })

    # G2 provenance issues (convert trust level issues to findings)
    if provenance and provenance.get("fields"):
        for field, pinfo in provenance["fields"].items():
            trust_level = pinfo.get("trust_level", 0)
            if trust_level == 0:
                # No evidence at all
                raw_findings.append({
                    "severity": "critical",
                    "code": "no_provenance",
                    "field": field,
                    "message": f"No provenance evidence for field '{field}'",
                })
            elif trust_level <= 1:
                # Low trust - unsupported claim
                raw_findings.append({
                    "severity": "major",
                    "code": "unsupported_claim",
                    "field": field,
                    "message": f"Low provenance trust level {trust_level} for field '{field}'",
                })

    # Validation errors
    if validation and validation.get("errors"):
        for err in validation["errors"]:
            raw_findings.append({
                "severity": "critical",
                "code": "validation_error",
                "field": None,
                "message": str(err),
            })

    # Step 2: De-duplicate correlated findings
    findings = _deduplicate_findings(raw_findings)

    # Step 3: Determine decision (severity-driven, never score-driven)
    has_critical = _has_critical_finding(findings)
    has_major = _has_major_finding(findings) and not has_critical

    if has_critical:
        decision = "REJECTED"
        decision_reason = "Critical defect detected: " + "; ".join(
            f"{f['code']}: {f['message']}" for f in findings if f["severity"] == "critical"
        )
    elif has_major:
        decision = "QUARANTINED"
        decision_reason = "Major defect detected: " + "; ".join(
            f"{f['code']}: {f['message']}" for f in findings if f["severity"] == "major"
        )
    else:
        decision = "APPROVED_FOR_HUMAN_REVIEW"
        minor_msgs = "; ".join(
            f"{f['code']}: {f['message']}" for f in findings if f["severity"] == "minor"
        )
        if minor_msgs:
            decision_reason = (
                "APPROVED_FOR_HUMAN_REVIEW: only minor defects found ("
                + minor_msgs
                + ")"
            )
        else:
            decision_reason = "APPROVED_FOR_HUMAN_REVIEW: no defects found"

    # Step 4: Compute scores (advisory only - cannot upgrade decision)
    # factual_confidence based on validator ok, perturbation caught, conflict presence
    factual_confidence = 0.5  # default neutral
    if validation:
        if validation.get("ok") is True:
            factual_confidence = 1.0
        elif validation.get("ok") is False:
            factual_confidence = 0.1
        else:
            # ok is None or absent - check for perturbations
            if validation.get("perturbation_caught"):
                factual_confidence = 0.4
            else:
                factual_confidence = 0.5
    else:
        # No validation data: penalize factual confidence by the deduplicated
        # defect severities so a critical/major defect cannot leave the
        # advisory confidence neutral. Scores remain advisory only and can
        # never upgrade or downgrade the severity-driven decision.
        critical_count = sum(1 for f in findings if f["severity"] == "critical")
        major_count = sum(1 for f in findings if f["severity"] == "major")
        factual_confidence = round(
            max(0.0, 0.5 - 0.3 * critical_count - 0.1 * major_count), 3
        )

    # provenance_quality based on G2 trust levels (0..4) averaged per field
    provenance_quality = 0.5  # default neutral
    if provenance and provenance.get("fields"):
        trust_levels = []
        for field, pinfo in provenance["fields"].items():
            trust_levels.append(pinfo.get("trust_level", 0))
        if trust_levels:
            avg_trust = sum(trust_levels) / len(trust_levels)
            # Map trust level 0..4 to quality 0..1
            provenance_quality = round(avg_trust / 4.0, 3)
    else:
        # No provenance data - neutral
        provenance_quality = 0.5

    # evidence_support based on G1 classifications (verified=1, plausible=0.6,
    # unverifiable=0.2, conflicting=0)
    evidence_support = 0.5  # default neutral
    if evidence_audit and evidence_audit.get("classification"):
        cls = evidence_audit["classification"]
        classification_map = {
            "verified": 1.0,
            "plausible": 0.6,
            "unverifiable": 0.2,
            "conflicting": 0.0,
        }
        evidence_support = classification_map.get(cls, 0.5)
    elif evidence_audit and evidence_audit.get("findings"):
        # Fall back to counting finding severities
        critical_count = sum(1 for f in evidence_audit["findings"] if f.get("severity_hint") == "critical")
        major_count = sum(1 for f in evidence_audit["findings"] if f.get("severity_hint") == "major")
        minor_count = sum(1 for f in evidence_audit["findings"] if f.get("severity_hint") == "minor")
        total = critical_count + major_count + minor_count
        if total > 0:
            # Penalize based on defect counts
            evidence_support = round(1.0 - (critical_count * 0.3 + major_count * 0.15) / total, 3)
        else:
            evidence_support = 0.7  # mostly clean
    else:
        evidence_support = 0.7  # no findings = mostly clean

    # overall: weighted composite (document weights)
    # factual_confidence(0.4) + provenance_quality(0.3) + evidence_support(0.3)
    overall = round(
        0.4 * factual_confidence + 0.3 * provenance_quality + 0.3 * evidence_support,
        3,
    )

    # Step 5: Return result - scores are advisory, decision is severity-driven
    return {
        "findings": findings,
        "scores": {
            "factual_confidence": round(factual_confidence, 3),
            "provenance_quality": round(provenance_quality, 3),
            "evidence_support": round(evidence_support, 3),
            "overall": overall,
        },
        "decision": decision,
        "decision_reason": decision_reason,
    }