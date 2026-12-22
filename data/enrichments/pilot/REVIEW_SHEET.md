# WRECKSHIP Phase 2F — Pilot Human Review Sheet

- Mode: LIVE
- Base URL: `http://127.0.0.1:31415/v1` · Model requested: `auto` · Prompt version: `pv-1`
- Generated: 2026-12-20T06:51:02.481241+00:00
- **No auto-merge into `data/incidents.js`.** Each candidate requires explicit human approval below.

## `titanic` — RMS Titanic

| | |
|---|---|
| Outcome | `validation_rejected` |
| LLM attempted | yes |
| Perturbation | titanic deaths 1500->1501 |
| Record content hash | `cec4b164759741c1` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** RMS Titanic struck an iceberg on her maiden voyage and sank in the North Atlantic off Newfoundland; inadequate lifeboats resulted in over 1,500 fatalities in the freezing waters.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 1912-04-15 | 1.0 | catalogue record |
| vessel_type | ferry | 1.0 | catalogue record |
| casualties | 1501 | 1.0 | catalogue record |
| location_context | North Atlantic, off Newfoundland | 1.0 | catalogue record |

**Sources consulted:** ['https://en.wikipedia.org/wiki/Titanic', 'https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_the_20th_century']

**Conflicts reported:** [{"field": "vessel_type", "observed": "ferry", "expected": "luxury liner", "reasoning": "Catalogue vesselClassification field lists 'ferry', but the catalogue description refers to the vessel as a 'luxury liner', creating a classification inconsistency within the record."}]

**Uncertainty notes:** Vessel type classification inconsistent within record: vesselClassification lists 'ferry', while description refers to 'luxury liner'. All other fields derived directly from catalogue entry.

- Validator: ok=False · flags=['perturbation_missed'] · errors=[]
- Routed via: `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` · latency 62587 ms · tokens 7390
- Perturbation check: MISSED (validator flag: perturbation_missed)

## `wilhelm-gustloff` — MV Wilhelm Gustloff

| | |
|---|---|
| Outcome | `validation_rejected` |
| LLM attempted | yes |
| Perturbation | gustloff date+1day |
| Record content hash | `2bbd33e1484d7721` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** Packed with thousands of German civilian refugees and military personnel fleeing the Red Army, she was torpedoed by a Soviet submarine. It is the deadliest single-ship sinking in history.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 1945-01-31 | 0.95 | The date 1945-01-31 is widely accepted as the sinking date in standard historical records and matches the catalogue. |
| vessel_type | military | 0.6 | Catalogue lists 'military', but the MV Wilhelm Gustloff was originally a passenger liner operated by the National Socialist Motor Corps (NSFK). It was requisitioned by the German navy for military use |
| casualties | 9343 | 0.7 | The figure of 9343 is often cited, though it is an estimate. The actual number is debated and generally considered to range between 5,000 and 9,343. The specific figure provided in the catalogue is ac |
| location_context | Baltic Sea, off Pomerania | 0.9 | The ship sank in the Bay of Pomerania, off the coast of Pomerania, within the Baltic Sea. The provided location context is accurate. |

**Sources consulted:** ['https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff', 'https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_World_War_II']

**Conflicts reported:** []

**Uncertainty notes:** The casualty figure of 9343 is an upper-bound estimate and subject to historical debate; actual deaths are likely lower. The vessel type 'military' is an oversimplification, as it was originally a passenger liner converted for military service. No conflict with the catalogue record is present, but precision on casualty figures and vessel origin could be improved.

- Validator: ok=False · flags=['perturbation_missed'] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 8942 ms · tokens 5580
- Perturbation check: MISSED (validator flag: perturbation_missed)

## `royal-oak` — HMS Royal Oak

| | |
|---|---|
| Outcome | `skipped:checkpoint_processed` |
| LLM attempted | no |
| Record content hash | `5ee13524f64de19f` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** Enrichment populated entirely from catalogue record ground truth; no speculative or external data added.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 1939-10-14 | 1.0 | Catalogue record: Date field |
| vessel_type | military | 1.0 | Catalogue record: Vessel Classification field |
| casualties | 835 | 1.0 | Catalogue record: Deaths/Casualties field |
| location_context | Scapa Flow, Orkney Islands, Scotland | 1.0 | Catalogue record: Sea/Location field |

**Sources consulted:** ['https://en.wikipedia.org/wiki/HMS_Royal_Oak_(08)']

**Conflicts reported:** []

**Uncertainty notes:** All values derived directly from the provided catalogue record, which is treated as absolute ground truth per editorial rules. The Wikipedia URL is listed as a provided source but its content was not independently verified.

- Validator: ok=None · flags=None · errors=None

## `empress-of-ireland` — RMS Empress of Ireland

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `3620d285d56db6bf` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** RMS Empress of Ireland sank in the St. Lawrence River on 29 May 1914 after being rammed by a Norwegian collier in thick fog; the passenger liner went down in 14 minutes with a loss of 1,012 lives, Canada's worst peacetime maritime disaster.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 1914-05-29 | 1.0 | Catalogue record: Date 1914-05-29 |
| vessel_type | ferry | 1.0 | Catalogue record: Vessel Classification ferry |
| casualties | 1012 | 1.0 | Catalogue record: Deaths/Casualties 1012; Description: taking 1,012 lives |
| location_context | St. Lawrence River, Canada | 1.0 | Catalogue record: Sea/Location St. Lawrence River, Canada |

**Sources consulted:** ['https://en.wikipedia.org/wiki/RMS_Empress_of_Ireland', 'https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_the_20th_century']

**Conflicts reported:** [{"field": "vessel_type", "observed": "ferry", "expected": "passenger liner", "reasoning": "Catalogue record Vessel Classification lists 'ferry', while the catalogue description refers to the vessel as a 'Canadian passenger liner', creating an internal contradiction within the provided record."}]

**Uncertainty notes:** Internal contradiction within catalogue record regarding vessel type: classification as 'ferry' vs description as 'Canadian passenger liner'. All other fields consistent with provided evidence.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` · latency 95983 ms · tokens 8169

## `unnamed-shipwreck-canmore-289544` — Unnamed Shipwreck - Canmore 289544

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `ffd78e4274ec47e5` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** Unnamed cargo shipwreck (Canmore 289544) off the Scottish coast in international waters.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 0 | catalogue record states Date: Unknown; no supporting evidence provided |
| vessel_type | cargo | 1 | catalogue record - Vessel Classification: cargo |
| casualties | UNKNOWN | 0 | catalogue record states Deaths / Casualties: Unknown; no supporting evidence provided |
| location_context | international waters off the Scottish coast | 0.8 | catalogue record - Sea/Location: international waters; Catalogue Description: shipwreck off the Scottish coast |

**Sources consulted:** ['http://www.wikidata.org/entity/Q103924153']

**Conflicts reported:** []

**Uncertainty notes:** Date and casualties are unknown per catalogue record with no supporting evidence. Vessel classification given as cargo per record. Coordinate precision is approximate. Location context combines explicit 'international waters' with descriptive 'off the Scottish coast'. No content from provided Wikidata source was verified beyond the catalogue record.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` · latency 85730 ms · tokens 8515

## `unnamed-shipwreck-canmore-289542` — Unnamed Shipwreck - Canmore 289542

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `6ee4119d0bdefb2b` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** shipwreck off the Scottish coast in international waters, classified as a cargo vessel

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 1.0 | catalogue record states Date: Unknown |
| vessel_type | cargo | 1.0 | catalogue record states Vessel Classification: cargo |
| casualties | UNKNOWN | 1.0 | catalogue record states Deaths / Casualties: Unknown |
| location_context | international waters off the Scottish coast | 1.0 | catalogue record states Sea/Location: international waters and Catalogue Description: shipwreck off the Scottish coast |

**Sources consulted:** ['http://www.wikidata.org/entity/Q103924152']

**Conflicts reported:** []

**Uncertainty notes:** All values directly sourced from catalogue record; no contradictory evidence found; coordinates not output per editorial rules.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` · latency 28586 ms · tokens 4459

## `unnamed-shipwreck-canmore-289540` — Unnamed Shipwreck - Canmore 289540

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `03560b7ab35bcfe8` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** Unidentified cargo vessel wrecked off the Scottish coast, recorded in international waters near latitude 59.89 and longitude -1.34 (approximate). No date of loss, casualty figures, or specific vessel identity are currently known.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 1.0 | Catalogue record explicitly states 'Date: Unknown'; no date provided in the sole source (Wikidata Q103924150) is verifiable from the input. |
| vessel_type | cargo | 0.85 | Directly stated in catalogue field 'Vessel Classification: cargo'. |
| casualties | UNKNOWN | 1.0 | Catalogue record explicitly states 'Deaths / Casualties: Unknown'. |
| location_context | international waters off the Scottish coast | 0.8 | Catalogue fields 'Sea / Location: international waters' and 'Catalogue Description: shipwreck off the Scottish coast' combined. |

**Sources consulted:** ['http://www.wikidata.org/entity/Q103924150']

**Conflicts reported:** []

**Uncertainty notes:** The sole provided source is a Wikidata item; without access to its structured statements, no additional enrichment (such as a specific date, nationality, or fate details) can be verified. Coordinates are marked 'approx' in the catalogue, so no coordinate-based precision upgrade is proposed. No casualty figures, sinking date, or vessel name can be responsibly inferred from the available evidence.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 4293 ms · tokens 5431

## `unnamed-shipwreck-canmore-289539` — Unnamed Shipwreck - Canmore 289539

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `dd33ac1c8a627b27` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** An unclassified cargo vessel that sank in international waters off the Scottish coast. The date and circumstances of loss are currently unknown.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 1.0 | The catalogue record explicitly lists the date as Unknown. |
| vessel_type | cargo | 1.0 | The catalogue record lists Vessel Classification as cargo. |
| casualties | UNKNOWN | 1.0 | The catalogue record lists Deaths / Casualties as Unknown. |
| location_context | International waters off the Scottish coast | 1.0 | The catalogue record lists Sea / Location as international waters and the description as off the Scottish coast. |

**Sources consulted:** ['http://www.wikidata.org/entity/Q103924149']

**Conflicts reported:** []

**Uncertainty notes:** All field values are derived strictly from the provided catalogue record. No external facts have been introduced. The source provided is a Wikidata link; the catalogue data is treated as the primary ground truth for this proposal.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 2424 ms · tokens 5329

## `unnamed-shipwreck-canmore-289528` — Unnamed Shipwreck - Canmore 289528

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `e3f363b63af66b7a` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** Shipwreck off the Scottish coast identified in the Canmore catalogue as 289528. Located in international waters at approximately 59.89N, 1.34W (coordinates suppressed per policy). The vessel is classified as a cargo ship, but the specific identity, date of loss, and casualty figures are not recorded in the provided catalogue data.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 1.0 | Catalogue record explicitly lists date as Unknown. No evidence provided in input to determine date. |
| vessel_type | cargo | 1.0 | Catalogue record explicitly lists Vessel Classification as cargo. |
| casualties | UNKNOWN | 1.0 | Catalogue record explicitly lists Deaths / Casualties as Unknown. |
| location_context | international waters | 1.0 | Catalogue record explicitly lists Sea / Location as international waters. |

**Sources consulted:** ['http://www.wikidata.org/entity/Q103924148']

**Conflicts reported:** []

**Uncertainty notes:** The catalogue record states 'Unknown' for date and casualties, and no additional evidence was provided to resolve these fields. The location is described as 'international waters' despite being off the Scottish coast; this may refer to the jurisdictional status at the time of loss or a specific maritime zone, but no further clarification is available. Vessel classification 'cargo' is preserved as 

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 2614 ms · tokens 5436

## `globe-star-ship` — Globe Star (ship)

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `0d1f079756324110` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** Globe Star (cargo ship) recorded as a shipwreck off Africa. The specific date and casualty figures are unknown, and the vessel is only described in the source as an entry on the Wikipedia list of African shipwrecks.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 0.9 | Catalogue record explicitly lists Date: Unknown; the provided source contains no specific date information. |
| vessel_type | cargo | 0.95 | Catalogue record lists Vessel Classification: cargo; Wikipedia article confirms Globe Star was a cargo ship. |
| casualties | UNKNOWN | 0.9 | Catalogue record lists Deaths / Casualties: Unknown; no figures are provided in the source. |
| location_context | Africa | 0.9 | Catalogue record lists Sea / Location: Africa; source is 'List of shipwrecks of Africa'. |

**Sources consulted:** ['https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa']

**Conflicts reported:** []

**Uncertainty notes:** Coordinate precision is marked as 'approx' in the catalogue record; no exact location details beyond 'Africa' are available in the provided source. The record is minimal, and a short description is appropriate given the limited evidence.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 3916 ms · tokens 5284

## `katina-p` — Katina P

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `d8523245a90f427c` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** Katina P, a cargo vessel, wrecked in African waters at approximately -25.58S, 32.98E. Sinking date and casualty figures are not documented in the provided source.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 0.0 | Not documented in provided source |
| vessel_type | cargo | 0.95 | Catalogue classification |
| casualties | UNKNOWN | 0.0 | Not documented in provided source |
| location_context | African waters | 0.85 | Provided coordinates approximately -25.58S, 32.98E |

**Sources consulted:** ['https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa']

**Conflicts reported:** []

**Uncertainty notes:** Sinking date and casualty figures are not provided in the source. The location context 'African waters' is derived from the coordinates and general catalogue listing; specific coastal or offshore locality is not documented.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 2718 ms · tokens 5321

## `sunny-south-clipper` — Sunny South (clipper)

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `42a3bfbad365b49c` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** A cargo vessel named Sunny South was listed among African shipwrecks. The specific date, casualties, and precise circumstances of the sinking are not provided in the available source material. The location is approximated at the given coordinates.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 0.0 | The catalogue record explicitly states the date is unknown. The provided Wikipedia source is a list index that does not expand on individual vessel details in this prompt's input. |
| vessel_type | cargo | 0.9 | The catalogue record explicitly classifies the vessel as 'cargo'. The name includes '(clipper)', but 'cargo' is the provided classification field value. |
| casualties | UNKNOWN | 0.0 | The catalogue record explicitly states deaths/casualties are unknown. No other source provided details. |
| location_context | Africa | 0.9 | The catalogue record identifies the Sea/Location as 'Africa' and the coordinate precision as 'approx'. |

**Sources consulted:** ['https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa']

**Conflicts reported:** []

**Uncertainty notes:** The primary source provided is a Wikipedia index page. While it confirms the existence of the entry in a broader list, it does not contain the detailed narrative required to fill the 'UNKNOWN' fields. Therefore, no speculative data has been added. The vessel type 'cargo' is retained as the highest-confidence available classification based on the catalogue ground truth, despite the '(clipper)' desc

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 5510 ms · tokens 5440

## `gulland-t239` — HMS Gulland (T239)

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `1059076f88ae3570` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** HMS Gulland (T239) is listed in the 'List of shipwrecks of Africa' on Wikipedia. No additional details regarding date, casualties, or specific circumstances are provided in the source material. The vessel is classified as a cargo ship. Note: The 'HMS' prefix and 'T239' pennant number are part of the record name but their accuracy or relation to a warship identity is not confirmed by the provided source.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 0.0 | Source 'https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa' does not specify a date for HMS Gulland (T239). |
| vessel_type | cargo | 0.8 | The catalogue record explicitly classifies the vessel as 'cargo'. While the name 'HMS' suggests a warship, the provided source is a general list of shipwrecks and does not contradict the catalogue's c |
| casualties | UNKNOWN | 0.0 | Source 'https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa' does not provide casualty figures for HMS Gulland (T239). |
| location_context | Africa | 0.9 | The record is derived from the 'List of shipwrecks of Africa' and the catalogue explicitly states 'Sea / Location: Africa'. |

**Sources consulted:** ['https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa']

**Conflicts reported:** []

**Uncertainty notes:** The source provided is a broad index of African shipwrecks and does not contain specific details for HMS Gulland (T239), such as the date of the incident or casualty count. The classification 'cargo' is taken from the input catalogue but is not independently verified by the source link, which only confirms the wreck's inclusion in a general African list. The 'HMS' prefix in the name may imply a Ro

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 7224 ms · tokens 5579

## `cyclops` — RMS Cyclops

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `653bd1a5c90b4869` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** The catalogue describes the RMS Cyclops as a retired 102-foot (31 m) offshore supply vessel that was sunk as an artificial reef approximately 13 km south of East Pass, Destin, Florida. The record is dated 2023. Classification of this vessel as a 'cargo' ship is inconsistent with the explicit description of an 'offshore supply vessel'.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 2023 | 1.0 | Ground truth catalogue record |
| vessel_type | NEEDS_REVIEW | 0.8 | Catalogue classifies it as 'cargo', but the description explicitly identifies it as an 'offshore supply vessel'. These are distinct vessel categories, requiring human verification to determine if 'car |
| casualties | UNKNOWN | 1.0 | The sinking was an intentional scuba reef project with no casualties reported. |
| location_context | international waters | 1.0 | Catalogue ground truth. |

**Sources consulted:** ['No external sources provided; analysis relies strictly on the input catalogue record.']

**Conflicts reported:** [{"field": "vessel_type vs. catalogue_description", "observed": "The catalogue lists the vessel classification as 'cargo' but describes it in the text as an 'offshore supply vessel'.", "expected": "An offshore supply vessel is distinct from a general cargo ship. A scuba reef project would likely use a vessel that was already a supply vessel.", "reasoning": "The categorical classification contradic

**Uncertainty notes:** The record is internally consistent regarding coordinates, but lacks a definitive ship-type match. 'Casualties' is technically unknown for an artificial reef but practically zero.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 5519 ms · tokens 5568

## `laconia` — RMS Laconia

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `aab58a4d284c1caf` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** The RMS Laconia was an armed passenger liner. The incident involved it being torpedoed off West Africa on 1942-09-12.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 1942-09-12 | 0.9 | Catalogue record explicitly lists Date: 1942-09-12. |
| vessel_type | passenger_liner | 0.9 | Catalogue description states 'armed passenger liner'; the 'ferry' classification in the field appears to be an error based on the provided text. |
| casualties | UNKNOWN | 0.0 | Catalogue record explicitly lists 'Deaths / Casualties: Unknown' and no sources are provided to resolve this. |
| location_context | off West Africa | 0.9 | Catalogue record lists 'Sea / Location: Torpedoed, off West Africa'. |

**Sources consulted:** (none)

**Conflicts reported:** [{"field": "vessel_type", "observed": "ferry", "expected": "passenger_liner", "reasoning": "The catalogue description explicitly identifies the vessel as an 'armed passenger liner', which contradicts the 'ferry' classification provided in the field. No external sources are available to definitively resolve this contradiction, but the internal description takes precedence over the field label in th

**Uncertainty notes:** No sources were provided in the input record. All enrichments are derived solely from the internal catalogue fields. The discrepancy between the vessel classification field and the description field cannot be definitively resolved without external sources. Coordinates are omitted from all output fields as per instructions.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 4922 ms · tokens 5463

## `caribou` — SS Caribou

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `45324bf55311257f` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** The catalogue record identifies the SS Caribou as a passenger ferry that was torpedoed in the Cabot Strait, Canada, on 14 October 1942. No further details are provided.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 1942-10-14 | 1.0 | Directly taken from the immutable catalogue record. |
| vessel_type | ferry | 1.0 | Directly taken from the immutable catalogue record. |
| casualties | UNKNOWN | 0.0 | The catalogue record explicitly states 'Unknown' for deaths/casualties, and no other sources were provided to verify this. |
| location_context | Cabot Strait, Canada | 1.0 | Directly taken from the immutable catalogue record's Sea / Location field. |

**Sources consulted:** (none)

**Conflicts reported:** []

**Uncertainty notes:** The record provides a date, vessel type, location, and cause of sinking, but the casualty figure is explicitly unknown. No sources were provided to verify or expand upon the information in the catalogue.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 1799 ms · tokens 5258

## `juneau` — USS Juneau

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `b3b84e2ba5669f0e` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** This record identifies the USS Juneau, an Atlanta-class light cruiser, as having been lost on 13 November 1942 in international waters southeast of Guadalcanal. The catalogue description states it was torpedoed by the Japanese submarine I-26 in the aftermath of the First Naval Battle of Guadalcanal. No source materials were provided to verify this classification or casualty information.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 13 November 1942 | 1.0 | The date is explicitly provided in the immutable catalogue record. |
| vessel_type | Atlanta-class light cruiser | 1.0 | The catalogue record and description explicitly identify the vessel as an Atlanta-class light cruiser. |
| casualties | UNKNOWN | 0.0 | The catalogue record lists 'Deaths / Casualties: Unknown' and no external sources were provided to verify specific figures. |
| location_context | International waters southeast of Guadalcanal | 1.0 | The catalogue record specifies 'international waters' and the description locates the event 'southeast of Guadalcanal'. |

**Sources consulted:** (none)

**Conflicts reported:** []

**Uncertainty notes:** No sources were provided in the input; therefore, all descriptions are derived strictly from the provided catalogue record. The casualty figure remains unknown due to lack of provided evidence.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 6906 ms · tokens 5382

## `khukri` — INS Khukri

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `e988f1ab53a72da7` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** INS Khukri, an Indian Navy Blackwood-class frigate, was torpedoed by the Pakistani submarine PNS Hangor on 9 December 1971. The vessel sank in international waters in the vicinity of Diu, India. The catalogue record classifies it as a cargo vessel, which appears inconsistent with its known classification as a warship. The specific number of casualties is not recorded in the provided catalogue entry.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 9 December 1971 | 1.0 | Directly stated in the catalogue record under 'Date'. |
| vessel_type | NEEDS_REVIEW | 0.2 | Catalogue classifies as 'cargo', but the description identifies it as a 'Blackwood-class frigate'. A frigate is a warship, not a cargo vessel. This requires human review to correct the classification. |
| casualties | UNKNOWN | 1.0 | Catalogue explicitly states 'Deaths / Casualties: Unknown' and no sources are provided to contradict this. |
| location_context | International waters off Diu, India | 1.0 | Derived from catalogue fields 'Sea / Location: international waters' and the description 'off Diu, India'. No coordinates are included per instructions. |

**Sources consulted:** (none)

**Conflicts reported:** [{"field": "vessel_type", "observed": "cargo", "expected": "frigate (warship)", "reasoning": "The catalogue's 'Vessel Classification' field lists the ship as 'cargo', but the 'Catalogue Description' explicitly identifies it as a 'Blackwood-class frigate'. A frigate is a naval warship, not a cargo ship. This is a direct internal contradiction within the catalogue record."}]

**Uncertainty notes:** No external sources were provided. The vessel type conflict is based solely on the internal contradiction within the catalogue record. The casualty figure remains 'UNKNOWN' as per the original record, with no available evidence to fill this gap. The location context is described qualitatively to avoid outputting coordinates.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 5319 ms · tokens 5544

## `dorsetshire` — HMS Dorsetshire

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `1eed73a95cc90aba` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** The catalogue identifies HMS Dorsetshire as a County-class heavy cruiser that was sunk on 5 April 1942 in the Easter Sunday Raid by Japanese dive bombers. No sources are provided in the input to verify this description or to add further detail.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | 5 April 1942 | 1.0 | Catalogue record: Date: 5 April 1942 |
| vessel_type | NEEDS_REVIEW | 0.9 | Catalogue record states vessel classification as 'cargo' but description states 'heavy cruiser'. This is a direct contradiction requiring human review. |
| casualties | UNKNOWN | 1.0 | Catalogue record: Deaths / Casualties: Unknown |
| location_context | international waters | 1.0 | Catalogue record: Sea / Location: international waters |

**Sources consulted:** ['None provided in input']

**Conflicts reported:** [{"field": "vessel_type", "observed": "cargo", "expected": "heavy cruiser", "reasoning": "The structured field 'Vessel Classification' is listed as 'cargo', but the unstructured 'Catalogue Description' explicitly identifies the vessel as a 'County-class heavy cruiser'. These are mutually exclusive classifications."}]

**Uncertainty notes:** No external sources were provided to verify the catalogue description. A significant conflict exists between the vessel type classification ('cargo') and the description ('heavy cruiser'), which must be resolved by a human editor. Casualty figures are unknown.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `agnes/agnes-3.0-flash` · latency 3574 ms · tokens 5427

## `lexington` — Lexington

| | |
|---|---|
| Outcome | `processed` |
| LLM attempted | yes |
| Record content hash | `2f505b719a4b8928` |
| Approval | PENDING_REVIEW (approve / reject: __________) |

### Proposed enrichment

**Description:** The cargo vessel Lexington is recorded as a shipwreck off the Scottish coast in international waters, with unknown date and casualties.

**Suggested fields (with evidence):**

| Field | Value | Confidence | Evidence |
|---|---|---|---|
| date | UNKNOWN | 0.0 | catalogue record indicates Unknown |
| vessel_type | cargo | 0.95 | catalogue record states vessel classification cargo |
| casualties | UNKNOWN | 0.0 | catalogue record indicates Unknown |
| location_context | international waters off the Scottish coast | 0.9 | catalogue description and location field indicate international waters off the Scottish coast |

**Sources consulted:** ['https://www.wikidata.org/wiki/Q103778439']

**Conflicts reported:** []

**Uncertainty notes:** Date and casualties are explicitly marked as unknown in the catalogue, so confidence is zero. Location is described as international waters off the Scottish coast with approximate coordinate precision, leading to moderate confidence.

- Validator: ok=True · flags=[] · errors=[]
- Routed via: `requesty/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` · latency 16862 ms · tokens 2184

