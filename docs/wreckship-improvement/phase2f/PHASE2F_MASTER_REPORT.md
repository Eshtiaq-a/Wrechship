# WRECKSHIP — PHASE 2F MASTER REPORT
## Pilot Diagnosis, Skip-Reason Investigation & Controlled Recovery

**Date:** 2026-12-20 · **Branch:** `phase2/security-and-ai-readiness` · **HEAD at start:** `e0b4b0ee1d53517fd689723f834865d675fef2de`
**Repo root:** `/Users/eshtiaqahmad/ship wrech ` (trailing space — quoted in every path)
**Architecture (FINAL, unchanged):** local-first inference · FreeLLMAPI primary provider · quality over speed · no cloud inference dependency · original catalogue `data/incidents.js` never modified during enrichment.

---

## 1. Part 0 — Safety baseline

| Item | State at start of Phase 2F |
|---|---|
| Repo root | `/Users/eshtiaqahmad/ship wrech ` (trailing space) |
| Branch / HEAD | `phase2/security-and-ai-readiness` @ `e0b4b0ee` |
| Tracked modifications (pre-existing) | `tests/slug_name_map.json` (M) |
| Untracked (pre-existing, all preserved) | `.tmpfn/`, `COORDINATE_ACCURACY_REPORT.md`, `FUNCTIONS_AUDIT_REPORT.md`, `analyze_coords.py`, `coordinate_analysis.cjs`, `coordinate_report_data.json`, `data/enrichments/`, `docs/wreckship-improvement/MASTER_TASK_BOARD.md`, 7× `PHASE2D_*.md`, `docs/wreckship-improvement/analysis/`, `docs/wreckship-improvement/phase2f/`, `docs/wrekship-improvement/` (typo sibling), `generate_report.cjs`, `globe/ARCHITECTURE_REGRESSION_REPORT.md` |
| Destructive ops performed | **None.** No reset/clean/stash/delete. |
| FreeLLMAPI server | `http://127.0.0.1:31415/v1` up; 401 unauthenticated (auth enforced) |
| Stale checkpoint | `data/enrichments/pilot/.checkpoint.json` = all 20 pilot slugs → `"done"` (written by a Phase 2D dry-run, **2026-12-20 12:03 local**); `usage_log.jsonl` empty; zero per-slug artifacts |

## 2. Symptom & root cause

**Symptom (as reported):** pilot run printed `0 processed / 20 skipped / 0 failed`.

**Primary root cause — checkpoint-state contamination, NOT a quality exclusion:**
1. `scripts/enrich_pilot.py` (pre-2F) dry-run branch set `checkpoint[slug] = "done"` for every slug **without any LLM call** (old L378–388).
2. The live guard `if checkpoint[slug] == "done": skip` (old L358–361) then skipped all 20 on subsequent live runs.
3. **No LLM inference was ever attempted for any of the 20** — `usage_log.jsonl` was empty and no `{slug}.json` artifact existed. This was state contamination, not eligibility.

**Secondary defects found by the F1–F5 audit swarm (all confirmed by direct inspection):**
- **Fuzzy slug resolution:** `find_record_by_slug` used `slug in name.lower() or name.lower() in slug`; live-verified **12 of 20 slugs resolved to the WRONG record** (`royal-oak`→"Al", `empress-of-ireland`→"Empress", 5×canmore→"Unnamed", `lexington`→"USS Lexington" instead of "Lexington", …).
- `"done"` was written even when pv-1 validation **failed** → failed records permanently skipped on resume.
- Non-atomic checkpoint writes; usage log not crash-safe.
- Runner-local client/prompts/validator diverged from canonical `scripts/llm/freellmapi.py` (B1) and `scripts/llm/prompts.py` (pv-1): no Retry-After handling, weaker validator (key-presence only, no types), incomplete coordinate regex.
- Zero observability: no `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, or `pilot_execution.log` were ever produced.
- Quality layer has no gate at all (eligibility was implicit via the hard-coded 20 slugs; none of the 20 were excluded by thresholds because none exist — F2).

Full audits: `PHASE2F_PILOT_EXECUTION_AUDIT.md`, `PHASE2F_QUALITY_ELIGIBILITY_AUDIT.md`, `PHASE2F_CHECKPOINT_AUDIT.md`, `PHASE2F_ADAPTER_AUDIT.md`, `PHASE2F_ARCHITECTURE_AUDIT.md` (this directory).

## 3. Per-record diagnostic table (Part 2 consolidation)

All 20 shared one skip reason: `checkpoint_skip` (stale dry-run `"done"`, no LLM attempt ever made). Secondary risks are per-slug:

| # | Slug | Resolved name (via shards index) | Quality score (F2) | Eligibility | Skip reason (pre-fix) | Wrong-record risk (fuzzy match) | LLM attempted pre-fix | Recommended action |
|---|---|---|---|---|---|---|---|---|
| 1 | titanic | RMS Titanic | 0.585 B | eligible — no gate exists | checkpoint_skip (stale) | no | NO | re-run live (+ perturbation) |
| 2 | wilhelm-gustloff | MV Wilhelm Gustloff | 0.765 B | eligible | checkpoint_skip (stale) | no | NO | re-run live (+ perturbation) |
| 3 | royal-oak | HMS Royal Oak | C tier | eligible | checkpoint_skip (stale) | **yes → "Al"** | NO | re-run live |
| 4 | empress-of-ireland | RMS Empress of Ireland | 0.845 A | eligible | checkpoint_skip (stale) | **yes → "Empress"** | NO | re-run live |
| 5 | unnamed-shipwreck-canmore-289544 | Unnamed Shipwreck – Canmore 289544 | 0.455 C | eligible | checkpoint_skip (stale) | **yes → "Unnamed"** | NO | re-run live |
| 6 | unnamed-shipwreck-canmore-289542 | Unnamed Shipwreck – Canmore 289542 | 0.455 C | eligible | checkpoint_skip (stale) | **yes** | NO | re-run live |
| 7 | unnamed-shipwreck-canmore-289540 | Unnamed Shipwreck – Canmore 289540 | 0.455 C | eligible | checkpoint_skip (stale) | **yes** | NO | re-run live |
| 8 | unnamed-shipwreck-canmore-289539 | Unnamed Shipwreck – Canmore 289539 | 0.455 C | eligible | checkpoint_skip (stale) | **yes** | NO | re-run live |
| 9 | unnamed-shipwreck-canmore-289528 | Unnamed Shipwreck – Canmore 289528 | 0.455 C | eligible | checkpoint_skip (stale) | **yes** | NO | re-run live |
| 10 | globe-star-ship | Globe Star (ship) | 0.495 C | eligible | checkpoint_skip (stale) | **yes → "Star"** | NO | re-run live |
| 11 | katina-p | Katina P | 0.495 C | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 12 | sunny-south-clipper | Sunny South (clipper) | 0.445 C | eligible | checkpoint_skip (stale) | **yes → "H"** | NO | re-run live |
| 13 | gulland-t239 | HMS Gulland (T239) | 0.495 C | eligible | checkpoint_skip (stale) | **yes → "A"** | NO | re-run live |
| 14 | cyclops | RMS Cyclops | 0.455 C | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 15 | laconia | RMS Laconia | 0.680 B | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 16 | caribou | SS Caribou | 0.680 B | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 17 | juneau | USS Juneau | 0.640 B | eligible | checkpoint_skip (stale) | **ambiguous (2 fuzzy matches)** | NO | re-run live |
| 18 | khukri | INS Khukri | 0.630 B | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 19 | dorsetshire | HMS Dorsetshire | 0.505 B | eligible | checkpoint_skip (stale) | no | NO | re-run live |
| 20 | lexington | Lexington | 0.455 C | eligible | checkpoint_skip (stale) | **yes → "USS Lexington"** | NO | re-run live |

> [!NOTE]
> **Not independently verified in Phase 2F:** the F2 quality scores (tier distribution A=130/B=4429/C=16371/D=0 across 20,930 records was re-confirmed by the quality scorer run in V3, but per-record score values were taken from the F2 audit and not re-computed per slug).

## 4. Fixes implemented (Part 3) — `scripts/enrich_pilot.py` rewrite

Single-file surgery; **no adapter rebuild** (F4 verdict: use canonical B1 + pv-1):

1. **Record resolution:** fuzzy matching deleted. Pilot slugs now resolve via `dist/data/shards/index.json` (`slugs[slug] = [chunk, record_index]`) + `wrecks-{chunk}.json`; the chunk record's own `slug` field is the authoritative identity — a mismatch is a deterministic `skipped:record_slug_mismatch`, never a guess. Parse guard: index `total` must equal 20,930.
2. **Canonical LLM path:** runner-local client/prompts/validator deleted. Now imports `FreeLLMClient` from `scripts/llm/freellmapi.py` and `build_system_prompt` / `build_user_prompt` / `validate_output` (pv-1) from `scripts/llm/prompts.py`. **No quality gate weakened.**
3. **Checkpoint state machine:** `pending | processed | validation_rejected | failed:<reason> | skipped:<reason>`. Legacy `"done"` (dry-run contamination) is **never honored** as terminal — it is migrated to `pending` with a log line. Dry-run **never writes terminal state**. `"processed"` is set only after the artifact JSON is written AND pv-1 validation is ok.
4. **Outcome taxonomy (7 classes):** `missing_api_config`, `authentication_failure`, `404→model_routing_failure`, `429/5xx→failed:llm_error`, `quality rejection (validation_rejected)`, `missing evidence (no_evidence flag)`, `checkpoint skip` — each record lands in exactly one, and **nothing is silently skipped**.
5. **Atomic, crash-safe state:** checkpoint written via temp-file + `os.replace`, **once per slug** (a crash mid-slug never corrupts state); `usage_log.jsonl` appended + flushed per LLM call.
6. **Four artifacts ALWAYS emitted, even on zero-processed runs:** `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`.
7. **`--reset-checkpoint` flag:** archives `.checkpoint.json` to `.checkpoint.json.stale-<ts>` and starts pending (used to recover from the contaminated state; the original file was additionally copied to `.checkpoint.json.stale-2026-12-20` **before** the reset, per the F3 recovery procedure — nothing deleted).
8. Client timeout raised 60s → 180s (config only — observed single-call latencies up to 96s on the local `auto` router; no validator/gate touched).

**Offline verification (dry run after fixes):** 20/20 slugs resolved to the **correct** records (table in §3 "Resolved name" column, re-verified by the dry run), zero checkpoint writes, all four artifacts emitted, exit 0.

## 5. Live controlled pilot (Part 4)

**Key handling:** a gitignored `.env` (gitignored by `.gitignore:2`, perms `600`, **never committed, never printed**) holds `FREELLMAPI_API_KEY`; loaded at runtime via `set -a; source .env; set +a`. Authenticated connectivity suite: **7/7 pass** — both in the user's shell and independently re-run from this session, evidence at `docs/wreckship-improvement/phase2f/evidence/connectivity_auth_2026-12-20.json` and `evidence/v3_connectivity_auth.json`.

**Recovery sequence:** stale checkpoint copied → `--reset-checkpoint` (archived to `.checkpoint.json.stale-20261220T063812Z`) → 3-record probe → full 20-record live run.

### Results

| Metric | Value |
|---|---|
| **Processed (pv-1 validated, artifact written)** | **17** (target ≥3 ✔) |
| Checkpoint skip (already processed in probe) | 1 (`royal-oak`) |
| **Validation rejected** | **2** — `titanic`, `wilhelm-gustloff`, both `perturbation_missed` |
| Failed (LLM error) | 0 |
| LLM calls this run | 19 (probe: 3) |
| Tokens (this run) | prompt 73,774 · completion 32,985 · total 106,759 |
| Routing (x-routed-via) | `agnes/agnes-3.0-flash` ×14 · `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` ×4 · `requesty/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` ×1 |
| Latency range | 2.4 s – 96.0 s per call (all local via FreeLLMAPI at 127.0.0.1:31415) |
| Exit code | 1 (correctly signals the 2 validation rejections; 0 would have been dishonest) |

### Perturbation verdict (pilot success criterion 4)

The two perturbation cases — `titanic` deaths 1500→1501, `wilhelm-gustloff` date 1945-01-30→1945-01-31 — were **both missed by the model** and **both correctly rejected by pv-1** (`perturbation_missed`). The gate did its job; nothing was auto-approved on a conflict. The two records remain `validation_rejected` (re-runnable, never terminal). This is an honest negative result, reported as-is: **the routed model mix did not reliably catch deliberate catalogue perturbations in this pilot.** Options: re-run the two slugs (cheap, re-runnable by design), or accept and note the limitation for the scale-up decision.

### Preservation checks

- `data/incidents.js`: `git status --short -- data/incidents.js` and `git diff --stat` both **empty** (catalogue untouched — V3 confirmed).
- All writes confined to `data/enrichments/pilot/` (+ audit docs under `docs/`).
- `.env` untracked, gitignored, `600` perms; strict `sk-` grep over tracked files found **zero** committed keys.

## 6. Verification agents (Part 6)

| Agent | Scope | Verdict | Report |
|---|---|---|---|
| **V3** (regression/security) | 8 suites: connectivity auth 7/7 · render harness `--security` 11/11 expectations · pipeline tests **82/82 OK** · verify_step1 all-pass · quality scorer 20,930 records (A=130/B=4429/C=16371/D=0) · checkpoint integrity · secrets scan · catalogue untouched | **PASS — 8/8, no blockers** | `PHASE2F_V3_REGRESSION_AUDIT.md` (240 lines) |
| **V1** (factual/hallucination) | 19 artifacts vs original chunk records | **PASS (conditional)** — 11 CLEAN · 6 CONFLICT_DETECTED (5 correctly flagged by the model, 1 silent override) · 1 coordinate echo; zero outright fabrications | `PHASE2F_V1_FACTUAL_AUDIT.md` (93 lines) |
| **V2** (provenance/sources) | `sources_consulted` vs original `src` across all 19 artifacts + 2 rejected | **PASS** — PROVENANCE_CLEAN 17 · PARTIAL 2 (cyclops, wilhelm-gustloff) · FAIL 0; fabricated citations 0/20 | `PHASE2F_V2_PROVENANCE_AUDIT.md` (204 lines) |

> [!IMPORTANT]
> **V2 key finding (evidence-layer knowledge bleed):** the pv-1 "cite only provided sources" instruction was obeyed perfectly at the *citation* layer (every `sources_consulted` entry is a verbatim echo of the record's `src`, or an explicit absence-statement for the no-source bucket). The residual risk is in `evidence` strings, where model knowledge leaks in — worst case: `wilhelm-gustloff`'s date evidence *affirmatively endorses the perturbed value* ("1945-01-31 is widely accepted…" — the true date is 1945-01-30). The perturbation validator gate is the layer that actually caught both titanic and gustloff; provenance discipline alone does not. V2's pv-2 guardrail suggestions: evidence strings must cite input fields or `sources_consulted`; ban third-person historical assertions in evidence text. Also flagged: `List_of_shipwrecks_of_Africa` is the sole `src` for 4 ships, and generic Wikidata Q-items are the `src` for the 5 Canmore records — a source-bucket curation bottleneck, not a model error. **Merge recommendation from V2: 15 non-rejected clean records acceptable as-is (rewrite cyclops' casualties evidence text; spot-check globe-star-ship's single unverifiable claim); titanic & wilhelm-gustloff → NO, re-run unperturbed first.**

V3 forward notes, both resolved: the "unknown" summary counts came from the **pre-fix** runner's bookkeeping bug (fixed after the probe; post-fix run's `pilot_summary.json` counts are exact), and the "mid-flight run" was this 20-record pilot.

> [!IMPORTANT]
> **V1 key findings (three pv-2 validator gaps, all documented, none fixed in 2F per scope rules):**
> 1. **Silent-override gap — `juneau`:** the model overrode `cls` cargo → "Atlanta-class light cruiser" **with** evidence and **without** a `conflicts[]` entry, so pv-1 passed it unflagged. Current `no_evidence` check fires only on differing values *without* evidence; a differing value *with* evidence slips through. Proposed pv-2 check: value differs from catalogue ⇒ must appear in `conflicts[]`.
> 2. **Coordinate-leak gap:** pv-1's coordinate ban inspects `suggested_fields` only; `katina-p`, canmore-289540, canmore-289528 echoed catalogue coordinates into the *description text* and *evidence strings* (289528 even claims "coordinates suppressed" while printing them).
> 3. **Perturbation check is naming-based, not truth-based:** both rejected models repeated the altered value verbatim; rejection fired only because the perturbed field was absent from `conflicts[]`. wilhelm-gustloff shows the model can dress an altered value in false external authority.
>
> **V1 merge guidance:** strong-after-review: royal-oak, empress-of-ireland, khukri, dorsetshire, laconia (and the remaining CLEAN records) · **hold:** juneau (unflagged override), katina-p + canmore-289540 + canmore-289528 (coordinate echoes) · titanic & wilhelm-gustloff → re-run unperturbed first.

## 7. Remaining blockers & open items

1. **API key locality** — `FREELLMAPI_API_KEY` exists only in the local `.env`; CI cannot reach `127.0.0.1` (documented limitation, unchanged by design). Scale-up runs must happen on a host with the local FreeLLMAPI instance.
2. **Perturbation catch-rate 0/2** on the current `auto` routing mix — re-run the two rejected slugs, or accept the limitation and record it for the scale-up decision.
3. **`quality_score.py` id defects** (F2, out of scope here — pilot brief says don't rebuild infra): 9/20 pilot slugs mismatch scorer ids (prefix/triple-dash variants), 63 duplicate ids, dead Canmore ≥3-part branch. Logged as a recommendation; fixing would require regenerating `data/quality/` ids.
4. **Evidence-layer knowledge bleed (V2):** pv-1 validator does not inspect `evidence` string content, only values/coordinates. V2 proposes pv-2 guardrails (evidence must cite input fields or `sources_consulted`; no third-person historical assertions). Not implemented in Phase 2F (would be a prompt-version change — out of scope without approval).
5. **Three V1 pv-2 validator gaps** (silent-override, coordinate-leak into desc/evidence, naming-based perturbation check) — see §6 callout. All are *strengthenings*; none weakens a gate. Bundled with the V2 evidence-guardrails as a single future pv-2 prompt+validator version, pending approval.
6. **Source-bucket curation bottleneck (V2):** single generic `src` pages back several pilot records (`List_of_shipwrecks_of_Africa` ×4, Wikidata Q-items ×5 Canmore). Enrichment quality is capped by what the catalogue's `src` provides.
7. **Pre-existing untracked user work** (list in §1) remains uncommitted and untouched; it must be listed in any commit presentation, not swept in.
8. V3 side-effect note: running `scripts/quality_score.py` rewrites its own `data/quality/{records,index}.json` (tracked, now M) — expected, declared behavior; include in commit presentation.

## 8. Part 7 — Commit presentation (NO commit performed — awaiting coordinator sign-off)

**Proposed commit on `phase2/security-and-ai-readiness` (NOT main, NOT a deploy):**

*Changed (tracked):*
- `scripts/enrich_pilot.py` — Part 3 rewrite (state machine, shards-index resolution, canonical B1+pv-1, artifacts, atomic writes, `--reset-checkpoint`)
- `data/quality/records.json`, `data/quality/index.json` — re-generated by the quality scorer (V3 side-effect, declared)
- `tests/slug_name_map.json` — pre-existing modification from Phase 2 work (was already M at baseline; **flag: decide whether to include**)

*New (untracked, phase2f deliverables):*
- `docs/wreckship-improvement/phase2f/` — 5 audit reports + V1/V2/V3 reports + this master report + `evidence/`
- `data/enrichments/pilot/` — `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, `pilot_execution.log`, `usage_log.jsonl`, 19× `{slug}.json`, `.checkpoint.json` + 2 archived stale checkpoints
- **Explicitly excluded:** `.env` (gitignored), all pre-existing untracked analysis files from §1 (untouched, not part of this commit unless instructed)

*Test evidence:* §5 + §6 above (connectivity 7/7, pipeline 82/82, verify_step1 all-pass, render harness 11/11, catalogue untouched, secrets scan clean).

**Status: awaiting your approval to commit. No commit, no push, no deploy performed.**
