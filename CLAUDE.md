# Wreckship — Onboarding Guide (for Claude Code / new engineer)

Wreckship is an **open-source shipwreck catalogue**: ~20,930 wreck records browsable
as static pages, deployed on **Cloudflare Pages Free**. Strict **$0 budget** — no
paid APIs, DBs, or hosting. Everything you build must stay free, static, and
reproducible.

> Repo path on this machine contains a **trailing space** (`.../ship wrech `).
> Always quote the path in shell commands.

## 1. What this is

- A static site (vanilla HTML/JS) built into `dist/`, plus Cloudflare Pages
  **functions/** for per-slug enrichment endpoints.
- Core data: `data/incidents.js` — the **protected catalogue** (20,930 records).
- Enrichment pipeline (Phase 2K): LLM-generated descriptions/fields for pilot
  slugs, gated by mechanical checks, **never auto-approved** — always
  `pending_human_review`.

## 2. Repo layout

| Path | Purpose |
|---|---|
| `dist/` | Build output (site + `data/shards/` 28 chunk JSON + `index.json`). Rebuild with `npm run build`, then `python3 scripts/generate_shards.py`. |
| `data/incidents.js` | **Protected catalogue, READ-ONLY.** SHA-256 `a079589c...15a8719eb` (20,930 records). Must never change. |
| `data/enrichments/pilot/` | Phase 2F pilot outputs: 20 accepted records, REVIEW_SHEET.md, per-slug JSON, usage log. |
| `data/enrichments/phase2k/100/` | 100-record dry-run pilot: 9 artifacts (review sheet, results, summary, execution logs, rejected/quarantined lists, provenance report, evidence audit). |
| `scripts/` | Build/generation (`build.mjs`, `generate_shards.py`), quality scoring (`quality_score.py`, `source_quality.py`), enrichment (`enrich_pilot.py`), gate (`quality_gate.py`), `scripts/llm/` (below). |
| `scripts/llm/prompts.py` | Canonical prompts `pv-1`/`pv-2`, `validate_output()` validator. |
| `scripts/llm/evidence.py` | **G1** — `audit_evidence()` (fabricated citations, URL matching, banned content). |
| `scripts/llm/provenance.py` | **G2** — `assess_provenance()` / `evidence_trust_level()` (trust levels 0–4, source verification). |
| `scripts/llm/coordinate_guard.py` | **G3** — `check_no_new_coordinates()` (no fabricated coordinates; catalogue-echo allowed). |
| `scripts/llm/freellmapi.py` | FreeLLMAPI adapter (local, free tier). |
| `tests/` | All test suites (see §7). |
| `functions/` | Cloudflare Pages functions: `wreck/[slug].js`, `api/wreck/[slug].js`, `health.js`, `_security-headers.js`. |
| `.claude/agents/` | Permanent multi-agent organisation: 35 numbered definitions (00–34) + 5 legacy Phase 2K role files (see `.claude/agent-registry/AGENTS.md`). |
| `.claude/rules/` | Shared + division agent rules (`SHARED-RULES.md`, `DIVISIONS.md`). |
| `.claude/orchestration/` | Master roadmap, execution ledger, defect register, ownership registry, deliverables index. |

## 3. Enrichment pipeline chain

```
prompts.validate_output(pv-2)
   → llm.evidence.audit_evidence          (G1: fabricated citations, evidence classes)
   → llm.provenance.assess_provenance / evidence_trust_level  (G2: trust 0–4)
   → quality_gate.evaluate_enrichment      (G3 gate: severity-driven decision)
   → enrich_pilot.process_slug routing     (K14-QF-03: distinct outcomes)
```

`enrich_pilot.process_slug` routes each candidate by gate decision:
- `APPROVED_FOR_HUMAN_REVIEW` → outcome `processed` (still awaiting human sign-off)
- `QUARANTINED` → outcome `quarantined` (re-reviewable, held)
- `REJECTED` → outcome `rejected` (terminal quality failure)
- `dry_run` mode → `dry_run_previewed`, **zero LLM calls**, checkpoint untouched.

## 4. Decision policy (severity-driven, never score-driven)

From `scripts/quality_gate.py`:
- Any **critical** finding (or non-empty `validation.errors`) → `REJECTED`
- Any **major** finding, no critical → `QUARANTINED`
- Only **minor** / none → `APPROVED_FOR_HUMAN_REVIEW`

Scores (`factual_confidence`, `provenance_quality`, `evidence_support`, `overall`)
are **advisory only** — they can never upgrade or downgrade the decision.
Severity normalization fails CLOSED (unknown → `major`).

## 5. Human-approval rule (K14-QF-02 — critical invariant)

Automated eligibility is **not** human approval. Every output document carries:
- `validation_status: "pending_human_review"`
- `human_approval_required: true`
- `auto_approved: false`

Never remove these fields or set `auto_approved: true`. No auto-merge into
`data/incidents.js` ever happens; each candidate requires explicit human approval
on the REVIEW_SHEET.

## 6. Catalogue protection

- `data/incidents.js` is READ-ONLY. Verify integrity after any session:
  `shasum -a 256 data/incidents.js` must equal
  `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`.
- **Never merge** `chore/auto-wrecks-*` or `chore/wikidata-ingest-*` branches —
  they mutate the catalogue. All `origin/cursor/*` branches are already merged.
- Shard index parse guard: `enrich_pilot` expects index `total == 20930`; rebuild
  dist before pipeline runs.

## 7. Build + test commands (exact)

```bash
# Build (creates dist/, 7,692 files)
npm run build                          # exit 0 expected

# Generate shards (28 chunks + index.json → dist/data/shards/, +29 files)
python3 scripts/generate_shards.py     # RUN BEFORE quality-ids / source-quality tests

# Quality-gate self-running suite (NOT a pytest file — run directly)
python3 tests/test_quality_gate.py     # expect 50/50 PASS

# Full pytest roster (193 tests)
python3 -m pytest tests/test_prompts_pv2.py tests/test_evidence.py tests/test_provenance.py \
  tests/test_coordinate_guard.py tests/test_source_quality.py tests/test_quality_ids.py \
  tests/test_adversarial_k15.py tests/test_integration.py tests/test_enrich_pilot_integration.py \
  tests/test_adversarial_k3.py        # expect 193 passed, 0 failed
```

Notes: `test_quality_gate.py` is a self-runner — do not add it to the pytest
roster. 13 harmless `PytestReturnNotNoneWarning`s in `test_provenance.py` are
expected. `test_adversarial_k3.py` is collected by the pytest roster above and
also runs standalone as a self-runner (`python3 tests/test_adversarial_k3.py`,
expect 20/20).

## 8. Git rules

- No force-push. No manual `wrangler`/`wrangler pages deploy` — deploys happen
  via the Cloudflare Pages connector (push to main → auto-deploy).
- No secrets in git: `.env` is gitignored; `FREELLMAPI_API_KEY` lives **only** in
  `.env`, never in tracked files or reports.
- Verify `data/incidents.js` SHA before and after each commit; the file must stay
  byte-identical (SHA-256 above).
- 4-commit structure for the Phase 2K tree: (A) source fixes, (B) new tests,
  (C) pilot outputs under `data/enrichments/phase2k/`, (D) reports + migration
  docs. See `docs/wreckship-improvement/phase2k/PHASE2K_GIT_INTEGRATION_REPORT.md`.

## 9. LLM configuration (FreeLLMAPI, $0)

- Adapter: `scripts/llm/freellmapi.py`; base URL default
  `http://127.0.0.1:31415/v1`.
- Env vars (`.env` is **not** auto-loaded — export manually before a live run):
  `WRECKSHIP_LLM_BASE_URL` (default `http://127.0.0.1:31415/v1`),
  `WRECKSHIP_LLM_MODEL` (default `auto`), `FREELLMAPI_API_KEY`.
- Phase 2K closure used **dry-run only** (0 LLM calls, $0). Live runs remain
  available but were deliberately not executed during closure.

## 10. Current state + known limitations + how to resume

**State (2026-12-29):** Phase 2K closure + Claude Code migration complete.
`main` = `origin/main` (all Phase 2K commits pushed). Permanent multi-agent
organisation in place: 35 numbered agents (`.claude/agents/00-`…`34-`), shared
rules (`.claude/rules/`), registry + orchestration (`.claude/agent-registry/`,
`.claude/orchestration/`), startup docs (`.claude/README.md`).
Full suite green: 50/50 gate self-runner + 193 pytest + 20/20 k3 self-runner.
dist = 7,719 files (under the 18,000 Cloudflare Free file gate).
Catalogue SHA `a079589c…15a8719eb` intact.

**Known limitations:**
- Live-LLM response verification (D-05) not tested — owner-gated, deferred
  to Phase 2L's 100-record controlled run.
- 14 cosmetic pytest warnings (13 in `test_provenance.py` + 1) are expected;
  tracked, not suppressed.
- 500/1000-record scale progression not yet run (empty on-demand dirs via
  `--output-dir`) — Phase 2L/2M scope.
- Cloudflare deploy for the final state not confirmed live by owner.

**To resume Phase 2L (owner sign-off on 2K closure first):** read
`docs/wreckship-improvement/phase2k/FINAL_REPORT_TO_OWNER.md` (verdict + sign-
off request) and `FINAL_AUDIT_REPORT.md` (CLEAN-WITH-NOTES). Start Claude
Code with this file as context; launch agent 00 (`.claude/README.md` "How to
start the Chief Orchestrator"). 2L = 100-record controlled enrichment (first
live-LLM run — export `.env`, gateway at `http://127.0.0.1:31415/v1`).
Do NOT start 2L without explicit owner authorization.
