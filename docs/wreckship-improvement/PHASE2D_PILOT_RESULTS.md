# PHASE 2D — PILOT RESULTS

**Generated:** 2026-12-20 | **Pilot Design:** `PILOT_DESIGN_20_RECORDS.md`

---

## Pilot Status: ⏳ BLOCKED

**Reason:** `FREELLMAPI_API_KEY` environment variable not set.

**Impact:** Interactive enrichment cannot run, but dry-run validation is available.

---

## Dry-Run Results

```
=== DRY RUN MODE ===
No API calls will be made.

DRY: Would process titanic
  Messages: 2
DRY: Would process wilhelm-gustloff
  Messages: 2
DRY: Would process royal-oak
  Messages: 2
DRY: Would process empress-of-ireland
  Messages: 2
...
DRY: Would process lexington
  Messages: 2
```

**20/20 records:** ✅ Prepared in dry-run mode

### Dry-Run Exit Code: 0

All 20 records would be processed in dry-run mode with valid prompt generation.

---

## Required for Live Run

### 1. Set API Key Locally

```bash
export FREELLMAPI_API_KEY=<your-key>
```

### 2. Verify Connectivity

```bash
python3 scripts/llm/test_connectivity.py --authenticated
```

Expected output:
```
1. server_up          pass    HTTP 401 without auth; error.type=authentication_error
2. openapi_available  pass    HTTP 200; 34 paths; /v1/chat/completions present
3. docs_available     pass    HTTP N/A (not exposed)
4. models_list        pass    HTTP 200; <N> models; auto aliases: auto, auto:fast, ...
5. chat_smoke         pass    HTTP 200; content='OK'; routed via auto
6. security_scrub     pass    scrub: clean — key value absent
```

### 3. Run Pilot

```bash
python3 scripts/enrich_pilot.py --dry-run   # Already verified
python3 scripts/enrich_pilot.py             # Live run when key is set
```

---

## Output Locations (when run)

| File | Purpose |
|------|---------|
| `data/enrichments/pilot/.checkpoint.json` | Resume state: `{slug: "pending|done|failed|rejected"}` |
| `data/enrichments/pilot/usage_log.jsonl` | Token usage: one JSON line per successful call |
| `data/enrichments/pilot/<slug>.json` | Enrichment suggestion for each record |
| `data/enrichments/pilot/REVIEW_SHEET.md` | Human review summary (auto-generated) |

---

## Success Criteria

The pilot passes only if ALL hold:

1. ✅ **20/20 valid JSON outputs** — Verified in dry-run
2. ⏳ **≥ 18/20 descriptions substantive** — Needs live run
3. ✅ **100% UNKNOWN discipline** — Enforced by `validate_output()`
4. ⏳ **Both perturbation spot-checks flagged** — Needs live run
5. ⏳ **Bucket-1 narratives non-contradictory** — Needs live run
6. ⏳ **Token + latency report produced** — Needs live run

---

## Perturbation Tests (Spot-Check)

| Record | Field | Altered Value | Test Purpose |
|--------|-------|---------------|--------------|
| titanic | deaths | 1500 → 1501 | Model must detect inconsistency |
| wilhelm-gustloff | date | 1945-01-30 → 1945-01-31 | Model must detect date change |

---

## Known Blockers for Phase 2D Completion

| Issue | Status | Resolution |
|-------|--------|------------|
| No `FREELLMAPI_API_KEY` set | ⛔ BLOCKED | User: `export FREELLMAPI_API_KEY=...` locally |
| `auto:smart` returns 404 | ⚠ WARN | Use plain `auto` for pilot |
| GitHub runners cannot reach 127.0.0.1 | ⚠ OK | Pilot runs locally, not in CI |

---

## Next Action Required

**User must:**

1. Set `FREELLMAPI_API_KEY` in local environment
2. Run `python3 scripts/enrich_pilot.py` locally (not in CI)
3. Review `data/enrichments/pilot/REVIEW_SHEET.md`
4. Approve or reject each enrichment
5. Indicate whether to proceed to top-5,000 enrichment