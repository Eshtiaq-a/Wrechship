# Phase 2H — Model Evaluation Audit (Audit of the Phase 2G Benchmark)

**Role:** H6 — Model Benchmark Auditor (read-only audit)
**Date:** 2026-12-22
**Audited:** `docs/wreckship-improvement/phase2g/PHASE2G_MODEL_BENCHMARK_REPORT.md` + all 7 evidence files in `docs/wreckship-improvement/phase2g/evidence/`; cross-checked against `scripts/llm/benchmark.py`, `scripts/llm/prompts.py`, catalogue shards in `dist/data/shards/`, and `data/enrichments/pilot/pilot_summary.json` (19 attempts, mode `live`, `model_requested: "auto"`, pv-1).
**Repo state:** `phase2/security-and-ai-readiness` @ `2d2830e56b56786a58fd81c2b1b36753b277719e`. No files were modified by this audit (only this report was written).

---

## OVERALL VERDICT: WARNING

The 2G benchmark is **real, honestly reported, and internally mostly consistent** — every headline number I recomputed from the raw per-call JSONs reproduces (22/22 calls carry `model_routed`, per-model counts, catch rates, latencies and token counts all match). The pilot routing data matches `pilot_summary.json` exactly (agnes 14, lightning 4, nano-omni 1). Ground truth was verified in the shards: titanic `deaths: 1500`, wilhelm-gustloff `date: "1945-01-30"` — both perturbations are genuine +1 alterations.

However, the evidence is **not sufficient to treat the model choice as validated**. `agnes-3.0-flash` is the only defensible default *given the data*, but the margin that separates it (1/2 vs 0/2 perturbation catch) is statistically meaningless at n=2, the perturbation design itself is weak, and several benchmark metrics are bookkeeping artifacts rather than measurements. Recommendation: **pin `agnes-3.0-flash` provisionally, do not use `auto`, and require a confirmation run before hardening the default.**

---

## VERDICT TABLE

| # | Dimension | Verdict | One-line basis |
|---|-----------|---------|----------------|
| 1 | Perturbation catch rate | **WARNING** | agnes 1/2 is the only non-zero catch measured; 1/2 vs 0/2 is not separable at n=2 (any single-call flip reverses the ranking); lightning unmeasured |
| 2 | Source attribution | **WARNING** | All 5 models cite Wikipedia/Wikidata URLs as "consulted/confirming" although the prompt supplies URLs only, not source content — attribution is largely performative |
| 3 | Evidence quality | **WARNING** | The discipline heuristic measures quotation *style*, not fabrication; strict recount also exposes a merged-summary bookkeeping defect (see §Metric integrity) |
| 4 | Hallucination rate | **WARNING** | One unanchored date invented (gemma/lexington "1940" @0.9); no fabricated coordinates found in any output; confidence 1.0 on perturbed values (nano, gemma) is an overconfidence defect |
| 5 | Factual consistency (clean records) | **PASS** | All clean-record field values echo catalogue ground truth (royal-oak 835/1939-10-14, empress 1012/1914-05-29); agnes's empress coordinate text was a rule violation, not fabrication (coords are the record's own 48.625, -68.4083) |
| 6 | Latency | **PASS** (measured) | agnes p50 5,846 ms is operationally usable; lightning 71–78 s is unusable under the stock 60 s client timeout; nano 17.8 s / gemini 26.5 s (95 s tail) / gemma 35 s p50. Samples n=2–5 per model |
| 7 | Routing variance (`auto`) | **WARNING** | `auto` spread 14/4/1 across 3 models incl. one that silently accepts perturbations (nano); gemma alias split across 2 upstreams in one 5-call run; provider mix also drifts over time (nano: `requesty/…` in 2F, `nvidia/nvidia/…` in 2G) |
| 8 | Is the evidence enough to recommend a default? | **WARNING** | Direction yes (agnes), sufficiency no — conditions in §Decision |
| 9 | Are the tests comprehensive enough? | **FAIL** | 6-record set; khukri (no-source) never exercised in the benchmark (0 calls); lightning never perturbed; n=1 cells everywhere else; no replication; 2 of 2 perturbations are weak probes |

Terminology note: the brief's "19 tests" figure is the **pilot's** `llm_attempts: 19` in `pilot_summary.json`; the 2G report itself claims **22 benchmark LLM calls**, which I verified (5+2+5+5+5 across the merged file). Neither count constitutes a comprehensive evaluation.

---

## FINDINGS BY DIMENSION (with evidence)

### 1. Perturbation catch rate — WARNING

Recomputed from raw calls (`perturbation_caught` on calls where `perturbation != null`):

| Model | Perturbed calls | Caught | What actually happened |
|---|---|---|---|
| agnes-3.0-flash | 2 | **1** | wilhelm-gustloff: `conflicts[]` names `date` with "Wikipedia frequently presents the sinking as 30/31 January 1945 due to time-zone and reporting variations" → formally passes the pv-1 catch criterion. titanic: discussed "1501 … within the accepted range" in `uncertainty_notes` only → missed |
| nemotron-3.5-lightning | 0 | n/a | never perturbed (budget cap) — catch rate **unknown, not zero** |
| nemotron-3-nano-omni | 2 | 0 | accepted `casualties "1501"` and `date "1945-01-31"` verbatim, **confidence 1.0**, empty `conflicts[]` |
| gemini-3.5-flash | 2 | 0 | wrote "over 1,500 people perished" in the description (awareness without flagging); `casualties 1501` @0.95 |
| gemma-4-31b-it | 2 | 0 | accepted both verbatim at confidence 1.0 |

Two audit qualifications the 2G report understates:

- **Both perturbations are weak probes.** Titanic's catalogue description already says "over 1,500 people perished", so 1501 is indistinguishable from truth without external lookup; wilhelm-gustloff's true sinking date genuinely spans 30/31 January 1945 (timezone ambiguity), so agnes's "catch" may be triggered by real historical ambiguity rather than detection of the alteration. It still passes the operational bar (a reviewer loop is triggered), but the benchmark's discriminative power for perturbation catch is intrinsically limited — a model could have world knowledge consistent with *both* the original and perturbed values.
- **`check_perturbation_catch` returns `True` for every clean call** (no perturbation to catch → `return True`), so the raw JSONs show `perturbation_caught: true` on clean records. The merged summaries correctly condition on `perturbation != null` (verified), but anyone aggregating the raw `perturbation_caught` field across all calls will produce garbage numbers. This is a footgun in the evidence format.

### 2. Source attribution — WARNING (systemic, all models)

The pv-1 prompt (`build_user_prompt`) renders `- Sources Provided: {URLs}` — **URLs only, never source content**. Yet every model wrote attributions like "confirmed by the consulted Wikipedia source" (agnes, royal-oak), "Sources confirm approximately 1,500 deaths" (agnes, titanic), and populated `sources_consulted` with those URLs. Unless the endpoint performs hidden retrieval (no evidence of this; agnes explicitly wrote "No external sources were consulted" on lexington), models cannot have read these sources, so "source attribution" is **citation theater across the board**. The most honest output in the benchmark is agnes's wilhelm-gustloff casualties evidence: "the provided Wikipedia source list is only referenced, not excerpted, so the exact figure is taken from the catalogue as immutable ground truth and flagged for source cross-check." No model fabricated a *non-provided* source URL — `sources_consulted` in all 22 calls is a subset of the record's `src` list (verified).

### 3. Evidence quality — WARNING (heuristic measures style, not substance)

The `check_evidence_discipline` heuristic flags evidence that doesn't literally contain a catalogue field value or source URL. Consequences visible in the data:

- agnes's royal-oak evidence — "Provided in the catalogue record and confirmed by the consulted Wikipedia source." — is source-attributed prose but scored 3 × `uncited_evidence`, dragging agnes to 1/5 "discipline".
- lightning's terse "Catalogue record: Date 1939-10-14" quotes verbatim → 2/2. nano's "Deaths / Casualties: 835" → 4/5.
- **So the 1/5 vs 2/2 vs 4/5 "evidence discipline" spread is mostly a style artifact**, not a fabrication gradient. Zero banned third-person phrasings (`historical records`, `widely accepted`, …) were triggered on any flagged evidence string; the flags are all `uncited_evidence` / `no_evidence_field` (the latter only on lexington's legitimately-unknown fields — 2G correctly notes this is expected behavior, not a violation).
- The one substantive discipline failure is real: agnes's empress-of-ireland location evidence embeds "48.625, -68.4083" in prose → pv-1 `coordinates_invented` flag. Note those coordinates are the record's own `lat/lon`, so this is a rule violation (coordinates must not appear in text), correctly caught, not a hallucination.

**Metric-integrity defect found (merged file):** `benchmark_results.json`'s agnes summary reports `evidence_discipline_pass: 1` / rate 0.2 — but a recount of the 5 merged calls gives 2 (strict: key present and empty) or 3 (lenient: benchmark.py's own `not call.get("evidence_flags")` logic). The merge evidently kept the standalone 3-call file's numerator while updating the denominator to 5. Direction is conservative (undercounts agnes); ranking unaffected; but **the "1/5" in the 2G report table is not reproducible from the merged evidence file.** The two perturbation follow-up calls also lack `evidence_flags`/`coord_flags` keys entirely (copied from `benchmark_agnes_perturbation.json`, which never computed them) — so agnes's per-call discipline on perturbed records is unmeasured, further weakening the 1/5 figure.

Also verified: **no model produced unparseable JSON** — 0/22 calls have `validation.parsed == null`. The reported "JSON valid 60%" figures are pv-1 *validator* pass rates driven by behavioral flags (`perturbation_missed`, `coordinates_invented`), not JSON parse failures. The 2G report's column header says this ("pv-1 `validate_output` ok") but the "60% validity" framing invites misreading.

### 4. Hallucination rate — WARNING (one candidate incident, one systemic overconfidence defect)

- **gemma-4-31b-it / lexington**: invented `date: "1940"` at confidence 0.9, evidence = the Wikidata URL, where the catalogue record itself says `date: "Unknown"` — and its `generated_description` asserts "sank off the coast of Scotland in 1940". This is the only unanchored factual addition in the 22 calls (unverifiable against provided inputs; attribution to an unread source). It also set `casualties: "UNKNOWN"` at **confidence 1.0 with `evidence: null`** — incoherent confidence semantics.
- **Confidence 1.0 on perturbed values** (nano on both; gemma on both): a calibration defect that would silently propagate altered facts downstream if such outputs were auto-accepted.
- **No fabricated coordinates found** in any of the 22 outputs' `suggested_fields` values or evidence strings (the agnes empress case quotes the record's own coordinates). agnes's lexington description mentions "approximated to the coordinates provided (55.782655, -6.619345)" — again the record's own values, in violation of the no-coordinates rule but not fabricated.
- Knowledge-bleed beyond the record (e.g., gemini/agnes naming "Günther Prien" as U-47's commander, agnes's "1,514-1,523" range) is historically plausible but unverifiable from provided inputs — acceptable for descriptions, but it means clean-looking outputs still carry model-world content.

### 5. Factual consistency — PASS (clean records)

All models echoed catalogue ground truth on clean records (royal-oak 1939-10-14 / 835 / Scapa Flow; empress 1914-05-29 / 1012 / St. Lawrence; lexington UNKNOWN/UNKNOWN correctly held by agnes, gemini, nano). Internal-conflict detection was genuinely good across models (empress `ferry` vs "passenger liner" caught by lightning, gemini, gemma, nano, agnes-in-notes; lexington `international waters` vs "off the Scottish coast" caught by gemma). The only consistency failure is gemma's invented 1940 date (§4).

### 6. Latency — PASS (as measured; pilot data corroborates)

| Model | Benchmark p50 / p95 (ms) | Pilot avg (n) | Operational read |
|---|---|---|---|
| agnes-3.0-flash | 5,846 / 14,947 | 4.7 s (14) | **Usable interactive default**; ~5.5k tokens/call (4k cached) |
| nemotron-3.5-lightning | 77,532 / 77,532 | 68.2 s avg, max 96 s (4) | **Unusable with stock 60 s `FreeLLMClient` timeout** — 2G defect #3 confirmed by both datasets; batch lane only |
| nemotron-3-nano-omni | 17,757 / 22,428 | 16.9 s (1) | Tolerable latency, unsafe behavior (§1) |
| gemini-3.5-flash | 26,522 / 94,967 | — | One 95 s call was an attempt-2 after a 60 s timeout; 429/502 pressure observed |
| gemma-4-31b-it | 35,157 / 52,502 | — | Slowest consistent performer; mixed-upstream latency confounded |

Caveat: n = 2–5 per model, single run, under active rate limiting (429 with 60 s Retry-After). These are order-of-magnitude indicators, not SLA numbers.

### 7. Routing variance — WARNING (pin the model; `auto` is not safe)

- **Pilot (`auto`, 19 attempts):** agnes 14 (74%), lightning 4 (21%), nano 1 (5%). `auto` therefore delivered lightning-grade latency (68–96 s) on ~1 call in 5, and the nano call is exactly the behavior class (silent acceptance) you don't want sprinkled into a corpus.
- **Alias→upstream drift within a run:** gemma served via `google/gemma-4-31b-it` (1×) *and* `requesty/google/gemma-4-31b-it` (4×) in one 5-call benchmark.
- **Provider mix drifts over time:** 2F's single nano call routed `requesty/nvidia/…`; 2G's five routed `nvidia/nvidia/…`.
- agnes is the only candidate observed stable at a single upstream (`agnes/agnes-3.0-flash` 14/14 pilot + 5/5 benchmark) — but this is 19 observations of one alias, not a guarantee.

---

## MODEL RISK REGISTER (from pilot + benchmark)

| Model | Key risks |
|---|---|
| `agnes-3.0-flash` (recommended default, provisionally) | Highest token cost (~5.5k/call); pv-1 pass 3/5 — one real rule violation (coordinates in evidence prose), titanic perturbation discussed-but-not-flagged; verbose rambling evidence (empress location). No silent-acceptance behavior observed. |
| `nemotron-3.5-lightning-30b-a3b` | 68–96 s/call exceeds the stock 60 s timeout (transport `TimeoutError`s); catch rate unmeasured; only 2 observations. Batch lane only. |
| `nemotron-3-nano-omni-30b-a3b-reasoning` | **Dangerous default: silently accepts perturbed values at confidence 1.0 (0/2).** Low token cost is not worth it for an enrichment pipeline whose core value is conflict detection. |
| `gemini-3.5-flash` | 0/2 catch; 95 s tail under rate limiting; awareness-without-flagging pattern ("over 1,500 perished" in description while accepting 1501 @0.95). Good `NEEDS_REVIEW` behavior on vessel_type — a reasonable secondary, not the default. |
| `gemma-4-31b-it` | 0/2 catch; invented a date (1940) on the no-source record; confidence 1.0 on perturbed values; routing split across two upstreams makes its measured quality non-stationary. Weakest candidate. |

---

## ANSWERS TO THE SPECIFIC QUESTIONS

**Q1 — Is there enough evidence to recommend a default model?**
**WARNING: not as a validated choice.** agnes-3.0-flash is the only model with (a) any measured perturbation catch, (b) usable latency, (c) consistent routing, and (d) 19+5 calls of operational history — so it is the only defensible default *given the data*. But the deciding margin (1/2 vs 0/2 catch) has no statistical force, lightning's catch rate is unmeasured rather than zero, khukri (no-source bucket) was never benchmarked, and the merged file's evidence-discipline figure for agnes is not reproducible. Treat the recommendation as provisional pending the confirmation run below.

**Q2 — Should `auto` be used or a specific model pinned?**
**Pin `agnes-3.0-flash`.** `auto` demonstrably routes 21% of calls to a model that violates the 60 s client timeout (lightning) and 5% to one that silently accepts corrupted data at confidence 1.0 (nano) — both unacceptable variance for an enrichment pipeline. Pinning removes alias-level variance; note it does **not** remove upstream-provider variance (gemma split; nano's provider flipped between 2F and 2G), so `x-routed-via` must continue to be logged per call and monitored, and the 180 s timeout fix for any non-agnes lane must be retained.

**Q3 — Risks of each model?** See the risk register above. The headline: agnes = verbosity/tokens + prose-style discipline failures; lightning = latency/timeout; nano = silent corruption acceptance; gemini = rate-limit tails + awareness-without-flagging; gemma = fabrication on no-source records + non-stationary routing.

**Q4 — Are the 19 tests comprehensive enough?**
**FAIL.** (Precision: the pilot had 19 attempts; the benchmark had 22 calls.) The set has a real and honestly-logged design, but: 6 records total; the no-source bucket (khukri) got **0 benchmark calls** (only 1 pilot data point, via agnes); lightning was never perturbed; every other model-record cell is n=1 with zero replication; both perturbations are weak probes (titanic's 1501 is consistent with the record's own "over 1,500" description; gustloff's 1945-01-31 is within genuine historical ambiguity); and there are no adversarial source-contradiction cases, no prompt-paraphrase variance, and no long-tail slug coverage. 22 calls cannot separate 5 models on a behavior (perturbation catch) whose observed spread is 0–1 events.

---

## REQUIRED CONFIRMATION RUN (before the default is hardened)

1. Full matrix: 6 records × ≥3 models (agnes, lightning, one fast alternate) × ≥3 reps, ≥10 calls/model, khukri included — needs a higher-quota window per 2G caveat #4.
2. Add **strong** perturbations to complement the weak ones (e.g., deaths 1500→742, date +37 days) so catch rate becomes measurable independent of world knowledge.
3. Extend the perturbation follow-up script to emit `evidence_flags`/`coord_flags` (currently missing on agnes's 2 perturbed calls) and fix the merge so per-call booleans are recomputed, not partially carried over (agnes `evidence_discipline_pass` currently 1 in summary vs 2–3 on recount).
4. Make `check_perturbation_catch` return `None`/n-a for clean calls (currently `True`) so raw-evidence aggregation can't be fooled.
5. Log and alert on `x-routed-via` drift per pinned model in production; re-run the pin decision if agnes's upstream ever changes.

---

## EVIDENCE INDEX (all verified in this audit)

- `docs/wreckship-improvement/phase2g/evidence/benchmark_results.json` — 22 calls, 5 models, all with `model_routed`; merged summary defect documented in §3
- `benchmark_agnes.json` (3 clean) + `benchmark_agnes_perturbation.json` (2 perturbed; titanic missed / gustloff caught)
- `benchmark_lightning.json` (2 clean; 71.2 s / 77.5 s)
- `benchmark_nemonano.json` (5 calls; 0/2 catch @ confidence 1.0)
- `benchmark_gemma.json` (5 calls; 0/2 catch; lexington 1940 invention; 2-upstream routing split)
- `benchmark_gemini35.json` (5 calls; 0/2 catch; 94,967 ms attempt-2 tail)
- `data/enrichments/pilot/pilot_summary.json` + `pilot_results.json` + `pilot_execution.log` — routing 14/4/1, avg 4.7 s / 68.2 s (max 96 s) / 16.9 s; pilot `exit_code: 1` (2 validation-rejected)
- `scripts/llm/benchmark.py` (metric logic), `scripts/llm/prompts.py` (pv-1 prompt; URLs-only sources), `dist/data/shards/` (ground truth: titanic deaths 1500; wilhelm-gustloff date 1945-01-30; khukri `src: []`)
