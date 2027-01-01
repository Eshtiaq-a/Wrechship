#!/usr/bin/env node
/**
 * T4 URL compatibility: keep ?a=&b=, add ?ids=, write two-wreck links as a/b.
 */
import { parseCompareSearch, writeCompareSearch } from "../../../assets/expansion/features/compare/url.js";
import { compareQuery, normalizeIndex, resolveRow } from "../../../assets/expansion/features/compare/query.js";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const index = normalizeIndex(
  JSON.parse(readFileSync(join(root, "assets/expansion/features/compare/fixture-index.json"), "utf8"))
);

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

const wreckPage = parseCompareSearch("?a=titanic&b=bismarck");
assert("wreck-page ?a=&b= parsed", wreckPage.source === "ab" && wreckPage.ids.join(",") === "titanic,bismarck");
const wreckResolved = compareQuery(index, wreckPage.ids);
assert("wreck-page slugs resolve", wreckResolved.rows.map((r) => r.slug).join(",") === "titanic,bismarck");

const legacy = parseCompareSearch("?a=rms-titanic&b=bismarck");
assert("legacy name-slug URL parsed", legacy.ids[0] === "rms-titanic");
assert("legacy rms-titanic resolves to titanic", resolveRow(index, legacy.ids[0])?.slug === "titanic");

const idsTwo = parseCompareSearch("?ids=titanic,lusitania");
assert("?ids= two wrecks", idsTwo.source === "ids" && idsTwo.ids.join(",") === "titanic,lusitania");

const idsThree = parseCompareSearch("?ids=titanic,lusitania,estonia");
assert("?ids= three wrecks", idsThree.ids.length === 3);

const idsWin = parseCompareSearch("?a=bismarck&b=lusitania&ids=titanic,estonia,dona-paz");
assert("ids wins over a/b when both present", idsWin.source === "ids" && idsWin.ids.join(",") === "titanic,estonia,dona-paz");

assert("write two wrecks as a/b", writeCompareSearch(["titanic", "bismarck"]) === "?a=titanic&b=bismarck");
assert("write three wrecks as ids", writeCompareSearch(["titanic", "lusitania", "estonia"]) === "?ids=titanic,lusitania,estonia");

const encoded = parseCompareSearch("?ids=dong-fang-zhi-xing,titanic");
assert("encoded ids parse", encoded.ids[0] === "dong-fang-zhi-xing");

const empty = parseCompareSearch("");
assert("empty search is none", empty.source === "none" && empty.ids.length === 0);

const onlyA = parseCompareSearch("?a=titanic");
assert("single a= is kept as one id", onlyA.ids.join(",") === "titanic");

console.log(`\n${passed} passed, ${failed} failed`);
if (failed) process.exit(1);
