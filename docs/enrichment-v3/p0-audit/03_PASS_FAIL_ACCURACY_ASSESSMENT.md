# PASS / FAIL Accuracy Assessment (Cohort P0 — First 100 Records)

**Auditors:** Agent B (Historical Accuracy), Agent D (Quality Gate), Reviewer G (Adversarial Factual Review).

---

## 1. Headline Verdict
- **Reported:** `98 PASS / 2 FAIL` (`98.0%`).
- **Independently Audited Reality:**
  - **2 FAIL records (`rena`, `abg-5`):** **2/2 (100%) justified** and left untouched in `data/incidents.js`.
  - **98 PASS records:** **98/98** are `SINGLE_CREDIBLE` (Wikimedia-only, `0` non-Wikimedia corroboration), `0/98` triggered `audit_findings`, and **at least 25+ PASS records contain factual, identity, or prose regressions** in `data/incidents.js`.

---

## 2. Casualty Recovery Audit (All 9 `deaths` Updates)

| Slug | Before → After | Historical Ground Truth | Verdict |
|---|---|---|---|
| `mv-sinar-bangun` | `Unknown` → **`3`** | **~167 dead/missing** (3 bodies recovered + **164 missing, presumed dead**; 21 rescued) | **CRITICAL FAIL (98% undercount)** |
| `lu-peng-yuan-yu-028` | `Unknown` → **`16`** | **39 crew lost** (0 survivors; 17 Chinese, 17 Indonesian, 5 Filipino; 14 bodies recovered) | **CRITICAL FAIL (59% undercount / wrong figure)** |
| `struma` | `Unknown` → **`792`** | **791 dead** (792 aboard, **1 survivor** David Stoliar) | **MINOR ERROR (+1)** |
| `ss-cyclops` | `Unknown` → **`87`** | **87 dead** (1906 British cargo ship torpedoed 11 Jan 1942 by U-123) | **COUNT OK** *(desc erased sinking)* |
| `rms-laconia` | `Unknown` → **`1658`** | **1,649–1,658 dead** (12 Sep 1942) | **COUNT OK** *(desc erased sinking)* |
| `tsms-lakonia` | `Unknown` → **`128`** | **128 dead** (Dec 1963 fire/sinking) | **COUNT OK** |
| `marchioness` | `Unknown` → **`51`** | **51 dead** (20 Aug 1989 Thames collision) | **COUNT OK** |
| `ms-express-samina` | `Unknown` → **`80`** | **80–82 dead** (26 Sep 2000) | **COUNT OK** |
| `k-278-komsomolets` | `Unknown` → **`42`** | **42 of 69 crew dead** (7 Apr 1989) | **COUNT OK** |

**Root Cause:** Scalar-only `deaths` schema strips qualifiers (`confirmed`, `missing_presumed_dead`, `estimated`, `range`) and prefers Wikidata `P1120` confirmed-bodies counts without parsing `"missing"` / `"presumed dead"` clauses.

---

## 3. Date Correction Audit (1 `date` Update)
- **`mv-sinar-bangun`**: `2016-06-18` → **`2018-06-18`** — **Historically accurate** (Lake Toba sinking occurred 18 June 2018), **but** triggered via a broken `CORROBORATED_CORRECTION` check that counted Wikipedia + its own linked Wikidata item (`Q55109076`) as 2 independent sources.

---

## 4. Description Overwrite Audit (All 15 `desc` Updates)
**7 of 15 are corrupted or erased the sinking event (plus 2 minor defects):**
1. **`mt-terra-nova` [CRITICAL]:** Overwritten with Antarctic `Terra Nova Bay (74°50′0″S 164°30′0″E)` (10,388 km away from the 2024 Philippine oil tanker).
2. **`uss-juneau` [CRITICAL]:** Overwritten with Wikipedia set-index disambiguation page (`"Three ships of the United States Navy have been named USS Juneau..."`, including post-war `CL-119`, raw `\n`).
3. **`ss-caribou` [HIGH]:** Truncated mid-sentence at `"During the Battle of the St."` (sentence splitter broke on `"St."`).
4. **`ss-cyclops`, `akagi`, `rms-laconia`, `ss-dorchester` [HIGH]:** Replaced brief incident summaries with first-two-sentence Wikipedia build/launch trivia, **erasing the sinking entirely**.
5. **`al-salam-boccaccio-98` [MEDIUM]:** New `desc` says `"sank on 3 February 2006"`, contradicting its own `date: "2006-02-02"`.
6. **`htms-sukhothai` [LOW]:** Stops at engine/pump failure before stating the ship capsized/sank.
7. **Acceptable (6/15):** `ss-l-opoldville`, `ss-heraklion`, `marchioness`, `mv-princess-ashika`, `mv-stellar-daisy`, `al-salam-boccaccio-98-96`.

---

## 5. Wrong-Entity & Polluted `src` URLs (**31 Bad URLs Across 22 PASS Records**)
- **17 wrong-entity URLs** (10 Wikipedia + 7 Wikidata Q-IDs):
  - `ss-edmund-fitzgerald`: `The_Wreck_of_the_Edmund_Fitzgerald` + `Q4051372` (Gordon Lightfoot's 1976 folk song)
  - `mt-terra-nova`: `Terra_Nova_Bay` (Antarctic bay) + `Q966226` (1884 barque)
  - `ss-caribou`: `Q7393597` (*SS Empire Caribou*, 1941)
  - `scharnhorst`: `Q7394354` (*SS Scharnhorst*, 1935 ocean liner)
  - `admiral-nakhimov`: `Russian_battlecruiser_Admiral_Nakhimov` + `Q504292` (nuclear warship, not 1986 ferry)
  - `uss-oklahoma`: `USS_Oklahoma_City_(CL-91)` + `Q6146984` (cruiser, not BB-37)
  - `akagi`: `Akagi_Maru` + `Q3607292` (1944 merchant cruiser)
  - `ss-athenia`: `SS_Athenia_(1903)` + `Q42887883` (WWI ship, not 1922 liner)
  - `ins-khukri`: `INS_Khukri_(P49)` (1989 corvette, not 1971 frigate)
  - `uss-lexington`: `USS_Lexington_(CV-16)` (museum ship, not 1942 CV-2)
  - `hms-eagle`: `HMS_Eagle_(R05)` (1951 carrier, not 1918 carrier)
  - `hms-hood`: `HMS_Hood` (1941 battlecruiser, not 1891 blockship)
  - `hms-prince-of-wales`: `HMS_Prince_of_Wales_(R09)` (2019 carrier, not 1941 battleship)
- **12 disambiguation / ship-class pages:** `HMS_Dorsetshire`, `USS_Yorktown`, `RMS_Laconia`, `USS_Wasp`, `USS_Juneau`, `MV_Explorer`, `HMS_Royal_Oak`, `HMS_Barham`, `HMS_Repulse`, `HMAS_Sydney`, `Yamato-class_battleship`, `Scharnhorst-class_battleship` (+ 1 artifact list `USS_Arizona_salvaged_artifacts`).
- **3 duplicate shipwreck pairs** inside P0 both passed: `mv-wilhelm-gustloff` / `wilhelm-gustloff`, `al-salam-boccaccio-98` / `al-salam-boccaccio-98-96`, `k-141-kursk` / `kursk-k-141`.
