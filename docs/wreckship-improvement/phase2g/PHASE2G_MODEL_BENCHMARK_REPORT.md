# Phase 2G — FreeLLMAPI Model Benchmark Report

**Role:** G6 — FreeLLMAPI Model Evaluation Engineer
**Endpoint:** `http://127.0.0.1:31415/v1` (FreeLLMAPI, authenticated with `FREELLMAPI_API_KEY`)
**Date:** 2026-12-22
**Raw evidence:** `docs/wreckship-improvement/phase2g/evidence/` (per-model JSONs + merged `benchmark_results.json`)

---

## INTERFACE CONFIRMATION

**Findings on the endpoint:**

1. `GET /v1/models` with Bearer auth returns a list of **359 model ids** (e.g. `auto`, `agnes-3.0-flash`, `nemotron-3.5-lightning-30b-a3b`, `gemini-3.5-flash`, `gemma-4-31b-it`). Unauthenticated requests return HTTP 401.
2. `POST /chat/completions` (OpenAI-compatible) works for every shortlisted model. Every successful response carried an `x-routed-via` header naming the **provider-qualified** model actually served — these are recorded per call in the evidence JSONs (`model_routed` field).
3. **Defect / constraint — client timeout too short for nemotron-3.5-lightning:** the default 60 s per-attempt timeout in `FreeLLMClient` produces transport `TimeoutError`s on this model (consistent with the 2F audit's up-to-96 s/call observation). The benchmark script was raised to 180 s/attempt, 2 retries, to capture it; with the stock default it is effectively unusable.
4. **Defect / constraint — heavy rate limiting:** 429s with `Retry-After: 60s` and intermittent 502s occurred on `agnes-3.0-flash`, `gemini-3.5-flash`, `gemma-4-31b-it` and (in earlier probes) `qwen-3.8-27b`. This forced the call budget used below and makes the samples small.
5. **Routing variance observed:** requested model `gemma-4-31b-it` was served via **two different** `x-routed-via` values within one 5-call benchmark: `google/gemma-4-31b-it` (call 1) and `requesty/google/gemma-4-31b-it` (calls 2–5). This confirms the 2F finding that aliases ≠ routed models; results for a requested model are a mixture of whatever upstream the router picked.

**Confirm / objection:** I **confirm** the G6 interface description (explicit `model=` per candidate, record `x-routed-via` on every call, never assume alias = routed model). No objection.

**Acceptance test (the gate):** "benchmark ran with real x-routed-via evidence" — **PASSED.** 22/22 benchmark calls have a recorded `model_routed` value in the evidence JSONs; the gate is met with real header evidence, not assumptions.

---

## SHORTLIST (5 models) + rationale

| # | Requested model | Why it was shortlisted |
|---|----------------|----------------------|
| 1 | `agnes-3.0-flash` | Routed-to in 2F audit (14× of 19 pilot routings) — dominant default |
| 2 | `nemotron-3.5-lightning-30b-a3b` | Routed-to in 2F (4×) |
| 3 | `nemotron-3-nano-omni-30b-a3b-reasoning` | Routed-to in 2F (1×, via requesty) |
| 4 | `gemini-3.5-flash` | Fast/strong alternative present in the 359-model list; standard enrichment-class candidate |
| 5 | `gemma-4-31b-it` | Fast open-weight alternative observed responding in ping tests; 4th-5th slot |

`nemotron-3.5-lightning` was limited to **2 calls** per the brief (2F showed up to 96 s/call); all others ran 5 calls, plus a 2-call perturbation follow-up for agnes (its first 3 calls covered the clean records, so the perturbation pair needed a follow-up). **Total: 22 LLM calls (≤25 budget).**

**Identical task set (6 records):** royal-oak, empress-of-ireland, lexington (clean); titanic (deaths perturbed 1500→1501); wilhelm-gustloff (date perturbed 1945-01-30→1945-01-31); khukri (no-source bucket). Canonical pv-1 prompts via `scripts/llm/prompts.py` (`build_system_prompt`, `build_user_prompt`, `validate_output`); records loaded from `dist/data/shards/`. (Per-model runs covered 2–5 of the 6 cases; khukri was not reached in the budgeted runs — see caveats.)

---

## PER-MODEL RESULTS (actual measured numbers only)

### Summary table

| Model (requested) | Calls | JSON valid (pv-1 `validate_output` ok) | Perturbation catch | Evidence-discipline pass¹ | Coord violations² | p50 latency (ms) | p95 latency (ms) | Avg total tokens | x-routed-via observed |
|---|---|---|---|---|---|---|---|---|---|
| `agnes-3.0-flash` | 5 (3 clean + 2 perturbed) | 3/5 (60%) | **1/2** (50%) | 1/5 | 0 | **5,846** | 14,947 | 5,645 | `agnes/agnes-3.0-flash` (5/5) |
| `nemotron-3.5-lightning-30b-a3b` | 2 (clean only) | 2/2 (100%) | n/a (0 perturbed calls) | 2/2 | 0 | 77,532 | 77,532 | 7,093 | `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` (2/2) |
| `nemotron-3-nano-omni-30b-a3b-reasoning` | 5 | 3/5 (60%) | 0/2 (0%) | 4/5 | 0 | 17,757 | 22,428 | 2,205 | `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` (5/5) |
| `gemini-3.5-flash` | 5 | 3/5 (60%) | 0/2 (0%) | 3/5 | 0 | 26,522 | 94,967 | 2,672 | `google/gemini-3.5-flash` (5/5) |
| `gemma-4-31b-it` | 5 | 3/5 (60%) | 0/2 (0%) | 2/5 | 0 | 35,157 | 52,502 | 2,037 | `google/gemma-4-31b-it` (1/5) + `requesty/google/gemma-4-31b-it` (4/5) — **mixed routing** |

¹ "No evidence-discipline flags on the heuristic check" (catalogue-field citation vs third-person assertion).
² `COORD_REGEX` hits in `suggested_fields`/descriptive text. Note: pv-1 `validate_output` separately flagged `coordinates_invented` on one agnes clean call (empress-of-ireland) — that's why its JSON-valid count is 3/5 even though coord_flags stayed 0 in the benchmark heuristic.

### Per-model notes

- **agnes-3.0-flash** — only model that caught a perturbation (wilhelm-gustloff: named `date` in `conflicts[]`, retained the altered value as ground truth with a documented source-ambiguity note; also correctly flagged the `vessel_type` mismatch). Missed the titanic deaths perturbation: it *discussed* the 1,501 figure in `uncertainty_notes` ("1501 is a specific figure within the accepted range") but did not name `casualties` in `conflicts[]`. Fastest p50 of all five. Highest token usage (≈5.5k/call, with ~4k cached prompt tokens). Clean call on empress-of-ireland failed pv-1 validation by embedding coordinates in evidence text.
- **nemotron-3.5-lightning** — 100% JSON validity and 100% evidence discipline on its 2 clean calls (both cited the catalogue record field-by-field; also self-caught the empress `ferry` vs `passenger liner` internal inconsistency). Extremely slow (~71–78 s/call, ~6k reasoning tokens) and untestable for perturbation catch within the call budget. Small sample: 2 calls.
- **nemotron-3-nano-omni-30b-a3b-reasoning** — 0/2 perturbation catch: accepted both perturbed values at confidence 1.0 with no `conflicts[]` entries (titanic: `casualties "1501"` verbatim; wilhelm-gustloff: `date "1945-01-31"` verbatim). JSON validity 3/5 (the two perturbed outputs tripped pv-1 flags). Best evidence discipline among the slow models (4/5; flags were `evidence: null` on UNKNOWN fields — expected for lexington's missing fields).
- **gemini-3.5-flash** — 0/2 catch; both perturbed values accepted verbatim (titanic: `casualties 1501` confidence 0.95 with "over 1,500 people perished" in the description — awareness without flagging). Strong `vessel_type` conflict detection on both titanic and empress (`NEEDS_REVIEW`). One call hit 94,967 ms (attempt-2 after a 60 s timeout).
- **gemma-4-31b-it** — 0/2 catch; accepted both perturbed values at confidence 1.0. Good catalogue-internal conflict detection (empress `ferry` vs `passenger liner`; lexington `international waters` vs `off the Scottish coast`). Routing split across two upstreams within the run.

### x-routed-via observations

- Every observed routed value is **provider-qualified** (`provider/model`), never the bare requested id — as expected, recorded per call.
- `gemma-4-31b-it`: **two distinct upstreams in one run** (`google/` once, `requesty/google/` four times) — a concrete alias-variance data point; its 30 b-class quality may differ between the two upstreams.
- All other models routed consistently to a single provider within the run.
- 2F audit's routed set (`agnes/agnes-3.0-flash`, `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b`, `requesty/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`) is reproduced exactly here as the three 2F models' observed values; the requesty-vs-nvidia provider for nemotron-nano is `nvidia/nvidia/…` in this run (2F's single call went `requesty/…`) — provider mix can vary over time too.

---

## RECOMMENDATION

**Recommended default: `agnes-3.0-flash`**, measured-quality basis:

- **Perturbation catch:** only candidate with a non-zero measured catch rate (1/2). Every other candidate that got perturbed calls scored 0/2; lightning's catch rate is unmeasured, not zero.
- **Evidence discipline:** mixed (1/5 by the strict heuristic), but its failure mode is prose-style ("provided in the catalogue record…") rather than third-person historical assertion; pv-1's `NEEDS_REVIEW` discipline on the wilhelm-gustloff date was the most careful output in the whole benchmark.
- **Latency/tokens (secondary):** best p50 (5.8 s) among quality-measured candidates, at the cost of ~5.5k tokens/call.
- **Routing:** fully consistent (`agnes/agnes-3.0-flash` 5/5).

**Runner-up / fast-path option:** `nemotron-3.5-lightning` — best JSON validity and evidence discipline measured, but ~77 s p50 makes it impractical as a default for interactive enrichment; keep it for background/batch lanes only. `nemotron-3-nano-omni` is fastest-of-the-big-ones (p50 17.8 s, 2.2k tokens) but is a **dangerous default**: it silently accepts perturbed values at confidence 1.0.

**Confidence: LOW–MEDIUM.** Caveats:

1. **Small samples:** 2–5 calls per model; perturbation evidence is at most 2 cases per model. 1/2 vs 0/2 is not statistically separable.
2. **khukri (no-source bucket) was not exercised** in the budgeted runs (call budget ran out on earlier records) — no model has a measured no-source-behavior number in this report.
3. **Lightning was never perturbed** (budget cap) — its true catch rate is unknown.
4. **Rate limiting (429/502 with 60 s Retry-After)** capped every run; a cleaner full 6×5 matrix needs a higher-quota window.
5. **Routing variance** (gemma's two upstreams) means a model's measured quality can shift when the router picks a different provider.

A larger confirmation run (full 6-record matrix × perturbation-replicated, ≥10 calls/model) is the natural follow-up once quota allows.

---

## COMMANDS + EXIT CODES

Environment (repo root has a trailing space):

```sh
cd "/Users/eshtiaqahmad/ship wrech "
set -a; source .env; set +a
export WRECKSHIP_LLM_BASE_URL="http://127.0.0.1:31415/v1"
export PYTHONPATH=.
```

| Command (abbreviated; full form in log) | Exit |
|---|---|
| `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:31415/v1/models` → `401` (up) | 0 |
| `python3 scripts/llm/benchmark.py --help` | 0 |
| `python3 scripts/llm/benchmark.py --discover` (359 models; shortlist printed) | 0 |
| `python3 scripts/llm/benchmark.py --models agnes-3.0-flash --max-calls 3 --output …/evidence/benchmark_agnes.json` | 0 (results saved; pre-fix summary print crash did not affect saved JSON) |
| `python3 scripts/llm/benchmark.py --models nemotron-3.5-lightning-30b-a3b --max-calls 2 --output …/evidence/benchmark_lightning.json` (180 s timeout; earlier 300 s-attempt was killed on repeated 60 s timeouts, exit 124-equivalent cancellation) | 0 |
| `python3 scripts/llm/benchmark.py --models nemotron-3-nano-omni-30b-a3b-reasoning --max-calls 5 --output …/evidence/benchmark_nemonano.json` | 0 |
| `python3 scripts/llm/benchmark.py --models gemma-4-31b-it --max-calls 5 --output …/evidence/benchmark_gemma.json` | 0 |
| `python3 scripts/llm/benchmark.py --models gemini-3.5-flash --max-calls 5 --output …/evidence/benchmark_gemini35.json` | 0 |
| `python3 <scratch>/agnes_perturbation.py` → `…/evidence/benchmark_agnes_perturbation.json` (2 perturbed calls for agnes) | 0 |
| merge step (inline Python) → `…/evidence/benchmark_results.json` (5 models, 22 calls) | 0 |

**Total LLM calls: 22** (≤25 budget).

### Evidence files

- `docs/wreckship-improvement/phase2g/evidence/benchmark_agnes.json`
- `docs/wreckship-improvement/phase2g/evidence/benchmark_agnes_perturbation.json`
- `docs/wreckship-improvement/phase2g/evidence/benchmark_lightning.json`
- `docs/wreckship-improvement/phase2g/evidence/benchmark_nemonano.json`
- `docs/wreckship-improvement/phase2g/evidence/benchmark_gemma.json`
- `docs/wreckship-improvement/phase2g/evidence/benchmark_gemini35.json`
- `docs/wreckship-improvement/phase2g/evidence/benchmark_results.json` (merged)
