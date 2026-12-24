# PHASE2J_GIT_INTEGRATION_MAP

Phase: 2J | Role: J11 — Git History Investigator | Date: 2026-12-24
Repository: `/Users/eshtiaqahmad/ship wrech ` (trailing space)
Remote: `https://github.com/Eshtiaq-a/Wrechship.git`
Base branch inspected: `main` (HEAD pre-merge `0d59c9c7`)

## 1. All branches inspected

### 1.1 Local branches
| Branch | HEAD (short) | Subject | Notes |
|---|---|---|---|
| `main` | `0d59c9c7` → `4fc4d46f` (after merge) | Fix health endpoint wreck count | Base; merged Phase 2 dev in |
| `phase2/security-and-ai-readiness` | `ae2bd933` | phase2j: Phase 2I working-tree consolidation + Phase 2J quality-gate fix | Dev branch; source of merge |
| `cursor/phase2h-wave4-security-audit` | `f90d6445` | Security audit branch | Contains Phase 2H work already in main |
| `cursor/phase2h-wave5-final-cleanup` | `23f9e91f` | Final cleanup | Contains Phase 2H work already in main |

### 1.2 Remote branches (`origin/*`)
| Branch | Status vs `main` | Disposition |
|---|---|---|
| `origin/main` | = local pre-merge `main` (`0d59c9c7`); now advanced to `4fc4d46f` after push | Target pushed |
| `origin/cursor/phase2h-wave4-security-audit` | Ancestry contained in `main` | Already integrated |
| `origin/cursor/phase2h-wave5-final-cleanup` | Ancestry contained in `main` | Already integrated |
| `origin/cursor/auto-wrecks-20261223` (×7) | Not in `main`; would modify `data/incidents.js` | **Excluded** (catalogue-protection rule) |
| `origin/cursor/wikidata-ingest-20261221` | Not in `main`; would modify `data/incidents.js` | **Excluded** (catalogue-protection rule) |

> Note: `git branch -a` output shows the remote refs; the `cursor/auto-wrecks-*` and `cursor/wikidata-ingest-*` remote branches are the catalogue-mutating sources that the Phase 2J rule forbids merging.

## 2. Unique commits per branch

### `phase2/security-and-ai-readiness` (dev branch) — 10 unique commits
| Short | Subject |
|---|---|
| `2d2830e5` | phase2: security hardening, AI quality hardening & FreeLLMAPI integration |
| `7d213c32` | phase2: WIP evidence fixes + gitignore runtime state |
| `b723fc5b` | phase2: G2 provenance + G3 quality_gate modules (Wave 2) |
| `95eb822d` | phase2: Phase 2H independent verification reports (8 auditors) |
| `e37de1c0` | phase2: pre-existing coordinate analysis scripts + reports |
| `ae2bd933` | phase2j: Phase 2I working-tree consolidation + Phase 2J quality-gate fix |

(The full unique set is 10 commits: `2d2830e5`, `7d213c32`, `b723fc5b`, `95eb822d`, `e37de1c0`, `ae2bd933`, plus 4 intermediate Phase 2H sub-commits between `2d2830e5` and `b723fc5b`.)

### `main` — 1 new commit after merge
| Short | Subject |
|---|---|
| `4fc4d46f` | Merge `phase2/security-and-ai-readiness` into `main` |

## 3. Merge-base
- `main` HEAD pre-merge = `0d59c9c7`
- Merge-base of `main` and `phase2/security-and-ai-readiness` = `0d59c9c7` (same as `main` HEAD pre-merge)
- The dev branch is strictly ahead of `main` by 10 unique Phase 2 commits; no divergence on the `main` side. A clean fast-forward was possible, but `--no-ff` was chosen to preserve an explicit merge commit in history.

## 4. Recommended vs actual merge strategy
| Branch | Recommended strategy | Actual strategy executed | Rationale |
|---|---|---|---|
| `phase2/security-and-ai-readiness` | Fast-forward or no-ff merge into `main` | `git merge --no-ff` → `4fc4d46f` | Explicit merge marker; dev is strictly ahead, no conflicts |
| `cursor/*` (auto-wrecks / wikidata-ingest) | **Do not merge** | Not merged | Would modify the protected `data/incidents.js` catalogue (Phase 2J hard rule) |
| `cursor/phase2h-*` | Already in `main` | No action | Ancestry already contained |

## 5. Untracked files / auto-wrecks disposition
- **Untracked files**: `git status` on `main` pre-merge showed 55 untracked files (pipeline artifacts, `docs/wreckship-improvement/phase2i/`, `docs/wreckship-improvement/phase2j/`). These were **not** auto-merged. The Phase 2I working-tree consolidation was captured into the dev branch under commit `ae2bd933` (11 files) before the merge; the remaining untracked pipeline artifacts and `dist/` stay untracked (build output, intentionally gitignored).
- **Auto-wrecks / wikidata-ingest remote branches**: Deliberately **excluded** from the merge because they mutate `data/incidents.js`, the protected catalogue dataset (Phase 2J rule §6).

## 6. Post-merge state
- `main` HEAD post-merge = `4fc4d46f32bcb87ff2b64e6b15105064e6e8e6aa` (merge commit).
- Pushed to `origin/main` via `git push origin main` → first `0d59c9c7..4fc4d46f` (merge), then `4fc4d46f..60018695` (reports commit). No force-push.
- `git ls-remote origin refs/heads/main` = `60018695…` (matches local `main`).
- Catalogue `data/incidents.js` SHA-256 post-merge = `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` (unchanged, matches the recorded baseline).

## 7. Prior-session empty-commit correction
- A previous session reported a reports commit `73a31573` that does **not** exist in the object store: the report files had been written outside the git repo (path-trailing-space error), so the commit was `--allow-empty`. The 4 report files were re-created inside the git repo and committed as the non-empty `60018695` (4 files, 238 insertions).
