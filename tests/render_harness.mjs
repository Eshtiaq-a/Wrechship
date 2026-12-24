#!/usr/bin/env node
/**
 * render_harness.mjs — smoke-renders Cloudflare Pages Functions with a mocked
 * env.ASSETS binding that reads dist/ from disk. Used by tests/verify_step1.py.
 *
 * Usage: node tests/render_harness.mjs <slug1,slug2,...> [slug-name-json-path] [dist-path] [--security]
 * Emits a JSON summary on stdout. Exit code is always 0 unless the harness
 * itself crashes; Python interprets the JSON.
 *
 * --security: in addition to the normal smoke flow, adds summary.security with
 * raw malformed-slug probes, quote-bearing record checks, alias canonical,
 * export formats and security-header presence (SECURITY_REMEDIATION_SPEC P10).
 * Default mode (no flag) behavior and output shape are unchanged.
 */
import { readFileSync, existsSync } from 'fs';
import { join, resolve, dirname } from 'path';
import { pathToFileURL, fileURLToPath } from 'url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
let DIST = join(ROOT, 'dist');

const summary = {
  harness_ok: true,
  intercepted_asset_fetches: 0,
  renderer: { module_found: false, import_error: null, results: [], bogus: null, errors: [] },
  geojson: { module_found: false, import_error: null, results: [], bogus: null, errors: [] },
};

const ASSET_EXT = /\.(css|js|mjs|png|jpe?g|webp|svg|ico|woff2?|ttf|json|txt|xml|map)(\?|$)/i;

// --security mode: passed-through slugs still run the normal smoke flow; the
// security probes below use their own dedicated slug sets.
const SECURITY = process.argv.slice(2).includes('--security');
const SEC_RAW_SLUGS = ['%ZZ', '%', 'wreck%', '%E0%A4%A'];
const SEC_QUOTE_SLUGS = ['obrien', 'janga-siev-221', 'norwest', 'nanao-one', 'glenlyon'];
const SEC_ALIAS = { requested: 'steuben', target: 'general-von-steuben' };
const SEC_EXPORT_SLUGS = ['titanic', 'steuben'];
const SEC_EXPORT_FMTS = ['json', 'csv', 'kml', 'gpx'];
const SEC_EXPORT_HEAD = { csv: 120, kml: 60, gpx: 60, json: 60 };

/** Serve a file from dist/ as a Response, or a 404 Response. */
function distResponse(u) {
  let p;
  try {
    p = decodeURIComponent(new URL(u).pathname);
  } catch {
    p = String(u);
  }
  const rel = p.replace(/^\/+/, '');
  const fsPath = join(DIST, rel);
  if (!existsSync(fsPath)) {
    return new Response('not found: ' + rel, { status: 404 });
  }
  let text;
  try {
    text = readFileSync(fsPath, 'utf8');
  } catch (e) {
    return new Response('read error: ' + e.message, { status: 500 });
  }
  summary.intercepted_asset_fetches++;
  const ct = rel.endsWith('.json') ? 'application/json' : 'text/html;charset=UTF-8';
  return new Response(text, { status: 200, headers: { 'content-type': ct } });
}

/** Accept Request | URL | string | {url} inputs. */
async function mockFetch(input) {
  const url =
    typeof input === 'string' ? input :
    input instanceof URL ? input.href :
    input && typeof input.url === 'string' ? input.url :
    String(input);
  return distResponse(url);
}

const env = { ASSETS: { fetch: mockFetch } };
// Safety net: any global fetch the function makes is served from dist/ too
// (Pages Functions may fetch their own origin instead of using env.ASSETS).
globalThis.fetch = mockFetch;

function unescapeHtml(s) {
  return String(s)
    .replace(/&lt;/g, '<').replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"').replace(/&#0?39;/g, "'").replace(/&apos;/g, "'")
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&');
}

function findType(node, type) {
  if (!node || typeof node !== 'object') return false;
  if (Array.isArray(node)) return node.some((n) => findType(n, type));
  const t = node['@type'];
  if (typeof t === 'string' && t === type) return true;
  if (Array.isArray(t) && t.includes(type)) return true;
  return Object.values(node).some((v) => findType(v, type));
}

function checkHtml(html, name, slug) {
  const r = {};
  const m = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  const title = m ? unescapeHtml(m[1]).trim() : '';
  r.title = title;
  r.title_contains_name = !!name && title.toLowerCase().includes(name.toLowerCase());

  const cm = html.match(/<link[^>]*rel=["']canonical["'][^>]*>/i);
  const hm = cm ? cm[0].match(/href=["']([^"']+)["']/i) : null;
  r.canonical = hm ? hm[1] : null;
  r.canonical_expected = `https://wrechship.pages.dev/wreck/${slug}/`;
  r.canonical_ok = r.canonical === r.canonical_expected;

  r.jsonld_parsed = 0;
  r.jsonld_error = null;
  r.has_geocoordinates = false;
  for (const sm of html.matchAll(
    /<script[^>]*type=["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi
  )) {
    try {
      const data = JSON.parse(sm[1]);
      r.jsonld_parsed++;
      if (findType(data, 'GeoCoordinates')) r.has_geocoordinates = true;
    } catch (e) {
      r.jsonld_error = e.message;
    }
  }

  r.internal_links = 0;
  const hrefs = [];
  for (const am of html.matchAll(/<a\b[^>]*\shref=["']([^"']+)["']/gi)) hrefs.push(am[1]);
  r.total_links = hrefs.length;
  for (const href of hrefs) {
    if (/^\/(?!\/)/.test(href) && !ASSET_EXT.test(href)) r.internal_links++;
  }

  r.unresolved_placeholders = (html.match(/\{\{\s*[A-Z0-9_]+\s*\}\}/g) || []).length;
  return r;
}

async function callFn(mod, slug, kind) {
  const base = kind === 'api' ? '/api/wreck/' : '/wreck/';
  const url = `https://wrechship.pages.dev${base}${encodeURIComponent(slug)}`;
  const ctx = {
    request: new Request(url),
    params: { slug },
    env,
    data: {},
    next: async () => new Response(null, { status: 404 }),
  };
  const fn = mod.onRequestGet || mod.onRequest || mod.default;
  if (typeof fn !== 'function') throw new Error('no onRequestGet/onRequest/default export');
  return fn(ctx);
}

/**
 * Security-mode variant: params.slug is the RAW (not pre-encoded) value and the
 * mocked URL carries the raw slug appended, so functions exercise their own
 * decodeURIComponent path on malformed sequences (%ZZ, '%', 'wreck%', '%E0%A4%A').
 */
async function callFnRaw(mod, rawSlug, kind) {
  const base = kind === 'api' ? '/api/wreck/' : '/wreck/';
  const url = `https://wrechship.pages.dev${base}${rawSlug}`;
  const ctx = {
    request: new Request(url),
    params: { slug: rawSlug },
    env,
    data: {},
    next: async () => new Response(null, { status: 404 }),
  };
  const fn = mod.onRequestGet || mod.onRequest || mod.default;
  if (typeof fn !== 'function') throw new Error('no onRequestGet/onRequest/default export');
  return fn(ctx);
}

// ---------------------------------------------------------------- security --

/** Resolve a slug (through the alias map) to its true record name from dist/. */
function secWreckName(slug) {
  try {
    const idx = JSON.parse(readFileSync(join(DIST, 'data/shards/index.json'), 'utf8'));
    const target = (idx.aliases && idx.aliases[slug]) || slug;
    const ref = idx.slugs && idx.slugs[target];
    if (!ref) return { name: null, target };
    const shard = JSON.parse(readFileSync(join(DIST, 'data/shards', `wrecks-${ref[0]}.json`), 'utf8'));
    return { name: (shard[ref[1]] && shard[ref[1]].name) || null, target };
  } catch {
    return { name: null, target: slug };
  }
}

/** JSON.parse every data-attributes='…' value (after HTML-unescaping). */
function secDataAttributes(html) {
  const out = { total: 0, parsed: 0, failures: 0, first_error: null, ok: false };
  for (const m of html.matchAll(/data-attributes='([^']*)'/g)) {
    out.total++;
    try {
      JSON.parse(unescapeHtml(m[1]));
      out.parsed++;
    } catch (e) {
      out.failures++;
      if (!out.first_error) out.first_error = e.message;
    }
  }
  out.ok = out.total > 0 && out.failures === 0;
  return out;
}

/**
 * aria-label="…" audit: any raw '"' inside the value breaks out of the
 * attribute. DOM-less detection: within each tag carrying aria-label=", strip
 * every well-formed name="…" / name='…' attribute; any '"' left over means a
 * quote breakout inside (or adjacent to) the aria-label attribute.
 */
function secAriaLabels(html) {
  const problems = [];
  for (const tm of html.matchAll(/<[a-zA-Z][^>]*>/g)) {
    const tag = tm[0];
    if (!/\saria-label="/.test(tag)) continue;
    const cleaned = tag.replace(/[^\s=]+=(?:"[^"]*"|'[^']*')/g, '');
    if (cleaned.includes('"')) {
      problems.push({ tag: tag.slice(0, 140), reason: 'raw quote breakout inside aria-label attribute' });
    }
  }
  return { ok: problems.length === 0, problems: problems.slice(0, 5) };
}

/**
 * Extract the LAST inline <script> containing 'wreck_name' (skipping ld+json),
 * strip a document-listener wrapper if present, then syntax-check the body via
 * `new Function(body)`. Records 'skipped' if the Function constructor is
 * unavailable in the runtime.
 */
function secGtagScript(html) {
  const out = { script_found: false, parses: null, error: null, note: null };
  let last = null;
  for (const sm of html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/gi)) {
    if (/type\s*=\s*["']application\/ld\+json/i.test(sm[1])) continue;
    if (sm[2].includes('wreck_name')) last = sm[2];
  }
  if (last === null) return out;
  out.script_found = true;
  let body = last;
  const wm = body.match(
    /document\.addEventListener\(\s*["']DOMContentLoaded["']\s*,\s*function\s*\([^)]*\)\s*\{([\s\S]*)\}\s*\)\s*;?\s*$/
  );
  if (wm) body = wm[1];
  let FnCtor = null;
  try { FnCtor = Function; } catch { /* inaccessible */ }
  if (typeof FnCtor !== 'function') {
    out.parses = 'skipped';
    out.note = 'Function constructor inaccessible';
    return out;
  }
  try {
    new FnCtor(body);
    out.parses = true;
  } catch (e) {
    if (e instanceof SyntaxError) {
      out.parses = false;
      out.error = e.message;
    } else {
      out.parses = 'skipped';
      out.note = e.message;
    }
  }
  return out;
}

/** Probe one raw slug against a function module: status or thrown error. */
async function secRawSlugProbe(mod, rawSlug, kind) {
  const probe = {};
  if (!mod) return { skipped: 'module not loaded' };
  try {
    const res = await callFnRaw(mod, rawSlug, kind);
    probe.status = res.status;
    probe.exception = false;
    probe.urierror_leaks = false;
  } catch (e) {
    probe.status = null;
    probe.exception = true;
    probe.error = String((e && e.message) || e);
    probe.urierror_leaks = (e instanceof URIError) ||
      /URIError/i.test(String((e && e.name) || '') + String((e && e.message) || ''));
  }
  return probe;
}

/** Record presence of security headers on one response. */
async function secHeaderProbe(mod, slug, kind) {
  const probe = { status: null, content_security_policy: false, x_content_type_options: false };
  if (!mod) return { skipped: 'module not loaded' };
  try {
    const res = await callFn(mod, slug, kind);
    probe.status = res.status;
    probe.content_security_policy = !!res.headers.get('content-security-policy');
    probe.x_content_type_options = !!res.headers.get('x-content-type-options');
  } catch (e) {
    probe.error = String((e && e.message) || e);
  }
  return probe;
}

/** Full --security suite (SECURITY_REMEDIATION_SPEC P10 items 1-5). */
async function runSecurityTests(rendererMod, apiMod) {
  const sec = {
    raw_slugs: [],
    quote_records: [],
    alias_canonical: null,
    export_formats: [],
    headers: null,
    expectation_summary: {},
  };

  // 1. Raw malformed slugs (renderer + API must 404 post-patch, never throw)
  for (const raw of SEC_RAW_SLUGS) {
    sec.raw_slugs.push({
      slug: raw,
      renderer: await secRawSlugProbe(rendererMod, raw, 'page'),
      api: await secRawSlugProbe(apiMod, raw, 'api'),
    });
  }

  // 2. Quote-bearing records
  for (const slug of SEC_QUOTE_SLUGS) {
    const { name } = secWreckName(slug);
    const rec = { slug, name, status: null, checks: null, error: null };
    try {
      const res = await callFn(rendererMod, slug, 'page');
      rec.status = res.status;
      const html = await res.text();
      const base = checkHtml(html, name, slug);
      const da = secDataAttributes(html);
      const gtag = secGtagScript(html);
      const aria = secAriaLabels(html);
      const tm = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
      const titleRaw = tm ? tm[1].trim() : null;
      rec.checks = {
        data_attributes: da,
        data_attributes_json_ok: da.ok,
        gtag,
        gtag_parses: gtag.parses === true,
        aria_label_ok: aria.ok,
        aria_label_problems: aria.problems,
        jsonld_parsed: base.jsonld_parsed,
        jsonld_error: base.jsonld_error,
        jsonld_parses: base.jsonld_parsed > 0 && !base.jsonld_error,
        title_raw: titleRaw,
        title_unescaped: base.title,
        title_contains_unescaped_name: !!(base.title && name && base.title.includes(name)),
      };
    } catch (e) {
      rec.error = String((e && e.message) || e);
    }
    sec.quote_records.push(rec);
  }

  // 3. Alias canonical (renderer + API must agree on the resolved target)
  const aliasOut = {
    requested: SEC_ALIAS.requested,
    expected_canonical: `https://wrechship.pages.dev/wreck/${SEC_ALIAS.target}/`,
  };
  try {
    const res = await callFn(rendererMod, SEC_ALIAS.requested, 'page');
    aliasOut.renderer_status = res.status;
    const html = await res.text();
    const cm = html.match(/<link[^>]*rel=["']canonical["'][^>]*>/i);
    const hm = cm ? cm[0].match(/href=["']([^"']+)["']/i) : null;
    aliasOut.renderer_canonical = hm ? hm[1] : null;
  } catch (e) {
    aliasOut.renderer_error = String((e && e.message) || e);
  }
  try {
    const res = await callFn(apiMod, SEC_ALIAS.requested, 'api');
    aliasOut.api_status = res.status;
    const body = await res.json();
    aliasOut.api_canonicalUrl = (body && body.properties && body.properties.canonicalUrl) || null;
    aliasOut.api_slug = (body && body.properties && body.properties.slug) || null;
  } catch (e) {
    aliasOut.api_error = String((e && e.message) || e);
  }
  aliasOut.renderer_ok = aliasOut.renderer_canonical === aliasOut.expected_canonical;
  aliasOut.api_ok = aliasOut.api_canonicalUrl === aliasOut.expected_canonical;
  sec.alias_canonical = aliasOut;

  // 4. Export formats (.json/.csv/.kml/.gpx on a real slug + an alias)
  for (const slug of SEC_EXPORT_SLUGS) {
    for (const fmt of SEC_EXPORT_FMTS) {
      const entry = { slug, format: fmt };
      try {
        const res = await callFnRaw(apiMod, `${slug}.${fmt}`, 'api');
        entry.status = res.status;
        entry.ct = res.headers.get('content-type');
        const text = await res.text();
        entry.head = text.slice(0, SEC_EXPORT_HEAD[fmt] || 60);
        if (fmt === 'json') {
          try {
            const b = JSON.parse(text);
            entry.json_type = b && b.type;
            entry.json_canonicalUrl = (b && b.properties && b.properties.canonicalUrl) || null;
            entry.json_slug = (b && b.properties && b.properties.slug) || null;
          } catch (e) {
            entry.json_parse_error = e.message;
          }
        }
      } catch (e) {
        entry.error = String((e && e.message) || e);
      }
      sec.export_formats.push(entry);
    }
  }

  // 5. Security headers on one renderer + one API response
  sec.headers = {
    renderer: await secHeaderProbe(rendererMod, 'titanic', 'page'),
    api: await secHeaderProbe(apiMod, 'titanic', 'api'),
  };

  // Convenience rollup of the spec's post-patch expectations
  const both = (arr, f) => arr.every((x) => f(x));
  sec.expectation_summary = {
    raw_slugs_no_exception: both(sec.raw_slugs, (r) =>
      (!r.renderer || r.renderer.exception === false || !!r.renderer.skipped) &&
      (!r.api || r.api.exception === false || !!r.api.skipped)),
    raw_slugs_renderer_404: both(sec.raw_slugs, (r) => !!(r.renderer && r.renderer.status === 404)),
    raw_slugs_api_404: both(sec.raw_slugs, (r) => !!(r.api && r.api.status === 404)),
    no_urierror_leaks: both(sec.raw_slugs, (r) =>
      (!r.renderer || !r.renderer.urierror_leaks) && (!r.api || !r.api.urierror_leaks)),
    quote_data_attributes_ok: both(sec.quote_records, (q) => !!(q.checks && q.checks.data_attributes_json_ok)),
    quote_gtag_parses: both(sec.quote_records, (q) => !!(q.checks && q.checks.gtag_parses)),
    quote_aria_ok: both(sec.quote_records, (q) => !!(q.checks && q.checks.aria_label_ok)),
    quote_jsonld_ok: both(sec.quote_records, (q) => !!(q.checks && q.checks.jsonld_parses)),
    alias_canonical_ok: !!(sec.alias_canonical && sec.alias_canonical.renderer_ok && sec.alias_canonical.api_ok),
    exports_all_200: both(sec.export_formats, (e) => e.status === 200),
    headers_present: !!(sec.headers && sec.headers.renderer &&
      sec.headers.renderer.content_security_policy && sec.headers.renderer.x_content_type_options &&
      sec.headers.api && sec.headers.api.content_security_policy && sec.headers.api.x_content_type_options),
  };
  return sec;
}

async function main() {
  // '--security' may appear in any position; positional args keep their order.
  const posArgs = process.argv.slice(2).filter((a) => a !== '--security');
  const slugs = (posArgs[0] || '').split(',').map((s) => s.trim()).filter(Boolean);
  let names = {};
  try { names = JSON.parse(readFileSync(posArgs[1], 'utf8')); } catch { /* optional */ }
  if (posArgs[2]) DIST = resolve(posArgs[2]);
  let rendererMod = null;
  let apiMod = null;

  // ---- renderer ----------------------------------------------------------
  try {
    const mod = await import(pathToFileURL(join(ROOT, 'functions/wreck/[slug].js')).href);
    rendererMod = mod;
    summary.renderer.module_found = true;
    for (const slug of slugs) {
      const out = { slug };
      try {
        const res = await callFn(mod, slug, 'page');
        out.status = res.status;
        const html = await res.text();
        out.bytes = html.length;
        out.is_html = /<html[\s>]/i.test(html);
        Object.assign(out, checkHtml(html, names[slug] || null, slug));
      } catch (e) {
        out.error = e.message;
      }
      summary.renderer.results.push(out);
    }
    // bogus slug -> expect 404
    try {
      const res = await callFn(mod, 'not-a-real-wreck-xyz-9137', 'page');
      const text = await res.text();
      summary.renderer.bogus = {
        status: res.status,
        is_html: /<html[\s>]/i.test(text),
        mentions_wrecks_dir: /href=["'][^"']*\/wrecks\/?["']/.test(text),
      };
    } catch (e) {
      summary.renderer.bogus = { error: e.message };
    }
  } catch (e) {
    summary.renderer.import_error = e.message;
  }

  // ---- geojson API -------------------------------------------------------
  try {
    const mod = await import(pathToFileURL(join(ROOT, 'functions/api/wreck/[slug].js')).href);
    apiMod = mod;
    summary.geojson.module_found = true;
    for (const slug of slugs) {
      const out = { slug };
      try {
        const res = await callFn(mod, slug, 'api');
        out.status = res.status;
        out.cors = res.headers.get('access-control-allow-origin');
        out.ct = res.headers.get('content-type');
        const body = await res.json();
        out.type = body.type;
        out.geometry_type = body?.geometry?.type;
        out.coordinates = body?.geometry?.coordinates ?? null;
        out.properties_keys = body?.properties ? Object.keys(body.properties).length : 0;
        if (SECURITY) {
          out.canonicalUrl = body?.properties?.canonicalUrl ?? null;
          out.slug = body?.properties?.slug ?? null;
        }
      } catch (e) {
        out.error = e.message;
      }
      summary.geojson.results.push(out);
    }
    try {
      const res = await callFn(mod, 'not-a-real-wreck-xyz-9137', 'api');
      let body = null;
      try { body = await res.json(); } catch { /* not json */ }
      summary.geojson.bogus = { status: res.status, is_json: body !== null };
    } catch (e) {
      summary.geojson.bogus = { error: e.message };
    }
  } catch (e) {
    summary.geojson.import_error = e.message;
  }

  // ---- security mode (additive; default output shape unchanged) ----------
  if (SECURITY) {
    try {
      summary.security = await runSecurityTests(rendererMod, apiMod);
    } catch (e) {
      summary.security = { error: e.stack || String((e && e.message) || e) };
    }
  }

  process.stdout.write(JSON.stringify(summary));
}

main().catch((e) => {
  summary.harness_ok = false;
  summary.fatal = e.stack || e.message;
  process.stdout.write(JSON.stringify(summary));
});
