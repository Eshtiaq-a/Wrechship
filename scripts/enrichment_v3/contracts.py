#!/usr/bin/env python3
"""
A7 (Quality Architecture Engineer) — Authoritative Data Contracts & Source Hierarchy.

Enforces strictly binary final outcomes: PASS | FAIL.
Zero human-review or quarantine states exist in this contract.
Pure Python stdlib. Deterministic.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

SCHEMA_VERSION = "enrichment-v3.0"

# Strictly two authoritative final outcomes — NO QUARANTINE, NO HUMAN_REVIEW
OUTCOMES = ("PASS", "FAIL")

RESEARCH_STATUSES = ("RESOLVED", "PARTIAL", "EXHAUSTED", "NOT_FOUND")
IDENTITY_STATUSES = ("VERIFIED", "PROBABLE", "AMBIGUOUS", "MISMATCH", "UNRESOLVED")
EVIDENCE_STATUSES = ("CORROBORATED", "SINGLE_CREDIBLE", "TIER4_ONLY", "UNSUPPORTED", "FABRICATED")
VERIFICATION_STATUSES = ("RECONCILED", "PRECISION_UPGRADED", "UNRESOLVED_CONTRADICTION", "INSUFFICIENT_DATA")

COORDINATE_PRECISIONS = (
    "EXACT_WRECK_SITE",
    "VERIFIED_NEARBY",
    "APPROXIMATE_SEA_AREA",
    "REGION_ESTIMATE",
    "UNKNOWN",
)

FAILURE_CATEGORIES = (
    "FABRICATION",
    "IDENTITY",
    "INCIDENT_EXISTENCE",
    "EVIDENCE",
    "CONTRADICTION",
)

# Forbidden legacy human-review / quarantine tokens that must NEVER appear in v3 output keys or outcomes
PROHIBITED_LEGACY_TOKENS = frozenset({
    "human_approval_required",
    "pending_human_review",
    "APPROVED_FOR_HUMAN_REVIEW",
    "QUARANTINED",
    "QUARANTINE",
    "REVIEW_SHEET",
    "auto_approved",
    "manual_approval",
    "approval_required",
})

# --------------------------------------------------------------------------- #
# 4-Tier Source Hierarchy (Part 4)
# --------------------------------------------------------------------------- #
TIER1_DOMAINS = (
    "noaa.gov", "archives.gov", "nationalarchives.gov.uk", "emodnet",
    "rmg.co.uk", "iwm.org.uk", "history.navy.mil", "uscg.mil", "gov.uk",
    "nps.gov", "loc.gov", "maritime.dot.gov", "amsa.gov.au", "hydro.gov",
    "britishnewspaperarchive.co.uk", "chroniclingamerica.loc.gov",
)

TIER2_DOMAINS = (
    "britannica.com", "uboat.net", "combinedfleet.com", "navsource.org",
    "miramarshipindex", "jstor.org", "doi.org", "si.edu", "marinersmuseum.org",
    "titanicinquiry.org", "encyclopedia-titanica.org", "wrecksite.eu",
    "naval-history.net", "clydeships.co.uk", "tynebuiltships.co.uk",
)

TIER3_DOMAINS = (
    "wikipedia.org", "wikidata.org", "wikimedia.org", "shipwrecks.com",
    "maritimequest.com", "historicshipping.com", "openstreetmap.org",
)

# Known Wikipedia mirrors / scrapers that must NOT count as independent corroboration
CIRCULAR_MIRROR_DOMAINS = (
    "wikiwand.com", "alchetron.com", "dbpedia.org", "revolvy.com",
    "everything2.com", "academic.com", "wand.com", "wikimili.com",
    "infogalactic.com", "handwiki.org", "kiddle.co",
)


def canonicalize_source_url(url: str) -> str:
    """Normalize equivalent URL forms (e.g., Wikidata entity URI -> https://www.wikidata.org/wiki/Q...)."""
    s = str(url or "").strip()
    m = re.match(r"^https?://(?:www\.)?wikidata\.org/(?:entity|wiki)/(Q\d+)/?$", s, flags=re.I)
    if m:
        return f"https://www.wikidata.org/wiki/{m.group(1).upper()}"
    return s


def publisher_family(url: str) -> str:
    """Map a source URL to its independent publisher family (collapsing Wikimedia sites into one)."""
    m = re.match(r"https?://([^/]+)", str(url or "").lower())
    if not m:
        return "unknown"
    host = m.group(1).removeprefix("www.")
    if host.endswith("wikipedia.org") or host.endswith("wikidata.org") or host.endswith("wikimedia.org"):
        return "wikimedia"
    return host


def _host_matches_domain(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def classify_source_tier(url: str) -> tuple[int, str, bool]:
    """Classify a source URL into (tier: 1..4, source_type: str, is_mirror: bool).

    Uses strict right-anchored host/TLD matching to prevent domain spoofing.
    """
    if not url or not isinstance(url, str):
        return (4, "invalid", False)
    try:
        parsed = urllib.parse.urlsplit(url.strip())
        host = (parsed.hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
    except Exception:
        return (4, "invalid", False)

    if not host or parsed.scheme not in ("http", "https"):
        return (4, "invalid", False)

    for mirror in CIRCULAR_MIRROR_DOMAINS:
        if _host_matches_domain(host, mirror):
            return (4, "circular_mirror", True)

    if re.search(r"\.(?:gov|mil)(?:\.[a-z]{2})?$", host):
        return (1, "government_or_military_record", False)
    for d in TIER1_DOMAINS:
        if _host_matches_domain(host, d):
            return (1, "official_archive_or_museum", False)

    if re.search(r"\.(?:edu|ac)(?:\.[a-z]{2})?$", host):
        return (2, "academic_institution", False)
    for d in TIER2_DOMAINS:
        if _host_matches_domain(host, d):
            return (2, "maritime_history_database", False)

    for d in TIER3_DOMAINS:
        if _host_matches_domain(host, d):
            stype = "wikidata" if "wikidata" in host else ("wikipedia" if "wikipedia" in host else "maritime_reference")
            return (3, stype, False)

    return (4, "community_or_unclassified", False)


def slugify_name(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")
    return s or "unknown-wreck"


@dataclass
class RetrievedSource:
    """Single retrieved external evidence source (A2)."""
    url: str
    title: str
    source_tier: int
    source_type: str
    retrieved_at: str
    http_status: Optional[int]
    ok: bool
    passage: str = ""
    claims_supported: list[str] = field(default_factory=list)
    is_circular_mirror: bool = False
    is_duplicate_of: Optional[str] = None
    error: Optional[str] = None
    structured_facts: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FailureDiagnostics:
    """Mandatory structured explanation for every FAIL outcome (Part 5)."""
    failure_category: str
    what_was_missing: list[str]
    what_was_searched: list[str]
    sources_consulted: list[str]
    why_insufficient: str
    what_prevented_pass: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_v3_record_contract(record: dict[str, Any]) -> list[str]:
    """Verify a v3 enrichment output strictly adheres to the authoritative contract."""
    errors: list[str] = []
    if record.get("schema_version") != SCHEMA_VERSION:
        errors.append("invalid_schema_version")
    outcome = record.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"invalid_outcome:{outcome}")
    required_keys = (
        "slug", "outcome", "research_status", "identity_status",
        "evidence_status", "verification_status", "decision_reason",
        "sources_consulted", "unresolved_issues", "research_attempts",
        "final_confidence", "before_values", "after_values", "field_provenance",
    )
    for k in required_keys:
        if k not in record:
            errors.append(f"missing_key:{k}")

    # Guarantee zero legacy human-review / quarantine leakage
    for k, v in record.items():
        if k in PROHIBITED_LEGACY_TOKENS:
            errors.append(f"prohibited_legacy_key:{k}")
        if isinstance(v, str) and v in PROHIBITED_LEGACY_TOKENS:
            errors.append(f"prohibited_legacy_value:{k}={v}")

    if outcome == "FAIL":
        fd = record.get("failure_diagnostics")
        if not isinstance(fd, dict):
            errors.append("fail_missing_diagnostics")
        else:
            for fk in ("failure_category", "what_was_missing", "what_was_searched",
                       "sources_consulted", "why_insufficient", "what_prevented_pass"):
                if fk not in fd:
                    errors.append(f"fail_diagnostics_missing:{fk}")
            if fd.get("failure_category") not in FAILURE_CATEGORIES:
                errors.append(f"invalid_failure_category:{fd.get('failure_category')}")

    return errors
