# Wreckship — Claude Code Multi-Agent Organisation

This directory is the **permanent** multi-agent organisation for Wreckship.
It is version-controlled: anyone with this repo can reproduce the same
agents, rules, and orchestration state from GitHub.

## Layout

```
.claude/
├── agents/          # 35 numbered agent definitions (00–34) + 5 legacy Phase 2K role files
│                    #   native Claude Code subagent format (frontmatter: name, description, tools)
├── rules/
│   ├── SHARED-RULES.md   # universal rules (invariants, git rules, test obligations, reporting)
│   └── DIVISIONS.md      # division-level rules (Research, Enrichment, Quality, Data, Infra, Assurance)
├── agent-registry/
│   └── AGENTS.md         # the registry: who is who, which file, status
├── orchestration/
│   ├── MASTER_ROADMAP.md # Phase 2K→2P, status, invariants
│   ├── LEADER.md         # agent execution ledger (append-only) + regression attestations
│   ├── DEFECT_REGISTER.md# D-01…D-07 with status + evidence
│   ├── OWNERSHIP.md      # branch & file ownership registry (two-writer rule)
│   └── DELIVERABLES.md   # the 12 phase-2K-closure deliverables and where each lives
└── skills/          # (reserved for future project skills)
```

## How to start the Chief Orchestrator

The orchestrator is agent `00` (definition:
`.claude/agents/00-chief-orchestrator.md`, launchable as subagent
`chief-orchestrator` in Claude Code). To start it with full context, open
Claude Code in the repo root and run:

```
Act as agent 00 (Chief Orchestrator). Read .claude/agents/00-chief-orchestrator.md,
.claude/rules/SHARED-RULES.md, .claude/orchestration/MASTER_ROADMAP.md,
.claude/orchestration/LEADER.md and .claude/orchestration/DEFECT_REGISTER.md,
then report current phase status and the next assignable task.
```

## How to launch specialist agents

- **Native subagent** (recommended): `Agent(subagent_type: "evidence-auditor",
  prompt: "<task brief>")` — names match the `name:` frontmatter in
  `.claude/agents/`. A fresh subagent starts with zero context, so the
  brief must be self-contained: goal, files, branch, completion criteria.
- **Inline role-play** (lighter): paste the numbered prompt above with the
  agent's definition file name. Use this for one-off tasks; use the native
  subagent for anything that writes files in parallel.
- **Brief protocol:** every task starts from a row in `LEADER.md`
  (status `briefed`). 00 writes the brief; the agent executes on its
  assigned branch; the agent's report links into the ledger row.

## How agents receive work

00 assigns. A brief contains: task, owned files (check `OWNERSHIP.md`
first — two writers never share a file), branch, invariants to verify,
and completion criteria. Division leads (01, 07, 13, 19, 24, 29) may
sub-assign within their division, but file ownership still comes from
`OWNERSHIP.md`.

## How agents report results

SHARED-RULES §3 format: verdict / what changed / evidence (commands +
trimmed output) / invariant checks (catalogue SHA, dist count, test
totals) / risks / next step for 00. 00 marks the ledger row `reported`,
then `verified` only after re-checking the evidence (never trust,
verify).

## How to recover interrupted work

1. `git status` + `git log --oneline -5` — see where the branch is.
2. Read the last `LEADER.md` row for that task: its "evidence" link says
   what was done; resume from `status` (briefed/running/reported/…).
3. Checkpoint state (enrichment runs): see agent 11's protocol — resume
   semantics are defined in `11-checkpoint-engineer.md`;
   `processed`/`rejected` slugs skip, `quarantined`/errors re-run,
   dry-run never touched the checkpoint.
4. The catalogue is the safety net: if anything looks wrong, verify
   `shasum -a 256 data/incidents.js` against the baseline in
   SHARED-RULES §0 and stop if it moved.

## How to integrate branch work

Integration queue (owned by 00): branch → 33's regression battery
(attestation in `LEADER.md`) → merge branch (00, owner-authorized for
main) → `git ls-remote origin refs/heads/main`. For phase-closing
work, 34's independent final audit runs before the owner sign-off
request. No force-push, no auto-merge to main without the owner.

## How to use this system from another Claude Code installation

Clone the repo, `npm install`, `npm run build`,
`python3 scripts/generate_shards.py` (shards must exist for the test
roster), then run the full suite per SHARED-RULES §2. The agents, rules,
and ledgers are plain files in this directory — no local-state
dependency. FreeLLMAPI env vars are not in git (`.env` is
gitignored); live LLM work needs a local gateway at
`http://127.0.0.1:31415/v1` plus `FREELLMAPI_API_KEY` in your own
`.env`. Everything else (dry-run, gates, tests, organisation docs) is
$0 and fully reproducible from GitHub.
