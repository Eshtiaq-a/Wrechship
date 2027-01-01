/**
 * T2 UI contract checks that do not need a browser.
 * Run: node --test tests/expansion/t2/ui_contract.test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, test } from "node:test";
import { formatCount, YEAR_HUBS, mountTimeline, barScale, formatCatalogueYear } from "../../../assets/expansion/features/timeline/ui.js";
import { writeTimelineState, readTimelineState } from "../../../assets/expansion/features/timeline/url.js";
import { TIMELINE_COPY } from "../../../assets/expansion/features/timeline/copy.js";
import { deathsKind, deathsLabel } from "../../../assets/expansion/data.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const uiSrc = readFileSync(join(ROOT, "assets/expansion/features/timeline/ui.js"), "utf8");
const cssSrc = readFileSync(join(ROOT, "assets/expansion/features/timeline/page.css"), "utf8");
const shell = readFileSync(join(ROOT, "timeline/index.html"), "utf8");

describe("timeline UI contract", () => {
  test("exports mountTimeline", () => {
    assert.equal(typeof mountTimeline, "function");
  });

  test("WWII chip copy stays a date span", () => {
    assert.equal(TIMELINE_COPY.wwiiChip, "1939–1945 (Second World War years)");
    assert.match(uiSrc, /wwiiChip/);
    assert.match(uiSrc, /1914-1918/);
  });

  test("UI never assigns years to undated rows", () => {
    assert.match(uiSrc, /never placed on the decade axis/);
    assert.equal(uiSrc.includes("guess"), false);
  });

  test("casualties distinguish integer, range, text, and unknown", () => {
    assert.equal(deathsKind({ deaths: 1500, deathsText: null }), "integer");
    assert.equal(deathsKind({ deaths: 0, deathsText: null }), "integer");
    assert.equal(deathsKind({ deaths: null, deathsText: "100-200" }), "range");
    assert.equal(deathsKind({ deaths: null, deathsText: "500+" }), "text");
    assert.equal(deathsKind({ deaths: null, deathsText: null }), "unknown");
    assert.equal(deathsLabel({ deaths: null, deathsText: null }), "Unknown");
    assert.equal(deathsLabel({ deaths: 0, deathsText: null }), "0");
    assert.equal(deathsLabel({ deaths: null, deathsText: "500+" }), "500+");
    assert.match(uiSrc, /data-deaths-kind/);
    assert.match(uiSrc, /wx-badge-unknown/);
  });

  test("formatCount groups thousands and year hubs include 1912", () => {
    assert.equal(formatCount(16602), "16,602");
    assert.equal(YEAR_HUBS.has(1912), true);
    assert.equal(YEAR_HUBS.has(1911), true);
  });

  test("sqrt bar scale keeps a minimum visible height", () => {
    assert.ok(barScale(1, 1100) >= 0.22);
    assert.ok(barScale(1100, 1100) === 1);
    assert.ok(barScale(100, 1100) > barScale(1, 1100));
  });

  test("BCE, approximate, and range years render without inventing a year", () => {
    assert.equal(formatCatalogueYear({ year: -1200 }), "1200 BCE");
    assert.equal(formatCatalogueYear({ year: 1495, yearApprox: true }), "~1495");
    assert.equal(formatCatalogueYear({ year: null, yearFrom: 1910, yearTo: 1912 }), "1910–1912");
    assert.equal(formatCatalogueYear({ year: null }), "Unknown");
  });

  test("share URL writes yearFrom/yearTo and sig=1", () => {
    assert.equal(writeTimelineState({ from: 1910, to: 1919, sig: true }), "yearFrom=1910&yearTo=1919&sig=1");
    assert.equal(readTimelineState("?yearFrom=1910&sig=1").sig, true);
  });

  test("page CSS uses kit tokens, transform/opacity motion, and reduced-motion", () => {
    assert.match(cssSrc, /var\(--p-accent\)/);
    assert.match(cssSrc, /var\(--p-surface\)/);
    assert.match(cssSrc, /prefers-reduced-motion/);
    assert.match(cssSrc, /transform/);
    assert.equal(/#[0-9a-fA-F]{3,8}/.test(cssSrc), false);
  });

  test("shell loads the real expansion index and shared deathsKind", () => {
    assert.match(shell, /loadIndex/);
    assert.match(shell, /deathsKind/);
    assert.match(shell, /\/data\/expansion\/meta\.json/);
    assert.equal(shell.includes("timeline-index.json"), false);
    assert.equal(shell.includes("16,602"), false);
    assert.equal(shell.includes("createTimelineFixture"), false);
  });

  test("no per-year HTML is added under timeline/", () => {
    assert.equal(shell.includes("timeline/1912"), false);
  });
});
