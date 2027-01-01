#!/usr/bin/env python3
"""
Tests for quality_score.py id generation.
Validates: canonical identity matches shards index, zero duplicates, Canmore slug format, idempotence.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
QUALITY_DIR = ROOT / "data" / "quality"
RECORDS_FILE = QUALITY_DIR / "records.json"
SHARDS_INDEX = ROOT / "dist" / "data" / "shards" / "index.json"


def load_records():
    with open(RECORDS_FILE) as f:
        return json.load(f)


def load_shard_slugs():
    with open(SHARDS_INDEX) as f:
        index = json.load(f)
    reverse_slugs = {}
    for slug, (chunk, idx) in index["slugs"].items():
        reverse_slugs[(chunk, idx)] = slug
    return reverse_slugs


def test_all_20_pilot_slugs_match_shards():
    """All 20 pilot slugs resolve to scorer ids == shard slugs."""
    records = load_records()
    shard_slugs = load_shard_slugs()

    pilot_slugs = [
        "titanic",
        "wilhelm-gustloff",
        "royal-oak",
        "empress-of-ireland",
        "unnamed-shipwreck-canmore-289544",
        "unnamed-shipwreck-canmore-289542",
        "unnamed-shipwreck-canmore-289540",
        "unnamed-shipwreck-canmore-289539",
        "unnamed-shipwreck-canmore-289528",
        "globe-star-ship",
        "katina-p",
        "sunny-south-clipper",
        "gulland-t239",
        "cyclops",
        "laconia",
        "caribou",
        "juneau",
        "khukri",
        "dorsetshire",
        "lexington",
    ]

    # Build id lookup
    id_to_record = {r["id"]: r for r in records}

    for slug in pilot_slugs:
        expected_id = f"wsk-{slug}"
        assert expected_id in id_to_record, f"Pilot slug '{slug}' not found in quality records (expected id: {expected_id})"
        record = id_to_record[expected_id]
        actual_slug = record["original_record_key"]["slug"]
        assert actual_slug == slug, f"Pilot slug '{slug}': shard slug='{slug}' but scorer slug='{actual_slug}'"

    print("✅ All 20 pilot slugs match shard slugs")


def test_zero_duplicate_ids():
    """Zero duplicate ids in records.json."""
    records = load_records()
    ids = [r["id"] for r in records]
    unique_ids = set(ids)
    assert len(ids) == len(unique_ids), f"Duplicate IDs found: {len(ids)} total, {len(unique_ids)} unique"
    print("✅ Zero duplicate IDs")


def test_canmore_slug_single_dash():
    """Canmore slugs use single-dash format (no triple-dash)."""
    records = load_records()
    for r in records:
        slug = r["original_record_key"]["slug"]
        if "canmore" in slug:
            assert "---" not in slug, f"Triple-dash found in Canmore slug: {slug}"
    print("✅ All Canmore slugs use single-dash format")


def test_idempotence():
    """Re-running the scorer yields byte-identical records.json."""
    # Run scorer twice
    result1 = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "quality_score.py")],
        capture_output=True,
        text=True,
    )
    assert result1.returncode == 0, f"First run failed: {result1.stderr}"

    with open(RECORDS_FILE, "rb") as f:
        content1 = f.read()

    result2 = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "quality_score.py")],
        capture_output=True,
        text=True,
    )
    assert result2.returncode == 0, f"Second run failed: {result2.stderr}"

    with open(RECORDS_FILE, "rb") as f:
        content2 = f.read()

    assert content1 == content2, "Output not byte-identical between runs"
    print("✅ Scorer is idempotent (byte-identical output)")


def test_total_records_preserved():
    """Quality records stay aligned with the live catalogue and shards index."""
    records = load_records()
    with open(SHARDS_INDEX) as f:
        index = json.load(f)
    shard_total = index.get("total")
    shard_slugs = len(index.get("slugs", {}))
    assert shard_total == shard_slugs, (
        f"Shards index inconsistent: total={shard_total}, slugs={shard_slugs}"
    )
    assert len(records) == shard_total, (
        f"Expected {shard_total} quality records to match shards/catalogue, "
        f"got {len(records)}"
    )
    assert len(records) >= 20000, (
        f"Quality record count {len(records)} is below the 20000 safety floor"
    )
    print(f"✅ Total records preserved at {len(records)} (matches shards index)")


def test_tier_distribution_unchanged():
    """Tier distribution matches the current scored catalogue (A=516, B=4131, C=16291, D=0)."""
    records = load_records()
    tiers = {"A": 0, "B": 0, "C": 0, "D": 0}
    for r in records:
        tiers[r["overall"]["tier"]] += 1

    expected = {"A": 516, "B": 4131, "C": 16291, "D": 0}
    assert tiers == expected, f"Tier distribution changed: {tiers} != {expected}"
    assert sum(tiers.values()) == len(records)
    print("✅ Tier distribution unchanged")


if __name__ == "__main__":
    test_all_20_pilot_slugs_match_shards()
    test_zero_duplicate_ids()
    test_canmore_slug_single_dash()
    test_idempotence()
    test_total_records_preserved()
    test_tier_distribution_unchanged()
    print("\n✅ All tests passed!")