#!/usr/bin/env node
/**
 * Headless Chrome smoke for T3 stories at 1440 and 390.
 * Serves the repo root so generated stories/*.html and assets resolve.
 */
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { createReadStream, existsSync, mkdtempSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const CHROME = process.env.CHROME_PATH || '/usr/local/bin/google-chrome';
const PAGES = [
  '/stories/',
  '/stories/titanic/',
  '/stories/wilhelm-gustloff/',
  '/stories/lusitania/',
  '/stories/estonia/',
  '/stories/dona-paz/',
];
const VIEWPORTS = [
  { width: 1440, height: 900 },
  { width: 390, height: 844 },
];
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.woff2': 'font/woff2',
  '.ico': 'image/x-icon',
};

function fail(msg) {
  console.error('FAIL', msg);
  process.exitCode = 1;
}

function resolveFile(urlPath) {
  const clean = decodeURIComponent((urlPath || '/').split('?')[0]);
  let rel = clean.replace(/^\/+/, '');
  if (!rel || rel.endsWith('/')) rel = path.join(rel, 'index.html');
  const abs = path.normalize(path.join(ROOT, rel));
  if (!abs.startsWith(ROOT)) return null;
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
      res.writeHead(200, { 'content-type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream' });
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

async function evalJson(cdp, sessionId, expression) {
  const r = await cdp.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }, sessionId);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.text || 'evaluate failed');
  return r.result.value;
}

async function main() {
  if (!existsSync(path.join(ROOT, 'stories', 'index.html'))) {
    fail('missing stories/index.html');
    return;
  }
  if (!existsSync(CHROME)) {
    fail(`missing Chrome at ${CHROME}`);
    return;
  }

  const { server, origin } = await startServer();
  const userData = mkdtempSync(path.join(tmpdir(), 't3-stories-'));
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
  await new Promise((resolve, reject) => {
    const onData = (buf) => {
      const m = String(buf).match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//);
      if (m) {
        port = Number(m[1]);
        resolve();
      }
    };
    chrome.stderr.on('data', onData);
    chrome.stdout.on('data', onData);
    setTimeout(() => reject(new Error('chrome debug port timeout')), 15000);
  });

  const version = await fetch(`http://127.0.0.1:${port}/json/version`).then((r) => r.json());
  const ws = new WebSocket(version.webSocketDebuggerUrl);
  await new Promise((res, rej) => {
    ws.onopen = res;
    ws.onerror = rej;
  });
  const cdp = new Cdp(ws);

  try {
    for (const vp of VIEWPORTS) {
      for (const route of PAGES) {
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
          width: vp.width,
          height: vp.height,
          deviceScaleFactor: 1,
          mobile: vp.width <= 390,
        }, sessionId);
        await cdp.send('Page.navigate', { url: origin + route }, sessionId);
        await new Promise((r) => setTimeout(r, 1200));
        const info = await evalJson(cdp, sessionId, `({
          title: document.title,
          h1: document.querySelector('h1') && document.querySelector('h1').textContent,
          overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
          width: document.documentElement.clientWidth
        })`);
        cdp.listeners = cdp.listeners.filter((fn) => fn !== onEvent);
        await cdp.send('Target.closeTarget', { targetId }).catch(() => {});
        if (!info || !info.h1) fail(`${route} @${vp.width}: missing h1`);
        if (info && info.overflow) fail(`${route} @${vp.width}: horizontal overflow`);
        if (errors.length) fail(`${route} @${vp.width}: console errors: ${errors.join(' | ')}`);
        else console.log(`PASS ${route} @${vp.width} h1=${info.h1}`);
      }
    }
  } finally {
    ws.close();
    chrome.kill('SIGKILL');
    server.close();
  }
}

main().catch((err) => {
  fail(err.stack || String(err));
});
