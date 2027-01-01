import { readFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import assert from 'node:assert/strict';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');

function read(rel) {
  return readFileSync(path.join(ROOT, rel), 'utf8');
}

test('map.js stays a classic script widget under the security law', () => {
  const src = read('embeds/map.js');
  assert.equal(/\beval\s*\(/.test(src), false);
  assert.equal(/\bnew Function\b/.test(src), false);
  assert.equal(/createElement\(\s*['"]iframe['"]\s*\)/i.test(src), false);
  assert.equal(/<iframe/i.test(src), false);
  assert.equal(/openstreetmap|mapbox|googleapis|tile\./i.test(src), false);
  assert.equal(src.includes('innerHTML'), false);
  assert.match(src, /credentials:\s*'omit'/);
  assert.match(src, /\/data\/expansion\/index\.json/);
  const gz = gzipSync(Buffer.from(src), { level: 9 });
  assert.ok(gz.length <= 20 * 1024, `map.js gzip ${gz.length} exceeds 20 KB`);
});

test('wreck-card.js fetches the real API and never treats missing casualties as zero', () => {
  const src = read('embeds/wreck-card.js');
  assert.match(src, /\/api\/wreck\/'\s*\+\s*encodeURIComponent\(slug\)\s*\+\s*'\.json/);
  assert.equal(src.includes('/api/wrecks/'), false);
  assert.equal(/\beval\s*\(/.test(src), false);
  assert.equal(src.includes('innerHTML'), false);
  assert.match(src, /Unknown/);
  assert.match(src, /\.rel\s*=\s*'noopener'/);
});

test('coastline file is public-domain Natural Earth and within 250 KB', () => {
  const buf = readFileSync(path.join(ROOT, 'data/expansion/ne-110m-coastline.json'));
  assert.ok(buf.length <= 250 * 1024, `coastline ${buf.length} exceeds 250 KB`);
  const doc = JSON.parse(buf.toString('utf8'));
  assert.equal(doc.license, 'public domain');
  assert.ok(Array.isArray(doc.lines) && doc.lines.length > 10);
});

test('frame denial stays in _headers', () => {
  const headers = read('_headers');
  assert.match(headers, /X-Frame-Options:\s*DENY/);
  assert.match(headers, /frame-ancestors 'none'/);
  assert.match(headers, /Access-Control-Allow-Origin:\s*\*/);
});

test('shipwreck-map keeps canonical and existing SEO copy', () => {
  const html = read('shipwreck-map/index.html');
  assert.match(html, /rel="canonical" href="https:\/\/www.wreckship.me\/shipwreck-map\/"/);
  assert.match(html, /Interactive Shipwreck Map: 3D Globe of Documented Wrecks/);
  assert.match(html, /Launch the interactive 3D shipwreck map/);
  assert.match(html, /id="wreck-map-canvas"/);
  assert.match(html, /Embed this map/);
});
