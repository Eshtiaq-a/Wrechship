#!/usr/bin/env python3
"""
Fixture data for pipeline tests.
Contains representative test records for unit testing.
"""

import json
from pathlib import Path

FIXTURE_DIR = Path("/Users/eshtiaqahmad/ship wrech /tests/fixtures")
FIXTURE_DIR.mkdir(parents=True, exist_ok=True)

# --- Wikidata raw CSV fixture ---
WIKIDATA_CSV_FIXTURE = """wikidata_id,name,description,date,lat,lon,casualties,sea,vessel_type,wikipedia_url,source_url,ingested_at,source
Q12345,RMS Titanic,"Famous British passenger liner that sank in 1912",1912-04-15,41.7255,-49.9469,1500,North Atlantic Ocean,passenger ship,https://en.wikipedia.org/wiki/Titanic,https://example.com/source,2026-12-17T17:44:26.618014+00:00,wikidata
Q23456,MV Erika,"tanker built in 1975",1999-12-12,47.15,-4.25,,,shipwreck,https://en.wikipedia.org/wiki/MV_Erika,,2026-12-17T17:44:26.618159+00:00,wikidata
Q34567,USS Arizona,"Struck by a bomb that detonated her forward magazine",1941-12-07,21.3649,-157.9499,1177,Pearl Harbor,warship,https://en.wikipedia.org/wiki/USS_Arizona_(BB-39),,2026-12-17T17:44:26.618160+00:00,wikidata
Q45678,SS Edmund Fitzgerald,"The largest ship on North America's Great Lakes",1975-11-10,46.9983,-85.11,29,Lake Superior,cargo ship,https://en.wikipedia.org/wiki/SS_Edmund_Fitzgerald,,2026-12-17T17:44:26.618161+00:00,wikidata
Q56789,K-141 Kursk,"The Russian nuclear-powered cruise missile submarine",2000-08-12,69.6666,37.5833,118,Barents Sea,submarine,https://en.wikipedia.org/wiki/Kursk_submarine_disaster,,2026-12-17T17:44:26.618162+00:00,wikidata
Q67890,Torrey Canyon,"The supertanker ran aground on Pollard's Rock",1967-03-18,49.91,-6.38,0,Atlantic Ocean,oil tanker,https://en.wikipedia.org/wiki/Torrey_Canyon_oil_spill,,2026-12-17T17:44:26.618163+00:00,wikidata
Q78901,MV Wilhelm Gustloff,"Packed with thousands of German civilian refugees",1945-01-30,55.1247,17.4166,9343,Baltic Sea,passenger ship,https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff,,2026-12-17T17:44:26.618164+00:00,wikidata
Q89012,Bismarck,"Cornered by a large British fleet after sinking HMS Hood",1941-05-27,48.17,-16.2,2091,North Atlantic,warship,https://en.wikipedia.org/wiki/German_battleship_Bismarck,,2026-12-17T17:44:26.618165+00:00,wikidata
Q90123,MV Doña Paz,"The ferry collided with the tanker MT Vector and burned",1987-12-20,12.25,121.78,4386,Tablas Strait,passenger ship,https://en.wikipedia.org/wiki/MV_Do%C3%B1a_Paz,,2026-12-17T17:44:26.618166+00:00,wikidata
Q01234,SS Kiangya,"The overcrowded Chinese passenger steamer struck a wartime mine",1948-12-04,31.3,121.9,2750,Huangpu River,passenger ship,https://en.wikipedia.org/wiki/SS_Kiangya,,2026-12-17T17:44:26.618167+00:00,wikidata
Q11111,No Coords Ship,"Ship without coordinates",1912-04-15,,,,,shipwreck,,,2026-12-17T17:44:26.618168+00:00,wikidata
Q22222,Bad Lat Ship,"Ship with bad latitude",1912-04-15,95,-50,,,shipwreck,,,2026-12-17T17:44:26.618169+00:00,wikidata
Q33333,Bad Lon Ship,"Ship with bad longitude",1912-04-15,41,-200,,,shipwreck,,,2026-12-17T17:44:26.618170+00:00,wikidata
"""

# --- Existing catalogue fixture (matching Wreckship schema) ---
EXISTING_CATALOGUE_FIXTURE = [
    {
        "name": "Titanic",
        "date": "1912-04-15",
        "lat": 41.7255,
        "lon": -49.9469,
        "cls": "ferry",
        "deaths": 1500,
        "sea": "North Atlantic, off Newfoundland",
        "precision": "exact",
        "desc": "The famous 'unsinkable' luxury liner struck an iceberg on her maiden voyage and sank in the early hours.",
        "src": ["https://en.wikipedia.org/wiki/Titanic"],
        "_source": "incidents.js"
    },
    {
        "name": "MV Erika",
        "date": "1999-12-12",
        "lat": 47.15,
        "lon": -4.25,
        "cls": "enviro",
        "deaths": 0,
        "sea": "Bay of Biscay, off Brittany, France",
        "precision": "exact",
        "desc": "The aging tanker broke in two in a storm, spilling 20,000 tonnes of heavy fuel oil.",
        "src": ["https://en.wikipedia.org/wiki/MV_Erika"],
        "_source": "incidents.js"
    },
    {
        "name": "USS Arizona",
        "date": "1941-12-07",
        "lat": 21.3649,
        "lon": -157.9499,
        "cls": "military",
        "deaths": 1177,
        "sea": "Pearl Harbor, Oahu, Hawaii",
        "precision": "exact",
        "desc": "Struck by a bomb that detonated her forward magazine, Arizona sank in minutes during the Japanese attack on Pearl Harbor.",
        "src": ["https://en.wikipedia.org/wiki/USS_Arizona_(BB-39)"],
        "_source": "incidents.js"
    },
    {
        "name": "SS Edmund Fitzgerald",
        "date": "1975-11-10",
        "lat": 46.9983,
        "lon": -85.11,
        "cls": "cargo",
        "deaths": 29,
        "sea": "Lake Superior, off Michigan, USA",
        "precision": "exact",
        "desc": "The largest ship on North America's Great Lakes was lost with all hands during a severe winter storm.",
        "src": ["https://en.wikipedia.org/wiki/SS_Edmund_Fitzgerald"],
        "_source": "incidents.js"
    },
    {
        "name": "K-141 Kursk",
        "date": "2000-08-12",
        "lat": 69.6666,
        "lon": 37.5833,
        "cls": "submarine",
        "deaths": 118,
        "sea": "Barents Sea, Arctic Russia",
        "precision": "exact",
        "desc": "A faulty torpedo exploded during exercises, triggering a catastrophic secondary explosion.",
        "src": ["https://en.wikipedia.org/wiki/Kursk_submarine_disaster"],
        "_source": "incidents.js"
    }
]

# --- Mapped output fixture (expected after schema mapping) ---
MAPPED_OUTPUT_FIXTURE = [
    {
        "name": "RMS Titanic",
        "date": "1912-04-15",
        "lat": 41.7255,
        "lon": -49.9469,
        "cls": "passenger_ferry",
        "deaths": 1500,
        "sea": "North Atlantic Ocean",
        "precision": "exact",
        "desc": "Famous British passenger liner that sank in 1912",
        "src": [
            "https://en.wikipedia.org/wiki/Titanic",
            "https://example.com/source",
            "https://www.wikidata.org/wiki/Q12345"
        ],
        "_wikidata_id": "Q12345",
        "_original_vessel_type": "passenger ship"
    },
    {
        "name": "MV Erika",
        "date": "1999-12-12",
        "lat": 47.15,
        "lon": -4.25,
        "cls": "environmental",
        "deaths": "Unknown",
        "sea": "international waters",
        "precision": "exact",
        "desc": "tanker built in 1975",
        "src": [
            "https://en.wikipedia.org/wiki/MV_Erika",
            "https://www.wikidata.org/wiki/Q23456"
        ],
        "_wikidata_id": "Q23456",
        "_original_vessel_type": "shipwreck"
    },
    {
        "name": "USS Arizona",
        "date": "1941-12-07",
        "lat": 21.3649,
        "lon": -157.9499,
        "cls": "military",
        "deaths": 1177,
        "sea": "Pearl Harbor",
        "precision": "exact",
        "desc": "Struck by a bomb that detonated her forward magazine",
        "src": [
            "https://en.wikipedia.org/wiki/USS_Arizona_(BB-39)",
            "https://www.wikidata.org/wiki/Q34567"
        ],
        "_wikidata_id": "Q34567",
        "_original_vessel_type": "warship"
    }
]

# --- Deduped output fixture (after deduplication) ---
DEDUPED_OUTPUT_FIXTURE = [
    {
        "name": "MV Erika",
        "date": "1999-12-12",
        "lat": 47.15,
        "lon": -4.25,
        "cls": "environmental",
        "deaths": "Unknown",
        "sea": "international waters",
        "precision": "exact",
        "desc": "tanker built in 1975",
        "src": [
            "https://en.wikipedia.org/wiki/MV_Erika",
            "https://www.wikidata.org/wiki/Q23456"
        ],
        "_wikidata_id": "Q23456",
        "_original_vessel_type": "shipwreck"
    },
    {
        "name": "USS Arizona",
        "date": "1941-12-07",
        "lat": 21.3649,
        "lon": -157.9499,
        "cls": "military",
        "deaths": 1177,
        "sea": "Pearl Harbor",
        "precision": "exact",
        "desc": "Struck by a bomb that detonated her forward magazine",
        "src": [
            "https://en.wikipedia.org/wiki/USS_Arizona_(BB-39)",
            "https://www.wikidata.org/wiki/Q34567"
        ],
        "_wikidata_id": "Q34567",
        "_original_vessel_type": "warship"
    },
    {
        "name": "SS Edmund Fitzgerald",
        "date": "1975-11-10",
        "lat": 46.9983,
        "lon": -85.11,
        "cls": "cargo_merchant",
        "deaths": 29,
        "sea": "Lake Superior",
        "precision": "exact",
        "desc": "The largest ship on North America's Great Lakes",
        "src": [
            "https://en.wikipedia.org/wiki/SS_Edmund_Fitzgerald",
            "https://www.wikidata.org/wiki/Q45678"
        ],
        "_wikidata_id": "Q45678",
        "_original_vessel_type": "cargo ship"
    },
    {
        "name": "K-141 Kursk",
        "date": "2000-08-12",
        "lat": 69.6666,
        "lon": 37.5833,
        "cls": "submarine",
        "deaths": 118,
        "sea": "Barents Sea",
        "precision": "exact",
        "desc": "The Russian nuclear-powered cruise missile submarine",
        "src": [
            "https://en.wikipedia.org/wiki/Kursk_submarine_disaster",
            "https://www.wikidata.org/wiki/Q56789"
        ],
        "_wikidata_id": "Q56789",
        "_original_vessel_type": "submarine"
    },
    {
        "name": "Torrey Canyon",
        "date": "1967-03-18",
        "lat": 49.91,
        "lon": -6.38,
        "cls": "environmental",
        "deaths": 0,
        "sea": "Atlantic Ocean",
        "precision": "exact",
        "desc": "The supertanker ran aground on Pollard's Rock",
        "src": [
            "https://en.wikipedia.org/wiki/Torrey_Canyon_oil_spill",
            "https://www.wikidata.org/wiki/Q67890"
        ],
        "_wikidata_id": "Q67890",
        "_original_vessel_type": "oil tanker"
    },
    {
        "name": "MV Wilhelm Gustloff",
        "date": "1945-01-30",
        "lat": 55.1247,
        "lon": 17.4166,
        "cls": "passenger_ferry",
        "deaths": 9343,
        "sea": "Baltic Sea",
        "precision": "exact",
        "desc": "Packed with thousands of German civilian refugees",
        "src": [
            "https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff",
            "https://www.wikidata.org/wiki/Q78901"
        ],
        "_wikidata_id": "Q78901",
        "_original_vessel_type": "passenger ship"
    },
    {
        "name": "Bismarck",
        "date": "1941-05-27",
        "lat": 48.17,
        "lon": -16.2,
        "cls": "military",
        "deaths": 2091,
        "sea": "North Atlantic",
        "precision": "exact",
        "desc": "Cornered by a large British fleet after sinking HMS Hood",
        "src": [
            "https://en.wikipedia.org/wiki/German_battleship_Bismarck",
            "https://www.wikidata.org/wiki/Q89012"
        ],
        "_wikidata_id": "Q89012",
        "_original_vessel_type": "warship"
    },
    {
        "name": "MV Doña Paz",
        "date": "1987-12-20",
        "lat": 12.25,
        "lon": 121.78,
        "cls": "passenger_ferry",
        "deaths": 4386,
        "sea": "Tablas Strait",
        "precision": "exact",
        "desc": "The ferry collided with the tanker MT Vector and burned",
        "src": [
            "https://en.wikipedia.org/wiki/MV_Do%C3%B1a_Paz",
            "https://www.wikidata.org/wiki/Q90123"
        ],
        "_wikidata_id": "Q90123",
        "_original_vessel_type": "passenger ship"
    },
    {
        "name": "SS Kiangya",
        "date": "1948-12-04",
        "lat": 31.3,
        "lon": 121.9,
        "cls": "passenger_ferry",
        "deaths": 2750,
        "sea": "Huangpu River",
        "precision": "exact",
        "desc": "The overcrowded Chinese passenger steamer struck a wartime mine",
        "src": [
            "https://en.wikipedia.org/wiki/SS_Kiangya",
            "https://www.wikidata.org/wiki/Q01234"
        ],
        "_wikidata_id": "Q01234",
        "_original_vessel_type": "passenger ship"
    }
]

# Write fixture files
with open(FIXTURE_DIR / "wikidata_raw.csv", "w") as f:
    f.write(WIKIDATA_CSV_FIXTURE)

with open(FIXTURE_DIR / "existing_catalogue.json", "w") as f:
    json.dump(EXISTING_CATALOGUE_FIXTURE, f, indent=2)

with open(FIXTURE_DIR / "mapped_output.json", "w") as f:
    json.dump(MAPPED_OUTPUT_FIXTURE, f, indent=2)

with open(FIXTURE_DIR / "deduped_output.json", "w") as f:
    json.dump(DEDUPED_OUTPUT_FIXTURE, f, indent=2)

print(f"Fixtures written to {FIXTURE_DIR}")
print("Files created:")
print("  - wikidata_raw.csv")
print("  - existing_catalogue.json")
print("  - mapped_output.json")
print("  - deduped_output.json")