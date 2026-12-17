#!/usr/bin/env python3
"""
Wreckship Step 2a — Schema Mapper: Wikidata → Wreckship
Converts the raw Wikidata CSV into the Wreckship incident schema.

Wreckship schema (from incidents.js):
  name: string
  date: string (YYYY-MM-DD or YYYY)
  lat: number
  lon: number
  cls: string (military | passenger_ferry | submarine | submersible | cargo_merchant | environmental | other_maritime_incident)
  deaths: number | "Unknown"
  sea: string
  precision: string (exact | approx)
  desc: string
  src: string[]

Wikidata input schema:
  wikidata_id, name, description, date, lat, lon, casualties, sea, vessel_type, wikipedia_url, source_url
"""

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path("/Users/eshtiaqahmad/ship wrech ")
INPUT_CSV = BASE_DIR / "ingest" / "data" / "raw" / "wikidata_shipwrecks.csv"
OUTPUT_JSON = BASE_DIR / "ingest" / "data" / "processed" / "wikidata_mapped.json"
OUTPUT_CSV = BASE_DIR / "ingest" / "data" / "processed" / "wikidata_mapped.csv"
META_PATH = BASE_DIR / "ingest" / "data" / "processed" / "schema_map_metadata.json"


# Map Wikidata vessel_type (or inferred from description) to Wreckship cls
# Must match VALID_CLS in ingest_incidents.py
VESSEL_TYPE_MAP = {
    # Direct mappings from Wikidata vessel types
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
    "submarine chaser": "military",
    "torpedo boat": "military",
    "patrol boat": "military",
    "coast guard vessel": "military",
    "research vessel": "other",
    "fishing vessel": "cargo_merchant",
    "trawler": "cargo_merchant",
    "barge": "cargo_merchant",
    "tugboat": "other",
    "yacht": "other",
    "sailing ship": "cargo_merchant",
    "schooner": "cargo_merchant",
    "brig": "cargo_merchant",
    "barque": "cargo_merchant",
    "clipper": "cargo_merchant",
    "steamship": "cargo_merchant",
    "passenger ship": "passenger_ferry",
    "liner": "passenger_ferry",
    "ocean liner": "passenger_ferry",
    "cruise ship": "passenger_ferry",
    "environmental disaster": "environmental",
    "oil spill": "environmental",
    "marine pollution": "environmental",
}

# Keywords to infer vessel type from description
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


def normalize_name(name: str) -> str:
    """Normalize ship name for comparison: remove prefixes, lowercase, strip."""
    if not name:
        return ""
    name = name.strip()
    # Remove common ship prefixes
    prefixes = [
        "RMS ", "SS ", "MV ", "MS ", "HMS ", "USS ", "HMHS ", "RFA ", "MT ",
        "MFV ", "FV ", "SY ", "SV ", "RV ", "PS ", "TS ", "CSS ", "RMS-",
        "SS-", "MV-", "MS-", "HMS-", "USS-", "HMHS-", "RFA-", "MT-",
    ]
    for p in prefixes:
        if name.upper().startswith(p.upper()):
            name = name[len(p):]
            break
    # Remove quotes, parentheses content
    name = re.sub(r'\s*\([^)]*\)', '', name)
    name = name.replace('"', '').replace("'", "")
    return name.strip().lower()


def parse_date(date_str: str) -> str:
    """Parse various date formats to YYYY-MM-DD or YYYY."""
    if not date_str:
        return ""
    date_str = date_str.strip()
    # Try ISO format first
    try:
        dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        pass
    # Try year only
    if re.match(r'^\d{4}$', date_str):
        return date_str
    # Try various formats
    for fmt in ["%Y-%m-%d", "%d %B %Y", "%B %d, %Y", "%d/%m/%Y", "%m/%d/%Y"]:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    # Try to extract year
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


def infer_cls(vessel_type: str, description: str) -> str:
    """Infer Wreckship cls from vessel_type and description."""
    vessel_lower = (vessel_type or "").strip().lower()
    desc_lower = (description or "").strip().lower()
    
    # Direct mapping from vessel_type
    if vessel_lower in VESSEL_TYPE_MAP:
        return VESSEL_TYPE_MAP[vessel_lower]
    
    # Check description for keywords
    for cls_type, keywords in DESCRIPTION_KEYWORDS.items():
        for kw in keywords:
            if kw in desc_lower:
                return cls_type
    
    # Default
    return "other"


def parse_coordinates(lat_str: str, lon_str: str) -> tuple[float | None, float | None]:
    """Parse lat/lon to floats, validate ranges."""
    try:
        lat = float(lat_str) if lat_str and lat_str != "" else None
        lon = float(lon_str) if lon_str and lon_str != "" else None
    except (ValueError, TypeError):
        return None, None
    
    # Validate ranges
    if lat is not None and not (-90 <= lat <= 90):
        lat = None
    if lon is not None and not (-180 <= lon <= 180):
        lon = None
    
    return lat, lon


def build_src(wikipedia_url: str, source_url: str, wikidata_id: str) -> list[str]:
    """Build src array from available URLs."""
    src = []
    if wikipedia_url:
        src.append(wikipedia_url)
    if source_url:
        src.append(source_url)
    # Always include Wikidata entity URL
    if wikidata_id:
        src.append(f"https://www.wikidata.org/wiki/{wikidata_id}")
    return src


def map_row(row: dict[str, str]) -> dict[str, Any]:
    """Map a single Wikidata row to Wreckship schema."""
    wikidata_id = row.get("wikidata_id", "")
    lat, lon = parse_coordinates(row.get("lat"), row.get("lon"))
    if lat is None or lon is None:
        return None  # Skip rows without valid coordinates
    
    cls = infer_cls(row.get("vessel_type", ""), row.get("description", ""))
    deaths = parse_casualties(row.get("casualties", ""))
    date = parse_date(row.get("date", ""))
    
    # Determine precision
    precision = "exact" if date and len(date) == 10 else "approx"
    if not date:
        precision = "approx"
    
    return {
        "name": row.get("name", "").strip() or f"Unnamed vessel ({wikidata_id})",
        "date": date or "Unknown",
        "lat": lat,
        "lon": lon,
        "cls": cls,
        "deaths": deaths,
        "sea": row.get("sea", "").strip() or "international waters",
        "precision": precision,
        "desc": row.get("description", "").strip()[:600] or f"Shipwreck recorded in Wikidata ({wikidata_id})",
        "src": build_src(
            row.get("wikipedia_url", ""),
            row.get("source_url", ""),
            wikidata_id
        ),
        # Keep original fields for dedup/debugging
        "_wikidata_id": wikidata_id,
        "_original_vessel_type": row.get("vessel_type", ""),
    }


def main():
    print("=" * 60)
    print("🔧 WRECKSHIP SCHEMA MAPPER: Wikidata → Wreckship")
    print("=" * 60)
    
    if not INPUT_CSV.exists():
        print(f"❌ Input file not found: {INPUT_CSV}")
        return 1
    
    mapped_records = []
    skipped = 0
    
    with open(INPUT_CSV, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            mapped = map_row(row)
            if mapped:
                mapped_records.append(mapped)
            else:
                skipped += 1
    
    print(f"✅ Mapped {len(mapped_records):,} records")
    print(f"⏭️  Skipped {skipped:,} records (missing coordinates)")
    
    # Statistics
    cls_counts = {}
    for r in mapped_records:
        cls_counts[r["cls"]] = cls_counts.get(r["cls"], 0) + 1
    
    print("\n📊 Class distribution:")
    for cls_type, count in sorted(cls_counts.items(), key=lambda x: -x[1]):
        print(f"   {cls_type}: {count:,}")
    
    # Write JSON (main output for pipeline)
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(mapped_records, f, indent=2)
    
    # Also write CSV for inspection
    csv_fields = ["name", "date", "lat", "lon", "cls", "deaths", "sea", "precision", "desc", "src", "_wikidata_id", "_original_vessel_type"]
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        for r in mapped_records:
            row = {k: (", ".join(r[k]) if k == "src" else r[k]) for k in csv_fields}
            writer.writerow(row)
    
    # Metadata
    metadata = {
        "timestamp": datetime.now().isoformat(),
        "input_file": str(INPUT_CSV),
        "output_json": str(OUTPUT_JSON),
        "output_csv": str(OUTPUT_CSV),
        "mapped_records": len(mapped_records),
        "skipped_records": skipped,
        "class_distribution": cls_counts,
    }
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    
    print(f"\n💾 Output JSON: {OUTPUT_JSON}")
    print(f"💾 Output CSV:  {OUTPUT_CSV}")
    print(f"📝 Metadata:    {META_PATH}")
    print(f"\n🎉 Schema mapping complete!")
    
    return 0


if __name__ == "__main__":
    exit(main())