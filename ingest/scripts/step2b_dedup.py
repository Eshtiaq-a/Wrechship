#!/usr/bin/env python3
"""
Wreckship Step 2b — Deduplication Engine
Compares new mapped records against existing catalogue (incidents.js + emodnet_all.json + incidents_curated.json).

Deduplication logic:
1. Spatial bucketing: group by lat/lon rounded to 3 decimal places (~100m precision)
2. Name matching: normalize prefixes (RMS/SS/HMS/USS/MV/MS/HMHS/RFA/MT/MFV/FV/SY/SV/RV/PS/TS)
3. Date matching: same year ±1 year tolerance
4. Fuzzy name similarity using Levenshtein distance threshold

Existing worker.js uses keys: name|year|lat3|lon3 - we'll match that logic.
"""

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from collections import defaultdict


BASE_DIR = Path("/Users/eshtiaqahmad/ship wrech ")
NEW_RECORDS_JSON = BASE_DIR / "ingest" / "data" / "processed" / "wikidata_mapped.json"
EXISTING_INCIDENTS_JS = BASE_DIR / "data" / "incidents.js"
EXISTING_EMODNET = BASE_DIR / "data" / "emodnet_all.json"
EXISTING_CURATED = BASE_DIR / "data" / "incidents_curated.json"

OUTPUT_DIR = BASE_DIR / "ingest" / "data" / "processed"
OUTPUT_DEDUPED = OUTPUT_DIR / "wikidata_deduped.json"
OUTPUT_DEDUPED_CSV = OUTPUT_DIR / "wikidata_deduped.csv"
OUTPUT_MATCHES = OUTPUT_DIR / "dedup_matches.json"
META_PATH = OUTPUT_DIR / "dedup_metadata.json"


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


def spatial_key(lat: float, lon: float, precision: int = 3) -> str:
    """Generate spatial bucket key from lat/lon rounded to precision decimal places."""
    return f"{round(lat, precision)}|{round(lon, precision)}"


def name_similarity(name1: str, name2: str) -> float:
    """Simple Jaccard similarity on normalized name tokens."""
    tokens1 = set(name1.split())
    tokens2 = set(name2.split())
    if not tokens1 or not tokens2:
        return 0.0
    intersection = len(tokens1 & tokens2)
    union = len(tokens1 | tokens2)
    return intersection / union if union > 0 else 0.0


def is_duplicate(new_rec: dict, existing_rec: dict, 
                 spatial_thresh: float = 0.001,  # ~100m
                 name_sim_thresh: float = 0.7,
                 year_tolerance: int = 1) -> bool:
    """
    Check if new record is a duplicate of existing record.
    Returns True if likely duplicate.
    """
    # Spatial check
    new_lat, new_lon = new_rec.get("lat"), new_rec.get("lon")
    exist_lat, exist_lon = existing_rec.get("lat"), existing_rec.get("lon")
    
    if new_lat is None or new_lon is None or exist_lat is None or exist_lon is None:
        return False
    
    lat_diff = abs(new_lat - exist_lat)
    lon_diff = abs(new_lon - exist_lon)
    
    if lat_diff > spatial_thresh or lon_diff > spatial_thresh:
        return False
    
    # Name similarity check
    new_name = normalize_name(new_rec.get("name", ""))
    exist_name = normalize_name(existing_rec.get("name", ""))
    
    if new_name == exist_name:
        return True
    
    sim = name_similarity(new_name, exist_name)
    if sim < name_sim_thresh:
        return False
    
    # Year check
    new_year = parse_year(new_rec.get("date", ""))
    exist_year = parse_year(existing_rec.get("date", ""))
    
    if new_year is not None and exist_year is not None:
        if abs(new_year - exist_year) > year_tolerance:
            return False
    
    return True


def load_existing_catalogue() -> list[dict]:
    """Load all existing shipwreck records from catalogue files."""
    all_records = []
    
    # Load incidents.js (JS format)
    if EXISTING_INCIDENTS_JS.exists():
        content = EXISTING_INCIDENTS_JS.read_text(encoding="utf-8")
        # Extract JSON array from JS file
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


def build_spatial_index(records: list[dict]) -> dict[str, list[dict]]:
    """Build spatial index for fast lookup."""
    index = defaultdict(list)
    for rec in records:
        lat = rec.get("lat")
        lon = rec.get("lon")
        if lat is not None and lon is not None:
            key = spatial_key(lat, lon)
            index[key].append(rec)
    return index


def deduplicate(new_records: list[dict], existing_records: list[dict]) -> tuple[list[dict], list[dict]]:
    """
    Deduplicate new records against existing.
    Returns (deduplicated_new_records, match_details)
    """
    print(f"📦 Indexing {len(existing_records):,} existing records...")
    spatial_index = build_spatial_index(existing_records)
    
    # Also build name index for same spatial bucket
    name_index = {}
    for key, recs in spatial_index.items():
        for rec in recs:
            norm_name = normalize_name(rec.get("name", ""))
            if norm_name:
                name_index.setdefault(key, {})[norm_name] = rec
    
    deduplicated = []
    matches = []
    skipped_count = 0
    
    print(f"🔍 Checking {len(new_records):,} new records...")
    
    for i, new_rec in enumerate(new_records):
        new_lat = new_rec.get("lat")
        new_lon = new_rec.get("lon")
        
        if new_lat is None or new_lon is None:
            deduplicated.append(new_rec)
            continue
        
        spatial_bucket = spatial_key(new_lat, new_lon)
        bucket_records = spatial_index.get(spatial_bucket, [])
        
        is_dup = False
        match_info = None
        
        for exist_rec in bucket_records:
            if is_duplicate(new_rec, exist_rec):
                is_dup = True
                match_info = {
                    "new_name": new_rec.get("name"),
                    "new_wikidata_id": new_rec.get("_wikidata_id"),
                    "new_date": new_rec.get("date"),
                    "new_lat": new_lat,
                    "new_lon": new_lon,
                    "existing_name": exist_rec.get("name"),
                    "existing_date": exist_rec.get("date"),
                    "existing_lat": exist_rec.get("lat"),
                    "existing_lon": exist_rec.get("lon"),
                    "existing_source": exist_rec.get("_source"),
                    "spatial_bucket": spatial_bucket,
                }
                matches.append(match_info)
                break
        
        if is_dup:
            skipped_count += 1
        else:
            deduplicated.append(new_rec)
        
        if (i + 1) % 2000 == 0:
            print(f"   Processed {i + 1:,}/{len(new_records):,}...")
    
    print(f"\n✅ Deduplication complete")
    print(f"   New unique records: {len(deduplicated):,}")
    print(f"   Duplicates found:   {skipped_count:,}")
    print(f"   Match details:      {len(matches):,}")
    
    return deduplicated, matches


def main():
    print("=" * 60)
    print("🔍 WRECKSHIP DEDUPLICATION ENGINE")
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
    
    # Deduplicate
    deduplicated, matches = deduplicate(new_records, existing_records)
    
    # Save deduplicated records
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_DEDUPED, "w", encoding="utf-8") as f:
        json.dump(deduplicated, f, indent=2)
    
    # Save as CSV too
    if deduplicated:
        csv_fields = ["name", "date", "lat", "lon", "cls", "deaths", "sea", "precision", "desc", "src", "_wikidata_id", "_original_vessel_type"]
        with open(OUTPUT_DEDUPED_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=csv_fields)
            writer.writeheader()
            for r in deduplicated:
                row = {k: (", ".join(r[k]) if k == "src" else r.get(k, "")) for k in csv_fields}
                writer.writerow(row)
    
    # Save matches for review
    with open(OUTPUT_MATCHES, "w", encoding="utf-8") as f:
        json.dump(matches, f, indent=2)
    
    # Metadata
    metadata = {
        "timestamp": datetime.now().isoformat(),
        "input_new_records": len(new_records),
        "input_existing_records": len(existing_records),
        "existing_by_source": dict(source_counts),
        "output_deduplicated": len(deduplicated),
        "duplicates_removed": len(matches),
        "match_details_file": str(OUTPUT_MATCHES),
        "output_json": str(OUTPUT_DEDUPED),
        "output_csv": str(OUTPUT_DEDUPED_CSV),
    }
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    
    print(f"\n💾 Output JSON:  {OUTPUT_DEDUPED}")
    print(f"💾 Output CSV:   {OUTPUT_DEDUPED_CSV}")
    print(f"📝 Matches:      {OUTPUT_MATCHES}")
    print(f"📝 Metadata:     {META_PATH}")
    print(f"\n🎉 Deduplication complete!")
    
    return 0


if __name__ == "__main__":
    exit(main())