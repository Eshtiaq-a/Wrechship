/**
 * T1 discoverQuery unit tests.
 * Run: node --test tests/expansion/t1/query.test.mjs
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import {
  PAGE_SIZE,
  discoverQuery,
  foldText,
  knownDeaths,
  deathsKind,
  deathsBounds,
  normalizeState,
  relevanceScore,
} from "../../../assets/expansion/features/discover/query.js";

const ROOT = dirname(fileURLToPath(import.meta.url));
const FIXTURE = JSON.parse(
  readFileSync(join(ROOT, "fixtures/mini-index.json"), "utf8"),
);

function slugs(result) {
  return result.rows.map((r) => r.slug);
}

function makeSynthetic(n) {
  const periods = [
    "pre-1800",
    "1800-1869",
    "1870-1913",
    "1914-1918",
    "1919-1938",
    "1939-1945",
    "1946-1999",
    "2000-2026",
  ];
  const classes = [
    "cargo",
    "military",
    "ferry",
    "cargo_merchant",
    "submarine",
    "enviro",
    "other",
  ];
  const rows = new Array(n);
  for (let i = 0; i < n; i++) {
    const knownYear = i % 5 !== 0;
    const knownDeathsFlag = i % 11 === 0;
    const year = knownYear ? 1800 + (i % 220) : null;
    rows[i] = {
      slug: `wreck-${String(i).padStart(5, "0")}`,
      name: i % 17 === 0 ? `Doña Vessel ${i}` : `Cargo Vessel ${i}`,
      year,
      date: year === null ? null : String(year),
      lat: (i % 170) - 85,
      lon: (i % 350) - 175,
      cls: classes[i % classes.length],
      deaths: knownDeathsFlag ? (i % 23 === 0 ? 0 : (i % 400) + 1) : null,
      deathsText: knownDeathsFlag ? String((i % 400) + 1) : null,
      seaId: i % 9 === 0 ? "international-waters" : `sea-${i % 40}`,
      precision: "approx",
      periodId: year === null ? null : periods[i % periods.length],
      regionId: i % 13 === 0 ? null : `region-${i % 12}`,
      oceanId: i % 15 === 0 ? null : ["atlantic", "pacific", "indian"][i % 3],
    };
  }
  return { n, rows };
}

describe("knownDeaths honesty", () => {
  it("returns null for Unknown and 0 for recorded zero", () => {
    assert.equal(knownDeaths({ deaths: null }), null);
    assert.equal(knownDeaths({ deaths: undefined }), null);
    assert.equal(knownDeaths({ deaths: 0 }), 0);
    assert.equal(knownDeaths({ deaths: 1500 }), 1500);
    assert.equal(knownDeaths(null), null);
    assert.equal(knownDeaths({ deaths: null, deathsText: "10-20" }), null);
    assert.equal(deathsKind({ deaths: null, deathsText: "10-20" }), "range");
    assert.deepEqual(deathsBounds({ deaths: null, deathsText: "10-20" }), {
      min: 10,
      max: 20,
    });
  });

  it("never treats Unknown deaths as 0 in result rows", () => {
    const result = discoverQuery(FIXTURE, { sort: "deaths-desc", page: 1 });
    const unknown = result.rows.filter((r) => deathsKind(r) === "unknown");
    assert.ok(unknown.length > 0);
    for (const row of unknown) {
      assert.equal(row.deaths, null);
      assert.notEqual(row.deaths, 0);
    }
    const zero = FIXTURE.rows.find((r) => r.slug === "zero-loss-barge");
    assert.equal(zero.deaths, 0);
    const range = result.rows.find((r) => r.slug === "enviro-range");
    assert.equal(deathsKind(range), "range");
    assert.equal(range.deaths, null);
  });
});

describe("name search", () => {
  it("is case-insensitive", () => {
    const result = discoverQuery(FIXTURE, { q: "TITANIC" });
    assert.equal(result.total, 1);
    assert.equal(result.rows[0].slug, "titanic");
  });

  it("is diacritic-insensitive", () => {
    assert.equal(foldText("Doña Paz"), "dona paz");
    const result = discoverQuery(FIXTURE, { q: "dona" });
    assert.equal(result.total, 1);
    assert.equal(result.rows[0].slug, "dona-paz");
  });

  it("does not match estonia inside Prestonian", () => {
    const result = discoverQuery(FIXTURE, { q: "estonia", sort: "name" });
    assert.deepEqual(slugs(result), ["estonia"]);
    assert.equal(
      discoverQuery(FIXTURE, { q: "preston" }).rows[0].slug,
      "prestonian",
    );
  });

  it("matches dona paz against Doña Paz", () => {
    const single = discoverQuery(FIXTURE, { q: "dona" });
    assert.equal(single.total, 1);
    assert.equal(single.rows[0].slug, "dona-paz");
    const multi = discoverQuery(FIXTURE, { q: "dona paz" });
    assert.equal(multi.total, 1);
    assert.equal(multi.rows[0].slug, "dona-paz");
    const folded = discoverQuery(FIXTURE, { q: "Doña Paz" });
    assert.equal(folded.rows[0].slug, "dona-paz");
  });

  it("requires every multi-word query token to prefix-match a name token", () => {
    const both = discoverQuery(FIXTURE, { q: "pacific trader" });
    assert.deepEqual(slugs(both).sort(), ["pacific-cargo-a", "pacific-cargo-b"]);
    const missing = discoverQuery(FIXTURE, { q: "pacific titanic" });
    assert.equal(missing.total, 0);
    const prefix = discoverQuery(FIXTURE, { q: "pac tra" });
    assert.equal(prefix.total, 2);
  });

  it("ranks exact name above name-prefix and token-prefix", () => {
    assert.ok(relevanceScore("estonia", "estonia") > relevanceScore("estonia ferry", "estonia"));
    assert.ok(relevanceScore("estonia ferry", "estonia") > relevanceScore("mv estonia", "estonia"));
    assert.equal(relevanceScore("prestonian", "estonia"), 0);
    const result = discoverQuery(FIXTURE, { q: "estonia", sort: "relevance" });
    assert.equal(result.rows[0].slug, "estonia");
  });
});

describe("year and period filters", () => {
  it("filters exact year and restores ferry+1912", () => {
    const result = discoverQuery(FIXTURE, { year: 1912, cls: "ferry", sort: "name" });
    assert.deepEqual(slugs(result), ["ferry-unknown-deaths", "titanic"]);
    assert.equal(result.unknownYear, 0);
  });

  it("excludes Unknown years from ranges", () => {
    const result = discoverQuery(FIXTURE, { yearFrom: 1910, yearTo: 1919, sort: "year-asc" });
    assert.ok(result.rows.every((r) => r.year !== null));
    assert.ok(result.rows.every((r) => r.year >= 1910 && r.year <= 1919));
    assert.equal(result.unknownYear, 0);
    assert.equal(
      result.rows.some((r) => r.slug === "unknown-year-unknown-deaths"),
      false,
    );
  });

  it("keeps Unknown-year rows only for year=unknown", () => {
    const result = discoverQuery(FIXTURE, { year: "unknown", sort: "name" });
    assert.equal(result.total, 2);
    assert.equal(result.unknownYear, 2);
    assert.ok(result.rows.every((r) => r.year === null));
  });

  it("filters period as a year bucket, not a conflict", () => {
    const result = discoverQuery(FIXTURE, { period: "1914-1918" });
    assert.equal(result.total, 1);
    assert.equal(result.rows[0].slug, "lusitania");
  });

  it("period=unknown matches Unknown-year rows", () => {
    const result = discoverQuery(FIXTURE, { period: "unknown" });
    assert.equal(result.total, 2);
    assert.ok(result.rows.every((r) => r.year === null));
  });
});

describe("casualty filters", () => {
  it("deathsMin>=1 excludes Unknown and recorded zero", () => {
    const result = discoverQuery(FIXTURE, { deathsMin: 1, sort: "deaths-desc" });
    assert.ok(
      result.rows.every((r) => {
        const bounds = deathsBounds(r);
        return bounds !== null && bounds.min >= 1;
      }),
    );
    assert.equal(result.unknownDeaths, 0);
    assert.equal(
      result.rows.some((r) => r.slug === "zero-loss-barge"),
      false,
    );
    assert.equal(
      result.rows.some((r) => deathsKind(r) === "unknown"),
      false,
    );
    assert.equal(
      result.rows.some((r) => r.slug === "enviro-range"),
      true,
    );
  });

  it("deathsMin=0 includes recorded zero and still excludes Unknown", () => {
    const result = discoverQuery(FIXTURE, { deathsMin: 0, deathsMax: 0 });
    assert.equal(result.total, 1);
    assert.equal(result.rows[0].slug, "zero-loss-barge");
    assert.equal(result.rows[0].deaths, 0);
    assert.equal(result.unknownDeaths, 0);
  });

  it("deaths=unknown returns only Unknown deaths", () => {
    const result = discoverQuery(FIXTURE, { deaths: "unknown", sort: "name" });
    assert.equal(result.unknownDeaths, result.total);
    assert.ok(result.total >= 4);
    assert.ok(result.rows.every((r) => deathsKind(r) === "unknown"));
    assert.equal(
      result.rows.some((r) => r.slug === "zero-loss-barge"),
      false,
    );
    assert.equal(
      result.rows.some((r) => r.slug === "enviro-range"),
      false,
    );
  });

  it("deaths=range selects recorded ranges, which are known", () => {
    const result = discoverQuery(FIXTURE, { deaths: "range", sort: "name" });
    assert.equal(result.total, 2);
    assert.equal(result.unknownDeaths, 0);
    assert.deepEqual(slugs(result), ["enviro-range", "wide-range-carrier"]);
    assert.ok(result.rows.every((r) => deathsKind(r) === "range"));
  });

  it("range matches deathsMin/deathsMax only when wholly within bounds", () => {
    const wholly = discoverQuery(FIXTURE, {
      deaths: "range",
      deathsMin: 10,
      deathsMax: 20,
    });
    assert.deepEqual(slugs(wholly), ["enviro-range"]);
    const overlapOnly = discoverQuery(FIXTURE, { deathsMin: 15, deathsMax: 15 });
    assert.equal(
      overlapOnly.rows.some((r) => r.slug === "enviro-range"),
      false,
    );
    const partial = discoverQuery(FIXTURE, { deathsMin: 10, deathsMax: 20 });
    assert.equal(
      partial.rows.some((r) => r.slug === "wide-range-carrier"),
      false,
    );
    const wide = discoverQuery(FIXTURE, { deathsMin: 5, deathsMax: 50 });
    assert.equal(
      wide.rows.some((r) => r.slug === "wide-range-carrier"),
      true,
    );
  });
});

describe("sea region ocean and combined filters", () => {
  it("filters sea, region, and ocean", () => {
    const sea = discoverQuery(FIXTURE, { sea: "baltic-sea", sort: "name" });
    assert.deepEqual(slugs(sea), ["estonia", "wilhelm-gustloff"]);
    const region = discoverQuery(FIXTURE, { region: "east-asia", sort: "name" });
    assert.deepEqual(slugs(region), ["modern-ferry", "pacific-cargo-a", "pacific-cargo-b"]);
    const ocean = discoverQuery(FIXTURE, { ocean: "pacific" });
    assert.ok(ocean.rows.every((r) => r.oceanId === "pacific"));
  });

  it("ocean=unknown matches null oceanId", () => {
    const result = discoverQuery(FIXTURE, { ocean: "unknown", sort: "name" });
    assert.ok(result.total >= 2);
    assert.ok(result.rows.every((r) => r.oceanId == null));
  });

  it("applies combined filters", () => {
    const result = discoverQuery(FIXTURE, {
      q: "ferry",
      yearFrom: 1990,
      yearTo: 2020,
      cls: "ferry",
      deathsMin: 1,
      ocean: "pacific",
      sort: "year-asc",
    });
    assert.deepEqual(slugs(result), ["modern-ferry"]);
    assert.equal(result.unknownDeaths, 0);
  });
});

describe("sorting", () => {
  it("sorts deaths desc with Unknown always last, never as 0", () => {
    const result = discoverQuery(FIXTURE, { sort: "deaths-desc", page: 1 });
    const kinds = result.rows.map((r) => deathsKind(r));
    const firstUnknown = kinds.findIndex((k) => k === "unknown");
    if (firstUnknown !== -1) {
      assert.ok(kinds.slice(firstUnknown).every((k) => k === "unknown"));
      assert.ok(kinds.slice(0, firstUnknown).every((k) => k !== "unknown"));
    }
    const knownHi = result.rows
      .filter((r) => deathsKind(r) !== "unknown")
      .map((r) => deathsBounds(r).max);
    for (let i = 1; i < knownHi.length; i++) {
      assert.ok(knownHi[i - 1] >= knownHi[i]);
    }
    const zeroAt = result.rows.findIndex((r) => r.deaths === 0);
    const unkAt = result.rows.findIndex((r) => deathsKind(r) === "unknown");
    const rangeAt = result.rows.findIndex((r) => r.slug === "enviro-range");
    if (zeroAt !== -1 && unkAt !== -1) assert.ok(zeroAt < unkAt);
    if (rangeAt !== -1 && unkAt !== -1) assert.ok(rangeAt < unkAt);
  });

  it("sorts year asc and desc with Unknown year last", () => {
    const asc = discoverQuery(FIXTURE, { sort: "year-asc" });
    const desc = discoverQuery(FIXTURE, { sort: "year-desc" });
    const ascYears = asc.rows.map((r) => r.year);
    const descYears = desc.rows.map((r) => r.year);
    const firstUnkAsc = ascYears.findIndex((y) => y === null);
    const firstUnkDesc = descYears.findIndex((y) => y === null);
    assert.ok(firstUnkAsc > 0);
    assert.ok(ascYears.slice(firstUnkAsc).every((y) => y === null));
    assert.ok(descYears.slice(firstUnkDesc).every((y) => y === null));
    const knownAsc = ascYears.filter((y) => y !== null);
    const knownDesc = descYears.filter((y) => y !== null);
    for (let i = 1; i < knownAsc.length; i++) assert.ok(knownAsc[i - 1] <= knownAsc[i]);
    for (let i = 1; i < knownDesc.length; i++) assert.ok(knownDesc[i - 1] >= knownDesc[i]);
  });

  it("is stable for equal death counts", () => {
    const a = discoverQuery(FIXTURE, { deathsMin: 4, deathsMax: 4, sort: "deaths-desc" });
    const b = discoverQuery(FIXTURE, { deathsMin: 4, deathsMax: 4, sort: "deaths-desc" });
    assert.deepEqual(slugs(a), slugs(b));
    assert.deepEqual(slugs(a), ["pacific-cargo-a", "pacific-cargo-b"]);
  });

  it("sorts by name", () => {
    const result = discoverQuery(FIXTURE, { sort: "name" });
    const names = result.rows.map((r) =>
      foldText(r.name)
        .replace(/^[\s"'“”‘’`()[\]{}]+/, "")
        .replace(/[\s"'“”‘’`()[\]{}]+$/, ""),
    );
    const sorted = [...names].sort((a, b) => a.localeCompare(b));
    assert.deepEqual(names, sorted);
  });
});

describe("pagination", () => {
  it("pages at 50 and reports totals", () => {
    const synth = makeSynthetic(120);
    const page1 = discoverQuery(synth, { sort: "name", page: 1 });
    const page2 = discoverQuery(synth, { sort: "name", page: 2 });
    const page3 = discoverQuery(synth, { sort: "name", page: 3 });
    assert.equal(page1.pageSize, PAGE_SIZE);
    assert.equal(page1.total, 120);
    assert.equal(page1.rows.length, 50);
    assert.equal(page2.rows.length, 50);
    assert.equal(page3.rows.length, 20);
    assert.equal(page1.pageCount, 3);
    const all = [...slugs(page1), ...slugs(page2), ...slugs(page3)];
    assert.equal(new Set(all).size, 120);
  });

  it("clamps page < 1 and returns empty rows past the end", () => {
    const low = discoverQuery(FIXTURE, { page: 0, sort: "name" });
    assert.equal(low.page, 1);
    assert.equal(low.rows.length, FIXTURE.rows.length);
    const high = discoverQuery(FIXTURE, { page: 99, sort: "name" });
    assert.equal(high.total, FIXTURE.rows.length);
    assert.deepEqual(high.rows, []);
  });

  it("empty result has empty rows", () => {
    const result = discoverQuery(FIXTURE, { q: "no-such-wreck-xyz" });
    assert.equal(result.total, 0);
    assert.equal(result.pageCount, 0);
    assert.deepEqual(result.rows, []);
    assert.equal(result.unknownYear, 0);
    assert.equal(result.unknownDeaths, 0);
  });
});

describe("facets", () => {
  it("uses exclude-self counting for cls", () => {
    const unfiltered = discoverQuery(FIXTURE, {});
    const ferries = discoverQuery(FIXTURE, { cls: "ferry" });
    const ferryCount = unfiltered.facets.cls.values.find((v) => v.id === "ferry").count;
    const ferryFacetWhileSelected = ferries.facets.cls.values.find((v) => v.id === "ferry").count;
    const cargoWhileFerry = ferries.facets.cls.values.find((v) => v.id === "cargo").count;
    assert.equal(ferries.total, ferryCount);
    assert.equal(ferryFacetWhileSelected, ferryCount);
    assert.ok(cargoWhileFerry > 0);
  });

  it("counts Unknown buckets on year and deaths", () => {
    const result = discoverQuery(FIXTURE, {});
    assert.equal(result.unknownYear, 2);
    assert.equal(result.facets.year.unknown, 2);
    assert.equal(result.facets.deaths.unknown, 4);
    assert.equal(result.unknownDeaths, 4);
    assert.equal(result.facets.deaths.recordedZero, 1);
    assert.equal(result.facets.deaths.recordedRange, 2);
    assert.equal(
      result.facets.deaths.known + result.facets.deaths.unknown,
      FIXTURE.rows.length,
    );
  });

  it("marks cause, conflict, and disaster category unavailable", () => {
    const result = discoverQuery(FIXTURE, { q: "titanic" });
    for (const key of ["cause", "conflict", "disasterCategory"]) {
      assert.equal(result.facets[key].available, false);
      assert.equal(typeof result.facets[key].reason, "string");
      assert.ok(result.facets[key].reason.length > 10);
    }
  });
});

describe("state normalisation", () => {
  it("swaps reversed year and deaths bounds", () => {
    const st = normalizeState({ yearFrom: 1920, yearTo: 1910, deathsMin: 10, deathsMax: 2 });
    assert.equal(st.yearFrom, 1910);
    assert.equal(st.yearTo, 1920);
    assert.equal(st.deathsMin, 2);
    assert.equal(st.deathsMax, 10);
  });

  it("accepts a bare row array", () => {
    const result = discoverQuery(FIXTURE.rows, { q: "Titanic" });
    assert.equal(result.total, 1);
  });
});

describe("performance", () => {
  it("queries 21k synthetic rows in <= 30 ms after warmup", () => {
    const synth = makeSynthetic(20938);
    const state = {
      q: "vessel",
      yearFrom: 1850,
      yearTo: 1990,
      cls: "cargo",
      deathsMin: 1,
      ocean: "atlantic",
      sort: "deaths-desc",
      page: 1,
    };
    discoverQuery(synth, state);
    discoverQuery(synth, state);
    const samples = [];
    for (let i = 0; i < 7; i++) {
      const t0 = performance.now();
      const result = discoverQuery(synth, { ...state, page: (i % 3) + 1 });
      samples.push(performance.now() - t0);
      assert.ok(result.total >= 0);
      assert.ok(result.rows.length <= PAGE_SIZE);
      assert.ok(
        result.rows.every((r) => {
          const bounds = deathsBounds(r);
          return bounds !== null && bounds.min >= 1;
        }),
      );
    }
    samples.sort((a, b) => a - b);
    const median = samples[Math.floor(samples.length / 2)];
    const worst = samples[samples.length - 1];
    console.log(
      `T1 benchmark 20938 rows: median ${median.toFixed(2)} ms, worst ${worst.toFixed(2)} ms, samples=${samples
        .map((s) => s.toFixed(2))
        .join(",")}`,
    );
    assert.ok(
      median <= 30,
      `median ${median.toFixed(2)} ms exceeds 30 ms budget`,
    );
  });
});
