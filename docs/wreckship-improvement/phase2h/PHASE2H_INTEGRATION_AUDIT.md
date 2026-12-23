# Phase 2H — Phase 2G Integration Audit

**Auditor:** Agent H1 (read-only audit; no code modified)
**Date:** 2026-12-22
**Branch:** `phase2/security-and-ai-readiness`
**HEAD:** `2d2830e56b56786a58fd81c2b1b36753b277719e` (2026-12-23 00:59:59 +0600)
**Scope:** Verify whether each Phase 2G module is actually imported and called in the production pilot execution path (`scripts/enrich_pilot.py`), not merely present on disk.
**Method:** Full read of `scripts/enrich_pilot.py` (937 lines), `scripts/llm/prompts.py` (577 lines), `scripts/quality_gate.py`; repo-wide greps for every module symbol (imports, call sites, CI wiring); inspection of pilot artifacts (`data/enrichments/pilot/`) and git state (committed vs untracked/modified).

---

## Executive summary

**Verdict: 0 of 7 Phase 2G modules execute in the live pilot path.** `scripts/enrich_pilot.py` was not touched by Phase 2G (`git log` and `git diff` show no changes since the Phase 2F-era commit `e0b4b0ee`/`2d2830e5`). It imports only pv-1 symbols from `scripts/llm/prompts.py` and calls all three prompt/validator entry points with pv-1 defaults. The pv-2 machinery inside `prompts.py` itself (the only place G2/G3 are composed) is unreachable from the pilot: no CLI flag, env var, or code path selects `version="pv-2"`. The Wave-2 planned integration deliverables (`--prompt-version`, `--rebuild-review-sheet`, post-validation `quality_gate.evaluate_enrichment` calls, `tests/test_enrich_pilot_integration.py`) do not exist. The last live pilot run is dated **2026-12-20 12:51** — before any Phase 2G work (Dec 22–23) — and every artifact records `"prompt_version": "pv-1"` with no `evidence_audit` / `provenance` / `quality_decision` keys. The master changelog's claim that the modules are "all integrated into the existing enrichment pipeline" is not supported by the code.

---

## Verdict table

| # | Module | Exists on disk | Imported in `enrich_pilot.py` | Called in live pilot path | Status | Severity |
|---|--------|----------------|-------------------------------|---------------------------|--------|----------|
| G1 | pv-2 validator (`scripts/llm/prompts.py` `version="pv-2"`) | ✅ committed (`2d2830e5`) | ⚠️ partially — only pv-1 symbols imported | ❌ all 3 call sites default to pv-1 | **NOT-WIRED** | **blocks-merge** |
| G2 | evidence auditor (`scripts/llm/evidence.py::audit_evidence`) | ✅ (modified, **uncommitted**) | ❌ | ❌ reachable only via pv-2 composition (never runs) | **NOT-WIRED** | **blocks-merge** |
| G3 | coordinate guard (`scripts/llm/coordinate_guard.py::check_no_new_coordinates`) | ✅ committed | ❌ | ❌ reachable only via pv-2 composition (never runs) | **NOT-WIRED** (partial coverage via pv-1 `COORD_REGEX`) | **blocks-merge** |
| G4 | quality scorer (`scripts/quality_score.py`) | ✅ committed | ❌ | ❌ standalone batch CLI; its output (`data/quality/*.json`) is never read by the pilot | **NOT-WIRED** | should-fix |
| G5 | source quality (`scripts/source_quality.py`) | ✅ committed | ❌ | ❌ stdout report tool, never invoked | **NOT-WIRED** | cosmetic |
| G6 | model benchmark (`PHASE2G_MODEL_BENCHMARK_REPORT.md` + `scripts/llm/benchmark.py`) | ✅ committed | ❌ | ❌ offline evaluation; only adopted finding is the 180 s timeout; shortlist not operationalized | **NOT-WIRED** (advisory only) | should-fix |
| G7 | pilot integration (`scripts/enrich_pilot.py`) | — (unchanged) | — | ❌ Wave-2 deliverables absent (`--prompt-version`, `--rebuild-review-sheet`, post-validation gate calls, integration test) | **FAIL** | **blocks-merge** |

Legend: **NOT-WIRED** = module exists and works in tests but never executes in the production path. **blocks-merge** = the gap defeats the stated purpose of Phase 2G (hardening the enrichment path); **should-fix** = real but non-gating; **cosmetic** = informational.

---

## 1. The live pilot execution path as it actually exists

Everything below is verbatim from `scripts/enrich_pilot.py` (the only pilot runner; `git log --oneline -- scripts/enrich_pilot.py` shows it last changed in `2d2830e5`, with no working-tree diff: `git diff --stat HEAD -- scripts/enrich_pilot.py` is empty).

**Imports (lines 149–187):**

```python
sys.path.insert(0, str(ROOT / "scripts"))
try:
    from llm.freellmapi import (          # L152
        FreeLLMClient, FreeLLMConfigError, FreeLLMAPIError,
        FreeLLMResponseError, scrub_text,
    )
    from llm.prompts import (              # L159
        PROMPT_VERSION,                    # L160  -> "pv-1" (prompts.py L11)
        build_system_prompt,               # L161
        build_user_prompt,                 # L162
        validate_output,                   # L163
    )
except Exception as _exc:
    ...
    PROMPT_VERSION = "pv-1"                # L178  (fallback also pv-1)
```

Note: the import block does **not** import `evidence`, `provenance`, `quality_gate`, or `coordinate_guard`, and the fallback stubs on import failure re-declare pv-1 only.

**Per-slug live sequence (`process_slug`, called from `run_pilot`):**

1. `user_prompt, meta = build_user_prompt(record, perturbation=perturbation)` — **L388**, no `version=` argument → pv-1 prompt rendering.
2. `messages = [{"role": "system", "content": build_system_prompt()}, {"role": "user", "content": user_prompt}]` — **L406–410** (`build_system_prompt()` at **L408**, no `version=` argument → frozen pv-1 system prompt, no pv-2 rules A–D).
3. `res = client.chat(messages, json_mode=True)` — **L413** (only LLM call; client constructed at **L767–771** as `FreeLLMClient(base_url, api_key, model, timeout=180)`).
4. `validation = validate_output(res.content, record, perturbation)` — **L430**, no `version=` argument → pv-1 validator only.
5. Write per-slug artifact (`PILOT_DIR/f"{slug}.json"`), append `usage_log.jsonl`, update checkpoint.
6. Emit `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`.

**What never executes in this path:** `validate_output(..., version="pv-2")`, therefore `_validate_pv2_extra` (unsupported-assertion, truth-based perturbation check), `_compose_coordinate_guard` → `check_no_new_coordinates` (G3), and `_compose_evidence_auditor` → `audit_evidence` (G2). Also never called from the pilot: `quality_gate.evaluate_enrichment`, `provenance.assess_provenance`, and nothing reads `data/quality/*.json` (G4) or any source-tier classification (G5).

**CI wiring:** `.github/workflows/phase2-tests.yml:85` runs `python3 scripts/enrich_pilot.py --dry-run` — which builds pv-1 prompts and previews them but makes **no LLM call and runs no validator on model output**. So even CI never exercises any Phase 2G module.

**Corroborating artifact evidence:** every file in `data/enrichments/pilot/` is dated **2026-12-20 12:38–12:51** (Phase 2G work happened Dec 22–23). `pilot_summary.json` records `"prompt_version": "pv-1"`; `pilot_results.json` entries carry no `evidence_audit`, `provenance`, or `quality_decision` keys. No Phase 2G module has ever executed in a live pilot run.

---

## 2. Per-module detailed findings

### G1 — pv-2 validator (`scripts/llm/prompts.py`, `version="pv-2"`) — **NOT-WIRED (blocks-merge)**

The implementation is real and complete (committed in `2d2830e5`): `PROMPT_VERSIONS = ("pv-1", "pv-2")` (prompts.py L12), `build_system_prompt(version="pv-1")` / `build_user_prompt(..., version="pv-1")` / `validate_output(raw, record, perturbation=None, version="pv-1")` all accept `version="pv-2"`, and pv-2 composes `_validate_pv2_extra` + `_compose_coordinate_guard` + `_compose_evidence_auditor` with pv-2 ok-semantics (warning flags `coordinate_echo_in_text`, `evidence_knowledge_bleed`, `unsubstantiated_value` non-blocking; `*_unavailable` flags blocking).

**But the pilot never selects pv-2:**
- `enrich_pilot.py:159–164` imports only the pv-1 symbols; `enrich_pilot.py:178` even hard-codes the fallback to `"pv-1"`.
- Call sites **L388**, **L408**, **L430** pass no `version=` → pv-1.
- There is **no `--prompt-version` CLI flag** in `main()` (argparse block, ~L862–889) and no env var for it — the Wave-2 ownership doc (`PHASE2G_WAVE2_OWNERSHIP.md`, "G4 — `scripts/enrich_pilot.py` (integration)") explicitly planned this flag; it was never delivered.
- Even `scripts/llm/benchmark.py` pins pv-1 explicitly (L214 `build_system_prompt("pv-1")`, L247 `build_user_prompt(..., version="pv-1")`), so the benchmark never exercised pv-2 either.
- The **only** execution context of pv-2 today is `tests/test_prompts_pv2.py` (with stubbed G2/G3 in some cases, real modules in others). `prompts.py`'s own `__main__` self-tests also call `validate_output` without `version` → pv-1.

**Graceful-degradation check:** not applicable — the module is never reached; it is neither degraded nor omitted via flags, it is simply unused in the pilot (silent omission at the runner level).

### G2 — evidence auditor (`scripts/llm/evidence.py::audit_evidence`) — **NOT-WIRED (blocks-merge)**

- `audit_evidence` is defined at `evidence.py:288`. The **only production-code reference** is inside `prompts.py` `_compose_evidence_auditor` (`prompts.py:388,394`), which runs **only** when `validate_output(..., version="pv-2")` is called — which never happens in the pilot (see G1).
- `enrich_pilot.py` contains zero references to `evidence` / `audit_evidence` (grep over the full file).
- Every other caller is a test: `tests/test_evidence.py`, `tests/test_prompts_pv2.py` (stubbed).
- ⚠️ **Uncommitted state:** `git status` shows `M scripts/llm/evidence.py` and `M tests/test_evidence.py` (+889/−71 lines vs HEAD). The version that would compose into pv-2 is **not committed** — merge risk even if wiring were fixed today.
- Consequence: the Wave-2 plan ("After validation of every processed attempt (accepted OR rejected), run offline: `evidence.audit_evidence`, `provenance.assess_provenance`, `quality_gate.evaluate_enrichment`; store results additively in the per-slug artifact … A failed evidence audit NEVER silently disappears") is **not implemented**. Evidence findings currently have nowhere to surface in the live path.

### G3 — coordinate guard (`scripts/llm/coordinate_guard.py::check_no_new_coordinates`) — **NOT-WIRED (blocks-merge, partial coverage exists)**

- `check_no_new_coordinates` is defined at `coordinate_guard.py:299`. The only production reference is `prompts.py:375,380` inside `_compose_coordinate_guard`, reachable **only** via pv-2 validation — never executed in the pilot.
- **Partial coverage does exist in the live path, but only the weaker pv-1 built-in:** `_validate_pv1` applies `COORD_REGEX` to suggested-field values/evidence and raises the `coordinates_invented` flag (prompts.py, pv-1 validator section). The G3 module adds catalogue-verbatim-echo allowlisting and stricter DMS/pair detection — that extra rigor never runs. The `fact_check.checks_run` list written into pilot artifacts (`enrich_pilot.py:462`) honestly lists `"coordinate_ban"` (the pv-1 check), not the G3 guard.
- Degradation semantics are correct *for the pv-2 path* (`coordinate_guard_unavailable` flag blocks), but the module is absent from the live path entirely.
- Tests (`tests/test_coordinate_guard.py`) exercise the module directly; the pilot does not.

### G4 — quality scorer (`scripts/quality_score.py`) — **NOT-WIRED (should-fix)**

- Standalone batch CLI. Only external invocations: `tests/test_quality_ids.py:96,106` (subprocess). Never imported by `enrich_pilot.py` or anything else in `scripts/`.
- Its batch output exists — `data/quality/records.json` (22.8 MB) + `index.json` (586 KB), regenerated 2026-12-22/23 — but **nothing in the pilot reads `data/quality/`** (grep over `enrich_pilot.py`: zero hits). No eligibility/score gating of the 20 pilot records flows from it.
- Per `PHASE2G_WAVE2_OWNERSHIP.md` this was **deliberate** for the wave ("G3 must NOT modify it this wave… All enrichment-side scoring lives in the NEW `scripts/quality_gate.py`"). So: intentional decoupling, but it means the Layer-2 quality side-cars are currently dead weight in the enrichment path, and `quality_gate.py` (the replacement) is itself unwired (see gap list).

### G5 — source quality (`scripts/source_quality.py`) — **NOT-WIRED (cosmetic)**

- Report-only CLI (writes JSON report to stdout; reads `dist/data/shards/`). Only caller: `tests/test_source_quality.py:20`. Never imported by the pilot or any runner.
- Its value is analytical (source-tier classification: 4 Tier-4 ships on `List_of_shipwrecks_of_Africa`, 5 Canmore on generic Wikidata, 7 Tier-0 no-source per the changelog). Nothing consumes that classification at runtime — the pilot treats all 20 records identically regardless of source tier.

### G6 — model benchmark (`PHASE2G_MODEL_BENCHMARK_REPORT.md` + `scripts/llm/benchmark.py`) — **NOT-WIRED as runtime input (should-fix)**

- The benchmark ran (22/22 calls with real `x-routed-via` evidence; report committed) and `benchmark.py` exists, but it is an **offline evaluation**: nothing imports or invokes it in the pilot path (sole reference to the module is itself).
- **What was adopted:** exactly one operational finding — the pilot's client timeout was raised to 180 s (`enrich_pilot.py:764–771`, comment citing the slow-router rationale). This is a hard-coded constant, not a config surfaced from the benchmark.
- **What was not adopted:** the shortlist/model recommendation. The pilot still requests `model="auto"` by default (`ENV_MODEL` → `DEFAULT_MODEL = "auto"`, `enrich_pilot.py:100,916`), so live routing remains arbitrary — the documented problems (routing variance: one request served by two different upstreams; `nemotron-3.5-lightning` unusable at stock timeout; heavy 429/502 rate limiting on three shortlisted models) remain unmitigated in the live path.

### G7 — pilot integration (`scripts/enrich_pilot.py`) — **FAIL (blocks-merge)**

This is the marquee gap. The Wave-2 ownership doc assigned "G4 Pilot Integration" ownership of `scripts/enrich_pilot.py` with these specific deliverables:

| Planned (PHASE2G_WAVE2_OWNERSHIP.md, "G4 — scripts/enrich_pilot.py (integration)") | Delivered? | Evidence |
|---|---|---|
| CLI flag `--prompt-version {pv-1,pv-2}` (default pv-1, byte-identical pv-1) | ❌ | `main()` argparse (~L862–889) has only `--dry-run/--limit/--slug/--only-bucket/--reset-checkpoint/--output-dir` |
| CLI flag `--rebuild-review-sheet` (offline regeneration, no LLM, checkpoint untouched) | ❌ | absent from argparse |
| After validation of every attempt (accepted OR rejected): run `evidence.audit_evidence`, `provenance.assess_provenance`, `quality_gate.evaluate_enrichment`; store in artifact (`evidence_audit`, `provenance`, `quality_decision`) + results + review sheet | ❌ | `process_slug` (L370–520) writes artifacts with none of these keys; grep confirms zero references |
| Review sheet shows evidence trust, individual claims, citations | ❌ | `write_review_sheet` (L575–700) shows only proposed fields/sources/conflicts |
| `tests/test_enrich_pilot_integration.py` (new) | ❌ | file does not exist (`ls`: No such file or directory) |
| Checkpoint state machine unchanged | ✅ | unchanged (trivially — the file was never touched) |

`git diff --stat HEAD -- scripts/enrich_pilot.py` is **empty** and `git log` shows no Phase 2G commit touching it. The module was never modified; the integration step simply did not happen.

---

## 3. Gap list: modules that exist only in tests/composition, never in the production path

| # | Gap | Where it lives today | Severity |
|---|-----|----------------------|----------|
| 1 | `quality_gate.evaluate_enrichment` — pipeline decision gate (APPROVED_FOR_HUMAN_REVIEW / QUARANTINED / REJECTED) | `scripts/quality_gate.py` (**untracked**) + `tests/test_quality_gate.py` | **blocks-merge** |
| 2 | `provenance.assess_provenance` (+ `verify_source_content`, `evidence_trust_level`) — source trust levels | `scripts/llm/provenance.py` (**untracked**) + `tests/test_provenance.py` | **blocks-merge** |
| 3 | `evidence.audit_evidence` — evidence provenance audit | composed into pv-2 only (`prompts.py:394`); `evidence.py` modified but **uncommitted** | **blocks-merge** |
| 4 | `coordinate_guard.check_no_new_coordinates` — strict coordinate backstop | composed into pv-2 only (`prompts.py:380`); live path has only weaker pv-1 `COORD_REGEX` ban | **blocks-merge** |
| 5 | pv-2 selection mechanism (`--prompt-version` flag / route) | planned, never implemented in `enrich_pilot.py` | **blocks-merge** |
| 6 | `tests/test_enrich_pilot_integration.py` | planned, file absent | **blocks-merge** |
| 7 | `--rebuild-review-sheet` offline regeneration | planned, never implemented | should-fix |
| 8 | Post-validation artifact keys (`evidence_audit`, `provenance`, `quality_decision`) in per-slug JSON + review sheet | planned, never implemented; existing artifacts (Dec 20) lack them | **blocks-merge** (with #1–#3) |
| 9 | Benchmark shortlist operationalized (model selection beyond `auto`) | report + `benchmark.py` offline only; pilot still requests `auto` | should-fix |
| 10 | `data/quality/*.json` (G4 side-cars) consumed for eligibility/score gating | files exist, zero readers in the pilot (deliberate this wave per ownership doc) | should-fix |
| 11 | Source-tier classification (G5) consumed to vary prompt/expectations by bucket | report-only | cosmetic |
| 12 | Description-length discipline (pv-1 rule 4) has no runtime enforcement — prompt guidance only (pv-2 adds no length rule) | `prompts.py` rule 4 | cosmetic |
| 13 | Master changelog accuracy: "all integrated into the existing enrichment pipeline" overstates reality (integration = untouched file; "without breaking 2F" half is true) | `PHASE2G_MASTER_CHANGELOG.md` L12 | should-fix (docs) |

**Cross-cutting commit-hygiene risk (blocks-merge):** the wave's key modules are not in git history: `scripts/llm/provenance.py`, `scripts/quality_gate.py`, `tests/test_provenance.py`, `tests/test_quality_gate.py` are **untracked**; `scripts/llm/evidence.py` + `tests/test_evidence.py` are **modified, uncommitted** (+889/−71). `2d2830e5` contains only the wave-1 half (pv-2 validator core, coordinate_guard, benchmark, quality_score, source_quality).

---

## 4. Why this matters (impact statement)

- The Phase 2G headline claims — "the 20-record pilot proves end-to-end factual integrity — 17 processed, 2 correctly rejected for perturbation_missed" — describe the **2026-12-20 pv-1 run**, which predates every Phase 2G module. No artifact demonstrates pv-2, the evidence audit, the coordinate guard, or the quality gate operating on real pilot output.
- The pilot's stated gate (`pilot_summary.json` → `"gates": "pv-1 validator unchanged; no quality gate weakened"`) is literally accurate — the quality gate is not merely unweakened, it is **absent**.
- Nothing is broken: pv-1 behavior is byte-identical to Phase 2F, which is why `--dry-run` CI passes. The failure is **omission of the new safety layer from the path it was built to protect**.

---

## 5. Remediation for Phase 2I (priority order)

1. **Commit the wave-2 modules first** (hygiene gate for everything else): `scripts/llm/provenance.py`, `scripts/quality_gate.py`, `tests/test_provenance.py`, `tests/test_quality_gate.py` (untracked) and the `evidence.py` / `test_evidence.py` modifications. Verify `python3 tests/test_evidence.py`, `tests/test_provenance.py`, `tests/test_quality_gate.py`, `tests/test_prompts_pv2.py` all pass from the committed tree.
2. **Add `--prompt-version {pv-1,pv-2}` to `enrich_pilot.py`** (default `pv-1`; pv-1 byte-identical). Plumb the value through the three call sites: `build_user_prompt(..., version=v)` (L388), `build_system_prompt(v)` (L408), `validate_output(..., version=v)` (L430); record it in `prompt_version` fields (L385/L472/L552) and the summary. This single change makes G1, G2, and G3 live via the existing pv-2 composition in `prompts.py` (including the `*_unavailable` blocking-degrade semantics).
3. **Run the offline gate after every validation** (accepted OR rejected): `evidence.audit_evidence`, `provenance.assess_provenance`, `quality_gate.evaluate_enrichment`; write `evidence_audit`, `provenance`, `quality_decision` into the per-slug artifact and results entry; render decisions + findings in `REVIEW_SHEET.md`. Ensure rejected records keep their findings (per the Wave-2 spec: a failed evidence audit never silently disappears).
4. **Add `--rebuild-review-sheet`**: regenerate `REVIEW_SHEET.md` from existing checkpoint + per-slug artifacts with zero LLM calls and no checkpoint writes — lets humans re-review the existing 20 artifacts under the new gate without burning API calls.
5. **Write `tests/test_enrich_pilot_integration.py`** (the missing planned deliverable): fixture-driven, asserting (a) pv-1 path byte-identical, (b) pv-2 path composes G2/G3 and blocks on `*_unavailable`, (c) gate decisions land in artifacts/review sheet, (d) rejected records retain findings.
6. **Exercise the composed path safely, then re-run live:** first a `--dry-run --prompt-version pv-2` pass (prompt-level verification, no API), then — with human approval and the key — a checkpoint-reset live re-run so the pilot evidence actually reflects 2G enforcement. Until that re-run, update the changelog/reports to stop attributing "17 processed / 2 rejected" to the hardened pipeline.
7. **Operationalize the benchmark (G6):** add `--model` / env-based model selection consistent with the shortlist and record the routing-variance caveat in the review sheet; keep the 180 s timeout but surface it as config, not a magic constant.
8. **Decide the G4/G5 contract for 2I:** either wire `data/quality/records.json` + source-tier classification into pilot record selection/expectations (e.g., Tier-0 records default to `UNKNOWN`-biased prompts), or document them as out-of-pipeline analysis tools so the audit trail is honest.

Items 1–6 restore exactly what the Wave-2 ownership doc promised and are the minimum bar for declaring Phase 2G "integrated."

---

## Appendix — evidence commands (all read-only)

- `git log --oneline -- scripts/enrich_pilot.py` → only `2d2830e5`, `e0b4b0ee` (no 2G integration commit); `git diff --stat HEAD -- scripts/enrich_pilot.py` → empty.
- `git status --short` → `M scripts/llm/evidence.py`, `M tests/test_evidence.py`; untracked: `scripts/llm/provenance.py`, `scripts/quality_gate.py`, `tests/test_provenance.py`, `tests/test_quality_gate.py`, `docs/.../phase2g/PHASE2G_MASTER_CHANGELOG.md`, `PHASE2G_WAVE2_OWNERSHIP.md`.
- `grep -n "from llm\|build_system_prompt\|build_user_prompt\|validate_output\|evidence\|provenance\|quality" scripts/enrich_pilot.py` → hits only at L152–163 (imports), L178/385/388/408/430/472/552/567 (pv-1 call sites/fields); zero G2/G3/gate references.
- `grep -rn "audit_evidence\|check_no_new_coordinates\|evaluate_enrichment\|assess_provenance" scripts/ tests/` → all references are `prompts.py` pv-2 composition + tests.
- `ls -la data/enrichments/pilot/` → all artifacts 2026-12-20 12:38–12:51; `pilot_summary.json` → `"prompt_version": "pv-1"`.
- `.github/workflows/phase2-tests.yml:85` → `python3 scripts/enrich_pilot.py --dry-run` (no LLM, no validator, no 2G module).
