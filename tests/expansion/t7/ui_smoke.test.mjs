/**
 * Headless Chrome smoke for /quiz/ at 1440 and 390.
 * Serves a local build, copies the quiz page into dist for the run
 * (Integration still owns build.mjs), and checks:
 *   - every displayed answer verifies against the expansion index
 *   - the same seed redraws the same first question
 *   - zero console errors
 *
 * Run after npm run build:
 *   node --test tests/expansion/t7/ui_smoke.test.mjs
 */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createReadStream, existsSync, mkdirSync, mkdtempSync, readFileSync, statSync, copyFileSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { dirname, join, extname, normalize } from "node:path";
import { describe, test } from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const DIST = join(ROOT, "dist");
const CHROME = process.env.CHROME_PATH || "/usr/local/bin/google-chrome";
const query = await import(
  pathToFileURL(join(ROOT, "assets/expansion/features/quiz/query.js")).href
);
const data = await import(pathToFileURL(join(ROOT, "assets/expansion/data.js")).href);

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
  ".woff2": "font/woff2",
  ".ico": "image/x-icon",
};

function stageQuiz() {
  mkdirSync(join(DIST, "quiz"), { recursive: true });
  copyFileSync(join(ROOT, "quiz/index.html"), join(DIST, "quiz/index.html"));
}

function resolveFile(urlPath) {
  const clean = decodeURIComponent((urlPath || "/").split("?")[0]);
  let rel = clean.replace(/^\/+/, "");
  if (!rel || rel.endsWith("/")) rel = join(rel, "index.html");
  const abs = normalize(join(DIST, rel));
  if (!abs.startsWith(DIST)) return null;
  if (existsSync(abs) && statSync(abs).isFile()) return abs;
  const asDir = join(abs, "index.html");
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
      res.writeHead(200, { "content-type": MIME[extname(file).toLowerCase()] || "application/octet-stream" });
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

async function waitPort(url, ms) {
  const start = Date.now();
  while (Date.now() - start < ms) {
    try {
      const res = await fetch(url);
      if (res.ok) return res.json();
    } catch {}
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error(`timeout waiting for ${url}`);
}

async function withPage(cdp, url, width, height, fn) {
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
    height,
    deviceScaleFactor: 1,
    mobile: width <= 390,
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
  const r = await cdp.send(
    "Runtime.evaluate",
    { expression, returnByValue: true, awaitPromise: true },
    sessionId,
  );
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

async function launchChrome() {
  const userData = mkdtempSync(join(tmpdir(), "quiz-smoke-"));
  const chrome = spawn(
    CHROME,
    [
      "--headless=new",
      "--no-sandbox",
      "--disable-dev-shm-usage",
      "--remote-debugging-port=0",
      `--user-data-dir=${userData}`,
      "--window-size=1440,900",
      "about:blank",
    ],
    { stdio: ["ignore", "pipe", "pipe"] },
  );
  const port = await new Promise((resolve, reject) => {
    const onData = (buf) => {
      const m = String(buf).match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//);
      if (m) resolve(Number(m[1]));
    };
    chrome.stderr.on("data", onData);
    chrome.stdout.on("data", onData);
    chrome.on("exit", (code) => reject(new Error(`chrome exited ${code}`)));
    setTimeout(() => reject(new Error("chrome debug port timeout")), 15000);
  });
  const ver = await waitPort(`http://127.0.0.1:${port}/json/version`, 5000);
  const ws = new WebSocket(ver.webSocketDebuggerUrl);
  await new Promise((res, rej) => {
    ws.onopen = res;
    ws.onerror = rej;
  });
  return { chrome, cdp: new Cdp(ws) };
}

describe("T7 quiz Chrome smoke", { timeout: 120000 }, () => {
  test("1440 and 390 seeded rounds verify against the index", async (t) => {
    if (!existsSync(join(DIST, "data/expansion/index.json"))) {
      t.skip("run npm run build first");
      return;
    }
    if (!existsSync(CHROME)) {
      t.skip("Chrome missing");
      return;
    }
    stageQuiz();
    const raw = JSON.parse(readFileSync(join(DIST, "data/expansion/index.json"), "utf8"));
    const meta = JSON.parse(readFileSync(join(DIST, "data/expansion/meta.json"), "utf8"));
    const index = data.normalizeIndex(raw, meta);
    const bank = JSON.parse(readFileSync(join(ROOT, "data/expansion/quiz/bank.json"), "utf8"));
    query.setQuizBank(bank);

    const { server, origin } = await startServer();
    const { chrome, cdp } = await launchChrome();
    try {
      for (const width of [1440, 390]) {
        const height = width === 390 ? 844 : 900;
        const seed = "smoke-seed-7";
        await withPage(cdp, `${origin}/quiz/?d=medium&seed=${seed}`, width, height, async ({ sessionId, errors }) => {
          const ready = await waitFor(
            cdp,
            sessionId,
            `(() => {
              const q = window.WreckshipQuiz;
              const prompt = document.querySelector('.quiz-prompt');
              const choices = [...document.querySelectorAll('.quiz-choice')];
              if (!q || !q.questions || !q.questions.length || !prompt || choices.length !== 4) return null;
              return {
                prompt: prompt.textContent,
                choices: choices.map((btn) => btn.getAttribute('data-choice-value')),
                minH: Math.min(...choices.map((btn) => btn.getBoundingClientRect().height)),
                overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
                live: !!document.getElementById('quiz-live'),
                questions: q.questions,
              };
            })()`,
            20000,
          );
          assert.equal(ready.choices.length, 4, `${width}: four choices`);
          assert.ok(ready.minH >= 44, `${width}: tap target ${ready.minH}`);
          assert.equal(ready.overflow, false, `${width}: horizontal overflow`);
          assert.equal(ready.live, true);

          const expected = query.buildQuiz(index, "medium", seed);
          assert.deepEqual(
            ready.questions.map((item) => item.id),
            expected.questions.map((item) => item.id),
            `${width}: seed mismatch`,
          );

          for (let i = 0; i < ready.questions.length; i += 1) {
            const shown = await waitFor(
              cdp,
              sessionId,
              `(() => {
                const prompt = document.querySelector('.quiz-prompt');
                const choices = [...document.querySelectorAll('.quiz-choice')].map((btn) => btn.getAttribute('data-choice-value'));
                const stage = document.querySelector('.quiz-stage');
                if (!prompt || choices.length !== 4 || !stage) return null;
                return {
                  prompt: prompt.textContent,
                  choices,
                  answerIndex: Number(stage.getAttribute('data-answer-index')),
                  type: stage.getAttribute('data-question-type'),
                };
              })()`,
              8000,
            );
            const question = expected.questions[i];
            assert.equal(shown.prompt, question.prompt);
            assert.deepEqual(shown.choices, question.choices.map(String));
            const verified = query.verifyQuestionAgainstIndex(index, question);
            assert.equal(verified.ok, true, verified.errors.join("; "));
            const answer = shown.choices[shown.answerIndex];
            if (question.type === "deaths") {
              assert.match(String(answer), /^-?\d+$/);
              const fact = question.facts.find((item) => item.field === "deaths");
              const row = data.getBySlug(index, fact.slug);
              assert.equal(data.deathsKind(row), "integer");
              assert.equal(String(row.deaths), String(answer));
            }
            await evalJson(
              cdp,
              sessionId,
              `document.querySelector('.quiz-choice[data-choice-index="${shown.answerIndex}"]').click()`,
            );
            await waitFor(
              cdp,
              sessionId,
              `(() => {
                const fb = document.getElementById('quiz-feedback');
                const link = fb && fb.querySelector('a[href^="/wreck/"]');
                return fb && !fb.hidden && link ? { text: fb.innerText, href: link.getAttribute('href') } : null;
              })()`,
              5000,
            );
            if (i + 1 < ready.questions.length) {
              await evalJson(cdp, sessionId, `document.getElementById('quiz-next').click()`);
            } else {
              await evalJson(cdp, sessionId, `document.getElementById('quiz-next').click()`);
            }
          }

          const score = await waitFor(
            cdp,
            sessionId,
            `(() => {
              const num = document.querySelector('.quiz-score-num');
              const params = new URLSearchParams(location.search);
              if (!num) return null;
              return {
                text: num.textContent,
                d: params.get('d'),
                seed: params.get('seed'),
                score: params.get('score'),
                personal: params.has('name') || params.has('email'),
              };
            })()`,
            8000,
          );
          assert.equal(score.d, "medium");
          assert.equal(score.seed, seed);
          assert.equal(score.personal, false);
          assert.match(score.text, /\d+ of \d+/);
          assert.equal(errors.length, 0, `${width} console: ${errors.join(" | ")}`);
        });

        await withPage(cdp, `${origin}/quiz/?d=medium&seed=${seed}`, width, height, async ({ sessionId, errors }) => {
          const again = await waitFor(
            cdp,
            sessionId,
            `document.querySelector('.quiz-prompt') && document.querySelector('.quiz-prompt').textContent`,
            15000,
          );
          const first = query.buildQuiz(index, "medium", seed).questions[0].prompt;
          assert.equal(again, first, `${width}: deterministic seed`);
          assert.equal(errors.length, 0, `${width} reload console: ${errors.join(" | ")}`);
        });
      }
    } finally {
      try { cdp.ws.close(); } catch {}
      chrome.kill("SIGKILL");
      server.close();
    }
  });
});
