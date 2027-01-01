/**
 * Headless Chrome smoke for /timeline/ on a local production build.
 * Serves dist/ and copies the timeline shell into the served tree for this run
 * because Integration still owns build.mjs page copying.
 *
 * Run: node --test tests/expansion/t2/ui_chrome.test.mjs
 */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import {
  createReadStream,
  existsSync,
  mkdirSync,
  mkdtempSync,
  copyFileSync,
  statSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { after, before, describe, test } from "node:test";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const DIST = path.join(ROOT, "dist");
const CHROME = process.env.CHROME_PATH || "/usr/local/bin/google-chrome";
const ARTIFACTS = "/opt/cursor/artifacts";
const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".webp": "image/webp",
  ".ico": "image/x-icon",
  ".txt": "text/plain; charset=utf-8",
  ".xml": "application/xml; charset=utf-8",
};

function ensureTimelineInDist() {
  if (!existsSync(path.join(DIST, "data/expansion/index.json"))) {
    throw new Error("missing dist/data/expansion/index.json — run npm run build first");
  }
  mkdirSync(path.join(DIST, "timeline"), { recursive: true });
  copyFileSync(path.join(ROOT, "timeline/index.html"), path.join(DIST, "timeline/index.html"));
  mkdirSync(path.join(DIST, "assets/expansion/features/timeline"), { recursive: true });
  for (const file of ["ui.js", "page.css", "query.js", "url.js", "copy.js", "seo.js"]) {
    copyFileSync(
      path.join(ROOT, "assets/expansion/features/timeline", file),
      path.join(DIST, "assets/expansion/features/timeline", file)
    );
  }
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
      res.writeHead(200, { "content-type": MIME[path.extname(file).toLowerCase()] || "application/octet-stream" });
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
  const profile = mkdtempSync(path.join(tmpdir(), "t2-smoke-"));
  const port = 9400 + Math.floor(Math.random() * 200);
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
    } else if (msg.method === "Log.entryAdded" && msg.params.entry?.level === "error") {
      errors.push(msg.params.entry.text);
    }
  };
  cdp.listeners.push(onEvent);
  await cdp.send("Runtime.enable", {}, sessionId);
  await cdp.send("Page.enable", {}, sessionId);
  await cdp.send("Log.enable", {}, sessionId);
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
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`timeout waiting for ${expression}: ${JSON.stringify(last)}`);
}

async function screenshot(cdp, sessionId, file) {
  mkdirSync(ARTIFACTS, { recursive: true });
  const shot = await cdp.send("Page.captureScreenshot", { format: "png", fromSurface: true }, sessionId);
  const dest = path.join(ARTIFACTS, file);
  writeFileSync(dest, Buffer.from(shot.data, "base64"));
  return dest;
}

async function smoke(cdp, origin, width, shotName) {
  await withPage(cdp, `${origin}/timeline/`, width, async ({ sessionId, errors }) => {
    await waitFor(cdp, sessionId, `Boolean(document.querySelector("[data-decade]"))`, 20000);
    const initial = await evalJson(
      cdp,
      sessionId,
      `(() => {
        const axis = document.querySelector(".tl-axis");
        const undated = document.getElementById("tl-undated");
        const census = document.getElementById("timeline-census");
        return {
          decades: [...document.querySelectorAll("[data-decade]")].map((n) => n.getAttribute("data-decade")),
          axisHasUnknownYear: axis ? /Unknown year/.test(axis.textContent) : true,
          undatedHeading: undated ? undated.querySelector("h2").textContent : "",
          census: census ? census.textContent : "",
          wwii: [...document.querySelectorAll("[data-period]")].some((n) => n.textContent.includes("1939–1945 (Second World War years)")),
          overflow: document.documentElement.scrollWidth <= ${width} + 8,
        };
      })()`
    );
    assert.ok(initial.decades.includes("1910"), "1910s decade missing");
    assert.ok(initial.decades.some((d) => Number(d) < 1800), "pre-1800 decades stay on the axis");
    const defaultView = await evalJson(
      cdp,
      sessionId,
      `(() => {
        const axis = document.querySelector(".tl-axis");
        const start = axis && (axis.querySelector('[data-decade="1800"]') || [...axis.querySelectorAll("[data-decade]")].find((n) => Number(n.getAttribute("data-decade")) >= 1800));
        if (!axis || !start) return { ok: false };
        const a = axis.getBoundingClientRect();
        const s = start.getBoundingClientRect();
        const horizontal = axis.scrollWidth > axis.clientWidth + 4;
        if (!horizontal) {
          return { ok: s.top < window.innerHeight && s.bottom > 0, scroll: window.scrollY, horizontal: false };
        }
        return {
          ok: s.left >= a.left - 8 && s.left <= a.left + 120,
          scroll: axis.scrollLeft,
          horizontal: true,
        };
      })()`
    );
    assert.equal(defaultView.ok, true, "default axis view starts at the 1800s");
    if (defaultView.horizontal) {
      assert.ok(defaultView.scroll > 0, "earlier decades remain reachable by scroll");
    }
    const scales = await evalJson(
      cdp,
      sessionId,
      `[...document.querySelectorAll(".tl-bar")].map((n) => Number(getComputedStyle(n).getPropertyValue("--tl-scale")))`
    );
    assert.ok(scales.every((n) => n >= 0.22), "decade bars keep a minimum visible scale");
    assert.ok(new Set(scales.map((n) => n.toFixed(3))).size > 1, "decade bars are not all the same height");
    assert.equal(initial.axisHasUnknownYear, false);
    assert.match(initial.undatedHeading, /Year unknown \(16,602\)/);
    assert.match(initial.census, /16,602/);
    assert.equal(initial.wwii, true);
    assert.equal(initial.overflow, true, `horizontal overflow at ${width}`);

    await evalJson(cdp, sessionId, `document.querySelector('[data-decade="1910"]').click()`);
    await waitFor(cdp, sessionId, `Boolean(document.querySelector('[data-year="1912"]'))`, 8000);
    await evalJson(cdp, sessionId, `document.querySelector('[data-year="1912"]').click()`);
    await waitFor(cdp, sessionId, `document.body.textContent.includes("RMS Titanic")`, 8000);
    const titanic = await evalJson(
      cdp,
      sessionId,
      `(() => {
        const panel = document.getElementById("tl-year-1912");
        const axis = document.querySelector(".tl-axis");
        return {
          inYear: panel ? panel.textContent.includes("RMS Titanic") : false,
          inAxisChrome: axis ? axis.textContent.includes("RMS Titanic") : false,
          href: panel ? (panel.querySelector('a[href="/wreck/titanic/"]') || {}).href || "" : "",
        };
      })()`
    );
    assert.equal(titanic.inYear, true);
    assert.match(titanic.href, /\/wreck\/titanic\/$/);
    await screenshot(cdp, sessionId, shotName);
    assert.deepEqual(errors, [], errors.join(" | "));
  });
}

describe("timeline production smoke", () => {
  let server;
  let origin;
  let chrome;

  before(async () => {
    ensureTimelineInDist();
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

  test("1440 real data: Titanic in the 1910s, undated separate, no console errors", async () => {
    await smoke(chrome.cdp, origin, 1440, "t2-timeline-1440.png");
  });

  test("390 real data: Titanic in the 1910s, undated separate, no console errors", async () => {
    await smoke(chrome.cdp, origin, 390, "t2-timeline-390.png");
  });

  test("URL round-trip restores yearFrom/yearTo/period/sig", async () => {
    await withPage(chrome.cdp, `${origin}/timeline/?yearFrom=1910&yearTo=1919&period=1870-1913&sig=1`, 1440, async ({ sessionId, errors }) => {
      await waitFor(chrome.cdp, sessionId, `Boolean(document.querySelector("[data-decade]"))`, 20000);
      const restored = await evalJson(
        chrome.cdp,
        sessionId,
        `(() => ({
          from: document.getElementById("tl-from").value,
          to: document.getElementById("tl-to").value,
          period: document.querySelector('[data-period="1870-1913"]').getAttribute("aria-pressed"),
          search: location.search,
          decades: [...document.querySelectorAll("[data-decade]")].map((n) => n.getAttribute("data-decade")),
          undatedHidden: document.getElementById("tl-undated").textContent.includes("hides the year-unknown list"),
          sig: document.getElementById("tl-significant").checked,
        }))()`
      );
      assert.equal(restored.from, "1910");
      assert.equal(restored.to, "1919");
      assert.equal(restored.period, "true");
      assert.equal(restored.sig, true);
      assert.match(restored.search, /yearFrom=1910/);
      assert.match(restored.search, /yearTo=1919/);
      assert.match(restored.search, /period=1870-1913/);
      assert.match(restored.search, /sig=1/);
      assert.deepEqual(restored.decades, ["1910"]);
      assert.equal(restored.undatedHidden, true);
      await screenshot(chrome.cdp, sessionId, "t2-timeline-url-roundtrip.png");

      await evalJson(
        chrome.cdp,
        sessionId,
        `document.querySelector('[data-period="1939-1945"]').click()`
      );
      await waitFor(
        chrome.cdp,
        sessionId,
        `location.search.includes("period=1939-1945")`,
        8000
      );
      const written = await evalJson(chrome.cdp, sessionId, `location.search`);
      assert.match(written, /period=1939-1945/);
      assert.match(written, /yearFrom=1910/);
      assert.equal(written.includes("from="), false);
      assert.deepEqual(errors, [], errors.join(" | "));
    });
  });
});
