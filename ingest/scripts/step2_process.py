#!/usr/bin/env python3
"""
Wreckship Step 2 Process — Unified pipeline script
Combines schema mapping and deduplication into a single executable pipeline.

Usage:
    python ingest/scripts/step2_process.py [--limit N] [--dry-run]
"""

import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Configuration
BASE_DIR = Path("/Users/eshtiaqahmad/ship wrech ")
INPUT_CSV = BASE_DIR / "ingest" / "data" / "raw" / "wikidata_shipwrecks.csv"
INPUT_JSON = BASE_DIR / "ingest" / "data" / "processed" / "wikidata_mapped.json"
OUTPUT_JSON = BASE_DIR / "ingest" / "data" / "processed" / "wikidata_mapped.json"
OUTPUT_CSV = BASE_DIR / "ingest" / "data" / "processed" / "wikidata_mapped.csv"
EXISTING_JS = BASE_DIR / "data" / "incidents.js"
EXISTING_CURATED = BASE_DIR / "data" / "incidents_curated.json"
EXISTING_EMODNET = BASE_DIR / "data" / "emodnet_all.json"


def load_existing_catalogue() -> list[dict]:
    """Load all existing shipwreck records from catalogue files."""
    all_records = []
    
    # Load incidents.js (JS format)
    if EXISTING_JS.exists():
        import subprocess
        result = subprocess.run(
            ["node", str(BASE_DIR / "scripts" / "incidents_io.mjs"), "load"],
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(result.stdout)
        for item in data:
            item["_source"] = "incidents.js"
        all_records.extend(data)
    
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


def normalize_name(name: str) -> str:
    """Normalize ship name for comparison: remove prefixes, lowercase, strip."""
    if not name:
        return ""
    name = name.strip()
    prefixes = [
        "RMS ", "SS ", "MV ", "MS ", "HMS ", "USS ", "HMHS ", "RFA ", "MT ",
        "MFV ", "FV ", "SY ", "SV ", "RV ", "PS ", "TS ", "CSS ",
    ]
    for p in prefixes:
        if name.upper().startswith(p.upper()):
            name = name[len(p):]
            break
    name = re.sub(r'\s*\([^)]*\)', '', name)
    name = name.replace('"', '').replace("'", "")
    return name.strip().lower()


def record_key(rec: dict) -> str:
    """Generate unique key for a record (name|date|lat3|lon3)."""
    name = normalize_name(str(rec.get("name", "")))
    date = str(rec.get("date", "")).strip().lower()
    try:
        lat = f"{float(rec['lat']):.3f}"
        lon = f"{float(rec['lon']):.3f}"
    except (KeyError, TypeError, ValueError):
        lat, lon = "", ""
    return f"{name}|{date}|{lat}|{lon}"


# Vessel type mappings for Wreckship
VESSEL_TYPE_MAP = {
    "shipwreck": "other",
    "cargo ship": "cargo_merchant",
    "freighter": "cargo_merchant",
    "bulk carrier": "cargo_merchant",
    "container ship": "cargo_merchant",
    "tanker": "cargo_merchant",
    "oil tanker": "environmental",
    "ferry": "passenger_ferry",
    "passenger ferry": "passenger_ferry",
    "submarine": "submarine",
    "submersible": "submersible",
    "military ship": "military",
    "naval ship": "military",
    "warship": "military",
    "destroyer": "military",
    "frigate": "military",
    "cruiser": "military",
    "battleship": "military",
    "aircraft carrier": "military",
    "corvette": "military",
    "gunboat": "military",
    "minesweeper": "military",
    "research vessel": "other",
    "fishing vessel": "cargo_merchant",
    "trawler": "cargo_merchant",
    "barge": "cargo_merchant",
    "tugboat": "other",
    "yacht": "other",
    "steampunk": "cargo_merchant",
    "passenger ship": "passenger_ferry",
    "liner": "passenger_ferry",
    "ocean liner": "passenger_ferry",
    "cruise ship": "passenger_ferry",
    "environmental disaster": "environmental",
    "oil spill": "environmental",
    "marine pollution": "environmental",
}

DESCRIPTION_KEYWORDS = {
    "submarine": ["submarine", "u-boat", "u boat", "submersible"],
    "passenger_ferry": ["ferry", "passenger", "liner", "cruise ship", "ro-ro passenger", "migrant", "refugee"],
    "military": ["navy", "naval", "warship", "destroyer", "frigate", "cruiser", "battleship",
                 "aircraft carrier", "corvette", "gunboat", "minesweeper", "torpedo boat",
                 "patrol boat", "submarine chaser", "coast guard", "armed merchant",
                 "troopship", "troop transport", "requisitioned"],
    "environmental": ["oil spill", "tanker spill", "environmental", "pollution", "spill"],
    "cargo_merchant": ["cargo", "bulk carrier", "container", "freighter", "tanker",
                         "ro-ro", "fishing", "trawler", "barge", "merchant"],
    "other": ["shipwreck", "wreck", "vessel"],
}


def infer_cls(vessel_type: str, description: str) -> str:
    """Infer Wreckship cls from vessel_type and description."""
    vessel_lower = (vessel_type or "").strip().lower()
    desc_lower = (description or "").strip().lower()
    
    if vessel_lower in VESSEL_TYPE_MAP:
        return VESSEL_TYPE_MAP[vessel_lower]
    
    for cls_type, keywords in DESCRIPTION_KEYWORDS.items():
        for kw in keywords:
            if kw in desc_lower:
                return cls_type
    
    return "other"


def parse_date(date_str: str) -> str:
    """Parse various date formats to YYYY-MM-DD or YYYY."""
    if not date_str:
        return ""
    date_str = date_str.strip()
    try:
        dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        pass
    if re.match(r'^\d{4}$', date_str):
        return date_str
    for fmt in ["%Y-%m-%d", "%d %B %Y", "%B %d, %Y", "%d/%m/%Y", "%m/%d/%Y"]:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    year_match = re.search(r'(\d{4})', date_str)
    if year_match:
        return year_match.group(1)
    return ""


def parse_casualties(casualties_str: str) -> int | str:
    """Parse casualties to int or 'Unknown'."""
    if not casualties_str:
        return "Unknown"
    casualties_str = casualties_str.strip()
    if casualties_str.lower() in ("unknown", "none", "0", ""):
        return "Unknown"
    try:
        return int(float(casualties_str))
    except (ValueError, TypeError):
        return "Unknown"


def map_row(row: dict) -> dict:
    """Map a single Wikidata row to Wreckship schema."""
    lat, lon = None, None
    try:
        lat = float(row.get("lat")) if row.get("lat") else None
        lon = float(row.get("lon")) if row.get("lon") else None
    except (ValueError, TypeError):
        pass
    
    if lat is None or lon is None:
        return None
    
    if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
        return None
    
    wikidata_id = row.get("wikidata_id", "")
    date = parse_date(row.get("date", ""))
    
    deaths = parse_casualties(row.get("casualties", ""))
    cls = infer_cls(row.get("vessel_type", ""), row.get("description", ""))
    
    precision = "exact" if date and len(date) == 10 else "approx"
    
    src = []
    if row.get("wikipedia_url"):
        src.append(row["wikipedia_url"])
    if row.get("source_url"):
        src.append(row["source_url"])
    if wikidata_id:
        src.append(f"https://www.wikidata.org/wiki/{wikidata_id}")
    
    sea = row.get("sea", "").strip() or "international waters"
    name = row.get("name", "").strip() or f"Unnamed vessel ({wikidata_id})"
    desc = row.get("description", "").strip()
    if len(desc) <= 10:
        desc = f"Shipwreck recorded in Wikidata ({wikidata_id})"
    
    return {
        "name": name,
        "date": date or "Unknown",
        "lat": lat,
        "lon": lon,
        "cls": cls,
        "deaths": deaths,
        "sea": sea,
        "precision": precision,
        "desc": desc[:600],
        "src": src[:8],
        "_wikidata_id": wikidata_id,
        "_original_vessel_type": row.get("vessel_type", ""),
    }


def run_pipeline(dry_run: bool = False, limit: int = None):
    """Run the complete step 2 process."""
    print("=" * 60)
    print("🔧 WRECKSHIP STEP 2 PROCESS: Schema Map + Dedup")
    print("=" * 60)
    
    # Load input
    if INPUT_JSON.exists():
        with open(INPUT_JSON, "r", encoding="utf-8") as f:
            raw_records = json.load(f)
    elif INPUT_CSV.exists():
        with open(INPUT_CSV, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            raw_records = list(reader)
    else:
        print(f"❌ No input found")
        return 1
    
    if limit:
        raw_records = raw_records[:limit]
    
    print(f"📥 Loaded {len(raw_records):,} raw records")
    
    # Map to Wreckship schema
    mapped = []
    for row in raw_records:
        m = map_row(row)
        if m:
            mapped.append(m)
    
    print(f"✅ Mapped {len(mapped):,} records")
    
    # Load existing catalogue
    existing = load_existing_catalogue()
    print(f"📚 Existing catalogue: {len(existing):,} records")
    
    # Build key index
    by_key = {record_key(r): r for r in existing}
    
    # Deduplicate
    deduped = []
    skipped = 0
    for rec in mapped:
        key = record_key(rec)
        if key in by_key:
            skipped += 1
            continue
        # Also check soft name match
        norm_name = normalize_name(rec["name"])
        for existing_rec in existing:
            if normalize_name(existing_rec.get("name", "")) == norm_name:
                skipped += 1
                break
        else:
            deduped.append(rec)
    
    print(f"   New unique: {len(deduped):,}")
    print(f"   Skipped (dup): {skipped:,}")
    
    # Statistics
    cls_counts = {}
    for r in deduped:
        cls_counts[r["cls"]] = cls_counts.get(r["cls"], 0) + 1
    print("\n📊 Class distribution (new):")
    for cls, count in sorted(cls_counts.items(), key=lambda x: -x[1])[:10]:
        print(f"   {cls}: {count:,}")
    
    if not dry_run:
        # Save output
        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(deduped, f, indent=2)
        
        if deduped:
            with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(deduped[0].keys()))
                writer.writeheader()
                writer.writerows(deduped)
        
        print(f"\n💾 Output: {OUTPUT_JSON}")
        print(f"💾 Output CSV: {OUTPUT_CSV}")
    
    print(f"\n🎉 Step 2 complete: {len(deduped):,} new unique records ready for integration!")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Wreckship Step 2 Process")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    parser.add_argument("--limit", type=int, help="Limit number of records to process")
    args = parser.parse_args()
    sys.exit(run_pipeline(dry_run=args.dry_run, limit=args.limit))