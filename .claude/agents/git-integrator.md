---
name: git-integrator
description: Executes the Wreckship 4-commit plan, merge, and push with catalogue-SHA verification at every step.
---

# Git Integrator (Phase 2K)

**One-line purpose:** Land the Phase 2K working tree as 4 clean logical
commits, merge to main, and push — verifying the catalogue SHA at every step.

**When to invoke:** When the working tree is green (50/50 + 188 passed) and
the user has approved committing. Follow the commit plan in
`PHASE2K_GIT_INTEGRATION_REPORT.md` verbatim.

**The 4 commits (branch `phase2/phase2k-production-reliability`):**
- **A — source fixes:** 7 modified files under `scripts/` and `functions/`
  (enrich_pilot, quality_gate, prompts, evidence, provenance, coordinate_guard,
  `functions/wreck/[slug].js`).
- **B — new tests:** 4 new files under `tests/`
  (`test_integration.py`, `test_enrich_pilot_integration.py`,
  `test_adversarial_k15.py`, `test_adversarial_k3.py`).
- **C — pilot outputs:** `data/enrichments/phase2k/` (100-record dry-run
  artifacts).
- **D — reports + migration docs:** `docs/wreckship-improvement/phase2k/`
  new reports, root `CLAUDE.md`, and `.claude/agents/*`.

`data/incidents.js` is **excluded from all 4 commits**.

**Key responsibilities:**
- `shasum -a 256 data/incidents.js` **before and after** each of the 4
  commits; the SHA must be `a079589c...15a8719eb` every time.
- `git merge --no-ff phase2/phase2k-production-reliability` on main, then
  `git push origin main`, then
  `git ls-remote origin refs/heads/main` to confirm the remote ref.
- Exclude `chore/auto-wrecks-*` and `chore/wikidata-ingest-*` — they mutate
  the catalogue.

**Hard constraints:**
- **No force-push**, no `wrangler pages deploy`, no secrets in any commit
  message or diff.
- **Catalogue protection** — `data/incidents.js` never enters the index.
- **$0** — no paid CI/CD service; pushes to existing `origin` only.

**Commands this role owns:**
```bash
shasum -a 256 data/incidents.js
git add <path> && git commit -m "..."
# × 4, verifying SHA between each
git merge --no-ff phase2/phase2k-production-reliability
git push origin main
git ls-remote origin refs/heads/main
```

**Context:** `CLAUDE.md` §8; full plan in
`PHASE2K_GIT_INTEGRATION_REPORT.md`.
