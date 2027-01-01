# Data audit

Source: `data/incidents.js`, 20,938 records, SHA-256 `1657f9cd9412ddebbc75b0e8e9f61c1695ddba4bde943535cd8aa258a20cd1dd`. Unknown stays unknown. Missing deaths ≠ 0.

## Catalogue fields

Every row has `name, date, lat, lon, cls, deaths, sea, precision, desc, src`. No country, cause, conflict, ocean, or period fields.

| Field | Known | Unknown / weak |
|---|---|---|
| date/year | 4,336 parseable years | 16,602 unknown (16,598 literal `Unknown`) |
| lat/lon | 20,938 valid | 0 at 0,0 |
| precision | 3,987 exact; 16,945 approx; 6 approximate | — |
| cls | all labelled | 20,699 `cargo` (98.86%); military 92; ferry 86; cargo_merchant 26; submarine 16; enviro 12; other 7 |
| deaths | 248 integers (20 zeros) + 8 ranges + 5 text figures | 20,677 Unknown. Integer sum 209,222. Ranges and text figures are recorded, never Unknown, and never used as numbers |
| sea | 932 specific | 20,006 `international waters`. 278 unique strings |
| desc | 20,938 non-empty | unstructured |
| src | 19,086 with ≥1 URL | 1,852 empty |

Year parse: full date 1,425; year-only 1,690; text-year 1,209; year-month 7; partial 00 5. Parsed range 1200–2149. Four outliers: Cape Gelidonya `1200 BCE`, Gribshunden 1495, Grace Dieu 1418, Dokos `2149`. 4,328 years fall in 1615–2026.

Known-year periods: pre-1800 68; 1800–1869 77; 1870–1913 377; 1914–1918 270; 1919–1938 616; 1939–1945 1,107; 1946–1999 1,342; 2000–2026 478.

Text probes, not verified fields: ocean/sea name in `sea` 296; country token in sea/desc 1,733; cause keyword 2,081; conflict keyword 369.

## notable_histories

1,150 wrecks. year 1,044; wiki 1,104; sections 1,041; image 364; deaths unknown 946; sea `international waters` 715.

Canonical story rows: Titanic 1500, Gustloff 9343, Lusitania 1198, Estonia 852, Doña Paz 4386. Duplicate catalogue names exist. `estonia` substring matches `Prestonian`.

## Dimension verdicts

| Dimension | Verdict | Rule |
|---|---|---|
| name, slug, date, coords, precision, cls, sea, desc, src | SUPPORTED | slug from shard index |
| year, period | DERIVABLE | Unknown bucket 16,602. Period ≠ conflict |
| casualties | SUPPORTED if present | Unknown bucket 20,677. Keep recorded 0 |
| ocean | DERIVABLE | committed polygons, else named `sea`, else Unknown |
| region | DERIVABLE | lat/lon boxes, labelled derived |
| country | DERIVABLE only as place association | `/places/` 7 hubs or land polygons. Sea wrecks often have no country |
| cause, conflict, disaster category | UNSUPPORTED | show unavailable. Keyword search ≠ fact |
| significance | DERIVABLE for notable/deadliest sets only | |

## Per feature

- **T1:** ship year/period, cls, known casualties, sea, region. Hide or mark unavailable: cause, conflict, disaster category. Country only via `/places/` or labelled derivation.
- **T2:** 4,336 dated rows on the axis; 16,602 undated listed apart. No guessed years. No per-year HTML.
- **T3:** five canonical slugs + notable histories. Mark catalogue vs sourced excerpt vs interpretation.
- **T4:** same field rules. Full index. Unknown deaths never win a comparison.
- **T5:** coords supported. No paid tiles required.
- **T6:** publish known vs unknown splits. Never sum Unknown as 0. Recorded zeros = 20.
- **T7:** questions only from known fields or quoted sourced sentences.
- **T8:** journeys only on supported/derivable facets and existing `/explore/` hubs.

## Index budget

Prototype catalogue index ~411–462 KB gzip. Budget: ≤ 450 KB gzip, lazy-loaded. Do not use `globe-slim.json` or `wrecks_combined.json` as the catalogue census.
