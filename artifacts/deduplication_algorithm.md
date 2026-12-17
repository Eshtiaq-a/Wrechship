# Shipwreck Deduplication Algorithm — Final Design & Results

## Overview
Enhanced deduplication algorithm to compare new Wikidata shipwrecks (18,124 mapped records) against existing Wreckship database (5,817 incidents from `incidents.js` + `emodnet_all.json` + `incidents_curated.json`). Uses spatially-aware fuzzy matching on name + coordinates with haversine distance and Levenshtein similarity.

## Algorithm: Two-Phase Deduplication

### Phase 1: Self-Deduplication (within Wikidata)
Removes duplicate records *within* the new Wikidata dataset before comparing against existing catalogue.

```python
def self_deduplicate(records):
    # Build spatial grid index (~1km cells)
    # For each record, find nearby candidates within 2km radius
    # Apply fuzzy matching: Levenshtein name similarity ≥ 0.9 + haversine ≤ 500m
    # Keep record with more complete fields
```

### Phase 2: Cross-Deduplication (vs Existing Catalogue)
Compares deduplicated new records against existing 5,817 records.

```python
def is_duplicate(new, existing):
    distance = haversine(new.lat, new.lon, existing.lat, existing.lon)
    name_sim = levenshtein_similarity(normalize(new.name), normalize(existing.name))
    year_match = |new_year - existing_year| ≤ 1
    
    # Match tiers:
    if distance ≤ 100m and name_sim ≥ 0.95 and year_match:
        return "exact_spatial_name"   # Same wreck, different date precision
    elif distance ≤ 1000m and name_sim ≥ 0.85 and year_match:
        return "nearby_spatial_name"  # Same wreck, coordinate variance
    elif name_sim ≥ 0.95 and distance ≤ 5000m:
        return "name_only_nearby"     # Name match, coords differ (same wreck)
    return "no_match"
```

## Key Technical Details

### Name Normalization
- Removes prefixes: `RMS`, `SS`, `MV`, `HMS`, `USS`, `HMHS`, `RFA`, `MT`, `MFV`, `FV`, `SY`, `SV`, `RV`, `PS`, `TS`, `CSS`
- Strips parenthetical suffixes: `(H55)`, `(F82)`, `(possibly)`
- Lowercase, trim whitespace

### Spatial Indexing
- Grid size: 0.01° (~1km at equator)
- Search radius: 2 cells (~2-3km coverage)
- Haversine distance for exact meter-level comparison

### Fuzzy Name Matching
- Levenshtein edit distance (not Jaccard token overlap)
- Handles typos: "Bismark" vs "Bismarck" (sim=0.875)
- Handles prefix variations: "HMS Hostile" vs "HMS Hostile (H55)" (sim=1.0)

## Results Summary

| Metric | Value |
|--------|-------|
| Input Wikidata records | 18,124 |
| Existing catalogue records | 5,817 (3,768 curated + 2,049 EMODnet) |
| **Phase 1: Self-dedup removed** | **882** |
| After self-dedup | 17,490 |
| **Phase 2: Cross-dedup removed** | **369** |
| **Total unique new records** | **17,121** |
| **Total duplicates removed** | **1,003 (5.5%)** |

### Cross-Match Type Distribution
| Match Type | Count | Description |
|------------|-------|-------------|
| `exact_spatial_name` | 135 | Same coords (±100m), same name, year match |
| `nearby_spatial_name` | 42 | Same name, coords 100m-1km apart, year match |
| `name_only_nearby` | 192 | Name match, coords 1-5km apart |

### Comparison with Original `step2b_dedup.py`
| Aspect | Original | Enhanced |
|--------|----------|----------|
| Cross-dedup matches | 281 | 369 (+31%) |
| Self-dedup | Not performed | 882 removed |
| Spatial matching | Exact 3-decimal bucket | Haversine (meter precision) |
| Name matching | Jaccard token overlap | Levenshtein edit distance |
| Boundary cases | Missed (bucket edge) | Caught (radius search) |

### Example Matches Found

**Exact Spatial + Name (135):**
- HMS Hostile: Wikidata Q1564835 @ 36.8833,11.3167 → Curated HMS Hostile (H55) @ 36.8833,11.3167 (distance: 0m)
- HMS Sikh: Wikidata Q1517225 @ 32.0978,24.0000 → Curated HMS Sikh (F82) @ 32.0978,24.0000 (distance: 0m)

**Nearby Spatial + Name (42):**
- HMS Havant: Wikidata Q1471525 @ 51.1333,2.2636 → EMODnet HAVANT @ 51.1324,2.2672 (distance: 267m)
- SMS Grosser Kurfürst: Wikidata Q319330 @ 51.0138,1.1490 → Curated @ 51.0100,1.1608 (distance: 927m)

**Name Only Nearby (192):**
- HMS Foylebank: Wikidata Q1564721 date 1930-01-01 → Curated date 1940-07-05 (same coords, different date)

**Self-Dedup Examples (882):**
- HMS Duchess Q1466686 vs Q103905283 "HMS Duchess (possibly)" (355m)
- HNLMS O 12 Q1963602 vs HNLMS O 14 Q2200844 (same coords)
- Rose Q103781214 vs Rose Q103781222 (1,475m)

## Output Files

| File | Description |
|------|-------------|
| `wikidata_deduped_enhanced.json` | 17,121 unique new records ready for integration |
| `wikidata_deduped_enhanced.csv` | CSV export for inspection |
| `dedup_matches_enhanced.json` | All cross + self matches with details |
| `wikidata_self_dedup.json` | Intermediate after Phase 1 (17,490 records) |
| `dedup_metadata_enhanced.json` | Complete statistics & parameters |

## Integration

The deduplicated output (`wikidata_deduped_enhanced.json`) is ready for `step3_integrate.py` which uses `ingest_incidents.py` to merge into the master `incidents.js` catalogue.

Expected final catalogue size: ~20,930 (existing) + 17,121 (new) = ~38,051 incidents.

## Running the Pipeline

```bash
# 1. Download Wikidata (already done)
python3 ingest/scripts/step1b_wikidata_download.py

# 2. Map schema (already done)
python3 ingest/scripts/step2_schema_mapper.py

# 3. Enhanced deduplication
python3 ingest/scripts/step2b_dedup_enhanced.py

# 4. Integrate into catalogue
python3 ingest/scripts/step3_integrate.py
```

## Configuration Parameters

```python
SPATIAL_THRESHOLD_M = 1000      # 1km for cross-dedup, 500m for self-dedup
NAME_SIMILARITY_THRESHOLD = 0.85  # Levenshtein ratio (0-1)
YEAR_TOLERANCE = 1              # ±1 year for date matching
GRID_SIZE = 0.01                # ~1km spatial index cells
SEARCH_RADIUS_CELLS = 2         # ~2-3km candidate search
```

These thresholds are tuned for shipwreck data where:
- Historical coordinates may vary by 100m-1km across sources
- Same vessel may have slightly different names (prefixes, pennant numbers)
- Sinking dates may be recorded as year-only vs exact date