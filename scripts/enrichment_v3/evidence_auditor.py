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

from .contracts import RetrievedSource, canonicalize_source_url


def _publisher_family(url: str) -> str:
    """Map a source URL to its independent publisher family (collapsing Wikimedia sites into one)."""
    m = re.match(r"https?://([^/]+)", str(url or "").lower())
    if not m:
        return "unknown"
    host = m.group(1).removeprefix("www.")
    if host.endswith("wikipedia.org") or host.endswith("wikidata.org") or host.endswith("wikimedia.org"):
        return "wikimedia"
    return host


def _check_claim_grounding(field_name: str, proposed_val: Any, src_obj: RetrievedSource) -> bool:
    """Verify that a proposed factual change is actually grounded in the cited retrieved source."""
    if proposed_val is None:
        return True
    passage_low = (src_obj.passage or "").lower()
    sf = src_obj.structured_facts or {}
    sf_str = " ".join(str(v) for v in sf.values() if v is not None).lower()
    haystack = f"{passage_low} {sf_str}"

    if field_name == "date":
        m_y = re.search(r"\b(1[5-9]\d{2}|20[0-2]\d)\b", str(proposed_val))
        return bool(m_y and m_y.group(1) in haystack)

    if field_name == "deaths":
        try:
            n = int(proposed_val)
        except (TypeError, ValueError):
            return False
        if sf.get("deaths") == n:
            return True
        return (str(n) in haystack) or (f"{n:,}" in haystack)

    if field_name == "desc":
        words = [w for w in re.findall(r"[a-z0-9]{4,}", str(proposed_val).lower())]
        if not words:
            return True
        overlap = sum(1 for w in words if w in haystack) / len(words)
        return overlap >= 0.45

    return True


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

    url_map = {canonicalize_source_url(s.url): s for s in all_sources}
    matched_sources: list[RetrievedSource] = identity_result.get("matched_sources", [])

    # 1. Check every URL cited in field_provenance was actually retrieved, non-empty, AND grounds proposed_after
    for field_name, prov in (field_provenance or {}).items():
        if not isinstance(prov, dict):
            continue
        src_url = prov.get("source_url")
        if not src_url or prov.get("derivation") == "original_catalogue":
            continue
        canon_url = canonicalize_source_url(str(src_url))
        src_obj = url_map.get(canon_url)
        if src_obj is None:
            # Nominatim geocode URL is ONLY valid for coordinates AND ONLY when actually produced by A4
            if (
                field_name == "coordinates"
                and str(geo_result.get("derivation", "")).startswith("nominatim_geocode:")
                and geo_result.get("source_url") == src_url
            ):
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
        elif field_name in proposed_after and not _check_claim_grounding(field_name, proposed_after.get(field_name), src_obj):
            findings.append({
                "code": "UNGROUNDED_CLAIM",
                "severity": "critical",
                "field": field_name,
                "message": f"Proposed value for '{field_name}' is not grounded in retrieved passage from '{src_url}'.",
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
            seen_domains.add(_publisher_family(s.url))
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
    has_fabrication = any(
        f["code"] in ("FABRICATED_CITATION", "UNRETRIEVED_SOURCE_CLAIM", "FABRICATED_COORDINATE", "UNGROUNDED_CLAIM")
        for f in findings
    )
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
