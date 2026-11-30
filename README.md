wreck-ship
An open-source historical database, geospatial tracker, and mapping toolkit for documented modern maritime disasters (civilian, military, and cargo wrecks) till  2026.
currently we have 5649 authentic ship wreck data with exact coordinated .

About The Project :
wreck-ship provides structured, verified, and geospatial data on major shipwrecks across the globe. Designed for maritime historians, developers, researchers, and data visualizers, this project aggregates exact dates, times, geographic coordinates, vessel types, and casualty figures into a clean, queryable format.
Whether you are building an interactive 3D globe, running temporal spatial queries, or analyzing maritime safety metrics across different historical eras, wreck-ship serves as a unified data source.



Key Features
•	Comprehensive Dataset (till 2026)
Covers over a century of maritime history, including naval warfare losses, passenger liner tragedies, industrial cargo sinkings, and submarine incidents.
•	Precise Geospatial Coordinates
Every record contains verified latitude and longitude coordinates for wreck locations or final sinking sites, enabling map integrations (e.g., Leaflet, Mapbox, Deck.gl).
•	High-Precision Timestamps
Includes exact dates and local/UTC timestamps of collisions, torpedo impacts, or hull breaches whenever historically documented.
•	Categorized Vessel Classification
Filter entries by ship classification:
•	Military (Battleships, Cruisers, Corvettes, Submarines)
•	Civilian (Ocean Liners, Cruise Ships, Passenger Ferries)
•	Cargo (Bulk Carriers, Ore Freighters, Container Ships)
•	Casualty & Survival Metrics
Tracks confirmed fatality counts, total passengers/crew aboard, and estimated losses for historical analysis.
•	JSON & CSV Formats
Ready-to-use structured data formats for seamless integration into web applications, REST APIs, or Python/Pandas analytical pipelines.

## Incident ingest automation

Catalogue file: `data/incidents.js`

```bash
# Validate
python3 scripts/ingest_incidents.py validate

# Import CSV / JSON drops
python3 scripts/ingest_incidents.py from-incoming --dry-run
python3 scripts/ingest_incidents.py from-csv samples/incidents.example.csv

# Pull recently modified Wikidata shipwrecks
python3 scripts/ingest_incidents.py from-wikidata --since 2025-01-01 --dry-run

# Add one record
python3 scripts/ingest_incidents.py add --name "Vessel" --date 2024-01-01 --lat 1 --lon 2 --desc "Short incident summary here." --src https://example.com
```

A weekly GitHub Action (`.github/workflows/ingest-wikidata.yml`) can pull Wikidata updates automatically.

## Google Search Console

Do **not** delete `googled1ce53816b48a1c1.html`. Google requires this ownership verification file to remain on the site permanently.

