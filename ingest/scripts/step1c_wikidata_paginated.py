#!/usr/bin/env python3
"""
Wreckship Step 1c — Wikidata paginated downloader.
Wikidata caps a single SPARQL result (~20k rows). This script slices the atlas
query by QID ranges (standard WDQS pagination trick) to pull far more records,
then merges + dedupes into one CSV.

Zero budget: WDQS is free; we stay polite with a small delay between slices.
"""

import csv
import json
import re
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
    "wikidata_id", "name", "description", "date", "lat", "lon",
    "casualties", "sea", "vessel_type", "wikipedia_url", "source_url",
    "ingested_at", "source",
]

# QID slice width: big enough to be few requests, small enough to dodge the cap.
SLICE_WIDTH = 250_000
SLICE_START = 1
SLICE_END = 3_000_000  # QIDs beyond ~3M are modern items, not historical wrecks
DELAY_BETWEEN_SLICES = 3  # be polite to WDQS


def load_query() -> str:
    return QUERY_PATH.read_text(encoding="utf-8")


def add_qid_slice(query: str, lo: int, hi: int) -> str:
    """Inject a QID-range filter inside the WHERE clause (before the closing brace)."""
    fid = f"?item wdt:P625 ?coord ."
    filt = (f'{fid}\n  '
            f'FILTER(xsd:integer(STRAFTER(STR(?item), "entity/Q")) >= {lo} && '
            f'xsd:integer(STRAFTER(STR(?item), "entity/Q")) < {hi})')
    assert fid in query, "anchor line not found in query"
    return query.replace(fid, filt, 1)


def run_query(query: str, max_retries: int = 4) -> list:
    for attempt in range(1, max_retries + 1):
        try:
            r = requests.post(ENDPOINT, data={"query": query, "format": "json"},
                              headers=HEADERS, timeout=300)
            if r.status_code == 429:
                wait = 30 * attempt
                print(f"   ⏳ 429 rate-limited, waiting {wait}s")
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r.json().get("results", {}).get("bindings", [])
        except requests.RequestException as e:
            wait = 20 * attempt
            print(f"   ⚠️ attempt {attempt}/{max_retries} failed: {e} — retry in {wait}s")
            time.sleep(wait)
    return []


BIND_FIELDS = [
    "item", "itemLabel", "itemDescription", "date", "lat", "lon",
    "casualties", "seaLabel", "vesselTypeLabel", "sitelink", "sourceUrl",
]


def binding_to_row(b: dict) -> dict:
    row = {}
    for f in BIND_FIELDS:
        v = b.get(f)
        row[f] = v["value"] if v else ""
    return row


def clean_row(raw: dict) -> dict:
    def num(value, cast=float):
        try:
            return cast(value) if value not in ("", None) else None
        except (TypeError, ValueError):
            return None

    lat, lon = num(raw.get("lat")), num(raw.get("lon"))
    if lat is not None and not (-90 <= lat <= 90):
        lat = None
    if lon is not None and not (-180 <= lon <= 180):
        lon = None
    return {
        "wikidata_id": (raw.get("item") or "").rsplit("/", 1)[-1],
        "name": (raw.get("itemLabel") or "").strip(),
        "description": (raw.get("itemDescription") or "").strip(),
        "date": (raw.get("date") or "")[:10],
        "lat": lat,
        "lon": lon,
        "casualties": raw.get("casualties") or "",
        "sea": (raw.get("seaLabel") or "").strip(),
        "vessel_type": (raw.get("vesselTypeLabel") or "").strip(),
        "wikipedia_url": raw.get("sitelink") or "",
        "source_url": raw.get("sourceUrl") or "",
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "source": "wikidata",
    }


def row_score(row: dict) -> int:
    return sum(1 for v in row.values() if v not in ("", None))


def main() -> None:
    print("=" * 60)
    print("🚢 WIKIDATA PAGINATED SHIPWRECK DOWNLOADER")
    print("=" * 60)
    base_query = load_query()

    best: dict[str, dict] = {}
    slice_stats = []
    t_start = time.time()

    lo = SLICE_START
    while lo < SLICE_END:
        hi = lo + SLICE_WIDTH
        q = add_qid_slice(base_query, lo, hi)
        print(f"\n   📥 QID slice Q{lo}–Q{hi} …")
        t0 = time.time()
        bindings = run_query(q)
        dt = time.time() - t0

        new_ids = 0
        for b in bindings:
            row = clean_row(binding_to_row(b))
            key = row["wikidata_id"]
            if not key:
                continue
            if row["lat"] is None and row["lon"] is None:
                continue  # no coords = useless for the globe
            prev = best.get(key)
            if prev is None or row_score(row) > row_score(prev):
                if prev is None:
                    new_ids += 1
                best[key] = row

        slice_stats.append({"lo": lo, "hi": hi, "rows": len(bindings),
                            "unique": len(best), "seconds": round(dt, 1)})
        print(f"      rows={len(bindings):,} total_unique={len(best):,} "
              f"({dt:.1f}s, +{new_ids:,} new)")
        if len(bindings) == 0:
            # empty slice: nothing in this QID range; keep going (ranges are sparse)
            pass
        lo = hi
        time.sleep(DELAY_BETWEEN_SLICES)

    unique = list(best.values())
    print(f"\n📊 MERGED: {len(unique):,} unique geolocated wrecks "
          f"in {time.time() - t_start:.0f}s total")

    out_csv = OUTPUT_DIR / "wikidata_shipwrecks_full.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(unique)

    with_coords = sum(1 for r in unique if r["lat"] is not None)
    with_dates = sum(1 for r in unique if r["date"])
    with_desc = sum(1 for r in unique if r["description"])
    with_wiki = sum(1 for r in unique if r["wikipedia_url"])
    metadata = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "wikidata-sparql-paginated",
        "slices": slice_stats,
        "slice_width": SLICE_WIDTH,
        "unique_records": len(unique),
        "with_coordinates": with_coords,
        "with_dates": with_dates,
        "with_description": with_desc,
        "with_wikipedia": with_wiki,
        "output_csv": str(out_csv),
        "total_seconds": round(time.time() - t_start, 1),
        "cost_usd": 0.0,
    }
    meta_path = PROCESSED_DIR / "wikidata_paginated_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(f"   With coords: {with_coords:,} | dates: {with_dates:,} | "
          f"desc: {with_desc:,} | wikipedia: {with_wiki:,}")
    print(f"   Output: {out_csv}")
    print(f"🎉 DONE: {len(unique):,} records ready for Step 2")


if __name__ == "__main__":
    main()
