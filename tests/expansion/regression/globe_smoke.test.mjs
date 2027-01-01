#!/usr/bin/env node
/**
 * Headless Chrome globe regression gate.
 * Serves built dist/, loads /globe/ and hub routes, fails on console errors,
 * missing/blank WebGL canvas, or unloaded wreck markers.
 *
 * Usage: node tests/expansion/regression/globe_smoke.test.mjs [distDir]
 */
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { createReadStream, existsSync, mkdtempSync, readFileSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { inflateSync } from 'node:zlib';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const DIST = path.resolve(process.argv[2] || path.join(ROOT, 'dist'));
const CHROME = process.env.CHROME_PATH || '/usr/local/bin/google-chrome';
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.woff2': 'font/woff2',
  '.ico': 'image/x-icon',
  '.txt': 'text/plain; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
};

function fail(msg) {
  console.error('FAIL', msg);
  process.exitCode = 1;
}

function contentType(file) {
  return MIME[path.extname(file).toLowerCase()] || 'application/octet-stream';
}

function resolveFile(urlPath) {
  const clean = decodeURIComponent((urlPath || '/').split('?')[0]);
  let rel = clean.replace(/^\/+/, '');
  if (!rel || rel.endsWith('/')) rel = path.join(rel, 'index.html');
  const abs = path.normalize(path.join(DIST, rel));
  if (!abs.startsWith(DIST)) return null;
  if (existsSync(abs) && statSync(abs).isFile()) return abs;
  const asDir = path.join(abs, 'index.html');
  if (existsSync(asDir) && statSync(asDir).isFile()) return asDir;
  return null;
}

function startServer() {
  return new Promise((resolve, reject) => {
    const server = createServer((req, res) => {
      const file = resolveFile(req.url || '/');
      if (!file) {
        res.writeHead(404);
        res.end('not found');
        return;
      }
      res.writeHead(200, { 'content-type': contentType(file) });
      createReadStream(file).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({ server, origin: `http://127.0.0.1:${port}` });
    });
    server.on('error', reject);
  });
}

function waitPort(url, ms) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    const tick = async () => {
      try {
        const res = await fetch(url);
        if (res.ok) return resolve(await res.json());
      } catch {}
      if (Date.now() - start > ms) return reject(new Error(`timeout waiting for ${url}`));
      setTimeout(tick, 100);
    };
    tick();
  });
}

function decodePng(buf) {
  if (buf.subarray(0, 8).toString('hex') !== '89504e470d0a1a0a') throw new Error('not a png');
  let off = 8;
  let width = 0;
  let height = 0;
  let bitDepth = 0;
  let colorType = 0;
  const idat = [];
  while (off + 8 <= buf.length) {
    const len = buf.readUInt32BE(off);
    const type = buf.subarray(off + 4, off + 8).toString('ascii');
    const data = buf.subarray(off + 8, off + 8 + len);
    if (type === 'IHDR') {
      width = data.readUInt32BE(0);
      height = data.readUInt32BE(4);
      bitDepth = data[8];
      colorType = data[9];
    } else if (type === 'IDAT') idat.push(data);
    else if (type === 'IEND') break;
    off += 12 + len;
  }
  if (bitDepth !== 8 || (colorType !== 2 && colorType !== 6)) {
    throw new Error(`unsupported png ${bitDepth}/${colorType}`);
  }
  const bpp = colorType === 6 ? 4 : 3;
  const raw = inflateSync(Buffer.concat(idat));
  const stride = width * bpp;
  const pixels = Buffer.alloc(height * stride);
  let src = 0;
  for (let y = 0; y < height; y++) {
    const filter = raw[src++];
    const row = raw.subarray(src, src + stride);
    src += stride;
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
      } else if (filter !== 0) throw new Error(`png filter ${filter}`);
      pixels[dest + x] = val;
    }
  }
  return { width, height, bpp, pixels };
}

function sampleNonBlank(png) {
  const { width, height, bpp, pixels } = png;
  const points = [];
  for (const fy of [0.35, 0.5, 0.65]) {
    for (const fx of [0.35, 0.5, 0.65]) {
      const x = Math.min(width - 1, Math.floor(width * fx));
      const y = Math.min(height - 1, Math.floor(height * fy));
      const i = (y * width + x) * bpp;
      points.push([pixels[i], pixels[i + 1], pixels[i + 2]]);
    }
  }
  const uniq = new Set(points.map((p) => p.join(',')));
  const lit = points.filter((p) => p[0] + p[1] + p[2] > 24).length;
  return { uniq: uniq.size, lit, points };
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

async function withPage(cdp, url, fn) {
  const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
  const errors = [];
  const onEvent = (msg) => {
    if (msg.sessionId && msg.sessionId !== sessionId) return;
    if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
      errors.push((msg.params.args || []).map((a) => a.value ?? a.description).join(' '));
    } else if (msg.method === 'Runtime.exceptionThrown') {
      const d = msg.params.exceptionDetails || {};
      errors.push(d.exception?.description || d.text || 'exception');
    } else if (msg.method === 'Log.entryAdded' && msg.params.entry?.level === 'error') {
      errors.push(msg.params.entry.text);
    }
  };
  cdp.listeners.push(onEvent);
  await cdp.send('Runtime.enable', {}, sessionId);
  await cdp.send('Page.enable', {}, sessionId);
  await cdp.send('Log.enable', {}, sessionId);
  await cdp.send('Page.navigate', { url }, sessionId);
  try {
    return await fn({ sessionId, errors });
  } finally {
    cdp.listeners = cdp.listeners.filter((fn) => fn !== onEvent);
    await cdp.send('Target.closeTarget', { targetId }).catch(() => {});
  }
}

async function evalJson(cdp, sessionId, expression) {
  const r = await cdp.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }, sessionId);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.text || 'evaluate failed');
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

async function main() {
  if (!existsSync(path.join(DIST, 'globe', 'index.html'))) {
    fail(`missing ${path.join(DIST, 'globe', 'index.html')} — run npm run build first`);
    return;
  }
  if (!existsSync(CHROME)) {
    fail(`missing Chrome at ${CHROME}`);
    return;
  }

  const { server, origin } = await startServer();
  const userData = mkdtempSync(path.join(tmpdir(), 'globe-smoke-'));
  const chrome = spawn(CHROME, [
    '--headless=new',
    '--no-sandbox',
    '--disable-dev-shm-usage',
    '--use-gl=angle',
    '--use-angle=swiftshader-webgl',
    '--enable-unsafe-swiftshader',
    '--enable-webgl',
    '--ignore-gpu-blocklist',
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

  let cdp;
  try {
    await portReady;
    const ver = await waitPort(`http://127.0.0.1:${port}/json/version`, 5000);
    const ws = new WebSocket(ver.webSocketDebuggerUrl);
    await new Promise((res, rej) => {
      ws.onopen = res;
      ws.onerror = rej;
    });
    cdp = new Cdp(ws);

    await withPage(cdp, `${origin}/globe/`, async ({ sessionId, errors }) => {
      const state = await waitFor(cdp, sessionId, `(() => {
        const canvas = document.getElementById('globeCanvas');
        const n = (window.INCIDENTS_CLEAN || []).length;
        const markers = window.globeGroup
          ? window.globeGroup.children.filter((c) => c.userData && c.userData.isMarkers).length
          : 0;
        if (!canvas || n < 20000 || markers < 1) return null;
        const gl = canvas.getContext('webgl') || canvas.getContext('webgl2') || canvas.getContext('experimental-webgl');
        return { n, markers, w: canvas.width, h: canvas.height, webgl: !!gl };
      })()`, 30000);
      if (!state.webgl) fail('/globe/ canvas is not WebGL');
      if (!(state.w > 0 && state.h > 0)) fail('/globe/ canvas has zero size');
      await new Promise((r) => setTimeout(r, 800));
      const shot = await cdp.send('Page.captureScreenshot', { format: 'png' }, sessionId);
      const sample = sampleNonBlank(decodePng(Buffer.from(shot.data, 'base64')));
      if (sample.uniq < 2 || sample.lit < 3) {
        fail(`/globe/ canvas looks blank (uniq=${sample.uniq} lit=${sample.lit})`);
      }
      if (errors.length) fail(`/globe/ console errors: ${errors.join(' | ')}`);
      else console.log(`PASS /globe/ n=${state.n} markers=${state.markers} canvas=${state.w}x${state.h} uniq=${sample.uniq} lit=${sample.lit}`);
    });

    const hubs = [
      ['/', 'Wreckship'],
      ['/wreck/titanic/', 'Titanic'],
      ['/explore/', 'Explore'],
      ['/deadliest/', 'Deadliest'],
    ];
    for (const [route, needle] of hubs) {
      await withPage(cdp, `${origin}${route}`, async ({ sessionId, errors }) => {
        const info = await waitFor(cdp, sessionId, `(() => {
          const title = document.title || '';
          const text = (document.body && document.body.innerText) || '';
          if (document.readyState !== 'complete' || text.trim().length < 40) return null;
          return { title, len: text.trim().length, hit: (title + ' ' + text).includes(${JSON.stringify(needle)}) };
        })()`, 15000);
        if (!info.hit) fail(`${route} missing ${needle}`);
        if (errors.length) fail(`${route} console errors: ${errors.join(' | ')}`);
        else console.log(`PASS ${route} title=${info.title.slice(0, 60)} chars=${info.len}`);
      });
    }
  } catch (err) {
    fail(err.stack || err.message);
  } finally {
    try { cdp?.ws.close(); } catch {}
    chrome.kill('SIGKILL');
    server.close();
  }

  if (process.exitCode) {
    console.error('GLOBE SMOKE GATE FAILED');
    process.exit(1);
  }
  console.log('GLOBE SMOKE GATE PASSED');
}

await main();
