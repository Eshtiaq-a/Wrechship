#!/usr/bin/env python3
"""
A7 (Quality Architecture Engineer) — Single Authoritative Binary PASS / FAIL Decision Engine.

Replaces the legacy 3-valued severity/human-review gate completely.
Strictly two final outcomes:
  - PASS
  - FAIL

Zero QUARANTINE. Zero APPROVED_FOR_HUMAN_REVIEW. Zero pending_human_review.
Every FAIL carries a complete, structured FailureDiagnostics object.
"""

from __future__ import annotations

from typing import Any

from .contracts import FailureDiagnostics, SCHEMA_VERSION, slugify_name


def evaluate_autonomous_decision(
    record: dict[str, Any],
    research_result: dict[str, Any],
    geo_result: dict[str, Any],
    historical_result: dict[str, Any],
    audit_result: dict[str, Any],
    before_values: dict[str, Any],
    after_values: dict[str, Any],
    field_provenance: dict[str, Any],
) -> dict[str, Any]:
    """Produce the single authoritative PASS or FAIL decision for a shipwreck record."""
    slug = slugify_name(record.get("slug") or record.get("name") or "unknown")
    identity = research_result.get("identity", {})
    id_status = identity.get("identity_status", "UNRESOLVED")
    ev_status = audit_result.get("evidence_status", "UNSUPPORTED")
    ver_status = historical_result.get("verification_status", "INSUFFICIENT_DATA")
    res_status = research_result.get("research_status", "NOT_FOUND")
    attempts = int(research_result.get("research_attempts", 0))
    queries = list(research_result.get("queries_executed", []))
    sources_consulted = [
        {
            "url": s.url,
            "title": s.title,
            "source_tier": s.source_tier,
            "source_type": s.source_type,
            "ok": s.ok,
            "http_status": s.http_status,
            "retrieved_at": s.retrieved_at,
            "is_circular_mirror": s.is_circular_mirror,
        }
        for s in research_result.get("sources", [])
    ]
    consulted_urls = [s["url"] for s in sources_consulted]
    unresolved_issues: list[str] = []

    if geo_result.get("coordinate_precision") == "UNKNOWN":
        unresolved_issues.append("exact_coordinates_unavailable_honestly_marked_unknown")
    if historical_result.get("date_reconciliation", {}).get("status") == "UNRESOLVED":
        unresolved_issues.append("exact_date_unavailable")

    # ----------------------------------------------------------------------- #
    # Evaluate FAIL conditions (in strict priority order)
    # ----------------------------------------------------------------------- #
    failure_diag = None

    # 1. Fabrication (never allowed to PASS)
    if audit_result.get("has_fabrication"):
        fab_msgs = [
            f["message"] for f in audit_result.get("audit_findings", [])
            if f.get("code") in ("FABRICATED_CITATION", "UNRETRIEVED_SOURCE_CLAIM", "FABRICATED_COORDINATE", "UNGROUNDED_CLAIM")
        ]
        failure_diag = FailureDiagnostics(
            failure_category="FABRICATION",
            what_was_missing=["verified_grounded_evidence"],
            what_was_searched=queries,
            sources_consulted=consulted_urls,
            why_insufficient="; ".join(fab_msgs) or "Fabricated or unretrieved evidence detected by independent auditor.",
            what_prevented_pass="Independent Evidence Auditor (A6) detected fabricated or unretrieved claims.",
        )

    # 2. Material historical contradiction that could not be reconciled
    elif ver_status == "UNRESOLVED_CONTRADICTION":
        contras = historical_result.get("material_contradictions", [])
        failure_diag = FailureDiagnostics(
            failure_category="CONTRADICTION",
            what_was_missing=["reconciled_core_historical_facts"],
            what_was_searched=queries,
            sources_consulted=consulted_urls,
            why_insufficient="; ".join(contras),
            what_prevented_pass="Unresolved material contradiction in core historical facts (A5).",
        )

    # 3. Identity mismatch, unresolvable ambiguity, or extreme geo-entity mismatch (>1000 km)
    elif id_status in ("MISMATCH", "AMBIGUOUS") or geo_result.get("geo_mismatch_detected"):
        failure_diag = FailureDiagnostics(
            failure_category="IDENTITY",
            what_was_missing=["unambiguous_vessel_identity"],
            what_was_searched=queries,
            sources_consulted=consulted_urls,
            why_insufficient=(
                f"Extreme coordinate mismatch ({geo_result.get('offset_km')} km) indicates wrong-entity match."
                if geo_result.get("geo_mismatch_detected")
                else f"Retrieved sources yielded identity_status='{id_status}' (best_match_score={identity.get('best_match_score')})."
            ),
            what_prevented_pass="Vessel or incident identity could not be reliably distinguished from other vessels/incidents (A3/A4).",
        )

    # 4. Tier-4-only evidence (forums/blogs cannot establish critical claims)
    elif ev_status == "TIER4_ONLY":
        failure_diag = FailureDiagnostics(
            failure_category="EVIDENCE",
            what_was_missing=["tier1_to_tier3_independent_source"],
            what_was_searched=queries,
            sources_consulted=consulted_urls,
            why_insufficient="Only Tier 4 (community/forum/unclassified) sources matched; Tier 4 cannot independently establish critical claims.",
            what_prevented_pass="Insufficient source tier quality for autonomous verification (A2/A6).",
        )

    # 5. No credible Tier 1-3 evidence that the maritime incident occurred
    elif ev_status == "UNSUPPORTED" or id_status == "UNRESOLVED":
        failure_diag = FailureDiagnostics(
            failure_category="INCIDENT_EXISTENCE",
            what_was_missing=list(research_result.get("gaps_identified", [])) or ["credible_external_corroboration"],
            what_was_searched=queries,
            sources_consulted=consulted_urls,
            why_insufficient=f"After {attempts} research iteration(s), zero credible Tier 1-3 external sources corroborated the incident.",
            what_prevented_pass="Incident existence could not be independently established from retrievable external sources.",
        )

    # ----------------------------------------------------------------------- #
    # Final Binary Outcome: PASS or FAIL
    # ----------------------------------------------------------------------- #
    if failure_diag is not None:
        outcome = "FAIL"
        decision_reason = f"FAIL ({failure_diag.failure_category}): {failure_diag.what_prevented_pass}"
        confidence = round(min(0.42, float(identity.get("best_match_score", 0.0)) * 0.45), 3)
        unresolved_issues.append(f"fail:{failure_diag.failure_category.lower()}")
    else:
        outcome = "PASS"
        # Compute honest confidence from identity score + corroboration + precision
        base_conf = 0.62
        if id_status == "VERIFIED":
            base_conf += 0.18
        elif id_status == "PROBABLE":
            base_conf += 0.08
        if ev_status == "CORROBORATED":
            base_conf += 0.14
        elif ev_status == "SINGLE_CREDIBLE":
            base_conf += 0.06
        if geo_result.get("coordinate_precision") in ("EXACT_WRECK_SITE", "VERIFIED_NEARBY"):
            base_conf += 0.04
        confidence = round(min(0.98, base_conf), 3)
        decision_reason = (
            f"PASS: Incident verified ({id_status}, {ev_status}, {ver_status}) "
            f"across {audit_result.get('independent_credible_count', 0)} credible Tier 1-3 source(s); "
            f"geo precision={geo_result.get('coordinate_precision')}."
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "slug": slug,
        "catalogue_index": record.get("catalogue_index"),
        "outcome": outcome,
        "research_status": res_status,
        "identity_status": id_status,
        "evidence_status": ev_status,
        "verification_status": ver_status,
        "decision_reason": decision_reason,
        "sources_consulted": sources_consulted,
        "unresolved_issues": unresolved_issues,
        "research_attempts": attempts,
        "final_confidence": confidence,
        "before_values": before_values,
        "after_values": after_values if outcome == "PASS" else before_values,
        "field_provenance": field_provenance if outcome == "PASS" else {},
        "reconciliation_notes": historical_result.get("reconciliation_notes", []),
        "geo_assessment": geo_result,
        "audit_findings": audit_result.get("audit_findings", []),
        "failure_diagnostics": failure_diag.to_dict() if failure_diag else None,
    }
