# PHASE 2D — Provenance & Duplicate Analysis (Agent B4)

**Repo:** `ship wrech ` (note trailing space in path) · **Branch verified before any work:** `phase2/security-and-ai-readiness`
**Scope:** analysis of all 20,930 records in `data/incidents.js` + `dist/data/shards/index.json`. **No existing file was modified.** This report is the only new file written to the repo; scratch work lives in `/tmp`.

---

## 0. Method & parse verification

`data/incidents.js` is a JS file with unquoted keys, parsed with a throwaway node script in `/tmp` (never in the repo):

```sh
$ cd "/Users/eshtiaqahmad/ship wrech " && git branch --show-current
phase2/security-and-ai-readiness

$ node -e "const fs=require('fs'),vm=require('vm'); const src=fs.readFileSync('data/incidents.js','utf8'); \
  const recs=vm.runInNewContext('('+src.slice(src.indexOf('[')).replace(/;\s*$/,'')+')'); \
  console.log(JSON.stringify(recs))" > /tmp/catalogue.json \
  && node -e "const r=JSON.parse(require('fs').readFileSync('/tmp/catalogue.json','utf8')); console.log('PARSED_COUNT=' + r.length)"
PARSED_COUNT=20930
```

Parsed count confirmed **exactly 20,930**. Every record has all 10 keys (`name, date, lat, lon, cls, deaths, sea, precision, desc, src`); `src` is an array on 20,930/20,930 records (0 non-array). `dist/data/shards/index.json` declares `total: 20930`, 28 chunks of 750, and exactly 20,930 slugs (1:1 with records).

Headline verification (independent one-liner re-run at the end of the session):

```sh
$ node /tmp/b4_verify.js
total_records=20930
no_src=3364
wikidata_only=16449
canmore_named_records=6874
canmore_src_urls=0
name_collision_groups=18
unknown_date_and_no_src=28
precision_unknown=0
collision_top5=["uss juneau:2","mv explorer:2","dongfang zhi xing:2","htms sukhothai:2","hms prince of wales:2"]
```

---

## 1. Source inventory

| Metric | Count | % of 20,930 |
|---|---|---|
| Records with **no src** (missing or empty array) | **3,364** | 16.1% |
| Records with **wikidata.org only** | **16,449** | 78.6% |
| Records containing any **wikipedia.org** URL | **1,117** | 5.3% |
| Records with **multiple distinct domains** | **844** | 4.0% |
| Records with non-array `src` | **0** | 0% |

**Domain histogram** (number of records whose `src` contains that domain; a record can contribute to several rows):

| Domain | Records |
|---|---|
| www.wikidata.org | 17,239 |
| en.wikipedia.org | 1,117 |
| shipwrecklog.com | 34 |
| www.marinetraffic.com | 7 |
| news.laodong.vn | 4 |
| www.bbc.co.uk | 3 |
| www.vesseltracker.com | 2 |
| www.reuters.com, www.independent.co.uk, www.nsri.org.za, www.balticshipping.com, apnews.com, www.kyivpost.com, www.arubatoday.com, www.nbcrightnow.com, www.wcvb.com, maritime-executive.com, fishingnews.co.uk, www.bangkokpost.com, www.msn.com | 1 each (13 domains) |

→ **18 non-Wikimedia domains, 63 record-mentions total**. All of them co-occur with wikipedia/wikidata inside the same record's `src` array (they appear only on modern 2026-era incident records, e.g. *Chant du Loup*, *CSE Prosperity Express*, *Taigang 13205* — all dated 2026-01-01 with `shipwrecklog.com`/`marinetraffic.com` + `en.wikipedia.org`).

**10 examples of no-src records** (all with coordinates, nearly all named):

| name | date | lat, lon |
|---|---|---|
| INS Khukri | 9 December 1971 | 20.2772, 70.9936 |
| SS Cyclops | 1942-01-12 | 40.33, -69 |
| HMS Dorsetshire | 5 April 1942 | 1.9, 77.75 |
| USS Lexington | 8 May 1942 | -15.1992, 155.4564 |
| Akagi | 5 June 1942 | 30.5, -178.667 |
| USS Yorktown | 7 June 1942 | 30.5997, -176.5678 |
| HMS Eagle | 11 August 1942 | 38.05, 3.02 |
| RMS Laconia | 1942-09-12 | -5.08, -11.63 |
| USS Wasp | 15 September 1942 | -12.4161, 164.1333 |
| SS Caribou | 1942-10-14 | 47.58, -59.25 |

3,361 of the 3,364 no-src records have a non-"Unnamed" name; all 3,364 have numeric coordinates.

---

## 2. Canmore extraction

Records whose `name` matches `/Canmore (\d+)/`: **6,874** (32.8% of the catalogue), containing **6,874 distinct numeric IDs** (no repeated IDs).

**Name-pattern split:**
- `Unnamed Shipwreck - Canmore <id>` prefix: **3,534** records (51.4% of Canmore records). (`^Unnamed` matches 3,549 records catalogue-wide: 3,534 Canmore + 11 "Unnamed vessel (…)" + 4 others.)
- Any other pattern (`<Vessel name> - Canmore <id>`, e.g. *"Jane - Canmore 197236"*, *"Margaret - Canmore 197146"*, *"Dettifoss (Possibly) - Canmore 102646"*, *"Snowdrop - Canmore 199911"*): **3,340** records (48.6%). All follow the single form `<Name> - Canmore <id>`.

**Slug verification against `dist/data/shards/index.json`:**
- All **3,534/3,534** unnamed records have slug `unnamed-shipwreck-canmore-<id>` present in `index.json` slugs.
- All **3,340/3,340** named records have slug `<name>-canmore-<id>` present (verified by reconstructing the slug; 0 misses):

```sh
$ node /tmp/b4_followup.js   # excerpt
NAMED_CANMORE_SLUGS {"namedCanmoreCount":3340,"found":3340,"missCount":0,"examples":[]}
```

- **6,874/6,874 (100%) of Canmore records verified present in the slug index.** The only "missing" slugs under the strict `unnamed-shipwreck-canmore-<id>` probe (3,340) are exactly the named records, which use the different `<name>-canmore-<id>` pattern — not a defect.

**Canmore src URLs:** records whose `src` already contains a `canmore.org.uk` URL: **0** (verified). Canmore records are currently sourced by a Wikidata QID only, e.g. `"Unnamed Shipwreck - Canmore 289544"` → `["http://www.wikidata.org/entity/Q103924153"]`.

---

## 3. Duplicate risk (analysis only — nothing deleted or modified)

### 3a. Exact name-fold collisions (`name.trim().toLowerCase()`)

**18 collision groups** covering **36 records**; all groups have exactly 2 members (size histogram: {2: 18}).

Date normalization (ISO ↔ "13 November 1942") classifies the pairs:

- **13 pairs = same event** after date normalization (strong duplicate candidates).
- **2 pairs = same wreck, one side has `date: "Unknown"`** (*MV Bukoba*, *MV Spice Islander I*).
- **1 pair = same ship with different date semantics** (*HMS Sheffield*: hit 4 May 1982 vs sank 10 May 1982 under tow).
- **2 pairs = genuinely distinct vessels sharing a name** (*HMS Coventry* 1942 vs 1982; *SMS Cormoran* 1914 vs 1917).

All 18 groups (only 18 exist, so the "top 20" is the full list):

| # | Folded name | Dates | Coords (rec1 → rec2) | cls (rec1 → rec2) | src count | Verdict |
|---|---|---|---|---|---|---|
| 1 | uss juneau | 1942-11-13 / 13 November 1942 | -9.18,159.85 → -10.567,161.067 | military → cargo | 0 / 0 | same event, coords differ ~200 km — needs review |
| 2 | mv explorer | 2007-11-23 / 23 November 2007 | -62.4,-57.19 → -62.4049,-57.1962 | cargo → cargo | 0 / 0 | duplicate (same wreck) |
| 3 | dongfang zhi xing | 2015-06-01 / 1 June 2015 | 30.2,112.9 → 29.7592,112.9227 | cargo → cargo | 1 / 1 | duplicate |
| 4 | htms sukhothai | 2022-12-18 / 18 December 2022 | 10.97,99.25 → 11,99.8833 | military → cargo | 0 / 0 | same event, coords differ ~65 km |
| 5 | hms prince of wales | 1941-12-10 / 10 December 1941 | 3.55,104.48 → 3.567,104.433 | military → cargo | 1 / 0 | duplicate |
| 6 | hms repulse | 1941-12-10 / 10 December 1941 | 3.62,104.47 → 3.567,104.433 | military → cargo | 1 / 0 | duplicate |
| 7 | wilhelm gustloff | 1945-01-30 / 30 January 1945 | 55.07,17.42 → 55.0729,17.4213 | ferry → cargo | 2 / 1 | duplicate |
| 8 | ara general belgrano | 1982-05-02 / 2 May 1982 | -55.27,-61.87 → -55.4,-61.533 | military → cargo | 1 / 0 | duplicate |
| 9 | hms sheffield | 1982-05-04 / 10 May 1982 | -53.57,-56.93 → -53.067,-56.933 | military → cargo | 1 / 0 | same ship, hit-date vs sinking-date |
| 10 | hms coventry | 1982-05-25 / 14 September 1942 | -51.28,-59.98 → 32.8,28.283 | military → cargo | 1 / 0 | **distinct ships** (Falklands vs WW2 Mediterranean) |
| 11 | admiral nakhimov | 1986-08-31 / 31 August 1986 | 44.6,37.89 → 44.6042,37.8764 | ferry → cargo | 1 / 0 | duplicate |
| 12 | herald of free enterprise | 1987-03-06 / 6 March 1987 | 51.35,3.2 → 51.3746,3.1906 | ferry → cargo | 2 / 1 | duplicate |
| 13 | mv bukoba | 1996-05-21 / Unknown | -1.5,31.8 → -1.98388889,32.31861111 | ferry → cargo | 1 / 1 | duplicate, one side dateless |
| 14 | prestige | 2002-11-19 / 19 November 2002 | 42.18,-12.03 → 42.8833,-9.8833 | enviro → cargo | 1 / 0 | duplicate (wreck lies between the two coords) |
| 15 | mv spice islander i | 2011-09-10 / Unknown | -5.9,39.5 → -5.65638889,39.47416667 | ferry → cargo | 2 / 2 | duplicate, one side dateless |
| 16 | moskva | 2022-04-14 / 14 April 2022 | 45.87,30.98 → 45.1786,30.9253 | military → cargo | 1 / 0 | duplicate (both in Black Sea) |
| 17 | hmhs britannic | 1916-11-21 / 21 November 1916 | 37.72,24.28 → 37.7014,24.2839 | military → cargo | 1 / 0 | duplicate |
| 18 | sms cormoran | 28 September 1914 / 7 April 1917 | 36.05,120.2667 → 13.4592,144.6542 | cargo → cargo | 0 / 0 | **likely distinct** (Qingdao vs Guam scuttling) |

Observed systematic pattern in 13–16 of 18 groups: one record has ISO date + `src` + a specific class (`military`/`ferry`/`enviro`), the twin has "D Month YYYY" (or `Unknown`) date, often no `src`, and generic class `cargo` with higher-precision coordinates — consistent with a second ingest pass layered over the curated list.

### 3b. Near-location collisions (0.1° bucket + identical date + first-8-char name fold)

Raw rule output: **20,210 suspected pairs** across 1,735 multi-record buckets. **But the raw rule is dominated by artifacts** — breakdown:

| Subset | Pairs |
|---|---|
| Unnamed ↔ Unnamed (name-fold prefix "unnamed…", date `Unknown`) | **19,701** (97.5%) — false positives |
| Named ↔ Named | **509** |
| Mixed | 0 |
| Pairs with a real (non-`Unknown`) date | **1** |

The single real-date pair: *Patrol Boat No. 32* vs *Patrol Boat No. 33*, both at 19.283, 166.617 on **23 December 1941** — plausibly two distinct hulls sunk the same day at the same anchorage, not a duplicate.

**Strong merge candidates:** of the 509 named pairs, **223 have coordinates within 0.01° (~1 km)** — saved to `/tmp/b4_strong_merge_candidates.json`. Recurring sub-patterns visible in the top of that list:

- Same wreck, scraped twice at identical coordinates: *HMS Terror (I03)* ↔ *HMS Terror* (32.98333333, 22.53333333 exactly), *HMS Manchester (15)* ↔ *HMS Manchester*, *Cospatrick (ship)* ↔ *Cospatrick* — in each pair one side is wikidata-only with class `cargo`/`Unknown` date, the other has 2 srcs and a real class.
- **Different Canmore IDs at byte-identical coordinates** — apparent duplicate entries inside the Canmore catalogue itself: *Snowdrop - Canmore 199911* ↔ *Snowdrop - Canmore 200126* (56.211139, -2.728705), *Flora - Canmore 196430* ↔ *Flora - Canmore 199763* (55.971427, -3.171318).
- Spelling/format variants: *U-776* ↔ *U 776*, *Yc21* ↔ *Yc 21*, *Niels-Rossing-Parelius (Ex. Dagmar)* ↔ *Niels Rossing Parelius*.
- Genuine same-name-different-wreck traps: *Margaret - Canmore 285398* ↔ *Margaret - Canmore 219821* ↔ *Margaret Davies* within ~4 km — needs manual review, not auto-merge.

Example evidence rows (of the 223):

| a | b | Δlat | Δlon |
|---|---|---|---|
| HMS Terror (I03), src 1 | HMS Terror, src 2, cls military | 0 | 0 |
| Cospatrick (ship), src 1 | Cospatrick, src 2 | 0 | 0 |
| SS Oakburn and Bos 400, src 2 | SS Oakburn, src 1 | 0.000033 | 0.000714 |
| Snowdrop - Canmore 199911 | Snowdrop - Canmore 200126 | 0 | 0 |
| Flora - Canmore 196430 | Flora - Canmore 199763 | 0 | 0 |
| U-776 | U 776 | 0.000014 | 0.007367 |

### 3c. Aliases in `dist/data/shards/index.json`

Exactly **5 aliases**, and **5/5 targets exist** in the slug index:

| alias | target | exists |
|---|---|---|
| steuben | general-von-steuben | ✅ |
| doña-paz | dona-paz | ✅ |
| dongfang-zhi-xing | dong-fang-zhi-xing | ✅ |
| kursk-k-141 | k-141-kursk | ✅ |
| kursk | k-141-kursk | ✅ |

---

## 4. Provenance gaps

| Gap class | Count |
|---|---|
| `date: "Unknown"` **AND** no src (least-provenance records) | **28** |
| `precision: "unknown"` | **0** (histogram: `exact` 3,985 · `approx` 16,945 — sums to 20,930) |
| Missing **both** date and coordinates | **0** — every record has numeric lat/lon |
| `date: "Unknown"` overall | **16,635** (79.5% of catalogue) |

**The 28 least-provenance records** (Unknown date + zero sources) — 5 examples: *Sub Marine Explorer*, *Saudi Golden Arrow*, *Nan'ao One*, *Nanhai One*, *Great Basses wreck* (all class `cargo`, all with coordinates). Note this class is small — the catalogue's real provenance weakness is the **16,449 wikidata-only** records, of which **16,297 also have `date: "Unknown"`**.

---

## 5. Source-type classification (primary source per record)

| Class | Records | % |
|---|---|---|
| **wikidata** (src contains wikidata.org) | **17,239** | 82.4% |
| **wikipedia** (wikipedia.org, no wikidata) | **327** | 1.6% |
| **canmore** (canmore.org.uk URL) | **0** | 0% |
| **other** (only non-WM domains) | **0** | 0% |
| **none** (no src) | **3,364** | 16.1% |
| **Total** | **20,930** | 100% |

17,239 + 327 + 3,364 = 20,930 ✓. "other-only" is empty because every non-Wikimedia URL co-occurs with a Wikimedia one in the same record.

---

## 6. Recommendations for the enrichment phase (pilot / top-5000 targeting)

Ordered by evidence-availability per record (highest return first):

1. **Dedupe gate before enrichment (36 + 223 records, tiny and deterministic).** Resolve the 18 name-collision groups (≈16 true duplicates) and the 223 strong near-location candidates *first*, so the pilot doesn't enrich the same wreck twice or split citations across twins. Canonical-selection signal observed in the data: prefer the record with more `src` entries (2 > 1 > 0), an ISO-format date, a specific `cls` over `cargo`, and `military`/`ferry` over generic. **Never auto-delete** — mark one canonical + one duplicate-alias (the index already has an `aliases` mechanism, currently 5/5 healthy).
2. **The 3,364 no-src records.** 100% have coordinates, 99.9% have real names, and they include the most famous wrecks in the catalogue (INS Khukri, USS Lexington, Akagi, HMS Dorsetshire…). Highest user-facing value; name+date+location lookups against Wikipedia/Canmore should re-source nearly all of them.
3. **The 16,449 wikidata-only records — the bulk win for top-5000.** Each carries a resolvable QID; fetching the entity data (via the approved safe-retrieval path, later phase — *not* in this phase) yields date, precision, description, and often the Canmore ID in one call. 16,297 of them also have `date: "Unknown"`, so one QID fetch repairs two gaps at once; it should collapse a large share of the 16,635 Unknown-date records.
4. **The 327 wikipedia-only records** are already the best-sourced after Wikimedia; low priority.
5. **The 28 Unknown-date + no-src records** are the hardest class (no QID, no date); target them last via Canmore/registry lookup by name + coordinates.
6. **Do not act on the raw 20,210 near-location pairs.** 97.5% are `Unknown`-date + `Unnamed`-name artifacts of the folding rule. A real dedupe pass needs: date normalization (ISO ↔ "D Month YYYY"), fuzzy name matching beyond an 8-char prefix, distance thresholding (the 0.01°/223-pair cut is a good start), and human review for the Canmore-internal duplicate-coordinate clusters (e.g. Snowdrop 199911/200126).

---

## Appendix — machine-readable artifacts for later agents

| Path | Contents |
|---|---|
| `/tmp/catalogue.json` | Full parsed catalogue (20,930 records, verified count) |
| `/tmp/b4_duplicate_groups.json` | All 18 name-collision groups (36 records, with slugs/dates/coords/src) |
| `/tmp/b4_nearby_pairs.json` | All 20,210 raw near-location suspect pairs |
| `/tmp/b4_strong_merge_candidates.json` | The 223 named pairs with coords within 0.01° (strong merge candidates) |
| `/tmp/b4_canmore_ids.json` | Canmore section: 6,874 IDs + verification results |
| `/tmp/b4_analysis.json` | Full machine-readable summary of every section above |

⚠️ `/tmp` is ephemeral; if later agents need these long-term, a write-authorized agent should copy them into the repo (B4 was restricted to this single report file).

**Analysis scripts** (for reproducibility, all in `/tmp`): `b4_analyze.js`, `b4_followup.js`, `b4_pairs_refine.js`, `b4_strong.js`, `b4_verify.js`.

## Appendix B — verification command outputs

```sh
$ node /tmp/b4_verify.js
total_records=20930
no_src=3364
wikidata_only=16449
canmore_named_records=6874
canmore_src_urls=0
name_collision_groups=18
unknown_date_and_no_src=28
precision_unknown=0
collision_top5=["uss juneau:2","mv explorer:2","dongfang zhi xing:2","htms sukhothai:2","hms prince of wales:2"]

$ node /tmp/b4_followup.js   # excerpts
S3C_ALIASES {"aliasCount":5,"aliases":[{"alias":"steuben","target":"general-von-steuben","targetExists":true},{"alias":"doña-paz","target":"dona-paz","targetExists":true},{"alias":"dongfang-zhi-xing","target":"dong-fang-zhi-xing","targetExists":true},{"alias":"kursk-k-141","target":"k-141-kursk","targetExists":true},{"alias":"kursk","target":"k-141-kursk","targetExists":true}]}
S3B_BREAKDOWN {"total":20210,"unnamedUnnamed":19701,"unnamedNamed":0,"namedNamed":509,"unknownDatePairs":20209,"realDatePairs":1,"realDateNamedPairs":1}
NAMED_CANMORE_SLUGS {"namedCanmoreCount":3340,"found":3340,"missCount":0,"examples":[]}
COLLISION_GROUPS=18 RECORDS_IN_GROUPS=36
COLLISION_DATE_MATCH {"sameEvent":13,"diffEvent":5}

$ node /tmp/b4_strong.js
NAMED_CLOSE_COORD_PAIRS=223

$ node /tmp/b4_pairs_refine.js   # excerpt
NAMED_EXACT_SAME_NAME (within near-location pairs) counted separately from prefix-only collisions
```

No command failed during the analysis; two initial script runs errored on assumptions (`index.json.slugs` is an object map, not an array; fixed by `Object.keys(...)`) and were corrected before any numbers were reported.
