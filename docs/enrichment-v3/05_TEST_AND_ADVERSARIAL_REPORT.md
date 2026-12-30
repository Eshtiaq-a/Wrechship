# Wreckship Enrichment v3 — Regression & Adversarial Test Report (Deliverable 13)

**Branch:** `arch/autonomous-enrichment-v3`  
**Test Suite Files:**
- `tests/test_enrichment_v3_pipeline.py` (15 unit, integration, checkpoint/resume, and migration/rollback tests)
- `tests/test_enrichment_v3_adversarial.py` (24 adversarial PASS/FAIL, exploit-reproduction, and live-pilot regression tests)

---

## 1. Automated Pytest Results

Command:
```bash
python3 -m pytest tests/test_enrichment_v3_pipeline.py tests/test_enrichment_v3_adversarial.py -v
```

Result: **`39 passed in 0.15s`** (100% pass rate, zero skipped, zero weakened assertions).

### Coverage Matrix (Part 9 / A9 Requirements)

| Category | Test Case(s) | Verified Outcome |
|---|---|---|
| Famous Historical Wrecks | RMS Titanic, RMS Lusitania, Bismarck, MV Wilhelm Gustloff, SS Andrea Doria | **PASS** (0 human-review fields, date precision refined) |
| Obscure Corroborated Wreck (Missing Coords) | `Schooner Mary Ann` (1884, Tier 1 archive, `lat=None, lon=None`) | **PASS** with `coordinate_precision="UNKNOWN"` |
| Zero Retrievable Sources | `Phantom Unverified Vessel XYZ-999` | **FAIL** (`INCIDENT_EXISTENCE`) with full `failure_diagnostics` |
| Date Precision vs Contradiction | `1912` -> `1912-04-15` (**PASS**); `1912` vs `1968` (**FAIL**); `1912-01-05` vs `1912-12-28` (**FAIL**); Launch `1951` vs Sinking `1956` (**PASS**) | Verified |
| Casualty Variance vs Contradiction | `1500` vs `1501`/`1517` (**PASS**); `1198` vs `"1,197 including 128 Americans"` (**PASS**); `0` vs `1450` (**FAIL**); `"lost 2 anchors"` + `1,400` deaths (**FAIL**) | Verified |
| Vessel Identity & Homonyms | `Titanic (1997 film)`, `MV Doña Marilyn` -> `MV Doña Paz`, Admiral `Andrea Doria` (`Q5`), `"shipwreck possibly the Malta"` vs `"Bajo de la Campana"` | **MISMATCH / FAIL** |
| Fabrication Attacks | Unretrieved provenance URL, Nominatim URL smuggled on `deaths`, impossible coords `(99.5, 210.0)` | **FAIL (`FABRICATION`)** |
| Source Tier & Anti-Circularity | Tier 4 forum + `wikiwand.com` mirror; domain spoofing (`evil-emodnet-blog.com`, `fake.gov.evil.com`, `britannica.com.evil.org`); Wikipedia + Wikidata Wikimedia-family collapsing | **FAIL / SINGLE_CREDIBLE** |
| Security (SSRF) | `127.0.0.1:31415`, `localhost`, `169.254.169.254`, `10.0.0.1`, `file:///etc/passwd` | **Blocked** (`is_safe_public_url() == False`) |
| Legacy Contract Rejection | Forged `APPROVED_FOR_HUMAN_REVIEW` + `human_approval_required: True` | Rejected by `validate_v3_record_contract()` |
| Batch Resumability & Migration | `run_batch()` checkpoint resume + `--retry-failed`; `plan_migration()` dry-run, `apply_migration()` SHA-drift guard + post-write parse, `rollback_migration()` exact SHA-256 restore | **Verified** |

---

## 2. Controlled Live Validation Pilot (`validation-pilot-v3-r3`)

8 real records from `data/incidents.js` (6 famous historical wrecks + 2 obscure Scottish/Canmore Wikidata stubs) researched live via Wikipedia REST/Search & Wikidata EntityData (`$0.00` cost, `0` LLM calls):

| Slug | Outcome | Identity | Evidence | Verification | Confidence | Notes |
|---|---|---|---|---|---|---|
| `rms-titanic` | **PASS** | `VERIFIED` | `SINGLE_CREDIBLE` | `RECONCILED` | `0.90` | Exact wreck site, zero human-review fields |
| `rms-lusitania` | **PASS** | `VERIFIED` | `SINGLE_CREDIBLE` | `RECONCILED` | `0.90` | Total casualties (1,197/1,198) reconciled despite "128 Americans" subgroup |
| `bismarck` | **PASS** | `VERIFIED` | `SINGLE_CREDIBLE` | `RECONCILED` | `0.90` | Exact wreck site verified |
| `mv-wilhelm-gustloff` | **PASS** | `VERIFIED` | `SINGLE_CREDIBLE` | `RECONCILED` | `0.90` | Exact wreck site verified |
| `ss-andrea-doria` | **PASS** | `VERIFIED` | `SINGLE_CREDIBLE` | `RECONCILED` | `0.90` | Launch date (1951) vs sinking (1956) reconciled; Admiral Andrea Doria & Linda Morgan excluded |
| `mv-do-a-paz` | **PASS** | `VERIFIED` | `SINGLE_CREDIBLE` | `RECONCILED` | `0.86` | Sister ship MV Doña Marilyn (1988) excluded |
| `unnamed-shipwreck-canmore-289544` | **PASS** | `VERIFIED` | `SINGLE_CREDIBLE` | `RECONCILED` | `0.90` | Original clean `desc` and `src` preserved untouched |
| `shipwreck-possibly-the-malta` | **PASS** | `VERIFIED` | `SINGLE_CREDIBLE` | `RECONCILED` | `0.90` | Unrelated Bajo de la Campana wreck excluded; original `desc` preserved |

- **Cold run elapsed:** 25.49s (81 HTTP requests, `$0.00`).
- **Warm cache run (`r3`) elapsed:** 0.021s (92/92 cache hits, 100% cache hit rate, 0 HTTP requests, `$0.00`).
- **Migration dry-run:** `catalogue_unchanged: true`, `collisions: 0`, `data/incidents.js` SHA-256 unchanged (`a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`).
