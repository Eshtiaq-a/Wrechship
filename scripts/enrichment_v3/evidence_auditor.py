#!/usr/bin/env python3
"""
A6 (Independent Evidence Auditor) — Independent Citation, Grounding & Fabrication Audit.

Operates independently from A1 (Research Agent). Must NOT echo A1's conclusions.
Verifies:
  1. Every cited URL was actually retrieved (http_status == 200 and non-empty passage).
  2. No fabricated citations or unretrieved URLs claimed as verified.
  3. Independent corroboration: circular Wikipedia mirrors do NOT count as independent sources.
  4. Tier policy: Tier 4 sources (forums/blogs) cannot independently establish critical claims.
  5. Identity match challenge: flags AMBIGUOUS or MISMATCH identity matches.
  6. Coordinate fabrication check from A4.
"""

from __future__ import annotations

import re
from typing import Any

from .contracts import RetrievedSource


def audit_evidence_independently(
    record: dict[str, Any],
    all_sources: list[RetrievedSource],
    identity_result: dict[str, Any],
    geo_result: dict[str, Any],
    historical_result: dict[str, Any],
    proposed_after: dict[str, Any],
    field_provenance: dict[str, Any],
) -> dict[str, Any]:
    """Independently inspect research findings and return specific evidence-backed audit findings."""
    findings: list[dict[str, Any]] = []

    url_map = {s.url: s for s in all_sources}
    matched_sources: list[RetrievedSource] = identity_result.get("matched_sources", [])

    # 1. Check every URL cited in field_provenance was actually retrieved & non-empty
    for field_name, prov in (field_provenance or {}).items():
        if not isinstance(prov, dict):
            continue
        src_url = prov.get("source_url")
        if not src_url or prov.get("derivation") == "original_catalogue":
            continue
        src_obj = url_map.get(src_url)
        if src_obj is None:
            # Nominatim geocode URL is valid when produced by A4
            if str(src_url).startswith("https://nominatim.openstreetmap.org/"):
                continue
            findings.append({
                "code": "FABRICATED_CITATION",
                "severity": "critical",
                "field": field_name,
                "message": f"Field '{field_name}' cites '{src_url}' which was never retrieved.",
            })
        elif not src_obj.ok or not src_obj.passage:
            findings.append({
                "code": "UNRETRIEVED_SOURCE_CLAIM",
                "severity": "critical",
                "field": field_name,
                "message": f"Field '{field_name}' cites '{src_url}' whose HTTP retrieval failed (status={src_obj.http_status}).",
            })
        elif src_obj.source_tier == 4:
            findings.append({
                "code": "TIER4_ONLY_PROVENANCE",
                "severity": "major",
                "field": field_name,
                "message": f"Field '{field_name}' relies solely on Tier 4 source '{src_url}'.",
            })

    # 2. Check coordinate fabrication
    if geo_result.get("fabrication_detected"):
        findings.append({
            "code": "FABRICATED_COORDINATE",
            "severity": "critical",
            "field": "coordinates",
            "message": "Fabricated or impossible coordinates were proposed and rejected by A4.",
        })

    # 3. Classify independent credible Tier 1-3 sources vs Tier 4 / circular mirrors
    independent_credible: list[RetrievedSource] = []
    seen_domains: set[str] = set()
    tier4_only_sources: list[RetrievedSource] = []
    circular_count = 0

    for s in matched_sources:
        if not s.ok or not s.passage:
            continue
        if s.is_circular_mirror:
            circular_count += 1
            findings.append({
                "code": "CIRCULAR_MIRROR_EXCLUDED",
                "severity": "info",
                "field": "sources",
                "message": f"Excluded circular mirror '{s.url}' from independent corroboration.",
            })
            continue
        if s.source_tier <= 3:
            independent_credible.append(s)
            m = re.match(r"https?://([^/]+)", s.url.lower())
            if m:
                seen_domains.add(m.group(1).removeprefix("www."))
        else:
            tier4_only_sources.append(s)

    # 4. Challenge weak identity matches
    id_status = identity_result.get("identity_status", "UNRESOLVED")
    if id_status in ("MISMATCH", "AMBIGUOUS"):
        findings.append({
            "code": "WEAK_OR_CONFLICTING_IDENTITY",
            "severity": "critical",
            "field": "identity",
            "message": f"Vessel identity status is '{id_status}' (best_match_score={identity_result.get('best_match_score')}).",
        })

    # 5. Material historical contradictions from A5
    for c_note in historical_result.get("material_contradictions", []):
        findings.append({
            "code": "MATERIAL_CONTRADICTION",
            "severity": "critical",
            "field": "historical_facts",
            "message": c_note,
        })

    # 6. Determine overall evidence_status
    has_fabrication = any(f["code"] in ("FABRICATED_CITATION", "UNRETRIEVED_SOURCE_CLAIM", "FABRICATED_COORDINATE") for f in findings)
    if has_fabrication:
        ev_status = "FABRICATED"
    elif len(independent_credible) >= 2 and len(seen_domains) >= 2:
        ev_status = "CORROBORATED"
    elif len(independent_credible) >= 1:
        ev_status = "SINGLE_CREDIBLE"
    elif tier4_only_sources:
        ev_status = "TIER4_ONLY"
    else:
        ev_status = "UNSUPPORTED"

    return {
        "evidence_status": ev_status,
        "independent_credible_count": len(independent_credible),
        "independent_domain_count": len(seen_domains),
        "circular_mirrors_excluded": circular_count,
        "tier4_only_count": len(tier4_only_sources),
        "has_fabrication": has_fabrication,
        "audit_findings": findings,
    }
