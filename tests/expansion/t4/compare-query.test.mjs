import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import {
  compareQuery,
  casualtyHighlight,
  normalizeIndex,
  searchIndex,
  knownDeaths,
  deathsLabel,
  resolveRow,
  expandColumnsV1,
} from "../../../assets/expansion/features/compare/query.js";
import { formatNumber } from "../../../assets/expansion/features/compare/format.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const fixture = JSON.parse(readFileSync(join(root, "tests/expansion/t4/fixtures/index.json"), "utf8"));
const meta = JSON.parse(readFileSync(join(root, "tests/expansion/t4/fixtures/meta.json"), "utf8"));
const index = normalizeIndex(fixture, meta);

describe("compareQuery", () => {
  it("resolves two known wrecks and keeps catalogue dates", () => {
    const two = compareQuery(index, ["titanic", "bismarck"]);
    assert.equal(two.rows.length, 2);
    assert.equal(two.missing.length, 0);
    assert.equal(two.rows[0].display.casualtiesKnown, 1500);
    assert.equal(two.rows[0].display.casualties, "1,500");
    assert.equal(two.rows[0].display.date, "1912-04-15");
    assert.equal(two.rows[0].display.href, "/wreck/titanic/");
  });

  it("compares three wrecks in request order", () => {
    const three = compareQuery(index, ["titanic", "lusitania", "estonia"]);
    assert.equal(three.rows.map((row) => row.slug).join(","), "titanic,lusitania,estonia");
    assert.equal(three.rows[2].display.date, "28 September 1994");
  });

  it("never ranks Unknown casualties", () => {
    const unknownPair = compareQuery(index, ["canadian-lass", "ins-khukri"]);
    assert.ok(unknownPair.rows.every((row) => row.display.casualties === "Unknown" && row.display.casualtiesUnknown));
    assert.equal(casualtyHighlight(unknownPair.rows).enabled, false);
    assert.ok(unknownPair.rows.every((row) => knownDeaths(row) === null && row.deaths !== 0));
    assert.equal(compareQuery(index, ["ins-khukri", "titanic"]).rows[0].display.date, "9 December 1971");
  });

  it("keeps ranges as ranges and formats them", () => {
    const rangePair = compareQuery(index, ["cap-arcona", "titanic"]);
    assert.equal(rangePair.rows[0].display.casualties, "4,800–7,000");
    assert.equal(rangePair.rows[0].display.casualtiesRange, true);
    assert.equal(rangePair.rows[0].display.date, "3 May 1945");
    assert.equal(casualtyHighlight(rangePair.rows).enabled, false);
  });

  it("keeps recorded zero and highlights only when every count is known", () => {
    const zeroKnown = compareQuery(index, ["torrey-canyon", "lusitania"]);
    assert.equal(zeroKnown.rows[0].display.casualtiesKnown, 0);
    assert.equal(zeroKnown.rows[0].display.casualties, "0");
    assert.equal(casualtyHighlight(zeroKnown.rows).enabled, true);
    assert.equal(casualtyHighlight(zeroKnown.rows).winners.join(","), "lusitania");
    assert.equal(compareQuery(index, ["titanic", "canadian-lass"]).rows.length, 2);
    assert.equal(casualtyHighlight(compareQuery(index, ["titanic", "canadian-lass"]).rows).enabled, false);
  });

  it("reports missing ids and collapses duplicates", () => {
    const missing = compareQuery(index, ["titanic", "not-a-real-slug"]);
    assert.equal(missing.rows.length, 1);
    assert.equal(missing.missing[0], "not-a-real-slug");
    assert.equal(compareQuery(index, ["titanic", "titanic", "bismarck"]).rows.length, 2);
  });

  it("resolves legacy names, aliases, and catalogue-only wrecks", () => {
    assert.equal(resolveRow(index, "rms-titanic")?.slug, "titanic");
    assert.equal(resolveRow(index, "dongfang-zhi-xing")?.slug, "dong-fang-zhi-xing");
    assert.equal(resolveRow(index, "estonia")?.slug, "estonia");
    assert.equal(resolveRow(index, "prestonian")?.name, "Prestonian");
    assert.equal(compareQuery(index, ["canadian-lass", "titanic"]).rows[0].slug, "canadian-lass");
  });

  it("uses meta label tables instead of raw derived ids", () => {
    const derived = compareQuery(index, ["titanic", "wilhelm-gustloff"]);
    assert.equal(derived.rows[0].display.sea, "North Atlantic, off Newfoundland");
    assert.equal(derived.rows[0].display.ocean, "Atlantic Ocean");
    assert.equal(derived.rows[1].display.sea, "Baltic Sea, off Stolpmünde (Ustka), Poland");
    assert.equal(derived.rows[1].display.region, "Europe (derived)");
    assert.equal(derived.rows[0].display.regionDerived, true);
    assert.notEqual(derived.rows[0].display.sea, "north-atlantic-off-newfoundland");
    assert.equal(derived.rows[1].display.country, "Unavailable");
    assert.equal(derived.rows[0].display.cause, "Unavailable");
    assert.equal(derived.rows[0].display.conflict, "Unavailable");
    assert.equal(derived.rows[0].display.significance, "Notable set");
  });

  it("shows labelled derived country and hides unlabelled country", () => {
    const derived = compareQuery(index, ["derived-country-probe", "titanic"]);
    assert.equal(derived.rows[0].display.country, "united-kingdom");
    assert.equal(derived.rows[0].display.countryDerived, true);
    const unlabelled = compareQuery(index, ["unlabelled-country-probe", "titanic"]);
    assert.equal(unlabelled.rows[0].display.country, "Unavailable");
  });

  it("searches names and keeps XSS payloads as text", () => {
    assert.ok(searchIndex(index, "canadian lass").some((row) => row.slug === "canadian-lass"));
    const titanicSearch = searchIndex(index, "titanic");
    assert.ok(titanicSearch.some((row) => row.slug === "titanic"));
    assert.ok(titanicSearch.some((row) => row.slug === "titanic-2"));
    assert.ok(compareQuery(index, ["xss-probe", "titanic"]).rows[0].name.includes("<img"));
  });

  it("formats numbers through the shared formatter contract", () => {
    assert.equal(formatNumber(1500), "1,500");
    assert.equal(formatNumber(9343), "9,343");
    assert.equal(deathsLabel({ deaths: null }), "Unknown");
    assert.equal(deathsLabel({ deaths: null, deathsText: "4800-7000" }), "4,800–7,000");
    assert.equal(deathsLabel({ deaths: 9400 }), "9,400");
  });

  it("expands columns-v1 index rows", () => {
    const packed = {
      n: 1,
      format: "columns-v1",
      dicts: {
        cls: ["ferry"],
        precision: ["exact"],
        seaId: ["north-atlantic-off-newfoundland"],
        periodId: ["1870-1913"],
        regionId: [],
        oceanId: ["atlantic"],
      },
      columns: {
        name: ["RMS Titanic"],
        year: [1912],
        date: ["1912-04-15"],
        lat: [41.7255],
        lon: [-49.9469],
        cls: [0],
        deaths: [1500],
        deathsText: [null],
        seaId: [0],
        precision: [0],
        periodId: [0],
        regionId: [null],
        oceanId: [0],
      },
      slugExceptions: { 0: "titanic" },
    };
    const rows = expandColumnsV1(packed);
    assert.equal(rows[0].slug, "titanic");
    assert.equal(rows[0].seaId, "north-atlantic-off-newfoundland");
    const expanded = normalizeIndex(packed, meta);
    assert.equal(compareQuery(expanded, ["titanic", "titanic"]).rows[0].display.ocean, "Atlantic Ocean");
  });
});
