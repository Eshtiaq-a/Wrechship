# Phase 2K Provenance Audit Report (K3)

**Role:** K3 — Provenance Engineer  
**Target:** `scripts/llm/provenance.py` (with test suite `tests/test_provenance.py`)  
**Mode:** Read-only inspection and inline Python probes (no production code or tests modified)

---

## 1. Existing Test Suite Baseline

**Command:**
```bash
cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/test_provenance.py
```

**Observed Output & Counts:**
- `SyntaxWarning` emitted on import at `scripts/llm/provenance.py:393` (`"\ "` invalid escape sequence).
- **Suite counts:** **13 passed, 0 failed, 13 total** (exit code `0`).
- All 13 unit checks pass, including `TRUST_LEVELS`, offline `0..2` range, URL validation, input anchor, no evidence, model claim, `verify_source_content` (`fetch=None`, mocked 200, `retrieved_at` + `source_hash`, 404, invalid URL), and `evidence_trust_level` combinations/capping.

---

## 2. Defect Summary Table

| Defect ID | Severity | Area | Summary |
|---|---|---|---|
| **K3-PR-01** | High | Confidence / Summary calculation | `summary["max_level"]` uses modal count (`max(level_counts, key=level_counts.get)`) instead of max non-zero trust level; causes `max_level=0, ok=False` even when a level-2 field exists. |
| **K3-PR-02** | High | Trust hierarchy | No primary vs. secondary vs. tertiary/aggregator/wikidata ordering; all `record["src"]` URLs flatten to `trust_level=2`. |
| **K3-PR-03** | High | Trust hierarchy / Verification | `verify_source_content()` grants `trust_level=4` for negated/refuting context and empty `claim=""`, accepts 3xx redirects as retrieved content, and grants `trust_level=2` for empty/invalid URLs when `fetch=None`. |
| **K3-PR-04** | High | Malformed provenance input | `TypeError` crashes on non-string items in `record["src"]` / `sources_consulted` (e.g. `int`, `tuple`), `AttributeError` on `bytes`/`int` bodies in `verify_source_content()`, and `TypeError` on `claim=None`. |
| **K3-PR-05** | Medium | Source-quality scoring / Malformed input | `evidence_trust_level()` crashes on `None`/`str` `trust_level`, elevates `float("nan")` to `4`, returns non-`int` for `float`/`bool`, and contradicts its docstring table (`unverifiable`/`conflicting` at level 3–4 returns `2` instead of `0`). |
| **K3-PR-06** | Medium | Conflicting sources & single-source reliance | `errors` and `flags` are hardcoded `[]`; `parsed["conflicts"]` and multi-URL citations are ignored, `set` iteration makes multi-URL selection hash-order dependent, and single-source / generic-page over-reliance is unflagged. |
| **K3-PR-07** | Medium | URL validation & trust inflation | Caller-supplied `sources_consulted` elevates unbacked URLs to `trust_level=2` when `record["src"]` is empty; `_WELL_FORMED_RE` accepts `"http://x"`; trailing sentence punctuation (`.`) breaks matching (`2 -> 1`). |
| **K3-PR-08** | Low | Missing provenance & import hygiene | Missing `record["src"]` with unverified model claims sets `summary["ok"] = True` (`max_level >= 1`); unescaped `\ ` in docstring at line 393 triggers `SyntaxWarning`. |

---

## 3. Detailed Probes Across All 7 Audit Categories

### Probe Category 1: Trust Hierarchy (Primary vs. Secondary vs. Tertiary Ordering)

#### Probe 1a — Primary vs. Secondary vs. Aggregator/Wikidata Source Ordering
- **Input:** `parsed` with 4 fields citing `.gov` (primary), Wikipedia article (secondary), `List_of_shipwrecks_in_1912` (aggregator), and `wikidata.org/wiki/Q25173` (wikidata), all present in `record["src"]`.
- **Command:**
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
  import sys; sys.path.insert(0, "scripts")
  from llm.provenance import assess_provenance
  print(assess_provenance(
      {"suggested_fields": {
          "date": {"value": "1912-04-15", "evidence": "https://www.archives.gov/titanic"},
          "vessel_type": {"value": "Passenger", "evidence": "https://en.wikipedia.org/wiki/Titanic"},
          "casualties": {"value": "1500", "evidence": "https://en.wikipedia.org/wiki/List_of_shipwrecks_in_1912"},
          "location_context": {"value": "Atlantic", "evidence": "https://www.wikidata.org/wiki/Q25173"},
      }},
      {"src": [
          "https://www.archives.gov/titanic",
          "https://en.wikipedia.org/wiki/Titanic",
          "https://en.wikipedia.org/wiki/List_of_shipwrecks_in_1912",
          "https://www.wikidata.org/wiki/Q25173",
      ]}
  ))'
  ```
- **Actual Output:**
  `{'fields': {'date': {'trust_level': 2, ...}, 'vessel_type': {'trust_level': 2, ...}, 'casualties': {'trust_level': 2, ...}, 'location_context': {'trust_level': 2, ...}}, 'summary': {'level_counts': {0: 0, 1: 0, 2: 4}, 'max_level': 2, 'ok': True}, 'errors': [], 'flags': []}`
- **Defect ID:** `K3-PR-02`
- **Severity:** High
- **Root Cause:** `assess_provenance()` (`scripts/llm/provenance.py:109-203`) places all well-formed URLs from `record["src"]` into a flat set `all_valid_urls` and assigns `trust_level=2` uniformly without consulting `scripts/source_quality.py` (`classify_source`) or distinguishing primary, secondary, and tertiary/aggregator sources.
- **Proposed Fix:** Integrate `source_quality.classify_source()` to attach `source_class` metadata per field and differentiate/flag `aggregator`, `wikidata`, and `unknown` sources relative to `primary` and `secondary` sources.

#### Probe 1b — Level-4 Negation Bypass, Empty Claim Match, 302 Redirect, and Invalid-URL Level-2 Default
- **Input:** (1) Refuting body `"Historical analysis shows this claim that it sank in 1942 is false and does NOT confirm the date."`; (2) `claim=""`; (3) HTTP `302` redirect body echoing claim; (4) `fetch=None` with `""` and `"not-a-url"`.
- **Command:**
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
  import sys; sys.path.insert(0, "scripts")
  from llm.provenance import verify_source_content
  print(verify_source_content("https://example.com", "sank in 1942",
      fetch=lambda u: (200, "Historical analysis shows this claim that it sank in 1942 is false and does NOT confirm the date.")))
  print(verify_source_content("https://example.com", "",
      fetch=lambda u: (200, "This long text confirms something completely unrelated to any claim.")))
  print(verify_source_content("https://example.com", "sank in 1942",
      fetch=lambda u: (302, "Redirecting: sank in 1942")))
  print(verify_source_content("", "claim", fetch=None))
  print(verify_source_content("not-a-url", "claim", fetch=None))'
  ```
- **Actual Output:**
  - Refuting body -> `{'verified': True, 'trust_level': 4, 'reason': 'retrieved passage directly supports claim with confirming context', ...}`
  - Empty claim `""` -> `{'verified': True, 'trust_level': 4, ...}`
  - HTTP `302` -> `{'verified': True, 'trust_level': 3, ...}`
  - `fetch=None` with `""` or `"not-a-url"` -> `{'verified': False, 'trust_level': 2, 'reason': 'retrieval_not_performed', ...}`
- **Defect ID:** `K3-PR-03`
- **Severity:** High
- **Root Cause:** In `verify_source_content()` (`scripts/llm/provenance.py:239-327`): (a) `fetch=None` returns `trust_level=2` before checking URL validity; (b) `status < 200 or status >= 400` accepts `3xx` redirects; (c) empty `claim` satisfies `"" in body_lower`; (d) `confirming_phrases` substring matching ignores negation words (`not`, `false`, `disproves`).
- **Proposed Fix:** Require `_is_well_formed_url(url)` before returning `trust_level=2` (else `0`) or calling `fetch`; reject non-2xx statuses (`status < 200 or status >= 300`); reject empty `claim`; and check for negation cues in the context window before upgrading to level 4.

#### Probe 1c — URL Precedence vs. Input Anchor & Trailing Punctuation Miss
- **Input:** (1) Evidence containing both an input anchor (`"Catalogue field states 1942 per https://example.com/ship"`); (2) Evidence with sentence-ending period (`"See https://example.com/ship."`).
- **Command:**
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
  import sys; sys.path.insert(0, "scripts")
  from llm.provenance import assess_provenance
  print("1c:", assess_provenance({"suggested_fields": {"date": {"value": "1942", "evidence": "Catalogue field states 1942 per https://example.com/ship"}}}, {"src": ["https://example.com/ship"]}))
  print("1d:", assess_provenance({"suggested_fields": {"date": {"value": "1942", "evidence": "See https://example.com/ship."}}}, {"src": ["https://example.com/ship"]}))'
  ```
- **Actual Output:**
  - `1c`: `trust_level: 2` (contradicts `docs/wreckship-improvement/phase2g/PHASE2G_PROVENANCE_REPORT.md`, which states input anchors cap at `1` even if a URL is present).
  - `1d`: `trust_level: 1, url: 'https://example.com/ship.', url_valid: True` (failed to match `example.com/ship`).
- **Defect ID:** `K3-PR-07`
- **Severity:** Medium
- **Root Cause:** `_URL_RE` (`scripts/llm/provenance.py:29`) matches trailing punctuation `.,;:!?` (unlike `scripts/llm/evidence.py`), and `if cited_valid_url is not None` (`line 173`) precedes `elif has_input_anchor`. Also `_norm_url` checks full normalized URL rather than host-only as documented in `provenance.py:9-10`.
- **Proposed Fix:** Strip trailing `.,;:!?` in `_find_urls()`, align documentation and precedence order, and validate netloc in `_is_well_formed_url()`.

---

### Probe Category 2: Source-Quality Scoring (Monotonic, No Overflow)

#### Probe 2a — Monotonicity Across `evidence_trust_level` Matrix (Safe Behavior)
- **Input:** All 4 classifications (`verified`, `plausible`, `unverifiable`, `conflicting`) × `trust_level` `0..4`.
- **Actual Output:**
  `{'verified': [0, 1, 2, 3, 4], 'plausible': [0, 1, 2, 3, 4], 'unverifiable': [0, 1, 2, 2, 2], 'conflicting': [0, 1, 2, 2, 2]}`
- **Assessment:** **Safe** for monotonicity (non-decreasing across `0..4`), and integer clamping `max(0, min(4, -10)) -> 0`, `max(0, min(4, 999)) -> 4` prevents integer overflow.

#### Probe 2b — `NaN` Overflow, Float/Bool Leakage, and Untrusted `sources_consulted` Score Inflation
- **Input:** `evidence_trust_level("verified", {"trust_level": tl})` for `tl` in `[float("nan"), 3.7, True]`; plus `assess_provenance` with `record["src"] = []` and `sources_consulted=["https://evil-or-hallucinated.example/fake"]`; plus `"http://x"`.
- **Command:**
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
  import sys; sys.path.insert(0, "scripts")
  from llm.provenance import evidence_trust_level, assess_provenance
  print("nan:", evidence_trust_level("verified", {"trust_level": float("nan")}))
  print("float:", evidence_trust_level("verified", {"trust_level": 3.7}))
  print("bool:", repr(evidence_trust_level("verified", {"trust_level": True})))
  print("sc:", assess_provenance({"suggested_fields": {"date": {"value": "1942", "evidence": "https://evil-or-hallucinated.example/fake"}}}, {"src": []}, sources_consulted=["https://evil-or-hallucinated.example/fake"]))
  print("short_url:", assess_provenance({"suggested_fields": {"date": {"value": "1942", "evidence": "http://x"}}}, {"src": ["http://x"]}))'
  ```
- **Actual Output:**
  - `nan: 4` (NaN silently promoted to max trust level `4`!)
  - `float: 3.7` (violates `-> int` and `TRUST_LEVELS`)
  - `bool: True`
  - `sc`: `{'date': {'trust_level': 2, 'reason': 'URL evil-or-hallucinated.example/fake validated in record sources, content not retrieved', ...}}`
  - `short_url`: `{'date': {'trust_level': 2, 'url': 'x', 'url_valid': True}}`
- **Defect ID:** `K3-PR-05` (`NaN`/float/bool) & `K3-PR-07` (`sources_consulted` / `_is_well_formed_url`)
- **Severity:** Medium
- **Root Cause:** In `evidence_trust_level()` (`line 416`), `min(4, float('nan'))` evaluates `nan < 4` (`False`) and returns `4`, and no type coercion/check rejects `float` or `bool`. In `assess_provenance()` (`line 127`), `all_valid_urls = record_src_normalized | sc_normalized` treats untrusted `sources_consulted` identically to `record["src"]`, and `_WELL_FORMED_RE` (`^https?://`) only checks scheme prefix.
- **Proposed Fix:** Require `isinstance(trust_level, int) and not isinstance(trust_level, bool)` (else `0`) in `evidence_trust_level()`; validate `urlparse(u).netloc` (requiring a valid host) in `_is_well_formed_url()`; only treat `record["src"]` as authoritative unless `sources_consulted` is explicitly verified against `record["src"]`.

---

### Probe Category 3: Conflicting Sources

#### Probe 3a — Disagreement Between Two Cited Sources and Populated `conflicts[]`
- **Input:** `parsed` with two conflicting URLs in `evidence` and an explicit `conflicts` entry; `record["src"]` containing both URLs.
- **Command:**
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
  import sys; sys.path.insert(0, "scripts")
  from llm.provenance import assess_provenance, evidence_trust_level
  print("P3a:", assess_provenance(
      {"suggested_fields": {"date": {"value": "1912-04-15", "evidence": "https://src-a.example/1912 says 1912-04-15 vs https://src-b.example/1913 says 1913"}},
       "conflicts": [{"field": "date", "catalogue": "1913", "observed": "1912-04-15"}]},
      {"src": ["https://src-a.example/1912", "https://src-b.example/1913"]}))
  print("P3b:", evidence_trust_level("conflicting", {"trust_level": 2}), evidence_trust_level("conflicting", {"trust_level": 3}))'
  ```
- **Actual Output:**
  - `P3a`: `{'fields': {'date': {'trust_level': 2, 'url': 'src-a.example/1912', 'url_valid': True}}, 'summary': {'level_counts': {0: 0, 1: 0, 2: 1}, 'max_level': 2, 'ok': True}, 'errors': [], 'flags': []}`
  - `P3b`: `2 2`
- **Defect ID:** `K3-PR-06` (and `K3-PR-05` for `evidence_trust_level` docstring mismatch)
- **Severity:** Medium
- **Root Cause:** `assess_provenance()` ignores `parsed.get("conflicts")`, hardcodes `"errors": []` and `"flags": []` (`lines 217-218`), and stores extracted URLs in an unordered `set` (`evidence_urls_normalized`), breaking after the first set match (`line 162`). Thus multi-URL disagreement is undetected and which URL becomes `url` is non-deterministic across `PYTHONHASHSEED`s. In `evidence_trust_level()`, `conflicting` + `trust_level >= 3` returns `2` rather than `0` (contrary to the docstring table at `line 397`).
- **Proposed Fix:** Preserve URL extraction order via a list, record all matched URLs, flag `conflicting_sources` when multiple URLs or `parsed["conflicts"]` affect a field, and resolve the `conflicting` policy mismatch between code and docstring.

---

### Probe Category 4: Missing Provenance (Record With No `src` Field)

#### Probe 4a — Missing `src` With Empty Evidence / Empty `suggested_fields` (Safe Behavior)
- **Input:** `record = {"name": "HMS Unknown", "date": "1942"}` (no `src` key) with empty evidence or `{}` `suggested_fields`.
- **Actual Output:** `trust_level: 0`, `summary: {'level_counts': {0: 1, 1: 0, 2: 0}, 'max_level': 0, 'ok': False}` (and `level_counts: {0: 0, 1: 0, 2: 0}, max_level: 0, ok: False` for empty `suggested_fields`).
- **Assessment:** **Safe** when evidence is empty.

#### Probe 4b — Missing `src` With Unverified Model Claim Returns `summary["ok"] = True`
- **Input:** `record = {"name": "HMS Unknown", "date": "1942"}` (no `src`) and `evidence="Sank in 1942 during convoy battle."`; also non-URL archival `src=["Lloyd's Register 1942"]`.
- **Command:**
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
  import sys; sys.path.insert(0, "scripts")
  from llm.provenance import assess_provenance
  print("4b:", assess_provenance({"suggested_fields": {"date": {"value": "1942", "evidence": "Sank in 1942 during convoy battle."}}}, {"name": "HMS Unknown", "date": "1942"}))
  print("4d:", assess_provenance({"suggested_fields": {"date": {"value": "1942", "evidence": "Per Lloyd\x27s Register 1942"}}}, {"name": "HMS Unknown", "src": ["Lloyd\x27s Register 1942"]}))'
  ```
- **Actual Output:**
  - `4b`: `{'fields': {'date': {'trust_level': 1, ...}}, 'summary': {'level_counts': {0: 0, 1: 1, 2: 0}, 'max_level': 1, 'ok': True}, 'errors': [], 'flags': []}`
  - `4d`: `{'fields': {'date': {'trust_level': 1, 'url': None, 'url_valid': None}}, 'summary': {'level_counts': {0: 0, 1: 1, 2: 0}, 'max_level': 1, 'ok': True}, 'errors': [], 'flags': []}`
- **Defect ID:** `K3-PR-08`
- **Severity:** Low
- **Root Cause:** `ok = max_level >= 1` (`line 209`) returns `True` when a record has zero sources (`src` absent) and the model supplies only an unverified claim (`trust_level=1`), without emitting any `missing_record_sources` flag. Non-URL archival references in `record["src"]` are also silently dropped (`_is_well_formed_url` fails).
- **Proposed Fix:** Emit a `"missing_record_sources"` flag when `all_valid_urls` is empty, and consider requiring `max_level >= 2` for `summary["ok"]`.

---

### Probe Category 5: Confidence / Summary Calculation Correctness (vs. Hand-Computed)

#### Probe 5a — `summary["max_level"]` and `summary["ok"]` Disagree With Hand-Computed Values
- **Input 1:** 1 field at `trust_level=2`, 2 fields at `trust_level=0`. **Hand-computed expected:** `level_counts={0: 2, 1: 0, 2: 1}`, `max_level=2`, `ok=True`.
- **Input 2:** 1 field at `trust_level=2`, 1 field at `trust_level=0` (tie). **Hand-computed expected:** `level_counts={0: 1, 1: 0, 2: 1}`, `max_level=2`, `ok=True`.
- **Input 3:** 1 field at `trust_level=2`, 2 fields at `trust_level=1`. **Hand-computed expected:** `level_counts={0: 0, 1: 2, 2: 1}`, `max_level=2`, `ok=True`.
- **Command:**
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
  import sys; sys.path.insert(0, "scripts")
  from llm.provenance import assess_provenance
  print("5a-1:", assess_provenance({"suggested_fields": {"date": {"value": "1942", "evidence": "https://example.com/ship"}, "vessel_type": {"value": "DD", "evidence": ""}, "casualties": {"value": "10", "evidence": ""}}}, {"src": ["https://example.com/ship"]})["summary"])
  print("5a-2:", assess_provenance({"suggested_fields": {"date": {"value": "1942", "evidence": "https://example.com/ship"}, "vessel_type": {"value": "DD", "evidence": ""}}}, {"src": ["https://example.com/ship"]})["summary"])
  print("5a-3:", assess_provenance({"suggested_fields": {"date": {"value": "1942", "evidence": "https://example.com/ship"}, "vessel_type": {"value": "DD", "evidence": "Model says DD"}, "casualties": {"value": "10", "evidence": "Model says 10"}}}, {"src": ["https://example.com/ship"]})["summary"])'
  ```
- **Actual Output:**
  - `5a-1`: `{'level_counts': {0: 2, 1: 0, 2: 1}, 'max_level': 0, 'ok': False}` (wrong `max_level` and wrong `ok`)
  - `5a-2`: `{'level_counts': {0: 1, 1: 0, 2: 1}, 'max_level': 0, 'ok': False}` (wrong `max_level` and wrong `ok`)
  - `5a-3`: `{'level_counts': {0: 0, 1: 2, 2: 1}, 'max_level': 1, 'ok': True}` (wrong `max_level`)
- **Defect ID:** `K3-PR-01`
- **Severity:** High
- **Root Cause:** `scripts/llm/provenance.py:206-207`:
  `max_level = max(level_counts, key=level_counts.get) if any(level_counts.values()) else 0`
  computes the mode (key with highest count) instead of the maximum trust level among non-zero entries.
- **Proposed Fix:** Replace line 206-207 with:
  `max_level = max((lvl for lvl, cnt in level_counts.items() if cnt > 0), default=0)`.

*(Note: Downstream in `scripts/quality_gate.py:249`, `provenance_quality = round(avg_trust / 4.0, 3)` maps offline `trust_level` `0..2` onto `0.0..0.5`, so max offline `provenance_quality` equals the neutral missing-provenance default `0.5`.)*

---

### Probe Category 6: Single-Source Over-Reliance

#### Probe 6a — All 4 Fields Rely on One Generic List Page URL
- **Input:** `date`, `vessel_type`, `casualties`, and `location_context` all cite `https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa`.
- **Command:**
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
  import sys; sys.path.insert(0, "scripts")
  from llm.provenance import assess_provenance
  u = "https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa"
  print(assess_provenance({"suggested_fields": {k: {"value": "x", "evidence": u} for k in ("date", "vessel_type", "casualties", "location_context")}}, {"src": [u]}))'
  ```
- **Actual Output:**
  `{'fields': {'date': {'trust_level': 2, ...}, 'vessel_type': {'trust_level': 2, ...}, 'casualties': {'trust_level': 2, ...}, 'location_context': {'trust_level': 2, ...}}, 'summary': {'level_counts': {0: 0, 1: 0, 2: 4}, 'max_level': 2, 'ok': True}, 'errors': [], 'flags': []}`
- **Defect ID:** `K3-PR-06`
- **Severity:** Medium
- **Root Cause:** `assess_provenance()` evaluates each field independently without tracking distinct cited URLs across fields or checking whether all fields depend on a single source (or single generic/aggregator URL). `flags` is always `[]`.
- **Proposed Fix:** Track distinct normalized URLs across `fields_result` (e.g., `summary["unique_sources"]`) and append `"single_source_reliance"` to `flags` when multiple fields all depend on a single source URL.

---

### Probe Category 7: Malformed Provenance Object

#### Probe 7a — Non-Dict Top-Level `parsed` / `record` (Safe Behavior)
- **Input:** `assess_provenance(None, None)` and `assess_provenance("bad", 123)`.
- **Actual Output:** Both return `{'fields': {}, 'summary': {'level_counts': {0: 0, 1: 0, 2: 0}, 'max_level': 0, 'ok': False}, 'errors': [], 'flags': []}` without crashing.
- **Assessment:** **Safe** at the top-level dict guard (`lines 102-103`).

#### Probe 7b — Malformed `record["src"]`, `sources_consulted`, `evidence_trust_level`, and `verify_source_content` Inputs
- **Input:** `record["src"] = 12345`; `record["src"] = ("https://a.com",)`; `sources_consulted = [123]`; `evidence_trust_level("verified", {"trust_level": None})`; `evidence_trust_level("verified", {"trust_level": "2"})`; `verify_source_content(..., fetch=lambda u: (200, b"claim"))`; `verify_source_content(..., None, fetch=lambda u: (200, "None of the crew survived."))`.
- **Command:**
  ```bash
  cd "/Users/eshtiaqahmad/ship wrech " && python3 -c '
  import sys; sys.path.insert(0, "scripts")
  from llm.provenance import assess_provenance, evidence_trust_level, verify_source_content
  for label, fn in [
      ("src_int", lambda: assess_provenance({"suggested_fields": {}}, {"src": 12345})),
      ("src_tuple", lambda: assess_provenance({"suggested_fields": {}}, {"src": ("https://a.com",)})),
      ("sc_int", lambda: assess_provenance({"suggested_fields": {}}, {"src": []}, sources_consulted=[123])),
      ("etl_none", lambda: evidence_trust_level("verified", {"trust_level": None})),
      ("etl_str", lambda: evidence_trust_level("verified", {"trust_level": "2"})),
      ("vsc_bytes", lambda: verify_source_content("https://example.com", "claim", fetch=lambda u: (200, b"claim"))),
      ("vsc_none_claim", lambda: verify_source_content("https://example.com", None, fetch=lambda u: (200, "None of the crew survived."))),
  ]:
      try:
          print(label, "->", fn())
      except Exception as e:
          print(label, "->", f"{type(e).__name__}: {e}")'
  ```
- **Actual Output:**
  - `src_int -> TypeError: expected string or bytes-like object, got 'int'`
  - `src_tuple -> TypeError: expected string or bytes-like object, got 'tuple'`
  - `sc_int -> TypeError: expected string or bytes-like object, got 'int'`
  - `etl_none -> TypeError: '<' not supported between instances of 'NoneType' and 'int'`
  - `etl_str -> TypeError: '<' not supported between instances of 'str' and 'int'`
  - `vsc_bytes -> AttributeError: 'bytes' object has no attribute 'encode'`
  - `vsc_none_claim -> TypeError: object of type 'NoneType' has no len()`
- **Defect ID:** `K3-PR-04` (for `assess_provenance` / `verify_source_content`) & `K3-PR-05` (for `evidence_trust_level`)
- **Severity:** High (`K3-PR-04`), Medium (`K3-PR-05`)
- **Root Cause:** Unchecked types before regex matching (`_is_well_formed_url`), tuple-to-list wrapping (`not isinstance(..., list)` wraps `tuple`), `.encode("utf-8")` on non-`str` bodies, `len(claim)` when `claim is None`, and `<` comparison on non-numeric `trust_level`. Also non-dict `suggested_fields` items (`{"date": "1942"}`) are silently skipped (`line 135`) without adding to `errors`.
- **Proposed Fix:** Enforce `isinstance(u, str)` in `_is_well_formed_url()`; accept `(list, tuple)` and record malformed elements in `errors`; decode `bytes` or reject non-`str` bodies in `verify_source_content()`; reject `None`/empty `claim`; and validate `trust_level` type in `evidence_trust_level()`.

---

## 4. Import Warning Note (`K3-PR-08`)

- **Command:** `cd "/Users/eshtiaqahmad/ship wrech " && python3 -W default tests/test_provenance.py`
- **Actual Output:** `/Users/eshtiaqahmad/ship wrech /scripts/llm/provenance.py:393: SyntaxWarning: "\ " is an invalid escape sequence. Such sequences will not work in the future. Did you mean "\\ "? A raw string is also an option.`
- **Proposed Fix:** Use a raw docstring `r"""` on `evidence_trust_level` (`line 388`) or escape `\\ ` on `line 393`.
