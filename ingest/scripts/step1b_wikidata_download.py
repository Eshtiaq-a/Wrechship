#!/usr/bin/env python3
"""
Wreckship Step 1b — Wikidata SPARQL Shipwreck Downloader (Zero Budget)
Downloads all shipwreck records from Wikidata using the shipwreck_atlas.rq query.
Output: ingest/data/raw/wikidata_shipwrecks.csv + metadata JSON.

Cost: $0 (Wikidata SPARQL is a free public endpoint, rate-limit friendly).
"""

import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_DIR = Path("/Users/eshtiaqahmad/ship wrech ")
QUERY_PATH = BASE_DIR / "sparql" / "shipwreck_atlas.rq"
OUTPUT_DIR = BASE_DIR / "ingest" / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "ingest" / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

ENDPOINT = "https://query.wikidata.org/sparql"
HEADERS = {
    "User-Agent": "Wreckship-Data-Ingest/1.0 (https://wreckship.me; research ingestion)",
    "Accept": "application/sparql-results+json",
}

FIELDS = [
    "item", "itemLabel", "itemDescription", "date", "lat", "lon",
    "casualties", "seaLabel", "vesselTypeLabel", "sitelink", "sourceUrl",
]


def load_query() -> str:
    return QUERY_PATH.read_text(encoding="utf-8")


def run_query(query: str, max_retries: int = 4) -> dict:
    """Run one SPARQL query with retry/backoff. Wikidata asks for <=60s runs."""
    for attempt in range(1, max_retries + 1):
        try:
            r = requests.post(ENDPOINT, data={"query": query, "format": "json"},
                              headers=HEADERS, timeout=180)
            if r.status_code == 429:
                wait = 30 * attempt
                print(f"   ⏳ 429 rate-limited, waiting {wait}s (attempt {attempt}/{max_retries})")
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            wait = 20 * attempt
            print(f"   ⚠️ Attempt {attempt}/{max_retries} failed: {e} — retry in {wait}s")
            time.sleep(wait)
    raise RuntimeError("SPARQL query failed after all retries")


def rows_to_dicts(data: dict) -> list:
    rows = []
    for binding in data.get("results", {}).get("bindings", []):
        row = {}
        for f in FIELDS:
            b = binding.get(f)
            row[f] = b["value"] if b else ""
        rows.append(row)
    return rows


def clean_row(row: dict) -> dict:
    """Normalize the raw SPARQL row into the Wreckship ingestion schema."""
    def num(value, cast=float):
        try:
            return cast(value) if value not in ("", None) else None
        except (TypeError, ValueError):
            return None

    date = (row.get("date") or "")[:10]  # ISO yyyy-mm-dd
    casualties = row.get("casualties") or ""
    return {
        "wikidata_id": (row.get("item") or "").rsplit("/", 1)[-1],
        "name": (row.get("itemLabel") or "").strip(),
        "description": (row.get("itemDescription") or "").strip(),
        "date": date,
        "lat": num(row.get("lat")),
        "lon": num(row.get("lon")),
        "casualties": casualties,
        "sea": (row.get("seaLabel") or "").strip(),
        "vessel_type": (row.get("vesselTypeLabel") or "").strip(),
        "wikipedia_url": row.get("sitelink") or "",
        "source_url": row.get("sourceUrl") or "",
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "source": "wikidata",
    }


def main() -> None:
    print("=" * 60)
    print("🚢 WIKIDATA SHIPWRECK DOWNLOADER (zero budget)")
    print("=" * 60)
    print(f"📅 Started: {datetime.now().isoformat()}")

    query = load_query()
    print(f"   Query: {QUERY_PATH.name} ({len(query):,} chars)")

    print("   Running SPARQL query against query.wikidata.org …")
    t0 = time.time()
    data = run_query(query)
    elapsed = time.time() - t0

    raw_rows = rows_to_dicts(data)
    print(f"   ✅ Got {len(raw_rows):,} rows in {elapsed:.1f}s")

    cleaned = [clean_row(r) for r in raw_rows]
    # Deduplicate on wikidata_id, keep the row with the most filled fields
    best = {}
    for row in cleaned:
        key = row["wikidata_id"]
        score = sum(1 for v in row.values() if v not in ("", None))
        prev = best.get(key)
        if prev is None or score > prev[0]:
            best[key] = (score, row)
    unique = [row for _, row in best.values()]
    print(f"   🔧 Cleaned: {len(unique):,} unique wrecks "
          f"({len(cleaned) - len(unique):,} duplicates removed)")

    # Write CSV
    out_csv = OUTPUT_DIR / "wikidata_shipwrecks.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(cleaned[0].keys()))
        writer.writeheader()
        writer.writerows(unique)

    # Metadata
    with_coords = sum(1 for r in unique if r["lat"] is not None)
    with_dates = sum(1 for r in unique if r["date"])
    with_desc = sum(1 for r in unique if r["description"])
    with_wiki = sum(1 for r in unique if r["wikipedia_url"])
    metadata = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "wikidata-sparql",
        "query": "sparql/shipwreck_atlas.rq (v10)",
        "raw_rows": len(raw_rows),
        "unique_records": len(unique),
        "with_coordinates": with_coords,
        "with_dates": with_dates,
        "with_description": with_desc,
        "with_wikipedia": with_wiki,
        "output_csv": str(out_csv),
        "query_seconds": round(elapsed, 1),
        "cost_usd": 0.0,
    }
    meta_path = PROCESSED_DIR / "wikidata_download_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print()
    print("📊 SUMMARY")
    print(f"   Unique wrecks:    {len(unique):,}")
    print(f"   With coordinates: {with_coords:,} ({with_coords / max(len(unique), 1):.1%})")
    print(f"   With dates:       {with_dates:,}")
    print(f"   With description: {with_desc:,}")
    print(f"   With Wikipedia:   {with_wiki:,}")
    print(f"   Output: {out_csv}")
    print(f"   Metadata: {meta_path}")

    ok = len(unique) >= 10000
    print(f"\n{'🎉 SUCCESS' if ok else '⚠️ PARTIAL'}: {len(unique):,} records "
          f"({'ready for Step 2' if ok else 'below 10k target'})")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
