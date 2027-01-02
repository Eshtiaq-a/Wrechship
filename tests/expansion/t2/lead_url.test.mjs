#!/usr/bin/env node
/**
 * T2 lead unit tests for URL state helpers.
 * Run: node tests/expansion/t2/lead_url.test.mjs
 */
import assert from "node:assert/strict";
import { readTimelineState, writeTimelineState, timelineHref } from "../../../assets/expansion/features/timeline/url.js";

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
  console.log(`ok  ${name}`);
}

test("reads canonical from/to/period", () => {
  const state = readTimelineState("?from=1910&to=1919&period=1870-1913&cls=ferry");
  assert.equal(state.from, 1910);
  assert.equal(state.to, 1919);
  assert.equal(state.period, "1870-1913");
  assert.equal(state.cls, "ferry");
});

test("reads yearFrom/yearTo aliases", () => {
  const state = readTimelineState("yearFrom=1939&yearTo=1945");
  assert.equal(state.from, 1939);
  assert.equal(state.to, 1945);
});

test("rejects unknown period ids", () => {
  const state = readTimelineState("?period=ww2");
  assert.equal(state.period, null);
});

test("writes yearFrom/yearTo rather than from/to", () => {
  const q = writeTimelineState({ from: 1910, to: 1919, period: "1870-1913", yearFrom: 1910, yearTo: 1919 });
  assert.equal(q.includes("yearFrom=1910"), true);
  assert.equal(q.includes("yearTo=1919"), true);
  assert.equal(q.includes("from="), false);
  assert.equal(timelineHref({ period: "1939-1945" }), "/timeline/?period=1939-1945");
});

test("writes sig=1 when the significant toggle is on", () => {
  assert.equal(writeTimelineState({ sig: true }), "sig=1");
  assert.equal(readTimelineState("?sig=1").sig, true);
  assert.equal(readTimelineState("").sig, false);
});

test("omits page=1 from the share URL", () => {
  assert.equal(writeTimelineState({ page: 1 }), "");
  assert.equal(writeTimelineState({ page: 2 }), "page=2");
});

console.log(`\n${passed} passed`);
