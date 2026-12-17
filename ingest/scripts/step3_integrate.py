#!/usr/bin/env python3
"""
Wreckship Step 3 — Integrate deduplicated Wikidata records into incidents.js
Uses the existing ingest_incidents.py infrastructure to merge new records.
"""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


BASE_DIR = Path("/Users/eshtiaqahmad/ship wrech ")
DEDUPED_JSON = BASE_DIR / "ingest" / "data" / "processed" / "wikidata_deduped.json"
INGEST_SCRIPT = BASE_DIR / "scripts" / "ingest_incidents.py"


def load_deduped_records():
    """Load deduplicated Wikidata records."""
    if not DEDUPED_JSON.exists():
        print(f"❌ Deduplicated records not found: {DEDUPED_JSON}")
        return []
    
    with open(DEDUPED_JSON, "r", encoding="utf-8") as f:
        records = json.load(f)
    
    print(f"📥 Loaded {len(records):,} deduplicated records")
    return records


def convert_to_ingest_format(records):
    """Convert mapped records to format expected by ingest_incidents.py"""
    converted = []
    for r in records:
        # The mapped records already have the correct fields
        # Just ensure they match the expected format
        deaths = r.get("deaths", "Unknown")
        if deaths == "Unknown":
            deaths = "Unknown"
        elif isinstance(deaths, (int, float)):
            deaths = int(deaths) if deaths == int(deaths) else deaths
        
        converted.append({
            "name": r.get("name", "Unknown"),
            "date": r.get("date", "Unknown"),
            "lat": r.get("lat"),
            "lon": r.get("lon"),
            "cls": r.get("cls", "cargo"),
            "deaths": deaths,
            "sea": r.get("sea", "international waters"),
            "precision": r.get("precision", "approx"),
            "desc": r.get("desc", ""),
            "src": r.get("src", []),
        })
    return converted


def merge_into_catalogue(new_records, dry_run=False):
    """Use ingest_incidents.py to merge new records."""
    print(f"🔄 Merging {len(new_records):,} new records into incidents.js...")
    
    # Write new records to a temp JSON file
    temp_json = BASE_DIR / "data" / "incoming" / f"wikidata_import_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    temp_json.parent.mkdir(parents=True, exist_ok=True)
    
    with open(temp_json, "w", encoding="utf-8") as f:
        json.dump(new_records, f, indent=2)
    
    print(f"💾 Temporary file: {temp_json}")
    
    # Run ingest_incidents.py from-json
    cmd = [
        sys.executable, str(INGEST_SCRIPT), "from-json", str(temp_json)
    ]
    if dry_run:
        cmd.append("--dry-run")
    
    print(f"🚀 Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True)
    
    print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    
    if result.returncode != 0:
        print(f"❌ Merge failed with exit code {result.returncode}")
        return False
    
    print(f"✅ Merge successful!")
    return True


def verify_merge():
    """Verify the merge by loading and checking counts."""
    result = subprocess.run(
        ["node", str(BASE_DIR / "scripts" / "incidents_io.mjs"), "load"],
        cwd=str(BASE_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    
    if result.returncode == 0:
        records = json.loads(result.stdout)
        print(f"📊 Total records in catalogue after merge: {len(records):,}")
        
        # Count by class
        cls_counts = {}
        for r in records:
            cls = r.get("cls", "unknown")
            cls_counts[cls] = cls_counts.get(cls, 0) + 1
        
        print("   Class distribution:")
        for cls, count in sorted(cls_counts.items(), key=lambda x: -x[1]):
            print(f"      {cls}: {count:,}")
        
        return len(records)
    else:
        print(f"❌ Failed to verify merge: {result.stderr}")
        return 0


def main():
    print("=" * 60)
    print("🌐 WRECKSHIP GLOBE INTEGRATION")
    print("=" * 60)
    
    # Load deduplicated records
    records = load_deduped_records()
    if not records:
        print("❌ No records to integrate")
        return 1
    
    # Convert to ingest format
    new_records = convert_to_ingest_format(records)
    print(f"🔄 Converted {len(new_records):,} records for ingestion")
    
    # Show class distribution of new records
    cls_counts = {}
    for r in new_records:
        cls = r.get("cls", "unknown")
        cls_counts[cls] = cls_counts.get(cls, 0) + 1
    print("\n📊 New records class distribution:")
    for cls, count in sorted(cls_counts.items(), key=lambda x: -x[1]):
        print(f"   {cls}: {count:,}")
    
    # Merge into catalogue
    success = merge_into_catalogue(new_records, dry_run=False)
    if not success:
        return 1
    
    # Verify
    total = verify_merge()
    
    print(f"\n🎉 Integration complete! Catalogue now has {total:,} incidents.")
    return 0


if __name__ == "__main__":
    exit(main())