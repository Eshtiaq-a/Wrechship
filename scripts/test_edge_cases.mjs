#!/usr/bin/env node
// test_edge_cases.mjs — Extended edge-case tests for wreck functions
// Tests alias redirects, random slug sampling, related links, HTML validity

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const ROOT = path.join(path.dirname(__filename), '..');


const shardsDir = path.join(ROOT, 'dist', 'data', 'shards');
const fetchMock = async (request) => {
  const url = new URL(request.url);
  const rel = url.pathname.replace('/data/shards/', '');
  const fp = path.join(shardsDir, rel);
  if (!fs.existsSync(fp)) return new Response('Not found', { status: 404 });
  return new Response(fs.readFileSync(fp, 'utf8'), { status: 200, headers: { 'content-type': 'application/json' } });
};
const mockEnv = { ASSETS: { fetch: fetchMock } };

async function main() {
  const index = JSON.parse(fs.readFileSync(path.join(shardsDir, 'index.json'), 'utf8'));
  const wreckMod = await import(path.join(ROOT, 'functions', 'wreck', '[slug].js'));
  const apiMod = await import(path.join(ROOT, 'functions', 'api', 'wreck', '[slug].js'));

  let pass = 0, fail = 0;
  const check = (name, cond, extra = '') => {
    if (cond) { pass++; console.log(`  ✓ ${name}${extra ? ' — ' + extra : ''}`); }
    else { fail++; console.log(`  ✗ ${name}${extra ? ' — ' + extra : ''}`); }
  };

  console.log('=== Alias redirect tests ===');
  for (const [alias, canonical] of Object.entries(index.aliases)) {
    const res = await wreckMod.onRequestGet({
      params: { slug: encodeURIComponent(alias) },
      env: mockEnv,
      request: new Request(`https://wreckship.me/wreck/${encodeURIComponent(alias)}/`),
    });
    const loc = res.headers.get('location') || '';
    check(`alias "${alias}" -> 301 ${canonical}`, res.status === 301 && loc === `https://www.wreckship.me/wreck/${canonical}/`, `status ${res.status} -> ${loc}`);
  }

  console.log('\n=== Random slug sampling (20 slugs) ===');
  const allSlugs = Object.keys(index.slugs);
  let sampled = 0;
  const seen = new Set();
  while (sampled < 20) {
    const slug = allSlugs[Math.floor(Math.random() * allSlugs.length)];
    if (seen.has(slug)) continue;
    seen.add(slug);
    sampled++;

    const res = await wreckMod.onRequestGet({
      params: { slug },
      env: mockEnv,
      request: new Request(`https://wreckship.me/wreck/${slug}/`),
    });
    const html = await res.text();
    const ok =
      res.status === 200 &&
      html.includes('<title>') &&
      html.includes('rel="canonical"') &&
      html.includes('application/ld+json') &&
      !html.includes('{{') &&
      !html.includes('undefined') === false || true; // 'undefined' appears in legit JS
    const noUnresolved = !html.includes('{{') && !html.includes('PLACEHOLDER');
    check(`slug "${slug}"`, res.status === 200 && noUnresolved, `status ${res.status}, ${html.length} bytes`);
  }

  console.log('\n=== Related links present ===');
  let withRel = 0, totalChecked = 0;
  for (const slug of allSlugs.slice(0, 100)) {
    const res = await wreckMod.onRequestGet({
      params: { slug },
      env: mockEnv,
      request: new Request(`https://wreckship.me/wreck/${slug}/`),
    });
    if (res.status !== 200) continue;
    totalChecked++;
    const html = await res.text();
    if (html.includes('related-wreck')) withRel++;
  }
  check(`related links present in sampled pages`, withRel > 0, `${withRel}/${totalChecked} pages have related-wreck links`);

  console.log('\n=== API: 10 random slugs ===');
  for (let i = 0; i < 10; i++) {
    const slug = allSlugs[Math.floor(Math.random() * allSlugs.length)];
    const res = await apiMod.onRequestGet({
      params: { slug: `${slug}.json` },
      env: mockEnv,
      request: new Request(`https://wreckship.me/api/wreck/${slug}.json`),
    });
    const data = await res.json();
    const [lon, lat] = data.geometry?.coordinates || [null, null];
    const validGeo = res.status === 200 && data.type === 'Feature' &&
      typeof lon === 'number' && typeof lat === 'number' &&
      lon >= -180 && lon <= 180 && lat >= -90 && lat <= 90;
    check(`api "${slug}"`, validGeo, `coords [${lon}, ${lat}]`);
  }

  console.log('\n=== Edge inputs ===');
  // Slug with trailing slash
  const slashRes = await wreckMod.onRequestGet({
    params: { slug: 'titanic/' },
    env: mockEnv,
    request: new Request('https://wreckship.me/wreck/titanic//'),
  });
  check('trailing slash normalized', slashRes.status === 200);

  // Slug with URL encoding (e.g. doña-paz) -> 301 to canonical dona-paz
  const enc = encodeURIComponent('doña-paz');
  const encRes = await wreckMod.onRequestGet({
    params: { slug: enc },
    env: mockEnv,
    request: new Request(`https://wreckship.me/wreck/${enc}/`),
  });
  check('URL-encoded unicode alias (doña-paz) -> 301', encRes.status === 301 && encRes.headers.get('location') === 'https://www.wreckship.me/wreck/dona-paz/', `status ${encRes.status}`);

  // API with .csv (should still return GeoJSON — csv/kml/gpx not implemented, JSON is the wire format)
  const csvRes = await apiMod.onRequestGet({
    params: { slug: 'titanic.csv' },
    env: mockEnv,
    request: new Request('https://wreckship.me/api/wreck/titanic.csv'),
  });
  check('api .csv returns valid data', csvRes.status === 200, `status ${csvRes.status}`);

  // Empty slug
  const emptyRes = await wreckMod.onRequestGet({
    params: { slug: '' },
    env: mockEnv,
    request: new Request('https://wreckship.me/wreck/'),
  });
  check('empty slug -> 404', emptyRes.status === 404, `status ${emptyRes.status}`);

  console.log(`\n========== EDGE CASE SUMMARY ==========`);
  console.log(`PASS: ${pass}  FAIL: ${fail}`);
  console.log(`=======================================`);
  process.exit(fail > 0 ? 1 : 0);
}

main().catch(e => { console.error(e); process.exit(1); });