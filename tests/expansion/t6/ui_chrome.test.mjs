/**
 * Headless Chrome smoke for /stats/ at 1440 and 390.
 * Serves a local dist after copying the stats page (build.mjs is Integration-owned).
 */
import { describe, it, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import {
  cpSync, createReadStream, existsSync, mkdirSync, mkdtempSync, readFileSync, statSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const DIST = path.join(ROOT, 'dist');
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
  '.webp': 'image/webp',
  '.woff2': 'font/woff2',
  '.ico': 'image/x-icon',
};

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
      resolve({ server, origin: `http://127.0.0.1:${server.address().port}` });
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
        if (res.ok) return resolve();
      } catch {}
      if (Date.now() - start > ms) return reject(new Error(`timeout waiting for ${url}`));
      setTimeout(tick, 50);
    };
    tick();
  });
}

async function withChrome(fn) {
  const profile = mkdtempSync(path.join(tmpdir(), 't6-stats-'));
  const chrome = spawn(CHROME, [
    '--headless=new',
    '--disable-gpu',
    '--no-sandbox',
    '--disable-dev-shm-usage',
    `--user-data-dir=${profile}`,
    '--remote-debugging-port=0',
    'about:blank',
  ], { stdio: ['ignore', 'pipe', 'pipe'] });
  let stderr = '';
  chrome.stderr.on('data', (chunk) => { stderr += chunk; });
  const portFile = path.join(profile, 'DevToolsActivePort');
  const start = Date.now();
  while (!existsSync(portFile)) {
    if (Date.now() - start > 15000) {
      chrome.kill('SIGKILL');
      throw new Error(`Chrome did not start: ${stderr}`);
    }
    await new Promise((r) => setTimeout(r, 50));
  }
  const port = readFileSync(portFile, 'utf8').split('\n')[0].trim();
  await waitPort(`http://127.0.0.1:${port}/json/version`, 10000);
  const version = await fetch(`http://127.0.0.1:${port}/json/version`).then((r) => r.json());
  const ws = new WebSocket(version.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve);
    ws.addEventListener('error', reject);
  });
  let nextId = 0;
  const pending = new Map();
  ws.addEventListener('message', (event) => {
    const msg = JSON.parse(event.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) reject(new Error(msg.error.message));
      else resolve(msg.result);
    }
  });
  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    const id = ++nextId;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params, sessionId }));
  });
  try {
    await fn({ send, ws });
  } finally {
    try { ws.close(); } catch {}
    chrome.kill('SIGKILL');
  }
}

async function openStats(cdp, origin, width, height) {
  const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
  const errors = [];
  const onMessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.sessionId !== sessionId) return;
    if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
      errors.push(msg.params.args.map((arg) => arg.value || arg.description || '').join(' '));
    }
    if (msg.method === 'Runtime.exceptionThrown') {
      errors.push(msg.params.exceptionDetails?.text || 'exception');
    }
  };
  cdp.ws.addEventListener('message', onMessage);
  await cdp.send('Runtime.enable', {}, sessionId);
  await cdp.send('Page.enable', {}, sessionId);
  await cdp.send('Emulation.setDeviceMetricsOverride', {
    width, height, deviceScaleFactor: 1, mobile: width <= 390,
  }, sessionId);
  await cdp.send('Page.navigate', { url: `${origin}/stats/` }, sessionId);
  const ready = await waitFor(cdp, sessionId, `(() => {
    if (document.documentElement.dataset.statsReady !== 'true') return null;
    const records = document.querySelector('[data-stats-value="tile-records"]');
    const casualties = document.querySelector('[data-stats-value="tile-casualties"]');
    const summary = document.getElementById('stats-crawl-summary');
    if (!records || !casualties || !summary) return null;
    return {
      records: records.textContent,
      casualties: casualties.textContent,
      summary: summary.textContent,
      year: document.querySelector('[data-stats-value="tile-year-share"]')?.textContent || '',
      width: document.documentElement.clientWidth,
      overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      charts: document.querySelectorAll('.stats-svg').length,
      methods: document.querySelectorAll('.stats-method').length,
      unavailable: document.querySelectorAll('.wx-badge-unavailable').length,
      derived: document.querySelectorAll('.wx-badge-derived').length,
      textLink: !!document.querySelector('a[href="/discover/?deaths=text"]'),
      rangeLink: !!document.querySelector('a[href="/discover/?deaths=range"]'),
      unknownLink: !!document.querySelector('a[href="/discover/?deaths=unknown"]'),
      canonical: document.querySelector('link[rel="canonical"]')?.href || '',
    };
  })()`, 30000);
  cdp.ws.removeEventListener('message', onMessage);
  await cdp.send('Target.closeTarget', { targetId });
  return { ready, errors };
}

function waitFor(cdp, sessionId, expression, ms) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    const tick = async () => {
      try {
        const result = await cdp.send('Runtime.evaluate', {
          expression, returnByValue: true, awaitPromise: true,
        }, sessionId);
        if (result.result && result.result.value) return resolve(result.result.value);
      } catch {}
      if (Date.now() - start > ms) return reject(new Error('timeout waiting for stats page'));
      setTimeout(tick, 100);
    };
    tick();
  });
}

describe('T6 stats Chrome smoke', () => {
  let server;
  let origin;
  let summary;

  before(async () => {
    assert.ok(existsSync(DIST), 'dist/ missing; run npm run build first');
    mkdirSync(path.join(DIST, 'stats'), { recursive: true });
    cpSync(path.join(ROOT, 'stats'), path.join(DIST, 'stats'), { recursive: true });
    mkdirSync(path.join(DIST, 'assets', 'expansion', 'features', 'stats'), { recursive: true });
    cpSync(
      path.join(ROOT, 'assets', 'expansion', 'features', 'stats'),
      path.join(DIST, 'assets', 'expansion', 'features', 'stats'),
      { recursive: true },
    );
    summary = JSON.parse(readFileSync(path.join(DIST, 'data', 'expansion', 'stats-summary.json'), 'utf8'));
    ({ server, origin } = await startServer());
  });

  after(() => {
    server?.close();
  });

  it('matches the published census at 1440 and 390 with zero console errors', async () => {
    assert.equal(summary.n, 20938);
    assert.equal(summary.deaths.integerSum, 209222);
    assert.equal(summary.deaths.integer, 248);
    assert.equal(summary.deaths.range, 8);
    assert.equal(summary.deaths.text, 5);
    assert.equal(summary.deaths.unknown, 20677);

    await withChrome(async (cdp) => {
      for (const [width, height] of [[1440, 900], [390, 844]]) {
        const { ready, errors } = await openStats(cdp, origin, width, height);
        assert.equal(errors.length, 0, `${width}px console: ${errors.join(' | ')}`);
        assert.equal(ready.records, '20,938');
        assert.equal(ready.casualties, '209,222');
        assert.match(ready.summary, /20,938/);
        assert.match(ready.summary, /209,222/);
        assert.match(ready.summary, /248/);
        assert.match(ready.summary, /8 range/);
        assert.match(ready.summary, /5 text/);
        assert.match(ready.summary, /20,677/);
        assert.equal(ready.canonical, 'https://www.wreckship.me/stats/');
        assert.ok(ready.charts >= 6, `expected charts at ${width}`);
        assert.ok(ready.methods >= 10, `expected methodology disclosures at ${width}`);
        assert.equal(ready.unavailable, 3);
        assert.ok(ready.derived >= 4);
        assert.equal(ready.textLink, true);
        assert.equal(ready.rangeLink, true);
        assert.equal(ready.unknownLink, true);
        assert.equal(ready.overflow, false, `horizontal overflow at ${width}`);
      }
    });
  });
});
