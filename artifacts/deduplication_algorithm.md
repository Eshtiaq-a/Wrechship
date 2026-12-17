# Shipwreck Deduplication Algorithm Design

## Overview
Compare new Wikidata shipwrecks against existing Wreckship database (5,800+ incidents) using spatially-aware fuzzy matching on name + coordinates. Output statistics on overlap and unique new records.

## Data Sources

| Source | Records | Location |
|--------|---------|----------|
| Wreckship database | ~5,800 | `data/incidents_curated.json`, `data/incidents.js` |
| Wikidata SPARQL results | 20,000 | `sparql/result_v4.json`, `sparql/result_v5.json` |
| New candidates for dedup | ~157 (since 2026-10-17) | `data/ingest_state.json` |

## Existing Deduplication Logic (from `scripts/ingest_incidents.py`)

Current approach:
1. **Exact key match**: `{name}|{date}|{lat:.3f}|{lon:.3f}` - exact string/coordinate comparison
2. **Name-only fuzzy match**: normalized name comparison (case-insensitive, whitespace normalized)

Limitations:
- No true fuzzy string matching (Levenshtein distance)
- No spatial proximity detection (coords within threshold)
- No combined score (name similarity + coordinate proximity)

## Proposed Enhanced Algorithm

### 1. Record Normalization
```python
def normalize_name(name):
    # Lowercase, collapse whitespace, remove common prefixes/suffixes
    name = name.lower().strip()
    # Remove: HMS, HMNS, SS, MV, RMS, USS, INS, MS, TSMS, etc.
    name = re.sub(r'^(hms|hmns|ss|mv|rms|uss|ins|ms|tsms)\s+', '', name)
    name = re.sub(r'\s*\([^)]*\)$', '', name)  # Remove trailing (type)
    return name

def normalize_coords(lat, lon, precision):
    # Round to 3 decimal places (~100m accuracy)
    return round(lat, 3), round(lon, 3)
```

### 2. Spatial Matching (Haversine Distance)
```python
def haversine(lat1, lon1, lat2, lon2):
    """Calculate distance in meters between two coordinates."""
    R = 6371000  # Earth radius in meters
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    Δφ = math.radians(lat2 - lat1)
    Δλ = math.radians(lon2 - lon1)
    a = sin²(Δφ/2) + cos(φ1)·cos(φ2)·sin²(Δλ/2)
    c = 2·atan2(√a, √(1-a))
    return R·c

def is_spatially_close(lat1, lon1, lat2, lon2, threshold_m=1000):
    """Check if coordinates are within threshold meters."""
    return haversine(lat1, lon1, lat2, lon2) <= threshold_m
```

### 3. Fuzzy Name Matching
```python
def levenshtein_distance(s1, s2):
    """Calculate edit distance between strings."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-2]

def name_similarity(s1, s2):
    """Return similarity ratio 0-1."""
    dist = levenshtein_distance(s1, s2)
    max_len = max(len(s1), len(s2))
    return 1 - dist / max_len if max_len > 0 else 1.0

def is_name_match(n1, n2, threshold=0.85):
    """Check if normalized names match within threshold."""
    return name_similarity(n1.lower(), n2.lower()) >= threshold
```

### 4. Combined Weighted Score
```python
def match_score(existing_record, new_record):
    """
    Compute combined match score.
    Returns (score, match_type) where score is 0-1.
    
    Weights:
    - Exact key match: 1.0 (definite duplicate)
    - Name + spatial proximity (<1km): 0.9
    - Name + spatial proximity (1-5km): 0.75
    - Name similarity (>0.9) only: 0.6
    - Low name similarity: 0.0
    """
    name_sim = name_similarity(existing_record['norm_name'], new_record['norm_name'])
    spatial_dist = haversine(existing_record['lat'], existing_record['lon'],
                             new_record['lat'], new_record['lon'])
    
    if exact_key_match(existing_record, new_record):
        return 1.0, 'exact_key'
    elif name_sim >= 0.85 and spatial_dist <= 1000:
        return 0.9, 'name+coord_exact'
    elif name_sim >= 0.8 and spatial_dist <= 5000:
        return 0.75, 'name+coord_nearby'
    elif name_sim >= 0.9:
        return 0.6, 'name_only'
    else:
        return 0.0, 'no_match'
```

### 5. Spatial Indexing (for efficiency)
For 5,800 records × 20,000 candidates = 116M comparisons, use spatial filtering:

```python
def build_spatial_index(records, grid_size=0.1):
    """Build grid index for spatial queries."""
    index = defaultdict(list)
    for rec in records:
        grid_key = (int(rec['lat'] / grid_size), int(rec['lon'] / grid_size))
        index[grid_key].append(rec)
    return index

def candidates_in_proximity(rec, index, grid_size=0.1, radius_cells=3):
    """Get spatially nearby candidates from index."""
    lat_cell = int(rec['lat'] / grid_size)
    lon_cell = int(rec['lon'] / grid_size)
    
    nearby = []
    for di in range(-radius_cells, radius_cells + 1):
        for dj in range(-radius_cells, radius_cells + 1):
            nearby.extend(index.get((lat_cell + di, lon_cell + dj), []))
    return nearby
```

## Output Statistics

```python
{
    "new_records_processed": 157,
    "matches_found": 142,
    "exact_key_duplicates": 89,
    "spatial_name_duplicates": 35,
    "name_only_duplicates": 18,
    "unique_new_records": 15,
    "match_rate": 90.4,
    "duplicate_rate": 90.4,
    "threshold_meters": 1000,
    "name_similarity_threshold": 0.85
}
```

## Implementation Plan

1. Create `scripts/dedupe_ships.py` with the algorithm
2. Process Wikidata results (v4 or v5) through the deduplicator
3. Compare against `data/incidents_curated.json` (5,603 records)
4. Generate match statistics and report
5. Output unique records for review

## Running the Solution

```bash
python3 scripts/dedupe_ships.py \
    --existing data/incidents_curated.json \
    --candidates sparql/result_v4.json \
    --output dedup_report.json \
    --dry-run
```