# Phase 2F Checkpoint Audit Report

## Executive Summary

The checkpoint file `data/enrichments/pilot/.checkpoint.json` contains `"done"` for all 20 pilot slugs, but the usage log `data/enrichments/pilot/usage_log.jsonl` is **empty** (0 lines) and no per-slug `.json` enrichment outputs exist. The root cause is that the dry-run mode in `scripts/enrich_pilot.py` sets `checkpoint[slug] = "done"` without making any LLM API calls, and the subsequent live run skips all 20 slugs because they are already marked `"done"` in the checkpoint. This creates a stale checkpoint that blocks any real processing.

## Evidence

### 1. Checkpoint file contents (stale — all 20 marked `"done"`)

```json
{
  "titanic": "done",
  "wilhelm-gustloff": "done",
  "royal-oak": "done",
  "empress-of-ireland": "done",
  "unnamed-shipwreck-canmore-289544": "done",
  "unnamed-shipwreck-canmore-289542": "done",
  "unnamed-shipwreck-canmore-289540": "done",
  "unnamed-shipwreck-canmore-289539": "done",
  "unnamed-shipwreck-canmore-289528": "done",
  "globe-star-ship": "done",
  "katina-p": "done",
  "sunny-south-clipper": "done",
  "gulland-t239": "done",
  "cyclops": "done",
  "laconia": "done",
  "caribou": "done",
  "juneau": "done",
  "khukri": "done",
  "dorsetshire": "done",
  "lexington": "done"
}
```

### 2. Usage log — EMPTY

```
0 lines (0 bytes)
```

### 3. No per-slug enrichment outputs

The directory `data/enrichments/pilot/` contains only the two files above; no `{slug}.json` files exist.

### 4. Code: dry-run sets `checkpoint[slug] = "done"` without API calls

**File:** `scripts/enrich_pilot.py`, **line 378–388**

```python
if dry_run:
    print(f"DRY: Would process {slug}")
    # Print prompt
    from llm.prompts import build_system_prompt, build_user_prompt
    messages = [{"role": "system", "content": build_system_prompt()}]
    user_prompt, meta = build_user_prompt(rec, perturbation=perturbation)
    messages.append({"role": "user", "content": user_prompt})
    print(f"  Messages: {len(messages)}")
    checkpoint[slug] = "done"       # ← BUG: marks done without any inference
    records_processed += 1
    continue
```

**Line 386** is the exact write-cause: `checkpoint[slug] = "done"` inside the dry-run branch. This executes even when zero LLM calls happen.

### 5. Code: checkpoint write is non-atomic

**File:** `scripts/enrich_pilot.py`, **line 460**

```python
with open(CHECKPOINT_FILE, "w") as f:
    json.dump(checkpoint, f, indent=2)
```

There is **no** `tempfile + os.rename` pattern. A crash during `open(CHECKPOINT_FILE, "w")` can leave the file half-written (partial JSON), corrupting the state.

### 6. Live-run skip logic (why re-runs never resume)

**File:** `scripts/enrich_pilot.py`, **lines 358–361**

```python
# Check checkpoint
if slug in checkpoint and checkpoint[slug] == "done":
    records_skipped += 1
    continue
```

Once a slug is `"done"` in the checkpoint, the live run skips it entirely. Since the dry-run set all 20 to `"done"`, a live run will skip all 20 with output: `0 processed, 20 skipped, 0 failed`.

## State Machine: Correct vs Current

| State       | Current behavior (buggy)          | Correct semantics                                    |
|-------------|-----------------------------------|------------------------------------------------------|
| `pending`   | Not used; dry-run sets `"done"`   | Initial state; has not been processed                |
| `processed` | Not distinguished from `"done"`   | LLM enrichment completed and output written         |
| `skipped:<reason>` | `"done"` absorbs all skips   | Explicit skip with reason (e.g., `skipped:duplicate`) |
| `failed:<reason>` | `"done"` absorbs all fails   | Explicit failure with reason (e.g., `failed:api_error`) |
| `dry:<note>` | Not implemented                  | Dry-run mode note; distinguishes dry from real done |

### Legal transitions (correct)

```
pending → processed     (successful LLM call + output written)
pending → failed        (exception during LLM call)
pending → skipped       (explicit skip, e.g., record not found)
processed → (terminal)  (no further transitions needed)
failed → (terminal)     (may be retried later)
skipped → (terminal)    (may be un-skipped manually)
```

### Current (buggy) state machine

All 20 slugs are `"done"` — a flat state that collapses `processed`, `skipped`, and `failed` into one, making it impossible to distinguish real completion from a dry-run artifact.

## Stale-State Consequences

1. **Live run skips all 20**: Output `0 processed, 20 skipped, 0 failed` — no records are actually enriched.
2. **No resume possible**: If a live run crashes mid-way, the checkpoint already has all slugs as `"done"`, so a re-run will skip everything and never resume.
3. **No distinction between dry and real completion**: `"done"` could mean either "LLM enrichment done" or "dry-run preview done".
4. **Half-written checkpoint risk**: Non-atomic `open(CHECKPOINT_FILE, "w")` can leave corrupt JSON if the process crashes during write.
5. **No usage log entries**: `usage_log.jsonl` is empty, so there is no record of what (if any) API calls were made, latency, or token usage.
6. **No per-slug enrichment outputs**: No `{slug}.json` files exist, so even if we reset the checkpoint, there are no enrichment results to resume from.

## Recommended Recovery Procedure

### Step 1: Archive the stale checkpoint (preserve as evidence)

```bash
# From the repository root
cp data/enrichments/pilot/.checkpoint.json data/enrichments/pilot/.checkpoint.json.stale-$(date +%Y%m%d%H%M%S)
# Now the stale file is preserved as evidence; the live checkpoint is cleared
```

### Step 2: Reset the checkpoint to pending (all slugs)

Option A: `--reset` flag (recommended — explicit and auditable)

```python
# In enrich_pilot.py, add a --reset flag that rewrites the checkpoint
# with all slugs set to "pending" instead of "done".
```

Option B: Manual archive + edit

```bash
# Move stale file (already archived in Step 1)
# Then either delete or reset:
python3 scripts/enrich_pilot.py --reset
# or manually:
echo '{}' > data/enrichments/pilot/.checkpoint.json  # empty checkpoint = all slugs will be processed
```

### Step 3: Clear/rotate the usage log (optional but recommended)

```bash
# Truncate the usage log so it starts fresh
> data/enrichments/pilot/usage_log.jsonl
```

### Step 4: Re-run the pilot with real API calls

```bash
export FREELLMAPI_API_KEY=your_key_here
python3 scripts/enrich_pilot.py  # real run, will process all 20 slugs
```

### Step 5: Going forward — legal state machine in code

Update `scripts/enrich_pilot.py` to use proper states:

- Replace `checkpoint[slug] = "done"` with `checkpoint[slug] = "processed"` on success
- Add `checkpoint[slug] = "failed"` on exception (already exists at line 455)
- Add `checkpoint[slug] = "skipped:<reason>"` for explicit skips
- Add `checkpoint[slug] = "dry:<note>"` for dry-run mode
- Update the skip-check logic to handle all states appropriately

### Step 6: Make checkpoint writes atomic

Replace the non-atomic write with a temp+rename pattern:

```python
import tempfile
import os

# Write to temp file first, then atomically rename
tmp_path = str(CHECKPOINT_FILE) + ".tmp"
with open(tmp_path, "w") as f:
    json.dump(checkpoint, f, indent=2)
os.chmod(tmp_path, 0o644)  # preserve permissions
os.rename(tmp_path, str(CHECKPOINT_FILE))  # atomic on POSIX
```

## Confirmed Write-Cause of Stale Checkpoint

**File:** `scripts/enrich_pilot.py:386` — `checkpoint[slug] = "done"` inside the `if dry_run:` branch. This sets all 20 slugs to `"done"` without any LLM API calls.

## Atomicity Verdict

**NON-ATOMIC** — Line 460 uses `with open(CHECKPOINT_FILE, "w") as f:` which is not atomic. A crash during write can leave the checkpoint file half-written (partial JSON). Recommendation: use `tempfile + os.rename` pattern for atomic writes.
