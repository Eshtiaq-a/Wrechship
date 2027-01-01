#!/usr/bin/env node
/**
 * T4 dev unit tests: compareQuery honesty, resolution, and highlight rules.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  compareQuery,
  casualtyHighlight,
  normalizeIndex,
  searchIndex,
  knownDeaths,
  deathsLabel,
  resolveRow,
} from "../../../assets/expansion/features/compare/query.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const fixture = JSON.parse(
  readFileSync(join(root, "assets/expansion/features/compare/fixture-index.json"), "utf8")
);
const index = normalizeIndex(fixture);

let passed = 0;
let failed = 0;

function assert(name, condition, detail = "") {
  if (condition) {
    passed += 1;
    console.log(`PASS  ${name}`);
  } else {
    failed += 1;
    console.error(`FAIL  ${name}${detail ? ` — ${detail}` : ""}`);
  }
}

const two = compareQuery(index, ["titanic", "bismarck"]);
assert("two known wrecks resolve", two.rows.length === 2 && two.missing.length === 0);
assert("titanic deaths stay 1500", two.rows[0].display.casualtiesKnown === 1500);
assert("links use catalogue slugs", two.rows[0].display.href === "/wreck/titanic/");

const three = compareQuery(index, ["titanic", "lusitania", "estonia"]);
assert("three-wreck compare", three.rows.length === 3 && three.rows.map((r) => r.slug).join(",") === "titanic,lusitania,estonia");

const unknownPair = compareQuery(index, ["canadian-lass", "ins-khukri"]);
assert("unknown deaths stay Unknown", unknownPair.rows.every((r) => r.display.casualties === "Unknown" && r.display.casualtiesUnknown));
assert("unknown pair is not ranked", casualtyHighlight(unknownPair.rows).enabled === false);
assert("unknown is not coerced to 0", unknownPair.rows.every((r) => knownDeaths(r) === null && r.deaths !== 0));

const mixedUnknown = compareQuery(index, ["titanic", "canadian-lass"]);
assert("mixed known/unknown is not ranked", casualtyHighlight(mixedUnknown.rows).enabled === false);

const rangePair = compareQuery(index, ["cap-arcona", "titanic"]);
assert("range stays a range", rangePair.rows[0].display.casualties === "4800-7000" && rangePair.rows[0].display.casualtiesRange);
assert("range is not ranked against a known count", casualtyHighlight(rangePair.rows).enabled === false);

const zeroKnown = compareQuery(index, ["torrey-canyon", "lusitania"]);
assert("recorded zero stays 0", zeroKnown.rows[0].display.casualtiesKnown === 0 && zeroKnown.rows[0].display.casualties === "0");
assert("all-known pair can highlight", casualtyHighlight(zeroKnown.rows).enabled === true);
assert("higher known count wins highlight", casualtyHighlight(zeroKnown.rows).winners.join(",") === "lusitania");

const missing = compareQuery(index, ["titanic", "not-a-real-slug"]);
assert("missing slug reported", missing.rows.length === 1 && missing.missing[0] === "not-a-real-slug");

const dupes = compareQuery(index, ["titanic", "titanic", "bismarck"]);
assert("duplicate ids collapse", dupes.rows.length === 2);

assert("legacy rms-titanic resolves", resolveRow(index, "rms-titanic")?.slug === "titanic");
assert("alias dongfang-zhi-xing resolves", resolveRow(index, "dongfang-zhi-xing")?.slug === "dong-fang-zhi-xing");
assert("canonical estonia is not Prestonian", resolveRow(index, "estonia")?.slug === "estonia");
assert("prestonian stays prestonian", resolveRow(index, "prestonian")?.name === "Prestonian");

const canada = compareQuery(index, ["canadian-lass", "titanic"]);
assert("wreck absent from 5,603-row combined file can be selected", canada.rows[0].slug === "canadian-lass");

const derived = compareQuery(index, ["titanic", "derived-country-probe"]);
assert("region marked derived", derived.rows[0].display.regionDerived === true);
assert("labelled derived country is shown", derived.rows[1].display.country === "united-kingdom" && derived.rows[1].display.countryDerived);
const unlabelled = compareQuery(index, ["unlabelled-country-probe", "titanic"]);
assert("unlabelled country stays Unavailable", unlabelled.rows[0].display.country === "Unavailable");
assert("cause unavailable", derived.rows[0].display.cause === "Unavailable");
assert("conflict unavailable", derived.rows[0].display.conflict === "Unavailable");
assert("significance from notable membership", derived.rows[0].display.significance === "Notable set");
assert("non-member significance unavailable", compareQuery(index, ["canadian-lass", "prestonian"]).rows[0].display.significance === "Unavailable");

const search = searchIndex(index, "canadian lass");
assert("search finds catalogue-only wreck", search.some((row) => row.slug === "canadian-lass"));
const titanicSearch = searchIndex(index, "titanic");
assert("search returns both Titanic catalogue rows", titanicSearch.some((r) => r.slug === "titanic") && titanicSearch.some((r) => r.slug === "titanic-2"));

assert("deathsLabel unknown", deathsLabel({ deaths: null }) === "Unknown");
assert("deathsLabel range", deathsLabel({ deaths: null, deathsText: "4800-7000" }) === "4800-7000");

const xss = compareQuery(index, ["xss-probe", "titanic"]);
assert("xss name preserved as text", xss.rows[0].name.includes("<img"));

console.log(`\n${passed} passed, ${failed} failed`);
if (failed) process.exit(1);
