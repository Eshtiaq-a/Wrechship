#!/usr/bin/env python3
"""
Wreckship Step 2b — Enhanced Deduplication Engine
Compares new mapped records against existing catalogue using spatially-aware fuzzy matching.

Improvements over step2b_dedup.py:
- Haversine distance for true spatial proximity (not grid bucketing)
- Levenshtein distance for fuzzy name matching (handles typos)
- Combined weighted scoring (name + spatial + temporal)
- Self-deduplication within new records
- Comprehensive statistics output
"""

import csv
import json
import math
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path("/Users/eshtiaqahmad/ship wrech ")
NEW_RECORDS_JSON = BASE_DIR / "ingest" / "data" / "processed" / "wikidata_mapped.json"
EXISTING_INCIDENTS_JS = BASE_DIR / "data" / "incidents.js"
EXISTING_EMODNET = BASE_DIR / "data" / "emodnet_all.json"
EXISTING_CURATED = BASE_DIR / "data" / "incidents_curated.json"

OUTPUT_DIR = BASE_DIR / "ingest" / "data" / "processed"
OUTPUT_DEDUPED = OUTPUT_DIR / "wikidata_deduped_enhanced.json"
OUTPUT_DEDUPED_CSV = OUTPUT_DIR / "wikidata_deduped_enhanced.csv"
OUTPUT_MATCHES = OUTPUT_DIR / "dedup_matches_enhanced.json"
OUTPUT_SELF_DEDUP = OUTPUT_DIR / "wikidata_self_dedup.json"
META_PATH = OUTPUT_DIR / "dedup_metadata_enhanced.json"

# Ship name prefixes to normalize
PREFIXES = [
    "RMS ", "SS ", "MV ", "MS ", "HMS ", "USS ", "HMHS ", "RFA ", "MT ",
    "MFV ", "FV ", "SY ", "SV ", "RV ", "PS ", "TS ", "CSS ",
    "RMS-", "SS-", "MV-", "MS-", "HMS-", "USS-", "HMHS-", "RFA-", "MT-",
]

PREFIX_PATTERN = re.compile(r'^(?:' + '|'.join(re.escape(p) for p in PREFIXES) + r')', re.IGNORECASE)


def normalize_name(name: str) -> str:
    """Normalize ship name for comparison: remove prefixes, lowercase, strip."""
    if not name:
        return ""
    name = name.strip()
    # Remove common ship prefixes
    name = PREFIX_PATTERN.sub('', name)
    # Remove quotes, parentheses content
    name = re.sub(r'\s*\([^)]*\)', '', name)
    name = name.replace('"', '').replace("'", "")
    return name.strip().lower()


def parse_year(date_str: str) -> int | None:
    """Extract year from date string."""
    if not date_str or date_str == "Unknown":
        return None
    match = re.search(r'(\d{4})', date_str)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            return None
    return None


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance in meters between two coordinates."""
    R = 6371000  # Earth radius in meters
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    Δφ = math.radians(lat2 - lat1)
    Δλ = math.radians(lon2 - lon1)
    a = math.sin(Δφ/2)**2 + math.cos(φ1) * math.cos(φ2) * math.sin(Δλ/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c


def levenshtein_distance(s1: str, s2: str) -> int:
    """Calculate Levenshtein edit distance between strings."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    
    previous_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]


def name_similarity(name1: str, name2: str) -> float:
    """Return similarity ratio 0-1 based on Levenshtein distance."""
    if not name1 or not name2:
        return 0.0
    n1 = normalize_name(name1)
    n2 = normalize_name(name2)
    if n1 == n2:
        return 1.0
    dist = levenshtein_distance(n1, n2)
    max_len = max(len(n1), len(n2))
    return 1.0 - dist / max_len if max_len > 0 else 1.0


def is_duplicate(new_rec: dict, existing_rec: dict,
                 spatial_thresh_m: float = 1000.0,    # 1km spatial threshold
                 name_sim_thresh: float = 0.85,       # Levenshtein similarity threshold
                 year_tolerance: int = 1) -> tuple[bool, str, dict]:
    """
    Check if new record is a duplicate of existing record.
    Returns (is_dup, match_type, details).
    """
    new_lat, new_lon = new_rec.get("lat"), new_rec.get("lon")
    exist_lat, exist_lon = existing_rec.get("lat"), existing_rec.get("lon")

    if new_lat is None or new_lon is None or exist_lat is None or exist_lon is None:
        return False, "no_coords", {}

    # Spatial check using haversine
    distance_m = haversine(new_lat, new_lon, exist_lat, exist_lon)

    # Name similarity
    new_name = normalize_name(new_rec.get("name", ""))
    exist_name = normalize_name(existing_rec.get("name", ""))

    name_sim = 1.0 if new_name == exist_name else name_similarity(new_name, exist_name)

    # Year check
    new_year = parse_year(new_rec.get("date", ""))
    exist_year = parse_year(existing_rec.get("date", ""))

    year_match = True
    if new_year is not None and exist_year is not None:
        year_match = abs(new_year - exist_year) <= year_tolerance

    details = {
        "distance_m": round(distance_m),
        "name_similarity": round(name_sim, 3),
        "new_year": new_year,
        "existing_year": exist_year,
        "year_match": year_match,
    }

    # Decision logic
    if distance_m <= spatial_thresh_m and name_sim >= name_sim_thresh and year_match:
        if distance_m <= 100 and name_sim >= 0.95:
            return True, "exact_spatial_name", details
        return True, "nearby_spatial_name", details

    if name_sim >= 0.95 and distance_m <= 5000:
        return True, "name_only_nearby", details

    return False, "no_match", details


def load_existing_catalogue() -> list[dict]:
    """Load all existing shipwreck records from catalogue files."""
    all_records = []

    # Load incidents.js (JS format)
    if EXISTING_INCIDENTS_JS.exists():
        content = EXISTING_INCIDENTS_JS.read_text(encoding="utf-8")
        match = re.search(r'const INCIDENTS\s*=\s*(\[.*?\]);', content, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                for item in data:
                    item["_source"] = "incidents.js"
                all_records.extend(data)
            except json.JSONDecodeError:
                pass

    # Load incidents_curated.json
    if EXISTING_CURATED.exists():
        with open(EXISTING_CURATED, "r", encoding="utf-8") as f:
            data = json.load(f)
            for item in data:
                item["_source"] = "incidents_curated.json"
            all_records.extend(data)

    # Load emodnet_all.json
    if EXISTING_EMODNET.exists():
        with open(EXISTING_EMODNET, "r", encoding="utf-8") as f:
            data = json.load(f)
            for item in data:
                item["_source"] = "emodnet_all.json"
            all_records.extend(data)

    return all_records


def build_spatial_index(records: list[dict], grid_size: float = 0.01) -> dict[tuple, list[dict]]:
    """Build spatial grid index for fast nearby lookup (~1km grid cells)."""
    index = defaultdict(list)
    for rec in records:
        lat = rec.get("lat")
        lon = rec.get("lon")
        if lat is not None and lon is not None:
            grid_key = (int(lat / grid_size), int(lon / grid_size))
            index[grid_key].append(rec)
    return index


def get_nearby_candidates(rec: dict, index: dict, grid_size: float = 0.01, radius_cells: int = 2) -> list[dict]:
    """Get spatially nearby candidates from index (covers ~2-3km radius)."""
    lat = rec.get("lat")
    lon = rec.get("lon")
    if lat is None or lon is None:
        return []

    lat_cell = int(lat / grid_size)
    lon_cell = int(lon / grid_size)

    nearby = []
    for di in range(-radius_cells, radius_cells + 1):
        for dj in range(-radius_cells, radius_cells + 1):
            nearby.extend(index.get((lat_cell + di, lon_cell + dj), []))
    return nearby


def deduplicate_against_existing(new_records: list[dict], existing_records: list[dict]) -> tuple[list[dict], list[dict]]:
    """
    Deduplicate new records against existing catalogue.
    Returns (deduplicated_new_records, match_details).
    """
    print(f"📦 Indexing {len(existing_records):,} existing records...")
    spatial_index = build_spatial_index(existing_records)

    deduplicated = []
    matches = []
    stats = defaultdict(int)

    print(f"🔍 Checking {len(new_records):,} new records against existing catalogue...")

    for i, new_rec in enumerate(new_records):
        new_lat = new_rec.get("lat")
        new_lon = new_rec.get("lon")

        if new_lat is None or new_lon is None:
            deduplicated.append(new_rec)
            stats["no_coords"] += 1
            continue

        # Get spatially nearby candidates
        candidates = get_nearby_candidates(new_rec, spatial_index)

        is_dup = False
        best_match = None
        best_type = ""
        best_details = {}

        for exist_rec in candidates:
            dup, match_type, details = is_duplicate(new_rec, exist_rec)
            if dup:
                is_dup = True
                best_match = exist_rec
                best_type = match_type
                best_details = details
                stats[match_type] += 1
                break

        if is_dup:
            matches.append({
                "new_name": new_rec.get("name"),
                "new_wikidata_id": new_rec.get("_wikidata_id"),
                "new_date": new_rec.get("date"),
                "new_lat": new_lat,
                "new_lon": new_lon,
                "existing_name": best_match.get("name"),
                "existing_date": best_match.get("date"),
                "existing_lat": best_match.get("lat"),
                "existing_lon": best_match.get("lon"),
                "existing_source": best_match.get("_source"),
                "match_type": best_type,
                "details": best_details,
            })
        else:
            deduplicated.append(new_rec)
            stats["unique"] += 1

        if (i + 1) % 2000 == 0:
            print(f"   Processed {i + 1:,}/{len(new_records):,}...")

    print(f"\n✅ Dedup against existing complete:")
    for k, v in stats.items():
        print(f"   {k}: {v:,}")

    return deduplicated, matches


def self_deduplicate(records: list[dict]) -> tuple[list[dict], list[dict]]:
    """
    Remove duplicates within the new records themselves.
    Returns (deduplicated_records, self_match_details).
    """
    print(f"\n🔍 Self-deduplicating {len(records):,} new records...")

    # Build spatial index
    spatial_index = build_spatial_index(records)
    processed = set()
    deduplicated = []
    self_matches = []
    stats = defaultdict(int)

    for i, rec in enumerate(records):
        key = rec.get("_wikidata_id") or f"{rec.get('lat')},{rec.get('lon')},{rec.get('name')}"
        if key in processed:
            continue

        # Find nearby candidates
        candidates = get_nearby_candidates(rec, spatial_index)

        best_match = None
        best_type = ""
        best_details = {}

        for other in candidates:
            if other is rec:
                continue
            other_key = other.get("_wikidata_id") or f"{other.get('lat')},{other.get('lon')},{other.get('name')}"
            if other_key in processed:
                continue

            dup, match_type, details = is_duplicate(rec, other, spatial_thresh_m=500, name_sim_thresh=0.9, year_tolerance=0)
            if dup:
                best_match = other
                best_type = match_type
                best_details = details
                break

        if best_match:
            # Keep the one with more complete data (more fields filled)
            rec_score = sum(1 for v in rec.values() if v not in (None, "", "Unknown"))
            match_score = sum(1 for v in best_match.values() if v not in (None, "", "Unknown"))

            if match_score > rec_score:
                # Keep the match instead
                processed.add(key)
                deduplicated.append(best_match)
                processed.add(best_match.get("_wikidata_id") or f"{best_match.get('lat')},{best_match.get('lon')},{best_match.get('name')}")
            else:
                processed.add(best_match.get("_wikidata_id") or f"{best_match.get('lat')},{best_match.get('lon')},{best_match.get('name')}")
                deduplicated.append(rec)

            self_matches.append({
                "kept_name": rec.get("name"),
                "kept_wikidata_id": rec.get("_wikidata_id"),
                "removed_name": best_match.get("name"),
                "removed_wikidata_id": best_match.get("_wikidata_id"),
                "match_type": best_type,
                "details": best_details,
            })
            stats["self_dup"] += 1
        else:
            processed.add(key)
            deduplicated.append(rec)
            stats["self_unique"] += 1

        if (i + 1) % 2000 == 0:
            print(f"   Processed {i + 1:,}/{len(records):,}...")

    print(f"\n✅ Self-dedup complete:")
    for k, v in stats.items():
        print(f"   {k}: {v:,}")

    return deduplicated, self_matches


def main():
    print("=" * 60)
    print("🔍 WRECKSHIP ENHANCED DEDUPLICATION ENGINE")
    print("=" * 60)

    # Load new records
    if not NEW_RECORDS_JSON.exists():
        print(f"❌ New records not found: {NEW_RECORDS_JSON}")
        return 1

    with open(NEW_RECORDS_JSON, "r", encoding="utf-8") as f:
        new_records = json.load(f)

    print(f"📥 Loaded {len(new_records):,} new records from Wikidata")

    # Load existing catalogue
    existing_records = load_existing_catalogue()
    print(f"📚 Loaded {len(existing_records):,} existing records from catalogue")

    # Count by source
    source_counts = defaultdict(int)
    for rec in existing_records:
        source_counts[rec.get("_source", "unknown")] += 1
    for src, count in source_counts.items():
        print(f"   {src}: {count:,}")

    # First: self-dedup within new records
    print("\n" + "=" * 60)
    print("PHASE 1: SELF-DEDUPLICATION OF NEW RECORDS")
    print("=" * 60)
    new_records_deduped, self_matches = self_deduplicate(new_records)
    print(f"   Self-deduped: {len(new_records):,} → {len(new_records_deduped):,} ({len(new_records) - len(new_records_deduped):,} removed)")

    # Second: dedup against existing
    print("\n" + "=" * 60)
    print("PHASE 2: DEDUPLICATION AGAINST EXISTING CATALOGUE")
    print("=" * 60)
    final_deduplicated, cross_matches = deduplicate_against_existing(new_records_deduped, existing_records)
    print(f"   Cross-deduped: {len(new_records_deduped):,} → {len(final_deduplicated):,} ({len(new_records_deduped) - len(final_deduplicated):,} removed)")

    # Save deduplicated records
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_DEDUPED, "w", encoding="utf-8") as f:
        json.dump(final_deduplicated, f, indent=2)

    # Save as CSV too
    if final_deduplicated:
        csv_fields = ["name", "date", "lat", "lon", "cls", "deaths", "sea", "precision", "desc", "src", "_wikidata_id", "_original_vessel_type"]
        with open(OUTPUT_DEDUPED_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=csv_fields)
            writer.writeheader()
            for r in final_deduplicated:
                row = {k: (", ".join(r[k]) if k == "src" else r.get(k, "")) for k in csv_fields}
                writer.writerow(row)

    # Save matches for review
    all_matches = {
        "cross_matches": cross_matches,
        "self_matches": self_matches,
    }
    with open(OUTPUT_MATCHES, "w", encoding="utf-8") as f:
        json.dump(all_matches, f, indent=2)

    # Save self-deduped intermediate
    with open(OUTPUT_SELF_DEDUP, "w", encoding="utf-8") as f:
        json.dump(new_records_deduped, f, indent=2)

    # Metadata
    total_removed = len(new_records) - len(final_deduplicated)
    metadata = {
        "timestamp": datetime.now().isoformat(),
        "input_new_records": len(new_records),
        "after_self_dedup": len(new_records_deduped),
        "self_dedup_removed": len(self_matches),
        "after_cross_dedup": len(final_deduplicated),
        "cross_dedup_removed": len(cross_matches),
        "total_removed": total_removed,
        "total_unique_new": len(final_deduplicated),
        "input_existing_records": len(existing_records),
        "existing_by_source": dict(source_counts),
        "match_type_distribution": {
            "cross_exact_spatial_name": len([m for m in cross_matches if m["match_type"] == "exact_spatial_name"]),
            "cross_nearby_spatial_name": len([m for m in cross_matches if m["match_type"] == "nearby_spatial_name"]),
            "cross_name_only_nearby": len([m for m in cross_matches if m["match_type"] == "name_only_nearby"]),
        },
        "match_details_file": str(OUTPUT_MATCHES),
        "output_json": str(OUTPUT_DEDUPED),
        "output_csv": str(OUTPUT_DEDUPED_CSV),
        "self_dedup_file": str(OUTPUT_SELF_DEDUP),
        "spatial_threshold_m": 1000,
        "name_similarity_threshold": 0.85,
        "year_tolerance": 1,
    }
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(f"\n💾 Output JSON:        {OUTPUT_DEDUPED}")
    print(f"💾 Output CSV:         {OUTPUT_DEDUPED_CSV}")
    print(f"📝 Matches (cross+self): {OUTPUT_MATCHES}")
    print(f"📝 Self-dedup output:  {OUTPUT_SELF_DEDUP}")
    print(f"📝 Metadata:           {META_PATH}")
    print(f"\n🎉 Enhanced deduplication complete!")
    print(f"   Total unique new records: {len(final_deduplicated):,}")
    print(f"   Total removed (duplicates): {total_removed:,}")

    return 0


if __name__ == "__main__":
    exit(main())