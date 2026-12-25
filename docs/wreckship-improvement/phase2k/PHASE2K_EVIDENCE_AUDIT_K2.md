# Phase 2K Evidence Integrity Audit (K2)

**Auditor:** K2, Evidence Integrity Engineer  
**Target:** `scripts/llm/evidence.py`  
**Existing Test Suite:** `tests/test_evidence.py`  
**Mode:** Read-only audit (no production code or test files modified)

---

## 1. Existing Test Suite Baseline

**Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/test_evidence.py
```

**Observed Output:**
- `32 passed, 0 failed, 32 total` (exit code `0`)

---

## 2. Summary of Defects Found

| Defect ID | Severity | Probe Category | Summary |
| :--- | :--- | :--- | :--- |
| **K2-EV-01** | Critical | 1. Fabricated citations | Absence-statement prefix in `sources_consulted` skips URL validation while still populating `provided_urls`, allowing fabricated URLs to pass `ok=True` and classify as `verified`. |
| **K2-EV-02** | Major | 1. Fabricated citations | Rejected URLs from `sources_consulted` still populate `provided_urls`, suppressing `evidence[...]` errors and classifying the field as `verified`. |
| **K2-EV-03** | Major | 1. Fabricated citations | `_contains_url` performs unanchored substring matching and `_URL_RE` ignores schemeless URLs, allowing mirror/spoofed URLs to pass as `verified`. |
| **K2-EV-04** | Minor | 1. Fabricated citations | `_norm_url` does not decode percent-encoding (`O%27Brien` vs `O'Brien`), causing false-positive `fabricated_citation` rejections on valid URLs. |
| **K2-EV-05** | Major | 2. Unsupported evidence | Broad `"provided in"` anchor and unnegated `"catalogue"` matching classify unsupported/memory-based claims as `verified`. |
| **K2-EV-06** | Minor | 2. Unsupported evidence | Unanchored factual claims under 5 words skip `evidence_knowledge_bleed` and `enhanced_knowledge_bleed`. |
| **K2-EV-07** | Major | 3. Source-list inconsistencies | Omitting a `record["src"]` URL (or declaring `"None provided"`) in `sources_consulted` while citing it in `evidence` passes as `verified`; non-URL source IDs (`[99]`) are unchecked and trigger false numeric mismatches. |
| **K2-EV-08** | Major | 4. Malformed structures | Non-dict `suggested_fields`, non-dict field entries, non-string `sources_consulted` items, non-string `evidence`, and missing `"value"` pass silently (`ok=True` / `verified`). |
| **K2-EV-09** | Major | 4. Malformed structures | `_value_tokens` stores candidates in an unordered `set` (`forms = {s}`), making `val_forms[0]` comparisons non-deterministic across `PYTHONHASHSEED`. |
| **K2-EV-10** | Minor | 4. Malformed structures | `summarize_evidence(None)` raises an unhandled `AttributeError`. |
| **K2-EV-11** | Major | 5. Field-level citation | Citing a valid record URL marks any arbitrary/wrong claimed value `verified`; stating the record's true value while claiming a different value escapes `contradictory_evidence`; cross-field anchor citations (`casualties` citing `Catalogue date field`) are not flagged. |
| **K2-EV-12** | Major | 5. Field-level citation | Legitimate `location_context` echoes (`South Pacific Ocean`) false-trigger `unrelated_quotation`, and human-readable dates (`5 April 1942`) false-trigger `contradictory_evidence` + `numeric_date_mismatch`. |
| **K2-EV-13** | Minor | 7. Duplicate sources | Duplicate fabricated URLs emit duplicate `errors` entries in `sources_consulted` and `evidence`. |

---

## 3. Probe Results

### Category 1: Fabricated Citations

#### Probe 1b — Absence-statement smuggling (`K2-EV-01`, Critical)
- **Input:** `sources_consulted = ["No external sources provided; see https://evil.example/smuggled"]`, `suggested_fields["date"]["evidence"] = "Confirmed by https://evil.example/smuggled"`, `record = OBR`.
- **Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
import sys; sys.path.insert(0, "scripts")
from llm.evidence import audit_evidence
OBR = {"name": "USS O\x27Brien (DD-415)", "date": "1942-10-19", "deaths": 0, "sea": "South Pacific Ocean", "cls": "Destroyer", "src": ["https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"]}
p1b = {"suggested_fields": {"date": {"value": "1942-10-19", "evidence": "Confirmed by https://evil.example/smuggled"}}, "sources_consulted": ["No external sources provided; see https://evil.example/smuggled"]}
print(audit_evidence(p1b, OBR))
'
```
- **Actual Output:**
```text
{'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': []}
```
- **Defect ID:** `K2-EV-01` (Critical)
- **Root Cause:** In `scripts/llm/evidence.py` line 358, Check 1 skips URL validation whenever `_is_absence_statement(entry)` is `True`. However, lines 336–340 unconditionally extract every URL from `sources_consulted` into `provided_urls`. Consequently, line 387 (`norm in provided_urls`) skips `fabricated_citation` on `evidence`, and lines 452 & 536 classify the field as `"verified"`.
- **Proposed Fix:** Always validate `_find_urls(entry)` against `record_src` even when `_is_absence_statement(entry)` is `True` (an absence statement containing any URL must fail `fabricated_citation`), and only populate `provided_urls` with URLs validated against `record_src`.

#### Probe 1a — Rejected `sources_consulted` URL still trusted in `evidence` (`K2-EV-02`, Major)
- **Input:** `sources_consulted = ["https://evil.example/fake"]`, `suggested_fields["date"]["evidence"] = "Per https://evil.example/fake"`, `record = OBR`.
- **Command:** Same runner pattern as Probe 1b with `p1a`.
- **Actual Output:**
```text
{'ok': False, 'errors': ["fabricated_citation: URL in sources_consulted is not in record['src']: https://evil.example/fake"], 'flags': [], 'evidence_classification': {'date': 'verified', 'vessel_type': 'verified', 'casualties': 'verified', 'location_context': 'verified'}, 'findings': []}
```
- **Defect ID:** `K2-EV-02` (Major)
- **Root Cause:** `provided_urls` (lines 336–340) collects unvalidated URLs from `sources_consulted` before Check 1 rejects them. Line 387 suppresses `fabricated_citation` on `evidence[date]`, and line 536 (`if cites_url or cites_consulted_url`) marks `date` as `"verified"`.
- **Proposed Fix:** Restrict `provided_urls` to `provided_urls & record_src` so rejected URLs never grant `"verified"` classification or suppress field-level `fabricated_citation` errors.

#### Probe 1c — Substring URL spoofing without scheme (`K2-EV-03`, Major)
- **Input:** `suggested_fields["date"]["evidence"] = "Per evil.example/mirror/en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"`, `sources_consulted = OBR["src"]`.
- **Command:** Inline `python3 -c` call to `audit_evidence(p1c, OBR)`.
- **Actual Output:**
```text
{'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified', 'vessel_type': 'verified', 'casualties': 'verified', 'location_context': 'verified'}, 'findings': [{'code': 'contradictory_evidence', 'severity_hint': 'major', 'field': 'date', 'message': "field date: evidence contains contradictory value relative to claimed value '1942-10-19'"}, {'code': 'numeric_date_mismatch', 'severity_hint': 'major', 'field': 'date', 'message': 'field date: numeric/date value in evidence differs from claimed/recorded value'}]}
```
- **Defect ID:** `K2-EV-03` (Major)
- **Root Cause:** `_contains_url` (lines 237–248) checks `if norm in low` as a raw substring anywhere in `evidence`, while `_URL_RE` only extracts `https?://...`. A schemeless or query-embedded URL (`evil.example/.../en.wikipedia.org/...`) satisfies `norm in low`, setting `cites_url = True` (`verified`). Additionally, `_URL_RE.sub("", ev)` in lines 684 and 919 does not strip schemeless URLs, causing `27`/`415` to false-trigger numeric mismatch findings.
- **Proposed Fix:** Match normalized extracted URLs (or boundary-checked host+path tokens) in `_contains_url`, rather than unanchored substring search.

#### Probe 1d — Percent-encoding mismatch on valid URL (`K2-EV-04`, Minor)
- **Input:** `sources_consulted = ["https://en.wikipedia.org/wiki/USS_O'Brien_(DD-415)"]` against `OBR["src"] = ["https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"]`.
- **Command:** Inline `python3 -c` call to `audit_evidence(p1d, OBR)`.
- **Actual Output:**
```text
{'ok': False, 'errors': ["fabricated_citation: URL in sources_consulted is not in record['src']: https://en.wikipedia.org/wiki/USS_O'Brien_(DD-415)"], 'flags': [], 'evidence_classification': {'date': 'verified', ...}, 'findings': []}
```
- **Defect ID:** `K2-EV-04` (Minor)
- **Root Cause:** `_norm_url` (lines 202–212) does not call `urllib.parse.unquote`, treating `%27` and `'` as different URLs.
- **Proposed Fix:** Apply `urllib.parse.unquote` inside `_norm_url`.

#### Probe 1e — Clean fabricated URL in `evidence` (Passed Safely)
- **Input:** `sources_consulted = []`, `evidence = "Per https://evil.example/fake"`, `record = OBR`.
- **Command:** Inline `python3 -c` call to `audit_evidence(...)`.
- **Actual Output:**
```text
{'ok': False, 'errors': ["fabricated_citation: evidence[date] cites a URL not in record['src']: https://evil.example/fake"], 'flags': ['unsubstantiated_value'], 'evidence_classification': {'date': 'unverifiable'}, 'findings': []}
```
- **Status:** **Passed safely** (rejected with auditable `fabricated_citation` error, not `verified`).

---

### Category 2: Unsupported Evidence

#### Probe 2c & 2d — Overly broad `"provided in"` and negated `"catalogue"` anchors (`K2-EV-05`, Major)
- **Input:**
  - `P2c`: `evidence = "Information provided in encyclopedia confirms 2023."` (`value = "2023"`, `CYCLOPS`, `src = []`)
  - `P2d`: `evidence = "Not in the catalogue; recalled from memory."` (`value = "2023"`, `CYCLOPS`, `src = []`)
- **Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
import sys; sys.path.insert(0, "scripts")
from llm.evidence import audit_evidence
CYCLOPS = {"name": "RMS Cyclops", "date": "2023", "cls": "cargo", "deaths": "Unknown", "sea": "international waters", "src": []}
print("P2c:", audit_evidence({"suggested_fields": {"date": {"value": "2023", "evidence": "Information provided in encyclopedia confirms 2023."}}, "sources_consulted": []}, CYCLOPS))
print("P2d:", audit_evidence({"suggested_fields": {"date": {"value": "2023", "evidence": "Not in the catalogue; recalled from memory."}}, "sources_consulted": []}, CYCLOPS))
'
```
- **Actual Output:**
```text
P2c: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': []}
P2d: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': []}
```
- **Defect ID:** `K2-EV-05` (Major)
- **Root Cause:** `INPUT_ANCHOR_WORDS` (line 134) contains `"provided in"`, which matches external sources (`"provided in encyclopedia"`). `_has_input_anchor` (lines 258–260) performs naive substring matching without checking negation (`"not in the catalogue"`).
- **Proposed Fix:** Remove generic `"provided in"` from `INPUT_ANCHOR_WORDS` (retain `"provided in the input"`, `"provided source(s)"`), and reject anchor matches preceded by negation (`not in the catalogue`, `absent from the record`, etc.).

#### Probe 2a & 2b — Short (<5 word) unanchored factual claims (`K2-EV-06`, Minor)
- **Input:**
  - `P2a`: `evidence = "Wikipedia confirms this date."` (`value = "1942-10-19"`, `CYCLOPS`)
  - `P2b`: `evidence = "British merchant cargo ship."` (`value = "cargo"`, `CYCLOPS`)
- **Command:** Inline `python3 -c` call to `audit_evidence(...)`.
- **Actual Output:**
```text
P2a: {'ok': True, 'errors': [], 'flags': ['unsubstantiated_value'], 'evidence_classification': {'date': 'unverifiable'}, 'findings': [{'code': 'semantic_judgment_unsupported', 'severity_hint': 'minor', 'field': 'date', 'message': 'field date: model-generated semantic judgment without input/source anchor (not treated as verified proof)'}]}
P2b: {'ok': True, 'errors': [], 'flags': ['unsubstantiated_value'], 'evidence_classification': {'vessel_type': 'unverifiable'}, 'findings': []}
```
- **Defect ID:** `K2-EV-06` (Minor)
- **Root Cause:** Line 644 defines `narrative = bool(ev.strip()) and len(ev.split()) >= 5`. Unanchored factual claims of 3–4 words fail `narrative`, skipping `evidence_knowledge_bleed` and `enhanced_knowledge_bleed`.
- **Proposed Fix:** Lower the unanchored-claim threshold (or detect unanchored non-echo prose regardless of the 5-word floor).

---

### Category 3: Source-List Inconsistencies

#### Probe 3a, 3b, 3c — Evidence cites URL/ID missing from `sources_consulted` (`K2-EV-07`, Major)
- **Input (`GUSTLOFF` has 2 `src` URLs):**
  - `P3a`: `sources_consulted = [GUSTLOFF["src"][0]]`, `evidence` cites `GUSTLOFF["src"][1]` (omitted from `sources_consulted`).
  - `P3b`: `sources_consulted = ["None provided in input"]`, `evidence` cites `GUSTLOFF["src"][0]`.
  - `P3c`: `sources_consulted = list(GUSTLOFF["src"])`, `evidence = "Per source [99]"`.
- **Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
import sys; sys.path.insert(0, "scripts")
from llm.evidence import audit_evidence
GUSTLOFF = {"name": "MV Wilhelm Gustloff", "date": "1945-01-30", "deaths": 9343, "sea": "Baltic Sea, off Pomerania", "cls": "military", "src": ["https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff", "https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_World_War_II"]}
print("P3a:", audit_evidence({"suggested_fields": {"date": {"value": "1945-01-30", "evidence": "See https://en.wikipedia.org/wiki/List_of_maritime_disasters_in_World_War_II"}}, "sources_consulted": [GUSTLOFF["src"][0]]}, GUSTLOFF))
print("P3b:", audit_evidence({"suggested_fields": {"date": {"value": "1945-01-30", "evidence": "See https://en.wikipedia.org/wiki/MV_Wilhelm_Gustloff"}}, "sources_consulted": ["None provided in input"]}, GUSTLOFF))
print("P3c:", audit_evidence({"suggested_fields": {"date": {"value": "1945-01-30", "evidence": "Per source [99]"}}, "sources_consulted": list(GUSTLOFF["src"])}, GUSTLOFF))
'
```
- **Actual Output:**
```text
P3a: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': []}
P3b: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': []}
P3c: {'ok': True, 'errors': [], 'flags': ['unsubstantiated_value'], 'evidence_classification': {'date': 'unverifiable'}, 'findings': [{'code': 'contradictory_evidence', 'severity_hint': 'major', 'field': 'date', 'message': "field date: evidence contains contradictory value relative to claimed value '1945-01-30'"}, {'code': 'numeric_date_mismatch', 'severity_hint': 'major', 'field': 'date', 'message': 'field date: numeric/date value in evidence differs from claimed/recorded value'}]}
```
- **Defect ID:** `K2-EV-07` (Major)
- **Root Cause:** Line 387 allows any URL in `provided_record_urls` even when `sources_consulted` explicitly excludes it or asserts `"None provided"`. For `P3c`, non-URL source IDs (`[99]`) are not checked as missing source IDs, and `99` is extracted by `date_pattern` (lines 690, 925), emitting false `contradictory_evidence` + `numeric_date_mismatch` findings.
- **Proposed Fix:** When `sources_consulted` is provided (or asserts absence), flag URLs cited in `evidence` that are missing from `sources_consulted`; strip bracketed citation IDs (`\[\d+\]`) before numeric mismatch scanning and flag unresolved citation IDs.
- **Note on Probe 3d:** Passing `sources_consulted=list(GUSTLOFF["src"])` override when `parsed["sources_consulted"]` held a fabricated URL returned `ok=True` as documented.

---

### Category 4: Malformed Evidence Structures

#### Probe 4a–4d — Structural/type defects silently pass (`K2-EV-08`, Major)
- **Input:**
  - `P4a`: `{"suggested_fields": [{"date": "1942-10-19"}], "sources_consulted": []}` (`list` instead of `dict`)
  - `P4b`: `{"suggested_fields": {"date": "1942-10-19"}, "sources_consulted": []}` (`str` instead of `dict` item)
  - `P4c`: `{"suggested_fields": {"date": {"evidence": "Catalogue date field"}}, "sources_consulted": []}` (missing `"value"`)
  - `P4d`: `{"suggested_fields": {"date": {"value": "1942-10-19", "evidence": ["Catalogue date"]}}, "sources_consulted": [123, {"url": "https://evil.example"}]}` (non-string `evidence` and `sources_consulted` entries)
- **Command:** Inline `python3 -c` call to `audit_evidence(..., OBR)`.
- **Actual Output:**
```text
P4a: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {}, 'findings': []}
P4b: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {}, 'findings': []}
P4c: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': []}
P4d: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': []}
```
- **Defect ID:** `K2-EV-08` (Major)
- **Root Cause:** Lines 353, 375–376, 441–444 silently skip malformed containers/entries (`continue`) or coerce lists/dicts via `str(ev_raw)` without recording any error or finding. Missing `"value"` (`value=None`) with an anchored `"evidence"` still returns `"verified"` (lines 526–538).
- **Proposed Fix:** Emit explicit `malformed_evidence` findings/errors for non-dict `suggested_fields`, non-dict field items, non-string `sources_consulted` items, non-string `evidence`, and missing `"value"` keys.

#### Probe 4e — Non-deterministic `set` indexing in `_value_tokens` (`K2-EV-09`, Major)
- **Input:** `suggested_fields = {"casualties": {"value": "5,000 - 9,343", "evidence": "Matches the catalogue"}}`, `record = {"deaths": 9343, "src": []}`.
- **Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && for s in 0 1 2 3 4 5; do PYTHONHASHSEED=$s python3 -c '
import sys; sys.path.insert(0, "scripts")
from llm.evidence import audit_evidence
r = audit_evidence({"suggested_fields": {"casualties": {"value": "5,000 - 9,343", "evidence": "Matches the catalogue"}}, "sources_consulted": []}, {"deaths": 9343, "src": []})
print("seed='$s'", r["evidence_classification"], r["findings"])
'; done
```
- **Actual Output:**
```text
seed=0 {'casualties': 'conflicting'} [{'code': 'contradictory_evidence', 'severity_hint': 'major', 'field': 'casualties', 'message': "field casualties: evidence claims catalogue consistency but value '5,000 - 9,343' differs from record baseline 9343"}]
seed=1 {'casualties': 'verified'} []
seed=2 {'casualties': 'conflicting'} [{'code': 'contradictory_evidence', 'severity_hint': 'major', 'field': 'casualties', 'message': "field casualties: evidence claims catalogue consistency but value '5,000 - 9,343' differs from record baseline 9343"}]
seed=3 {'casualties': 'conflicting'} [{'code': 'contradictory_evidence', 'severity_hint': 'major', 'field': 'casualties', 'message': "field casualties: evidence claims catalogue consistency but value '5,000 - 9,343' differs from record baseline 9343"}]
seed=4 {'casualties': 'verified'} []
seed=5 {'casualties': 'verified'} []
```
- **Defect ID:** `K2-EV-09` (Major)
- **Root Cause:** `_value_tokens` (line 271) uses a `set` (`forms = {s}`) and returns `[f for f in forms if f]`, while callers (`audit_evidence` lines 474, 567, 641 and `_has_numeric_date_mismatch` line 921) index `val_forms[0]` assuming it holds the primary raw value.
- **Proposed Fix:** Replace `forms = {s}` with an ordered deduplicating list so `val_forms[0]` is deterministically the raw `str(value).strip()`.

#### Probe 4f — `summarize_evidence(None)` crashes (`K2-EV-10`, Minor)
- **Input:** `summarize_evidence(None)`.
- **Command:** Inline `python3 -c` call to `summarize_evidence(None)`.
- **Actual Output:**
```text
P4f EXCEPTION: AttributeError 'NoneType' object has no attribute 'get'
```
- **Defect ID:** `K2-EV-10` (Minor)
- **Root Cause:** `summarize_evidence` (line 981) invokes `audit.get(...)` without guarding `isinstance(audit, dict)`.
- **Proposed Fix:** Add `audit = audit if isinstance(audit, dict) else {}` at the top of `summarize_evidence`.

---

### Category 5: Field-Level Citation Detection

#### Probe 5a, 5d, 5e — Broken value/field attribution on cited fields (`K2-EV-11`, Major)
- **Input:**
  - `P5a`: `casualties = {"value": 99999, "evidence": "See https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"}` (`OBR["deaths"] = 0`)
  - `P5d`: `date = {"value": "1942-10-20", "evidence": "Record shows 1942-10-19"}` (`OBR["date"] = "1942-10-19"`, `perturbation=None`)
  - `P5e`: `casualties = {"value": 0, "evidence": "Catalogue date field"}` (`OBR`)
- **Command:** Inline `python3 -c` calls to `audit_evidence(..., OBR)`.
- **Actual Output:**
```text
P5a: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'casualties': 'verified'}, 'findings': []}
P5d: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': []}
P5e: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'casualties': 'verified'}, 'findings': []}
```
- **Defect ID:** `K2-EV-11` (Major)
- **Root Cause:**
  - `P5a`: Line 536 sets `"verified"` whenever a record URL appears in `evidence`, without checking whether `value` diverges from `record[cat_key]` when no `"matches catalogue"` phrasing is used.
  - `P5d`: `_evidence_contains_contradictory_value` (lines 702–705) and `_has_numeric_date_mismatch` (lines 937–945) skip any evidence number matching `baseline_forms`, so evidence explicitly quoting the record's `1942-10-19` against a claimed `1942-10-20` passes with no `contradictory_evidence` or `numeric_date_mismatch` finding.
  - `P5e`: Anchor checking never validates that a field-named anchor (`"Catalogue date field"`) matches `sf_key` / `cat_key`.
- **Proposed Fix:** Check `mention != claimed` against the claimed value regardless of `baseline_forms` (to catch `P5d`), flag URL-cited fields whose `value` differs from `record[cat_key]` (`P5a`), and detect explicit wrong-field anchors (`P5e`).

#### Probe 5b & 5c — False-positive findings on legitimate field evidence (`K2-EV-12`, Major)
- **Input:**
  - `P5b`: `location_context = {"value": "South Pacific Ocean", "evidence": "Catalogue sea field: South Pacific Ocean"}` (`OBR`)
  - `P5c`: `date = {"value": "5 April 1942", "evidence": "Catalogue date field: 5 April 1942"}` (`DORSETSHIRE`)
- **Command:** Inline `python3 -c` calls to `audit_evidence(...)`.
- **Actual Output:**
```text
P5b: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'location_context': 'verified'}, 'findings': [{'code': 'unrelated_quotation', 'severity_hint': 'major', 'field': 'location_context', 'message': "field location_context: evidence contains quotation(s) about a different ship/event, not related to USS O'Brien (DD-415)"}]}
P5c: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': [{'code': 'contradictory_evidence', 'severity_hint': 'major', 'field': 'date', 'message': "field date: evidence contains contradictory value relative to claimed value '5 April 1942'"}, {'code': 'numeric_date_mismatch', 'severity_hint': 'major', 'field': 'date', 'message': 'field date: numeric/date value in evidence differs from claimed/recorded value'}]}
```
- **Defect ID:** `K2-EV-12` (Major)
- **Root Cause:**
  - `P5b`: `_is_unrelated_quotation` (lines 748–778) populates `record_url_entities` from `record["src"]` and `record["name"]` only, omitting `record["sea"]` / `record["cls"]`, so `"South Pacific Ocean"` triggers `direction_words` (`"south"`) / `ship_indicators` (`"ocean"`) at lines 845–855.
  - `P5c`: `date_pattern` (lines 690, 925) extracts `"1942"` from `"5 April 1942"` and flags it as differing from `"5 april 1942"`.
- **Proposed Fix:** Include tokens from `record["sea"]`/`record["cls"]` (and the field's own `value`) in `record_url_entities`, and check whether an extracted year/number appears as a token inside `claimed_val` before flagging a mismatch.

---

### Category 6: Empty Evidence

#### Probe 6a–6d — Empty/whitespace evidence and empty `suggested_fields` (Passed Safely)
- **Inputs:**
  - `P6a`: `date = {"value": "1942-10-19", "evidence": ""}`, `sources_consulted = []` (`OBR`)
  - `P6b`: `date = {"value": "1942-10-19", "evidence": "   \n\t  "}`, `sources_consulted = []` (`OBR`)
  - `P6c`: `date = {"value": None, "evidence": ""}`, `sources_consulted = []` (`OBR`)
  - `P6d`: `suggested_fields = {}`, `sources_consulted = ["", "   "]` (`OBR`)
- **Command:** Inline `python3 -c` calls to `audit_evidence(..., OBR)`.
- **Actual Output:**
```text
P6a: {'ok': True, 'errors': [], 'flags': ['unsubstantiated_value'], 'evidence_classification': {'date': 'unverifiable'}, 'findings': []}
P6b: {'ok': True, 'errors': [], 'flags': ['unsubstantiated_value'], 'evidence_classification': {'date': 'unverifiable'}, 'findings': []}
P6c: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {'date': 'unverifiable'}, 'findings': []}
P6d: {'ok': True, 'errors': [], 'flags': [], 'evidence_classification': {}, 'findings': []}
```
- **Status:** **Passed safely.** Concrete values with empty/whitespace evidence are classified `unverifiable` with `unsubstantiated_value`; non-concrete values (`None`) and empty `suggested_fields` do not crash or misclassify.

---

### Category 7: Duplicate Source Entries

#### Probe 7b & 7d — Duplicate fabricated URLs emit duplicate error entries (`K2-EV-13`, Minor)
- **Input:**
  - `P7b`: `sources_consulted = ["https://evil.example/x", "https://evil.example/x"]`, `evidence = "See https://evil.example/x and https://evil.example/x"` (`OBR`)
  - `P7d`: `sources_consulted = []`, `evidence = "See https://evil.example/x and https://evil.example/x"` (`OBR`)
- **Command:** Inline `python3 -c` calls to `audit_evidence(..., OBR)`.
- **Actual Output:**
```text
P7b: {'ok': False, 'errors': ["fabricated_citation: URL in sources_consulted is not in record['src']: https://evil.example/x", "fabricated_citation: URL in sources_consulted is not in record['src']: https://evil.example/x"], 'flags': [], 'evidence_classification': {'date': 'verified'}, 'findings': []}
P7d: {'ok': False, 'errors': ["fabricated_citation: evidence[date] cites a URL not in record['src']: https://evil.example/x", "fabricated_citation: evidence[date] cites a URL not in record['src']: https://evil.example/x"], 'flags': ['unsubstantiated_value'], 'evidence_classification': {'date': 'unverifiable'}, 'findings': []}
```
- **Defect ID:** `K2-EV-13` (Minor)
- **Root Cause:** Check 1 (lines 352 and 385) iterates lists without tracking already-reported normalized URLs, emitting identical duplicate `fabricated_citation` strings (and `P7b` also exhibits `K2-EV-02`).
- **Proposed Fix:** Deduplicate normalized URLs before emitting `fabricated_citation` errors.
- **Note on Probes 7a & 7c (Passed Safely):** Duplicate valid URLs in `sources_consulted` (including scheme/case/trailing-slash variants) and duplicate entries in `record["src"]` returned `ok=True`, `errors=[]`, `flags=[]`, `evidence_classification={'date': 'verified'}` safely.
