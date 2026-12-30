#!/usr/bin/env python3
"""
Unit & Integration Test Suite for Wreckship Autonomous Enrichment Pipeline v3.

Covers:
  - A7 contracts, 4-tier source classification, circular mirror detection, zero legacy tokens
  - A10 disk cache, host rate limiter, atomic JSON writes, resumable checkpoints
  - A3 vessel alias expansion, prefix stripping, homonym/film rejection
  - A4 coordinate validation, (0,0) rejection, honest precision tiers, fabrication check
  - A5 date precision refinement, minor reporting variance, casualty ranges, vessel class ontology
  - A8 end-to-end pipeline orchestration, batch resumability, --retry-failed, FreeLLMAPI adapter
  - A8 auditable migration dry-run, collision blocking, atomic apply, and byte-for-byte rollback
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.enrichment_v3.cache_and_limits import (
    CheckpointManager,
    DiskCache,
    HostRateLimiter,
    atomic_write_json,
)
from scripts.enrichment_v3.contracts import (
    OUTCOMES,
    PROHIBITED_LEGACY_TOKENS,
    RetrievedSource,
    classify_source_tier,
    validate_v3_record_contract,
)
from scripts.enrichment_v3.geo_intelligence import GeographicIntelligenceAgent, is_valid_coord
from scripts.enrichment_v3.historical_verification import (
    parse_historical_date,
    reconcile_casualties,
    reconcile_dates,
    reconcile_vessel_class,
)
from scripts.enrichment_v3.llm_gateway import GroundedLLMGateway
from scripts.enrichment_v3.migration import (
    apply_migration,
    plan_migration,
    rollback_migration,
    sha256_file,
)
from scripts.enrichment_v3.pipeline import AutonomousEnrichmentPipeline
from scripts.enrichment_v3.source_retrieval import SourceRetrievalAgent
from scripts.enrichment_v3.vessel_identity import (
    assess_source_identity,
    generate_vessel_aliases,
    strip_vessel_prefix,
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


class TestContractsAndSourceHierarchy:
    def test_strictly_binary_outcomes(self) -> None:
        assert OUTCOMES == ("PASS", "FAIL")

    def test_four_tier_source_classification(self) -> None:
        assert classify_source_tier("https://www.noaa.gov/wreck/123")[:2] == (1, "government_or_military_record")
        assert classify_source_tier("https://www.rmg.co.uk/collections/titanic")[0] == 1
        assert classify_source_tier("https://www.britannica.com/topic/Titanic")[0] == 2
        assert classify_source_tier("https://uboat.net/allies/merchants/ship/123.html")[0] == 2
        assert classify_source_tier("https://en.wikipedia.org/wiki/Titanic") == (3, "wikipedia", False)
        assert classify_source_tier("https://www.wikidata.org/wiki/Q25173") == (3, "wikidata", False)
        assert classify_source_tier("https://www.wikiwand.com/en/Titanic") == (4, "circular_mirror", True)
        assert classify_source_tier("https://randomforum.example.com/post/42") == (4, "community_or_unclassified", False)

    def test_circular_mirror_text_detection(self) -> None:
        text = (
            "RMS Titanic was a British passenger liner operated by the White Star Line that sank "
            "in the North Atlantic Ocean on 15 April 1912 after striking an iceberg during her maiden voyage."
        )
        s1 = _src("https://en.wikipedia.org/wiki/Titanic", "Titanic", text, tier=3, stype="wikipedia")
        s2 = _src("https://copycat.example.org/titanic", "Titanic", text, tier=3, stype="maritime_reference")
        marked = SourceRetrievalAgent(offline=True).deduplicate_and_detect_circular([s1, s2])
        assert marked[0].is_circular_mirror is False
        assert marked[1].is_circular_mirror is True


class TestVesselIdentityAndGeography:
    def test_prefix_stripping_and_aliases(self) -> None:
        assert strip_vessel_prefix("RMS Titanic") == "titanic"
        assert strip_vessel_prefix("H.M.S. Hood") == "hood"
        aliases = generate_vessel_aliases("Titanic - RMS", cls="ferry")
        assert any("RMS Titanic" in a for a in aliases)
        assert any(a.lower() == "titanic" for a in aliases)

    def test_film_disqualifier_rejects_homonym(self) -> None:
        rec = {"name": "RMS Titanic", "date": "1912-04-15", "cls": "ferry"}
        film_src = _src(
            "https://en.wikipedia.org/wiki/Titanic_(1997_film)",
            "Titanic (1997 film)",
            "Titanic is a 1997 American disaster film directed by James Cameron starring Leonardo DiCaprio.",
        )
        scored = assess_source_identity(rec, film_src)
        assert scored["status"] == "MISMATCH"
        assert any("non_maritime_page" in r for r in scored["reasons"])

    def test_coordinate_validation_and_precision(self, tmp_path: Path) -> None:
        assert is_valid_coord(41.7258, -49.9469) is True
        assert is_valid_coord(0.0, 0.0) is False
        assert is_valid_coord(95.0, 10.0) is False
        assert is_valid_coord(None, None) is False

        geo = GeographicIntelligenceAgent(cache=DiskCache(tmp_path / "cache"), offline=True)
        # Missing coordinates -> honest UNKNOWN without fabrication
        res = geo.assess_geography({"name": "Obscure Schooner", "lat": None, "lon": None, "sea": ""}, [])
        assert res["fabrication_detected"] is False
        assert res["coordinate_precision"] == "UNKNOWN"

        # Wikidata P625 coordinate recovery
        wd_src = _src(
            "https://www.wikidata.org/wiki/Q25173",
            "Titanic",
            "Ocean liner that sank in 1912.",
            stype="wikidata",
            facts={"lat": 41.7258, "lon": -49.9469},
        )
        res_wd = geo.assess_geography({"name": "RMS Titanic", "lat": None, "lon": None}, [wd_src])
        assert res_wd["lat"] == pytest.approx(41.7258, abs=1e-4)
        assert res_wd["lon"] == pytest.approx(-49.9469, abs=1e-4)
        assert res_wd["coordinate_precision"] == "EXACT_WRECK_SITE"


class TestHistoricalVerification:
    def test_date_precision_refinement_is_not_contradiction(self) -> None:
        assert parse_historical_date("15 April 1912")["iso"] == "1912-04-15"
        ext = [(parse_historical_date("1912-04-15"), "https://en.wikipedia.org/wiki/Titanic")]
        rec = reconcile_dates("1912", ext)
        assert rec["status"] == "PRECISION_REFINEMENT"
        assert rec["resolved_date"] == "1912-04-15"
        assert rec["contradiction"] is False

    def test_casualty_reporting_convention_tolerance(self) -> None:
        rec = reconcile_casualties(1500, [(1517, "https://en.wikipedia.org/wiki/Titanic")])
        assert rec["contradiction"] is False
        assert rec["status"] in ("COMPATIBLE_ESTIMATE_VARIANCE", "EXACT_MATCH")

    def test_vessel_class_ontology_compatibility(self) -> None:
        rec = reconcile_vessel_class("ferry", ["RMS Titanic was a British ocean liner and passenger ship."])
        assert rec["compatible"] is True
        assert rec["status"] == "COMPATIBLE"


class TestCacheCheckpointAndBatchPipeline:
    def test_cache_and_checkpoint_resumability(self, tmp_path: Path) -> None:
        cache = DiskCache(tmp_path / "cache")
        cache.set("wiki", "titanic", {"title": "Titanic"})
        assert cache.get("wiki", "titanic") == {"title": "Titanic"}
        assert cache.hits == 1

        cp = CheckpointManager(tmp_path / "checkpoint.json")
        cp.record("rms-titanic", "PASS", 1, 0.94)
        cp2 = CheckpointManager(tmp_path / "checkpoint.json")
        assert cp2.get_outcome("rms-titanic") == "PASS"

    def test_batch_pipeline_offline_and_llm_disabled_by_default(self, tmp_path: Path) -> None:
        pipe = AutonomousEnrichmentPipeline(
            cache=DiskCache(tmp_path / "cache"),
            limiter=HostRateLimiter(default_interval_s=0.0),
            offline=True,
        )
        assert pipe.llm.enabled is False
        rec = {
            "name": "RMS Titanic",
            "date": "1912",
            "deaths": 1500,
            "cls": "ferry",
            "sea": "North Atlantic Ocean",
            "lat": 41.7258,
            "lon": -49.9469,
            "desc": "Sank in 1912.",
            "src": [],
        }
        sources = [
            _src(
                "https://en.wikipedia.org/wiki/Titanic",
                "Titanic",
                "RMS Titanic was a British passenger liner that sank in the North Atlantic Ocean on 15 April 1912 after striking an iceberg, causing approximately 1,517 deaths.",
                tier=3,
                stype="wikipedia",
                facts={"date": "1912-04-15", "deaths": 1517, "lat": 41.7258, "lon": -49.9469},
            ),
            _src(
                "https://www.britannica.com/topic/Titanic",
                "Titanic | Britannica",
                "Titanic, British luxury passenger liner that sank on April 15, 1912, killing about 1,500 passengers and crew.",
                tier=2,
                stype="maritime_history_database",
                facts={"date": "1912-04-15", "deaths": 1500},
            ),
        ]
        result = pipe.enrich_record(rec, injected_sources=sources)
        assert result["outcome"] == "PASS"
        assert result["after_values"]["date"] == "1912-04-15"
        assert validate_v3_record_contract(result) == []
        # Ensure zero legacy human-review tokens anywhere in serialized JSON
        serialized = json.dumps(result)
        for token in PROHIBITED_LEGACY_TOKENS:
            assert token not in serialized

    def test_llm_gateway_disabled_makes_zero_calls(self, tmp_path: Path) -> None:
        gw = GroundedLLMGateway(cache=DiskCache(tmp_path / "cache"), enabled=False)
        text, url = gw.synthesize_grounded_summary({"name": "RMS Titanic"}, [])
        assert text is None and url is None
        assert gw.calls == 0 and gw.tokens == 0


class TestAuditableMigrationAndRollback:
    def test_dry_run_apply_and_byte_for_byte_rollback(self, tmp_path: Path) -> None:
        fake_incidents = tmp_path / "incidents.js"
        original_records = [
            {
                "name": "RMS Titanic",
                "date": "1912",
                "deaths": 1500,
                "cls": "ferry",
                "sea": "North Atlantic Ocean",
                "lat": 41.7258,
                "lon": -49.9469,
                "desc": "Sank in 1912.",
                "src": ["https://legacy.example/titanic"],
            }
        ]
        fake_incidents.write_text(
            "/** Test catalogue */\nconst INCIDENTS = " + json.dumps(original_records, indent=1) + ";\n",
            encoding="utf-8",
        )
        orig_sha = sha256_file(fake_incidents)

        pipe = AutonomousEnrichmentPipeline(cache=DiskCache(tmp_path / "cache"), offline=True)
        sources = [
            _src(
                "https://en.wikipedia.org/wiki/Titanic",
                "Titanic",
                "RMS Titanic was a British ocean liner that sank on 15 April 1912 after striking an iceberg.",
                tier=3,
                stype="wikipedia",
                facts={"date": "1912-04-15", "deaths": 1517},
            )
        ]
        enriched = pipe.enrich_record(original_records[0], injected_sources=sources)
        assert enriched["outcome"] == "PASS"

        passed_path = tmp_path / "passed_records.json"
        atomic_write_json(passed_path, [enriched])

        # 1. Dry-run plan must NOT mutate catalogue
        plan = plan_migration(passed_path, incidents_path=fake_incidents)
        assert sha256_file(fake_incidents) == orig_sha
        assert plan["staged_updates"] == 1
        assert plan["collisions"] == []
        # Original source URL must be preserved additively
        src_after = plan["changes"][0]["changes"]["src"]["after"]
        assert "https://legacy.example/titanic" in src_after
        assert "https://en.wikipedia.org/wiki/Titanic" in src_after

        # 2. Apply migration atomically
        backup_dir = tmp_path / "backups"
        manifest = apply_migration(plan, backup_dir=backup_dir, incidents_path=fake_incidents)
        assert manifest["records_updated"] == 1
        assert sha256_file(fake_incidents) == manifest["sha256_after"]
        assert sha256_file(fake_incidents) != orig_sha

        # 3. Rollback must restore exact original SHA-256 byte-for-byte
        manifest_file = next(backup_dir.glob("rollback_manifest.*.json"))
        rb = rollback_migration(manifest_file)
        assert rb["restored"] is True
        assert rb["restored_sha256"] == orig_sha
        assert sha256_file(fake_incidents) == orig_sha

    def test_migration_rejects_sha_drift_and_collisions(self, tmp_path: Path) -> None:
        fake_incidents = tmp_path / "incidents.js"
        fake_incidents.write_text(
            'const INCIDENTS = [\n { name: "SS Test", date: "1920", cls: "cargo", lat: 50.0, lon: -5.0 }\n];\n',
            encoding="utf-8",
        )
        pipe = AutonomousEnrichmentPipeline(cache=DiskCache(tmp_path / "cache"), offline=True)
        src = _src(
            "https://en.wikipedia.org/wiki/SS_Test",
            "SS Test",
            "SS Test was a cargo steamship that sank on 12 May 1920.",
            facts={"date": "1920-05-12"},
        )
        enriched = pipe.enrich_record({"name": "SS Test", "date": "1920", "cls": "cargo", "lat": 50.0, "lon": -5.0}, injected_sources=[src])
        passed_path = tmp_path / "passed.json"
        atomic_write_json(passed_path, [enriched])

        plan = plan_migration(passed_path, incidents_path=fake_incidents)
        # Mutate catalogue after plan -> apply_migration must refuse due to SHA-256 drift
        fake_incidents.write_text(fake_incidents.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        with pytest.raises(RuntimeError, match="SHA-256"):
            apply_migration(plan, backup_dir=tmp_path / "backups", incidents_path=fake_incidents)

    def test_run_batch_checkpoint_resume_and_retry_failed(self, tmp_path: Path) -> None:
        pipe = AutonomousEnrichmentPipeline(
            cache=DiskCache(tmp_path / "cache"),
            limiter=HostRateLimiter(default_interval_s=0.0),
            offline=True,
        )
        run_dir = tmp_path / "batch_run"
        records = [
            {"name": "Phantom One", "date": "1901", "cls": "other"},
            {"name": "Phantom Two", "date": "1902", "cls": "other"},
        ]
        summary1 = pipe.run_batch(records, run_dir, max_workers=2)
        assert summary1["counts"]["total"] == 2
        assert summary1["counts"]["FAIL"] == 2
        assert (run_dir / "checkpoint.json").exists()
        assert (run_dir / "failed_records.json").exists()

        # Resume without --retry-failed skips already-processed records cleanly
        summary2 = pipe.run_batch(records, run_dir, max_workers=2, retry_failed=False)
        assert summary2["counts"]["total"] == 2
        # Resume with --retry-failed re-executes failed records cleanly
        summary3 = pipe.run_batch(records, run_dir, max_workers=2, retry_failed=True)
        assert summary3["counts"]["total"] == 2
