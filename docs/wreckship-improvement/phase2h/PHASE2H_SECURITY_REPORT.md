# PHASE 2H — INDEPENDENT SECURITY AUDIT REPORT

**Auditor:** Agent H2 (independent, read-only)
**Date:** 2026-12-22
**Repository:** `/Users/eshtiaqahmad/ship wrech ` (trailing space)
**Branch:** `phase2/security-and-ai-readiness`
**HEAD at audit:** `2d2830e56b56786a58fd81c2b1b36753b277719e` (verified via `git rev-parse HEAD`)
**Compared against:** `docs/wreckship-improvement/PHASE2D_SECURITY_IMPLEMENTATION_REPORT.md`, `docs/wreckship-improvement/PHASE2D_TEST_RESULTS.md`

---

## 1. Verdict Summary

| # | Test | Verdict | Phase 2D claim | Notes |
|---|------|---------|----------------|-------|
| 1 | Security harness (`render_harness.mjs --security`) | **PASS** | PASS (11/11 expectations TRUE) | Re-run: 11/11 TRUE |
| 2 | Malformed URI handling (`%ZZ`, `%`, `wreck%`, `%E0%A4%A`) | **PASS** | 404, no URIError | 404 on renderer + API, no exceptions |
| 3 | HTML escaping in titles (5 quote records) | **PASS** | VERIFIED | Titles entity-escaped; JSON-LD + aria OK |
| 4 | Attribute injection (`data-attributes`) | **PASS** | escJsonAttr 11/11 PASS | 17/17 values parse after unescape |
| 5 | Script injection (gtag) | **PASS** | parses correctly | `new Function()` syntax check passes |
| 6 | JSON-LD parsing | **PASS** | PASS | 1 block, parses, name round-trips |
| 7 | CSP headers present | **PASS** | byte-identical, SHA `4bf05d38…` | SHA-256 match confirmed on 3 sources |
| 8 | API exports (json/csv/kml/gpx × titanic, steuben) | **PASS** | PASS | 8/8 → 200 with correct content-types |
| 9 | Alias canonical URLs (steuben → general-von-steuben) | **PASS** | VERIFIED | Renderer + API both resolve |
| 10 | F3 raw-text sink fix (A1 table) | **WARNING** | Claimed "✅ VERIFIED" | **NOT in code** — see §3.2 |
| 11 | CI pipeline green | **NOT VERIFIED** | GREEN | Local re-run green; GitHub run not observed (no network) |
| 12 | Harness title/canonical per-slug flags | **PASS** (expected behavior) | n/a | See §3.3 — not defects |

**Overall: 9 PASS / 2 WARNING / 1 NOT VERIFIED / 0 FAIL.** All executable security tests pass at HEAD. One claim in the Phase 2D A1 table is contradicted by the code (F3), and one open issue was already correctly disclosed by Phase 2D in its "Open Issues" section — the contradiction is between the A1 table and reality, not between the fix and reality.

**Audit environment note:** `dist/` was wiped mid-audit by a concurrent build from another process (observed 2026-12-23 04:06 local, after my 03:22 build). First `verify_step1.py` run consequently reported sitemap/index FAILs. After re-running the full CI prep chain (`npm run build` → `generate_shards.py` → `generate_sitemaps.py --dist-only`), **all checks pass**. Treat any interleaved-run failures as artifact-staleness, not regressions. Local concurrent builds also explain why only one agent should own `dist/` at a time.

---

## 2. Test Evidence (actual command output)

### Test 1 — Security harness

```
$ node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security
```

`expectation_summary` (full JSON preserved at `docs/wreckship-improvement/phase2h/h2_security_summary_evidence.json`):

```
raw_slugs_no_exception:     true
raw_slugs_renderer_404:     true
raw_slugs_api_404:          true
no_urierror_leaks:          true
quote_data_attributes_ok:   true
quote_gtag_parses:          true
quote_aria_ok:              true
quote_jsonld_ok:            true
alias_canonical_ok:         true
exports_all_200:            true
headers_present:            true
```

### Test 2 — Malformed URI handling

```
raw_slugs:
  '%ZZ':     renderer={status:404, exception:false, urierror_leaks:false}  api={status:404, exception:false, urierror_leaks:false}
  '%':       renderer={status:404, exception:false, urierror_leaks:false}  api={status:404, exception:false, urierror_leaks:false}
  'wreck%':  renderer={status:404, exception:false, urierror_leaks:false}  api={status:404, exception:false, urierror_leaks:false}
  '%E0%A4%A':renderer={status:404, exception:false, urierror_leaks:false}  api={status:404, exception:false, urierror_leaks:false}
```

Matches `functions/wreck/[slug].js` L313–318 (try/catch around `decodeURIComponent`, falls through to 404) and `functions/api/wreck/[slug].js` L45–53 (same pattern). Matches Phase 2D A1/A2 claims.

### Test 3 — HTML escaping in titles

Quote records (names resolved from `dist/data/shards/`):

| Slug | Name | Title emitted | `data-attributes` | gtag | aria | JSON-LD |
|------|------|---------------|-------------------|------|------|---------|
| obrien | `USS O'Brien` | `USS O&#39;Brien — Shipwreck Details \| Wreckship` | 16/16 parse | parses | ok | parses |
| janga-siev-221 | `Janga ("SIEV-221")` | `Janga (&quot;SIEV-221&quot;) — Shipwreck Details \| Wreckship` | 17/17 parse | parses | ok | parses |
| norwest | `Nor'West` | `Nor&#39;West — Shipwreck Details \| Wreckship` | 16/16 parse | parses | ok | parses |
| nanao-one | `Nan'ao One` | `Nan&#39;ao One — Shipwreck Details \| Wreckship` | 16/16 parse | parses | ok | parses |
| glenlyon | `SS Glenlyon` | `SS Glenlyon — Shipwreck Details \| Wreckship` | 16/16 parse | parses | ok | parses |

### Test 4 — Attribute injection

Independent probe (not in harness) on `janga-siev-221`:

```json
{ "attr_injection": { "single_quoted_count": 17, "double_quoted_count": 0,
    "all_parse": true, "errors": [], "script_breakout_detected": false },
  "aria_labels": { "count": 3,
    "sample_with_name": ["Janga (&quot;SIEV-221&quot;) — Shipwreck Details"] } }
```

All 17 `data-attributes='…'` values JSON-parse after HTML-unescaping; no `<script>` breakout inside any attribute value; aria-label values contain only escaped quotes.

### Test 5 — Script injection (gtag)

```
{ "gtag": { "found": true, "parses": true } }
```

Inline `wreck_name` script found and syntax-checks via `new Function(body)` (harness `secGtagScript`), matching Phase 2D A4 "Janga name parses correctly".

### Test 6 — JSON-LD parsing

```
{ "jsonld": { "blocks": 1, "parses": true, "name": "Janga (\"SIEV-221\")", "error": null } }
```

One `application/ld+json` block per page; `JSON.parse` succeeds; `name` round-trips exactly (escaped `"` in source decodes to the real name). `<` in JSON is escaped to `\u003c` at `functions/wreck/[slug].js` L941 (`schemaJson = JSON.stringify(schema, null, 2).replace(/</g, '\\u003c')`).

### Test 7 — CSP headers present

```
$ python3 byte-compare across three sources:
_headers CSP chars:      815
helper CSP chars:        815
BYTE-IDENTICAL:          True
_headers sha256:  4bf05d38a365dbcab11bb7ab0477bf7289a77da20e7329bf682369a126c7b9ff
helper   sha256:  4bf05d38a365dbcab11bb7ab0477bf7289a77da20e7329bf682369a126c7b9ff
netlify.toml CSP byte-identical: True (len 815)
```

- Byte-identical across `_headers`, `functions/_security-headers.js`, and `netlify.toml` — SHA-256 `4bf05d38…` **matches the Phase 2D A4 claim exactly**.
- Runtime probe: renderer response carries `content-security-policy: true`, `x-content-type-options: true`; API response same (harness `headers` block). Headers also present on 404 responses (run against `notFoundResponse`, which spreads `securityHeaders()`).

### Test 8 — API exports

| Slug | Format | Status | Content-Type |
|------|--------|--------|--------------|
| titanic | json | 200 | application/geo+json;charset=UTF-8 |
| titanic | csv | 200 | text/csv;charset=UTF-8 |
| titanic | kml | 200 | application/vnd.google-earth.kml+xml;charset=UTF-8 |
| titanic | gpx | 200 | application/gpx+xml;charset=UTF-8 |
| steuben | json | 200 | application/geo+json;charset=UTF-8 (`properties.slug` = `general-von-steuben`) |
| steuben | csv | 200 | text/csv;charset=UTF-8 |
| steuben | kml | 200 | application/vnd.google-earth.kml+xml;charset=UTF-8 |
| steuben | gpx | 200 | application/gpx+xml;charset=UTF-8 |

All four handlers spread `securityHeaders()` (verified in source, L179/204/226/242 of `functions/api/wreck/[slug].js`).

### Test 9 — Alias canonical URLs

```
alias_canonical: {
  "requested": "steuben",
  "expected_canonical": "https://wrechship.pages.dev/wreck/general-von-steuben/",
  "renderer_status": 200,  "renderer_canonical": "https://wrechship.pages.dev/wreck/general-von-steuben/",
  "api_status": 200,       "api_canonicalUrl":  "https://wreckship.pages.dev/wreck/general-von-steuben/",
  "api_slug": "general-von-steuben",
  "renderer_ok": true, "api_ok": true
}
```

Alias map in `dist/data/shards/index.json`: `{"steuben":"general-von-steuben","doña-paz":"dona-paz","dongfang-zhi-xing":"dong-fang-zhi-xing","kursk-k-141":"k-141-kursk","kursk":"k-141-kursk"}`.

---

## 3. Findings

### 3.1 Phase 2D claims that reproduce exactly

1. **CSP byte-identity + SHA-256** — matches A4 to the byte and hash.
2. **Raw-slug 404s / no URIError** — matches A1/A2 (P2 fix).
3. **Quote-record escaping (data-attributes, gtag, aria, JSON-LD)** — matches A1/A8.
4. **Alias canonical resolution** — matches A1/A2/A7.
5. **Export format handlers with security headers** — matches A2.
6. **Pipeline tests: `Ran 82 tests in 0.347s / OK`** — matches PHASE2D_TEST_RESULTS.
7. **verify_step1: 157 PASS lines, 0 FAIL, `ALL CHECKS PASSED`** — matches (Phase 2D reported 165 assertions in an earlier run; current suite reports 157 PASS lines — see §3.4).
8. **Quality score: `20930 records`, tiers `A=130, B=4429, C=16371, D=0`** — identical to Phase 2D output, parse guard OK.

### 3.2 WARNING — A1 table claims `escHtml()` applied to `sea`/`formattedDate`/`deathsDisplay`/`precisionBadge`; it is not in the code

Phase 2D A1 row: *"Raw data in HTML text contexts → Added `escHtml()` for `sea`, `formattedDate`, `deathsDisplay`, `precisionBadge` — VERIFIED"*.

Actual code at `functions/wreck/[slug].js` (HEAD `2d2830e5`) interpolates these fields **raw**:

- L752: `<span class="coord-value">${deathsDisplay}</span>`
- L780: `<div class="v">${formattedDate}</div>`
- L784: `<div class="v">${deathsDisplay}</div>`
- L792: `<div class="v">${sea}</div>`
- L800: `<div class="v">${precisionBadge}</div>`

`grep` for `escHtml(sea)|escHtml(formattedDate)|escHtml(deathsDisplay)|escHtml(precisionBadge)` returns nothing. The same report's "Open Issues Noted #1 (F3)" correctly lists these exact lines as raw sinks and defers the fix — so the A1 table overstates completion while the Open Issues section is accurate. **Risk today is low** (these fields derive from numbers, a static badge map, and `formatDate`, which returns either `Unknown` or the raw date string), but they remain latent XSS sinks if LLM-enriched data ever populates them. The Phase 2D recommendation to add `escHtml()` as a fast-follow stands; A1's table row should be corrected.

### 3.3 Expected behaviors that look like failures but are not

- **`title_contains_name=false` in the harness smoke section for every slug:** the harness was invoked without the optional slug-name JSON argument, so `names[slug]` is null and the flag is `!!name && …` = false. The security section's independent `title_contains_unescaped_name` check (names resolved from shards) is `true` for all 5 quote records. Not a defect.
- **`canonical_ok=false` for `steuben`:** the harness computes the expected canonical from the *requested* slug, but the renderer correctly emits the *resolved* alias canonical (`general-von-steuben`). The dedicated alias check (`alias_canonical_ok=true`) is the correct oracle and passes. This is the alias fix working as claimed.

### 3.4 Minor variances vs Phase 2D numbers (not failures)

- `verify_step1.py` reports **157 PASS lines** vs Phase 2D's "165 assertions" — different counting basis (per-check `PASS:` lines vs assertion count inside checks); suite result is `ALL CHECKS PASSED` either way.
- `enrich_pilot.py --dry-run` now reports `{"dry_run_previewed": 2, "skipped:checkpoint_processed": 18}` vs Phase 2D's "20 records prepared" — a run checkpoint (`data/enrichments/pilot/.checkpoint.json`, present in `git status` as untracked) now short-circuits 18 already-processed records. Deterministic given the checkpoint; no security impact.
- `find dist -type f | wc -l` → **7,678** vs Phase 2D's 7,596 — dist content shifted slightly since (still ≪ 18,000 limit).

### 3.5 Process observation

`dist/` was wiped and rebuilt by a concurrent process during the audit. Any CI-vs-local disagreement should first be checked for build/prep skew (`npm run build` → `generate_shards.py` → `generate_sitemaps.py --dist-only` must all precede test suites), since harness tests hard-depend on `dist/data/shards/*`.

---

## 4. Conclusion

At HEAD `2d2830e56b56786a58fd81c2b1b36753b277719e`, all nine requested security tests **PASS with evidence reproduced locally**. The Phase 2D security reports are substantially accurate; the single correction needed is the A1 table's overclaim that F3 raw-text sinks were patched (they were not; the Open Issues section already tracks them). CSP remains byte-identical across `_headers`, the Functions helper, and `netlify.toml`, with the exact SHA-256 Phase 2D recorded. Live GitHub CI status was not verifiable from this environment (no network) — the full local equivalent of the Phase 2 CI job (build + shards + sitemaps + pipeline tests + verify_step1 + security harness + quality score + parse guard + pilot dry-run) was executed and is green.
