/**
 * T7 UI URL, storage, and share-link tests.
 * Run: node --test tests/expansion/t7/ui_url.test.mjs
 */
import assert from "node:assert/strict";
import { describe, test } from "node:test";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const url = await import(
  pathToFileURL(join(ROOT, "assets/expansion/features/quiz/url.js")).href
);

describe("T7 quiz URL state", () => {
  test("share links keep d, seed, and score only", () => {
    const search = url.writeQuizSearch({ d: "hard", seed: "abc123", score: 7 });
    assert.equal(search, "?d=hard&seed=abc123&score=7");
    const parsed = url.readQuizSearch(search);
    assert.deepEqual(
      { d: parsed.d, seed: parsed.seed, score: parsed.score },
      { d: "hard", seed: "abc123", score: 7 },
    );
    assert.equal(url.hasPersonalData(search), false);
    assert.equal(
      url.shareUrl({ d: "easy", seed: "seed-1", score: 10 }),
      "https://www.wreckship.me/quiz/?d=easy&seed=seed-1&score=10",
    );
  });

  test("difficulty alias is accepted and invalid values drop", () => {
    const parsed = url.readQuizSearch("?difficulty=medium&seed=ok_seed&score=99");
    assert.equal(parsed.d, "medium");
    assert.equal(parsed.seed, "ok_seed");
    assert.equal(parsed.score, null);
    assert.equal(url.parseDifficulty("EASY"), "easy");
    assert.equal(url.parseSeed("../etc"), null);
    assert.equal(url.parseScore("-1"), null);
  });

  test("personal keys are detected and never written", () => {
    assert.equal(url.hasPersonalData("?d=easy&email=a@b.c"), true);
    const written = url.writeQuizSearch({
      d: "easy",
      seed: "s1",
      score: 3,
      name: "Ada",
    });
    assert.equal(written.includes("name"), false);
    assert.equal(written.includes("Ada"), false);
  });

  test("best scores stay in a localStorage-shaped store", () => {
    const store = {
      data: {},
      getItem(key) {
        return this.data[key] ?? null;
      },
      setItem(key, value) {
        this.data[key] = String(value);
      },
    };
    url.writeBestScore(store, "easy", 4);
    url.writeBestScore(store, "easy", 2);
    url.writeBestScore(store, "hard", 9);
    const best = url.readBestScores(store);
    assert.equal(best.easy, 4);
    assert.equal(best.hard, 9);
    assert.equal(best.medium, null);
    assert.equal(store.data[url.BEST_KEY].includes("email"), false);
  });
});
