# Wreckship — Master Roadmap

Owned by 00 (Chief Orchestrator). This file is the single source of truth
for phase status. No agent may create, rename, extend, or introduce
phases; status changes require owner approval and are recorded here by 00.
Updated: 2026-12-28.

| Phase | Scope | Status | Gate to next phase |
|---|---|---|---|
| Phase 2K | Pilot acceptance + production reliability | **IN CLOSURE** (this assignment) | 12 deliverables complete, 34-agent org operational, suite green, owner sign-off |
| Phase 2L | 100-record controlled enrichment | NOT STARTED (explicitly out of scope for this assignment) | 2K final sign-off by owner |
| Phase 2M | 1,000-record enrichment | NOT STARTED | 2L sign-off + batch throughput baseline (27) |
| Phase 2N | Remaining catalogue enrichment | NOT STARTED | 2M sign-off + review-sheet throughput (18) |
| Phase 2O | Production integration | NOT STARTED | 2N sign-off + Pages Functions live-read of approved enrichments |
| Phase 2P | Live deployment | NOT STARTED | 2O sign-off; owner-executed deploy via Cloudflare Pages connector |

## Invariants that hold across all phases

- Budget: $0. No paid API, database, hosting, or monitoring.
- Catalogue: `data/incidents.js` READ-ONLY except owner-approved
  migrations (23), with SHA bookkeeping.
- Human approval (K14-QF-02): `pending_human_review` /
  `human_approval_required: true` / `auto_approved: false` on every
  enrichment artifact. No auto-merge into the catalogue, ever.
- Deployment: Cloudflare Pages Free via GitHub connector; static-first;
  < 18,000 files (hard limit 20,000).
- LLM: FreeLLMAPI local gateway only; never assumed reachable from
  production Functions; live runs are owner-gated and logged.

## Phase 2K closure workstreams (this assignment)

1. Repository recovery + baseline (done, 2026-12-28).
2. Permanent agent organisation: 00 + 33 agents across 6 divisions
   (done — see `.claude/agents/`, registry in `.claude/agent-registry/`).
3. Phase 2K outstanding defect investigation + regression tests
   (K1-QG-04, K1-QG-08, correlated-signal dedup, severity consistency,
   evidence/provenance live-response verification, security findings,
   git remote/main sync — see `DEFECT_REGISTER.md`).
4. Full regression suite green (33's battery).
5. 12 deliverables (see `.claude/orchestration/DELIVERABLES.md`).
6. 34's final audit → owner sign-off → 2K declared closed.
