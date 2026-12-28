# Wreckship — Division Rules

Division-level rules supplementing `.claude/rules/SHARED-RULES.md`.
Each agent follows: its own definition + its division's section + shared rules.

## Research (01–06)

- Mission: find and verify $0 sources for wreck record enrichment
  (Wikipedia/Wikidata public data, public-domain archives, open press).
- Every claim needs a verifiable, non-paywalled URL or document citation.
- No scraping that violates a site's terms; no paid databases or APIs.
- Outputs are candidate claims with citations, never direct catalogue writes.
- Division lead (01) plans research batches and routes claims to the
  Enrichment division (07) as structured input.

## Enrichment (07–12)

- Owns `scripts/enrich_pilot.py`, `scripts/llm/*`, pipeline chain and
  checkpoints.
- Pipeline chain is fixed: `prompts.validate_output(pv-2)` →
  `evidence.audit_evidence` (G1) → `provenance.assess_provenance` (G2) →
  `quality_gate.evaluate_enrichment` (G3) → `enrich_pilot.process_slug`
  routing.
- No new LLM providers; FreeLLMAPI adapter only ($0, local).
- Every output remains `pending_human_review` (see shared rules §0).
- Dry-run must remain available and zero-cost; live runs are brief-gated.

## Quality (13–18)

- Owns `scripts/quality_gate.py` and the adversarial test areas.
- Decision policy is **severity-driven, never score-driven**:
  critical → REJECTED; major (no critical) → QUARANTINED;
  minor/none → APPROVED_FOR_HUMAN_REVIEW.
- Scores (`factual_confidence`, `provenance_quality`, `evidence_support`,
  `overall`) are advisory only and can never change the decision.
- Severity normalization fails CLOSED: unknown → major.
- 18 owns the REVIEW_SHEET workflow and the re-review path for
  quarantined records.

## Data (19–23)

- Owns the catalogue schema, shards, and migration mechanics.
- `data/incidents.js` stays byte-identical (see shared rules §0) — any
  catalogue change happens only via owner-approved migration work,
  never by agents directly.
- Shards: 28 chunks of 750 + `index.json`; parse guard expects
  `total == 20930`. Rebuild `dist/` before pipeline runs.
- 21 owns deduplication logic (both record-level and finding-level,
  e.g. K1-QG-04 dedup identity rules).

## Infrastructure (24–28)

- Owns `scripts/build.mjs`, `functions/`, `.github/workflows/`,
  Cloudflare Pages configuration.
- Static-first: no server-side data access, no databases, no paid
  Cloudflare plans.
- FreeLLMAPI must never be called from production Pages Functions —
  it runs on the owner's machine.
- File-count gate: `find dist -type f | wc -l` must stay < 18,000
  (hard limit 20,000). Report the count in every build report.
- 28: monitoring is $0 (Pages analytics, `/health` endpoint, logs).

## Assurance (29–34)

- Owns `tests/` — the full roster (see shared rules §2) and the
  self-running gate suite.
- No agent outside Assurance may delete, skip, or weaken a test to
  make a build pass; proposed test changes must be justified in the
  report and verified by 33 (regression) before integration.
- 34 is the last gate before owner sign-off: independent, read-only
  re-verification of the phase's claims against its own fresh runs.
- 32 (security) audits for XSS in functions, secret leakage, catalogue
  mutation paths, and auto-approval bypass.
