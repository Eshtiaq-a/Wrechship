import { createServer } from "node:http";
import { readFileSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { extname, join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { spawn, execFileSync } from "node:child_process";
import { setTimeout as delay } from "node:timers/promises";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const root = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const fixtureIndex = join(root, "tests/expansion/t4/fixtures/index.json");
const fixtureMeta = join(root, "tests/expansion/t4/fixtures/meta.json");
const chrome = "/usr/local/bin/google-chrome";
const artifactDir = "/opt/cursor/artifacts";
mkdirSync(artifactDir, { recursive: true });

const beforeHtml = execFileSync("git", ["show", "origin/expansion/t4:compare/index.html"], {
  cwd: root,
  encoding: "utf8",
});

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
      res.end(readFileSync(fixtureIndex));
      return;
    }
    if (url.pathname === "/data/expansion/meta.json") {
      res.writeHead(200, { "content-type": "application/json; charset=utf-8" });
      res.end(readFileSync(fixtureMeta));
      return;
    }
    if (url.pathname === "/compare-before/" || url.pathname === "/compare-before/index.html") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      res.end(beforeHtml);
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

async function navigate(cdp, url) {
  await cdp.send("Page.navigate", { url });
  await delay(400);
  for (let i = 0; i < 25; i += 1) {
    const ready = await evaluate(cdp, `document.readyState === "complete"`);
    if (ready) break;
    await delay(150);
  }
  await delay(250);
}

async function screenshot(cdp, name) {
  const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
  const path = join(artifactDir, name);
  writeFileSync(path, Buffer.from(shot.data, "base64"));
  return path;
}

describe("compare Chrome smoke", { timeout: 90000 }, () => {
  let server;
  let origin;
  let chromeProc;
  const debugPort = 9224;

  before(async () => {
    server = await startServer();
    origin = `http://127.0.0.1:${server.address().port}`;
    chromeProc = spawn(
      chrome,
      [
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        `--remote-debugging-port=${debugPort}`,
        "--user-data-dir=/tmp/t4-chrome-smoke-review",
        "about:blank",
      ],
      { stdio: "ignore" }
    );
    await waitForDebugger(debugPort);
  });

  after(() => {
    if (chromeProc) chromeProc.kill("SIGTERM");
    if (server) server.close();
  });

  it("renders labelled facts at 1440 and keeps URL compatibility", async () => {
    await withPage(debugPort, 1440, 900, async (cdp) => {
      await navigate(cdp, `${origin}/compare/?a=titanic&b=bismarck`);
      const state = await evaluate(
        cdp,
        `({
          canonical: document.querySelector('link[rel=canonical]')?.href,
          table: !!document.getElementById('compare-table'),
          tableDisplay: getComputedStyle(document.querySelector('.cmp-table-wrap') || document.body).display,
          cardsDisplay: getComputedStyle(document.querySelector('.cmp-cards') || document.body).display,
          names: [...document.querySelectorAll('#compare-table thead a')].map(a => a.textContent),
          hrefs: [...document.querySelectorAll('#compare-table thead a')].map(a => a.getAttribute('href')),
          text: document.body.innerText,
          highlightBadges: document.querySelectorAll('.cmp-badge--highlight').length,
          combinedFetch: performance.getEntriesByType('resource').some(e => e.name.includes('wrecks_combined.json')),
          fixtureFetch: performance.getEntriesByType('resource').some(e => e.name.includes('fixture')),
          navDecoration: getComputedStyle(document.querySelector('.site-header nav a')).textDecorationLine,
        })`
      );
      assert.equal(state.canonical, "https://www.wreckship.me/compare/");
      assert.ok(state.names.includes("RMS Titanic") && state.names.includes("Bismarck"));
      assert.ok(state.hrefs.includes("/wreck/titanic/") && state.hrefs.includes("/wreck/bismarck/"));
      assert.ok(state.table && state.tableDisplay !== "none");
      assert.equal(state.cardsDisplay, "none");
      assert.ok(state.highlightBadges >= 1);
      assert.equal(state.combinedFetch, false);
      assert.equal(state.fixtureFetch, false);
      assert.match(state.text, /1,500/);
      assert.match(state.text, /2,091/);
      assert.match(state.text, /North Atlantic, off Newfoundland/);
      assert.match(state.text, /Atlantic Ocean/);
      assert.equal(state.navDecoration, "none");
      assert.match(state.text, /Great-circle distance/);
      assert.match(state.text, /km \//);
      assert.match(state.text, /nmi/);
      assert.match(state.text, /Casualties Comparison/);
      assert.match(state.text, /Year Comparison/);
      assert.equal(await evaluate(cdp, `document.querySelectorAll('#compare-chart-casualties .cmp-chart-bar--integer').length`), 2);
      assert.equal(await evaluate(cdp, `document.querySelectorAll('#compare-distance .cmp-distance-caveat').length`), 0);
      await evaluate(cdp, `document.getElementById('comparisonSection')?.scrollIntoView({block:'start'})`);
      await delay(150);
      await screenshot(cdp, "t4-compare-1440-titanic-bismarck.png");
      await evaluate(cdp, `document.getElementById('compare-distance')?.scrollIntoView({block:'start'})`);
      await delay(150);
      await screenshot(cdp, "t4-compare-1440-distance-charts.png");
      await navigate(cdp, `${origin}/`);
      await delay(1200);
      await screenshot(cdp, "t4-homepage-1440.png");
      await navigate(cdp, `${origin}/compare/?a=titanic&b=bismarck`);

      await navigate(cdp, `${origin}/compare/?ids=titanic,lusitania,estonia`);
      const three = await evaluate(
        cdp,
        `[...document.querySelectorAll('#compare-table thead a')].map(a => a.textContent)`
      );
      assert.equal(three.length, 3);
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
      assert.ok(unknown.unknownBadges >= 2);
      assert.equal(unknown.highlight, false);
      assert.match(unknown.text, /Canadian Lass/);
      assert.match(unknown.text, /9 December 1971/);
      const unknownChart = await evaluate(
        cdp,
        `({
          unknownSlots: [...document.querySelectorAll('#compare-chart-casualties .cmp-chart-row')].map(row => ({
            kind: row.dataset.kind,
            bar: row.dataset.bar,
            label: row.querySelector('.cmp-chart-label')?.textContent,
            bars: row.querySelectorAll('.cmp-chart-bar').length,
            empty: row.querySelector('.cmp-chart-empty')?.textContent,
          })),
          caveat: document.querySelectorAll('#compare-distance .cmp-distance-caveat').length,
        })`
      );
      assert.ok(unknownChart.unknownSlots.every((slot) => slot.kind === "unknown" && slot.bar === "none" && slot.bars === 0 && slot.label === "Unknown" && slot.empty === "Unknown"));
      assert.ok(unknownChart.caveat >= 1);
      await evaluate(cdp, `document.getElementById('comparisonSection')?.scrollIntoView({block:'start'})`);
      await delay(150);
      await screenshot(cdp, "t4-compare-1440-unknown.png");
      await evaluate(cdp, `document.getElementById('compare-chart-casualties')?.scrollIntoView({block:'start'})`);
      await delay(150);
      await screenshot(cdp, "t4-compare-1440-unknown-charts.png");

      await navigate(cdp, `${origin}/compare/?a=rms-titanic&b=bismarck`);
      const legacy = await evaluate(
        cdp,
        `[...document.querySelectorAll('#compare-table thead a')].map(a => a.getAttribute('href'))`
      );
      assert.ok(legacy.includes("/wreck/titanic/"));

      await navigate(cdp, `${origin}/compare/?a=xss-probe&b=titanic`);
      const xss = await evaluate(
        cdp,
        `({
          text: document.body.innerText.includes('<img src=x onerror=alert(1)>'),
          htmlImg: !!document.querySelector('#compare-table img, #compare-cards img'),
        })`
      );
      assert.equal(xss.text, true);
      assert.equal(xss.htmlImg, false);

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
      assert.ok(typed.includes("Canadian Lass"));

      await navigate(cdp, `${origin}/compare/?a=cap-arcona&b=text-deaths-probe`);
      const mixed = await evaluate(
        cdp,
        `({
          text: document.body.innerText,
          rows: [...document.querySelectorAll('#compare-chart-casualties .cmp-chart-row')].map(row => ({
            kind: row.dataset.kind,
            bar: row.dataset.bar,
            label: row.querySelector('.cmp-chart-label')?.textContent,
            bars: row.querySelectorAll('.cmp-chart-bar').length,
            rangeBars: row.querySelectorAll('.cmp-chart-bar--range').length,
          })),
          subtitle: document.querySelector('.compare-subtitle')?.textContent,
          guide: document.querySelector('.guide-section')?.innerText,
        })`
      );
      assert.match(mixed.text, /4,800–7,000/);
      assert.match(mixed.text, /470 \(est\. 1600\)/);
      assert.equal(mixed.rows[0].kind, "range");
      assert.equal(mixed.rows[0].rangeBars, 1);
      assert.equal(mixed.rows[1].kind, "text");
      assert.equal(mixed.rows[1].bar, "none");
      assert.equal(mixed.rows[1].bars, 0);
      assert.equal(mixed.rows[1].label, "470 (est. 1600)");
      assert.match(mixed.subtitle, /visual charts/);
      assert.match(mixed.subtitle, /great-circle distance/);
      assert.match(mixed.guide, /Haversine/);
      assert.match(mixed.guide, /Unknown has no bar/);
    });
  });

  it("stacks cards at 390 and records before/after header screenshots", async () => {
    await withPage(debugPort, 390, 844, async (cdp) => {
      await navigate(cdp, `${origin}/compare-before/`);
      await screenshot(cdp, "t4-compare-390-header-before.png");

      await navigate(cdp, `${origin}/compare/?a=titanic&b=bismarck`);
      for (let i = 0; i < 20; i += 1) {
        const ready = await evaluate(cdp, `!!document.getElementById('compare-cards')`);
        if (ready) break;
        await delay(150);
      }
      const mobile = await evaluate(
        cdp,
        `({
          tableDisplay: getComputedStyle(document.querySelector('.cmp-table-wrap') || document.body).display,
          cardsDisplay: getComputedStyle(document.querySelector('.cmp-cards') || document.body).display,
          cards: document.querySelectorAll('#compare-cards .cmp-card').length,
          names: [...document.querySelectorAll('#compare-cards .cmp-wreck-link')].map(a => a.textContent),
          width: window.innerWidth,
          navDecoration: getComputedStyle(document.querySelector('.site-header nav a')).textDecorationLine,
          headerHtml: document.querySelector('.site-header').innerHTML,
        })`
      );
      assert.equal(mobile.width, 390);
      assert.equal(mobile.tableDisplay, "none");
      assert.ok(mobile.cardsDisplay !== "none" && mobile.cards === 2);
      assert.ok(mobile.names.includes("RMS Titanic") && mobile.names.includes("Bismarck"));
      assert.equal(mobile.navDecoration, "none");
      assert.match(mobile.headerHtml, /WRECKSHIP/);
      await screenshot(cdp, "t4-compare-390-header-after.png");
      await evaluate(cdp, `document.querySelector('#compare-cards .cmp-card')?.scrollIntoView({block:'start'})`);
      await delay(150);
      await screenshot(cdp, "t4-compare-390-cards.png");
      await evaluate(cdp, `document.getElementById('compare-distance')?.scrollIntoView({block:'start'})`);
      await delay(150);
      await screenshot(cdp, "t4-compare-390-distance-charts.png");
      await navigate(cdp, `${origin}/`);
      await delay(1200);
      await screenshot(cdp, "t4-homepage-390.png");
    });
  });
});
