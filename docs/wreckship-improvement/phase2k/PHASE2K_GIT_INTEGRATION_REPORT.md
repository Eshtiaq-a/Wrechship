# Phase 2K Git Integration Report

## Branch State

- **Current branch:** `phase2/phase2k-production-reliability` at `a3d075c1`.
- **Local `main`:** `a3d075c1` (same commit; `git rev-parse main` confirms).
- **Remote `origin/main`:** `a3d075c1` (verified via `git ls-remote origin refs/heads/main`).
- **Phase 2K work:** UNCOMMITTED in the working tree (7 modified source files + 4 new test files + pilot outputs + docs).

## 4-Logical-Commit Plan (on `phase2/phase2k-production-reliability`)

| Commit | Label | Files Included | SHA Verify |
|---|---|---|---|
| **A** | Source fixes | `functions/wreck/[slug].js`, `scripts/enrich_pilot.py`, `scripts/llm/coordinate_guard.py`, `scripts/llm/evidence.py`, `scripts/llm/prompts.py`, `scripts/llm/provenance.py`, `scripts/quality_gate.py` | Before first commit: `shasum -a 256 data/incidents.js` = `a079589c...15a8719eb`. After: same SHA. |
| **B** | New tests | `tests/test_adversarial_k15.py`, `tests/test_adversarial_k3.py`, `tests/test_integration.py`, `tests/test_enrich_pilot_integration.py` | After commit B: run `python3 tests/test_quality_gate.py` (50/50 PASS). |
| **C** | Pilot outputs | `data/enrichments/phase2k/` (9 dry-run artifact files) | After commit C: re-run `python3 scripts/generate_shards.py` → 29 shard files present; then `python3 -m pytest tests/test_quality_ids.py tests/test_source_quality.py` (environmental guard: these tests need `dist/data/shards/index.json` present). |
| **D** | Reports + migration docs | `docs/wreckship-improvement/phase2k/` + `CLAUDE.md` (repo root) + `.claude/agents/*.md` (5 files) | After commit D: verify all 6 closure report files exist and have >50 lines each. |

## Branch Integration Policy

- **Chore branches excluded:** `origin/cursor/auto-wrecks-*` (already merged into main, zero unique commits), `origin/cursor/chore/auto-wrecks-*`, `origin/cursor/chore/wikidata-ingest-*` — **DO NOT merge** (they mutate `data/incidents.js`).
- **All `origin/cursor/*` already in main** — no merge work needed beyond Phase 2K working-tree commits.
- **Phase 2K is the final phase** — no Phase 2L/2M/2N/2O/2P to introduce.

## Merge + Push Sequence

```bash
# 1. Verify catalogue before any commit
shasum -a 256 data/incidents.js   # must be a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb

# 2. Commit A (source fixes) — re-verify SHA after
git add functions/wreck/[slug].js scripts/enrich_pilot.py scripts/llm/coordinate_guard.py scripts/llm/evidence.py scripts/llm/prompts.py scripts/llm/provenance.py scripts/quality_gate.py
git commit -m "phase2k: source fixes — 7 modified files for adversarial reliability & CI/CD hardening"
shasum -a 256 data/incidents.js   # must still be a079589c...15a8719eb

# 3. Commit B (new tests)
git add tests/test_adversarial_k15.py tests/test_adversarial_k3.py tests/test_integration.py tests/test_enrich_pilot_integration.py
git commit -m "phase2k: new adversarial + integration test suite"
python3 tests/test_quality_gate.py     # expect 50/50 PASS
python3 -m pytest tests/test_prompts_pv2.py tests/test_evidence.py tests/test_provenance.py tests/test_coordinate_guard.py tests/test_source_quality.py tests/test_quality_ids.py tests/test_adversarial_k15.py tests/test_integration.py tests/test_enrich_pilot_integration.py tests/test_adversarial_k3.py -q --tb=short  # expect 188 passed, 0 failed

# 4. Commit C (pilot outputs)
git add data/enrichments/phase2k/
git commit -m "phase2k: Phase 2K dry-run pilot outputs (100 records, 9 artifacts, 0 LLM calls)"
python3 scripts/generate_shards.py     # produce 28 chunks + index.json
python3 -m pytest tests/test_quality_ids.py tests/test_source_quality.py  # expect pass (shards present)

# 5. Commit D (reports + migration docs)
git add docs/wreckship-improvement/phase2k/ CLAUDE.md .claude/agents/*.md
git commit -m "phase2k: closure reports, CLAUDE.md, Claude Code agent files"
# verify each report > 50 lines

# 6. Merge to main
git checkout main && git merge --no-ff phase2/phase2k-production-reliability -m "phase2k: Phase 2K final closure — production reliability, adversarial testing & CI/CD hardening"

# 7. Final regression on main
python3 tests/test_quality_gate.py     # 50/50 PASS
python3 -m pytest tests/test_prompts_pv2.py tests/test_evidence.py tests/test_provenance.py tests/test_coordinate_guard.py tests/test_source_quality.py tests/test_quality_ids.py tests/test_adversarial_k15.py tests/test_integration.py tests/test_enrich_pilot_integration.py tests/test_adversarial_k3.py -q --tb=short  # 188 passed, 0 failed

# 8. Push
git push origin main

# 9. Confirmation
git ls-remote origin refs/heads/main   # must match local git rev-parse main

# 10. Cloudflare Pages auto-deploy confirmation
# (check dashboard after connector fires on push)
```

## Pre-Commit Checklist (before Commit A)

- [ ] `shasum -a 256 data/incidents.js` = `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`
- [ ] No `data/incidents.js` modifications in any commit (SHA must stay byte-identical across all 4 commits + merge)
- [ ] `.env` not added to git (already gitignored)
- [ ] No secrets in any committed file

## Post-Push Verification

- [ ] `git ls-remote origin refs/heads/main` SHA matches local `git rev-parse main`
- [ ] Cloudflare Pages Free file-count gate: 7,721 files (build + shards) vs. 18,000 threshold
- [ ] No force-push, no manual Wrangler deployment
- [ ] All 6 Phase 2K closure report files exist in `docs/wreckship-improvement/phase2k/`
- [ ] `CLAUDE.md` at repo root, `.claude/agents/` with 5 role files present