# Shipwreck Atlas — Wikidata SPARQL Query

## Query file
- [`shipwreck_atlas.rq`](shipwreck_atlas.rq) — Production version (v10)

## Wikidata QIDs (Items) Used

| Type | QID | Label |
|------|-----|-------|
| Shipwreck | Q852190 | shipwreck |
| Maritime disaster | Q2620513 | maritime disaster |
| Maritime accident | Q2235325 | maritime accident |
| Oil spill | Q220187 | oil spill |
| Environmental disaster | Q4116515 | environmental disaster |
| Ship | Q11446 | ship |
| Body of water | Q165 | body of water |

## Wikidata Properties Used

| Property | PID | Description |
|----------|-----|-------------|
| Instance of | P31 | Main classification |
| Subclass of | P279 | Hierarchical type |
| Coordinate location | P625 | Geo coordinates (WKT format) |
| Point in time | P585 | Date of sinking |
| Significant event | P793 | Event qualifier with date |
| Number of deaths | P1120 | Casualties |
| Located in/sea | P206 | Body of water |
| Location | P276 | Geographic location |
| Stated in | P248 | Reference source |
| Reference URL | P854 | Source URL |
| Wikipedia article | — | Schema.org sitelink |

## Vessel Type QIDs

| Vessel Type | QID | Description |
|-------------|-----|-------------|
| Cargo ship | Q105999 | cargo ship |
| Ferry | Q56061 | ferry |
| Submarine | Q2810 | submarine |
| Military ship | Q1047644 | military ship / naval ship |
| Warship | Q2031121 | warship |

## Query Results Summary

- **Total rows:** 20,000
- **Distinct items:** ~18,200
- **Coordinate coverage:** 99.6% (lat/lon)
- **Date coverage:** 14.4%
- **Description coverage:** 99.1%
- **Sea coverage:** 0.9%
- **Casualty coverage:** 0.1%

### Vessel Type Distribution
- shipwreck: 19,934 (99.7%)
- cargo ship: 40 (0.2%)
- warship: 26 (0.1%)

> **Note:** Ferry and submarine classifications are rare in Wikidata's structured data. Most shipwrecks are classified broadly as "shipwreck" rather than their original vessel type. You can enrich these by cross-referencing with Wikipedia infoboxes or specialized databases.

## How to Run

```bash
curl -X POST "https://query.wikidata.org/sparql" \
  -H "User-Agent: ShipwreckAtlas/0.1 (contact: your-email)" \
  -H "Accept: application/sparql-results+json" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "query=$(cat sparql/shipwreck_atlas.rq)"
```

## Output Fields

| Field | Description |
|-------|-------------|
| `?item` | Wikidata entity URI |
| `?itemLabel` | English label (name) |
| `?itemDescription` | English description |
| `?date` | Sinking date (when available) |
| `?lat` | Latitude (decimal degrees) |
| `?lon` | Longitude (decimal degrees) |
| `?casualties` | Number of deaths (when available) |
| `?seaLabel` | Body of water name |
| `?vesselTypeLabel` | Vessel type |
| `?sitelink` | Wikipedia article URL (when available) |
| `?sourceUrl` | Reference URL (when available) |

## Sample Results

### Cargo Ships
- **SMS Cormoran** – Russian-German armed merchantman
  - Coordinates: available
  - Date: historically documented

### Warships
- **Grace Dieu** – 1418 English warship, destroyed by fire in 1439
  - Coordinates: available
  - Date: 1418

### Shipwrecks
- **HMS Bonaventure** – Sunk 1937-08-30
  - Coordinates: 59.2167, 4.0000 (North Sea)
  - Casualties: some entries include casualty data via P1120

## Data Quality Notes

1. **Vessel types:** The query captures vessel types when explicitly stated in Wikidata. Since most shipwrecks are categorized simply as 'shipwreck' (Q852190) rather than their original ship type, ferry/submarine/cargo/military classifications are low. For richer vessel-type data, consider:
   - Querying Wikipedia infoboxes via sitelink
   - Using specialized maritime databases (Wrecksite, Maritime Database, etc.)

2. **Sources:** Only ~150 items have source URLs (P854). This reflects Wikidata's coverage, not a query bug.

3. **Casualties:** Only ~8 items in the 20k sample have casualty data.

4. **Sea data:** Limited coverage (~0.9%) because many items lack P206 (located in/sea) property.

5. **Environmental incidents (oil spills):** These are included in the query but appear sparsely because they often have different structure (e.g., they may not have P625 coordinates). The query targets Q220187 (oil spill) and Q4116515 (environmental disaster).
