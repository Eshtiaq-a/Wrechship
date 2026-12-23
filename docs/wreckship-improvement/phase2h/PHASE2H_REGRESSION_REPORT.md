# Phase 2H — Regression & Build Audit Report

**Agent:** H7 (Regression & Build Auditor)
**Date:** 2026-12-23
**Repository:** `/Users/eshtiaqahmad/ship wrech ` (note trailing space)
**Branch:** `phase2/security-and-ai-readiness`
**HEAD:** `2d2830e56b56786a58fd81c2b1b36753b277719e`

> **Workspace-state caveat.** This workspace is shared with other agents. During the audit,
> `dist/` was being rebuilt concurrently (verified via `stat` timestamps and re-running tests).
> Several first-run failures (sitemaps, shards-index lookups) were caused by reading `dist/`
> mid-build. Every test below was re-run against a stable `dist/`; the stable-state result is
> the authoritative one. This is noted as WARNING where relevant.

---

## Summary Table

| # | Test | Status | Result (stable state) |
|---|------|--------|-----------------------|
| 1 | `python3 tests/pipeline_tests.py` | ✅ **PASS** | 82 tests, OK, exit 0 |
| 2 | `python3 tests/verify_step1.py` | ⚠️ **WARNING→PASS** | 165 PASS, exit 0 (was FAIL on mid-build dist) |
| 3 | `node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security` | ✅ **PASS** | 11/11 expectations true, gate PASS |
| 4 | `python3 scripts/llm/test_connectivity.py --authenticated` | ⚠️ **BLOCKED** (env) | 4 pass / 3 blocked (no API key in audit shell) |
| 5 | `python3 scripts/quality_score.py` | ✅ **PASS** | 20,930 records, exit 0 |
| 6 | `python3 tests/test_evidence.py` | ⚠️ **FAIL (WIP) / PASS (HEAD)** | 31/32 in working tree; 19/19 at committed HEAD |
| 7 | `python3 tests/test_provenance.py` | ✅ **PASS** | 13/13, exit 0 |
| 8 | `python3 tests/test_coordinate_guard.py` | ✅ **PASS** | 43/43, exit 0 |
| 9 | `python3 tests/test_prompts_pv2.py` | ✅ **PASS** | 19/19, exit 0 |
| 10 | `python3 tests/test_quality_gate.py` | ❌ **FAIL** | ModuleNotFoundError `scripts` (path bug) |
| 11 | `python3 tests/test_quality_ids.py` | ✅ **PASS** | exit 0 (needs dist/shards present) |
| 12 | `python3 tests/test_source_quality.py` | ✅ **PASS** | 15/15, exit 0 (needs dist/shards present) |
| 13 | `node scripts/build.mjs` | ✅ **PASS** | build complete, exit 0 |

---

## Detailed Findings

### 1. `python3 tests/pipeline_tests.py` — ✅ PASS (82/82)

```
Ran 82 tests in 0.399s
OK
```
Exit 0. Committed-HEAD run also `OK` (82 tests). **Passes at both HEAD and working tree.**

### 2. `python3 tests/verify_step1.py` — ⚠️ WARNING → ✅ PASS

First run (mid-build `dist/`): exit 1 — `Sitemaps complete & correct: FAIL` and
`index.json missing`. After the concurrent build settled, re-run:

```
  ✅   PASS: 7678 files (< 18000)
  ✅   PASS: all 20930 catalogue slugs present in index.json
  ✅   PASS: all 28 chunks exist, max size 0.43MB < 20MB
  ✅   PASS: all 21091 URLs use https://wrechship.pages.dev
  ✅   PASS: no localhost URLs
  ✅   PASS: no duplicate URLs
  ✅   PASS: all 21087 expected URLs present
  ✅   PASS: no extra wreck URLs
  ✅   PASS: robots.txt contains Sitemap: reference
  ...
ALL CHECKS PASSED ✅
```
Exit 0, 165 PASS lines, all 7 high-level checks PASS. **The single FAIL was a mid-build race
condition, not a code defect.** Note: 7,678 dist files is well under the 18,000 deploy limit.

### 3. Render harness security suite — ✅ PASS (11/11 expectations)

Command exit 0. `harness_ok: true`, `fatal: null`, `security.error: null`.

`expectation_summary` (all 11 true):
```json
{
  "raw_slugs_no_exception": true,
  "raw_slugs_renderer_404": true,
  "raw_slugs_api_404": true,
  "no_urierror_leaks": true,
  "quote_data_attributes_ok": true,
  "quote_gtag_parses": true,
  "quote_aria_ok": true,
  "quote_jsonld_ok": true,
  "alias_canonical_ok": true,
  "exports_all_200": true,
  "headers_present": true
}
```
- Raw malformed slugs probed: `%ZZ`, `%`, `wreck%`, `%E0%A4%A` — all renderer+api status **404**, no URIError leaks.
- Quote-bearing records: `obrien`, `janga-siev-221`, `norwest`, `nanao-one`, `glenlyon` — all `data_attributes_json_ok: true`, `gtag_parses: true`.
- Renderer results: `titanic`/`obrien`/`janga-siev-221`/`steuben` all status **200**; GeoJSON all **200**.
- Independent gate evaluation (re-implemented per workflow's Python gate): **PASS**.

**Note (WARNING, not a defect):** the `steuben` renderer record shows `canonical_ok: false` because
`steuben` is an alias whose canonical is `general-von-steuben` (shards index `aliases = {steuben: general-von-steuben}`).
The harness renders `https://wrechship.pages.dev/wreck/general-von-steuben/` (the correct canonical),
and the security suite's `alias_canonical_ok: true` confirms alias resolution works. This is expected
alias behaviour, not a regression.

### 4. FreeLLMAPI connectivity — ⚠️ BLOCKED (authenticated) / ✅ PASS (unauthenticated)

`test_connectivity.py --authenticated` requires `FREELLMAPI_API_KEY` in the environment.
The audit shell does not have it set (the script is designed to read the key only from the
env, never from disk — verified in the script source). Local FreeLLMAPI **is** up (`http://127.0.0.1:31415/health` → HTTP 200).

Unauthenticated run (exit 0):
```
1. server_up           pass   12 ms  HTTP 401 without auth; error.type=authentication_error
2. openapi_available   pass    2 ms  HTTP 200; 34 paths; /v1/chat/completions present: True
3. docs_available      pass    1 ms  HTTP 200 (Swagger UI exposed)
4. models_list         blocked  0 ms  set FREELLMAPI_API_KEY in your shell
5. chat_smoke          blocked  0 ms  set FREELLMAPI_API_KEY in your shell
5b. chat_json_mode     blocked  0 ms  set FREELLMAPI_API_KEY in your shell
6. security_scrub      pass    0 ms  scrub: clean (key not set; no authed requests made)
summary: 4 pass, 0 fail, 3 blocked, 0 skipped  →  exit 0
```
**BLOCKED** for the full `--authenticated` 7/7 (the 3 authed checks are env-gated by design).
Marked BLOCKED, not FAIL — the key is correctly never stored/never printed; CI never runs this step.

### 5. `python3 scripts/quality_score.py` — ✅ PASS (20,930 records)

```
Loading catalogue from data/incidents.js...
Loaded 20930 records
Loading canonical slugs from shards index...
Loaded 20930 canonical slugs
Quality scoring complete: 20930 records
Tier distribution: A=130, B=4429, C=16371, D=0
Written to /Users/eshtiaqahmad/ship wrech /data/quality
```
Exit 0. Exactly **20,930 records** — matches the deploy/CI parse-guard invariant. Shards index
`total` and `slugs` both = 20,930 (verified).

### 6. `python3 tests/test_evidence.py` — ⚠️ FAIL in working tree, ✅ PASS at committed HEAD

**Working tree (uncommitted WIP):** `31 passed, 1 failed, 32 total`, exit 1.
- Failing test: `test_clean_echo_with_url_citation_verified`.
- Root cause: the uncommitted WIP edit to `scripts/llm/evidence.py` now emits the
  `evidence_knowledge_bleed` flag on **clean, catalogue-anchored, URL-backed evidence**:
  ```json
  { "ok": true, "errors": [], "flags": ["evidence_knowledge_bleed"],
    "evidence_classification": {"date": "verified", ...},
    "findings": [{"code": "unrelated_quotation", "field": "date",
      "message": "field date: evidence contains quotation(s) about a different ship/event, not related to USS O'Brien (DD-415)"}] }
  ```
  The new findings engine also mis-fires `unrelated_quotation` on USS O'Brien's **own** URL.
  This is a **false-positive regression in the uncommitted WIP** — it rejects legitimate evidence.

**Committed HEAD (`git worktree` of `2d2830e5`):** `19 passed, 0 failed, 19 total`, exit 0.
- At HEAD, `scripts/llm/evidence.py` is the committed version and the same
  `test_clean_echo_with_url_citation_verified` **passes**.

> **Conclusion:** The failure exists **only** in the uncommitted working-tree changes
> (`scripts/llm/evidence.py` + `tests/test_evidence.py`, both modified). Committed HEAD is green.
> Flagged **FAIL (WIP)** — the WIP must be reconciled before merge. See recommendation below.

### 7. `python3 tests/test_provenance.py` — ✅ PASS (13/13)

```
=== Results: 13 passed, 0 failed, 13 total ===
```
Exit 0. Untracked new file (not yet committed).

### 8. `python3 tests/test_coordinate_guard.py` — ✅ PASS (43/43)

```
Ran 43 tests in 0.013s
OK
```
Exit 0 (43/43, no skips on stable dist). On the mid-build dist, 2 shard-dependent tests were
skipped (`dist/data/shards not present`); after rebuild they ran and passed. Committed HEAD also `OK (skipped=2)`.

### 9. `python3 tests/test_prompts_pv2.py` — ✅ PASS (19/19)

```
19 passed, 0 failed, 19 total
```
Exit 0.

### 10. `python3 tests/test_quality_gate.py` — ❌ FAIL (import path bug)

```
ModuleNotFoundError: No module named 'scripts'
```
Exit 1. **Root cause:** the test inserts `<repo>/scripts` into `sys.path` but then imports
`scripts.quality_gate`. Resolving the `scripts` namespace package requires the **parent**
(`<repo>`) on `sys.path`, not the `scripts/` directory itself. Verified by isolated reproduction:
- `sys.path.insert(0, '<repo>/scripts'); import scripts.quality_gate` → **ModuleNotFoundError**.
- `sys.path.insert(0, '<repo>'); import scripts.quality_gate` → **OK** (import works).

`scripts/quality_gate.py` and `tests/test_quality_gate.py` are both untracked new files.
This is a genuine defect that **must be fixed** before the test can run in CI.

### 11. `python3 tests/test_quality_ids.py` — ✅ PASS (needs dist/shards)

```
✅ All tests passed!
```
Exit 0 once `dist/data/shards/index.json` exists. On a mid-build dist it raises
`FileNotFoundError: dist/data/shards/index.json`. Requires the build/shard step to run first
(as the CI workflow does). Tracked file.

### 12. `python3 tests/test_source_quality.py` — ✅ PASS (needs dist/shards)

```
Ran 15 tests in 0.043s
OK
```
Exit 0 once `dist/data/shards/index.json` exists. Same shards dependency as #11.
Tracked file — note the **working-tree** version (15 tests, `_pilot_records` reading
`dist/data/shards/index.json`) differs from HEAD (which lacks `_pilot_records`).

### 13. `node scripts/build.mjs` — ✅ PASS

```
Building Wreckship...
Scripts built.
CSS built.
Build complete!
Output: /Users/eshtiaqahmad/ship wrech /dist
```
Exit 0. `package.json` `build` = `node scripts/build.mjs` (matches CI `npm run build`).

---

## CI Workflow Inspection

### `.github/workflows/phase2-tests.yml`
- **Triggers:** push to `phase2/**`, `workflow_dispatch`, `pull_request` (opened/synchronize).
- **Runs on:** `ubuntu-latest`; Node 20, Python 3.12.
- **Steps:** `npm ci` → `npm run build` → `generate_shards.py` → `generate_sitemaps.py --dist-only`
  → `pipeline_tests.py` → `verify_step1.py` → `quality_score.py` (+ 20,930 parse guard) →
  `enrich_pilot.py --dry-run` → `render_harness.mjs ... --security` → Python security gate.
- ✅ **Does NOT depend on localhost FreeLLMAPI.** Header comment explicitly states FreeLLMAPI is
  localhost-only and unreachable from GitHub runners; there is deliberately
  **NO** `scripts/llm/test_connectivity.py` step. Confirmed.
- ⚠️ **CI does NOT run the Python unit-test suites** (`test_evidence.py`, `test_provenance.py`,
  `test_coordinate_guard.py`, `test_prompts_pv2.py`, `test_quality_gate.py`, `test_quality_ids.py`,
  `test_source_quality.py`). The workflow only exercises `pipeline_tests.py`, `verify_step1.py`,
  `quality_score.py`, `enrich_pilot.py`, and the Node security harness. This is a **coverage gap**:
  the `test_quality_gate.py` import bug and the WIP evidence regression would both slip through CI
  unnoticed. Recommend adding the unit suites to CI.
- ⚠️ The workflow is documented as intentionally red until Phase 2 patches land (no
  `continue-on-error`), so a red run is expected during the transition — but the specific failures
  above are actionable.

### `.github/workflows/deploy.yml`
- **Triggers:** push to `main`.
- Builds (`npm run build`, shards, sitemaps), asserts **dist file count < 18,000**, smoke-checks
  `dist/data/shards/index.json` (total == 20,930, slugs == 20,930), then deploys to Cloudflare Pages.
- ✅ No FreeLLMAPI dependency. ✅ Matches the local audit (7,678 files < 18,000; 20,930 records).
- Note: `deploy.yml` does not run the test suite at all (deploy-only), so it too would not catch
  the unit-test regressions.

---

## PASS / FAIL / BLOCKED / WARNING / NOT_VERIFIED Legend

| Status | Count | Items |
|--------|-------|-------|
| **PASS** | 9 | pipeline_tests, render_harness security, quality_score, provenance, coordinate_guard, prompts_pv2, quality_ids, source_quality, build |
| **FAIL** | 1 | test_quality_gate (import path bug) |
| **BLOCKED** | 1 | test_connectivity --authenticated (no `FREELLMAPI_API_KEY` in env; by design) |
| **WARNING** | 2 | verify_step1 (mid-build flake, then PASS), test_evidence (FAIL in WIP / PASS at HEAD) |
| **NOT_VERIFIED** | 0 | — |

---

## Recommendations

1. **[Must fix] `tests/test_quality_gate.py` import path.** Change the sys.path insertion to the
   repo **parent** (currently `<repo>/scripts`; must be `<repo>`) so `from scripts.quality_gate import ...`
   resolves. Repro:
   ```python
   # current (broken): sys.path.insert(0, os.path.join(_ROOT, "scripts"))
   # fix:              sys.path.insert(0, _ROOT)
   ```
2. **[Must fix] WIP evidence regression.** The uncommitted `scripts/llm/evidence.py` now flags
   legitimate catalogue-anchored, URL-backed evidence with `evidence_knowledge_bleed`, and the new
   findings engine mis-fires `unrelated_quotation` on the record's own source URL. Reconcile
   `scripts/llm/evidence.py` + `tests/test_evidence.py` (both modified, uncommitted) so
   `test_clean_echo_with_url_citation_verified` passes in the working tree, matching committed HEAD.
3. **[Should do] Add the Python unit-test suites to `phase2-tests.yml`.** CI currently runs only
   `pipeline_tests.py` / `verify_step1.py` / `quality_score.py` / the Node security harness; the
   seven unit suites (`test_evidence`, `test_provenance`, `test_coordinate_guard`, `test_prompts_pv2`,
   `test_quality_gate`, `test_quality_ids`, `test_source_quality`) are not exercised, so both defects
   above would evade CI.
4. **[Note] `test_quality_ids.py` / `test_source_quality.py` need `dist/data/shards` present** — they
   must run after the build+shard steps in CI, which the current workflow already does. Locally they
   fail on a stale/absent dist (mid-build race in this shared workspace).
5. **[Note] `steuben` canonical** is `general-von-steuben` via alias — expected, not a regression.
   `test_evidence.py` is green at committed HEAD (19/19); the 1 failure is WIP-only.

---

## Evidence Artifacts (captured command output)

- `tests/pipeline_tests.py` → `Ran 82 tests ... OK`, exit 0
- `tests/verify_step1.py` → 165 PASS lines, `ALL CHECKS PASSED ✅`, exit 0 (final stable run)
- `render_harness.mjs --security` → 11/11 `expectation_summary` true, gate PASS
- `scripts/llm/test_connectivity.py` → 4 pass / 3 blocked, exit 0 (unauthenticated)
- `scripts/quality_score.py` → 20,930 records, A=130/B=4429/C=16371/D=0, exit 0
- `tests/test_evidence.py` → working tree `31/32` FAIL; committed HEAD `19/19` PASS
- `tests/test_provenance.py` → `13 passed, 0 failed`
- `tests/test_coordinate_guard.py` → `Ran 43 tests ... OK`, exit 0
- `tests/test_prompts_pv2.py` → `19 passed, 0 failed`
- `tests/test_quality_gate.py` → `ModuleNotFoundError: No module named 'scripts'`, exit 1
- `tests/test_quality_ids.py` → `✅ All tests passed!`, exit 0 (with shards)
- `tests/test_source_quality.py` → `Ran 15 tests ... OK`, exit 0 (with shards)
- `scripts/build.mjs` → `Build complete!`, exit 0

*Raw logs captured to `/tmp/phase2h_logs/` during the audit.*
