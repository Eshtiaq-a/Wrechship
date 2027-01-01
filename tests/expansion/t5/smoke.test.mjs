import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { createReadStream, existsSync, mkdirSync, mkdtempSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { inflateSync } from 'node:zlib';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import assert from 'node:assert/strict';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const DIST = path.join(ROOT, 'dist');
const CHROME = process.env.CHROME_PATH || '/usr/local/bin/google-chrome';
const ARTIFACTS = '/opt/cursor/artifacts/t5';
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.woff2': 'font/woff2',
  '.ico': 'image/x-icon',
};

function contentType(file) {
  return MIME[path.extname(file).toLowerCase()] || 'application/octet-stream';
}

function resolveFile(root, urlPath) {
  const clean = decodeURIComponent((urlPath || '/').split('?')[0]);
  let rel = clean.replace(/^\/+/, '');
  if (!rel || rel.endsWith('/')) rel = path.join(rel, 'index.html');
  const abs = path.normalize(path.join(root, rel));
  if (!abs.startsWith(root)) return null;
  if (existsSync(abs) && statSync(abs).isFile()) return abs;
  const asDir = path.join(abs, 'index.html');
  if (existsSync(asDir) && statSync(asDir).isFile()) return asDir;
  return null;
}

function corsHeaders(urlPath) {
  if (urlPath.startsWith('/data/expansion/') || urlPath.startsWith('/api/wreck/')) {
    return { 'access-control-allow-origin': '*' };
  }
  return {};
}

function lookupWreck(slug) {
  const index = JSON.parse(readFileSync(path.join(DIST, 'data/shards/index.json'), 'utf8'));
  const lookupSlug = (index.aliases && index.aliases[slug]) || slug;
  const lookup = index.slugs[lookupSlug];
  if (!lookup) return null;
  const [shardId, recordIndex] = lookup;
  const shard = JSON.parse(readFileSync(path.join(DIST, `data/shards/wrecks-${shardId}.json`), 'utf8'));
  return shard[recordIndex] || null;
}

function startDistServer() {
  return new Promise((resolve, reject) => {
    const server = createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
      const api = urlPath.match(/^\/api\/wreck\/([^/]+)\.json$/);
      if (api) {
        const wreck = lookupWreck(api[1].replace(/\.json$/, ''));
        if (!wreck) {
          res.writeHead(404, { 'content-type': 'application/json', ...corsHeaders(urlPath) });
          res.end(JSON.stringify({ error: 'Wreck not found' }));
          return;
        }
        const feature = {
          type: 'Feature',
          properties: {
            name: wreck.name,
            slug: wreck.slug || api[1],
            date: wreck.date,
            category: wreck.cls,
            bodyOfWater: wreck.sea,
            casualties: wreck.deaths == null ? null : wreck.deaths,
            precision: wreck.precision,
            canonicalUrl: `https://www.wreckship.me/wreck/${wreck.slug || api[1]}/`,
          },
        };
        res.writeHead(200, { 'content-type': 'application/geo+json', ...corsHeaders(urlPath) });
        res.end(JSON.stringify(feature));
        return;
      }
      const file = resolveFile(DIST, req.url || '/');
      if (!file) {
        res.writeHead(404);
        res.end('not found');
        return;
      }
      res.writeHead(200, { 'content-type': contentType(file), ...corsHeaders(urlPath) });
      createReadStream(file).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => resolve({ server, origin: `http://127.0.0.1:${server.address().port}` }));
    server.on('error', reject);
  });
}

function startThirdParty(mapOrigin) {
  return new Promise((resolve, reject) => {
    const html = `<!DOCTYPE html><html><body>
      <h1>Third party host</h1>
      <div data-wreckship-map data-height="360" data-theme="dark" data-cls="ferry"></div>
      <script src="${mapOrigin}/embeds/map.js"></script>
    </body></html>`;
    const server = createServer((req, res) => {
      res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' });
      res.end(html);
    });
    server.listen(0, '127.0.0.1', () => resolve({ server, origin: `http://127.0.0.1:${server.address().port}` }));
    server.on('error', reject);
  });
}

function decodePng(buf) {
  let off = 8;
  let width = 0;
  let height = 0;
  let colorType = 0;
  const idat = [];
  while (off + 8 <= buf.length) {
    const len = buf.readUInt32BE(off);
    const type = buf.subarray(off + 4, off + 8).toString('ascii');
    const data = buf.subarray(off + 8, off + 8 + len);
    if (type === 'IHDR') {
      width = data.readUInt32BE(0);
      height = data.readUInt32BE(4);
      colorType = data[9];
    } else if (type === 'IDAT') idat.push(data);
    else if (type === 'IEND') break;
    off += 12 + len;
  }
  const bpp = colorType === 6 ? 4 : 3;
  const raw = inflateSync(Buffer.concat(idat));
  const stride = width * bpp;
  const pixels = Buffer.alloc(height * stride);
  let src = 0;
  for (let y = 0; y < height; y++) {
    const filter = raw[src++];
    const row = raw.subarray(src, src + stride);
    const dest = y * stride;
    const prev = y ? pixels.subarray(dest - stride, dest) : null;
    for (let x = 0; x < stride; x++) {
      const left = x >= bpp ? pixels[dest + x - bpp] : 0;
      const up = prev ? prev[x] : 0;
      const upLeft = prev && x >= bpp ? prev[x - bpp] : 0;
      let val = row[x];
      if (filter === 1) val = (val + left) & 255;
      else if (filter === 2) val = (val + up) & 255;
      else if (filter === 3) val = (val + Math.floor((left + up) / 2)) & 255;
      else if (filter === 4) {
        const p = left + up - upLeft;
        const pa = Math.abs(p - left);
        const pb = Math.abs(p - up);
        const pc = Math.abs(p - upLeft);
        val = (val + (pa <= pb && pa <= pc ? left : pb <= pc ? up : upLeft)) & 255;
      }
      pixels[dest + x] = val;
    }
  }
  return { width, height, bpp, pixels };
}

function sampleNonBlank(png) {
  const { width, height, bpp, pixels } = png;
  const colors = new Set();
  let lit = 0;
  for (const fy of [0.3, 0.5, 0.7]) {
    for (const fx of [0.3, 0.5, 0.7]) {
      const x = Math.min(width - 1, Math.floor(width * fx));
      const y = Math.min(height - 1, Math.floor(height * fy));
      const i = (y * width + x) * bpp;
      colors.add(`${pixels[i]},${pixels[i + 1]},${pixels[i + 2]}`);
      if (pixels[i] + pixels[i + 1] + pixels[i + 2] > 24) lit += 1;
    }
  }
  return { uniq: colors.size, lit };
}

class Cdp {
  constructor(ws) {
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    this.listeners = [];
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { res, rej } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) rej(new Error(JSON.stringify(msg.error)));
        else res(msg.result);
      } else if (msg.method) {
        for (const fn of this.listeners) fn(msg);
      }
    };
  }
  send(method, params = {}, sessionId) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params, sessionId }));
    return new Promise((res, rej) => this.pending.set(id, { res, rej }));
  }
}

async function waitPort(url, ms) {
  const start = Date.now();
  while (Date.now() - start < ms) {
    try {
      const res = await fetch(url);
      if (res.ok) return await res.json();
    } catch {}
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('timeout ' + url);
}

async function withPage(cdp, url, width, height, fn) {
  const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
  const errors = [];
  const onEvent = (msg) => {
    if (msg.sessionId && msg.sessionId !== sessionId) return;
    if (msg.method === 'Runtime.consoleAPICalled' && (msg.params.type === 'error' || msg.params.type === 'warning')) {
      errors.push((msg.params.args || []).map((a) => a.value ?? a.description).join(' '));
    } else if (msg.method === 'Runtime.exceptionThrown') {
      const d = msg.params.exceptionDetails || {};
      errors.push(d.exception?.description || d.text || 'exception');
    }
  };
  cdp.listeners.push(onEvent);
  await cdp.send('Runtime.enable', {}, sessionId);
  await cdp.send('Page.enable', {}, sessionId);
  await cdp.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width <= 390 }, sessionId);
  await cdp.send('Page.navigate', { url }, sessionId);
  try {
    return await fn({ sessionId, errors });
  } finally {
    cdp.listeners = cdp.listeners.filter((listener) => listener !== onEvent);
    await cdp.send('Target.closeTarget', { targetId }).catch(() => {});
  }
}

async function evalJson(cdp, sessionId, expression) {
  const r = await cdp.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }, sessionId);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text || 'evaluate failed');
  return r.result.value;
}

async function waitFor(cdp, sessionId, expression, ms) {
  const start = Date.now();
  let last;
  while (Date.now() - start < ms) {
    last = await evalJson(cdp, sessionId, expression);
    if (last) return last;
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`timeout waiting for ${expression}: ${JSON.stringify(last)}`);
}

test('headless Chrome smoke at 1440 and 390', { timeout: 120000 }, async (t) => {
  assert.equal(existsSync(path.join(DIST, 'shipwreck-map/index.html')), true, 'run npm run build first');
  assert.equal(existsSync(path.join(DIST, 'data/expansion/index.json')), true, 'expansion index missing from dist');
  assert.equal(existsSync(CHROME), true, 'Chrome missing');
  mkdirSync(ARTIFACTS, { recursive: true });

  const dist = await startDistServer();
  const third = await startThirdParty(dist.origin);
  const userData = mkdtempSync(path.join(tmpdir(), 't5-smoke-'));
  const chrome = spawn(CHROME, [
    '--headless=new',
    '--no-sandbox',
    '--disable-dev-shm-usage',
    '--remote-debugging-port=0',
    `--user-data-dir=${userData}`,
    '--window-size=1440,900',
    'about:blank',
  ], { stdio: ['ignore', 'pipe', 'pipe'] });

  let port = 0;
  const portReady = new Promise((resolve, reject) => {
    const onData = (buf) => {
      const m = String(buf).match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//);
      if (m) {
        port = Number(m[1]);
        resolve(port);
      }
    };
    chrome.stderr.on('data', onData);
    chrome.stdout.on('data', onData);
    chrome.on('exit', (code) => reject(new Error(`chrome exited ${code}`)));
    setTimeout(() => reject(new Error('chrome debug port timeout')), 15000);
  });

  t.after(() => {
    chrome.kill('SIGKILL');
    dist.server.close();
    third.server.close();
  });

  await portReady;
  const ver = await waitPort(`http://127.0.0.1:${port}/json/version`, 5000);
  const ws = new WebSocket(ver.webSocketDebuggerUrl);
  await new Promise((res, rej) => {
    ws.onopen = res;
    ws.onerror = rej;
  });
  const cdp = new Cdp(ws);

  for (const width of [1440, 390]) {
    await withPage(cdp, `${dist.origin}/shipwreck-map/`, width, width === 390 ? 844 : 900, async ({ sessionId, errors }) => {
      const state = await waitFor(cdp, sessionId, `(() => {
        const canvas = document.getElementById('wreck-map-canvas');
        if (!canvas || canvas.dataset.ready !== '1' || canvas.width < 10) return null;
        const ctx = canvas.getContext('2d');
        const pix = ctx.getImageData(Math.floor(canvas.width/2), Math.floor(canvas.height/2), 1, 1).data;
        const sample = ctx.getImageData(0, 0, Math.min(canvas.width, 80), Math.min(canvas.height, 80)).data;
        let uniq = new Set();
        for (let i = 0; i < sample.length; i += 16) uniq.add(sample[i] + ',' + sample[i+1] + ',' + sample[i+2]);
        return { ready: canvas.dataset.ready, points: Number(canvas.dataset.points || 0), w: canvas.width, h: canvas.height, uniq: uniq.size, mid: pix[0]+pix[1]+pix[2] };
      })()`, 30000);
      assert.ok(state.points > 1000, 'map plotted too few catalogue points');
      assert.ok(state.uniq >= 2 || state.mid > 24, 'canvas pixels are blank');
      const full = await cdp.send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true }, sessionId);
      writeFileSync(path.join(ARTIFACTS, `page-${width}.png`), Buffer.from(full.data, 'base64'));
      await evalJson(cdp, sessionId, `document.getElementById('wreck-map-canvas').scrollIntoView({block:'center'})`);
      await new Promise((r) => setTimeout(r, 200));
      const box = await evalJson(cdp, sessionId, `(() => {
        const c = document.getElementById('wreck-map-canvas');
        const r = c.getBoundingClientRect();
        return { x: r.x + window.scrollX, y: r.y + window.scrollY, w: r.width, h: r.height };
      })()`);
      const shot = await cdp.send('Page.captureScreenshot', {
        format: 'png',
        captureBeyondViewport: true,
        clip: { x: Math.max(0, box.x), y: Math.max(0, box.y), width: Math.max(1, box.w), height: Math.max(1, box.h), scale: 1 },
      }, sessionId);
      const png = Buffer.from(shot.data, 'base64');
      writeFileSync(path.join(ARTIFACTS, `map-${width}.png`), png);
      assert.ok(png.length > 2000, `map screenshot too small at ${width}`);
      const frames = await evalJson(cdp, sessionId, `document.querySelectorAll('iframe').length`);
      assert.equal(frames, 0);
      assert.equal(errors.length, 0, errors.join(' | '));
    });
  }

  await withPage(cdp, `${third.origin}/`, 900, 700, async ({ sessionId, errors }) => {
    const state = await waitFor(cdp, sessionId, `(() => {
      const host = document.querySelector('[data-wreckship-map]');
      const canvas = host && host.querySelector('canvas');
      const points = host && Number(host.getAttribute('data-wreckship-points') || 0);
      if (!canvas || !points) return null;
      return { points, frames: document.querySelectorAll('iframe').length, w: canvas.width, h: canvas.height };
    })()`, 30000);
    assert.ok(state.points > 10, 'third-party embed plotted no ferry points');
    assert.equal(state.frames, 0);
    const shot = await cdp.send('Page.captureScreenshot', { format: 'png' }, sessionId);
    writeFileSync(path.join(ARTIFACTS, 'embed-third-party.png'), Buffer.from(shot.data, 'base64'));
    assert.equal(errors.length, 0, errors.join(' | '));
  });

  await withPage(cdp, `${dist.origin}/embeds/`, 900, 700, async ({ sessionId, errors }) => {
    const text = await waitFor(cdp, sessionId, `(() => {
      const card = document.querySelector('wreckship-wreck-card');
      const root = card && card.shadowRoot;
      const name = root && root.querySelector('.name');
      if (!name || !name.textContent) return null;
      return { name: name.textContent, meta: (root.querySelector('.meta') || {}).textContent || '' };
    })()`, 20000);
    assert.match(text.name, /Titanic/i);
    assert.match(text.meta, /Casualties:/);
    await evalJson(cdp, sessionId, `document.querySelector('wreckship-wreck-card').scrollIntoView({block:'center'})`);
    await new Promise((r) => setTimeout(r, 200));
    assert.equal(/Casualties:\\s*0\\b/.test(text.meta) && !/1500|1,500/.test(text.meta), false);
    const shot = await cdp.send('Page.captureScreenshot', { format: 'png' }, sessionId);
    writeFileSync(path.join(ARTIFACTS, 'wreck-card.png'), Buffer.from(shot.data, 'base64'));
    assert.equal(errors.length, 0, errors.join(' | '));
  });
});
