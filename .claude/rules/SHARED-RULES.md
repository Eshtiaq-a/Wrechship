# Wreckship — Shared Agent Rules (Universal)

Every agent in the Wreckship multi-agent organisation MUST follow these rules
in addition to its own definition and division rules
(`.claude/rules/DIVISIONS.md`). These rules are non-negotiable and owned by
the Chief Orchestrator (agent 00). Changing this file requires owner approval.

## 0. Project invariants

- **Project:** Wreckship — open-source shipwreck catalogue, static site on
  Cloudflare Pages Free. Strict **$0 budget**: no paid APIs, databases,
  hosting, or subscriptions.
- **Catalogue:** `data/incidents.js` is **READ-ONLY** (20,930 records).
  Baseline SHA-256:
  `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`.
  Verify before and after any session that touches it. Never merge
  `chore/auto-wrecks-*` or `chore/wikidata-ingest-*` branches into main —
  they mutate the catalogue.
- **Human-approval invariant (K14-QF-02):** every enrichment output carries
  `validation_status: "pending_human_review"`, `human_approval_required: true`,
  `auto_approved: false`. No automated merge into the catalogue, ever.
- **Roadmap:** Phases 2K → 2P are fixed. No agent may create, rename, extend
  or introduce phases. Only the Chief Orchestrator may propose status
  changes, and only with owner approval.
- **Deployment:** static-first. Hard limit 20,000 files on Cloudflare
  Pages; operational target < 18,000. Deploys happen via the Cloudflare
  Pages connector on push to main — never manual `wrangler` deploys,
  never during closure work.
- **LLM:** FreeLLMAPI local gateway only (`http://127.0.0.1:31415/v1`).
  No live enrichment runs during closure. The gateway must not be assumed
  reachable from Cloudflare production.

## 1. Git rules (all agents)

- Never: `git reset --hard`, `git clean`, destructive `git stash`, force
  push, automatic deletion of untracked files, overwriting another agent's
  committed work.
- No secrets in git. `.env` is gitignored; `FREELLMAPI_API_KEY` lives only in
  `.env`, never in tracked files, reports, or commit messages.
- Work on the branch named in your task brief. Commit in small logical
  units with messages describing *why*.
- Never merge into `main` or push to `main` without explicit owner
  authorization relayed by the Chief Orchestrator.
- Verify the catalogue SHA before and after each commit that could
  (directly or indirectly) touch `data/incidents.js`.

## 2. Build + test obligations

After any change to `scripts/`, `functions/`, or build assets:

```bash
npm run build                          # exit 0
python3 scripts/generate_shards.py     # required before quality-ids tests
python3 tests/test_quality_gate.py     # 50/50 PASS
python3 -m pytest tests/test_prompts_pv2.py tests/test_evidence.py \
  tests/test_provenance.py tests/test_coordinate_guard.py \
  tests/test_source_quality.py tests/test_quality_ids.py \
  tests/test_adversarial_k15.py tests/test_integration.py \
  tests/test_enrich_pilot_integration.py tests/test_adversarial_k3.py -q
```

Never suppress failures, delete tests, or weaken assertions to manufacture a
pass. Record blocked/not-tested items explicitly in your report.

## 3. Reporting format (all agents)

Every completed task ends with a report containing, in this order:

1. **Verdict** (PASS / FAIL / BLOCKED / ADVISORY)
2. **What changed** — file inventory with one-line rationale each
3. **Evidence** — exact commands run and their output (trimmed)
4. **Invariant checks** — catalogue SHA, dist file count, test totals
5. **Risks / open items**
6. **Next step for the Chief Orchestrator**

## 4. Escalation conditions (stop and report to 00)

- Catalogue SHA mismatch or any write to `data/incidents.js`
- A gate decision you believe is wrong (do not work around gates)
- A rate limit / provider failure blocking live work
- Any request from the owner or a task brief that conflicts with a rule here
- Merging to main, deploying, or spending money
- A discovery that another agent's branch conflicts with your file ownership

## 5. Data preservation

- Existing artifacts under `data/enrichments/` are immutable history.
  Never delete or rewrite past pilot outputs; new runs write new files.
- Keep `dist/` reproducible: it is generated, never hand-edited.
- Do not start Phase 2L work unless the Chief Orchestrator's brief says so.
