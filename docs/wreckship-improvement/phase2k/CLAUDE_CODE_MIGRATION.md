# Phase 2K → Claude Code Migration

**Date:** 2026-12-25 · **Author:** Phase 2K orchestrator (Agent K0) ·
**Status:** ready for handoff

## Why migrate to Claude Code

Phase 2K was executed by a bespoke multi-agent orchestrator (K0 + K1–K16) that
is now complete. The system it built — the enrichment pipeline, quality gate,
and adversarial test suites — is production-ready and needs a **maintainable,
repeatable** development loop. Claude Code (the CLI/IDE agent) provides that:
a single context that can read this repo, run the tests, and make surgical
changes without re-deriving the design. This document is the bridge.

## The 10 mandated topics

| # | Topic | Where it lives | Key points |
|---|---|---|---|
| 1 | **Architecture handoff** | `CLAUDE.md` §2–§3 | Static site + Pages functions + Python enrichment pipeline. No backend service, no paid DB. |
| 2 | **Repo structure** | `CLAUDE.md` §2 | `dist/`, `data/incidents.js` (protected), `data/enrichments/{pilot,phase2k}/`, `scripts/`, `scripts/llm/`, `tests/`, `functions/`. |
| 3 | **Pipeline** | `CLAUDE.md` §3 | `validate_output → audit_evidence → assess_provenance → evaluate_enrichment → process_slug`. |
| 4 | **Validation / quality / provenance rules** | `CLAUDE.md` §4, `scripts/quality_gate.py` | Severity-driven (critical→REJECTED, major→QUARANTINED, minor/none→APPROVED_FOR_HUMAN_REVIEW). Scores advisory only. G2 trust levels 0–4, capped. |
| 5 | **Human approval** | `CLAUDE.md` §5, K14-QF-02 | Every doc: `pending_human_review`, `human_approval_required=true`, `auto_approved=false`. No auto-merge ever. |
| 6 | **Catalogue protection** | `CLAUDE.md` §6 | `data/incidents.js` SHA-256 `a079589c...15a8719eb`, read-only, 20,930 records. Never merge `chore/auto-wrecks-*` / `chore/wikidata-ingest-*`. |
| 7 | **Cloudflare deploy** | `PHASE2K_PRODUCTION_READINESS.md` | Pages Free, build `npm run build`, push-to-main auto-deploy via connector. **No manual Wrangler.** File gate 18,000; current ~7,721. |
| 8 | **Build / test commands** | `CLAUDE.md` §7 | Exact commands: `npm run build`, `python3 scripts/generate_shards.py`, `python3 tests/test_quality_gate.py` (50/50), pytest roster (188). |
| 9 | **Git rules** | `CLAUDE.md` §8, `PHASE2K_GIT_INTEGRATION_REPORT.md` | No force-push, no manual deploy, no secrets in git (`.env` gitignored), 4-commit plan, verify SHA before/after each commit. |
| 10 | **No-paid-services** | `CLAUDE.md` §9 | FreeLLMAPI local adapter `http://127.0.0.1:31415/v1`, key in `.env` only. $0 budget enforced; Phase 2K ran dry-run. |

## How a Claude Code session should pick up

A fresh Claude Code session, given `CLAUDE.md` at the repo root, should:

1. **Read `CLAUDE.md`** end-to-end (it is the single source of truth for
   commands, invariants, and limits).
2. **Read `PHASE2K_FINAL_CLOSURE_REPORT.md`** to see the verdict (PARTIALLY
   COMPLETE) and the precise next action (commit → merge → push → ls-remote).
3. **Re-run the test roster** (`CLAUDE.md` §7) to confirm green before any
   change: `python3 tests/test_quality_gate.py` then the pytest command.
4. **Verify the catalogue SHA** before and after any work:
   `shasum -a 256 data/incidents.js` must stay
   `a079589c...15a8719eb`.
5. **Respect the $0 + no-secrets rule**: never add a paid API, never write
   `FREELLMAPI_API_KEY` or any token into a tracked file.
6. **Use the role subagents** in `.claude/agents/` when the task matches a role
   (enrichment engineer, security auditor, adversarial tester, git integrator).
   Each file states its hard constraints and the exact commands it owns.

## Exact next actions for the user

In order, from the Phase 2K branch `phase2/phase2k-production-reliability`:

1. **Verify catalogue integrity now** (pre-commit baseline):
   ```bash
   shasum -a 256 data/incidents.js
   ```
2. **Create the 4 commits** per
   `PHASE2K_GIT_INTEGRATION_REPORT.md` (A source fixes, B new tests,
   C pilot outputs, D reports + docs + `CLAUDE.md` + `.claude/`).
   Re-verify the SHA after each commit.
3. **Merge to main** with `git merge --no-ff phase2/phase2k-production-reliability`.
4. **Push** `git push origin main`.
5. **Verify** `git ls-remote origin refs/heads/main` returns the new main SHA.
6. **Confirm Cloudflare Pages auto-deploy** (connector fires on push; no
   Wrangler). Check the Pages project dashboard.
7. **Optional:** start a Claude Code session pointed at this repo to begin
   the 500/1000-record scale gate or a live-LLM run (only after the
   100-record gate — already passed — and with the key exported from `.env`).

> **Do not** force-push, run a manual `wrangler deploy`, commit `.env`, or let
> any branch that mutates `data/incidents.js` merge into main.
