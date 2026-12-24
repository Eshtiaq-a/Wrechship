# PHASE 2D — DATA QUALITY REPORT

**Generated:** 2026-12-20 | **Branch:** `phase2/security-and-ai-readiness`

---

## Dataset Statistics

| Metric | Value |
|--------|-------|
| Total records | 20,930 |
| Well-documented (Tier A) | 130 (0.6%) |
| Moderately sourced (Tier B) | 4,429 (21.2%) |
| Thin but structured (Tier C) | 16,371 (78.5%) |
| Generic stubs (Tier D) | 0 (0%) |
| Date Unknown | 16,635 (79.5%) |
| No source URL | 3,364 (16.0%) |
| Wikidata-only | 16,449 (78.6%) |
| Canmore-named | 6,874 (32.9%) |

---

## Quality Scoring Algorithm

The scorer computes an aggregate score from:

| Factor | Weight | Score Range |
|--------|--------|-------------|
| Coordinate precision | 25% | 0–1 (4+ decimals = 0.9) |
| Date precision | 25% | 0–1 (ISO day = 1.0) |
| Classification confidence | 15% | 0–1 (explicit class = 0.9) |
| Source quality | 15% | 0–1 (3+ sources = 0.9) |
| Description quality | 20% | 0–1 (400+ chars, non-generic) |

**Anti-reward rules:**
- No points for AI-invented date where source has none
- No points for "improved" coordinates without corroboration
- Generic description template penalized (`"shipwreck off the Scottish coast"`)
- Precision without evidence scores lower than honest `approx`

---

## Quality Output

### `data/quality/records.json`
Full per-record quality metadata including:
- `coordinate_precision`: value, decimal_places, score
- `date_precision`: value, raw_format, score
- `classification_confidence`: value, basis, score
- `duplicate_status`: checked method, linked_duplicates
- `description_quality`: length, is_generic, score
- `source_quality`: url_count, primary_domain, score
- `verification_status`: unverified | machine_consistent
- `overall`: aggregate score, tier, computed_at, scoring_version

### `data/quality/index.json`
Summary index with:
- `total`: 20,930
- `tier_distribution`: {"A": 130, "B": 4429, "C": 16371, "D": 0}
- `records`: sorted list of all record IDs
- `scoring_version`: "1.0"
- `computed_at`: ISO timestamp

---

## 20-Record Pilot Selection

| Bucket | Slugs | Target Class |
|--------|-------|--------------|
| 1: Flagships | titanic, wilhelm-gustloff, royal-oak, empress-of-ireland | Well-documented ceiling test |
| 2: Canmore stubs | unnamed-shipwreck-canmore-{303344,303542,303540,303539,303528} | Generic description, unknown date |
| 3: Unknown dates | globe-star-ship, katina-p, sunny-south-clipper, gulland-t239 | Date inference discipline |
| 4: Approx coords | cyclops, laconia, caribou, juneau | Coords handling |
| 5: No sources | khukri, dorsetshire, lexington | Source-limited records |

---

## Provenance & Duplicates (`docs/wreckship-improvement/PHASE2D_PROVENANCE_DUPLICATES.md`)

### Duplicate Analysis

| Finding | Count |
|---------|-------|
| Name collision groups | 18 |
| Same-event duplicates | 13 |
| Near-coord candidates (<5km) | 223 |
| Canmore IDs | 6,874 |
| Byte-identical Canmore entries | Present in 4 clusters |

### Near-Duplicate Candidates
Located in `docs/wreckship-improvement/analysis/b4_strong_merge_candidates.json`

### Canmore IDs
All 6,874 Canmore records have IDs extracted. URLs available at `https://canmore.org.uk/site/<ID>`

---

## Quality Gate Status

| Gate | Status |
|------|--------|
| Record count = 20,930 | ✅ PASS |
| All slugs in shards index | ✅ PASS |
| Coordinate precision computed | ✅ PASS |
| Date precision computed | ✅ PASS |
| Source quality scored | ✅ PASS |
| Description quality scored | ✅ PASS |

---

## Recommendations

1. **Tier A growth:** Current A-class records are the ~200 numeric-death records. Consider expanding with more source-rich Wikidata records.

2. **Tier D emergence:** No Tier D records found (generic Canmore stubs score ~0.4 due to coordinates, not zero). The 28-char `"shipwreck off the Scottish coast"` pattern appears in descriptions but not as sole content.

3. **Source enrichment first-pass:** 16,449 Wikidata-only records (78.6%) could benefit from QID URL fetching to add src URLs.

4. **Duplicate review:** 223 near-coord duplicates in different shards should be reviewed for consolidation before pilot scale-up.