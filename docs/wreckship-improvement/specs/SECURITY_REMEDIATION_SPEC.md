# WRECKSHIP — SECURITY REMEDIATION SPECIFICATION (Task 2)

**Status:** proposed patches, awaiting approval to apply on branch `phase2/security-and-ai-readiness`.
**Targets:** `functions/wreck/[slug].js` (917 lines), `functions/api/wreck/[slug].js` (221 lines), `tests/render_harness.mjs` (216), `tests/verify_step1.py`, `_headers` (no changes).
**Every patch below is minimal and additive — no working behavior is removed.**

---

## P1. Add escaping helpers (one new block, top of `functions/wreck/[slug].js` after CATEGORY_LABELS)

```js
// --- Output-escaping helpers (Phase 2 security remediation) ---------------
// escHtml: for text content (element bodies, title, aria-label).
const escHtml = (s) => String(s ?? '')
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
// escAttr: aliases escHtml (it is already safe inside "…" and '…' attributes).
const escAttr = escHtml;
// escJsSingle: for string literals inside single-quoted JS (inline gtag).
const escJsSingle = (s) => String(s ?? '')
  .replace(/\\/g, '\\\\').replace(/'/g, "\\'")
  .replace(/</g, '\\u003c').replace(/>/g, '\\u003e')
  .replace(/[\u0000-\u001f]/g, (c) => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
// escJsonAttr: JSON for data-attributes='…' (single-quoted HTML attribute).
const escJsonAttr = (obj) => escHtml(JSON.stringify(obj));
```

**Rationale:** all sinks are HTML text, `"…"`, `'…'`, or single-quoted-JS contexts; these four cover every one. `escHtml` escapes `'` as `&#39;` so it is also safe in single-quoted attributes.

## P2. URIError guards (malformed URL handling)

**`functions/wreck/[slug].js` L313–314** — replace:
```js
  const rawSlug = params.slug || '';
  const slug = decodeURIComponent(rawSlug).replace(/\/+$/, '').toLowerCase();
```
with:
```js
  const rawSlug = params.slug || '';
  let slug;
  try {
    slug = decodeURIComponent(rawSlug).replace(/\/+$/, '').toLowerCase();
  } catch {
    slug = String(rawSlug).replace(/\/+$/, '').toLowerCase(); // malformed % seq → natural 404 below
  }
```

**`functions/api/wreck/[slug].js` L44** — same pattern (the single `decodeURIComponent(rawSlug)` inside the suffix-stripping chain):
```js
  let slug;
  try {
    slug = decodeURIComponent(rawSlug).replace(/\.(json|csv|kml|gpx)$/i, '').replace(/\/+$/, '').toLowerCase();
  } catch {
    slug = String(rawSlug).replace(/\.(json|csv|kml|gpx)$/i, '').replace(/\/+$/, '').toLowerCase();
  }
```

**`functions/api/wreck/[slug].js` L146** — replace the inline `decodeURIComponent(params.slug || '')` in the `fmt` computation with the already-decoded `rawSlug`:
```js
  const fmt = (String(rawSlug).match(/\.(json|csv|kml|gpx)$/i) || [])[1]?.toLowerCase() || 'json';
```

**Effect:** `%ZZ`, `wreck/%`, truncated percent-encodings → renderer/API fall through to the existing not-found path (404), matching static-page behavior. No exceptions escape the handler.

## P3. Fix every name/desc interpolation sink (dynamic renderer)

Apply `escHtml` (text + double-quoted attributes) or `escJsSingle` (inline JS) at each sink. Verification names shown are from today's live renders (defect reproduced on real data).

| Line | Sink | Context | Fix |
|---|---|---|---|
| 564 | `<title>${name}…` | text | `escHtml(name)` |
| 565, 571, 583 | meta description/og/twitter | `"…"` attr | `escAttr(description)` (description embeds name) |
| 570, 582 | og:title / twitter:title | `"…"` attr | `escAttr(name)` |
| 575, 585 | image alt text | `"…"` attr | `escAttr(name)` |
| 700 | hero `<img alt="${name} …` | `"…"` attr | `escAttr(name)` |
| 716 | `aria-label="${name} — …"` | `"…"` attr | `escAttr(name)`; h1 text node `${name}` → `escHtml(name)` |
| 717, 761 | `${desc}` in `<p>` | text | `escHtml(desc)` |
| 460 | `description` template (name+coords+sea) | source | build with `escHtml(name)` before interpolation into meta |
| 232, 239 | source card `<h3>${source.title}</h3>`, crumb `${source.domain}`/`${source.title}` | text | `escHtml(...)` each |
| 274, 275 | news title/summary (embed name/sea) | text | `escHtml(item.title)`, `escHtml(item.summary)` |
| 290, 293 | related wreck `relName` | text | `escHtml(relName)` |
| 494, 495 | website title/domain | text | `escHtml(...)` |
| 532 | own-page title | text | `escHtml(name)` |

## P4. Fix `data-attributes` — invalid JSON **and** injection (defect proven live)

All `data-attributes='{...}'` templates currently (a) inject `name` raw, (b) omit the closing `}`. Replace raw-string templates with structured objects + `escJsonAttr`:

- **L235:** `data-attributes='${escJsonAttr({ source: source.domain, wreck: wreckName })}'`
- **L276:** `data-attributes='${escJsonAttr({ news_type: item.type, wreck: wreckName })}'`
- **L290:** `data-attributes='${escJsonAttr({ related_wreck: relName })}'`
- **L484:** `data-attributes='${escJsonAttr({ source: primaryWebsite.domain, wreck: name })}'`
- **L522:** `data-attributes='${escJsonAttr({ wreck: name })}'`
- **L813/820/827/834 (export buttons):** `data-attributes='${escJsonAttr({ format: 'json' })}'` (etc. — closes today's missing `}`)

For `escJsonAttr` to be XSS-safe with names like `Janga ("SIEV-221")`, `JSON.stringify` first, then `escHtml` — `"` becomes `&quot;` inside the single-quoted attribute, which the browser decodes back to `"` when the JSON is parsed. **Pair this with the regression test that `JSON.parse(el.getAttribute('data-attributes'))` succeeds for the quote-bearing records.**

## P5. Kill the inline-gtag JS breakout (live syntax error on `/wreck/obrien/` today)

L906: `'wreck_name': '${name}',` →
```js
        'wreck_name': '${escJsSingle(name)}',
        'wreck_year': '${escJsSingle(String(year))}',
        'wreck_category': '${escJsSingle(cls)}',
        'casualty_count': '${escJsSingle(deathsDisplay)}',
        'coordinates': '${escJsSingle(coordsDisplay)}',
```
(Better long-term: move these into a `JSON.parse(document.getElementById('wreck-analytics').textContent)` read from a `<script type="application/json">` block in P4-style; offer as follow-up, not required for remediation.)

## P6. External link hrefs — scheme allowlist (L120, L155)

Replace `url.startsWith('http')` with:
```js
const isSafeHttpUrl = (u) => {
  try { const p = new URL(String(u)); return p.protocol === 'https:' || p.protocol === 'http:'; }
  catch { return false; }
};
```
Use `if (isSafeHttpUrl(url))` in `findExternalLinks` and `getPrimaryWebsite`; `href="${escAttr(url)}"` on output. The auto-generated Wikipedia link (L131, L168) already URL-safe-encodes via `name.replace(/ /g,'_')`; additionally `.replace(/"/g,'%22')` there for attribute safety.

## P7. Canonical URL fix in API (alias correctness)

`functions/api/wreck/[slug].js` L118–119 use `slug`; change to the alias-resolved slug and carry it through every format:
```js
  const canonicalUrl = `https://wrechship.pages.dev/wreck/${lookupSlug}/`;
  const imageUrl = `https://wrechship.pages.dev/assets/social/wrecks/${lookupSlug}.png`;
```
`properties.slug` (L129) → `lookupSlug`; CSV row (L151) and `content-disposition` filenames may keep the *requested* slug (correct for downloads) but must use `lookupSlug` for `canonical_url`; KML (L179→L171 output) and GPX (L200) gain no URL fields today (only the description embeds `esc(canonicalUrl)` at KML L171) — pass the fixed `canonicalUrl` there too.

**Ground truth:** HTML renderer already resolves via `lookupSlug` (L337–339 → renderWreckPage(wreck, lookupSlug, …)); this patch makes the API match. Example: `/api/wreck/steuben.json` must return `canonicalUrl: …/wreck/general-von-steuben/` (alias map entry verified today: `steuben → general-von-steuben`).

## P8. Base-URL parameterization (no behavior change today)

Add at top of both functions:
```js
const SITE_BASE_URL = (typeof process !== 'undefined' && process.env && process.env.SITE_BASE_URL) || 'https://wrechship.pages.dev';
```
Replace the five hardcoded `https://wrechship.pages.dev` template literals (renderer L91, L108, L459; API L118, L119). In Workers runtime `process.env` is unavailable — the default then applies, which is identical behavior; the env override enables future custom domains without touching render logic.

## P9. Security headers — strengthen only; **CSP is never weakened**

- Keep `_headers` as-is (it does not cover Function responses).
- In both functions, extend response headers with the same CSP as `_headers` (single source of truth suggested: export the string from a shared `functions/_security-headers.js` helper and use in renderer + API):
```
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://www.googletagmanager.com https://www.google-analytics.com; … (identical to _headers)
```
- Note in the report: `'unsafe-inline'` remains **only** because the site's entry animations (`documentElement.classList.add('m-enter')`) and gtag config are inline today. With P5's escaping, inline injection is dead; removing `unsafe-inline` (hashes/nonces) is a **follow-up** that must first inventory every inline script across static pages — out of scope here, tracked as P2.
- Add `X-Content-Type-Options: nosniff` to API responses (JSON/CSV/KML/GPX already set explicit content-types).

## P10. REGRESSION TESTS (all vulnerabilities get a test before any patch is applied)

Extend `tests/render_harness.mjs` with a `--security` mode (keeps default behavior intact; `verify_step1.py` gains one extra call):

1. **Malformed slugs → 404, no crash:** call with `params: { slug: '%ZZ' }`, `'%'`, `'wreck%'` raw (bypass the harness's `encodeURIComponent` — add a `rawSlug` flag to `callFn`). Assert status 404 renderer + API; no exception.
2. **Quote-bearing real records:** `obrien`, `janga-siev-221`, `norwest`, `nanao-one`, `glenlyon`:
   - `JSON.parse` of every `data-attributes` value succeeds (fixes P4's missing `}`).
   - `<title>` contains the name with entity encoding (`O&#39;Brien`), and the **gtag block parses as JavaScript** (sanity: `new Function(scriptBody)` succeeds).
   - `aria-label` attribute: no raw `"` inside the attribute value (`/"[^"]*"[^>]*aria-label="[^"]*"/` sanity regex + DOM-less parse of the attribute).
3. **JSON-LD still parses** for quote-bearing records (existing check must not regress).
4. **Alias canonical:** render `/wreck/steuben/` → canonical `…/wreck/general-von-steuben/`; API `/api/wreck/steuben.json` → `properties.canonicalUrl` equal to the same (fixes P7).
5. **Export formats:** `.json/.csv/.kml/.gpx` for `titanic` and one alias — assert content-type, CSV row-count 2, KML/GPX parse via regex well-formedness, `fmt` derivation from raw slug (covers P2's L146 change).
6. **Scheme allowlist:** fixture record with `src: "javascript:alert(1)"` → link not rendered; `http://` → rendered.
7. **`/explore/` expected-URL fix:** add `'explore/'` to the static list in `tests/verify_step1.py` check 4 → expected set becomes **21,087** (resolves the sitemap discrepancy; sitemaps are already correct).

**Gate for P0 completion (must all pass on the branch before any merge):**
`node tests/render_harness.mjs …` security mode ✅ · `python3 tests/verify_step1.py` ALL PASS ✅ · `python3 tests/pipeline_tests.py` 82 OK ✅ · `find dist -type f | wc -l` < 18000 ✅ · `cmp data/incidents.js dist/data/incidents.js` identical ✅ · `git diff --stat` touches only the four listed files ✅

## RISK & ROLLBACK

- Patches are pure-output transforms; URLs, slugs, layout, and the 5,534 static pages are untouched (static generator is already safe and correct).
- Rollback = `git revert` on the branch; main and deploys are untouched until you approve.
- The one intentional visible change: `data-attributes` JSON becomes parseable and `aria-label`/gtag become valid for the 34 quote-bearing records — both are strict corrections.
