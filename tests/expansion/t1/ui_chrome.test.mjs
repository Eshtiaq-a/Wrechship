/**
 * Headless Chrome smoke for /discover/ at 1440 and 390.
 * Expects a local production build in dist/. Copies discover HTML into dist
 * when the architect has not wired the route yet.
 *
 * Run: node --test tests/expansion/t1/ui_chrome.test.mjs
 */
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import {
  cpSync,
  createReadStream,
  existsSync,
  mkdirSync,
  mkdtempSync,
  statSync,
} from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const DIST = path.join(ROOT, "dist");
const CHROME = process.env.CHROME_PATH || "/usr/local/bin/google-chrome";
const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
};

function contentType(file) {
  return MIME[path.extname(file).toLowerCase()] || "application/octet-stream";
}

function resolveFile(urlPath) {
  const clean = decodeURIComponent((urlPath || "/").split("?")[0]);
  let rel = clean.replace(/^\/+/, "");
  if (!rel || rel.endsWith("/")) rel = path.join(rel, "index.html");
  const abs = path.normalize(path.join(DIST, rel));
  if (!abs.startsWith(DIST)) return null;
  if (existsSync(abs) && statSync(abs).isFile()) return abs;
  const asDir = path.join(abs, "index.html");
  if (existsSync(asDir) && statSync(asDir).isFile()) return asDir;
  return null;
}

function startServer() {
  return new Promise((resolve, reject) => {
    const server = createServer((req, res) => {
      const file = resolveFile(req.url || "/");
      if (!file) {
        res.writeHead(404);
        res.end("not found");
        return;
      }
      res.writeHead(200, { "content-type": contentType(file) });
      createReadStream(file).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      resolve({ server, origin: `http://127.0.0.1:${server.address().port}` });
    });
    server.on("error", reject);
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

function waitPort(url, ms) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    const tick = async () => {
      try {
        const res = await fetch(url);
        if (res.ok) return resolve(await res.json());
      } catch {}
      if (Date.now() - start > ms) return reject(new Error("chrome debug timeout"));
      setTimeout(tick, 100);
    };
    tick();
  });
}

async function withPage(cdp, url, width, height, fn) {
  const { targetId } = await cdp.send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp.send("Target.attachToTarget", {
    targetId,
    flatten: true,
  });
  const errors = [];
  const onEvent = (msg) => {
    if (msg.sessionId && msg.sessionId !== sessionId) return;
    if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "error") {
      errors.push(
        (msg.params.args || []).map((a) => a.value ?? a.description).join(" "),
      );
    } else if (msg.method === "Runtime.exceptionThrown") {
      const d = msg.params.exceptionDetails || {};
      errors.push(d.text || (d.exception && d.exception.description) || "exception");
    }
  };
  cdp.listeners.push(onEvent);
  await cdp.send("Runtime.enable", {}, sessionId);
  await cdp.send("Page.enable", {}, sessionId);
  await cdp.send(
    "Emulation.setDeviceMetricsOverride",
    { width, height, deviceScaleFactor: 1, mobile: width <= 390 },
    sessionId,
  );
  await cdp.send("Page.navigate", { url }, sessionId);
  const started = Date.now();
  let ready = false;
  while (Date.now() - started < 25000) {
    const evaled = await cdp.send(
      "Runtime.evaluate",
      {
        expression:
          "document.readyState === 'complete' && !!document.getElementById('discover-count') && !/Loading catalogue/.test(document.getElementById('discover-count').textContent)",
        returnByValue: true,
      },
      sessionId,
    );
    if (evaled.result && evaled.result.value) {
      ready = true;
      break;
    }
    await new Promise((r) => setTimeout(r, 150));
  }
  assert.equal(ready, true, "discover page did not finish loading");
  try {
    await fn({ cdp, sessionId, errors });
  } finally {
    cdp.listeners = cdp.listeners.filter((fn) => fn !== onEvent);
    await cdp.send("Target.closeTarget", { targetId });
  }
}

async function evaluate(cdp, sessionId, expression) {
  const out = await cdp.send(
    "Runtime.evaluate",
    { expression, returnByValue: true, awaitPromise: true },
    sessionId,
  );
  if (out.exceptionDetails) {
    throw new Error(out.exceptionDetails.text || "evaluate failed");
  }
  return out.result.value;
}

describe("discover chrome smoke", { timeout: 120000 }, () => {
  let server;
  let origin;
  let chrome;
  let cdp;
  let userDir;

  before(async () => {
    assert.equal(existsSync(DIST), true, "run npm run build first");
    assert.equal(
      existsSync(path.join(DIST, "data/expansion/index.json")),
      true,
      "expansion index missing from dist",
    );
    mkdirSync(path.join(DIST, "discover"), { recursive: true });
    cpSync(path.join(ROOT, "discover/index.html"), path.join(DIST, "discover/index.html"));
    ({ server, origin } = await startServer());
    userDir = mkdtempSync(path.join(tmpdir(), "discover-chrome-"));
    const debugPort = 9223 + Math.floor(Math.random() * 200);
    chrome = spawn(
      CHROME,
      [
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        `--remote-debugging-port=${debugPort}`,
        `--user-data-dir=${userDir}`,
        "about:blank",
      ],
      { stdio: "ignore" },
    );
    const version = await waitPort(`http://127.0.0.1:${debugPort}/json/version`, 15000);
    const ws = new WebSocket(version.webSocketDebuggerUrl);
    await new Promise((res, rej) => {
      ws.onopen = res;
      ws.onerror = rej;
    });
    cdp = new Cdp(ws);
  });

  after(async () => {
    if (cdp && cdp.ws) cdp.ws.close();
    if (chrome) chrome.kill("SIGKILL");
    if (server) server.close();
  });

  for (const viewport of [
    { w: 1440, h: 900 },
    { w: 390, h: 844 },
  ]) {
    it(`loads 20,938 records at ${viewport.w}px with no console errors`, async () => {
      await withPage(cdp, origin + "/discover/", viewport.w, viewport.h, async ({ cdp, sessionId, errors }) => {
        const info = await evaluate(
          cdp,
          sessionId,
          `({
            count: document.getElementById('discover-count').textContent,
            cards: document.querySelectorAll('#discover-results .wx-card').length,
            href: document.querySelector('#discover-results a') && document.querySelector('#discover-results a').getAttribute('href'),
            cause: document.getElementById('discover-cause').disabled,
            search: location.search,
            sort: document.getElementById('discover-sort').value,
            firstName: document.querySelector('#discover-results .wx-card-title') && document.querySelector('#discover-results .wx-card-title').textContent,
            badge: document.querySelector('#discover-results .wx-card-meta') && document.querySelector('#discover-results .wx-card-meta').textContent
          })`,
        );
        assert.match(info.count, /20,938/);
        assert.equal(info.cards, 50);
        assert.match(info.href, /^\/wreck\/.+\/$/);
        assert.equal(info.cause, true);
        assert.equal(info.search, "");
        assert.equal(info.sort, "notable");
        assert.doesNotMatch(info.firstName || "", /^["'(]/);
        assert.match(info.badge || "", /Casualties:/);
        assert.deepEqual(errors, []);
      });
    });
  }

  it("applies combined filters and round-trips the URL", async () => {
    await withPage(
      cdp,
      origin + "/discover/?year=1912&cls=ferry",
      1440,
      900,
      async ({ cdp, sessionId, errors }) => {
        const restored = await evaluate(
          cdp,
          sessionId,
          `({
            search: location.search,
            count: document.getElementById('discover-count').textContent,
            names: [...document.querySelectorAll('#discover-results .wx-card-title')].map(n => n.textContent),
            yearUnknown: document.getElementById('discover-year-unknown').checked
          })`,
        );
        assert.match(restored.search, /year=1912/);
        assert.match(restored.search, /cls=ferry/);
        assert.ok(restored.names.some((n) => /Titanic/i.test(n)));
        assert.equal(restored.yearUnknown, false);
        const years = await evaluate(
          cdp,
          sessionId,
          `({ from: document.getElementById('discover-year-from').value, to: document.getElementById('discover-year-to').value })`,
        );
        assert.equal(years.from, "1912");
        assert.equal(years.to, "1912");

        await evaluate(
          cdp,
          sessionId,
          `document.getElementById('discover-q').value = 'zzzz-no-such-wreck';
           document.getElementById('discover-q').dispatchEvent(new Event('input'));
           true`,
        );
        await new Promise((r) => setTimeout(r, 400));
        const empty = await evaluate(
          cdp,
          sessionId,
          `({
            hidden: document.getElementById('discover-empty').hidden,
            search: location.search
          })`,
        );
        assert.equal(empty.hidden, false);
        assert.match(empty.search, /q=zzzz-no-such-wreck/);
        assert.deepEqual(errors, []);
      },
    );
  });

  it("filters deaths=text and deathsMin=1 without treating Unknown as zero", async () => {
    await withPage(
      cdp,
      origin + "/discover/?deaths=text",
      390,
      844,
      async ({ cdp, sessionId, errors }) => {
        const text = await evaluate(
          cdp,
          sessionId,
          `({
            count: document.getElementById('discover-count').textContent,
            badges: [...document.querySelectorAll('#discover-results .wx-card-meta')].map(n => n.textContent)
          })`,
        );
        assert.doesNotMatch(text.count, /unknown casualties/);
        assert.equal(/Unknown casualties/.test(text.badges.join(" ")), false);
        assert.deepEqual(errors, []);
      },
    );

    await withPage(
      cdp,
      origin + "/discover/?deathsMin=1",
      1440,
      900,
      async ({ cdp, sessionId, errors }) => {
        const min = await evaluate(
          cdp,
          sessionId,
          `document.getElementById('discover-count').textContent`,
        );
        assert.equal(/unknown casualties/.test(min), false);
        assert.deepEqual(errors, []);
      },
    );
  });
});
