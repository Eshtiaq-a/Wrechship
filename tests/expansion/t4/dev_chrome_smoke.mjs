#!/usr/bin/env node
/**
 * Headless Chrome smoke for /compare/ at 1440 and 390.
 * Serves the repo with the T4 fixture mounted at /data/expansion/index.json.
 */
import { createServer } from "node:http";
import { readFileSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { extname, join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { spawn } from "node:child_process";
import { setTimeout as delay } from "node:timers/promises";

const root = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const fixturePath = join(root, "assets/expansion/features/compare/fixture-index.json");
const chrome = "/usr/local/bin/google-chrome";
const artifactDir = "/opt/cursor/artifacts";
mkdirSync(artifactDir, { recursive: true });

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".svg": "image/svg+xml",
};

function startServer() {
  const server = createServer((req, res) => {
    const url = new URL(req.url, "http://127.0.0.1");
    if (url.pathname === "/data/expansion/index.json") {
      res.writeHead(200, { "content-type": "application/json; charset=utf-8" });
      res.end(readFileSync(fixturePath));
      return;
    }
    let filePath = join(root, decodeURIComponent(url.pathname));
    if (url.pathname.endsWith("/")) filePath = join(filePath, "index.html");
    if (!existsSync(filePath)) {
      res.writeHead(404);
      res.end("not found");
      return;
    }
    const type = MIME[extname(filePath)] || "application/octet-stream";
    res.writeHead(200, { "content-type": type });
    res.end(readFileSync(filePath));
  });
  return new Promise((resolve) => {
    server.listen(0, "127.0.0.1", () => resolve(server));
  });
}

async function waitForDebugger(port) {
  for (let i = 0; i < 40; i += 1) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/version`);
      if (res.ok) return;
    } catch {
      // chrome is still starting
    }
    await delay(150);
  }
  throw new Error("Chrome debugger did not start");
}

class Cdp {
  constructor(ws) {
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    this.ws.addEventListener("message", (event) => {
      const msg = JSON.parse(event.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result);
      }
    });
  }

  send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
    });
  }
}

async function withPage(port, width, height, fn) {
  const created = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" });
  const target = await created.json();
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener("open", resolve);
    ws.addEventListener("error", reject);
  });
  const cdp = new Cdp(ws);
  await cdp.send("Page.enable");
  await cdp.send("Runtime.enable");
  await cdp.send("Emulation.setDeviceMetricsOverride", {
    width,
    height,
    deviceScaleFactor: 1,
    mobile: width <= 390,
  });
  try {
    return await fn(cdp);
  } finally {
    ws.close();
    await fetch(`http://127.0.0.1:${port}/json/close/${target.id}`);
  }
}

async function navigate(cdp, url) {
  await cdp.send("Page.navigate", { url });
  await delay(400);
  for (let i = 0; i < 25; i += 1) {
    const ready = await evaluate(cdp, `document.readyState === "complete" && !!document.getElementById("compare-status")`);
    if (ready) break;
    await delay(150);
  }
  await delay(250);
}

async function evaluate(cdp, expression) {
  const result = await cdp.send("Runtime.evaluate", {
    expression,
    returnByValue: true,
    awaitPromise: true,
  });
  if (result.exceptionDetails) {
    throw new Error(result.exceptionDetails.text || "evaluate failed");
  }
  return result.result.value;
}

async function screenshot(cdp, name) {
  const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
  const path = join(artifactDir, name);
  writeFileSync(path, Buffer.from(shot.data, "base64"));
  return path;
}

let passed = 0;
let failed = 0;
function assert(name, condition, detail = "") {
  if (condition) {
    passed += 1;
    console.log(`PASS  ${name}`);
  } else {
    failed += 1;
    console.error(`FAIL  ${name}${detail ? ` — ${detail}` : ""}`);
  }
}

const server = await startServer();
const { port: httpPort } = server.address();
const debugPort = 9223;
const chromeProc = spawn(
  chrome,
  [
    "--headless=new",
    "--disable-gpu",
    "--no-sandbox",
    `--remote-debugging-port=${debugPort}`,
    "--user-data-dir=/tmp/t4-chrome-smoke",
    "about:blank",
  ],
  { stdio: "ignore" }
);

try {
  await waitForDebugger(debugPort);
  const origin = `http://127.0.0.1:${httpPort}`;

  await withPage(debugPort, 1440, 900, async (cdp) => {
    await navigate(cdp, `${origin}/compare/?a=titanic&b=bismarck`);
    const state = await evaluate(
      cdp,
      `({
        title: document.title,
        canonical: document.querySelector('link[rel=canonical]')?.href,
        status: document.getElementById('compare-status')?.textContent || '',
        table: !!document.getElementById('compare-table'),
        tableDisplay: getComputedStyle(document.querySelector('.cmp-table-wrap') || document.body).display,
        cardsDisplay: getComputedStyle(document.querySelector('.cmp-cards') || document.body).display,
        names: [...document.querySelectorAll('#compare-table thead a')].map(a => a.textContent),
        hrefs: [...document.querySelectorAll('#compare-table thead a')].map(a => a.getAttribute('href')),
        highlightBadges: document.querySelectorAll('.cmp-badge--highlight').length,
        combinedFetch: performance.getEntriesByType('resource').some(e => e.name.includes('wrecks_combined.json')),
        xss: document.body.innerHTML.includes('<img src=x'),
      })`
    );
    assert("1440 canonical preserved", state.canonical === "https://www.wreckship.me/compare/");
    assert("1440 ?a=&b= loads Titanic and Bismarck", state.names.includes("RMS Titanic") && state.names.includes("Bismarck"), JSON.stringify(state.names));
    assert("1440 dossier links", state.hrefs.includes("/wreck/titanic/") && state.hrefs.includes("/wreck/bismarck/"));
    assert("1440 table visible", state.table && state.tableDisplay !== "none");
    assert("1440 cards hidden", state.cardsDisplay === "none");
    assert("1440 known pair highlights the higher known count", state.highlightBadges >= 1);
    assert("1440 does not fetch wrecks_combined.json", state.combinedFetch === false);
    await evaluate(cdp, `document.getElementById('comparisonSection')?.scrollIntoView({block:'start'})`);
    await delay(150);
    await screenshot(cdp, "t4-compare-1440-titanic-bismarck.png");

    await navigate(cdp, `${origin}/compare/?ids=titanic,lusitania,estonia`);
    const three = await evaluate(
      cdp,
      `[...document.querySelectorAll('#compare-table thead a')].map(a => a.textContent)`
    );
    assert("1440 three-wreck ids URL", three.length === 3, JSON.stringify(three));
    await evaluate(cdp, `document.getElementById('comparisonSection')?.scrollIntoView({block:'start'})`);
    await delay(150);
    await screenshot(cdp, "t4-compare-1440-three.png");

    await navigate(cdp, `${origin}/compare/?a=canadian-lass&b=ins-khukri`);
    const unknown = await evaluate(
      cdp,
      `({
        text: document.body.innerText,
        highlight: document.querySelectorAll('.cmp-badge--highlight').length > 0,
        unknownBadges: [...document.querySelectorAll('.cmp-badge--unknown')].length,
      })`
    );
    assert("unknown pair shows Unknown badges", unknown.unknownBadges >= 2);
    assert("unknown pair has no winner", unknown.highlight === false);
    assert("Canadian Lass (not in 5,603 file) renders", unknown.text.includes("Canadian Lass"));
    await evaluate(cdp, `document.getElementById('comparisonSection')?.scrollIntoView({block:'start'})`);
    await delay(150);
    await screenshot(cdp, "t4-compare-1440-unknown.png");

    await navigate(cdp, `${origin}/compare/?a=rms-titanic&b=bismarck`);
    const legacy = await evaluate(
      cdp,
      `[...document.querySelectorAll('#compare-table thead a')].map(a => a.getAttribute('href'))`
    );
    assert("legacy rms-titanic URL still resolves", legacy.includes("/wreck/titanic/"));

    await navigate(cdp, `${origin}/compare/?a=xss-probe&b=titanic`);
    const xss = await evaluate(
      cdp,
      `({
        text: document.body.innerText.includes('<img src=x onerror=alert(1)>'),
        htmlImg: !!document.querySelector('#compare-table img, #compare-cards img'),
      })`
    );
    assert("XSS name rendered as text", xss.text === true && xss.htmlImg === false);

    await navigate(cdp, `${origin}/compare/`);
    await evaluate(
      cdp,
      `(() => {
        const input = document.getElementById('compare-search');
        input.focus();
        input.value = 'Canadian Lass';
        input.dispatchEvent(new Event('input', { bubbles: true }));
        return true;
      })()`
    );
    await delay(150);
    const typed = await evaluate(
      cdp,
      `([...document.querySelectorAll('#compare-results .cmp-result-name')].map(n => n.textContent))`
    );
    assert("typeahead finds Canadian Lass", typed.includes("Canadian Lass"), JSON.stringify(typed));
  });

  await withPage(debugPort, 390, 844, async (cdp) => {
    await navigate(cdp, `${origin}/compare/?a=titanic&b=bismarck`);
    const mobile = await evaluate(
      cdp,
      `({
        tableDisplay: getComputedStyle(document.querySelector('.cmp-table-wrap') || document.body).display,
        cardsDisplay: getComputedStyle(document.querySelector('.cmp-cards') || document.body).display,
        cards: document.querySelectorAll('#compare-cards .cmp-card').length,
        names: [...document.querySelectorAll('#compare-cards .cmp-wreck-link')].map(a => a.textContent),
        width: window.innerWidth,
      })`
    );
    assert("390 viewport", mobile.width === 390, String(mobile.width));
    assert("390 table hidden", mobile.tableDisplay === "none");
    assert("390 stacked cards visible", mobile.cardsDisplay !== "none" && mobile.cards === 2);
    assert("390 card names", mobile.names.includes("RMS Titanic") && mobile.names.includes("Bismarck"));
    await evaluate(cdp, `document.querySelector('#compare-cards .cmp-card')?.scrollIntoView({block:'start'})`);
    await delay(150);
    await screenshot(cdp, "t4-compare-390-cards.png");
  });
} finally {
  chromeProc.kill("SIGTERM");
  server.close();
}

console.log(`\n${passed} passed, ${failed} failed`);
if (failed) process.exit(1);
