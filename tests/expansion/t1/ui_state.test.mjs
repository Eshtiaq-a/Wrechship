/**
 * Discover URL state helpers and casualty-kind query wiring.
 * Run: node --test tests/expansion/t1/ui_state.test.mjs
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readState, writeState } from "../../../assets/expansion/url-state.js";
import { deathsKind } from "../../../assets/expansion/data.js";
import { discoverQuery } from "../../../assets/expansion/features/discover/query.js";
import { sortNameKey } from "../../../assets/expansion/features/discover/query.js";
import {
  DISCOVER_SCHEMA,
  casualtyBadge,
  compareHref,
  toQueryState,
  yearBadge,
} from "../../../assets/expansion/features/discover/ui.js";

const ROOT = dirname(fileURLToPath(import.meta.url));
const FIXTURE = JSON.parse(
  readFileSync(join(ROOT, "fixtures/mini-index.json"), "utf8"),
);

const TEXT_ROW = {
  slug: "text-figure-hulk",
  name: "Text Figure Hulk",
  year: 1901,
  date: "1901",
  lat: 1,
  lon: 1,
  cls: "cargo",
  deaths: null,
  deathsText: "500+",
  seaId: "north-sea",
  precision: "approx",
  periodId: "1870-1913",
  regionId: "north-sea",
  oceanId: "atlantic",
};

describe("discover URL state", () => {
  it("round-trips shared keys including deaths=range and deaths=text", () => {
    const written = writeState(
      {
        q: "ferry",
        year: 1912,
        cls: "ferry",
        deaths: "range",
        sea: "baltic-sea",
        region: "baltic",
        ocean: "atlantic",
        sort: "-year",
        page: 2,
      },
      DISCOVER_SCHEMA,
    );
    const read = readState(written, DISCOVER_SCHEMA);
    const query = toQueryState(read);
    assert.equal(query.q, "ferry");
    assert.equal(query.year, 1912);
    assert.equal(query.cls, "ferry");
    assert.equal(query.deaths, "range");
    assert.equal(query.sort, "-year");
    assert.equal(query.page, 2);

    const textQs = writeState({ deaths: "text" }, DISCOVER_SCHEMA);
    assert.equal(textQs, "deaths=text");
    assert.equal(toQueryState(readState("?deaths=text", DISCOVER_SCHEMA)).deaths, "text");
  });

  it("restores year=1912 and cls=ferry from a query string", () => {
    const query = toQueryState(readState("?year=1912&cls=ferry", DISCOVER_SCHEMA));
    const result = discoverQuery(FIXTURE, query);
    assert.deepEqual(
      result.rows.map((r) => r.slug).sort(),
      ["ferry-unknown-deaths", "titanic"],
    );
  });

  it("omits the default notable sort from the URL", () => {
    assert.equal(writeState({}, DISCOVER_SCHEMA), "");
    assert.equal(toQueryState(readState("", DISCOVER_SCHEMA)).sort, null);
    const result = discoverQuery(FIXTURE, {});
    assert.equal(result.rows[0].slug, "wilhelm-gustloff");
  });

  it("sorts names ignoring leading quotes and brackets", () => {
    assert.equal(sortNameKey('"Glenlyon"'), "glenlyon");
    assert.equal(sortNameKey("(Barge) No 3"), "barge) no 3");
    const rows = [
      { ...FIXTURE.rows[0], slug: "quoted", name: '"Glenlyon"', deaths: 1 },
      { ...FIXTURE.rows[0], slug: "alpha", name: "Alpha", deaths: 1 },
    ];
    const result = discoverQuery(rows, { sort: "name" });
    assert.deepEqual(
      result.rows.map((r) => r.slug),
      ["alpha", "quoted"],
    );
  });

  it("labels casualty and year badges with what they mean", () => {
    assert.equal(casualtyBadge({ deaths: null, deathsText: null }), "Casualties: Unknown");
    assert.equal(casualtyBadge({ deaths: 1500, deathsText: "1500" }), "Casualties: 1,500");
    assert.equal(
      casualtyBadge({ deaths: null, deathsText: "100-200" }),
      "Casualties: 100-200 (range)",
    );
    assert.equal(
      casualtyBadge({ deaths: null, deathsText: "500+" }),
      "Casualties: 500+ (recorded text)",
    );
    assert.equal(yearBadge({ year: null }), "Year unknown");
    assert.equal(yearBadge({ year: 1912 }), "1912");
  });

  it("builds a compare URL only when two ids are present", () => {
    assert.equal(compareHref(["titanic"]), "/compare/");
    assert.equal(
      compareHref(["titanic", "estonia"]),
      "/compare/?ids=titanic,estonia",
    );
  });
});

describe("shared deathsKind on discoverQuery", () => {
  it("classifies text figures with the shared helper and filters deaths=text", () => {
    const index = { n: FIXTURE.rows.length + 1, rows: [...FIXTURE.rows, TEXT_ROW] };
    assert.equal(deathsKind(TEXT_ROW), "text");
    const unknown = discoverQuery(index, { deaths: "unknown" });
    assert.equal(
      unknown.rows.some((r) => r.slug === "text-figure-hulk"),
      false,
    );
    const text = discoverQuery(index, { deaths: "text", sort: "name" });
    assert.equal(text.total, 1);
    assert.equal(text.rows[0].slug, "text-figure-hulk");
    assert.equal(text.unknownDeaths, 0);
    assert.equal(text.facets.deaths.recordedText, 1);
  });

  it("keeps casualty min=1 excluding Unknown", () => {
    const result = discoverQuery(FIXTURE, { deathsMin: 1 });
    assert.equal(result.unknownDeaths, 0);
    assert.equal(
      result.rows.some((r) => deathsKind(r) === "unknown"),
      false,
    );
  });
});
