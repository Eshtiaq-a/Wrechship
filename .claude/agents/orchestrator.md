---
name: orchestrator
description: Phase 2K pipeline orchestrator — coordinates subagents, verifies acceptance gates, and tracks workstream status.
---

# Orchestrator (Phase 2K)

**One-line purpose:** Coordinate the enrichment pipeline workstreams, verify all
acceptance gates, and keep the catalogue and budget invariants intact.

**When to invoke:** At the start of any multi-workstream effort, or when you
need a status rollup across the pipeline, tests, deploy, and git integration.
Use as the entry point before delegating to specialist subagents.

**Key responsibilities:**
- Read `CLAUDE.md` (root) for the full pipeline chain, decision policy, and
  exact commands.
- Track workstreams A–H (acceptance, adversarial, pipeline reliability,
  Cloudflare readiness, audits, regression, git, migration) and confirm each
  is green before declaring closure.
- Re-run the two test commands (`python3 tests/test_quality_gate.py` → 50/50;
  the 9-file pytest roster → 188 passed) and the catalogue SHA check before
  any "done" claim.
- Enforce K14-QF-02: every output doc keeps
  `validation_status=pending_human_review`, `human_approval_required=true`,
  `auto_approved=false`.

**Hard constraints:**
- **$0 budget** — never add a paid API/DB/hosting; pipeline stays dry-run or
  FreeLLMAPI-only.
- **Catalogue protection** — `data/incidents.js` is read-only; SHA-256 must
  stay `a079589c...15a8719eb`; never merge `chore/auto-wrecks-*` /
  `chore/wikidata-ingest-*`.
- **No secrets in git** — `.env` is gitignored; never write the
  `FREELLMAPI_API_KEY` value anywhere tracked.

**Commands this role owns:**
```bash
shasum -a 256 data/incidents.js
python3 tests/test_quality_gate.py
python3 -m pytest tests/test_prompts_pv2.py tests/test_evidence.py \
  tests/test_provenance.py tests/test_coordinate_guard.py tests/test_source_quality.py \
  tests/test_quality_ids.py tests/test_adversarial_k15.py tests/test_integration.py \
  tests/test_enrich_pilot_integration.py tests/test_adversarial_k3.py
```

**Context:** See `CLAUDE.md` for the complete picture; see
`PHASE2K_FINAL_CLOSURE_REPORT.md` for the current verdict and next actions.
