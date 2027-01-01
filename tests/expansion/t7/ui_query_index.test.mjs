/**
 * T7 UI consumes the real expansion index through shared normalizeIndex
 * and deathsKind. Casualty answers are integers only.
 *
 * Run: node --test tests/expansion/t7/ui_query_index.test.mjs
 */
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { describe, test } from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const query = await import(
  pathToFileURL(join(ROOT, "assets/expansion/features/quiz/query.js")).href
);
const data = await import(pathToFileURL(join(ROOT, "assets/expansion/data.js")).href);
const bank = JSON.parse(readFileSync(join(ROOT, "data/expansion/quiz/bank.json"), "utf8"));
query.setQuizBank(bank);

const fixture = JSON.parse(readFileSync(join(ROOT, "tests/fixtures/expansion/index.json"), "utf8"));
const deathsText = JSON.parse(
  readFileSync(join(ROOT, "tests/fixtures/expansion/deaths-text.json"), "utf8"),
);

function columnsFromRows(rows) {
  const fields = [
    "name",
    "year",
    "date",
    "lat",
    "lon",
    "cls",
    "deaths",
    "deathsText",
    "seaId",
    "precision",
    "periodId",
    "regionId",
    "oceanId",
  ];
  const dictFields = ["cls", "precision", "seaId", "periodId", "regionId", "oceanId"];
  const dicts = {};
  const columns = {};
  for (const field of fields) {
    if (dictFields.includes(field)) {
      const table = [];
      const map = new Map();
      columns[field] = rows.map((row) => {
        const value = row[field];
        if (value == null) return null;
        if (!map.has(value)) {
          map.set(value, table.length);
          table.push(value);
        }
        return map.get(value);
      });
      dicts[field] = table;
    } else {
      columns[field] = rows.map((row) => row[field] ?? null);
    }
  }
  const slugExceptions = {};
  rows.forEach((row, i) => {
    if (data.slugifyName(row.name) !== row.slug) slugExceptions[String(i)] = row.slug;
  });
  return {
    format: "columns-v1",
    n: rows.length,
    fields,
    dicts,
    columns,
    slugExceptions,
  };
}

describe("T7 quiz index wiring", () => {
  test("shared deathsKind gates integer casualty answers", () => {
    assert.equal(data.deathsKind({ deaths: 0 }), "integer");
    assert.equal(query.knownIntegerDeaths({ deaths: 0 }), 0);
    assert.equal(query.knownIntegerDeaths({ deaths: null }), null);
    assert.equal(
      query.knownIntegerDeaths({ deaths: null, deathsText: "4800-7000" }),
      null,
    );
    for (const row of deathsText.rows) {
      const kind = data.deathsKind(row);
      if (kind !== "integer") {
        assert.equal(query.knownIntegerDeaths(row), null, `${row.slug} ${kind}`);
      }
    }
  });

  test("columns-v1 fixture expands and builds a deterministic round", () => {
    const columns = columnsFromRows(fixture.rows);
    const expanded = data.normalizeIndex(columns);
    assert.equal(expanded.n, fixture.rows.length);
    const rows = query.normalizeIndex(columns);
    assert.equal(rows.length, fixture.rows.length);
    assert.equal(rows[0].slug, fixture.rows[0].slug);

    const a = query.buildQuiz(columns, "medium", "ui-seed-1");
    const b = query.buildQuiz(columns, "medium", "ui-seed-1");
    assert.deepEqual(a, b);
    assert.ok(a.questions.length > 0);
    for (const question of a.questions) {
      const verified = query.verifyQuestionAgainstIndex(columns, question);
      assert.equal(verified.ok, true, verified.errors.join("; "));
      if (question.type === "deaths") {
        const fact = question.facts.find((item) => item.field === "deaths");
        const row = data.getBySlug(expanded, fact.slug);
        assert.equal(data.deathsKind(row), "integer");
        assert.equal(Number.isInteger(known(question)), true);
      }
    }
  });

  test("range and text deaths never become casualty answers", () => {
    const mixed = {
      n: fixture.rows.length + deathsText.rows.length,
      rows: fixture.rows.concat(deathsText.rows),
    };
    const built = query.buildQuiz(mixed, "medium", "deaths-honesty");
    for (const question of built.questions) {
      if (question.type !== "deaths") continue;
      const answer = String(question.choices[question.answerIndex]);
      assert.match(answer, /^-?\d+$/);
      const fact = question.facts.find((item) => item.field === "deaths");
      const row = query.rowBySlug(mixed, fact.slug);
      assert.equal(data.deathsKind(row), "integer");
    }
    const blob = JSON.stringify(built);
    assert.equal(blob.includes("4800-7000"), false);
    assert.equal(blob.includes("470 (est. 1600)"), false);
  });

  test("production columns-v1 index builds verifiable questions when present", (t) => {
    const indexPath = join(ROOT, "dist/data/expansion/index.json");
    const metaPath = join(ROOT, "dist/data/expansion/meta.json");
    if (!existsSync(indexPath) || !existsSync(metaPath)) {
      t.skip("dist expansion index missing; run npm run build");
      return;
    }
    const raw = JSON.parse(readFileSync(indexPath, "utf8"));
    const meta = JSON.parse(readFileSync(metaPath, "utf8"));
    assert.equal(raw.format, "columns-v1");
    const index = data.normalizeIndex(raw, meta);
    assert.equal(index.n, 20938);
    const built = query.buildQuiz(index, "easy", "prod-seed");
    const again = query.buildQuiz(raw, "easy", "prod-seed");
    assert.deepEqual(
      built.questions.map((q) => q.id),
      again.questions.map((q) => q.id),
    );
    assert.equal(built.questions.length, 10);
    for (const question of built.questions) {
      const verified = query.verifyQuestionAgainstIndex(index, question);
      assert.equal(verified.ok, true, `${question.id}: ${verified.errors.join("; ")}`);
      if (question.type === "deaths") {
        const fact = question.facts.find((item) => item.field === "deaths");
        const row = data.getBySlug(index, fact.slug);
        assert.equal(data.deathsKind(row), "integer");
        assert.equal(String(question.choices[question.answerIndex]), String(row.deaths));
      }
    }
  });
});

function known(question) {
  return Number(question.choices[question.answerIndex]);
}
