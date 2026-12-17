#!/usr/bin/env node
/**
 * render_harness.mjs — smoke-renders Cloudflare Pages Functions with a mocked
 * env.ASSETS binding that reads dist/ from disk. Used by tests/verify_step1.py.
 *
 * Usage: node tests/render_harness.mjs <slug1,slug2,...> [slug-name-json-path] [dist-path]
 * Emits a JSON summary on stdout. Exit code is always 0 unless the harness
 * itself crashes; Python interprets the JSON.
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

async function main() {
  const slugs = (process.argv[2] || '').split(',').map((s) => s.trim()).filter(Boolean);
  let names = {};
  try { names = JSON.parse(readFileSync(process.argv[3], 'utf8')); } catch { /* optional */ }
  if (process.argv[4]) DIST = resolve(process.argv[4]);

  // ---- renderer ----------------------------------------------------------
  try {
    const mod = await import(pathToFileURL(join(ROOT, 'functions/wreck/[slug].js')).href);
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

  process.stdout.write(JSON.stringify(summary));
}

main().catch((e) => {
  summary.harness_ok = false;
  summary.fatal = e.stack || e.message;
  process.stdout.write(JSON.stringify(summary));
});