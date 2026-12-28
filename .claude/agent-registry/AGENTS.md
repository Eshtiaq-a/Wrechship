# Wreckship — Permanent Agent Registry

Version-controlled registry of all agents in the Wreckship multi-agent
organisation. Definitions live in `.claude/agents/` (one file per agent,
native Claude Code subagent format: `name` + `description` frontmatter,
optional `tools`). Shared rules: `.claude/rules/SHARED-RULES.md` and
`.claude/rules/DIVISIONS.md`. Orchestration state: `.claude/orchestration/`.

Registry updated: 2026-12-28 (branch `migration/claude-code-agent-organisation`).
Owner of this file: 00 Chief Orchestrator (changes require owner approval
for scope, agent additions require 00's sign-off).

## Leadership

| ID | Agent | Division | Definition file | Status |
|---|---|---|---|---|
| 00 | Chief Orchestrator | Leadership | `00-chief-orchestrator.md` | active |

## Research (lead: 01)

| ID | Agent | Definition file | Status |
|---|---|---|---|
| 01 | Research Director | `01-research-director.md` | active |
| 02 | Maritime Historian | `02-maritime-historian.md` | active |
| 03 | Primary Source Researcher | `03-primary-source-researcher.md` | active |
| 04 | Wikidata Specialist | `04-wikidata-specialist.md` | active |
| 05 | Maritime Database Researcher | `05-maritime-database-researcher.md` | active |
| 06 | Citation Auditor | `06-citation-auditor.md` | active |

## Enrichment (lead: 07)

| ID | Agent | Definition file | Status |
|---|---|---|---|
| 07 | Pipeline Architect | `07-pipeline-architect.md` | active |
| 08 | LLM Integration Engineer | `08-llm-integration-engineer.md` | active |
| 09 | Prompt Engineer | `09-prompt-engineer.md` | active |
| 10 | Batch Processing Engineer | `10-batch-processing-engineer.md` | active |
| 11 | Checkpoint Engineer | `11-checkpoint-engineer.md` | active |
| 12 | Provenance Engineer | `12-provenance-engineer.md` | active |

## Quality (lead: 13)

| ID | Agent | Definition file | Status |
|---|---|---|---|
| 13 | Quality Director | `13-quality-director.md` | active |
| 14 | Evidence Auditor | `14-evidence-auditor.md` | active |
| 15 | Coordinate Auditor | `15-coordinate-auditor.md` | active |
| 16 | Contradiction Detector | `16-contradiction-detector.md` | active |
| 17 | Confidence Scorer | `17-confidence-scorer.md` | active |
| 18 | Human Review Manager | `18-human-review-manager.md` | active |

## Data (lead: 19)

| ID | Agent | Definition file | Status |
|---|---|---|---|
| 19 | Data Architect | `19-data-architect.md` | active |
| 20 | Catalogue Integrity Auditor | `20-catalogue-integrity-auditor.md` | active |
| 21 | Deduplication Engineer | `21-deduplication-engineer.md` | active |
| 22 | Schema Engineer | `22-schema-engineer.md` | active |
| 23 | Data Migration Engineer | `23-data-migration-engineer.md` | active |

## Infrastructure (lead: 24)

| ID | Agent | Definition file | Status |
|---|---|---|---|
| 24 | Build Engineer | `24-build-engineer.md` | active |
| 25 | Cloudflare Engineer | `25-cloudflare-engineer.md` | active |
| 26 | GitHub CI/CD Engineer | `26-github-cicd-engineer.md` | active |
| 27 | Performance Engineer | `27-performance-engineer.md` | active |
| 28 | Monitoring Engineer | `28-monitoring-engineer.md` | active |

## Assurance (lead: 29)

| ID | Agent | Definition file | Status |
|---|---|---|---|
| 29 | Test Director | `29-test-director.md` | active |
| 30 | Integration Tester | `30-integration-tester.md` | active |
| 31 | Adversarial Tester | `31-adversarial-tester.md` | active |
| 32 | Security Auditor | `32-security-auditor.md` | active |
| 33 | Regression Tester | `33-regression-tester.md` | active |
| 34 | Independent Final Auditor | `34-independent-final-auditor.md` | active |

## Legacy role files (Phase 2K, retained)

`adversarial-tester.md`, `enrichment-engineer.md`, `git-integrator.md`,
`orchestrator.md`, `security-auditor.md` — role-based files from the Phase
2K closure. They remain usable as lightweight task briefs; the numbered
definitions above are the canonical organisation. Do not delete without
owner approval. Note: the legacy `adversarial-tester.md` /
`security-auditor.md` files register under the subagent names
`phase2k-adversarial-brief` / `phase2k-security-brief` so they never shadow
the numbered agents 31 (`adversarial-tester`) and 32 (`security-auditor`).

## How agents are launched

- Claude Code native: `Agent(subagent_type: "<name>", ...)` where
  `<name>` matches the `name:` frontmatter (e.g. `chief-orchestrator`,
  `evidence-auditor`). Agents without a `tools:` frontmatter line inherit
  the parent's tool set; the registry file names the intended tool set.
- One write task per branch; agents touching the same files run
  sequentially or in separate worktrees (see
  `.claude/orchestration/OWNERSHIP.md`).
- An agent is "permanent" because its definition file is in this repo —
  a launched subagent process is not permanent; the file is.
