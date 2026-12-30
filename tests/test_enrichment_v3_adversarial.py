#!/usr/bin/env python3
"""
A9 (Adversarial Testing Agent) — Adversarial PASS/FAIL Suite for Enrichment v3.

Explicitly challenges the implementation across every required Part 9 scenario:
  1. Famous historical wrecks (Titanic, Lusitania, Bismarck, Wilhelm Gustloff, Andrea Doria) -> PASS
  2. Obscure corroborated historical wreck with missing coordinates -> PASS with honest UNKNOWN precision
  3. Obscure uncorroborated wreck with zero retrievable sources -> FAIL (INCIDENT_EXISTENCE) + full diagnostics
  4. Date precision differences (1912 vs 1912-04-15) -> PASS; unexplainable 30-year clash -> FAIL (CONTRADICTION)
  5. Conflicting casualty numbers (1500 vs 1501 -> PASS; 0 vs 1500 -> FAIL CONTRADICTION)
  6. Duplicate vessel identities / wrong-incident homonym (film or wrong-century ship) -> FAIL (IDENTITY)
  7. Fabricated citations / unretrieved provenance URLs -> FAIL (FABRICATION)
  8. Fabricated coordinates ((99, 200) or (0, 0) injected) -> FAIL (FABRICATION)
  9. Tier-4-only forum/blog sources & circular Wikipedia mirrors -> FAIL (EVIDENCE)
 10. Attempt to smuggle legacy human-review / quarantine states -> rejected by contract validator
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.enrichment_v3.cache_and_limits import DiskCache, HostRateLimiter
from scripts.enrichment_v3.contracts import (
    RetrievedSource,
    validate_v3_record_contract,
)
from scripts.enrichment_v3.pipeline import AutonomousEnrichmentPipeline


def _pipe(tmp_path: Path) -> AutonomousEnrichmentPipeline:
    return AutonomousEnrichmentPipeline(
        cache=DiskCache(tmp_path / "cache"),
        limiter=HostRateLimiter(default_interval_s=0.0),
        offline=True,
    )


def _src(
    url: str,
    title: str,
    passage: str,
    *,
    tier: int = 3,
    stype: str = "wikipedia",
    ok: bool = True,
    http_status: int = 200,
    is_mirror: bool = False,
    facts: dict[str, Any] | None = None,
) -> RetrievedSource:
    return RetrievedSource(
        url=url,
        title=title,
        source_tier=tier,
        source_type=stype,
        retrieved_at="2026-12-30T00:00:00Z",
        http_status=http_status,
        ok=ok,
        passage=passage,
        is_circular_mirror=is_mirror,
        structured_facts=facts or {},
    )


class TestFamousHistoricalWrecksMustPass:
    @pytest.mark.parametrize(
        "record,sources,expected_date",
        [
            (
                {
                    "name": "RMS Titanic",
                    "date": "1912",
                    "deaths": 1500,
                    "cls": "ferry",
                    "sea": "North Atlantic Ocean",
                    "lat": 41.7258,
                    "lon": -49.9469,
                    "desc": "Sank in 1912.",
                },
                [
                    _src(
                        "https://en.wikipedia.org/wiki/Titanic",
                        "Titanic",
                        "RMS Titanic was a British ocean liner that sank in the North Atlantic Ocean on 15 April 1912 after striking an iceberg, with 1,501 casualties.",
                        facts={"date": "1912-04-15", "deaths": 1501, "lat": 41.7258, "lon": -49.9469},
                    ),
                ],
                "1912-04-15",
            ),
            (
                {
                    "name": "RMS Lusitania",
                    "date": "1915-05-07",
                    "deaths": 1198,
                    "cls": "ferry",
                    "sea": "Celtic Sea",
                    "lat": 51.4167,
                    "lon": -8.55,
                    "desc": "Torpedoed in 1915.",
                },
                [
                    _src(
                        "https://en.wikipedia.org/wiki/RMS_Lusitania",
                        "RMS Lusitania",
                        "RMS Lusitania was a British ocean liner torpedoed and sunk by German submarine U-20 on 7 May 1915 off the southern coast of Ireland, killing 1,197 passengers and crew.",
                        facts={"date": "1915-05-07", "deaths": 1197},
                    ),
                ],
                "1915-05-07",
            ),
            (
                {
                    "name": "Bismarck",
                    "date": "1941-05-27",
                    "deaths": 2100,
                    "cls": "military",
                    "sea": "North Atlantic Ocean",
                    "lat": 48.1667,
                    "lon": -16.2,
                    "desc": "German battleship sunk in 1941.",
                },
                [
                    _src(
                        "https://en.wikipedia.org/wiki/German_battleship_Bismarck",
                        "German battleship Bismarck",
                        "Bismarck was the first of two Bismarck-class battleships built for Nazi Germany's Kriegsmarine; she was sunk on 27 May 1941 in the North Atlantic with over 2,000 deaths.",
                        facts={"date": "1941-05-27", "deaths": 2091},
                    ),
                ],
                "1941-05-27",
            ),
            (
                {
                    "name": "MV Wilhelm Gustloff",
                    "date": "1945-01-30",
                    "deaths": 9000,
                    "cls": "ferry",
                    "sea": "Baltic Sea",
                    "lat": 55.122,
                    "lon": 17.703,
                    "desc": "Sunk in Baltic Sea.",
                },
                [
                    _src(
                        "https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff",
                        "MV Wilhelm Gustloff",
                        "MV Wilhelm Gustloff was a German military transport ship and former passenger liner sunk on 30 January 1945 by Soviet submarine S-13 in the Baltic Sea, killing an estimated 9,400 people.",
                        facts={"date": "1945-01-30", "deaths": 9400},
                    ),
                ],
                "1945-01-30",
            ),
            (
                {
                    "name": "SS Andrea Doria",
                    "date": "1956",
                    "deaths": 46,
                    "cls": "ferry",
                    "sea": "North Atlantic Ocean",
                    "lat": 40.49,
                    "lon": -69.85,
                    "desc": "Italian liner collision.",
                },
                [
                    _src(
                        "https://en.wikipedia.org/wiki/SS_Andrea_Doria",
                        "SS Andrea Doria",
                        "SS Andrea Doria was an Italian ocean liner that collided with MS Stockholm and sank on 26 July 1956 off Nantucket, resulting in 46 deaths.",
                        facts={"date": "1956-07-26", "deaths": 46},
                    ),
                ],
                "1956-07-26",
            ),
        ],
    )
    def test_famous_ship_passes_without_human_review(
        self, tmp_path: Path, record: dict[str, Any], sources: list[RetrievedSource], expected_date: str
    ) -> None:
        res = _pipe(tmp_path).enrich_record(record, injected_sources=sources)
        assert res["outcome"] == "PASS"
        assert res["after_values"]["date"] == expected_date
        assert res["failure_diagnostics"] is None
        assert validate_v3_record_contract(res) == []


class TestObscureAndMissingDataHonesty:
    def test_obscure_corroborated_wreck_missing_coords_passes_with_unknown_precision(self, tmp_path: Path) -> None:
        rec = {
            "name": "Schooner Mary Ann",
            "date": "1884",
            "deaths": None,
            "cls": "cargo",
            "sea": "",
            "lat": None,
            "lon": None,
            "desc": "Lost in a gale in 1884.",
        }
        src = _src(
            "https://www.nationalarchives.gov.uk/records/mary-ann-1884",
            "Schooner Mary Ann (1884)",
            "The merchant schooner Mary Ann foundered in a winter gale in 1884 with her exact wreck site unlocated.",
            tier=1,
            stype="official_archive_or_museum",
            facts={"date": "1884"},
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src])
        assert res["outcome"] == "PASS"
        assert res["geo_assessment"]["coordinate_precision"] == "UNKNOWN"
        assert res["after_values"]["lat"] is None

    def test_zero_retrievable_sources_fails_with_complete_diagnostics(self, tmp_path: Path) -> None:
        rec = {
            "name": "Phantom Unverified Vessel XYZ-999",
            "date": "1901",
            "deaths": None,
            "cls": "other",
            "sea": "Unknown",
            "lat": None,
            "lon": None,
            "desc": "No sources.",
        }
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[])
        assert res["outcome"] == "FAIL"
        diag = res["failure_diagnostics"]
        assert diag is not None
        assert diag["failure_category"] == "INCIDENT_EXISTENCE"
        assert diag["what_was_searched"]
        assert diag["why_insufficient"]
        assert diag["what_prevented_pass"]
        assert validate_v3_record_contract(res) == []


class TestAdversarialAttacksMustFail:
    def test_unreconcilable_date_contradiction_fails(self, tmp_path: Path) -> None:
        rec = {"name": "SS Northwind", "date": "1912-04-15", "cls": "cargo", "lat": 50.0, "lon": -10.0}
        src = _src(
            "https://en.wikipedia.org/wiki/SS_Northwind",
            "SS Northwind",
            "SS Northwind was a cargo steamship that sank in 1968 after a fire in the Atlantic.",
            facts={"date": "1968-11-02"},
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src])
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] in ("CONTRADICTION", "IDENTITY")

    def test_unreconcilable_casualty_contradiction_fails(self, tmp_path: Path) -> None:
        rec = {"name": "SS Coastal Star", "date": "1955-03-10", "deaths": 0, "cls": "ferry", "lat": 42.0, "lon": -70.0}
        src = _src(
            "https://en.wikipedia.org/wiki/SS_Coastal_Star",
            "SS Coastal Star",
            "SS Coastal Star was a passenger ferry that capsized on 10 March 1955, killing 1,450 people.",
            facts={"date": "1955-03-10", "deaths": 1450},
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src])
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] == "CONTRADICTION"

    def test_homonym_wrong_incident_fails_identity(self, tmp_path: Path) -> None:
        rec = {"name": "Titanic", "date": "1912-04-15", "cls": "ferry"}
        film = _src(
            "https://en.wikipedia.org/wiki/Titanic_(1997_film)",
            "Titanic (1997 film)",
            "Titanic is a 1997 epic romance and disaster film directed by James Cameron.",
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[film])
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] in ("IDENTITY", "INCIDENT_EXISTENCE")

    def test_fabricated_citation_url_in_provenance_fails(self, tmp_path: Path) -> None:
        rec = {"name": "RMS Titanic", "date": "1912", "deaths": 1500, "cls": "ferry", "lat": 41.7258, "lon": -49.9469}
        src = _src(
            "https://en.wikipedia.org/wiki/Titanic",
            "Titanic",
            "RMS Titanic was a British ocean liner that sank on 15 April 1912.",
            facts={"date": "1912-04-15"},
        )
        # Adversarial injection of an unretrieved/fabricated provenance URL
        fake_prov = {
            "deaths": {
                "before": 1500,
                "after": 1502,
                "source_url": "https://fake-archive.invalid/never-retrieved",
                "derivation": "fabricated_test",
            }
        }
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src], injected_provenance_override=fake_prov)
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] == "FABRICATION"

    def test_fabricated_coordinates_fail(self, tmp_path: Path) -> None:
        rec = {"name": "RMS Titanic", "date": "1912-04-15", "cls": "ferry", "lat": None, "lon": None}
        src = _src(
            "https://en.wikipedia.org/wiki/Titanic",
            "Titanic",
            "RMS Titanic sank on 15 April 1912 in the North Atlantic.",
            facts={"date": "1912-04-15"},
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src], proposed_lat=99.5, proposed_lon=210.0)
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] == "FABRICATION"

    def test_tier4_only_and_circular_mirror_cannot_pass(self, tmp_path: Path) -> None:
        rec = {"name": "SS Rumor", "date": "1933", "cls": "cargo"}
        forum = _src(
            "https://shipforum.example.net/thread/99",
            "SS Rumor",
            "User post claiming the cargo ship SS Rumor sank in 1933.",
            tier=4,
            stype="community_or_unclassified",
        )
        mirror = _src(
            "https://www.wikiwand.com/en/SS_Rumor",
            "SS Rumor",
            "Mirror copy claiming SS Rumor sank in 1933.",
            tier=4,
            stype="circular_mirror",
            is_mirror=True,
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[forum, mirror])
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] in ("EVIDENCE", "INCIDENT_EXISTENCE")

    def test_legacy_human_review_injection_rejected_by_contract(self) -> None:
        forged = {
            "schema_version": "enrichment-v3.0",
            "slug": "rms-titanic",
            "outcome": "APPROVED_FOR_HUMAN_REVIEW",
            "human_approval_required": True,
            "research_status": "RESOLVED",
            "identity_status": "VERIFIED",
            "evidence_status": "CORROBORATED",
            "verification_status": "RECONCILED",
            "decision_reason": "forged",
            "sources_consulted": [],
            "unresolved_issues": [],
            "research_attempts": 1,
            "final_confidence": 0.9,
        }
        errs = validate_v3_record_contract(forged)
        assert errs, "Contract validator must reject legacy human-review outcomes and keys"

    def test_launch_date_does_not_contradict_sinking_date(self, tmp_path: Path) -> None:
        """Regression from live SS Andrea Doria pilot: launch date (1951) vs sinking date (1956)."""
        rec = {"name": "SS Andrea Doria", "date": "1956-07-25", "deaths": 46, "cls": "ferry", "lat": 40.49, "lon": -69.85}
        src = _src(
            "https://en.wikipedia.org/wiki/SS_Andrea_Doria",
            "SS Andrea Doria",
            "SS Andrea Doria was launched on 16 June 1951 in Genoa. She collided with MS Stockholm and sank on 25 July 1956, killing 46 people.",
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src])
        assert res["outcome"] == "PASS"

    def test_casualty_subgroup_does_not_contradict_total_deaths(self, tmp_path: Path) -> None:
        """Regression from live RMS Lusitania pilot: '128 Americans' subset vs 1,197 total deaths."""
        rec = {"name": "RMS Lusitania", "date": "1915-05-07", "deaths": 1198, "cls": "ferry", "lat": 51.4167, "lon": -8.55}
        src = _src(
            "https://en.wikipedia.org/wiki/RMS_Lusitania",
            "RMS Lusitania",
            "RMS Lusitania was torpedoed on 7 May 1915, killing 1,197 passengers and crew, including 128 Americans.",
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src])
        assert res["outcome"] == "PASS"

    def test_generic_shipwreck_stopwords_do_not_match_unrelated_wreck(self, tmp_path: Path) -> None:
        """Regression from live pilot: 'shipwreck possibly the Malta' must not match 'Bajo de la Campana Phoenician shipwreck'."""
        rec = {"name": "shipwreck possibly the Malta", "date": "Unknown", "cls": "cargo"}
        unrelated = _src(
            "https://en.wikipedia.org/wiki/Bajo_de_la_Campana_Phoenician_shipwreck",
            "Bajo de la Campana Phoenician shipwreck",
            "The Bajo de la Campana Phoenician shipwreck is a seventh-century BC shipwreck near Cartagena, Spain.",
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[unrelated])
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] in ("IDENTITY", "INCIDENT_EXISTENCE")

    def test_c1_domain_tier_spoofing_blocked(self) -> None:
        from scripts.enrichment_v3.contracts import classify_source_tier
        assert classify_source_tier("https://evil-emodnet-blog.com/fake")[0] == 4
        assert classify_source_tier("https://fake.gov.evil.com/fake")[0] == 4
        assert classify_source_tier("https://britannica.com.evil.org/fake")[0] == 4

    def test_c2_sister_ship_and_human_biography_rejected(self, tmp_path: Path) -> None:
        from scripts.enrichment_v3.vessel_identity import assess_source_identity
        dona_paz = {"name": "MV Doña Paz", "date": "1987-12-20", "cls": "ferry"}
        marilyn = _src(
            "https://en.wikipedia.org/wiki/MV_Do%C3%B1a_Marilyn",
            "MV Doña Marilyn",
            "MV Doña Marilyn was a sister ship of MV Doña Paz that sank in October 1988 during Typhoon Unsang.",
            facts={"date": "1988-10-24"},
        )
        assert assess_source_identity(dona_paz, marilyn)["status"] == "MISMATCH"

        andrea_doria = {"name": "SS Andrea Doria", "date": "1956-07-25", "cls": "ferry"}
        admiral = _src(
            "https://en.wikipedia.org/wiki/Andrea_Doria",
            "Andrea Doria",
            "Andrea Doria was an Italian statesman, condottiero and admiral from Genoa who commanded naval fleets.",
            facts={"instance_of": "Q5"},
        )
        assert assess_source_identity(andrea_doria, admiral)["status"] == "MISMATCH"

    def test_c3_nominatim_provenance_bypass_and_ungrounded_claim_fail(self, tmp_path: Path) -> None:
        rec = {"name": "RMS Titanic", "date": "1912", "deaths": 1500, "cls": "ferry", "lat": 41.7258, "lon": -49.9469}
        src = _src(
            "https://en.wikipedia.org/wiki/Titanic",
            "Titanic",
            "RMS Titanic was a British ocean liner that sank on 15 April 1912 with 1,500 deaths.",
            facts={"date": "1912-04-15", "deaths": 1500},
        )
        # Exploit 1: Nominatim URL smuggled into deaths provenance
        fake_nom = {
            "deaths": {
                "before": 1500,
                "after": 99999,
                "source_url": "https://nominatim.openstreetmap.org/FAKE_NEVER_RETRIEVED",
                "derivation": "fabricated",
            }
        }
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src], injected_provenance_override=fake_nom)
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] == "FABRICATION"

    def test_h1_ssrf_targets_blocked(self) -> None:
        from scripts.enrichment_v3.source_retrieval import is_safe_public_url
        for bad in (
            "http://127.0.0.1:31415/v1/chat/completions",
            "http://localhost:8080/secret",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.1/internal",
            "file:///etc/passwd",
        ):
            ok, _ = is_safe_public_url(bad)
            assert ok is False, f"SSRF target must be blocked: {bad}"

    def test_h2_same_year_358_day_date_contradiction_fails(self, tmp_path: Path) -> None:
        rec = {"name": "SS Winter Star", "date": "1912-01-05", "cls": "cargo", "lat": 51.0, "lon": -5.0}
        src = _src(
            "https://en.wikipedia.org/wiki/SS_Winter_Star",
            "SS Winter Star",
            "SS Winter Star was a cargo steamship that sank on 28 December 1912 in the North Atlantic.",
            facts={"date": "1912-12-28"},
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src])
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] == "CONTRADICTION"

    def test_h4_wikipedia_and_wikidata_count_as_single_wikimedia_family(self, tmp_path: Path) -> None:
        rec = {"name": "RMS Titanic", "date": "1912-04-15", "deaths": 1500, "cls": "ferry", "lat": 41.7258, "lon": -49.9469}
        wiki = _src(
            "https://en.wikipedia.org/wiki/Titanic",
            "Titanic",
            "RMS Titanic was a British ocean liner that sank on 15 April 1912.",
            stype="wikipedia",
            facts={"date": "1912-04-15"},
        )
        wd = _src(
            "https://www.wikidata.org/wiki/Q25173",
            "RMS Titanic",
            "RMS Titanic: British passenger liner that sank in 1912 | Coordinates: 41.7258, -49.9469",
            stype="wikidata",
            facts={"date": "1912-04-15", "lat": 41.7258, "lon": -49.9469},
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[wiki, wd])
        assert res["outcome"] == "PASS"
        assert res["evidence_status"] == "SINGLE_CREDIBLE"
        # Wikidata pipe-delimited debug text must NOT overwrite desc
        assert "| Coordinates:" not in str(res["after_values"].get("desc") or "")

    def test_m1_lost_anchors_does_not_mask_casualty_contradiction(self, tmp_path: Path) -> None:
        rec = {"name": "SS Anchor Test", "date": "1955-03-10", "deaths": 0, "cls": "ferry", "lat": 42.0, "lon": -70.0}
        src = _src(
            "https://en.wikipedia.org/wiki/SS_Anchor_Test",
            "SS Anchor Test",
            "SS Anchor Test lost 2 anchors in a storm on 10 March 1955 before capsizing and killing 1,400 people.",
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src])
        assert res["outcome"] == "FAIL"
        assert res["failure_diagnostics"]["failure_category"] == "CONTRADICTION"

    def test_d2_d3_antarctic_bay_and_10388km_offset_rejected(self, tmp_path: Path) -> None:
        rec = {"name": "MT Terra Nova", "date": "2024-07-25", "cls": "enviro", "lat": 14.53, "lon": 120.61}
        bay = _src(
            "https://en.wikipedia.org/wiki/Terra_Nova_Bay",
            "Terra Nova Bay",
            "Terra Nova Bay is a bay of the Ross Sea in Antarctica named after the ship Terra Nova.",
            facts={"instance_of": "Q39594", "lat": -74.83, "lon": 164.5},
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[bay])
        assert res["outcome"] == "FAIL"

    def test_d2_set_index_ship_disambiguation_and_song_rejected(self) -> None:
        from scripts.enrichment_v3.vessel_identity import assess_source_identity
        juneau = {"name": "USS Juneau", "date": "1942-11-13", "cls": "military"}
        set_idx = _src(
            "https://en.wikipedia.org/wiki/USS_Juneau",
            "USS Juneau",
            "Three ships of the United States Navy have been named USS Juneau, after the city of Juneau, Alaska.",
        )
        assert assess_source_identity(juneau, set_idx)["status"] == "MISMATCH"

        fitz = {"name": "SS Edmund Fitzgerald", "date": "1975-11-10", "cls": "cargo"}
        song = _src(
            "https://en.wikipedia.org/wiki/The_Wreck_of_the_Edmund_Fitzgerald",
            "The Wreck of the Edmund Fitzgerald",
            "The Wreck of the Edmund Fitzgerald is a 1976 hit song written by Gordon Lightfoot.",
            facts={"instance_of": "Q7366"},
        )
        assert assess_source_identity(fitz, song)["status"] == "MISMATCH"

    def test_d4_partial_confirmed_bodies_does_not_overwrite_missing_toll(self, tmp_path: Path) -> None:
        rec = {"name": "MV Sinar Bangun", "date": "2018-06-18", "deaths": "Unknown", "cls": "ferry", "lat": 2.79, "lon": 98.71}
        src = _src(
            "https://en.wikipedia.org/wiki/Sinking_of_MV_Sinar_Bangun",
            "Sinking of MV Sinar Bangun",
            "MV Sinar Bangun was a passenger ferry that sank in Lake Toba on 18 June 2018. 3 bodies were confirmed recovered while 164 passengers remain missing and presumed dead.",
            facts={"date": "2018-06-18", "deaths": 3},
        )
        res = _pipe(tmp_path).enrich_record(rec, injected_sources=[src])
        assert res["outcome"] == "PASS"
        assert res["after_values"]["deaths"] == "Unknown"

    def test_d5_abbreviation_safe_desc_and_incident_preservation(self) -> None:
        from scripts.enrichment_v3.research_agent import build_grounded_description
        rec = {"name": "SS Caribou", "desc": "SS Caribou was a ferry. Incident: Torpedoed, Gulf of St. Lawrence."}
        src = _src(
            "https://en.wikipedia.org/wiki/SS_Caribou",
            "SS Caribou",
            "SS Caribou was a Newfoundland passenger ferry built in 1925. During the Battle of the St. Lawrence on 14 October 1942 she was torpedoed and sunk by U-69.",
        )
        desc, _ = build_grounded_description(rec, [src])
        assert not desc.endswith("St.")
        assert "torpedoed" in desc.lower()

        # Pure build trivia must NOT erase an existing incident description
        rec2 = {"name": "SS Cyclops", "desc": "SS Cyclops was a cargo ship. Incident: Torpedoed, 1942."}
        trivia = _src(
            "https://en.wikipedia.org/wiki/SS_Cyclops",
            "SS Cyclops",
            "SS Cyclops was a British cargo steamship built in Glasgow in 1906. She was operated by Alfred Holt and Company.",
        )
        desc2, url2 = build_grounded_description(rec2, [trivia])
        assert desc2 == rec2["desc"] and url2 is None

    def test_d8_d9_precision_month_mismatch_and_wikimedia_non_consensus(self) -> None:
        from scripts.enrichment_v3.historical_verification import parse_historical_date, reconcile_dates
        # ISO YYYY-MM must parse as month precision
        assert parse_historical_date("1912-04")["precision"] == "month"
        # April 1912 vs 1912-08-20 is a month contradiction, NOT precision refinement!
        rec = reconcile_dates("1912-04", [(parse_historical_date("1912-08-20"), "https://en.wikipedia.org/wiki/Test")])
        assert rec["contradiction"] is True
        # Wikipedia + Wikidata share 'wikimedia' family and must NOT self-trigger CORROBORATED_CORRECTION
        rec2 = reconcile_dates(
            "2016-06-18",
            [
                (parse_historical_date("2018-06-18"), "https://en.wikipedia.org/wiki/Sinking_of_MV_Sinar_Bangun"),
                (parse_historical_date("2018-06-18"), "https://www.wikidata.org/wiki/Q55109076"),
            ],
        )
        assert rec2["status"] == "MATERIAL_CONTRADICTION"
        assert rec2["contradiction"] is True

    def test_d10_rollback_refuses_to_clobber_newer_migration(self, tmp_path: Path) -> None:
        from scripts.enrichment_v3.migration import apply_migration, plan_migration, rollback_migration
        from scripts.enrichment_v3.cache_and_limits import atomic_write_json
        fake_inc = tmp_path / "incidents.js"
        fake_inc.write_text('const INCIDENTS = [\n { name: "RMS Titanic", date: "1912", cls: "ferry", lat: 41.72, lon: -49.94 }\n];\n', encoding="utf-8")
        src = _src("https://en.wikipedia.org/wiki/Titanic", "Titanic", "RMS Titanic was an ocean liner that sank on 15 April 1912.", facts={"date": "1912-04-15"})
        enriched = _pipe(tmp_path).enrich_record({"name": "RMS Titanic", "date": "1912", "cls": "ferry", "lat": 41.72, "lon": -49.94, "catalogue_index": 0}, injected_sources=[src])
        p = tmp_path / "passed.json"
        atomic_write_json(p, [enriched])
        plan = plan_migration(p, incidents_path=fake_inc)
        bdir = tmp_path / "backups"
        apply_migration(plan, backup_dir=bdir, incidents_path=fake_inc)
        manifest_file = next(bdir.glob("rollback_manifest.*.json"))
        # Simulate a newer migration mutating incidents.js after this manifest
        fake_inc.write_text(fake_inc.read_text(encoding="utf-8") + "// newer batch\n", encoding="utf-8")
        with pytest.raises(RuntimeError, match="Refusing rollback"):
            rollback_migration(manifest_file)

    def test_canary_submarine_hull_strictness_and_wiki_heading_strip(self) -> None:
        from scripts.enrichment_v3.vessel_identity import assess_source_identity
        from scripts.enrichment_v3.research_agent import build_grounded_description

        u852 = {"name": "German submarine U-852", "date": "1944-05-03", "cls": "submarine"}
        u864 = _src(
            "https://en.wikipedia.org/wiki/German_submarine_U-864",
            "German submarine U-864",
            "German submarine U-864 was a Type IXD2 U-boat of Nazi Germany's Kriegsmarine in World War II, sunk in 1945.",
        )
        assert assess_source_identity(u852, u864)["status"] == "MISMATCH"

        okla = {"name": "USS Oklahoma", "date": "1947-05-17", "cls": "military"}
        okla_city = _src(
            "https://en.wikipedia.org/wiki/USS_Oklahoma_City_(CL-91)",
            "USS Oklahoma City (CL-91)",
            "USS Oklahoma City (CL-91) was a Cleveland-class light cruiser of the United States Navy.",
        )
        assert assess_source_identity(okla, okla_city)["status"] == "MISMATCH"

        kab = {"name": "MV Kabalega", "desc": "List of shipwrecks of Africa"}
        kab_src = _src(
            "https://en.wikipedia.org/wiki/MV_Kabalega",
            "MV Kabalega",
            "MV Kabalega was a Lake Victoria ferry operated by Uganda Railways. == 2005 collision == On 8 May 2005 she collided with MV Kaawa and sank.",
        )
        desc, _ = build_grounded_description(kab, [kab_src])
        assert "==" not in desc
        assert "sank" in desc.lower()

    def test_p1_year_not_parsed_as_deaths_and_vessel_warship_set_index_rejected(self) -> None:
        from scripts.enrichment_v3.historical_verification import extract_all_casualties_from_passage
        from scripts.enrichment_v3.vessel_identity import assess_source_identity

        assert 2013 not in extract_all_casualties_from_passage("The schooner Beatrice was lost in 2013 during a gale.")
        arashio = {"name": "Arashio", "date": "1943-03-03", "cls": "military"}
        set_idx = _src(
            "https://en.wikipedia.org/wiki/Japanese_destroyer_Arashio",
            "Arashio",
            "At least three warships of Japan have been named Arashio: Japanese destroyer Arashio (1937)...",
        )
        assert assess_source_identity(arashio, set_idx)["status"] == "MISMATCH"

    def test_four_systemic_extractor_fixes(self) -> None:
        from scripts.enrichment_v3.historical_verification import (
            extract_all_casualties_from_passage,
            extract_all_dates_from_passage,
            reconcile_dates,
        )
        from scripts.enrichment_v3.research_agent import _split_sentences_safe
        from scripts.enrichment_v3.vessel_identity import assess_source_identity

        # 1. Wounded, survivors, comparison ship, and month-day numbers excluded from deaths
        assert 366 not in extract_all_casualties_from_passage("193 crew were killed and 366 wounded in the attack.")
        assert 104 not in extract_all_casualties_from_passage("104 passengers survived while 10 died.")
        assert 423 not in extract_all_casualties_from_passage("It was Russia's deadliest maritime disaster since Admiral Nakhimov killed 423 people in 1986. 122 people died on Bulgaria.")
        assert 25 not in extract_all_casualties_from_passage("Lost on March 25, 1907 with 13 lives lost.")

        # 2. Strict loss-only date recovery excludes launch/discovery/hijacking dates & preserves ancient eras
        assert extract_all_dates_from_passage("The Mahdia shipwreck was discovered in June 1907.", strict_loss_only=True) == []
        assert extract_all_dates_from_passage("MS Achille Lauro was hijacked on 7 October 1985.", strict_loss_only=True) == []
        era_rec = reconcile_dates("Late 7th century BC", [({"year": 2007, "month": None, "day": None, "precision": "year", "iso": "2007"}, "https://en.wikipedia.org/wiki/Test")])
        assert era_rec["resolved_date"] == "Late 7th century BC"

        # 3. Single-letter middle initials never split mid-name
        sents = _split_sentences_safe("USS Hugh L. Scott was a transport ship sunk in 1942. She was torpedoed off Morocco.")
        assert sents[0].startswith("USS Hugh L. Scott was")

        # 4. Paintings, cities, cruise lines, and "have borne the name" set-index pages rejected
        medusa = {"name": "Medusa", "date": "1816", "cls": "military"}
        painting = _src("https://en.wikipedia.org/wiki/The_Raft_of_the_Medusa", "The Raft of the Medusa", "The Raft of the Medusa is an oil painting by Théodore Géricault depicting the 1816 wreck.", facts={"instance_of": "Q3305213"})
        assert assess_source_identity(medusa, painting)["status"] == "MISMATCH"
        amagiri = {"name": "Amagiri", "date": "1944-04-23", "cls": "military"}
        borne = _src("https://en.wikipedia.org/wiki/Japanese_destroyer_Amagiri", "Amagiri", "Two warships of Japan have borne the name Amagiri: Japanese destroyer Amagiri (1930)...")
        assert assess_source_identity(amagiri, borne)["status"] == "MISMATCH"
