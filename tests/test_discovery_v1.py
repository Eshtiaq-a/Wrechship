#!/usr/bin/env python3
"""Unit & integration tests for scripts/discovery_v1 (Autonomous Shipwreck Discovery Pipeline)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts.discovery_v1.dedup_filter import (
    CatalogueDedupIndex,
    normalize_vessel_name,
    prefilter_candidate,
)
from scripts.discovery_v1.pipeline import apply_discovered_wrecks, rollback_discovery_apply
from scripts.discovery_v1.sources import (
    MAIB_VESSEL_RE,
    NEWS_VESSEL_NAME_RE,
    RSS_WRECK_CUE_RE,
    clean_vessel_title,
    extract_date_from_text,
    infer_vessel_class,
)
from scripts.discovery_v1.validator_bridge import validate_candidate_through_v3
from scripts.enrichment_v3.contracts import SCHEMA_VERSION
from scripts.enrichment_v3.migration import parse_incidents_js, sha256_file


class _StubV3Pipeline:
    """Deterministic stub for AutonomousEnrichmentPipeline.enrich_record."""

    def __init__(self, response: dict[str, Any]) -> None:
        self._resp = response

    def enrich_record(self, record: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        return dict(self._resp)


def _valid_v3_pass(name: str = "MV Example Star", date: str = "2025-02-14", lat: float = 12.5, lon: float = 43.2) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "slug": "mv-example-star",
        "outcome": "PASS",
        "research_status": "completed",
        "identity_status": "verified",
        "evidence_status": "verified",
        "verification_status": "verified",
        "decision_reason": "Verified shipwreck from primary maritime sources",
        "sources_consulted": ["https://en.wikipedia.org/wiki/MV_Example_Star"],
        "unresolved_issues": [],
        "research_attempts": 1,
        "final_confidence": 0.92,
        "before_values": {"name": name},
        "field_provenance": {"name": {"source": "https://en.wikipedia.org/wiki/MV_Example_Star"}},
        "after_values": {
            "name": name,
            "date": date,
            "lat": lat,
            "lon": lon,
            "cls": "cargo",
            "deaths": 2,
            "sea": "Red Sea",
            "desc": "Cargo vessel MV Example Star sank in the Red Sea on 14 February 2025 after hull failure.",
            "src": ["https://en.wikipedia.org/wiki/MV_Example_Star"],
        },
        "geo": {"precision": "exact"},
    }


def test_normalize_and_extract_helpers() -> None:
    assert normalize_vessel_name("Sinking of the MV Rubymar") == "rubymar"
    assert normalize_vessel_name("RMS Titanic") == "titanic"
    assert clean_vessel_title("Bayesian (yacht)") == "Bayesian"
    assert extract_date_from_text("The vessel sank on 19 August 2024 off Sicily.") == "2024-08-19"
    assert extract_date_from_text("Sunk in March 2, 2024 in the Red Sea.") == "2024-03-02"
    assert infer_vessel_class("MV Rubymar", "was a Belize-flagged bulk carrier cargo ship") == "cargo"
    assert infer_vessel_class("Bayesian", "was a 56-metre sailing superyacht that sank") == "ferry"


def test_dedup_index_catches_url_name_slug_and_geo_duplicates() -> None:
    catalogue = [
        {
            "name": "RMS Titanic",
            "date": "1912-04-15",
            "lat": 41.7255,
            "lon": -49.9469,
            "src": ["https://en.wikipedia.org/wiki/Titanic"],
        },
        {
            "name": "MV Rubymar",
            "date": "2024-03-02",
            "lat": 12.66,
            "lon": 43.34,
            "src": ["https://en.wikipedia.org/wiki/MV_Rubymar"],
        },
    ]
    idx = CatalogueDedupIndex(catalogue)

    # URL duplicate
    assert idx.check_duplicate({
        "name": "Different Name",
        "date": "2024-03-02",
        "src": ["https://en.wikipedia.org/wiki/MV_Rubymar"],
    }) is not None

    # Prefix-stripped name + year duplicate
    assert idx.check_duplicate({
        "name": "Sinking of the Rubymar",
        "date": "2024-03-02",
        "src": ["https://en.wikipedia.org/wiki/Sinking_of_Rubymar"],
    }) is not None

    # Geo + year + token overlap duplicate
    assert idx.check_duplicate({
        "name": "Rubymar bulk carrier",
        "date": "2024-03-03",
        "lat": 12.68,
        "lon": 43.35,
        "src": ["https://example.org/rubymar"],
    }) is not None

    # Genuine novel wreck passes dedup
    assert idx.check_duplicate({
        "name": "MV Totally Novel Wreck",
        "date": "2025-07-10",
        "lat": 35.12,
        "lon": 14.22,
        "src": ["https://en.wikipedia.org/wiki/MV_Totally_Novel_Wreck"],
    }) is None


def test_prefilter_rejects_noise_and_keeps_genuine_wrecks() -> None:
    assert prefilter_candidate({
        "name": "List of shipwrecks in 2025",
        "wiki_title": "List of shipwrecks in 2025",
        "desc": "This is a list of shipwrecks in 2025.",
        "src": ["https://en.wikipedia.org/wiki/List_of_shipwrecks_in_2025"],
    }) is not None

    assert prefilter_candidate({
        "name": "Titanic (film)",
        "wiki_title": "Titanic (1997 film)",
        "desc": "Titanic is a 1997 film directed by James Cameron starring Leonardo DiCaprio.",
        "src": ["https://en.wikipedia.org/wiki/Titanic_(1997_film)"],
    }) is not None

    assert prefilter_candidate({
        "name": "MV New Vessel",
        "wiki_title": "MV New Vessel",
        "desc": "MV New Vessel was a cargo ship that sank in the Mediterranean Sea on 5 May 2025 after a fire.",
        "src": ["https://en.wikipedia.org/wiki/MV_New_Vessel"],
    }) is None


def test_validator_bridge_enforces_v3_pass_and_coords() -> None:
    idx = CatalogueDedupIndex([])
    cand = {
        "name": "MV Example Star",
        "date": "2025-02-14",
        "lat": 12.5,
        "lon": 43.2,
        "cls": "cargo",
        "desc": "Cargo vessel MV Example Star sank in the Red Sea on 14 February 2025 after hull failure.",
        "src": ["https://en.wikipedia.org/wiki/MV_Example_Star"],
        "discovery_source": "wikipedia:Category:2025 shipwrecks",
    }

    # Valid PASS promotes to canonical record
    ok = validate_candidate_through_v3(cand, _StubV3Pipeline(_valid_v3_pass()), idx)
    assert ok["status"] == "PASS"
    assert ok["canonical_record"]["name"] == "MV Example Star"
    assert ok["canonical_record"]["lat"] == 12.5

    # Missing/zero coordinates rejected even if v3 returned PASS
    bad_geo_resp = _valid_v3_pass(lat=0.0, lon=0.0)
    cand_no_geo = dict(cand, lat=None, lon=None)
    bad_geo = validate_candidate_through_v3(cand_no_geo, _StubV3Pipeline(bad_geo_resp), idx)
    assert bad_geo["status"] == "FAIL"
    assert "coordinates" in bad_geo["reason"]

    # v3 FAIL is rejected
    fail_resp = _valid_v3_pass()
    fail_resp["outcome"] = "FAIL"
    fail_resp["decision_reason"] = "insufficient_evidence"
    failed = validate_candidate_through_v3(cand, _StubV3Pipeline(fail_resp), idx)
    assert failed["status"] == "FAIL"


def test_atomic_apply_and_exact_rollback(tmp_path: Path) -> None:
    inc_path = tmp_path / "incidents.js"
    inc_path.write_text(
        'const INCIDENTS = [\n {\n  name: "RMS Titanic",\n  date: "1912-04-15",\n  lat: 41.7255,\n  lon: -49.9469,\n  cls: "ferry",\n  deaths: 1500,\n  sea: "North Atlantic",\n  precision: "exact",\n  desc: "Sank in 1912.",\n  src: ["https://en.wikipedia.org/wiki/Titanic"]\n }\n];\n',
        encoding="utf-8",
    )
    orig_sha = sha256_file(inc_path)

    passed_path = tmp_path / "passed_new_wrecks.json"
    passed_path.write_text(
        json.dumps([
            {
                "status": "PASS",
                "canonical_record": {
                    "name": "MV Example Star",
                    "date": "2025-02-14",
                    "lat": 12.5,
                    "lon": 43.2,
                    "cls": "cargo",
                    "deaths": 2,
                    "sea": "Red Sea",
                    "precision": "exact",
                    "desc": "Cargo vessel MV Example Star sank in the Red Sea on 14 February 2025.",
                    "src": ["https://en.wikipedia.org/wiki/MV_Example_Star"],
                },
            }
        ]),
        encoding="utf-8",
    )

    # Dry run does not mutate
    dry = apply_discovered_wrecks(passed_path, incidents_path=inc_path, dry_run=True)
    assert dry["mode"] == "dry_run"
    assert dry["would_append"] == 1
    assert sha256_file(inc_path) == orig_sha

    # Confirm apply appends cleanly
    applied = apply_discovered_wrecks(passed_path, incidents_path=inc_path, dry_run=False)
    assert applied["before_count"] == 1
    assert applied["after_count"] == 2
    _, parsed, _ = parse_incidents_js(inc_path)
    assert len(parsed) == 2
    assert parsed[1]["name"] == "MV Example Star"

    # Rollback restores exact byte-for-byte SHA-256
    rb = rollback_discovery_apply(Path(applied["manifest_path"]))
    assert rb["restored_sha256"] == orig_sha
    assert sha256_file(inc_path) == orig_sha


def test_non_wikipedia_maib_and_rss_extractors() -> None:
    m1 = MAIB_VESSEL_RE.search("Capsize and sinking of fishing vessel Njord with loss of 1 life")
    assert m1 and m1.group(1).strip() == "Njord"

    m2 = MAIB_VESSEL_RE.search("Capsize and sinking of twin-rig prawn trawler Jubilee Star")
    assert m2 and m2.group(1).strip() == "Jubilee Star"

    assert RSS_WRECK_CUE_RE.search("Bulk carrier MV Rubymar sinks in the Red Sea after missile strike")
    assert not RSS_WRECK_CUE_RE.search("Container freight rates rise 4% on Asia-Europe lane")

    nm = NEWS_VESSEL_NAME_RE.search("Coast Guard rescues crew after MV Ocean Horizon sank off Crete")
    assert nm and nm.group(0) == "MV Ocean Horizon"
