# PHASE 2H — Data Integrity Audit Report

**Agent:** H3 — Data Integrity Auditor (read-only)
**Date:** 2026-12-22 (UTC)
**Repository:** `/Users/eshtiaqahmad/ship wrech `
**Branch:** `phase2/security-and-ai-readiness`
**HEAD:** `2d2830e56b56786a58fd81c2b1b36753b277719e`
**Working tree:** `data/` clean vs HEAD (only unrelated modified files: `scripts/llm/evidence.py`, `tests/slug_name_map.json`, `tests/test_evidence.py`)

**Overall verdict: PASS** — all 9 core checks pass. 2 non-blocking findings (Unicode IDs, empty `src` subpopulation) are pre-existing catalogue characteristics, not integrity violations. 1 observation about a concurrent build regenerating `dist/data/shards/index.json` mid-audit.

---

## 1. Catalogue record count — **PASS**

**Command:**
```bash
node scripts/incidents_io.mjs load > /tmp/catalogue_load.json
python3 -c "import json; r=json.load(open('/tmp/catalogue_load.json')); print('COUNT:', len(r))"
```

**Evidence (actual output):**
```
COUNT: 20930
```

The scorer's own load confirms: `Loaded 20930 records` (see §3), and the parse guard in `scripts/quality_score.py` enforces `count != 20930 → exit 1`. The scorer did not trip the guard.

---

## 2. Catalogue byte identity — **PASS**

**Command:**
```bash
shasum -a 256 data/incidents.js
```

**Evidence (actual output):**
```
a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb  data/incidents.js
```

Expected: `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` → **exact match**.

Corroborating immutability evidence:
- `git diff --stat HEAD -- data/incidents.js` → empty (worktree == HEAD).
- `git log --oneline e1cd6760..HEAD -- data/incidents.js` → empty (no commit after the duplicate-removal commit `e1cd6760` touched it).
- SHA-256 of the blob at `e1cd6760` (dup removal), at merge-base `0d59c9c7`, and at `main` tip — all identical: `a079589c…719eb`.
- `dist/data/incidents.js` (build mirror) — same SHA.
- mtime `Dec 18 00:54:04 2026` — untouched during phase 2H activity (Dec 22–23).

---

## 3. Quality scorer run + canonical IDs — **PASS**

**Command:**
```bash
python3 scripts/quality_score.py
```

**Evidence (actual output):**
```
Loading catalogue from data/incidents.js...
Loaded 20930 records
Loading canonical slugs from shards index...
Loaded 20930 canonical slugs
Quality scoring complete: 20930 records
Tier distribution: A=130, B=4429, C=16371, D=0
Written to /Users/eshtiaqahmad/ship wrech /data/quality
```
Exit code 0. Canonical IDs are `wsk-<shards-index-slug>` per the spec (`DATA_QUALITY_AND_FREELLMAPI_SPEC.md` line 29: "`id` | `wsk-<slug>` where slug is the shards-index canonical slug"), assigned positionally via reverse mapping `(chunk, index) → slug` from `dist/data/shards/index.json`.

**Determinism/idempotence:** SHA-256 of `records.json` and `index.json` captured before and after the run — byte-identical (`18e39f2b…` / `9ba59bed…`). The repo's own test confirms: `tests/test_quality_ids.py` → "✅ Scorer is idempotent (byte-identical output)". `dist/data/quality/` mirrors carry the same SHAs.

**ID format:** All 20,930 IDs match `^wsk-` + canonical slug. Slug set in `records.json` is **exactly equal** to the 20,930 shards-index slugs (0 either way). Positional spot-checks: pos 0 `RMS Titanic → titanic`, pos 1 `RMS Empress of Ireland → empress-of-ireland`, pos 3 `SS General von Steuben → general-von-steuben` (prefix-strip rule consistent). See Finding F1 for the Unicode subset.

---

## 4. Duplicate canonical IDs — **PASS**

**Evidence (actual output):**
```
Duplicate canonical IDs: 0 []
```
`len(ids) == len(set(ids)) == 20930`. Also structurally guaranteed: shards index holds 20,930 unique slugs, and the scorer aborts if a collision ever appears. This matches the phase2g remediation that eliminated the previous 63 duplicate IDs by adopting shards-index slugs.

---

## 5. Quality-tier consistency — **PASS**

**Evidence (actual output):**
```
Tier distribution: A=130, B=4429, C=16371, D=0   (scorer stdout)
tier_distribution in index: {'A': 130, 'B': 4429, 'C': 16371, 'D': 0}   (index.json)
Tier counts recomputed from records.json: {'C': 16371, 'B': 4429, 'A': 130}
```
Expected A=130, B=4429, C=16371, D=0 → **exact match** in all three places.

Additional consistency checks (all 20,930 records):
- **Tier/score thresholds:** 0 violations (≥0.8→A, ≥0.5→B, ≥0.2→C, <0.2→D).
- **verification_status:** 0 violations of its mapping to score bands; counts: `unverified=16371, needs_review=4429, machine_consistent=130`.
- **index.json ↔ records.json:** `total=20930`; `records` list equals the records' ID list exactly (same 20,930, same order, 0 missing/extra either way).
- **Scorer vs catalogue re-derivation:** `source_quality.url_count` re-computed from the actual catalogue `src` arrays aligned via shards index → **0 mismatches of 20,930**; the 3,364 empty-`src` records align exactly with the 3,364 zero-score source records (see Finding F2).

---

## 6. Coordinate immutability — **PASS**

**Method:** byte-identity (§2) plus semantic comparison of the parsed catalogue against the merge-base blob `0d59c9c7d19aa2263ddc5977794c2a473061a971:data/incidents.js` (the state before any phase-2 work; the file is unchanged since `e1cd6760` anyway).

**Evidence (actual output):**
```
merge-base count: 20930 | worktree count: 20930
Coordinate diffs: 0
Full-record diffs: 0 []
```
Zero record-level differences of any kind between merge-base and current worktree. Full-deep-equality (all fields, all records) returned an empty diff set — the strongest possible preservation evidence.

Sanity on the current catalogue: 0 out-of-range/missing lat, 0 out-of-range/missing lon, 0 records at exact (0,0).

**Enrichment side:** all 20 pilot enrichment candidate files were inspected — `suggested_fields` keys observed: `casualties, date, location_context, vessel_type`. **0 files suggest coordinate changes.** `scripts/enrich_pilot.py` documents and enforces "reads only dist/ shards; never writes data/incidents.js"; `tests/test_coordinate_guard.py` (43 tests, OK, 2 skipped-shard-file) additionally rejects new/altered coordinates and coordinate-named suggested_fields at the LLM validation layer.

---

## 7. Original source preservation (`src`) — **PASS**

**Evidence (actual output):**
```
src diffs: 0
Full-record diffs: 0 []
```
All 20,930 `src` arrays are byte-identical to the merge-base state (covered by the full-record deep-equality diff above). No `src` in the current catalogue is a bare string or null — all are lists (0 string-form, 0 null). 3,364 records have an empty `src` array (see Finding F2).

---

## 8. `records.json` ↔ `index.json` consistency — **PASS**

**Evidence (actual output):**
```
records.json count: 20930
index.json total: 20930
index.json records list len: 20930
IDs in index but not records: 0
IDs in records but not index: 0
Order identical (index list == records order): True
```
Tier distribution and `scoring_version: "1.0"` agree across both files. (Note: `index.json` intentionally carries no per-record content — only `total`, `tier_distribution`, `records` ID list, `scoring_version` — so consistency is fully checkable and fully holds.)

---

## 9. Pilot enrichment isolation — **PASS**

**Checkpoints/files:** All pilot artifacts live only under `data/enrichments/pilot/` (28 files: 20 candidate JSONs, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`, `usage_log.jsonl`, `REVIEW_SHEET.md`, `.checkpoint.json` + 2 stale archives). Repo-wide `find . -name ".checkpoint*"` (excluding `node_modules/` and `.git/`) returns only `./data/enrichments/pilot/…` plus `./dist/data/enrichments/pilot/…` — the latter being the byte-identical build mirror (`build.mjs` line 41 copies `data/` → `dist/data/`; dist is gitignored and untracked, 0 tracked files).

**No catalogue mutation:** `scripts/enrich_pilot.py` writes only to `PILOT_DIR = <root>/data/enrichments/pilot` (`CHECKPOINT_FILE`, `USAGE_LOG`, candidate JSONs, reports); grep confirms no reference to writing `data/incidents.js` (explicit design note, line 49: "reads only dist/ shards; never writes data/incidents.js"). Combined with §2's byte-identity across git history and §6's full-record diff, pilot enrichment demonstrably did not modify the catalogue.

**Pilot scope (from `pilot_summary.json`):** 20 records attempted → 17 processed, 2 validation-rejected, 1 checkpoint-skipped; 106,759 tokens; artifacts listed; no auto-merge step into `data/incidents.js`.

---

## 10. Related derived files (supporting evidence)

SHA-256 vs merge-base blob, all **UNCHANGED**:
```
UNCHANGED since merge-base: data/incidents_curated.json (ad48c36d…)
UNCHANGED since merge-base: data/wrecks_combined.json   (15edd13b…)
UNCHANGED since merge-base: data/emodnet_all.json       (538d0c49…)
```

Quality data backups (`records.json.backup`, `index.json.backup`, dated Dec 22 22:21) are the pre-remediation state: same 20,930-count structure but with 8,147 legacy `slugify_name` IDs (e.g. `wsk-abeona---canmore-221576` triple-dash forms, `computed_at` timestamps) vs 8,210 canonical IDs in the current set. For common IDs, the only content deltas are removal of `overall.computed_at` (intentional, for reproducibility) and 4,723 `verification_status` recomputations from the ID-migration rerun. These are expected migration artifacts, not integrity violations. Test suite `tests/test_quality_ids.py` passes: 20,930 preserved, tier distribution unchanged, Canmore single-dash format, idempotent output.

---

## Findings

### F1 — WARNING: 8 canonical IDs contain non-ASCII characters (pre-existing; low impact)

`^wsk-[a-z0-9-]+$` fails for 8 IDs whose names carry diacritics; shards-index slugs preserve Unicode by design (observed during audit, unchanged between the two shards-index generations):

| ID | Name |
|---|---|
| `wsk-goðafoss` | Goðafoss |
| `wsk-grøntoft` | Grøntoft |
| `wsk-hdms-indfødsretten` | HDMS Indfødsretten |
| `wsk-hinnøy` | Hinnøy |
| `wsk-hjeltenæs` | Hjeltenæs |
| `wsk-preußen` | Preußen |
| `wsk-risør` | Risør |
| `wsk-sydnæs` | Sydnæs |

These are the spec-canonical slugs (aliases resolve to them, never become them), so scorer output is compliant; the spec does not define a slug alphabet. **Risk:** URL/percent-encoding edge cases and consumers that assume ASCII IDs. **Recommendation:** confirm intended slug alphabet with the owner of `dist/data/shards` (B3/B6) or document Unicode slugs as canonical. Not a data-integrity defect — recorded as a spec-completeness question.

### F2 — NOTE: 3,364 records have an empty `src` array (pre-existing)

16.1% of the catalogue carries no source URL; the scorer consistently scores these 0.0 on `source_quality` (exact 1:1 alignment with the catalogue's empty-`src` set). This is an upstream catalogue characteristic, faithfully preserved (per §7) — flagged for Layer-3 enrichment prioritization, not an integrity failure.

### F3 — OBSERVATION: concurrent build regenerated `dist/data/shards/index.json` during the audit (no impact)

At audit time `dist/data/shards/index.json` existed (SHA `b82db971…`-equivalent content, 20,930 slugs, verified against quality IDs). It was then momentarily absent (a `build.mjs` run had wiped/recreated `dist/data/` at 04:06), briefly breaking `tests/test_quality_ids.py` (which reads the dist index) with `FileNotFoundError`, and the regenerated file came back with a different SHA but identical semantics: 20,930 slugs, quality-record slugs == shard slugs (`True`), positional mappings spot-verified stable (`RMS Titanic → titanic`, diacritic names → same slugs). This is normal nondeterministic-key-order regeneration of a gitignored build artifact. **Note:** the scorer hard-depends on the dist shards index existing; `dist/` is rebuilt in CI, so any future re-run of `quality_score.py` without a prior build will fail on `load_shard_slugs()`. No action needed for integrity; documenting for runbook awareness.

---

## Checklist summary

| # | Check | Result |
|---|---|---|
| 1 | 20,930 original catalogue records | **PASS** |
| 2 | Catalogue byte identity (SHA-256) | **PASS** |
| 3 | Scorer run + canonical ID format | **PASS** (8 Unicode IDs noted → F1) |
| 4 | Duplicate canonical IDs | **PASS** (0) |
| 5 | Tier distribution A=130 B=4429 C=16371 D=0 | **PASS** |
| 6 | Coordinate immutability | **PASS** (0 diffs vs merge-base; pilot suggests no coordinate changes) |
| 7 | `src` preservation | **PASS** (0 diffs) |
| 8 | records.json ↔ index.json consistency | **PASS** |
| 9 | Pilot enrichment isolation + checkpoint location | **PASS** |
| — | Empty `src` subpopulation | NOTE (F2, pre-existing) |
| — | Concurrent dist rebuild during audit | OBSERVATION (F3, no impact) |

**No FAIL. No BLOCKED. Nothing NOT_VERIFIED.**
