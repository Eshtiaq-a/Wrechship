# Phase 2F — V3 Regression & Security Audit

- **Agent:** V3 (security / checkpoint-integrity / regression verification)
- **Run at:** 2026-12-20 ~06:43–06:50 UTC
- **Repo root (exact, with trailing space):** `/Users/eshtiaqahmad/ship wrech `
- **Branch:** `phase2/security-and-ai-readiness`
- **Mode:** READ-ONLY wrt repo source. No source file modified, created, deleted, renamed, or git-touched. Sole created file: this report (and the connectivity JSON evidence capture specified in the task). No commit/push/reset/clean/stash.
- **Path hygiene confirmed:** `cd "/Users/eshtiaqahmad/ship wrech " && pwd` → `/Users/eshtiaqahmad/ship wrech ` (trailing space); `git rev-parse --show-toplevel` → `/Users/eshtiaqahmad/ship wrech` (git strips the display; matches root).

---

## Suite 1 — Authenticated LLM connectivity (`scripts/llm/test_connectivity.py --authenticated --json`)

Command (key loaded via `set -a; source .env; set +a`; key value never printed):

```bash
cd "/Users/eshtiaqahmad/ship wrech " && set -a; source .env; set +a; \
  export WRECKSHIP_LLM_BASE_URL="http://127.0.0.1:31415/v1" WRECKSHIP_LLM_MODEL="auto" && \
  python3 scripts/llm/test_connectivity.py --authenticated --json \
  > docs/wreckship-improvement/phase2f/evidence/v3_connectivity_auth.json 2>&1; echo "EXIT=$?"
```

**Actual output:** `EXIT=0`
**Evidence file:** `docs/wreckship-improvement/phase2f/evidence/v3_connectivity_auth.json` (506 lines, written this run)

Per-test summary (from the captured JSON):

| # | Test | Status | Key detail |
|---|------|--------|------------|
| 1 | server_up | **pass** | HTTP 401 without auth; `error.type=authentication_error` — server up, auth enforced, OpenAI-compatible error shape |
| 2 | openapi_available | **pass** | HTTP 200; 34 paths; `/v1/chat/completions` present; `response_format` declared |
| 3 | docs_available | **pass** | HTTP 200 (Swagger UI exposed) |
| 4 | models_list | **pass** | 344 models via adapter; `auto` alias present in model list + OpenAPI schema |
| 5 | chat_smoke | **pass** | HTTP 200; content `'OK'`; routed via `agnes/agnes-3.0-flash`; usage prompt=4178 completion=2 total=4180; 3391 ms |
| 5b | chat_json_mode | **pass** | HTTP 200; content `'{"ok": true}'`; direct `json.loads` parse OK |
| 6 | security_scrub | **pass** | key value absent from all captured output (table + JSON) |

Suite summary block: `{"pass": 7, "fail": 0, "blocked": 0, "skipped": 0, "ok": true, "exit_code": 0}`

**Verdict: PASS (7/7, exit 0)**

---

## Suite 2 — Render harness security (`node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security`)

Command:

```bash
cd "/Users/eshtiaqahmad/ship wrech " && node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security > /tmp/v3_harness_out.json 2>&1; echo "EXIT=$?"
```

**Actual output:** `EXIT=0` (single-line JSON; captured full file at `/tmp/v3_harness_out.json`)

Key facts from the JSON (verbatim fields):

- `harness_ok: true`; `intercepted_asset_fetches: 60`; `errors: []`
- Renderer: titanic / obrien / janga-siev-221 / steuben all HTTP 200, HTML, JSON-LD parsed, geo-coordinates present, 0 unresolved placeholders
- Note: for `steuben`, `canonical_ok: false` on the renderer (serves `.../wreck/general-von-steuben/` canonical while requested slug is `steuben`) — this is expected alias behavior; the dedicated `alias_canonical` check below confirms it is handled correctly
- `alias_canonical`: requested `steuben` → canonical `https://wrechship.pages.dev/wreck/general-von-steuben/`; `renderer_ok: true`, `api_ok: true`
- `bogus`: renderer 404 HTML (mentions wrecks dir); API bogus 404 JSON
- Security: raw slugs `%ZZ`, `%`, `wreck%`, `%E0%A4%A` → all 404, no exceptions, no URIError leaks (renderer + API)
- Quote records (obrien, janga-siev-221, norwest, nanao-one, glenlyon): data attributes all parse, gtag parses, aria labels clean, JSON-LD parses, titles correctly HTML-escaped in raw and contain unescaped name after decode — all `ok`
- Export formats (json/csv/kml/gpx for titanic + steuben): all 200 with correct content types
- Headers: `content_security_policy` and `x_content_type_options` present on renderer and API (200)
- `expectation_summary`: **all 11 fields `true`** (`raw_slugs_no_exception`, `raw_slugs_renderer_404`, `raw_slugs_api_404`, `no_urierror_leaks`, `quote_data_attributes_ok`, `quote_gtag_parses`, `quote_aria_ok`, `quote_jsonld_ok`, `alias_canonical_ok`, `exports_all_200`, `headers_present`)

**Verdict: PASS (exit 0, all expectations true)**

---

## Suite 3 — Pipeline tests (`python3 tests/pipeline_tests.py`)

Command: `cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/pipeline_tests.py > /tmp/v3_pipeline_out.txt 2>&1; echo "EXIT=$?"`

**Actual output:** `EXIT=0`

Last lines (tail of captured output):

```
----------------------------------------------------------------------
Ran 82 tests in 0.752s

OK
📦 Indexing 1 existing records...
🔍 Checking 2 new records...
✅ Deduplication complete
   New unique records: 1
   Duplicates found:   1
   Match details:      1
...
```

**Verdict: PASS (82 tests, OK, exit 0)**

---

## Suite 4 — Step-1 verification (`python3 tests/verify_step1.py`)

Command: `cd "/Users/eshtiaqahmad/ship wrech " && python3 tests/verify_step1.py > /tmp/v3_step1_out.txt 2>&1; echo "EXIT=$?"`

**Actual output:** `EXIT=0`

Last lines (tail of captured output):

```
  ✅   PASS: unnamed-shipwreck-canmore-237837: 200 OK
  ✅   PASS: unnamed-shipwreck-canmore-237837: CORS *
  ✅   PASS: unnamed-shipwreck-canmore-237837: JSON content-type
  ✅   PASS: unnamed-shipwreck-canmore-237837: type Feature
  ✅   PASS: unnamed-shipwreck-canmore-237837: geometry Point
  ✅   PASS: unnamed-shipwreck-canmore-237837: lon -0.831705 valid
  ✅   PASS: unnamed-shipwreck-canmore-237837: lat 60.788655 valid
  ✅   PASS: bogus slug not handled correctly: {'status': 404, 'is_json': True}

======================================================================
SUMMARY
======================================================================
  ✅ Dist file count < 18,000: PASS
  ✅ index.json covers all slugs: PASS
  ✅ Shard chunks < 20MB: PASS
  ✅ Sitemaps complete & correct: PASS
  ✅ robots.txt references sitemap: PASS
  ✅ Renderer smoke test: PASS
  ✅ GeoJSON API smoke test: PASS

ALL CHECKS PASSED ✅
```

**Verdict: PASS (exit 0, all 7 summary checks PASS)**

---

## Suite 5 — Quality scorer (`python3 scripts/quality_score.py`)

Pre-run inspection: file header states it **writes** `data/quality/records.json` + `index.json` (its own output dir), reads `data/incidents.js` read-only via `node scripts/incidents_io.mjs load`, and reads `dist/data/shards/*`. It does NOT write to `data/incidents.js` or `dist/`. Per task instructions, run permitted with the noted caveat that it rewrites its own `data/quality/*` outputs.

Command: `cd "/Users/eshtiaqahmad/ship wrech " && python3 scripts/quality_score.py > /tmp/v3_quality_out.txt 2>&1; echo "EXIT=$?"`

**Actual output:** `EXIT=0`

```
Loading catalogue from data/incidents.js...
Loaded 20930 records
Quality scoring complete: 20930 records
Tier distribution: A=130, B=4429, C=16371, D=0
Written to /Users/eshtiaqahmad/ship wrech /data/quality
```

Plus 2 `DeprecationWarning`s (`datetime.utcnow()`) at lines 370/402 — non-fatal, cosmetic. Catalogue count matched the 20,930 gate.

**Note (expected side effect):** this run legitimately rewrote `data/quality/records.json` and `data/quality/index.json` — both appear as `M` in `git status` (see Suite 7). This is the script's declared behavior, not a source modification.

**Verdict: PASS (exit 0)**

---

## Suite 6 — Checkpoint integrity spot-check (read-only)

Files read (unmodified): `data/enrichments/pilot/.checkpoint.json`, `pilot_summary.json`, `pilot_results.json`, `pilot_execution.log`.

### State seen during audit (06:43–06:47 UTC)

**`pilot_execution.log` shows THREE runs on 2026-12-20:**

1. **Run 1 (06:38:12):** dry-run preview of 20 slugs; checkpoint reset/archived as `.checkpoint.json.stale-20261220T063812Z`
2. **Run 2 (06:38:23 → 06:42:11):** LIVE. `REJ titanic [perturbation_missed]`, `REJ wilhelm-gustloff [perturbation_missed]`, `OK royal-oak processed` (nemotron-3.5-lightning-30b-a3b, 45982 ms, 4561 tokens). `SUMMARY {"unknown": 3}`; finished exit 0. `pilot_results.json` + `pilot_summary.json` (generated_at 06:42:11) belong to this run.
3. **Run 3 (06:43:09 → still in progress at time of reading):** LIVE. `REJ titanic`, `REJ wilhelm-gustloff`, `SKIP royal-oak already processed`, `OK empress-of-ireland processed` (06:45:57), `OK unnamed-shipwreck-canmore-289544 processed` (06:47:22, 85730 ms). Remaining DRY-previewed slugs (canmore-289542, -289540, -289539, -289528, globe-star-ship, katina-p, sunny-south-clipper, gulland-t239, cyclops, laconia, caribou, juneau, khukri, dorsetshire, lexington) may still be pending at read time — a live pilot run was in progress concurrently, as anticipated; state observed, not modified.

### Checkpoint outcomes (final snapshot read ~06:48 UTC)

```json
{
  "titanic": "validation_rejected",
  "wilhelm-gustloff": "validation_rejected",
  "royal-oak": "processed",
  "empress-of-ireland": "processed",
  "unnamed-shipwreck-canmore-289544": "processed"
}
```

No outcome is `"unknown"` in the checkpoint. Every slug with outcome `processed` has its artifact present (`royal-oak.json`, `empress-of-ireland.json`, `unnamed-shipwreck-canmore-289544.json`); rejected slugs also retain their attempted artifacts (`titanic.json`, `wilhelm-gustloff.json`), consistent with the `artifact` field in results.

### Inconsistencies / observations (non-blocking)

1. **`pilot_summary.json` counts key is `"unknown": 3`** (run 2, exit_code 0) while the run 2 checkpoint outcomes were 2×`validation_rejected` + 1×`processed`. The summary collapses all outcomes under an `"unknown"` label, so the success criterion "≥3 successfully enriched eligible records" cannot be judged from the summary alone — it is a reporting-labeling quirk of `pilot_summary.json`, not a checkpoint defect. The authoritative per-slug state is the checkpoint, which is consistent.
2. **`pilot_results.json` lags behind run 3** — it contains only run 2's 3 entries, while run 3 has since processed 2 more slugs (artifacts on disk but not yet in results). Expected: results/summary are written at run completion, and run 3 was still in progress. Not a defect at time of observation.
3. Two stale checkpoint archives exist (`.checkpoint.json.stale-2026-12-20`, `.checkpoint.json.stale-20261220T063812Z`) — normal archival behavior of the reset step.

**Verdict: PASS (checkpoint internally consistent, no unknown outcomes, artifacts present for processed slugs; one summary-labeling quirk noted, run 3 in progress at read time)**

---

## Suite 7 — Security spot-check (read-only)

Commands run: `git status --short --branch`, `git diff --stat`, `git ls-files .env`, `git check-ignore -v .env`, `grep -rIl "sk-" .github scripts functions`, and a strict `grep -rInE "sk-[A-Za-z0-9_-]{16,}"` follow-up.

**Findings:**

- **`.env` is NOT tracked:** `git ls-files .env` → empty. `.env` is gitignored via `.gitignore:2` (confirmed by `git check-ignore -v .env` → `.gitignore:2:.env`).
- **No API keys in tracked files under `.github`/`scripts`/`functions`:** the loose `sk-` substring grep hit 3 files, but each was verified to be a benign substring, and the strict key-pattern grep (`sk-[A-Za-z0-9_-]{16,}`) matched **nothing**:
  - `scripts/enrich_pilot.py:445` → `"id": f"wsk-{slug}"` (id prefix, not a key)
  - `scripts/qa/seo_baseline.mjs:231` → `['kursk-k-141', 'k-141-kursk']` (ship slug test data)
  - `scripts/quality_score.py:378` → `"id": f"wsk-{slug}"` (id prefix, not a key)
- **Modified tracked files:**
  - `M data/quality/index.json`, `M data/quality/records.json` — side effect of Suite 5's declared behavior (rewriting its own output dir); expected, not a source change
  - `M scripts/enrich_pilot.py` (±1204 lines) — modified by Phase 2F work (other agents' deliverable; untouched by this audit)
  - `M tests/slug_name_map.json` — modified by Phase 2F work; untouched by this audit
- **Untracked (new):** `.tmpfn/`, several root-level analysis/report files (`analyze_coords.py`, `coordinate_analysis.cjs`, `coordinate_report_data.json`, `generate_report.cjs`, `COORDINATE_ACCURACY_REPORT.md`, `FUNCTIONS_AUDIT_REPORT.md`, `globe/ARCHITECTURE_REGRESSION_REPORT.md`), `data/enrichments/` (the live pilot run's output dir), and `docs/wreckship-improvement/...` reports + `docs/wreckship-improvement/phase2f/` (this audit's evidence) + a typo dir `docs/wrekship-improvement/`.
- Nothing committed, pushed, reset, cleaned, or stashed.

**Verdict: PASS (env untracked & gitignored; no real key material in tracked paths)**

---

## Suite 8 — `data/incidents.js` untouched confirmation

Commands: `git status --short -- data/incidents.js` and `git diff --stat -- data/incidents.js`.

**Actual output:** both produced **empty output**, exit 0. `data/incidents.js` is neither modified nor untracked-dirty.

**Verdict: PASS (file untouched)**

---

## Final Verdict Table

| # | Suite | Command | Exit | Pass/Fail | Evidence |
|---|-------|---------|------|-----------|----------|
| 1 | Authenticated LLM connectivity | `python3 scripts/llm/test_connectivity.py --authenticated --json` | 0 | **PASS** (7/7) | `docs/wreckship-improvement/phase2f/evidence/v3_connectivity_auth.json` (summary pass=7 fail=0; chat_smoke routed `agnes/agnes-3.0-flash`; security_scrub clean) |
| 2 | Render harness security | `node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security` | 0 | **PASS** | `/tmp/v3_harness_out.json` — `expectation_summary` all-true (raw-slug 404s, no URIError leaks, quote escaping OK, alias canonical OK, exports 200, CSP/nosniff headers) |
| 3 | Pipeline tests | `python3 tests/pipeline_tests.py` | 0 | **PASS** | `/tmp/v3_pipeline_out.txt` — "Ran 82 tests in 0.752s / OK" |
| 4 | Step-1 verification | `python3 tests/verify_step1.py` | 0 | **PASS** | `/tmp/v3_step1_out.txt` — "ALL CHECKS PASSED ✅" (dist count, index coverage, shards, sitemaps, robots, renderer + GeoJSON API smoke) |
| 5 | Quality scorer | `python3 scripts/quality_score.py` | 0 | **PASS** | `/tmp/v3_quality_out.txt` — 20,930 records loaded, tiers A=130 B=4429 C=16371 D=0; note: rewrote its own `data/quality/*` outputs (declared behavior); 2 `utcnow` deprecation warnings |
| 6 | Checkpoint integrity | read `.checkpoint.json` / `pilot_summary.json` / `pilot_results.json` / `pilot_execution.log` | n/a (read-only) | **PASS** (with noted quirks) | 5 checkpoint outcomes, none `unknown`; artifacts present for all processed slugs; `pilot_summary.json` uses an `"unknown"` counts label for run-2 outcomes; run 3 live at read time |
| 7 | Security spot-check | `git status` / `git diff --stat` / `git ls-files .env` / key greps | 0 | **PASS** | `.env` untracked + gitignored; strict `sk-…{16,}` grep: no matches; 3 benign `sk-` substrings identified; `data/quality/*` M entries are Suite-5 side effects |
| 8 | incidents.js untouched | `git status --short -- data/incidents.js` / `git diff --stat` (same) | 0 | **PASS** | both commands: empty output |

## Overall

**All 8 suites/spot-checks PASS.** No blocker was hit by this agent. The only items to forward are (a) the `pilot_summary.json` `"unknown"` counts-label quirk (suite 6) and (b) confirmation that run 3 of the live pilot had not yet written its final results/summary at read time (06:47:22 UTC). Neither blocks Phase 2F sign-off from a regression standpoint.
