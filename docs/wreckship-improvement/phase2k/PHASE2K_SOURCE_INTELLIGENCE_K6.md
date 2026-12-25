# Phase 2K Source Intelligence Audit (K6)

**Role:** K6 — Source Intelligence Auditor  
**Scope:** Read-only offline audit of source discovery, classification, ranking, reliability/provenance signals, coverage gaps, and reproducibility (`NO LLM CALLS`, `NO LIVE API`, no production code modified).  
**Date:** 2026-12-24

---

## 1. Executive Summary

- **No source-ranking engine exists.** Across all 19 Python scripts in `scripts/` and `scripts/llm/`, URLs inside a record's `src` array are never ranked or prioritized by authority, provenance tier, or primary-vs-secondary status. `scripts/source_quality.py` is standalone and is **not imported by any production script** (imported only by `tests/test_source_quality.py:20`).
- **Primary vs. secondary handling is flat and unexercised.** `classify_source()` defines a `primary` class (`scripts/source_quality.py:66-79`), but `assess_support()` treats `primary` and `secondary` identically (`scripts/source_quality.py:214-215`), and **0 of 20,930 catalogue records** contain a `primary` source URL (`class_distribution["primary"] == 0`). Meanwhile `scripts/quality_score.py:262-274` misnames its Wikidata/Wikipedia check `primary_domain` and marks all 17,566 sourced records `has_human_readable_source: True` (including bare Wikidata Q-IDs).
- **Massive generic-source and zero-source coverage gaps.** Of 20,930 catalogue records (`data/incidents.js` and `dist/data/shards/wrecks-*.json`), **3,364 (16.1%) have zero sources**, **16,697 (79.8%) have 1 source** (16,449 of which are Wikidata Q-IDs only), and only **869 (4.2%) have ≥2 sources**. In addition, two raw CSVs (`data/raw/shipwrecks_international.csv`, `data/raw/wreck-data-collector.csv`) are actually MediaWiki HTML pages, and `data/emodnet_all.json`'s 2,049 `src: ["EMODnet"]` tags are non-HTTP strings stripped to `[]` by `safe_http_url()` (`scripts/ingest_incidents.py:113-124`).
- **Offline determinism holds almost everywhere, with one set-order bug.** `tests/test_source_quality.py` (15/15), `tests/test_provenance.py` (13/13), `tests/test_evidence.py` (32/32), and `tests/test_quality_gate.py` (50/50) all pass offline, and `python3 scripts/source_quality.py --json` is bit-for-bit reproducible. However, `assess_provenance()` (`scripts/llm/provenance.py:161,176-179`) iterates over an unsorted `set` (`evidence_urls_normalized`) to pick `cited_valid_url`, making the selected `url` non-deterministic across `PYTHONHASHSEED` values when an evidence string cites ≥2 valid URLs.

---

## 2. Inspection of Source-Quality & Ranking Logic

### 2.1 Offline Test Verification
All offline verification suites were executed directly in this session:
- `python3 tests/test_source_quality.py` — **15 passed, 0 failed** (`0.078s`), covering `classify_source`, `assess_support`, and `bucket_report`.
- `python3 tests/test_provenance.py` — **13 passed, 0 failed**.
- `python3 tests/test_evidence.py` — **32 passed, 0 failed**.
- `python3 tests/test_quality_gate.py` — **50 passed, 0 failed**.

### 2.2 What Exists vs. What Is Missing in Source Ranking

| Module | Function / Lines | What It Actually Computes | Ranking Behavior / Gap |
|---|---|---|---|
| `scripts/source_quality.py` | `classify_source` (`L106-153`), `assess_support` (`L178-224`), `bucket_report` (`L234-312`) | 5-class URL classifier (`wikidata`, `aggregator`, `primary`, `secondary`, `unknown`), 4-level URL-token/capability support check (`supported`, `plausible`, `unverifiable`, `contradicted`), and cross-record concentration flags (`generic_buckets` where `records_backed >= 3`). | **No ranking.** Classifies URLs individually; never orders `record["src"]` by authority. Not imported by `enrich_pilot.py`, `provenance.py`, `evidence.py`, `quality_gate.py`, or `quality_score.py`. |
| `scripts/quality_score.py` | `compute_source_quality` (`L244-290`) | Computes `url_count`, `primary_domain`, `has_human_readable_source`, and `score` (`0 -> 0.0`, `1 -> 0.5`, `2 -> 0.7`, `>=3 -> 0.9` at `L276-283`), weighted at `0.15` of overall score (`L343`). | **Count-only scoring.** A record with 2 Wikipedia `List_of_*` URLs scores `0.7`, outscoring a record with 1 `.gov` primary archive (`0.5`). `L271-274` uses `"wikipedia" in str(s).lower() or "pdf" not in str(s).lower()`, returning `has_human_readable_source: True` for every Wikidata Q-item URL. |
| `scripts/generate_shards.py` & `scripts/generate_wreck_pages.py` | `score(rec)` (`generate_shards.py:78-97`, `generate_wreck_pages.py:121-140`), `pick_top` (`generate_wreck_pages.py:165-210`) | Ranks **wreck records** (not sources) for slug-dedup winners and top SEO pages. Adds `+35 + min(len(src), 3)*5` for non-empty `src` and `+25` if any URL contains `"wikipedia.org"`. | **No source-class discrimination.** A `List_of_shipwrecks_of_Africa` aggregator gets the exact same `+25` Wikipedia bonus as a dedicated ship article; `src[:6]` is rendered in input list order (`generate_wreck_pages.py:403-412`), and `sameAs` (`L436-439`) picks the first `wikipedia.org/wiki/` URL even if it is a `List_of_*` page. |
| `scripts/ingest_incidents.py` & `scripts/wikipedia_shipwrecks.py` | `normalize_record` (`ingest_incidents.py:173-178`), `_wikidata_binding_to_row` (`L283-312`), `parse_year_list` (`wikipedia_shipwrecks.py:318-354`) | Wikidata puts `[article, item]` (`ingest_incidents.py:293`); Wikipedia puts extracted `<ref>` URLs followed by `List_of_shipwrecks_in_YYYY` (`wikipedia_shipwrecks.py:334-340`), truncated to `src[:8]`. | **Discovery-order only.** No deduplication across mirrors, no authority ranking, and `safe_http_url()` (`ingest_incidents.py:113-124`) silently drops non-URL source labels (e.g., `"EMODnet"`). |
| `scripts/llm/provenance.py` & `scripts/llm/evidence.py` & `scripts/quality_gate.py` | `assess_provenance` (`provenance.py:89-243`), `audit_evidence` (`evidence.py:300-677`), `evaluate_enrichment` (`quality_gate.py:121-298`) | `assess_provenance` assigns `trust_level = 2` if any URL in `evidence` matches `record["src"]` or `sources_consulted`; `audit_evidence` marks URL-citing evidence `"verified"` (`evidence.py:482-483`). | **Source-class blind.** Citing a bare Wikidata Q-item or `List_of_shipwrecks_of_Africa` gets the exact same `trust_level = 2` and `"verified"` classification as citing a primary government wreck survey. |

---

## 3. Primary vs. Secondary Source Handling

### 3.1 Classification Rules (`scripts/source_quality.py`)
`classify_source()` (`scripts/source_quality.py:106-153`) applies four ordered stages:
1. **Wikidata (`L116-120`):** `host.endswith("wikidata.org")` and `/(wiki|entity)/Q\d+` → `"wikidata"`.
2. **Wikipedia (`L122-133`):** `host.endswith("wikipedia.org")` — if `/wiki/<title>` matches `_WIKI_LIST_TITLE` (`List_of`, `Index_of`, `Timeline`, `Chronology`, `L54-58`) → `"aggregator"`; else non-empty `<title>` → `"secondary"`.
3. **Host rules (`L66-92`, `L135-148`):**
   - `primary`: `.gov`/`.mil`/`.int`/`.agency` (optional `.xx`), `gov.uk`, `mod.uk`, `.museum` or `\bmuseum\b` in host, and `^canmore(\.[a-z]{2,3}){0,2}$`.
   - `aggregator`: `shipwrecklog.(com|net)`, `marinetraffic.com`, `vesseltracker.com`.
   - `secondary`: `news.*` prefix and a hardcoded 14-domain list (`bbc.co.uk`, `bbc.com`, `reuters.com`, `apnews.com`, `msn.com`, `independent.co.uk`, `kyivpost.com`, `laodong.vn`, `nbcrightnow.com`, `wcvb.com`, `bangkokpost.com`, `arubatoday.com`, `fishingnews.co.uk`, `maritime-executive.com`, `balticshipping.com`).
4. **Fallback (`L150-153`):** `"unknown"`.

### 3.2 Concrete Implementation Defects
1. **Primary and secondary are collapsed in capability scoring (`scripts/source_quality.py:214-215`):**
   ```python
   if cls in ("primary", "secondary"):
       return "plausible"
   ```
   `assess_support()` gives no higher support tier, tie-break priority, or field restriction difference between a primary archive and a secondary news/Wikipedia article.
2. **Canmore regex misses real Canmore hosts (`scripts/source_quality.py:78`):**
   `r"^canmore(\.[a-z]{2,3}){0,2}$"` fails on `https://www.canmore.org.uk/site/289544` (because of `www.` against `^`) and on `https://canmore.scot/site/123` (4-letter TLD `.scot`). Both classify as `"unknown"`.
3. **Fragile reason-string dispatch (`scripts/source_quality.py:138-147`):**
   Instead of storing `(pattern, cls, reason)` in `_HOST_RULES`, lines `138-147` infer `cls` by checking `reason.startswith(("government", "UK government", ...))` and `"registry" in reason or "log" in reason`. Adding a primary rule whose description does not start with those exact words will silently misclassify it as `"secondary"`.
4. **Misleading `primary_domain` in `scripts/quality_score.py:261-269`:**
   `compute_source_quality()` checks `"wikidata.org"` first, then `"wikipedia.org"`, and leaves `primary_domain = None` for all other domains (including `.gov`, `shipwrecklog.com`, `bbc.co.uk`, `nsri.org.za`). In `data/quality/records.json`, `primary_domain` is `"wikidata.org"` for 17,239 records, `"wikipedia.org"` for 327 records, and `None` for 3,364 records.
5. **Valid maritime rescue domain falls through to `unknown`:**
   `https://www.nsri.org.za/2026/01/21-fishermen-saved-after-their-vessel-caught-fire/` (record `Silver Dorado` in `data/incidents.js`) is the sole `unknown` URL in the entire 20,930-record catalogue (`scripts/source_quality.py:150-153`).

---

## 4. Source Reliability & Provenance Signals Available Offline

### 4.1 Signals Truly Available Offline
1. **URL-pattern class & capability matrix (`scripts/source_quality.py:106-224`):**
   - Classifies URL into `primary`, `secondary`, `aggregator`, `wikidata`, `unknown`.
   - `assess_support()` returns `"contradicted"` when a date field's 4-digit year conflicts with a 4-digit year in the URL path (`L191-197`), `"supported"` when ≥2 significant name tokens (or 1 for single-token names) or matching 4-digit years appear in the URL path (`L201-211`), `"plausible"` for capable classes, and `"unverifiable"` when an `aggregator` is cited for `casualties`/`detail` or `wikidata` is cited for `detail` (`L214-224`).
2. **Cross-record generic-bucket detection (`scripts/source_quality.py:234-312`):**
   - Counts `zero_source_records`, `single_source_records`, `multi_source_records`, per-URL `records_backed >= generic_threshold`, and `single_source_on_generic_records`.
3. **Offline provenance trust levels `0..2` (`scripts/llm/provenance.py:89-243`):**
   - `trust_level = 0`: no evidence (`L214-217`).
   - `trust_level = 1`: input-field anchor (`_has_input_anchor`, `L56-86`) or unverified model claim (`L203-213`).
   - `trust_level = 2`: evidence cites a well-formed `http(s)` URL present in normalized `record["src"]` or `sources_consulted` (`L194-202`).
   - `verify_source_content(..., fetch=None)` (`L246-272`) honestly returns `trust_level = 2`, `verified = False`, `reason = "retrieval_not_performed"`.
4. **Offline evidence integrity checks (`scripts/llm/evidence.py:300-677`):**
   - Detects `fabricated_citation` (URL in `sources_consulted` or `evidence` absent from `record["src"]`, `L353-396`), `endorsed_perturbed_value` (`L446-468`), `contradictory_evidence` (`L470-489,520-544`), `unrelated_quotation` (`L550-559`), `semantic_judgment_unsupported` (`L565-573`), `numeric_date_mismatch` (`L579-587`), `evidence_knowledge_bleed` (`L603-618`), `unsubstantiated_value` (`L622-629`), and optional `cross_record_copy` (`L401-428`).
5. **Severity-driven quality gate (`scripts/quality_gate.py:121-298`):**
   - Produces `REJECTED` / `QUARANTINED` / `APPROVED_FOR_HUMAN_REVIEW` and advisory `scores` (`factual_confidence`, `provenance_quality`, `evidence_support`, `overall`).
6. **Catalogue count-based source score (`scripts/quality_score.py:244-290`):**
   - Stored in `data/quality/records.json` (`20,930` records).

### 4.2 What Is Blocked Without a Live API / Network
- **BLOCKED: no live source** — HTTP retrieval (`fetch`) in `scripts/llm/provenance.py:246-384` to verify URL liveness (200 vs 404/redirect/paywall), capture `retrieved_at` / `source_hash`, and reach `trust_level` 3 or 4.
- **BLOCKED: no live source** — Content verification of non-URL-visible claims (e.g., whether `https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff` states `1945-01-30` vs `1945-01-31`, or what casualty/vessel-type/location facts exist inside Wikidata Q-items or Wikipedia articles; `scripts/source_quality.py:181-185,202-224`).
- **BLOCKED: no live source** — Live source discovery via Wikidata SPARQL (`scripts/ingest_incidents.py:309-396`), Wikipedia MediaWiki API (`scripts/wikipedia_shipwrecks.py:217-227`), and Nominatim geocoding (`scripts/wikipedia_shipwrecks.py:184-214`).
- **BLOCKED: no live source** — Live LLM enrichment execution (`scripts/enrich_pilot.py:362-430`, `scripts/llm/freellmapi.py`).

---

## 5. Source Coverage Gaps (Catalogue & Data Metadata Audit)

### 5.1 Full Catalogue (`data/incidents.js` & `dist/data/shards/wrecks-*.json`, `n = 20,930`)
Running `scripts/source_quality.py:bucket_report()` across all 20,930 shard records (verified identical counts in `data/incidents.js` via `node scripts/incidents_io.mjs load`):

| Metric | Count | Share of 20,930 |
|---|---:|---:|
| Zero-source records (`src == []`) | 3,364 | 16.1% |
| Single-source records (`len(src) == 1`) | 16,697 | 79.8% |
| Multi-source records (`len(src) >= 2`) | 869 | 4.2% |
| Total `src` entries / Distinct URLs | 18,445 / 18,189 | — |
| Records on generic classes (`wikidata ∪ aggregator`) | 17,495 | 83.6% |
| Single-source on generic class | 16,626 | 79.4% |
| Records with ≥1 `primary` source | **0** | **0.0%** |
| Records with ≥1 `secondary` source | 903 | 4.3% |
| Records backed **only** by `wikidata` Q-items | 16,449 | 78.6% |
| Records backed **only** by `aggregator` pages | 213 | 1.0% |

**Distinct URL class distribution (`18,189` distinct URLs across `20` distinct hosts):**
- `wikidata`: **17,239** (`www.wikidata.org`, 100% 1:1 per record)
- `secondary`: **898** (`en.wikipedia.org` non-list articles + news/trade domains: `news.laodong.vn` ×5, `bbc.co.uk` ×3, `reuters.com` ×1, `independent.co.uk` ×1, `balticshipping.com` ×1, `apnews.com` ×1, `kyivpost.com` ×1, `arubatoday.com` ×1, `nbcrightnow.com` ×1, `wcvb.com` ×1, `maritime-executive.com` ×1, `fishingnews.co.uk` ×1, `bangkokpost.com` ×1, `msn.com` ×1)
- `aggregator`: **51** (Wikipedia `List_of_*` pages + `shipwrecklog.com` ×34, `www.marinetraffic.com` ×7, `www.vesseltracker.com` ×2)
- `primary`: **0**
- `unknown`: **1** (`https://www.nsri.org.za/2026/01/21-fishermen-saved-after-their-vessel-caught-fire/` on `Silver Dorado`)

**Top generic aggregator buckets (`bucket_report`, `records_backed >= 3`):**
1. `https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa` — **78 records**
2. `https://en.wikipedia.org/wiki/List_of_shipwrecks_in_2026` — **54 records**
3. `https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_World_War_II` — **38 records**
4. `https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_World_War_I` — **22 records**
5. `https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_the_21st_century` — **19 records**
6. `https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_the_19th_century` — **14 records**
7. `https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_Bangladesh` — **11 records**
8. `https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_the_20th_century` — **9 records**
9. `https://en.wikipedia.org/wiki/List_of_Indian_Naval_accidents` — **7 records**
10. `https://en.wikipedia.org/wiki/List_of_accidents_and_disasters_by_death_toll#Peacetime_maritime` — **6 records**

### 5.2 Where Source Lists Are Thin or Missing (By Slice & Data File)
1. **Canmore stubs (`6,874` records in `data/incidents.js`):** All 6,874 carry `Unnamed Shipwreck - Canmore <ID>` or Canmore-named entries with `date: "Unknown"`, `deaths: "Unknown"`, generic `desc: "shipwreck off the Scottish coast"`, and **only a single `http://www.wikidata.org/entity/Q...` URL** (0 direct `canmore.org.uk` primary URLs).
2. **Dated 1900–1999 records (`3,364` zero-source records):**
   - `1900–1945`: **1,693** zero-source records (out of 2,256).
   - `1946–1999`: **1,255** zero-source records (out of 1,333).
   - `2000+`: **341** zero-source records (out of 469).
   - `<1900`: **43** zero-source records (out of 232).
   - `unknown_date`: **32** zero-source records, plus **16,297** `single_wikidata` records (out of 16,640).
   - Nearly all zero-source records are `cls == "cargo"` (**3,347** zero-src; plus `ferry` **10**, `military` **7**), and **3,139 of 3,364** have `precision == "exact"` and `3,345` have `len(desc) >= 40` — consistent with `add_chronological.py:85` and `add_from_csv.py:67` hardcoding `src: []` on import!
3. **`data/raw/` CSVs are corrupted with HTML (`data/processed/download_metadata.json`):**
   - `data/raw/shipwrecks_international.csv` and `data/raw/wreck-data-collector.csv` both report `910` rows in `download_metadata.json:4-7`, but actually contain Wikipedia HTML (`<!DOCTYPE html>...`) with no CSV columns or source URLs.
4. **EMODnet provenance lost on ingest (`data/emodnet_all.json`, `data/emodnet-1900s.json`):**
   - `data/emodnet_all.json` has `2,049` records with `src: ["EMODnet"]`. `scripts/ingest_incidents.py:113-124` (`safe_http_url`) strips non-`http(s)` strings, leaving matched records without source URLs (`32` of `127` name-matched records in `data/incidents.js` have `src == []`).
5. **Pre-Wikidata curated datasets are mostly unsourced:**
   - `data/incidents_curated.json`: `401 / 3,768` (10.6%) have `src`.
   - `data/wrecks_combined.json`: `2,241 / 5,603` (40.0%) have `src`.
   - `data/on-this-day.json`: keys `['name', 'date', 'cls', 'deaths', 'sea', 'desc', 'lat', 'lon']` — no `src` field at all.
   - `data/incoming/wikidata_import_*.json` (3 files, `17,843` records each): `16,951` single-source (`www.wikidata.org`), `892` multi-source (`www.wikidata.org` + `en.wikipedia.org`).
6. **Legacy pilot enrichments in `data/enrichments/pilot/`:**
   - The 20 existing `<slug>.json` artifacts have `provenance_summary: None` and `quality_gate: None` (pre-Phase 2G format), and `data/enrichments/pilot/pilot_results.json` currently holds 3 dry-run/skipped entries (`pv-1`).

---

## 6. Offline Determinism & Reproducibility

| Component | Deterministic Offline? | Evidence / Mechanism |
|---|---|---|
| `scripts/source_quality.py` (`classify_source`, `assess_support`, `bucket_report`, CLI) | **Yes** | Pure stdlib regex/dict logic; `bucket_report` sorts `generic_buckets` by `(-len(backing[x]), x)` (`L272`) and preserves `src` order via `dict.fromkeys` (`L264`); CLI uses fixed `random.Random(seed=20261222)` (`L345,361`). Verified via `diff -u` of two consecutive `python3 scripts/source_quality.py --json` runs (zero diff). |
| `scripts/quality_score.py` | **Yes** | Sorts output by `"id"` (`L387`) with no per-record timestamps (`L392`); `data/quality/records.json` parses cleanly (`20,930` records). |
| `scripts/generate_shards.py` | **Yes** | `score(rec)` and `build_related()` (`L180-250`) use deterministic sort keys and Python's stable Timsort over fixed catalogue order. |
| `scripts/llm/evidence.py` | **Yes** | `_contains_url` iterates `sorted(url_set)` (`L259`); all regex/phrase checks are deterministic. |
| `scripts/quality_gate.py` | **Yes** | Pure deterministic rule/score computation (`L121-298`). |
| `scripts/llm/provenance.py` (`assess_provenance`) | **Partial — Set-order non-determinism** | `evidence_urls_normalized` is a `set()` (`L161`), and `L176-179` runs `for u in evidence_urls_normalized: if u in all_valid_urls: cited_valid_url = u; break`. If an evidence string cites ≥2 valid URLs, `url` in the output depends on `PYTHONHASHSEED`. Also `verify_source_content` embeds wall-clock `datetime.now(timezone.utc)` (`L279,289,299,308`). |
| `scripts/enrich_pilot.py` (with `--dry-run`) | **Yes (without LLM)** | Deterministic prompt construction and `sha256` input field hashing (`scripts/llm/prompts.py:130-133`), though `pilot_results.json` / `REVIEW_SHEET.md` timestamps vary (`_utcnow_iso()`). Live LLM calls and live source discovery (`ingest_incidents.py auto` / `from-wikidata`) are **BLOCKED: no live source**. |
