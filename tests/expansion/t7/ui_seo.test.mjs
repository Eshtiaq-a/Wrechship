/**
 * T7 quiz page SEO and crawlable markup.
 * Run: node --test tests/expansion/t7/ui_seo.test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { describe, test } from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const html = readFileSync(join(ROOT, "quiz/index.html"), "utf8");
const seo = await import(
  pathToFileURL(join(ROOT, "assets/expansion/features/quiz/seo.js")).href
);

describe("T7 quiz SEO", () => {
  test("canonical, Quiz JSON-LD, and crawlable intro are present", () => {
    assert.match(html, /rel="canonical" href="https:\/\/www\.wreckship\.me\/quiz\/"/);
    assert.match(html, /"@type": "Quiz"/);
    assert.match(html, /"@type": "WebPage"/);
    assert.equal(html.includes("aggregateRating"), false);
    assert.equal(/best quiz|guaranteed/i.test(html), false);
    assert.match(html, /Unknown casualties are not treated as zero/);
    assert.match(html, /How rounds are chosen/);
    assert.match(html, /href="\/globe\/"/);
    assert.match(html, /href="\/wreck\/titanic\/"/);
    assert.match(html, /href="\/deadliest\/"/);
    assert.match(html, /id="quiz-live"[^>]*aria-live="polite"/);
  });

  test("seo.js JSON-LD stays honest", () => {
    const ld = seo.quizJsonLd();
    const types = ld["@graph"].map((node) => node["@type"]);
    assert.ok(types.includes("Quiz"));
    assert.ok(types.includes("WebPage"));
    const quiz = ld["@graph"].find((node) => node["@type"] === "Quiz");
    assert.equal(quiz.url, "https://www.wreckship.me/quiz/");
    assert.equal(quiz.isAccessibleForFree, true);
    assert.equal("aggregateRating" in quiz, false);
  });
});
