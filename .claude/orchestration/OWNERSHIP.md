# Wreckship — Branch and File Ownership Registry

Owned by 00. The rule: **two agents never write the same file in
parallel.** If two briefs touch the same files, 00 serializes them
(second task waits) or gives the second agent a worktree.

## File ownership by agent (source of truth)

| Path | Owner | Notes |
|---|---|---|
| `data/incidents.js` | **nobody** (READ-ONLY) | 23 writes it ONLY via owner-approved migration, with SHA bookkeeping |
| `scripts/quality_gate.py` | 13 | 16/17/21 write *specific briefed blocks* with 13's review; K1-QG probes in tests only |
| `tests/test_quality_gate.py` | 13 | 50-case self-runner (NOT pytest) |
| `scripts/llm/evidence.py` | 14 | G1 |
| `scripts/llm/provenance.py` | 12 | G2 |
| `scripts/llm/coordinate_guard.py` | 15 | G3 coordinate guard |
| `scripts/llm/prompts.py` | 09 | pv-1/pv-2 + validate_output |
| `scripts/llm/freellmapi.py` | 08 | LLM adapter |
| `scripts/enrich_pilot.py` | 07 | 10/11 via 07-briefed blocks |
| `scripts/build.mjs` | 24 | |
| `functions/` | 25 | `_security-headers.js` reviewed by 32 |
| `.github/workflows/` | 26 | |
| `tests/` (all) | 29 (lead) | 30/31/32 own their named files; 29 arbitrates |
| `docs/research/` | 01 | dataset cards 05 |
| `data/enrichments/<phase>/<size>/` | 07 (pipeline outputs) | 18 owns REVIEW_SHEET.md + sign-off logs |
| `.claude/agents/*.md` | 00 | agent definitions (this org) |
| `.claude/rules/` | 00 | shared + division rules |
| `.claude/orchestration/` | 00 | roadmap, ledger, defect register, this file |
| `.claude/agent-registry/` | 00 | registry |

## Branch conventions

| Branch | Purpose | Merge policy |
|---|---|---|
| `main` | production | owner-authorized only; Cloudflare Pages connector auto-deploys |
| `migration/...` | org + remediation work | 00 integrates to main with owner approval |
| `chore/auto-wrecks-*` | **NEVER merge to main** | mutates the catalogue |
| `chore/wikidata-ingest-*` | **NEVER merge to main** | mutates the catalogue |
| `origin/cursor/*` | historical | all already merged |

Integration queue (00): one branch at a time → merge branch → 33's
regression battery → 34's final audit (for phase-closing work) →
owner-authorized `git merge --no-ff` → push → `git ls-remote origin
refs/heads/main` confirms. No force-push, ever.

## Current branch register (2026-12-28)

| Branch | Owner | Content | Status |
|---|---|---|---|
| `main` @ `ec5e6e0d` | 00 | Phase 2K closure (5 commits, pushed) | stable |
| `migration/claude-code-agent-organisation` | 00 | agent org (35 files), shared rules, orchestration layer, K1-QG regression probes in `tests/test_adversarial_k3.py` | integrating |
