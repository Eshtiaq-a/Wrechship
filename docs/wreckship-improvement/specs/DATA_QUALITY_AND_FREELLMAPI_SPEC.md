# WRECKSHIP — DATA QUALITY ARCHITECTURE & FREELLMAPI ADAPTER (Tasks 3 + 4)

**Status:** design for approval. No dataset file is ever modified; everything AI-generated lands in a separate layer.

---

# PART A — DATA QUALITY ARCHITECTURE (Task 3)

## A1. Layered model — the core invariant

```mermaid
flowchart LR
  S["Layer 0 — SOURCES<br/>Wikidata / Wikipedia / Canmore / ingest drops<br/>immutable, git history is the ledger"] --> C["Layer 1 — CATALOGUE<br/>data/incidents.js — 20,930 records<br/>factual fields only, AI NEVER writes here"]
  C --> Q["Layer 2 — QUALITY SIDE-CAR<br/>data/quality/records.json + index<br/>machine-measured, never AI-authored"]
  C --> E["Layer 3 — EDITORIAL (AI)<br/>data/enrichments/&lt;slug&gt;.json<br/>suggestions only, always reviewable"]
  E --> R["Review & merge gate<br/>pilot → top-5,000 → rest"]
  R --> P["Layer 4 — PUBLISHED VIEW<br/>renderer merges catalogue + approved enrichments"]
```

**Invariants (enforced by tests, not convention):**
1. `data/incidents.js` is written only by the existing ingest pipeline + human-approved PRs. The enrichment system has **no write path** to it — enforced by code review + a CI assertion that enrichment scripts reference `data/enrichments/` only.
2. Published pages can *display* approved editorial text, but factual fields (lat, lon, date, deaths, vessel type, sources) always come from Layer 1. If an enrichment and the catalogue disagree on a fact, the catalogue wins and the disagreement is surfaced in review.
3. Every editorial record is traceable: `model`, `provider`, `prompt_version`, `generated_at`, `sources_seen`.

## A2. Record identity

| Field | Definition |
|---|---|
| `id` | `wsk-<slug>` where slug is the shards-index canonical slug (stable; aliases resolve to it, never become it) |
| `provenance` | `{ source_url, source_type: wikidata\|wikipedia\|canmore\|ingest_drop, wikidata_qid (extractable from src URLs), ingested_at: git commit date, ingest_workflow: auto-ingest \| wikidata \| manual }` |
| `content_hash` | SHA-256 of the record's factual fields — change detection for re-scoring |

The 6,874 Canmore records already carry a natural key in their name (`Canmore <ID>`); the quality pass extracts `canmore_id` into provenance and links the Canmore URL (`https://canmore.org.uk/site/<ID>`) as a *suggested* source for the enrichment phase to fetch (fetching is a later, user-approved step).

## A3. Quality fields (Layer 2 — machine-measured only)

```json
{
  "id": "wsk-nanao-one",
  "coordinate_precision": { "value": "approx|exact|unknown", "decimal_places": 4, "score": 0..1 },
  "date_precision": { "value": "day|month|year|decade|unknown", "raw_format": "ISO|textual|none", "score": 0..1 },
  "classification_confidence": { "value": "explicit|inferred|unknown", "basis": "cls field vs name/vessel keywords", "score": 0..1 },
  "duplicate_status": { "checked": true, "method": "name-fold+coords<5km+date-window", "is_primary": true, "linked_duplicates": [] },
  "description_quality": { "length": 32, "is_generic": true, "generic_pattern": "shipwreck off the Scottish coast", "score": 0..1 },
  "source_quality": { "url_count": 1, "primary_domain": "wikidata.org", "has_human_readable_source": false, "score": 0..1 },
  "verification_status": "unverified | machine_consistent | human_verified",
  "overall": { "score": 0..1, "tier": "A|B|C|D", "computed_at": "...", "scoring_version": "1.0" }
}
```

**Duplicate status note:** the definitive dedup already happened in git (4 removed, verified in Phase 2B forensics). Layer 2 *re-checks* with name-fold + 5 km + date-window similarity across all 20,930 and records findings; it never deletes anything — suspected dupes become review flags.

### The score must not reward invention or false precision (explicit anti-rewards)

| Anti-pattern | Rule |
|---|---|
| AI fills in a date where source has none | **No points.** `date_precision.score` is computed from Layer 1 + cited source only. Enrichment *suggests*; a suggestion never changes the score until a human accepts it with a source citation. |
| Coordinates "improved" to 4 decimals from a vague source | **Negative signal.** `coordinate_precision.score` combines decimal places with source corroboration; precision without corroboration scores *lower* than honest `approx`. |
| Longer description per se | Capped: length contributes only up to ~200 chars of substantive signal; `is_generic` pattern detection (the 28-char "shipwreck off the Scottish coast" template shared by 6,874 records) is what earns the description score. |
| More fields filled | Only fields that exist in a cited source count. Unknown stays `"Unknown"` — and *that is correct behavior*, rewarded as honesty, never penalized. |

Tier bands (rollout uses these): **A** ≥0.8 (well-documented, exact-ish, sourced) — currently the ~200 numeric-death records + curated set; **B** 0.5–0.8; **C** 0.2–0.5 (thin but structured, most Wikidata records); **D** <0.2 (generic Canmore stubs — the enrichment target class).

## A4. Factual vs editorial separation in the published record

```json
{
  "factual": { "name": "RMS Titanic", "date": "1912-04-15", "lat": 41.7325, "lon": -49.9469, "deaths": 1500, "sources": ["…"] },
  "editorial": {
    "generated_description": "…suggestion…",
    "status": "suggested | approved | rejected",
    "model": "via freellmapi: <routed model from x-routed-via>",
    "provider": "freellmapi",
    "prompt_version": "pv-1",
    "generated_at": "2026-12-19T…",
    "sources_seen": ["…"],
    "fact_check": { "verdict": "consistent | conflicting | insufficient", "checks": ["date", "location", "casualties", "vessel_type"] },
    "unknown_fields_preserved": ["deaths"]
  }
}
```

Renderer rule: render `editorial` only when `status == approved` AND `fact_check.verdict == consistent`; label it visibly as AI-assisted narrative in the page; factual block never altered.

## A5. Implementation sketch (P2, after pilot)

- `scripts/quality_score.py` — pure-Python, stdlib-only, reads catalogue → writes `data/quality/`. Deterministic, re-runnable, unit-tested in `tests/pipeline_tests.py` style.
- CI check: if `data/enrichments/` diff contains keys matching factual field names (`lat`, `lon`, `date`, `deaths`), fail the PR with "editorial layer must not contain factual fields".

---

# PART B — FREELLMAPI PROVIDER ADAPTER (Task 4)

## B1. Positioning

No compatible provider implementation exists in the repo today (verified: zero AI code, zero LLM env references) — so we build the adapter fresh, but it is **one file**, OpenAI-compatible, stdlib-only, server-side only.

## B2. Contract

```python
# scripts/llm/freellmapi.py  (new; Python 3 stdlib only — urllib, json, time, logging)
class FreeLLMClient:
    def __init__(self, base_url, api_key, model="auto", timeout=60, max_retries=4):
        ...  # base_url like https://<host>/v1 ; key from env ONLY
    def chat(self, messages, *, json_mode=False, temperature=0.2, max_tokens=None) -> LLMResult
    def models(self) -> list   # GET /v1/models — health/verify
```

`LLMResult = { content, model_routed (from x-routed-via), usage: {prompt_tokens, completion_tokens, total_tokens}, latency_ms, attempt }`

| Requirement | Design |
|---|---|
| Configurable model | `WRECKSHIP_LLM_MODEL` env; default `"auto"`; modifiers `auto:fast`/`auto:balanced`/`auto:smart`/`auto:reliable` or explicit IDs pass through verbatim |
| Configurable base URL | `WRECKSHIP_LLM_BASE_URL` env (required; **you supply the host**) — default `http://localhost:3001/v1` kept for local dev |
| Secure key handling | Read from `FREELLMAPI_API_KEY` (or the exact GitHub secret name you confirm, mapped to this env in the workflow). Key never logged, never echoed in errors, never sent anywhere but the `Authorization` header, never written to checkpoints |
| Retry w/ backoff | 4 attempts, `min(2**attempt, 30) + jitter` seconds; retry on `URLError`, timeout, HTTP 500/502/503/504, 429 (respect `Retry-After` if present) |
| Rate-limit handling | On 429: sleep `Retry-After` (else backoff), then retry; optional `WRECKSHIP_LLM_RPS` client-side throttle (default 0.5 rps = 1 req/2 s) for batch politeness |
| Timeout | `urllib` socket timeout 60 s per attempt (configurable) |
| Structured JSON output | `json_mode` appends `response_format: {"type": "json_object"}` if the instance supports it; otherwise prompt-level JSON contract + strict `json.loads` with one re-ask on parse failure; adapter returns a typed `EnrichmentSuggestion` dataclass |
| Token tracking | Usage from response `usage` if present, else chars/4 estimate flagged `estimated: true`; appended per-call to the batch log |
| Redacted error logging | Log: status code, attempt, latency, endpoint path, request-id headers — NEVER headers with auth, never request body; log message says `key=***` if key ever appears in an exception string (scrubbed) |

## B3. Secrets wiring (exactly one path)

```
GitHub Secrets:  <your secret name>  ──(workflow env)──►  FREELLMAPI_API_KEY ──► adapter
Cloudflare Pages (future live features): same value via `wrangler pages secret put`
```

- Enrichment runs as **local/Actions batch scripts only** — the key never reaches Cloudflare Functions or the browser in this phase. Requirement 8 of your non-negotiables is preserved by construction (no new function endpoints take user input).
- `.env.example` gets `WRECKSHIP_LLM_BASE_URL=`, `WRECKSHIP_LLM_MODEL=auto`, `FREELLMAPI_API_KEY=` (names only, no values).

## B4. Verification-first usage

1. `client.models()` → confirms base URL + auth + reachable model catalog (this is the pilot's step 1, safe, no enrichment).
2. One smoke `chat` with prompt "Reply with the single word OK" → validates `x-routed-via`, usage fields, latency.
3. Only then run the 20-record pilot (see `PILOT_DESIGN_20_RECORDS.md`).
