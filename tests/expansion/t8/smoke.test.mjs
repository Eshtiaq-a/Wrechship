#!/usr/bin/env node
/**
 * Headless Chrome smoke for /challenges/ at 1440 and 390.
 * Fails on console errors, missing heading, unhydrated targets, or overflow.
 */
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { createReadStream, existsSync, mkdtempSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { ensureIndex, ROOT } from './helpers.mjs';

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
  '.ico': 'image/x-icon',
};

ensureIndex();

function resolveFile(urlPath) {
  const clean = decodeURIComponent((urlPath || '/').split('?')[0]);
  let rel = clean.replace(/^\/+/, '');
  if (!rel || rel.endsWith('/')) rel = path.join(rel, 'index.html');
  for (const base of [ROOT, path.join(ROOT, 'dist')]) {
    const abs = path.normalize(path.join(base, rel));
    if (!abs.startsWith(base)) continue;
    if (existsSync(abs) && statSync(abs).isFile()) return abs;
  }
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
      res.writeHead(200, { 'content-type': MIME[path.extname(file)] || 'application/octet-stream' });
      createReadStream(file).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => {
      resolve({ server, origin: `http://127.0.0.1:${server.address().port}` });
    });
    server.on('error', reject);
  });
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
      if (res.ok) return res.json();
    } catch {}
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('timeout waiting for ' + url);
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
  throw new Error('timeout waiting for ' + expression + ': ' + JSON.stringify(last));
}

async function withPage(cdp, url, width, height, fn) {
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
    }
  };
  cdp.listeners.push(onEvent);
  await cdp.send('Runtime.enable', {}, sessionId);
  await cdp.send('Page.enable', {}, sessionId);
  await cdp.send('Emulation.setDeviceMetricsOverride', {
    width, height, deviceScaleFactor: 1, mobile: width <= 390,
  }, sessionId);
  await cdp.send('Page.navigate', { url }, sessionId);
  try {
    return await fn({ sessionId, errors });
  } finally {
    cdp.listeners = cdp.listeners.filter((listener) => listener !== onEvent);
    await cdp.send('Target.closeTarget', { targetId }).catch(() => {});
  }
}

function fail(msg) {
  console.error('FAIL', msg);
  process.exitCode = 1;
}

async function main() {
  if (!existsSync(CHROME)) {
    fail('missing Chrome at ' + CHROME);
    return;
  }
  const { server, origin } = await startServer();
  const userData = mkdtempSync(path.join(tmpdir(), 't8-smoke-'));
  const chrome = spawn(CHROME, [
    '--headless=new',
    '--no-sandbox',
    '--disable-dev-shm-usage',
    '--remote-debugging-port=0',
    `--user-data-dir=${userData}`,
    '--window-size=1440,900',
    'about:blank',
  ], { stdio: ['ignore', 'pipe', 'pipe'] });

  const portReady = new Promise((resolve, reject) => {
    const onData = (buf) => {
      const m = String(buf).match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//);
      if (m) resolve(Number(m[1]));
    };
    chrome.stderr.on('data', onData);
    chrome.stdout.on('data', onData);
    chrome.on('exit', (code) => reject(new Error('chrome exited ' + code)));
    setTimeout(() => reject(new Error('chrome debug port timeout')), 15000);
  });

  let cdp;
  try {
    const port = await portReady;
    const ver = await waitPort(`http://127.0.0.1:${port}/json/version`, 5000);
    const ws = new WebSocket(ver.webSocketDebuggerUrl);
    await new Promise((res, rej) => {
      ws.onopen = res;
      ws.onerror = rej;
    });
    cdp = new Cdp(ws);

    for (const width of [1440, 390]) {
      await withPage(cdp, origin + '/challenges/', width, 900, async ({ sessionId, errors }) => {
        const state = await waitFor(cdp, sessionId, `(() => {
          const cards = document.querySelectorAll('.ch-card');
          const heading = document.querySelector('h1');
          if (!heading || cards.length < 8) return null;
          return {
            title: heading.textContent,
            cards: cards.length,
            overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
            canonical: document.querySelector('link[rel="canonical"]')?.href || '',
            reset: !!Array.from(document.querySelectorAll('button')).find((b) => /reset all/i.test(b.textContent)),
          };
        })()`, 20000);
        if (state.title !== 'Explorer challenges') fail(width + ' heading');
        if (state.cards < 8 || state.cards > 12) fail(width + ' card count ' + state.cards);
        if (state.overflow) fail(width + ' horizontal overflow');
        if (state.canonical !== 'https://www.wreckship.me/challenges/') fail(width + ' canonical');
        if (!state.reset) fail(width + ' missing reset');
        if (errors.length) fail(width + ' console errors: ' + errors.join(' | '));
        else console.log('PASS /challenges/', width, 'cards=' + state.cards);
      });
    }
  } catch (err) {
    fail(err.stack || err.message);
  } finally {
    try { cdp?.ws.close(); } catch {}
    chrome.kill('SIGKILL');
    server.close();
  }
}

await main();
