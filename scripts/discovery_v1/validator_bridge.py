#!/usr/bin/env python3
"""
Validator Bridge: Connects New Shipwreck Discovery (v1) to Autonomous Enrichment v3.

Every newly discovered candidate is passed through the full 13-step v3
AutonomousEnrichmentPipeline (A1-A7). Only records achieving outcome == "PASS"
with verified external evidence, valid coordinates, valid date, grounded
description, and zero post-enrichment duplicate collision are promoted to
canonical incidents.js format.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from scripts.enrichment_v3.contracts import (
    canonicalize_source_url,
    slugify_name,
    validate_v3_record_contract,
)
from scripts.enrichment_v3.geo_intelligence import is_valid_coord
from scripts.enrichment_v3.historical_verification import extract_casualties_from_passage
from scripts.enrichment_v3.pipeline import AutonomousEnrichmentPipeline

from .dedup_filter import CatalogueDedupIndex, extract_year
from .sources import extract_sea_from_text, normalize_sea_name

VALID_CLASSES = {"military", "ferry", "submarine", "cargo", "enviro", "submersible", "other"}
VALID_PRECISIONS = {"exact", "approximate", "region", "unknown"}


def _is_non_zero_valid_coord(lat: Any, lon: Any) -> bool:
    if not is_valid_coord(lat, lon):
        return False
    try:
        if abs(float(lat)) < 1e-6 and abs(float(lon)) < 1e-6:
            return False
    except Exception:
        return False
    return True


def build_canonical_incident_record(
    candidate: dict[str, Any],
    v3_result: dict[str, Any],
) -> dict[str, Any]:
    """Assemble a clean data/incidents.js record from a PASS v3 enrichment result."""
    after = v3_result.get("after_values") or {}
    geo_info = v3_result.get("geo") or {}

    name = str(after.get("name") or candidate.get("name") or "").strip()
    date = str(after.get("date") or candidate.get("date") or "").strip()

    lat = after.get("lat") if _is_non_zero_valid_coord(after.get("lat"), after.get("lon")) else candidate.get("lat")
    lon = after.get("lon") if _is_non_zero_valid_coord(after.get("lat"), after.get("lon")) else candidate.get("lon")

    cls = str(after.get("cls") or candidate.get("cls") or "other").strip().lower()
    if cls not in VALID_CLASSES:
        cls = "other"

    deaths = after.get("deaths")
    if deaths is None:
        deaths = candidate.get("deaths")
    if isinstance(deaths, bool):
        deaths = None
    elif isinstance(deaths, (int, float)):
        deaths = int(deaths) if deaths >= 0 else None
    elif isinstance(deaths, str):
        m = re.search(r"\d+", deaths.replace(",", ""))
        deaths = int(m.group(0)) if m else None
    else:
        deaths = None

    desc = str(after.get("desc") or candidate.get("desc") or "").strip()

    if deaths is None and desc:
        deaths = extract_casualties_from_passage(desc)

    sea = normalize_sea_name(str(after.get("sea") or candidate.get("sea") or ""))
    if not sea or sea.lower() in ("unknown", "international waters"):
        inferred_sea = extract_sea_from_text(desc)
        sea = inferred_sea or "international waters"

    precision = str(
        geo_info.get("precision")
        or candidate.get("precision")
        or ("exact" if _is_non_zero_valid_coord(lat, lon) else "unknown")
    ).strip().lower()
    if precision not in VALID_PRECISIONS:
        precision = "approximate" if _is_non_zero_valid_coord(lat, lon) else "unknown"

    # Merge & deduplicate verified HTTP/HTTPS source URLs
    raw_srcs: list[str] = []
    for bucket in (candidate.get("src"), after.get("src"), v3_result.get("sources_consulted")):
        if isinstance(bucket, list):
            raw_srcs.extend(str(u) for u in bucket if isinstance(u, str))
        elif isinstance(bucket, str):
            raw_srcs.append(bucket)

    clean_srcs: list[str] = []
    seen_srcs: set[str] = set()
    for u in raw_srcs:
        if not u.startswith(("http://", "https://")):
            continue
        cu = canonicalize_source_url(u)
        if cu and cu not in seen_srcs:
            seen_srcs.add(cu)
            clean_srcs.append(cu)
        if len(clean_srcs) >= 4:
            break

    rec: dict[str, Any] = {
        "name": name,
        "date": date,
        "lat": round(float(lat), 5),
        "lon": round(float(lon), 5),
        "cls": cls,
        "deaths": deaths if deaths is not None else "Unknown",
        "sea": sea,
        "precision": precision,
        "desc": desc,
        "src": clean_srcs,
    }
    return rec


def validate_candidate_through_v3(
    candidate: dict[str, Any],
    pipeline: AutonomousEnrichmentPipeline,
    dedup_index: CatalogueDedupIndex,
) -> dict[str, Any]:
    """Run candidate through Autonomous Enrichment v3 + strict new-record ingestion gates."""
    v3_input = {
        "name": candidate.get("name"),
        "slug": slugify_name(candidate.get("name") or ""),
        "date": candidate.get("date") or "",
        "lat": candidate.get("lat"),
        "lon": candidate.get("lon"),
        "cls": candidate.get("cls") or "other",
        "deaths": candidate.get("deaths"),
        "sea": candidate.get("sea") or "Unknown",
        "precision": candidate.get("precision") or "unknown",
        "desc": candidate.get("desc") or "",
        "src": candidate.get("src") or [],
    }

    v3_res = pipeline.enrich_record(v3_input)
    contract_errors = validate_v3_record_contract(v3_res)

    if contract_errors:
        return {
            "status": "FAIL",
            "reason": f"v3_contract_errors:{contract_errors}",
            "candidate": candidate,
            "v3_result": v3_res,
        }

    if v3_res.get("outcome") != "PASS":
        return {
            "status": "FAIL",
            "reason": f"v3_rejected:{v3_res.get('decision_reason')}",
            "candidate": candidate,
            "v3_result": v3_res,
        }

    after = v3_res.get("after_values") or {}
    lat = after.get("lat") if _is_non_zero_valid_coord(after.get("lat"), after.get("lon")) else candidate.get("lat")
    lon = after.get("lon") if _is_non_zero_valid_coord(after.get("lat"), after.get("lon")) else candidate.get("lon")
    if not _is_non_zero_valid_coord(lat, lon):
        return {
            "status": "FAIL",
            "reason": "missing_or_invalid_coordinates_after_v3_geo",
            "candidate": candidate,
            "v3_result": v3_res,
        }

    canonical_rec = build_canonical_incident_record(candidate, v3_res)

    if extract_year(canonical_rec.get("date")) is None:
        return {
            "status": "FAIL",
            "reason": "missing_verifiable_year_after_v3",
            "candidate": candidate,
            "v3_result": v3_res,
        }

    if len(canonical_rec.get("desc", "")) < 40:
        return {
            "status": "FAIL",
            "reason": "insufficient_grounded_description",
            "candidate": candidate,
            "v3_result": v3_res,
        }

    if not canonical_rec.get("src"):
        return {
            "status": "FAIL",
            "reason": "no_verified_source_urls",
            "candidate": candidate,
            "v3_result": v3_res,
        }

    # Post-enrichment dedup check (catches aliases or URLs discovered during v3)
    dup_reason = dedup_index.check_duplicate(canonical_rec)
    if dup_reason:
        return {
            "status": "DUPLICATE",
            "reason": f"post_v3_{dup_reason}",
            "candidate": candidate,
            "v3_result": v3_res,
        }

    return {
        "status": "PASS",
        "reason": str(v3_res.get("decision_reason") or "v3_passed"),
        "discovery_source": candidate.get("discovery_source"),
        "final_confidence": v3_res.get("final_confidence"),
        "canonical_record": canonical_rec,
        "v3_summary": {
            "outcome": v3_res.get("outcome"),
            "research_status": v3_res.get("research_status"),
            "identity_status": v3_res.get("identity_status"),
            "evidence_status": v3_res.get("evidence_status"),
            "verification_status": v3_res.get("verification_status"),
            "sources_consulted": v3_res.get("sources_consulted", [])[:5],
        },
    }
