import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { parseCompareSearch, writeCompareSearch } from "../../../assets/expansion/features/compare/url.js";
import { compareQuery, normalizeIndex, resolveRow } from "../../../assets/expansion/features/compare/query.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const index = normalizeIndex(
  JSON.parse(readFileSync(join(root, "tests/expansion/t4/fixtures/index.json"), "utf8")),
  JSON.parse(readFileSync(join(root, "tests/expansion/t4/fixtures/meta.json"), "utf8"))
);

describe("compare URL compatibility", () => {
  it("keeps wreck-page ?a=&b= links working", () => {
    const wreckPage = parseCompareSearch("?a=titanic&b=bismarck");
    assert.equal(wreckPage.source, "ab");
    assert.equal(wreckPage.ids.join(","), "titanic,bismarck");
    assert.equal(compareQuery(index, wreckPage.ids).rows.map((row) => row.slug).join(","), "titanic,bismarck");
  });

  it("resolves legacy name-slug bookmarks", () => {
    const legacy = parseCompareSearch("?a=rms-titanic&b=bismarck");
    assert.equal(legacy.ids[0], "rms-titanic");
    assert.equal(resolveRow(index, legacy.ids[0])?.slug, "titanic");
  });

  it("reads ?ids= and prefers it over a/b", () => {
    assert.equal(parseCompareSearch("?ids=titanic,lusitania").ids.join(","), "titanic,lusitania");
    assert.equal(parseCompareSearch("?ids=titanic,lusitania,estonia").ids.length, 3);
    const idsWin = parseCompareSearch("?a=bismarck&b=lusitania&ids=titanic,estonia,dona-paz");
    assert.equal(idsWin.source, "ids");
    assert.equal(idsWin.ids.join(","), "titanic,estonia,dona-paz");
  });

  it("writes two wrecks as a/b and three as ids", () => {
    assert.equal(writeCompareSearch(["titanic", "bismarck"]), "?a=titanic&b=bismarck");
    assert.equal(writeCompareSearch(["titanic", "lusitania", "estonia"]), "?ids=titanic,lusitania,estonia");
  });

  it("handles empty and single-id searches", () => {
    assert.equal(parseCompareSearch("?ids=dong-fang-zhi-xing,titanic").ids[0], "dong-fang-zhi-xing");
    assert.equal(parseCompareSearch("").source, "none");
    assert.equal(parseCompareSearch("?a=titanic").ids.join(","), "titanic");
  });
});
