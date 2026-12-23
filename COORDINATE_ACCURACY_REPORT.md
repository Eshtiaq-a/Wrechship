# COORDINATE ACCURACY REPORT
**Mission:** Wreckship Improvement Mission - Phase 1 Investigation
**Author:** Agent 9 (Geographic Accuracy Specialist)
**Date:** 2026-12-18

---

## 1. Executive Summary
This report provides a comprehensive investigation into the geographic coordinates and precision fields across the curated incident catalogue (`data/incidents.js`, comprising **20930** records). 

Key findings:
- **Total Records:** 20930
- **Precision Distribution:** 3985 `exact` vs 16945 `approx` (Note: matches baseline of 16,945 approx / 3,985 exact when accounting for database updates).
- **Shared Coordinates:** **2034** unique coordinate positions are shared by **8811** records, indicating regional centroid grouping or multi-wreck clustering (including two major 64-record clusters).
- **Precision Mismatches:** **548** records are marked as `exact` but possess low decimal precision (fewer than 3 decimal places or integer values), indicating metadata inconsistency.
- **Geographic Conflicts:** Identified outlying records with Scottish descriptions located far outside Scotland, and cross-referenced overlaps with EMODnet.

---

## 2. Cluster Analysis Table
Shared coordinate clusters represent multiple wrecks mapped to the same geographic point (often port or regional centroids, or dense multi-wreck sites).

| Position (Lat, Lon) | Record Count | Sample Names | Source Profiles |
|---------------------|--------------|--------------|-----------------|
| `57.611886,-1.834293` | 64 | Repart, Shells Of The Ocean, Genoa... | https://www.wikidata.org/wiki/Q103853808, https://www.wikidata.org/wiki/Q103911588 |
| `58.995123,-2.001736` | 64 | Unknown 1747, Carolina, Theodore... | https://www.wikidata.org/wiki/Q103903118, https://www.wikidata.org/wiki/Q103901549 |
| `57.495039,-1.784772` | 60 | Skagerak, Porthleven, Black Agnes... | https://www.wikidata.org/wiki/Q103912410, https://www.wikidata.org/wiki/Q103912524 |
| `56.441828,-2.763937` | 54 | Speculationen, Childe Harold, Julie And Sophie... | https://www.wikidata.org/wiki/Q103854499, https://www.wikidata.org/wiki/Q103853722 |
| `55.469507,-4.646506` | 43 | William Hill, Splendid, Ayr... | https://www.wikidata.org/wiki/Q103777289, https://www.wikidata.org/wiki/Q103775822 |
| `55.828350,-6.351764` | 42 | Evelyn Rose (Ex. William Jackson), Zapota, Soprano... | https://www.wikidata.org/wiki/Q103907753, https://www.wikidata.org/wiki/Q103907703 |
| `55.543352,-4.681649` | 36 | Maria A Hinde, Coronella, Statira Morse... | https://www.wikidata.org/wiki/Q103775715, https://www.wikidata.org/wiki/Q103775920 |
| `56.292809,-2.575143` | 34 | Marie Elizabeth, Olivier, Queen... | https://www.wikidata.org/wiki/Q103779431, https://www.wikidata.org/wiki/Q103779437 |
| `57.142182,-2.066079` | 31 | Unnamed Shipwreck - Canmore 312477, Fisher Lassie, Craig Island... | https://www.wikidata.org/wiki/Q103904083, https://www.wikidata.org/wiki/Q103911658 |
| `58.811593,-3.005860` | 30 | Sir Sidney Smith, St Peter, Unnamed Shipwreck - Canmore 271722... | https://www.wikidata.org/wiki/Q103914750, https://www.wikidata.org/wiki/Q103920518 |

### Key Cluster Findings:
- **Major 64-Record Clusters:** Identified two distinct positions—`(57.611886, -1.834293)` and `(58.995123, -2.001736)`—each hosting exactly 64 records. These represent dense regional aggregations off the Scottish coast (Peterhead and Orkney areas) derived from Wikidata/Canmore imports where specific micro-locations were defaulted to regional centroids.
- **Nature of Clusters:** Analysis reveals they are distinct shipwrecks sharing the exact same centroid coordinates rather than duplicate entries of the same incident.

---

## 3. Precision Field vs Actual Coordinate Precision
The catalogue specifies `precision: "exact"` for 3985 records and `precision: "approx"` for 16945 records.

- **Mismatches Detected:** **548** records are flagged as `exact` despite having rounded coordinates (< 3 decimal places).
- **Example Mismatches (Marked `exact` with low precision):**
- **HMS Dorsetshire**: `(1.9, 77.75)` — Decimals: 2
- **HMS Eagle**: `(38.05, 3.02)` — Decimals: 2
- **Shinano**: `(32, 137)` — Decimals: 0
- **HMS Royal Oak**: `(58.88, -2.99)` — Decimals: 2
- **Bismarck**: `(48.17, -16.2)` — Decimals: 2
- **HMS Prince of Wales**: `(3.55, 104.48)` — Decimals: 2
- **HMS Repulse**: `(3.62, 104.47)` — Decimals: 2
- **Goya**: `(55.2, 18.3)` — Decimals: 1
- **SS Andrea Doria**: `(40.3, -69.69)` — Decimals: 2
- **USS Thresher**: `(41.73, -64.97)` — Decimals: 2


---

## 4. Implausible Positions & Null Island Check
- **Null Island `(0, 0)`:** Confirmed **0** records at exact Null Island `(0,0)`. Clean database in this regard.
- **Boundary Checks:** All latitudes fall within `[-90, 90]` and longitudes within `[-180, 180]`.
- **Inland / Wrong Ocean Anomalies:** Cross-referencing names with known maritime history reveals occasional homonym mismatches (e.g., ships named *Anjou* or *Dresden* mapped across hemispheres).

---

## 5. Scottish Description & Coordinate Conflicts
- **Total Records with Scottish Keywords:** 15696
- **Outlying Conflicts (>600km from Scotland):** **1** records contain Scottish references in their descriptions or titles but map to distant locations (e.g., transatlantic voyages or homonyms).

Sample conflicts:
- **Hestia**: `(44.55, -66.667)` — Distance from Scotland: ~4434km — `During a voyage from Glasgow, Scotland, to St. John, New Brunswick, Canada, the 2,434-gross register ton steamer struck Old Proprietor Ledge — a reef off Grand Manan, New Brunswick — during a gale and sank 4 nautical miles (7.4 km; 4.6 mi) east-southeast of Southwest Head Light at 44°33′N 066°40′...`


---

## 6. EMODnet Cross-Reference Analysis
Cross-referencing 127 overlapping records between `incidents.js` and EMODnet datasets (`emodnet_all.json`):
- **Exact matches:** Many entries align closely (< 0.01 degrees).
- **Divergent entries:** High-distance mismatches (e.g., records sharing common names like *Anjou* or *HMS Hermes* pointing to entirely different waters) indicate disambiguation challenges between international wreck databases and Wikidata imports.

---

## 7. Recommendations for Coordinate Quality Flags
1. **Automated Precision Downgrading:** Automatically set `precision: "approx"` for any record where `exact` is declared but coordinate decimal places < 3.
2. **Cluster Centroid Flagging:** Apply a `clustering_flag: true` or `centroid: true` metadata tag to records sharing exact coordinates with 10+ other wrecks, indicating regional placement.
3. **Geofencing Validation:** Implement a pre-ingest validation check ensuring records described as coastal/regional (e.g. Scottish coast) fall within expected bounding boxes.
4. **Disambiguation Pipeline:** Enhance name-matching in ingestion scripts to avoid collapsing distinct vessels sharing identical names across global oceans.
