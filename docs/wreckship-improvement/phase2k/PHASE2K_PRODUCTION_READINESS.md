# Phase 2K Production Readiness

## Cloudflare Pages Free Compatibility

- **Build:** `npm run build` exits 0 → 7,692 dist files.
- **Shards:** `python3 scripts/generate_shards.py` → 29 files (28 chunks + `dist/data/shards/index.json`).
- **Total file count:** ~7,721 files.
- **Cloudflare Free gate:** 18,000 file-count threshold. **Status: PASS** (7,721 << 18,000).
- **Deploy:** Push to `main` triggers the existing Cloudflare Pages connector (auto-deploy; no manual Wrangler required).

## Security & Data Integrity

- **`.env`**: gitignored per `.gitignore`. `FREELLMAPI_API_KEY` lives only in `.env`, never committed.
- **No secrets in git:** Verified `git ls-files | grep -c ".env"` = 0.
- **`data/incidents.js`**: SHA-256 `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb` (20,930 records). READ-ONLY throughout Phase 2K. Never modified. Never merged into from catalogue-mutating branches (`chore/auto-wrecks-*`, `chore/wikidata-ingest-*`).
- **No paid services:** $0 budget throughout. FreeLLMAPI local adapter at `http://127.0.0.1:31415/v1` only; zero live calls made during closure.
- **Human approval controls:** K14-QF-02 invariant preserved on every output: `validation_status=pending_human_review`, `human_approval_required=true`, `auto_approved=false`.

## Functions Behavior

- `functions/wreck/[slug].js` and `functions/api/wreck/[slug].js` modified as part of source fixes (7 files total). These Cloudflare Pages functions gate per-slug enrichment endpoints and are built as part of `npm run build`. No manual `wrangler deploy` performed.

## Build & Test Commands (for resume)

```bash
# Build dist (exit 0 expected)
npm run build

# Generate shards BEFORE quality-ids / source-quality tests
python3 scripts/generate_shards.py

# Quality-gate self-runner (NOT a pytest file — run directly)
python3 tests/test_quality_gate.py    # expect 50/50 PASS

# Full pytest roster
python3 -m pytest tests/test_prompts_pv2.py tests/test_evidence.py tests/test_provenance.py \
  tests/test_coordinate_guard.py tests/test_source_quality.py tests/test_quality_ids.py \
  tests/test_adversarial_k15.py tests/test_integration.py tests/test_enrich_pilot_integration.py \
  tests/test_adversarial_k3.py  # expect 188 passed, 0 failed
```

## Known Limitations

- Live-LLM path unexercised in this session (dry-run only; $0-safe).
- 13 pytest warnings in `test_provenance.py` are cosmetic (return-not-None style, not assertion failures).
- 100-record gate already passed; 500/1000-record scale progression requires new dirs (`data/enrichments/phase2k/500/`, `data/enrichments/phase2k/1000/`) created on demand by `--output-dir`.
- Cloudflare deploy not confirmed live by user (push-to-main auto-deploy via connector; check Pages dashboard after push).

## Checklist Before Any Resume

- [ ] `shasum -a 256 data/incidents.js` = `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`
- [ ] `.env` not tracked in git (already verified)
- [ ] No branch that mutates `data/incidents.js` is merged into main
- [ ] Cloudflare Pages connector is configured to auto-deploy on push to main