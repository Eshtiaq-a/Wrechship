#!/usr/bin/env node
/**
 * T2 lead checks for the timeline page shell.
 * Run: node tests/expansion/t2/lead_page.test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { timelineJsonLd, TIMELINE_CANONICAL } from "../../../assets/expansion/features/timeline/seo.js";
import { TIMELINE_COPY } from "../../../assets/expansion/features/timeline/copy.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const html = readFileSync(join(ROOT, "timeline/index.html"), "utf8");

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
  console.log(`ok  ${name}`);
}

test("canonical URL is https://www.wreckship.me/timeline/", () => {
  assert.equal(TIMELINE_CANONICAL, "https://www.wreckship.me/timeline/");
  assert.match(html, /rel="canonical" href="https:\/\/www\.wreckship\.me\/timeline\/"/);
});

test("JSON-LD is WebPage/CollectionPage only", () => {
  const ld = timelineJsonLd();
  const types = ld["@graph"].map((n) => n["@type"]);
  assert.deepEqual(types, ["WebPage", "CollectionPage", "BreadcrumbList"]);
  assert.equal(html.includes('"@type": "Event"'), false);
  assert.equal(html.includes("CollectionPage"), true);
});

test("boot order lists homepage CSS before expansion.css before page.css", () => {
  const system = html.indexOf('href="/assets/assets/system.css"');
  const expansion = html.indexOf('href="/assets/expansion/expansion.css"');
  const page = html.indexOf('href="/assets/expansion/features/timeline/page.css"');
  assert.ok(system >= 0 && expansion > system && page > expansion);
});

test("shell mounts #timeline-root and links related hubs", () => {
  assert.match(html, /id="timeline-root"/);
  assert.match(html, /href="\/year\/"/);
  assert.match(html, /href="\/on-this-day\/"/);
  assert.match(html, /href="\/deadliest\/"/);
});

test("WWII chip copy is a period label", () => {
  assert.equal(TIMELINE_COPY.wwiiChip, "1939–1945 (Second World War years)");
});

test("production shell has no fixture fallback or hardcoded census counts", () => {
  const query = readFileSync(join(ROOT, "assets/expansion/features/timeline/query.js"), "utf8");
  const copy = readFileSync(join(ROOT, "assets/expansion/features/timeline/copy.js"), "utf8");
  assert.equal(html.includes("createTimelineFixture"), false);
  assert.equal(query.includes("createTimelineFixture"), false);
  assert.equal(html.includes("Fixture wreck"), false);
  assert.equal(html.includes("4,336"), false);
  assert.equal(html.includes("16,602"), false);
  assert.equal(html.includes("20,938"), false);
  assert.equal(copy.includes("4,336"), false);
  assert.equal(TIMELINE_COPY.loadError, "The catalogue index could not be loaded.");
  assert.match(html, /renderError/);
  assert.equal((html.match(/Unknown years are never guessed/g) || []).length, 1);
});

test("no per-year HTML is shipped beside the shell", () => {
  assert.equal(html.includes("timeline/1912"), false);
});

console.log(`\n${passed} passed`);
