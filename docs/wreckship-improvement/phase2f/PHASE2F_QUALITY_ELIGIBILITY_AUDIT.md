# Phase 2F — Quality Scorer & Pilot Eligibility Audit

**Scope:** READ-ONLY audit of the WRECKSHIP quality scorer (`scripts/quality_score.py`) and the 20-record enrichment pilot (`scripts/enrich_pilot.py`, `PILOT_SLUGS`).
**Branch:** `phase2/security-and-ai-readiness` @ `e0b4b0ee`.
**Evidence:** `data/quality/records.json` (20,930 records), `data/quality/index.json`, `data/incidents.js` (via `scripts/incidents_io.mjs load`).
**Date:** 2026-12-20.

---

## Executive Summary

1. **No quality gate exists.** `enrich_pilot.py` never reads `data/quality/`. The only reference to `quality` in the pilot runner is the constant `QUALITY_DIR = ROOT / "data" / "quality"` (line 31), which is **never used**. Eligibility is therefore implicit and hard-coded as the fixed 20 `PILOT_SLUGS` — not quality-driven. **None of the 20 pilot records are excluded by a quality threshold, because no threshold is consulted.** (Confirmed — no gate.)

2. **The scorer's id system does NOT address the pilot's slugs for 7 of 20 records.** The pilot writes `id: "wsk-<pilot_slug>"` (line 411), while the scorer writes `id: "wsk-<slugify_name(name)>"` (line 378). These disagree whenever `slugify_name` adds a ship prefix (`RMS`, `SS`, `HMS`, `INS`, `USS`) or collapses a ` - ` separator into triple dashes. Details in the ID-mapping table.

3. **`slugify_name`'s Canmore branch is dead code and produces triple-dash ids.** `slugify_name` (lines 272-285) special-cases names containing `"Canmore"` and, *only when the name splits into ≥3 parts on `" - "`*, returns `unnamed-shipwreck-canmore-<last>`. Across all 6,874 Canmore-named records, **zero** split into ≥3 parts (all are `"X - Canmore NNN"` = 2 parts), so the branch never fires. The fallback `name.lower().replace(" ", "-").replace(":", "")` yields **triple-dash** ids (`wsk-unnamed-shipwreck---canmore-289544`), while the pilot uses **single-dash** slugs (`unnamed-shipwreck-canmore-289544`). These can never match.

4. **63 duplicate ids in `records.json`.** 20,930 ids but only 20,867 unique → 63 duplicates (each a distinct collision). Causes are case-normalisation and punctuation/separator differences (`Glenlyon` vs `"Glenlyon"`, `Come On` vs `Come-On`, `Hopper No 13` vs `Hopper No. 13`, `Prestige` ×2, `Moskva` ×2, `HMHS Britannic` ×2, etc.). Two of these collide on pilot-targeted vessels: `wsk-wilhelm-gustloff` (2×) and `wsk-uss-juneau` (2×). This is a real defect: the id is not a unique key.

5. **`D=0` is an empirical result, not guaranteed by the formula.** The formula *can* yield <0.2 (e.g. `0.25*0.4 + 0.25*0.0 + 0.15*0.5 + 0.15*0.0 + 0.20*0.0 = 0.175`), but the actual minimum across all 20,930 records is **0.34** (`wsk-birgo`). No record in the current catalogue scores below 0.2. The generic Canmore stubs score **0.455**, comfortably above the C/D boundary — see arithmetic below.

6. **A separate, more severe defect in the pilot runner:** `find_record_by_slug` (lines 126-134) uses loose substring matching (`slug in name.lower() or name.lower() in slug`), so it resolves **12 of 20 slugs to the WRONG record** (e.g. `royal-oak` → `"Al"`, `empress-of-ireland` → `"Empress"`, all 5 Canmore slugs → `"Unnamed"`, `gulland-t239` → `"A"`, `lexington` → `"USS Lexington"`). This is outside the strict quality-gate question but is the single largest threat to pilot correctness and must be flagged.

---

## Per-Slug Quality Table (20 rows)

Scorer id = `"wsk-" + slugify_name(intended name)` as stored in `data/quality/records.json`.
"Runner-resolved" = the record `find_record_by_slug` actually returns for that slug (first match).

| # | Pilot slug | Scorer id (in records.json) | Score | Tier | Scorer id matches pilot slug? | Runner resolves correct record? |
|---|-----------|------------------------------|-------|------|-------------------------------|--------------------------------|
| 1 | `titanic` | `wsk-titanic` | 0.585 | B | ✅ yes | ⚠️ first match `RMS Titanic` (OK, but 8 substring hits incl. `ni`, `I`, `Ita`) |
| 2 | `wilhelm-gustloff` | `wsk-wilhelm-gustloff` | 0.765 | B | ✅ yes | ⚠️ `Wilhelm Gustloff` (OK; id itself duplicated 2×) |
| 3 | `royal-oak` | `wsk-royal-oak` | 0.455 | C | ✅ yes | ❌ **`Al`** (wrong) |
| 4 | `empress-of-ireland` | `wsk-rms-empress-of-ireland` | 0.845 | A | ❌ **no** (scorer adds `rms-`) | ❌ **`Empress`** (wrong) |
| 5 | `unnamed-shipwreck-canmore-289544` | `wsk-unnamed-shipwreck---canmore-289544` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 6 | `unnamed-shipwreck-canmore-289542` | `wsk-unnamed-shipwreck---canmore-289542` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 7 | `unnamed-shipwreck-canmore-289540` | `wsk-unnamed-shipwreck---canmore-289540` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 8 | `unnamed-shipwreck-canmore-289539` | `wsk-unnamed-shipwreck---canmore-289539` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 9 | `unnamed-shipwreck-canmore-289528` | `wsk-unnamed-shipwreck---canmore-289528` | 0.455 | C | ❌ **no** (triple dash) | ❌ **`Unnamed`** (wrong) |
| 10 | `globe-star-ship` | `wsk-globe-star-ship` | 0.495 | C | ✅ yes | ❌ **`Star`** (wrong) |
| 11 | `katina-p` | `wsk-katina-p` | 0.495 | C | ✅ yes | ✅ `Katina P` (OK) |
| 12 | `sunny-south-clipper` | `wsk-sunny-south-clipper` | 0.445 | C | ✅ yes | ❌ **`H`** (wrong) |
| 13 | `gulland-t239` | `wsk-hms-gulland-t239` | 0.495 | C | ❌ **no** (scorer adds `hms-`) | ❌ **`A`** (wrong) |
| 14 | `cyclops` | `wsk-cyclops` | 0.455 | C | ✅ yes | ⚠️ `SS Cyclops` (ambiguous: 7 hits incl. 2 Canmore) |
| 15 | `laconia` | `wsk-rms-laconia` | 0.680 | B | ❌ **no** (scorer adds `rms-`) | ⚠️ `RMS Laconia` (OK record, id mismatch) |
| 16 | `caribou` | `wsk-ss-caribou` | 0.680 | B | ❌ **no** (scorer adds `ss-`) | ⚠️ `SS Caribou` (OK record, id mismatch) |
| 17 | `juneau` | `wsk-uss-juneau` | 0.640 | B | ❌ **no** (scorer adds `uss-`) | ✅ `USS Juneau` (OK; id duplicated 2×) |
| 18 | `khukri` | `wsk-ins-khukri` | 0.630 | B | ❌ **no** (scorer adds `ins-`) | ✅ `INS Khukri` (OK) |
| 19 | `dorsetshire` | `wsk-hms-dorsetshire` | 0.505 | B | ❌ **no** (scorer adds `hms-`) | ✅ `HMS Dorsetshire` (OK) |
| 20 | `lexington` | `wsk-lexington` | 0.455 | C | ✅ yes | ❌ **`USS Lexington`** (wrong; intended `Lexington`, Unknown date, wikidata) |

**Distribution of the 20 pilot records by scorer tier:**
- A = 1 (`empress-of-ireland`, 0.845)
- B = 7 (`titanic`, `wilhelm-gustloff`, `laconia`, `caribou`, `juneau`, `khukri`, `dorsetshire`)
- C = 12 (rest)
- D = 0

**Scorer-id / pilot-slug agreement:** 11 of 20 match exactly; **9 mismatch** (4 prefix mismatches, 5 Canmore triple-dash mismatches).

---

## ID-Mapping Defect Analysis

### 4a. Prefix mismatch (scorer adds ship-class prefix)

`slugify_name` does not strip standard ship-prefix tokens. For records whose catalogue name is `"RMS Laconia"`, the slug is `rms-laconia`, so the scorer id is `wsk-rms-laconia`. The pilot hard-codes `laconia` and writes `wsk-laconia`. **These are different ids for the same wreck.**

| Pilot slug | Pilot id | Scorer id | Name |
|---|---|---|---|
| `empress-of-ireland` | `wsk-empress-of-ireland` | `wsk-rms-empress-of-ireland` | RMS Empress of Ireland |
| `laconia` | `wsk-laconia` | `wsk-rms-laconia` | RMS Laconia |
| `caribou` | `wsk-ss-caribou` | `wsk-ss-caribou`... (pilot `caribou`) | SS Caribou |
| `juneau` | `wsk-juneau` | `wsk-uss-juneau` | USS Juneau |
| `khukri` | `wsk-khukri` | `wsk-ins-khukri` | INS Khukri |
| `dorsetshire` | `wsk-dorsetshire` | `wsk-hms-dorsetshire` | HMS Dorsetshire |
| `gulland-t239` | `wsk-gulland-t239` | `wsk-hms-gulland-t239` | HMS Gulland (T239) |

(Also affects the wider catalogue: `wsk-hms-coventry`, `wsk-hms-prince-of-wales`, `wsk-hmhs-britannic`, etc. are all prefix-derived, and each of those is *also* a duplicate id.)

### 4b. Canmore triple-dash mismatch (the key deliverable)

The pilot's 5 Canmore slugs are single-dash: `unnamed-shipwreck-canmore-289544` (…`289542`, `289540`, `289539`, `289528`).

`slugify_name("Unnamed Shipwreck - Canmore 289544")`:
- `"Canmore" in name` → `parts = name.split(" - ")` → `["Unnamed Shipwreck", "Canmore 289544"]` → **`len(parts) == 2`, not ≥3** → the `unnamed-shipwreck-canmore-<last>` branch is skipped.
- Falls through to `name.lower().replace(" ", "-").replace(":", "")` = `unnamed-shipwreck---canmore-289544` (**triple dash**, from `space-dash-space`).

Result: the scorer id `wsk-unnamed-shipwreck---canmore-289544` **cannot equal** the pilot slug `unnamed-shipwreck-canmore-289544`. The pilot's Canmore bucket can never be looked up in `data/quality/records.json` by id.

I confirmed across all 6,874 Canmore-named records: **0** have ≥3 `" - "` parts, so the `unnamed-shipwreck-canmore-NNN` branch is **never** taken. Of these, 3,534 got the triple-dash `unnamed-shipwreck---canmore-NNN` form and 3,340 got other triple-dash `X---canmore-NNN` forms (e.g. `wsk-abeona---canmore-221576`).

### 4c. Duplicate ids (collision defect)

`records.json` has **20,930 ids but 20,867 unique** → **63 duplicate ids** (63 excess records). All 63 are 2-way collisions. Representative pairs:

- `wsk-glenlyon`: `"Glenlyon"` + `"\"Glenlyon\""` (quote stripping)
- `wsk-come-on`: `Come On` + `Come-On` (space vs hyphen)
- `wsk-hopper-no-13`: `Hopper No 13` + `Hopper No. 13` (period)
- `wsk-copinsay-north-sea`: `Copinsay North Sea` + `Copinsay, North Sea` (comma)
- `wsk-caledonia-possibly`: `Caledonia [Possibly]` + `Caledonia (Possibly)` (bracket vs paren)
- `wsk-brothers-increase`: `Brother'S Increase` + `Brothers Increase` (apostrophe)
- `wsk-prestige`, `wsk-moskva`, `wsk-hmhs-britannic`, `wsk-hms-coventry`, `wsk-hms-prince-of-wales`, `wsk-herald-of-free-enterprise`, `wsk-mv-bukoba`, `wsk-htms-sukhothai`, `wsk-admiral-nakhimov`, `wsk-ara-general-belgrano`, `wsk-al-salam-boccaccio-98`, `wsk-dongfang-zhi-xing`, `wsk-gustaf-e-reuter`, `wsk-may-flower`, `wsk-norsemans-bride`, `wsk-peep-o-day`, `wsk-pilot-boat-no-2`, `wsk-rose-in-june`, `wsk-ruby-possibly`, `wsk-scotia-possibly`, `wsk-forget-me-not`, `wsk-gold-digger`, `wsk-barge-no-3`, `wsk-no-2`, `wsk-no-4`, `wsk-inter-nos`, `wsk-johns`, `wsk-ouse-hopper-no-5`, `wsk-mv-explorer`, `wsk-mv-spice-islander-i`, `wsk-craig-gowan`, `wsk-coplands-dock` — each duplicated.

**Pilot-relevant duplicates:** `wsk-wilhelm-gustloff` (2×) and `wsk-uss-juneau` (2×). The catalogue genuinely contains two `"USS Juneau"` records (`1942-11-13` and `13 November 1942`) and two `"Wilhelm Gustloff"` records — they are distinct records that collapse to one id. **The id is not a unique key.**

---

## D=0 Verification

### Formula (quality_score.py lines 340-355)

```
overall = 0.25*coord + 0.25*date + 0.15*cls + 0.15*src + 0.20*desc
tier: >=0.8 A, >=0.5 B, >=0.2 C, else D
```

### Canmore stub arithmetic (the 5 pilot Canmore records)

Each of `wsk-unnamed-shipwreck---canmore-289544/289542/289540/289539/289528` has components: coord `0.9` (6-decimal exact), date `0.0` (Unknown), cls `0.9` (`cargo`), src `0.5` (1 wikidata URL), desc `0.1` (32-char generic `"shipwreck off the Scottish coast"`).

```
0.25*0.9 + 0.25*0.0 + 0.15*0.9 + 0.15*0.5 + 0.20*0.1
= 0.225 + 0.000 + 0.135 + 0.075 + 0.020
= 0.455   → tier C
```

0.455 ≥ 0.2, so the generic Canmore stubs are **firmly C-tier, never D**. Confirmed against stored scores (all 5 = 0.455, C).

### Lowest-scoring record in the catalogue

`wsk-birgo`: coord `0.4` (1 decimal), date `0.0` (Unknown), cls `0.5` (`cargo_merchant` → "inferred"), src `0.7` (2 URLs), desc `0.3` (42 chars).

```
0.25*0.4 + 0.25*0.0 + 0.15*0.5 + 0.15*0.7 + 0.20*0.3
= 0.100 + 0.000 + 0.075 + 0.105 + 0.060
= 0.340   → tier C
```

**Minimum overall score across all 20,930 records = 0.34.** Zero records fall below 0.2, so `D=0` is correct for the *current* catalogue.

### Why D=0 is empirical, not structural

The formula is capable of producing D. Counter-example achievable with valid field values:

```
0.25*0.4 + 0.25*0.0 + 0.15*0.5 + 0.15*0.0 + 0.20*0.0 = 0.175  (< 0.2 → D)
```

i.e. coords present but coarse (1 decimal), date Unknown, inferred class (`cls` not in the 12-item taxonomy, e.g. `cargo_merchant`), no sources, and empty description. Such a record is plausible (low-precision coords + no src + empty desc) but **does not occur** in the current 20,930-record catalogue. So `D=0` is a **data-dependent observation, not a guarantee** — a future ingestion batch could introduce D-tier records. The `compute_verification_status` function (lines 262-269) is also suspect: its `>=0.8 → machine_consistent`, else `unverified` — the `>=0.5` branch is dead (both return `"unverified"`).

---

## Recommendations

1. **Fix the id system first.** Make `slugify_name` produce ids that match the pilot slugs, and make the id a true unique key:
   - Strip standard ship prefixes (`RMS`, `SS`, `HMS`, `HMT`, `INS`, `USS`, `HMHS`, `MV`, `HTMS`, `SV`, `MV` etc.) consistently, **or** adopt the catalogue's canonical slug as the single source of truth.
   - Fix the Canmore branch: handle the 2-part `"X - Canmore NNN"` case (and the `" - "` → `"---"` collapse). Either special-case `"Canmore"` at any part count and emit `unnamed-shipwreck-canmore-<id>`, or normalise `re.sub(r"-+", "-", slug)`.
   - Add a uniqueness assertion in `quality_score.py` (fail if `len(ids) != len(set(ids))`) so collisions cannot silently pass the 20,930 guard.
2. **Make eligibility quality-driven.** `enrich_pilot.py` should read `data/quality/index.json`/`records.json` and skip/filter records below a chosen tier (e.g. only A/B, or only ≥0.5) rather than hard-coding 20 slugs. Currently there is no gate at all.
3. **Fix `find_record_by_slug` (highest priority for pilot correctness).** The substring match `slug in name.lower() or name.lower() in slug` is resolving 12/20 slugs to the wrong wreck (`royal-oak`→`Al`, `empress-of-ireland`→`Empress`, Canmore→`Unnamed`, `gulland-t239`→`A`, `lexington`→`USS Lexington`). Replace with a canonical-slug map (exact match on `slugify_name(name)`), and fail loudly on ambiguity (e.g. the 2× `USS Juneau` and 2× `Wilhelm Gustloff`).
4. **Reconcile ids between scorer and runner.** The runner writes `id: "wsk-<pilot_slug>"` (line 411); the scorer writes `id: "wsk-<slugify_name(name)>"` (line 378). These must share one function. Recommend importing `slugify_name` from `quality_score.py` into `enrich_pilot.py` and using it for the output id.
5. **Deduplicate the catalogue at ingest.** The 63 duplicate ids stem from near-identical names differing only by case/punctuation/separators; a canonical name-normalisation (lowercase, strip quotes/brackets/parens, collapse whitespace and separators, strip periods) before slugging would eliminate them.
6. **Re-check `compute_verification_status`.** Its `>=0.5` branch is unreachable (both else-paths return `"unverified"`); either reintroduce a distinct status (e.g. `"needs_review"`) or simplify.
