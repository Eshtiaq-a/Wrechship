/**
 * Headless Chrome mount checks against the 12-row T2 fixture harness.
 * Run: node --test tests/expansion/t2/ui_mount.test.mjs
 */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { createReadStream, existsSync, mkdtempSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { after, before, describe, test } from "node:test";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const CHROME = process.env.CHROME_PATH || "/usr/local/bin/google-chrome";
const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
};

function resolveFile(urlPath) {
  const clean = decodeURIComponent((urlPath || "/").split("?")[0]);
  let rel = clean.replace(/^\/+/, "");
  if (!rel || rel.endsWith("/")) rel = path.join(rel, "index.html");
  const abs = path.normalize(path.join(ROOT, rel));
  if (!abs.startsWith(ROOT)) return null;
  if (existsSync(abs) && statSync(abs).isFile()) return abs;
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
      res.writeHead(200, { "content-type": MIME[path.extname(file)] || "application/octet-stream" });
      createReadStream(file).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => resolve({ server, origin: `http://127.0.0.1:${server.address().port}` }));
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

async function waitPort(url, ms) {
  const start = Date.now();
  while (Date.now() - start < ms) {
    try {
      const res = await fetch(url);
      if (res.ok) return await res.json();
    } catch {}
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error(`timeout waiting for ${url}`);
}

async function launchChrome() {
  const profile = mkdtempSync(path.join(tmpdir(), "t2-ui-"));
  const port = 9200 + Math.floor(Math.random() * 200);
  const child = spawn(
    CHROME,
    [
      "--headless=new",
      "--disable-gpu",
      "--no-sandbox",
      "--disable-dev-shm-usage",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=${profile}`,
      "about:blank",
    ],
    { stdio: "ignore" }
  );
  const version = await waitPort(`http://127.0.0.1:${port}/json/version`, 15000);
  const ws = new WebSocket(version.webSocketDebuggerUrl);
  await new Promise((res, rej) => {
    ws.onopen = res;
    ws.onerror = rej;
  });
  return { child, cdp: new Cdp(ws), ws };
}

async function withPage(cdp, url, width, fn) {
  const { targetId } = await cdp.send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp.send("Target.attachToTarget", { targetId, flatten: true });
  const errors = [];
  const onEvent = (msg) => {
    if (msg.sessionId && msg.sessionId !== sessionId) return;
    if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "error") {
      errors.push((msg.params.args || []).map((a) => a.value ?? a.description).join(" "));
    } else if (msg.method === "Runtime.exceptionThrown") {
      const d = msg.params.exceptionDetails || {};
      errors.push(d.exception?.description || d.text || "exception");
    }
  };
  cdp.listeners.push(onEvent);
  await cdp.send("Runtime.enable", {}, sessionId);
  await cdp.send("Page.enable", {}, sessionId);
  await cdp.send("Emulation.setDeviceMetricsOverride", {
    width,
    height: width === 390 ? 844 : 900,
    deviceScaleFactor: 1,
    mobile: width === 390,
  }, sessionId);
  await cdp.send("Page.navigate", { url }, sessionId);
  try {
    return await fn({ sessionId, errors });
  } finally {
    cdp.listeners = cdp.listeners.filter((listener) => listener !== onEvent);
    await cdp.send("Target.closeTarget", { targetId }).catch(() => {});
  }
}

async function evalJson(cdp, sessionId, expression) {
  const r = await cdp.send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true }, sessionId);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.text || "evaluate failed");
  return r.result.value;
}

async function waitFor(cdp, sessionId, expression, ms) {
  const start = Date.now();
  let last;
  while (Date.now() - start < ms) {
    last = await evalJson(cdp, sessionId, expression);
    if (last) return last;
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error(`timeout waiting for ${expression}: ${JSON.stringify(last)}`);
}

describe("timeline UI mount", () => {
  let server;
  let origin;
  let chrome;

  before(async () => {
    ({ server, origin } = await startServer());
    chrome = await launchChrome();
  });

  after(async () => {
    if (chrome) {
      chrome.ws.close();
      chrome.child.kill("SIGKILL");
    }
    if (server) server.close();
  });

  test("fixture axis keeps Titanic in the 1910s and undated records apart", async () => {
    await withPage(chrome.cdp, `${origin}/tests/expansion/t2/ui_harness.html`, 1440, async ({ sessionId, errors }) => {
      await waitFor(chrome.cdp, sessionId, "window.__timelineReady === true", 10000);
      const snapshot = await evalJson(
        chrome.cdp,
        sessionId,
        `(() => {
          const axis = document.querySelector(".tl-axis");
          const undated = document.getElementById("tl-undated");
          const decades = [...document.querySelectorAll("[data-decade]")].map((n) => n.getAttribute("data-decade"));
          return {
            decades,
            axisText: axis ? axis.textContent : "",
            undatedText: undated ? undated.textContent : "",
            undatedInAxis: axis ? axis.textContent.includes("Fixture undated") : true,
            wwii: [...document.querySelectorAll("[data-period]")].some((n) => n.textContent.includes("1939–1945 (Second World War years)")),
            wwi: [...document.querySelectorAll("[data-period]")].some((n) => n.textContent.includes("1914–1918 (First World War years)")),
          };
        })()`
      );
      assert.ok(snapshot.decades.includes("1910"));
      assert.equal(snapshot.undatedInAxis, false);
      assert.match(snapshot.undatedText, /Year unknown/);
      assert.match(snapshot.undatedText, /Fixture undated wreck/);
      assert.equal(snapshot.wwii, true);
      assert.equal(snapshot.wwi, true);

      await evalJson(chrome.cdp, sessionId, `document.querySelector('[data-decade="1910"]').click()`);
      await waitFor(chrome.cdp, sessionId, `Boolean(document.querySelector('[data-year="1912"]'))`, 5000);
      await evalJson(chrome.cdp, sessionId, `document.querySelector('[data-year="1912"]').click()`);
      await waitFor(chrome.cdp, sessionId, `document.body.textContent.includes("RMS Titanic")`, 5000);
      const yearPanel = await evalJson(
        chrome.cdp,
        sessionId,
        `(() => {
          const panel = document.getElementById("tl-year-1912");
          const unknown = [...panel.querySelectorAll("[data-deaths-kind]")].map((n) => n.getAttribute("data-deaths-kind") + ":" + n.textContent);
          return { text: panel.textContent, unknown };
        })()`
      );
      assert.match(yearPanel.text, /RMS Titanic/);
      assert.match(yearPanel.text, /1,500 casualties/);
      assert.ok(yearPanel.unknown.some((row) => row.startsWith("unknown:") && row.includes("Unknown")));
      assert.equal(yearPanel.unknown.some((row) => row.startsWith("unknown:") && /\\b0\\b/.test(row)), false);
      assert.deepEqual(errors, []);
    });
  });

  test("range and recorded zero stay honest on the fixture", async () => {
    await withPage(chrome.cdp, `${origin}/tests/expansion/t2/ui_harness.html`, 390, async ({ sessionId, errors }) => {
      await waitFor(chrome.cdp, sessionId, "window.__timelineReady === true", 10000);
      await evalJson(chrome.cdp, sessionId, `document.querySelector('[data-decade="1900"]').click()`);
      await waitFor(chrome.cdp, sessionId, `Boolean(document.querySelector('[data-year="1901"]'))`, 5000);
      await evalJson(chrome.cdp, sessionId, `document.querySelector('[data-year="1901"]').click()`);
      await waitFor(chrome.cdp, sessionId, `document.body.textContent.includes("recorded zero")`, 5000);
      const zero = await evalJson(
        chrome.cdp,
        sessionId,
        `document.getElementById("tl-year-1901").textContent`
      );
      assert.match(zero, /0 casualties/);

      await evalJson(chrome.cdp, sessionId, `document.querySelector('[data-decade="1940"]').click()`);
      await waitFor(chrome.cdp, sessionId, `Boolean(document.querySelector('[data-year="1944"]'))`, 5000);
      await evalJson(chrome.cdp, sessionId, `document.querySelector('[data-year="1944"]').click()`);
      await waitFor(chrome.cdp, sessionId, `document.body.textContent.includes("range-only")`, 5000);
      const range = await evalJson(
        chrome.cdp,
        sessionId,
        `document.querySelector('[data-deaths-kind="range"]').textContent`
      );
      assert.match(range, /100/);
      const overflow = await evalJson(
        chrome.cdp,
        sessionId,
        `document.documentElement.scrollWidth <= 390 + 1`
      );
      assert.equal(overflow, true);
      assert.deepEqual(errors, []);
    });
  });
});
