# PHASE2G — SOURCE QUALITY REPORT (G5)

Agent: G5 — Provenance & Source-Quality Engineer · Date: 2026-12-22
Files: `scripts/source_quality.py` (new, stdlib-only, offline),
`tests/test_source_quality.py` (new, 15 tests, all passing), this report.
No repo files modified outside the ownership table; no network access used;
no sources or citations invented.

## INTERFACE CONFIRMATION

**Findings.** The locked G5 interface (`classify_source`, `assess_support`,
`bucket_report`) is implementable as specified. V2 audit
(`PHASE2F_V2_PROVENANCE_AUDIT.md`) confirms the citation layer was clean
(0 fabricated citations across the 20 pilot records), so the G5 work is
about *source-bucket curation*, not model behavior. Shard inspection
calibrated the classifier: 20,930 records, 18,445 total `src` entries,
only 20 distinct domains — `www.wikidata.org` dominates (17,239 distinct
Q-item URLs, one per record), `en.wikipedia.org` second (1,142 entries;
~74 of them on 10 `List_*` pages), plus a long tail of single-entry
domains (shipwrecklog ×34, marinetraffic ×7, news.laodong.vn ×5, bbc ×3,
and 13 single-use news/trade domains).

**Defects addressed.**
- D1 — No module existed to grade whether a provided `src` can support a
  concrete field claim (V2 §2.3: the wikidata Q-items and Africa list
  cap enrichment value but nothing in the pipeline says *which* fields).
  → `assess_support` capability matrix.
- D2 — No coverage statistics over `src` buckets (V2 §5 secondary
  finding: "curation of the src bucket, not model behavior, is the
  bottleneck"). → `bucket_report`.
- D3 — `assess_support`'s locked signature has no source-content channel
  (offline by contract), so "supported" can only mean URL-visible token
  match; this is a documented limitation, not a deviation — the four-way
  return is exactly as locked.

**Confirmation.** I **CONFIRM** the interface as locked, with two
clarifications (not objections):
1. `classify_source` returns `{"class","reason"}`; I keep `reason`
   human-readable and rule-named so the unknown bucket is auditable.
2. `bucket_report(records)` takes a caller-provided record list; I add an
   optional `generic_threshold` keyword (default 3) for the bottleneck
   flag, and the CLI (`python3 scripts/source_quality.py --json`)
   performs the required sample. Neither changes any locked signature.
No cross-file changes, no objections requiring coordinator escalation.

**Acceptance tests added** (`tests/test_source_quality.py`, 15):
- `TestClassifySource` (6): wikidata Q-item (both `/entity/Q…` and
  `/wiki/Q…` forms), Wikipedia article → secondary, List-page →
  aggregator, museum `.museum` TLD + `.gov`/`.mil`/Canmore → primary,
  registry (marinetraffic) → aggregator + news domain → secondary,
  unknown-domain + empty input → unknown with rule-named reason.
- `TestAssessSupport` (7): URL-token-embedded name → supported,
  URL-embedded year → supported, primary plausible, aggregator
  incapable of casualty/detail (V2 gulland-t239 case), wikidata
  structured-vs-narrative split, unknown → unverifiable,
  **contradictory-value case** (1945 date claim vs a `in_2026` list
  page → contradicted; matching year not contradicted).
- `TestBucketReport` (2): over the 20 pilot slugs (real shard `src`
  fields) reproducing V2's known bottlenecks — Africa list page ×4,
  five Canmore records on distinct generic wikidata Q-items, 6
  zero-source records; plus a synthetic zero/single/multi case.
Run: `python3 -m unittest tests.test_source_quality -v` → 15/15 OK.

## SAMPLING METHODOLOGY (task 3)

Population: all 20,930 shard records
(`dist/data/shards/index.json`, 28 chunks). Population `src` shape:
**3,364 zero-src · 16,697 single-src · 869 multi-src records**,
18,445 total URL entries, 18,189 distinct URLs.

Sample (documented, reproducible):
- **The 20 pilot slugs** verbatim (`PILOT_SLUGS` in
  `scripts/source_quality.py`), carrying their real `src` fields —
  reproduces V2's bottleneck findings.
- **30 zero-src records** drawn by `random.Random(seed=20261222).sample`
  over the 3,364 zero-src slugs (deterministic; slugs listed in the
  CLI `--json` output under `sampling.zero_sample`).
- **30 single-src records** drawn the same way over the 16,697
  single-src slugs (`sampling.single_sample`). Note the single-src
  population is 98.5% wikidata Q-items (16,449/16,697), so the sample
  is correspondingly wikidata-heavy — that is a property of the
  population, not the draw.

Sample = 80 records (20 + 30 + 30). The bucket report below is computed
on exactly these 80.

## BUCKET-REPORT NUMBERS (actual, sample of 80)

| Statistic | Value |
|---|---|
| n_records | 80 |
| zero-source records | **36** (30 sampled + 6 pilot: khukri, dorsetshire, cyclops, laconia, caribou, juneau) |
| single-source records | 41 (30 sampled + 11 pilot) |
| multi-source records | 3 (all pilot: empress-of-ireland, titanic, wilhelm-gustloff) |
| total `src` entries | 47 · distinct URLs: 42 |
| class distribution (distinct URLs) | **wikidata 35 · secondary 4 · aggregator 3 · primary 0 · unknown 0** |
| records on generic classes (wikidata ∪ aggregator) | 43 / 80 (53.8%) |
| single-source-on-generic records | 41 (every single-src record in sample) |

**Generic-bucket flags (pages backing ≥3 sample records):**
- `List_of_shipwrecks_of_Africa` → **5 sample records** — the 4 V2
  pilot records (globe-star-ship, katina-p, sunny-south-clipper,
  gulland-t239) **plus santissimo-sacramento** found by the random
  single-src draw (its sole source is the same Africa list page; its
  catalogue name "Santissimo Sacramento" does not appear in the URL,
  so even identity support degrades to the page-level capability).
  Population-wide the page backs **78 records** — a curation
  bottleneck, not a sample artifact.
- **Wikidata Q-item concentration (class-level):** 35 distinct
  Q-items in-sample, one per record, including all 5 Canmore
  pilot records (Q103924148–Q103924153) and lexington (Q103778439).
  Population-wide: **17,239 distinct Q-items** — every one
  single-record. The "generic bucket" here is the *class*
  (unreviewed Q-IDs), not a shared page.
- All other pages in-sample back ≤1–2 records (List_of_maritime_
  disasters_in_the_20th_century ×2, _in_World_War_II ×2).

**Zero-source records: 3,364 of 20,930 (16.1% of population)** — the
pilot's 6 zero-src records (khukri, dorsetshire, lexington*, cyclops,
laconia, caribou, juneau; lexington carries a wikidata Q-item so the
zero bucket is the other six) are representative, not exceptional.

## PER-CLASS POLICY

`classify_source` (offline, URL-pattern only, in rule order):
- **wikidata** — host `wikidata.org` + `Q`-id under `/wiki/` or
  `/entity/` (covers both `http://www.wikidata.org/entity/Q…` — the
  Canmore form — and `https://www.wikidata.org/wiki/Q…` — lexington).
- **aggregator** — Wikipedia pages whose title starts
  `List of/List_/Index of/Index_/Timeline/Chronology`; vessel-traffic
  registries (`marinetraffic.com`, `vesseltracker.com`); wreck incident
  logs (`shipwrecklog.com`).
- **primary** — government/military domains (`.gov`, `.gov.xx`,
  `.mil`, `.int`, `.gov.uk`, `mod.uk`), museum domains (`.museum`
  TLD or `museum` in host), and the `canmore.*` wreck-survey
  host. *(No in-sample record carries such a URL; the rules are
  calibrated from the V2/Phase-2 domain landscape and test fixtures.)*
- **secondary** — ordinary Wikipedia article pages; news and
  maritime-trade press (BBC, Reuters/AP, MSN, independent.co.uk,
  kyivpost, laodong, nbcrightnow, wcvb, bangkokpost, arubatoday,
  fishingnews, maritime-executive, balticshipping).
- **unknown** — everything else; `reason` names the fallback rule.

`assess_support(record, claim_field, value, url)` — conservative,
offline; content is never fetched. Priority:
1. **contradicted** — for date-ish fields: the value's 4-digit year
   conflicts with a 4-digit year visible in the URL path/title
   (e.g. claiming `date=1945-01-30` against `List_of_shipwrecks_in_2026`
   → contradicted). Underscores tokenized, so `in_2026` counts.
2. **supported** — the URL path carries the claimed token: ≥2
   significant name tokens, or the value's 4-digit year, for
   identity/date fields.
3. **plausible / unverifiable** — capability matrix:

   | class | identity/date | deaths & detail fields (vessel_type, location, desc, cause) |
   |---|---|---|
   | primary | plausible | plausible |
   | secondary | plausible | plausible |
   | wikidata | plausible | **unverifiable** |
   | aggregator | plausible | **unverifiable** |
   | unknown | unverifiable | unverifiable |

   Rationale: a list page can back "this ship is on the list /
   approximate era" but not casualty detail (the gulland-t239 caveat,
   V2 §4); a bare Q-item carries structured properties (dates, names,
   counts) but not narrative location/cause context.

## LIMITATIONS

- **Offline heuristics.** Classification is domain/path-based; a
  Wikipedia URL is classified by *title*, not content — a ship page
  retitled "List of …" would mis-classify. Unknowns are safe by
  construction (conservative: unknown ⇒ unverifiable for everything).
- **Contradiction detection is URL-token-only.** It catches year
  conflicts embedded in the URL (list pages with decades, /YYYY/
  paths); a wrong-but-plausible value against an *article* page
  (V2's gustloff mode: 1945-01-31 vs an MV_Wilhelm_Gustloff article
  URL) is **not** catchable offline — that remains G2's
  evidence-layer job.
- **"supported" is weaker than its name implies:** it means
  "the URL's own tokens corroborate the value", not "the source
  asserts it". Downstream consumers should treat supported as
  high-confidence, plausible as default, unverifiable as
  do-not-merge-for-that-field.
- **Sample-based stats.** The 80-record sample certifies the pilot
  bottlenecks exactly (Africa ×4, Canmore-wikidata ×5); population
  numbers (3,364 zero-src, 17,239 Q-items, 78-record Africa page)
  were read from the shards directly, not estimated from the sample.
- Primary-class rules (museum/gov/Canmore hosts) are currently
  fixture-calibrated only — no in-shard record exercises them yet;
  they will gain real coverage as src curation adds such URLs.
