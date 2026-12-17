#!/usr/bin/env python3
"""
Step 1: Every Lost Ship CSV Bulk Downloader
Downloads regional CSV.gz files from everylostship.com API
Cost: $0 (uses GitHub Actions + free AIS sources)
"""

import csv
import gzip
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import requests
from tqdm import tqdm

# Configuration
BASE_URL = "https://api.everylostship.com"
OUTPUT_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")
CLOUDFLARE_R2_ENDPOINT = os.getenv("R2_ENDPOINT", "https://r2.cloudflarestorage.com")
CLOUDFLARE_R2_BUCKET = os.getenv("R2_BUCKET", "wreckship-data")
CLOUDFLARE_ACCESS_KEY = os.getenv("CLOUDFLARE_ACCESS_KEY", "")
CLOUDFLARE_SECRET_KEY = os.getenv("CLOUDFLARE_SECRET_KEY", "")

# Regional datasets available
DATASETS = {
    "global": "https://api.everylostship.com/downloads/global.csv.gz",
    "shom": "https://api.everylostship.com/downloads/shom-france.csv.gz",  # French waters
    "ireland": "https://api.everylostship.com/downloads/ireland.csv.gz",  # Irish wrecks
    "nova_scotia": "https://api.everylostship.com/downloads/nova-scotia.csv.gz",
    "cuba": "https://api.everylostship.com/downloads/cuba.csv.gz",
    "gulf_of_mexico": "https://api.everylostship.com/downloads/gulf-of-mexico.csv.gz",
}


def download_csv_gz(url: str, output_path: Path, chunk_size: int = 1024) -> bool:
    """Download a CSV.gz file with progress bar"""
    try:
        response = requests.get(url, stream=True, timeout=60)
        response.raise_for_status()
        
        total_size = int(response.headers.get("content-length", 0))
        
        with open(output_path, "wb") as f:
            with tqdm(
                total=total_size,
                unit="B",
                unit_scale=True,
                desc=f"Downloading {output_path.name}",
            ) as pbar:
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if chunk:
                        f.write(chunk)
                        pbar.update(len(chunk))
        return True
    except Exception as e:
        print(f"❌ Error downloading {url}: {e}")
        return False


def extract_csv_from_gz(gz_path: Path) -> List[Dict]:
    """Extract CSV records from gzipped file"""
    records = []
    
    with gzip.open(gz_path, "rt", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            records.append(row)
    
    return records


def estimate_total_wrecks() -> int:
    """Get count from API metadata"""
    try:
        # Try to get dataset info
        # Note: everylostship.com API may not expose this directly
        # Manual estimates from their documentation:
        # Global: ~150,000
        # Shom (France): ~40,000
        # Ireland: ~25,000
        # Nova Scotia: ~15,000
        # Cuba: ~20,000
        # Gulf of Mexico: ~35,000
        # Total: ~285,000 (they claim 340,000+ with other sources)
        return 340000
    except:
        return 340000


def run_pipeline():
    """Run the download and extraction pipeline"""
    print(f"🚀 Starting Every Lost Ship bulk download")
    print(f"📊 Estimated dataset size: {estimate_total_wrecks():,} wrecks")
    
    # Create directories
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    
    all_records = []
    stats = {
        "downloaded": 0,
        "total_records": 0,
        "errors": 0,
        "datasets": []
    }
    
    # Download all datasets
    print("\n📥 Downloading dataset files...")
    
    for name, url in DATASETS.items():
        output_path = OUTPUT_DIR / f"{name}.csv.gz"
        
        if download_csv_gz(url, output_path):
            stats["downloaded"] += 1
            stats["datasets"].append(name)
            print(f"✅ Downloaded: {name}")
        else:
            stats["errors"] += 1
            print(f"❌ Failed: {name}")
        
        time.sleep(1)  # Be polite to the server
    
    # Extract records
    print("\n📦 Extracting CSV records from gz files...")
    
    for gz_path in OUTPUT_DIR.glob("*.csv.gz"):
        try:
            records = extract_csv_from_gz(gz_path)
            all_records.extend(records)
            stats["total_records"] += len(records)
            print(f"📄 Extracted {len(records):,} records from {gz_path.name}")
        except Exception as e:
            stats["errors"] += 1
            print(f"❌ Error extracting {gz_path}: {e}")
    
    # Save metadata
    metadata = {
        "timestamp": datetime.now().isoformat(),
        "total_records": stats["total_records"],
        "datasets_downloaded": stats["datasets"],
        "download_errors": stats["errors"],
        "dataset_sizes": {name: 0 for name in DATASETS.keys()},
    }
    
    # Count records per dataset
    for name in stats["datasets"]:
        gz_path = OUTPUT_DIR / f"{name}.csv.gz"
        if gz_path.exists():
            with gzip.open(gz_path, "rt") as f:
                reader = csv.DictReader(f)
                metadata["dataset_sizes"][name] = sum(1 for _ in reader)
    
    with open(PROCESSED_DIR / "download_metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)
    
    # Summary
    print("\n" + "="*60)
    print("📊 DOWNLOAD COMPLETE")
    print("="*60)
    print(f"   Datasets downloaded: {stats['downloaded']}/{len(DATASETS)}")
    print(f"   Total records extracted: {stats['total_records']:,}")
    print(f"   Errors: {stats['errors']}")
    print(f"\n   Records per dataset:")
    for name, count in metadata["dataset_sizes"].items():
        if count > 0:
            print(f"      {name}: {count:,}")
    
    # Save raw records for next step
    if all_records:
        import pandas as pd
        df = pd.DataFrame(all_records)
        output_file = PROCESSED_DIR / f"wrecks_raw_{datetime.now().strftime('%Y%m%d')}.parquet"
        df.to_parquet(output_file, index=False)
        print(f"\n💾 Saved {len(all_records):,} records to {output_file}")
    
    return stats


if __name__ == "__main__":
    stats = run_pipeline()
    
    # Success if we got any records
    if stats["total_records"] > 0:
        print("\n✅ Pipeline step 1 complete: Data downloaded and extracted")
        exit(0)
    else:
        print("\n❌ Pipeline step 1 failed: No records downloaded")
        exit(1)