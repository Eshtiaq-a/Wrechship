#!/usr/bin/env node
/**
 * T2 lead unit tests for timelineQuery.
 * Run: node tests/expansion/t2/lead_query.test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  timelineQuery,
  censusFromMeta,
  knownDeaths,
  deathsLabel,
  decadeOf,
  periodIdForYear,
  SIGNIFICANT_DEATHS_MIN,
} from "../../../assets/expansion/features/timeline/query.js";

const fixture = JSON.parse(
  readFileSync(join(dirname(fileURLToPath(import.meta.url)), "fixtures/timeline-index.json"), "utf8")
);

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
  console.log(`ok  ${name}`);
}

test("Titanic falls in the 1910s decade bucket", () => {
  const result = timelineQuery(fixture, {});
  const decade = result.dated.decades.find((d) => d.decade === 1910);
  assert.ok(decade, "expected 1910s bucket");
  assert.equal(decade.label, "1910s");
  const year = decade.years.find((y) => y.year === 1912);
  assert.ok(year, "expected 1912");
  assert.ok(year.rows.some((r) => r.slug === "titanic"));
  assert.equal(decadeOf(1912), 1910);
});

test("undated rows are never assigned a guessed year", () => {
  const sneaky = {
    rows: [
      {
        slug: "named-1912-but-undated",
        name: "Wreck of 1912",
        year: null,
        date: "1912-04-15",
        cls: "cargo",
        deaths: null,
      },
    ],
  };
  const result = timelineQuery(sneaky, {});
  assert.equal(result.dated.total, 0);
  assert.equal(result.undated.count, 1);
  assert.equal(result.undated.rows[0].year, null);
  assert.equal(result.dated.decades.length, 0);
});

test("fixture undated stay off the axis", () => {
  const result = timelineQuery(fixture, {});
  const datedSlugs = result.dated.decades.flatMap((d) => d.years.flatMap((y) => y.rows.map((r) => r.slug)));
  assert.equal(datedSlugs.includes("fixture-undated-unknown-deaths"), false);
  assert.equal(datedSlugs.includes("fixture-undated-known-deaths"), false);
  assert.ok(result.undated.count >= 2);
  for (const row of result.undated.rows) {
    assert.equal(row.year, null);
  }
});

test("unknown deaths are never treated as 0", () => {
  const unknown = fixture.rows.find((r) => r.slug === "fixture-unknown-deaths-1912");
  const zero = fixture.rows.find((r) => r.slug === "fixture-recorded-zero");
  assert.equal(knownDeaths(unknown), null);
  assert.equal(deathsLabel(unknown), "Unknown");
  assert.equal(knownDeaths(zero), 0);
  assert.equal(deathsLabel(zero), "0");
  const result = timelineQuery(fixture, { deathsMin: 1 });
  const slugs = [
    ...result.dated.decades.flatMap((d) => d.years.flatMap((y) => y.rows.map((r) => r.slug))),
    ...result.undated.rows.map((r) => r.slug),
  ];
  assert.equal(slugs.includes("fixture-unknown-deaths-1912"), false);
  assert.equal(slugs.includes("fixture-recorded-zero"), false);
});

test("deathsMin excludes unknown and keeps recorded values", () => {
  const result = timelineQuery(fixture, { deathsMin: 0, deathsMax: 0 });
  const slugs = result.dated.decades.flatMap((d) => d.years.flatMap((y) => y.rows.map((r) => r.slug)));
  assert.deepEqual(slugs, ["fixture-recorded-zero"]);
});

test("period filter uses audit ids and keeps Titanic out of 1914-1918", () => {
  assert.equal(periodIdForYear(1912), "1870-1913");
  assert.equal(periodIdForYear(1915), "1914-1918");
  const wwi = timelineQuery(fixture, { period: "1914-1918" });
  const slugs = wwi.dated.decades.flatMap((d) => d.years.flatMap((y) => y.rows.map((r) => r.slug)));
  assert.ok(slugs.includes("lusitania"));
  assert.equal(slugs.includes("titanic"), false);
  assert.equal(wwi.undated.count, 0);
});

test("WWII period includes Gustloff and is a year bucket", () => {
  const wwii = timelineQuery(fixture, { period: "1939-1945" });
  const slugs = wwii.dated.decades.flatMap((d) => d.years.flatMap((y) => y.rows.map((r) => r.slug)));
  assert.ok(slugs.includes("wilhelm-gustloff"));
  assert.equal(slugs.includes("titanic"), false);
});

test("from/to keeps Titanic in 1910-1919", () => {
  const result = timelineQuery(fixture, { from: 1910, to: 1919 });
  const slugs = result.dated.decades.flatMap((d) => d.years.flatMap((y) => y.rows.map((r) => r.slug)));
  assert.ok(slugs.includes("titanic"));
  assert.ok(slugs.includes("lusitania"));
  assert.equal(slugs.includes("wilhelm-gustloff"), false);
});

test("cls filter applies to dated rows", () => {
  const result = timelineQuery(fixture, { cls: "ferry" });
  const slugs = result.dated.decades.flatMap((d) => d.years.flatMap((y) => y.rows.map((r) => r.slug)));
  assert.ok(slugs.includes("titanic"));
  assert.equal(slugs.includes("fixture-unknown-deaths-1912"), false);
});

test("significant rule: threshold, deadliest set, unknown deaths excluded", () => {
  const result = timelineQuery(fixture, {});
  const slugs = result.significant.rows.map((r) => r.slug);
  assert.ok(slugs.includes("titanic"));
  assert.ok(slugs.includes("wilhelm-gustloff"));
  assert.equal(slugs.includes("fixture-unknown-deaths-1912"), false);
  assert.equal(slugs.includes("fixture-recorded-zero"), false);
  assert.equal(slugs.includes("fixture-range-deaths"), false);
  assert.equal(result.significant.threshold, SIGNIFICANT_DEATHS_MIN);
  assert.match(result.significant.rule, />= 100/);
});

test("notable slug can be significant without meeting the deaths threshold", () => {
  const result = timelineQuery(fixture, { notableSlugs: ["gribshunden"] });
  assert.ok(result.significant.rows.some((r) => r.slug === "gribshunden"));
});

test("yearFrom/yearTo aliases work", () => {
  const result = timelineQuery(fixture, { yearFrom: 1912, yearTo: 1912 });
  const slugs = result.dated.decades.flatMap((d) => d.years.flatMap((y) => y.rows.map((r) => r.slug)));
  assert.ok(slugs.includes("titanic"));
  assert.equal(result.dated.total, 2);
});

test("census counts come from meta or the loaded index, not hardcoded constants", () => {
  const fromMeta = censusFromMeta(fixture, { n: 12, knownYear: 10, unknownYear: 2 });
  assert.deepEqual(fromMeta, { n: 12, knownYear: 10, unknownYear: 2 });
  const fromRows = censusFromMeta(fixture, null);
  assert.equal(fromRows.n, 12);
  assert.equal(fromRows.knownYear, 10);
  assert.equal(fromRows.unknownYear, 2);
});

console.log(`\n${passed} passed`);
