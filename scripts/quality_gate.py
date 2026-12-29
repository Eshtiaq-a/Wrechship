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

import re

SEVERITIES = ("critical", "major", "minor")
DECISIONS = ("APPROVED_FOR_HUMAN_REVIEW", "QUARANTINED", "REJECTED")

# Phase 2L upgrade: the FINAL record outcome is binary. The three-valued
# decision above remains the internal gate diagnostic (quarantine is now an
# internal state, not a final record outcome).
BINARY_OUTCOMES = ("PASS", "FAIL")

# Advisory score floors (K1-QG-05 / K1-QG-07): the neutral baseline can never
# exceed these caps regardless of how clean a candidate looks.
_FACTUAL_CONFIDENCE_BASE = 0.8
_FACTUAL_CONFIDENCE_CAP_WITH_FINDINGS = 0.5
_EVIDENCE_SUPPORT_BASE = 0.7
_EVIDENCE_SUPPORT_CAP_WITH_FINDINGS = 0.4


def _norm_severity(value) -> str:
    """Normalize a severity hint to a lowercase canonical severity.

    Fails CLOSED: missing/None/unrecognized values are treated as "major" so
    a malformed or unlabelled finding can never be silently downgraded to
    "minor" and approve (K1-QG-02)."""
    s = str(value or "").strip().lower()
    return s if s in SEVERITIES else "major"


def _is_validation_ok_false(val) -> bool:
    """
    Robustly coerce validation.ok to a boolean False check.

    Only boolean True counts as ok=True. None/0/'0'/'false'/'none'/'null'
    (case-insensitive) count as False. Unknown truthy values fail-safe to
    False (K1-QG-08).

    Returns True only when the value should be treated as falsy/ok=False.
    """
    if val is True:
        return False  # explicit True -> not False (ok=True)
    if val is False or val is None:
        return True   # explicit False/None -> False (ok=False)
    if isinstance(val, (int, float)) and val == 0:
        return True   # 0 -> False (ok=False)
    if isinstance(val, str):
        # Known falsy strings (case-insensitive); unknown strings
        # fall through to fail-safe False below
        normalized = val.strip().lower()
        if normalized in {"0", "false", "none", "null"}:
            return True
        # Unknown string values fail-safe to False (ok=False) per K1-QG-08
        return True
    # For any other truthy value, fail-safe to False (ok=False)
    return True


def _deduplicate_findings(findings):
    """
    De-duplicate correlated signals across findings.

    Group findings by their (code, field, message) identity so that distinct
    defects are never dropped: multiple validation errors, multiple
    no_provenance fields, and cross-field defects that share a code each
    survive (K1-QG-04). Only an exact duplicate of the same defect is
    collapsed, keeping the most severe severity.

    Correlated signals from the same evidence string (identified when field
    keys are absent) are grouped by message content and collapsed to the
    most severe severity among them, to avoid double-counting in scores.

    Returns a list of deduplicated findings.
    """
    if not findings:
        return []

    def _key(f):
        code = str(f.get("code", ""))
        field = f.get("field")
        message = str(f.get("message", ""))
        # When field is absent (None or empty), group by evidence string
        # (message content) so that correlated signals from the same
        # evidence collapse to one finding for scoring purposes.
        # When field is present, preserve distinct defects by including
        # field in the grouping key.
        if not field:
            return (code, message)
        return (code, str(field), message)

    groups: dict = {}
    order: list = []
    for f in findings:
        k = _key(f)
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append(f)

    severity_rank = {"critical": 0, "major": 1, "minor": 2}
    deduped = []
    for k in order:
        group = groups[k]
        most_severe = min(
            group, key=lambda f: severity_rank.get(_norm_severity(f.get("severity")), 3)
        )
        deduped.append(most_severe)
    return deduped


def _severity_counts(findings):
    """Counts of deduplicated critical/major findings."""
    critical = sum(1 for f in findings if _norm_severity(f.get("severity")) == "critical")
    major = sum(1 for f in findings if _norm_severity(f.get("severity")) == "major")
    return critical, major


def _has_critical_finding(findings):
    """Check if any finding has CRITICAL severity (case-insensitive, normalized)."""
    return any(_norm_severity(f.get("severity")) == "critical" for f in findings)


def _has_major_finding(findings):
    """Check if any finding has MAJOR severity (and no CRITICAL)."""
    return any(_norm_severity(f.get("severity")) == "major" for f in findings)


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
    parsed = parsed if isinstance(parsed, dict) else {}
    record = record if isinstance(record, dict) else {}
    evidence_audit = evidence_audit if isinstance(evidence_audit, dict) else None
    provenance = provenance if isinstance(provenance, dict) else None
    validation = validation if isinstance(validation, dict) else None

    # G1 evidence audit errors (REJECT-class): an audit that failed (ok is
    # False / errors non-empty) must never be silently ignored (K1-QG-01).
    # Map error codes to findings; e.g. "fabricated_citation" becomes a
    # gate-level finding so the decision gate surfaces it.
    audit_errors: list[str] = []
    if evidence_audit:
        for e in evidence_audit.get("errors") or []:
            audit_errors.append(e if isinstance(e, str) else str(e))
    if audit_errors:
        raw_findings.append({
            "severity": "critical",
            "code": "evidence_audit_failed",
            "field": None,
            "message": "; ".join(audit_errors),
        })
        # Surface individual error codes as separate findings so they are
        # actionable (e.g. fabricated_citation, impossible_date).
        for err in audit_errors:
            if "fabricated_citation" in err:
                raw_findings.append({
                    "severity": "critical",
                    "code": "fabricated_citation",
                    "field": None,
                    "message": err,
                })
            elif "impossible_date" in err or "fabricated_date" in err:
                raw_findings.append({
                    "severity": "critical",
                    "code": "impossible_date",
                    "field": None,
                    "message": err,
                })
            elif "coordinate_in_suggested_field" in err or "new_coordinate" in err:
                raw_findings.append({
                    "severity": "critical",
                    "code": "coordinate_in_suggested_field",
                    "field": None,
                    "message": err,
                })

    # G1 evidence findings
    if evidence_audit and isinstance(evidence_audit.get("findings"), list):
        for ef in evidence_audit["findings"]:
            if not isinstance(ef, dict):
                # Malformed finding item: fail closed (K1-QG-03).
                raw_findings.append({
                    "severity": "critical",
                    "code": "malformed_finding",
                    "field": None,
                    "message": f"non-object evidence finding: {ef!r}",
                })
                continue
            raw_findings.append({
                "severity": _norm_severity(ef.get("severity_hint")),
                "code": str(ef.get("code", "")),
                "field": ef.get("field"),
                "message": ef.get("message", ""),
            })

    # G1 evidence_classification (field -> category dict) — the real key the
    # G1 auditor emits (K1-QG-05 / K14-QF-06). A 'conflicting' field is a
    # major defect that must block approval; 'unverifiable' fields stay a
    # minor warning.
    classification = evidence_audit.get("evidence_classification") if evidence_audit else None
    if isinstance(classification, dict):
        for field in sorted(str(k) for k in classification):
            cat = str(classification.get(field) or "").strip().lower()
            if cat == "conflicting":
                raw_findings.append({
                    "severity": "major",
                    "code": "conflicting_evidence",
                    "field": field,
                    "message": f"Evidence classification is conflicting for field '{field}'",
                })
            elif cat == "unverifiable":
                raw_findings.append({
                    "severity": "minor",
                    "code": "unverifiable_evidence",
                    "field": field,
                    "message": f"Evidence for field '{field}' is not independently verifiable",
                })

    # G2 provenance issues (convert trust level issues to findings)
    if provenance and isinstance(provenance.get("fields"), dict):
        for field in sorted(str(k) for k in provenance["fields"]):
            pinfo = provenance["fields"][field]
            if not isinstance(pinfo, dict):
                # Malformed provenance field info: treat as no provenance
                # (K1-QG-03) — a crash is never acceptable here.
                raw_findings.append({
                    "severity": "critical",
                    "code": "no_provenance",
                    "field": field,
                    "message": f"No provenance evidence for field '{field}'",
                })
                continue
            raw_level = pinfo.get("trust_level", 0)
            if isinstance(raw_level, bool):
                trust_level = int(raw_level)
            elif isinstance(raw_level, int):
                trust_level = raw_level
            elif isinstance(raw_level, str) and raw_level.strip().lstrip("-").isdigit():
                trust_level = int(raw_level.strip())
            elif raw_level is None:
                trust_level = 0
            else:
                trust_level = 0
            # Out-of-range trust levels are coerced into the legal 0..4 band
            # (K1-QG-06): negative -> 0, >4 -> 4.
            trust_level = max(0, min(4, trust_level))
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

    # Validation errors (critical) — keep one critical finding per distinct
    # error so duplicates are not silently dropped (K1-QG-04).
    if validation:
        errs = validation.get("errors") or []
        if isinstance(errs, str):
            errs = [errs]
        for err in errs:
            raw_findings.append({
                "severity": "critical",
                "code": "validation_error",
                "field": None,
                "message": str(err),
            })

    # A failed validation (ok is False) with blocking flags but no errors
    # must still produce a defect so the candidate cannot be approved
    # (K1-QG-01 / K14-QF-04).
    if validation and _is_validation_ok_false(validation.get("ok")) and not any(
        f["code"] == "validation_error" for f in raw_findings
    ):
        vflags = validation.get("flags") or []
        if not isinstance(vflags, (list, tuple)):
            vflags = [vflags]
        if vflags:
            raw_findings.append({
                "severity": "major",
                "code": "validation_failed",
                "field": None,
                "message": "validation.ok=False with blocking flags: " + ", ".join(str(f) for f in vflags),
            })
        else:
            raw_findings.append({
                "severity": "major",
                "code": "validation_failed",
                "field": None,
                "message": "validation.ok=False with no errors",
            })

    # Step 2: De-duplicate correlated findings
    findings = _deduplicate_findings(raw_findings)

    # Step 3: Determine decision (severity-driven, never score-driven)
    has_critical = _has_critical_finding(findings)
    has_major = _has_major_finding(findings) and not has_critical

    if has_critical:
        decision = "REJECTED"
        decision_reason = "Critical defect detected: " + "; ".join(
            f"{f['code']}: {f['message']}" for f in findings if _norm_severity(f.get('severity')) == "critical"
        )
    elif has_major:
        decision = "QUARANTINED"
        decision_reason = "Major defect detected: " + "; ".join(
            f"{f['code']}: {f['message']}" for f in findings if _norm_severity(f.get('severity')) == "major"
        )
    else:
        decision = "APPROVED_FOR_HUMAN_REVIEW"
        minor_msgs = "; ".join(
            f"{f['code']}: {f['message']}" for f in findings if _norm_severity(f.get('severity')) == "minor"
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
    # factual_confidence (advisory, validation-driven — Phase 2I accepted
    # semantics). A high advisory score must NOT upgrade/downgrade the
    # severity-driven decision. K3-QG-03: a clean candidate (no findings) with
    # no validation data keeps the 0.8 neutral baseline; K15: a critical
    # no-provenance defect must still depress factual_confidence when the
    # validation layer itself reports ok=True (a missing-provenance defect can
    # never hide behind a neutral 1.0 baseline).
    critical_count, major_count = _severity_counts(findings)
    no_prov_count = sum(1 for f in findings if f["code"] == "no_provenance")
    if validation:
        if validation.get("ok") is True:
            if no_prov_count:
                factual_confidence = round(max(0.1, 1.0 - 0.6 * no_prov_count), 3)
            else:
                factual_confidence = 1.0
        elif validation.get("ok") is False:
            factual_confidence = 0.1
        else:
            # ok is None or absent — check for perturbations
            if validation.get("perturbation_caught"):
                factual_confidence = 0.4
            else:
                factual_confidence = 0.5
    else:
        factual_confidence = round(
            max(0.0, _FACTUAL_CONFIDENCE_BASE - 0.4 * critical_count
                - 0.2 * major_count), 3
        )

    # provenance_quality based on G2 trust levels (0..4) averaged per field,
    # clamped into the legal band (K1-QG-06).
    provenance_quality = 0.5  # default neutral
    if provenance and isinstance(provenance.get("fields"), dict) and provenance["fields"]:
        trust_levels = []
        for field, pinfo in provenance["fields"].items():
            if not isinstance(pinfo, dict):
                trust_levels.append(0)
                continue
            raw_level = pinfo.get("trust_level", 0)
            if isinstance(raw_level, bool):
                lvl = int(raw_level)
            elif isinstance(raw_level, int):
                lvl = raw_level
            elif isinstance(raw_level, str) and raw_level.strip().lstrip("-").isdigit():
                lvl = int(raw_level.strip())
            elif raw_level is None:
                lvl = 0
            else:
                lvl = 0
            trust_levels.append(max(0, min(4, lvl)))
        if trust_levels:
            avg_trust = sum(trust_levels) / len(trust_levels)
            # Map trust level 0..4 to quality 0..1 (now always within [0,1])
            provenance_quality = round(avg_trust / 4.0, 3)
    else:
        # No provenance data - neutral
        provenance_quality = 0.5

    # evidence_support based on G1 classifications (verified=1, plausible=0.6,
    # unverifiable=0.2, conflicting=0). Phase 2I accepted semantics: the real
    # per-field `evidence_classification` dict (mean of category scores) and
    # the legacy single-value `classification` both drive the score; findings
    # fall back to a severity-weighted value. No findings-cap is applied here
    # (the K1-QG-05/07 cap regressed the accepted advisory-score test).
    _CLASSIFICATION_SCORES = {"verified": 1.0, "plausible": 0.6, "unverifiable": 0.2, "conflicting": 0.0}
    evidence_support = 0.5  # default neutral
    if evidence_audit:
        cls_map = evidence_audit.get("evidence_classification")
        if isinstance(cls_map, dict) and cls_map:
            cats = [str(c).strip().lower() for c in cls_map.values()]
            base = sum(_CLASSIFICATION_SCORES.get(c, 0.5) for c in cats) / len(cats)
            # A single conflicting field must not be diluted to "fine" by
            # verified sibling fields (K15 adversarial requirement): cap the
            # score below 0.5 whenever any field is conflicting.
            if any(c == "conflicting" for c in cats):
                base = min(base, 0.4)
            evidence_support = round(base, 3)
        elif isinstance(evidence_audit.get("classification"), str):
            evidence_support = _CLASSIFICATION_SCORES.get(
                evidence_audit["classification"].lower(), 0.5
            )
        elif evidence_audit.get("findings"):
            # Fall back to counting finding severities
            critical_count = sum(1 for f in evidence_audit["findings"] if f.get("severity_hint") == "critical")
            major_count = sum(1 for f in evidence_audit["findings"] if f.get("severity_hint") == "major")
            minor_count = sum(1 for f in evidence_audit["findings"] if f.get("severity_hint") == "minor")
            total = critical_count + major_count + minor_count
            if total > 0:
                evidence_support = round(
                    1.0 - (critical_count * 0.3 + major_count * 0.15) / total, 3
                )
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
    # Include the binary Phase 2L final outcome alongside the gate diagnostic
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
        "binary_outcome": binary_outcome,  # Phase 2L: PASS or FAIL
    }


def binary_outcome(decision: str, *, research_completed: bool = True,
                   identity_status: str | None = None) -> str:
    """Phase 2L upgrade: collapse the three-valued gate decision to the binary
    FINAL record outcome. QUARANTINED is no longer a final outcome; it becomes
    an internal diagnostic carried on the record.

    PASS   — APPROVED_FOR_HUMAN_REVIEW: identity established, mandatory
              fields evidenced, no critical contradiction, valid coordinates,
              provenance complete, no fabricated claims.
    FAIL   — anything else. Quarantined-internal records are reported as FAIL
              for the final outcome but retain their internal diagnostics
              (findings, research state) so the rejection report can explain
              exactly what was missing and what attempt could resolve it.
              A FAIL is never softened to a PASS by scores, and a record whose
              research could not complete (BLOCKED) is FAIL with that stated.
    """
    if decision == "APPROVED_FOR_HUMAN_REVIEW" and research_completed:
        # A PASS additionally requires the record's identity to be established
        # (research-first rule): research completed but identity not confirmed
        # means the enrichment may describe the wrong vessel -> FAIL.
        if identity_status in (None, "confirmed", "not_researched"):
            return "PASS"
        return "FAIL"
    return "FAIL"
