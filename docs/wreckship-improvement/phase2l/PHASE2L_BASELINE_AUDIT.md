# Phase 2L — Baseline Audit

**Phase:** 2L (First controlled live enrichment — 100 shipwreck records)
**Date:** 2026-12-29
**Auditor:** Chief Orchestrator (agent 00), W6/W7 prerequisite verification
**Verdict:** PASS — baseline clean, prerequisite defects re-verified fixed

## 1. Repository state at Phase 2L start

| Check | Result |
|---|---|
| Branch | `phase2l/live-enrichment-100` (created from `main` @ `b807f970`) |
| HEAD at start | `b807f9703a2211d3b4d89e3c0feddc91e9c1e672` |
| `main` / `origin/main` | `b807f970` (Phase 2K closure merged + subagent name-collision fix pushed) |
| Catalogue `data/incidents.js` SHA-256 | `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` — MATCHES baseline, record count 20,930 |
| `dist/` file count | 7,725 (under 18,000 operational gate, under 20,000 hard limit) |
| Shards | `dist/data/shards/` regenerated (28 chunks × 750 + `index.json`, total = 20,930 parse guard OK) |
| Working tree | clean except pre-existing owner modifications under `.agents/skills/design-taste-frontend/*` and untracked `AGENTS.md`/`GEMINI.md`/`.agents/` (owner's own work — untouched by Phase 2L) |

## 2. Prerequisite defect verification (K1-QG-04 / K1-QG-08)

Fixed in Phase 2K commit `66cf25db`. Re-verified on this branch:

| Defect | Probe | Status |
|---|---|---|
| K1-QG-04: `_deduplicate_findings` KeyError on distinct fields sharing a code | `test_k3_k1_qg_04_distinct_fields_share_code`, `test_k3_k1_qg_04_missing_keys_no_keyerror` | PASS (key = `(code, str(field), message)` when field present) |
| K1-QG-08: falsy/unknown `validation.ok` values treated as passing | `test_k3_k1_qg_08_validation_ok_falsy_coercion`, `test_k3_k1_qg_08_string_false_end_to_end` | PASS (only `True` is ok; unknown fails closed) |

Commands (all on `phase2l/live-enrichment-100`):

```bash
python3 tests/test_quality_gate.py    # 50/50 PASS
python3 tests/test_adversarial_k3.py  # 20/20 PASS
python3 -m pytest <roster> -q         # 193 passed (14 expected cosmetic warnings)
```

## 3. FreeLLMAPI gateway verification (W3)

- Gateway `http://127.0.0.1:31415` — **LIVE** (root: 200; `/v1/models` returns 401 without auth, expected).
- Auth contract: `Authorization: Bearer $FREELLMAPI_API_KEY` (key already present in the
  owner's environment via `ANTHROPIC_AUTH_TOKEN` in `~/.claude/settings.json`; reused,
  **never printed, committed, or logged** — scrubbed by `FreeLLMClient.scrub_text()`).
- PONG probe: requested model `auto` → **actual routed model `agnes/agnes-2.5-flash`**;
  usage `{completion_tokens: 32, prompt_tokens: 322, total_tokens: 354}`; latency ≈ 2.6 s.
- `client.models()` → 319 models available.
- Adapter: `scripts/llm/freellmapi.py` (FreeLLMAPI only — no invented provider config).

## 4. Pipeline chain (fixed, unchanged in 2L)

```
prompts.validate_output(pv-2) → evidence.audit_evidence (G1)
→ provenance.assess_provenance (G2) → quality_gate.evaluate_enrichment (G3)
→ enrich_pilot.process_slug routing (processed / quarantined / rejected / skipped:*)
```

- Decision policy: severity-driven (critical → REJECTED; major → QUARANTINED;
  minor/none → APPROVED_FOR_HUMAN_REVIEW). Scores advisory-only.
- K14-QF-02: every output carries `pending_human_review` / `human_approval_required: true`
  / `auto_approved: false`.
- No catalogue writes; `data/incidents.js` stays byte-identical.

## 5. Open items carried into 2L

- Live-LLM response verification (D-05) — **this phase executes it** (first live run).
- 500/1000-record scale progression remains deferred (2L/2M scope, not executed here).
- Cloudflare deploy not confirmed live by owner — 2L performs compatibility check only, **no deploy**.
