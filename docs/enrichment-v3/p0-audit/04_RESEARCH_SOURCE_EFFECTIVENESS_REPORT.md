# Research Source Effectiveness Report (Cohort P0)

**Auditor:** Agent C (Research Architecture Auditor), independently verified by Reviewer G.

---

## 1. Source Utilization Actuals in Cohort P0 (`n = 98 PASS`)

| Source / Endpoint | Consulted in P0 | Contributed to `PASS` | Status / Finding |
|---|---:|---:|---|
| **Wikipedia (`en.wikipedia.org`)** | 320 (319 ok) | 98 / 98 | Primary workhorse; intro/extract fetches work reliably |
| **Wikidata (`www.wikidata.org`)** | 319 (319 ok) | 98 / 98 | Structured claims work, **but** `P31` (`instance_of`) is never extracted despite docstring & `vessel_identity.py:153` checking it, and 250 KB cap truncates large entities (`Q1997`) |
| **DuckDuckGo HTML (`html.duckduckgo.com`)** | 12 (Step 11 only) | **0 / 98** | **12/12 returned HTTP 202 anti-bot CAPTCHA pages** — and `_http_get()` cached all 12 as `ok: True` for 30 days! |
| **Direct Non-Wikimedia URLs** | 0 | **0 / 98** | 0 non-Wikimedia URLs across all 639 consulted entries |
| **Nominatim (`nominatim.openstreetmap.org`)** | 0 | **0 / 98** | Not triggered (0 missing coords in P0); **bug:** caches transient network errors as `{"found": False}` for 30 days |
| **FreeLLMAPI (`127.0.0.1:31415`)** | 0 | **0 / 98** | Disabled by default (`$0.00`, 0 tokens) |

**Key Takeaway:** Cohort P0 was a **100% Wikimedia-only closed loop** (`98/98 SINGLE_CREDIBLE`, `0/98 CORROBORATED`).

---

## 2. Structural Architecture Weaknesses Identified
1. **`CORROBORATED_CORRECTION` Self-Trigger (`historical_verification.py:253-262, 389-407`):** Counts raw URLs (`len(urls) >= 2`) instead of independent `_publisher_family(url)` values, allowing Wikipedia + its own linked Wikidata item to self-trigger `CORROBORATED_CORRECTION` (confirmed on `mv-sinar-bangun`).
2. **Poisoned HTTP 202 Cache (`source_retrieval.py:128-210`):** `_http_get()` caches any non-raising `2xx` as `ok: True` for 30 days, poisoning all 12 DuckDuckGo CAPTCHA responses.
3. **Cache Key Missing `expect_json` / Canonicalization:** Keyed by raw URL string without canonicalization or content-type separation.
4. **Per-Field Provenance Stripped at Migration:** `passed_records.json` retains full `field_provenance`, but `data/incidents.js` stores only flat fields + `src[]` (acceptable for frontend size, provided migration manifests remain archived per cohort).

---

## 3. Recommended `$0` Free Public Maritime Sources for P1–P3
Replace fragile HTML scraping (`html.duckduckgo.com`) with direct, structured `$0` public APIs & bulk open datasets:
1. **NOAA AWOIS & ENC Wrecks and Obstructions (Tier 1, US waters):** Free ArcGIS FeatureServer REST API & bulk CSV/GeoJSON (`wrecks.nauticalcharts.noaa.gov`).
2. **EMODnet Human Activities — Shipwrecks / Canmore (HES) / Historic England NHLE (Tier 1, UK & Europe):** Free WFS/GeoJSON/CSV bulk downloads with verified coordinates and archival IDs.
3. **Australian National Shipwreck Database — ANSDB (Tier 1, Indo-Pacific):** Free open dataset on `data.gov.au` (~8,000+ wrecks).
4. **Library of Congress — Chronicling America (Tier 1, 1777–1963):** Free JSON API (`chroniclingamerica.loc.gov/search/pages/results/?format=json&andtext=...`).
5. **Naval History & Heritage Command (DANFS) & Royal Museums Greenwich / IWM (Tier 1):** Structured naval/museum archives.
6. **Internet Archive & Lloyd's Register Foundation HEC (Tier 1–2):** Free JSON search API (`archive.org/advancedsearch.php?output=json`).
7. **OpenAlex / Crossref (Tier 2, Maritime Archaeology):** Free no-key JSON APIs (`api.openalex.org`, `api.crossref.org`).
