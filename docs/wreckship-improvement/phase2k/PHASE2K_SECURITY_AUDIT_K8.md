# Phase 2K Security Audit Report (K8)

- **Auditor**: K8 (Security Engineer)
- **Date**: 2026-12-24
- **Repository**: `/Users/eshtiaqahmad/ship wrech `
- **Commit / Branch**: `a3d075c1de4707b6ea4cdf1ea56f892805fc23d3` (`main`)
- **Mode**: Read-only security audit (no production code edited, no security controls weakened, no new dependencies, no network calls)
- **Overall Verdict**: **CONDITIONAL**

---

## Executive Summary

| Audit Area | Status | Key Observation |
| --- | --- | --- |
| 1. XSS (`functions/`) | **Conditional** | `functions/wreck/[slug].js` has **44 escaping call sites** (**19 `escHtml`**, **11 `escAttr`**, **9 `escJsonAttr`**, **5 `escJsSingle`**), zero HTML-rendering `.map()` calls, and `functions/health.js` returns JSON only. However, `deathsDisplay` at `functions/wreck/[slug].js:752` is interpolated **unescaped** (`K8-SEC-01`, Medium), `canonicalUrl` in an `onclick` handler at `L911` lacks `escAttr(escJsSingle(...))` (`K8-SEC-02`, Low), and several metadata/attribute interpolations rely on upstream type assumptions (`K8-SEC-03`, `K8-SEC-04`, Low). |
| 2. CSP & Security Headers | **Pass (with Low note)** | `CSP` in `functions/_security-headers.js`, `_headers`, and `netlify.toml` is **byte-identical** (815 bytes). All Function responses (`wreck/[slug].js`, `api/wreck/[slug].js`, `health.js`) spread `securityHeaders()` including `content-security-policy` and `x-content-type-options: nosniff`. `'unsafe-inline'` remains documented technical debt, and Functions omit static-only headers (`Strict-Transport-Security`, `Permissions-Policy`, `X-XSS-Protection`) (`K8-SEC-05`, Low). |
| 3. Secrets Exposure | **Pass (with Low note)** | `.env` is ignored at `.gitignore:2` (`git check-ignore -v .env` confirms) and is **not** tracked in Git. Tracked code scan found **zero** leaked API keys, tokens, or `Bearer` credentials. Minor operational notes: `--key` CLI flag in `scripts/enrich_pilot.py:937` and `.env` parser in `scripts/llm/benchmark.py:29-37` (`K8-SEC-06`, Low). |
| 4. Unsafe File Operations | **Conditional** | `scripts/enrich_pilot.py` uses atomic `os.fsync` + `os.replace` writes (`_atomic_write_json`, `_atomic_write_text`), but `--output-dir` (`L940-948`) has no repo/allowlist containment check (`K8-SEC-07`, Medium), and `scripts/generate_shards.py:372-373` unlinks `wrecks-*.json` in an unconstrained `--out` dir. |
| 5. Data Injection / Output Escaping | **Pass (with Low note)** | LLM outputs are isolated to `data/enrichments/pilot/*`; **zero** Cloudflare Functions, build scripts, or static page generators read `data/enrichments/*`. `validate_output`, `coordinate_guard`, `evidence`, `provenance`, and `quality_gate` block unvalidated records. `write_review_sheet()` interpolates LLM strings into `REVIEW_SHEET.md` without Markdown/HTML sanitization (`K8-SEC-08`, Low). |
| 6. Non-Weakening Regression Check | **Pass** | Diff from `0d59c9c7..HEAD` on `functions/`, `_headers`, `netlify.toml`, and `.gitignore` only **added or strengthened** security controls. |

**Verdict Rationale (`CONDITIONAL`)**: No secrets are exposed, CSP and `X-Content-Type-Options: nosniff` are strictly enforced across all Pages Functions and static headers, LLM outputs cannot reach live user HTML today, and no recent commit weakened existing protections. However, issuing an unconditional `GO` would ignore a live unescaped HTML sink in `functions/wreck/[slug].js:752` (`K8-SEC-01`, Medium) and unconstrained path writes in `scripts/enrich_pilot.py:940-948` (`K8-SEC-07`, Medium). Resolving `K8-SEC-01` (1-line `escHtml(deathsDisplay)` fix) and `K8-SEC-02` (`L911` `onclick` hardening) is required before any new/non-numeric catalogue strings or enriched descriptions are served; resolving `K8-SEC-07` is required before running `enrich_pilot.py` or `generate_shards.py` with untrusted CLI arguments.

---

## Defect Register

| ID | Area | File:Line | Severity | Summary |
| --- | --- | --- | --- | --- |
| `K8-SEC-01` | XSS (`functions/`) | `functions/wreck/[slug].js:752` | **Medium** | `deathsDisplay` interpolated raw into `<span class="coord-value">${deathsDisplay}</span>` without `escHtml()` |
| `K8-SEC-02` | XSS / Event Handler | `functions/wreck/[slug].js:911` | **Low** | `canonicalUrl` interpolated into inline JS string inside `onclick="..."` without `escAttr(escJsSingle(...))` |
| `K8-SEC-03` | XSS Defense-in-Depth | `functions/wreck/[slug].js:306-308,325,566,577,613,616,620,623-624,628,636,744,747,750-751,763,857,864,871,878,886,926` | **Low** | Direct interpolations of `slug`, `relSlug`, `canonicalUrl`, `imageUrl`, `imagePath`, `year`, `categoryLabel`, `item.type`/`item.date`, `latFmt`/`lonFmt` without `escAttr`/`escHtml` |
| `K8-SEC-04` | Export Injection / Header Defense | `functions/api/wreck/[slug].js:175,193,200,213,222` | **Low** | Unescaped `lat`/`lon` in KML/GPX XML (`L193, L213`), non-attribute-safe KML `esc` (`L185`), and raw pre-alias `slug` in `Content-Disposition` `filename` (`L175, L200, L222`) |
| `K8-SEC-05` | CSP & Security Headers | `functions/_security-headers.js:5-7,15-22` | **Low (Info)** | CSP retains `'unsafe-inline'` for `script-src`/`style-src`; Function helper omits `Strict-Transport-Security`, `Permissions-Policy`, `X-XSS-Protection` present in `_headers` |
| `K8-SEC-06` | Secrets Handling | `scripts/enrich_pilot.py:937`; `scripts/llm/benchmark.py:29-37` | **Low (Ops)** | `--key` CLI flag exposes secret in process `argv`/shell history; `benchmark.py` `.env` loader overwrites `os.environ` without quote stripping |
| `K8-SEC-07` | Unsafe File Ops | `scripts/enrich_pilot.py:935,940-948,475-477`; `scripts/generate_shards.py:36,372-373` | **Medium** | Unconstrained `--output-dir` / `--out` path writes (plus `wrecks-*.json` `unlink()` in `generate_shards.py` and unbounded `"a"` append logs in `enrich_pilot.py:306,480`) |
| `K8-SEC-08` | Data Injection (Review Artifacts) | `scripts/enrich_pilot.py:648-680` | **Low (Info)** | `write_review_sheet()` embeds LLM output strings into `REVIEW_SHEET.md` without escaping Markdown table pipes (`|`) or raw HTML tags |

---

## Detailed Findings by Audit Area

### Area 1: XSS (`functions/`)

#### Escaping Helper Inventory
In `functions/wreck/[slug].js` (helper definitions at `L32-43`, excluded from call-site counts):
- `escHtml(...)` (`L32-34`): **19 call sites across 17 lines** — `L267`, `L274` (×2), `L309`, `L310`, `L328`, `L538` (×2), `L539`, `L576`, `L608`, `L760`, `L761`, `L780`, `L784`, `L792`, `L796`, `L800`, `L805`.
- `escAttr(...)` (`L36`, alias of `escHtml`): **11 call sites** — `L270`, `L528`, `L609`, `L614`, `L615`, `L619`, `L626`, `L627`, `L629`, `L744`, `L760`.
- `escJsonAttr(...)` (`L43`, `escHtml(JSON.stringify(obj))`): **9 call sites** — `L270`, `L311`, `L325`, `L528`, `L566`, `L857`, `L864`, `L871`, `L878`.
- `escJsSingle(...)` (`L38-41`): **5 call sites** — `L950-954` (inside `gtag('event', 'view_wreck_page', ...)`).
- **Total escaping helper calls in `functions/wreck/[slug].js`**: **44 call sites**.
- **`.map()` check**: Only 1 `.map()` exists in `functions/` (`functions/wreck/[slug].js:74`, mapping SHA-256 digest bytes to 2-char hex in `hashName()`, not HTML). Source/news/related sections use `for ... of` loops (`L263`, `L301`, `L322`).
- **`functions/health.js`**: Returns `JSON.stringify({...})` (`L28-35`) with `content-type: application/json;charset=UTF-8` (`L38`); **0** HTML/JS interpolation sites (`0` `escHtml` needed).
- **JSON-LD safety**: `functions/wreck/[slug].js:594` neutralizes `<` via `.replace(/</g, '\\u003c')` before embedding `schemaJson` inside `<script type="application/ld+json">` (`L633`).
- **External URL safety**: `isSafeHttpUrl()` (`L46-49`) restricts external source URLs to `http:` / `https:`.

#### Flagged XSS Defects

1. **`K8-SEC-01` (Medium) — Unescaped `deathsDisplay` in Hero Metadata**
   - **Location**: `functions/wreck/[slug].js:752` (context: `formatDeaths()` at `L78-84`, contrast with escaped `L784`)
   - **Evidence**:
     - `L752`: `<div><span class="coord-label">Casualties:</span> <span class="coord-value">${deathsDisplay}</span></div>`
     - `L78-84`: `formatDeaths(deaths)` returns `String(deaths)` verbatim whenever `Number.isNaN(Number(deaths))` is true (e.g., `"~1,500"` or any non-numeric string in `wreck.deaths`).
     - In the details grid at `L784`, the same variable is escaped (`${escHtml(deathsDisplay)}`), showing `L752` was missed during Phase 2H/2J remediation.
     - *Current runtime risk note*: Inspection across all 20,930 records in `dist/data/shards/wrecks-*.json` shows `0` `<`, `>`, `"`, `'`, `&` characters in `deaths`, making this non-exploitable on the current static catalogue, but a direct stored XSS sink if non-numeric markup strings ever enter `deaths`.
   - **Proposed Fix**: Change `L752` to `${escHtml(deathsDisplay)}`.

2. **`K8-SEC-02` (Low / Defense-in-Depth) — Unescaped `canonicalUrl` in Inline `onclick` Attribute**
   - **Location**: `functions/wreck/[slug].js:911`
   - **Evidence**:
     - `L911`: `<button class="btn btn--secondary share-btn" onclick="navigator.clipboard.writeText('${canonicalUrl}')" data-track-event="share_copy">`
     - Here `canonicalUrl` (`${base}/wreck/${slug}/`, `L503`) is placed directly inside a single-quoted JS string literal inside a double-quoted HTML attribute without `escAttr(escJsSingle(...))`.
     - *Current mitigation*: `base` comes from `siteBaseUrl(request.url)` (`L50-57`, allowing only `https://` origin or `https://wrechship.pages.dev`), and `slug` is `lookupSlug` validated as an exact key in `index.slugs` (`L381-388`), which contains only `[a-z0-9-]` plus 8 diacritics (`ßðæøå`). No quotes, backslashes, or `<`/`>` exist in any shard slug today.
   - **Proposed Fix**: Replace inline `onclick` with a `data-copy-url="${escAttr(canonicalUrl)}"` attribute handled by `/assets/system.js` (also advances `unsafe-inline` removal), or at minimum use `escAttr(escJsSingle(canonicalUrl))`.

3. **`K8-SEC-03` (Low / Defense-in-Depth) — Unescaped Structural/Metadata Interpolations**
   - **Location**: `functions/wreck/[slug].js:306-308, 325, 566, 577, 613, 616, 620, 623-624, 628, 636, 744, 747, 750-751, 763, 857, 864, 871, 878, 886, 926`
   - **Evidence**:
     - `relSlug` (`L325`) from `wreck.rel`, `slug` (`L577, L763, L857, L864, L871, L878, L886, L926`), `canonicalUrl` (`L566, L613, L636`), `imageUrl` (`L616, L628`), `imagePath` (`L744`), `categoryLabel` (`L623, L747`), `year` (`L620, L624, L751`), `latFmt`/`lonFmt` (`L750, L788`), and generated `item.type`/`item.date` (`L306-308`) are interpolated without `escAttr`/`escHtml`.
     - *Current mitigation*: All are constrained today (`slug` via `index.slugs`, `categoryLabel` via `CATEGORY_LABELS` map, `year` via `\b(19|20)\d{2}\b` regex or `'Unknown'`, `latFmt`/`lonFmt` via `Math.abs().toFixed(4)`, `item.type`/`item.date` generated internally).
   - **Proposed Fix**: Wrap all HTML text/attribute interpolations uniformly in `escHtml()` / `escAttr()` (and `encodeURIComponent(slug)` for URL path/query segments).

4. **`K8-SEC-04` (Low / Defense-in-Depth) — API Export Escaping & `Content-Disposition` Filename**
   - **Location**: `functions/api/wreck/[slug].js:175, 185, 193, 200, 213, 222`
   - **Evidence**:
     - `L193` (KML `<coordinates>${lon},${lat},0</coordinates>`) and `L213` (GPX `<wpt lat="${lat}" lon="${lon}">`) interpolate `lat`/`lon` without `Number.isFinite(Number(...))` coercion or XML escaping.
     - `L185` (KML `esc`) escapes `&`, `<`, `>` (missing `"`/`'`, safe only for element bodies, not attributes).
     - `L175`, `L200`, `L222` set `'content-disposition': 'attachment; filename="${slug}.<ext>"'` using pre-alias `slug` instead of canonical `lookupSlug` and without filename character sanitization (mitigated today because unknown slugs 404 at `L87` and `index.aliases` keys contain no quotes, semicolons, or CR/LF).
   - **Proposed Fix**: Use sanitized `lookupSlug` (`replace(/[^a-z0-9_-]/gi, '_')`) in `Content-Disposition`, and validate/coerce `Number(lat)` / `Number(lon)` before emitting KML/GPX.

---

### Area 2: CSP & Security Headers

- **Files Inspected**: `functions/_security-headers.js` (`L1-23`), `_headers` (`L1-35`), `netlify.toml` (`L1-162`), `functions/wreck/[slug].js`, `functions/api/wreck/[slug].js`, `functions/health.js`.
- **Byte-Identical CSP Verified**:
  - `CSP` in `functions/_security-headers.js:13-14`: **815 bytes**.
  - `Content-Security-Policy` in `_headers:8`: **815 bytes**.
  - `Content-Security-Policy` in `netlify.toml:10`: **815 bytes**.
  - Python equality check confirmed `c1 == c2 == c3 == True`.
- **Directives Set**: `default-src 'self'`, `script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://www.googletagmanager.com https://www.google-analytics.com`, `worker-src 'self'`, `style-src 'self' 'unsafe-inline' https://fonts.googleapis.com`, `font-src 'self' https://fonts.gstatic.com`, `img-src 'self' data: blob: ...`, `connect-src 'self' ...`, `frame-src 'self' https://www.googletagmanager.com`, `object-src 'none'`, `base-uri 'self'`, `form-action 'self'`, `frame-ancestors 'none'`, `upgrade-insecure-requests`.
- **Function Header Coverage**: `securityHeaders()` (`functions/_security-headers.js:16-23`) emits:
  - `content-security-policy`: `CSP`
  - `x-content-type-options`: `'nosniff'`
  - `x-frame-options`: `'DENY'`
  - `referrer-policy`: `'strict-origin-when-cross-origin'`
  It is spread onto **every** response path across all three Functions:
  - `functions/wreck/[slug].js`: 200 HTML (`L421`) and 404 HTML (`L455`).
  - `functions/health.js`: 200 JSON (`L37`).
  - `functions/api/wreck/[slug].js`: CSV (`L179`), KML (`L204`), GPX (`L226`), and `jsonResponse` for 200 GeoJSON / 404 JSON (`L242`).

5. **`K8-SEC-05` (Low / Informational) — `'unsafe-inline'` Debt & Static/Function Header Parity**
   - **Location**: `functions/_security-headers.js:5-7, 13-22` (vs. `_headers:1-8`, `netlify.toml:3-10`)
   - **Evidence**:
     - `script-src` and `style-src` retain `'unsafe-inline'` (explicitly documented at `functions/_security-headers.js:5-7` as tracked technical debt pending inline-script inventory/nonces/hashes).
     - `functions/_security-headers.js:16-23` does not include `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, or `X-XSS-Protection: 1; mode=block` that `_headers:3,6,7` sets on static pages (on Cloudflare Pages, `_headers` does not apply to Function-generated responses).
   - **Proposed Fix**: Add `strict-transport-security` and `permissions-policy` to `securityHeaders()` for parity with `_headers`, and continue the tracked inline-script migration (`gtag` + `onclick` removal) so `'unsafe-inline'` can be removed from `script-src`.

---

### Area 3: Secrets Exposure

- **`.gitignore` Verification**: `.gitignore:2` excludes `.env`, and `.gitignore:3` excludes `.env.*` (`!.env.example`). `git check-ignore -v .env` returned `.gitignore:2:.env .env`.
- **Tracked Files Verification**:
  - `git ls-files '.env' '.env.*' '*.pem' '*.key' '*credentials*' '*service-account*'` returned **0 files**.
  - `git grep` across tracked files (excluding `data/`, `assets/assets/`, `docs/`, `*.md` where `wsk-dorsetshire` in quality index false-matched `sk-*`) returned **0** hardcoded secrets, tokens, or `Bearer` credentials. All occurrences of `FREELLMAPI_API_KEY`, `CLOUDFLARE_SECRET_KEY`, `CLOUDFLARE_API_TOKEN` are environment-variable lookups, error-redaction templates, or GitHub Actions `${{ secrets.* }}` references.
  - `scripts/llm/freellmapi.py` uses `scrub_text()` (`_KEY_MASK = "***REDACTED***"`) before printing errors (`L479`). Local `.env` exists on disk with `0600` (`-rw-------`) permissions and was never read or logged.

6. **`K8-SEC-06` (Low / Operational) — CLI `--key` Exposure & `.env` Parsing Hygiene**
   - **Location**: `scripts/enrich_pilot.py:937`; `scripts/llm/benchmark.py:29-37`
   - **Evidence**:
     - `scripts/enrich_pilot.py:937`: `--key` accepts an API key on the command line, exposing it via local process listings (`ps`) and shell history.
     - `scripts/llm/benchmark.py:29-37`: Reads `.env` manually (`key, val = line.split("=", 1); os.environ[key] = val`), unconditionally overwriting caller `os.environ` without stripping quotes or `export ` prefixes.
   - **Proposed Fix**: Deprecate/remove `--key` (or restrict to reading via env var / stdin) in `scripts/enrich_pilot.py`; in `benchmark.py`, use `os.environ.setdefault` and strip surrounding quotes.

---

### Area 4: Unsafe File Operations (Enrichment & Pipeline Code)

- **Positive Controls Observed**:
  - `scripts/enrich_pilot.py` uses atomic write helpers (`_atomic_write_json`, `_atomic_write_text` at `L703-709`) with `.tmp` sibling + `flush()` + `os.fsync()` + `os.replace()`.
  - Slugs processed by `scripts/enrich_pilot.py` are strictly bounded to the hardcoded `PILOT_SLUGS` allowlist (`L56-85`).

7. **`K8-SEC-07` (Medium) — Unconstrained Output Directory (`--output-dir` / `--out`) & Unbounded Append Logs**
   - **Location**: `scripts/enrich_pilot.py:935-948, 475-477, 306, 480`; `scripts/generate_shards.py:36, 372-373`
   - **Evidence**:
     - `scripts/enrich_pilot.py:940-948`: Accepts arbitrary `--output-dir` and creates/writes `PILOT_DIR / f"{slug}.json"`, `.checkpoint.json`, `usage_log.jsonl`, `REVIEW_SHEET.md`, `pilot_results.json`, `pilot_summary.json`, and `pilot_execution.log` with **no boundary check** keeping `PILOT_DIR.resolve()` inside `ROOT / "data" / "enrichments"` (moreover, `out_file.relative_to(ROOT)` at `L477` raises `ValueError` if `--output-dir` points outside `ROOT`).
     - `scripts/generate_shards.py:36, 372-373`: Accepts arbitrary `--out` directory (`out_dir`) and deletes `for old in out_dir.glob("wrecks-*.json"): old.unlink()` without validating that `out_dir.resolve()` stays under `ROOT / "dist"`.
     - `scripts/enrich_pilot.py:306, 480`: `EXEC_LOG` and `USAGE_LOG` open in unbounded `"a"` append mode without rotation or size limits (acceptable for a 20-record pilot, unsafe if scaled to 20,930 records).
     - *Non-security pipeline defects observed during `--dry-run` audit (kept separate from security defects)*: `scripts/enrich_pilot.py:116` (`from scripts.quality_gate import ...` fails unless `PYTHONPATH=.` is set), `L875` (`NameError: name '_counts_line' is not defined` after writing artifacts), `L974` (`NameError: log.write` when `--min-tier` is passed), and `L361` (`build_system_prompt()` omits `version=str(PROMPT_VERSION)`).
   - **Proposed Fix**: Enforce `.resolve().is_relative_to(...)` containment against `ENRICHMENTS_DIR` (in `enrich_pilot.py`) and `ROOT / "dist"` (in `generate_shards.py`), add a strict `^[a-z0-9-]+$` slug guard before `PILOT_DIR / f"{slug}.json"`, and cap/rotate append logs if scaled beyond the pilot.

---

### Area 5: Data Injection / Output Escaping (LLM & Prompt Output)

- **Production Isolation Verified**: `git grep -n "enrichments" -- functions/ globe/ embeds/ scripts/ index.html` returned **only** `scripts/enrich_pilot.py:37`. Neither `functions/wreck/[slug].js`, `functions/api/wreck/[slug].js`, `scripts/build.mjs`, `scripts/generate_shards.py`, nor `scripts/generate_wreck_pages.py` reads any file in `data/enrichments/`.
- **Pipeline Guards Verified**: `scripts/llm/prompts.py` (`validate_output`), `scripts/llm/coordinate_guard.py`, `scripts/llm/evidence.py`, `scripts/llm/provenance.py`, and `scripts/quality_gate.py` enforce strict JSON schema validation, reject invented/altered coordinates (`pv-2` + `coordinate_guard`), flag fabricated quotes/citations (`evidence`), cap offline provenance (`provenance`), and quarantine/reject failed outputs (`quality_gate`).

8. **`K8-SEC-08` (Low / Informational) — Unescaped LLM Output in Human-Review Markdown (`REVIEW_SHEET.md`)**
   - **Location**: `scripts/enrich_pilot.py:648-678`
   - **Evidence**:
     - `write_review_sheet()` interpolates `doc.get('generated_description')` (`L650`), `k`, `v.get('value')`, `v.get('confidence')`, `v.get('evidence')` (`L662-664`), `sources_consulted` (`L668`), `conflicts` (`L671`), and `uncertainty_notes` (`L674`) directly into Markdown tables and prose without escaping `|`, `\n`, or raw HTML tags (`<script>`, `<img onerror=...>`).
     - While Markdown files are not served as HTML in production (`dist/`), an HTML-permissive Markdown previewer or IDE preview could suffer table breakout or HTML injection.
   - **Proposed Fix**: Strip/escape HTML angle brackets (`html.escape` or backtick-fencing) and escape `|` -> `\|` and newlines in table cells before writing `REVIEW_SHEET.md`.

---

### Area 6: Verification That No Change Weakens Existing Protections

- Checked `git diff 0d59c9c7..HEAD --stat -- functions/ _headers netlify.toml .gitignore`:
  - Added `functions/_security-headers.js` (`+23` lines).
  - Updated `functions/api/wreck/[slug].js` (`34` lines changed in diff stat) and `functions/health.js` (`3` lines added) to spread `securityHeaders()`.
  - Updated `functions/wreck/[slug].js` to add `escHtml`, `escAttr`, `escJsonAttr`, `escJsSingle`, `isSafeHttpUrl`, `siteBaseUrl`, and `securityHeaders()`.
  - Updated `.gitignore` (`+5` lines) to ignore `.checkpoint.json*`, `*.backup`, `.tmpfn/`.
  - Commit `a3d075c1` modified only Phase 2J Markdown reports.
- **Verification commands executed** (temporary working-tree edits from harness/dry-run were reverted via `git checkout -- data/enrichments/pilot/ tests/slug_name_map.json`, leaving tracked tree clean):
  - `node tests/render_harness.mjs titanic,obrien,janga-siev-221,steuben --security`: all 11 `expectation_summary` security checks returned `true` (note: `render_harness` tests the `titanic,obrien,janga-siev-221,steuben` sample set, which does not include a non-numeric `deaths` payload to trigger `K8-SEC-01`).
  - `node scripts/test_functions.mjs`: Health Check `PASS`; Renderer `12/13`; API `FAIL` (test script failure, not a security regression).
  - `PYTHONPATH=. python3 scripts/enrich_pilot.py --dry-run`: verified dry-run mode makes zero LLM API calls and leaves checkpoint untouched before hitting non-security bug `_counts_line` `NameError` at `L875`.
