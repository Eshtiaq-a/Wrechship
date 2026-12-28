# Wreckship — Agent Execution Ledger

Owned by 00. Append-only per task. One row per launched task.
Status values: `briefed → running → reported → verified → integrated → closed`.
"verified" requires 00 to have checked the evidence (never trust, verify).
Regression attestations by 33 are appended in the section below.

## Tasks

| # | Date | Agent | Task (brief) | Branch | Status | Evidence / report location |
|---|---|---|---|---|---|---|
| T-001 | 2026-12-28 | 00 | Repository recovery + baseline record | `main` @ `ec5e6e0d` | closed | `docs/.../phase2k/` baseline section + this branch |
| T-002 | 2026-12-28 | 00 | Rebuild dist + shards (was missing in checkout; 3 pytest failures root-caused to missing `dist/data/shards/index.json`) | `migration/claude-code-agent-organisation` | closed | build log; suite went 185→188→193 passing |
| T-003 | 2026-12-28 | 13/31 | Investigate K1-QG-04 / K1-QG-08 / correlated-dedup / severity consistency; add 5 regression probes | `migration/claude-code-agent-organisation` | verified | `tests/test_adversarial_k3.py` §16 probes; defect register entries D-01..D-07 |
| T-004 | 2026-12-28 | 00 | Author 35 numbered agent definitions + shared rules + registries | `migration/claude-code-agent-organisation` | running | `.claude/agents/*.md`, `.claude/rules/`, `.claude/agent-registry/AGENTS.md` |

## Regression attestations (33)

| Date | Branch @ SHA | 50-case runner | pytest roster | k3 runner | dist files | catalogue SHA | Verdict |
|---|---|---|---|---|---|---|---|
| 2026-12-28 | `main` @ `ec5e6e0d` (post-dist-rebuild) | 50/50 | 188 passed, 14 warnings (13 cosmetic known) | 15/15 | 7,719 | match | ATTESTED |
| 2026-12-28 | `migration/...` @ (K1-QG probes added) | 50/50 | 193 passed, 15 warnings | 20/20 | 7,719 | match | ATTESTED |

Notes:
- dist file count 7,719 (under 18,000 operational target; hard limit 20,000).
- The 14th warning is a new `PytestReturnNotNoneWarning`-class cosmetic
  notice; tracked, not suppressed.
