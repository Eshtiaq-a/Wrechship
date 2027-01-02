/**
 * Discover SEO and crawlable HTML.
 * Run: node --test tests/expansion/t1/ui_seo.test.mjs
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import {
  CANONICAL,
  DESCRIPTION,
  TITLE,
  collectionJsonLd,
} from "../../../assets/expansion/features/discover/seo.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const HTML = readFileSync(join(ROOT, "discover/index.html"), "utf8");

describe("discover SEO HTML", () => {
  it("uses the canonical discover URL, title, and description", () => {
    assert.equal(CANONICAL, "https://www.wreckship.me/discover/");
    assert.match(HTML, /rel="canonical" href="https:\/\/www\.wreckship\.me\/discover\/"/);
    assert.match(HTML, new RegExp(TITLE.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
    assert.match(HTML, /Unknown stays Unknown/);
    assert.equal(DESCRIPTION.includes("20,938"), true);
  });

  it("ships honest CollectionPage JSON-LD for 20,938 records", () => {
    const ld = collectionJsonLd(20938);
    assert.equal(ld["@type"], "CollectionPage");
    assert.equal(ld.mainEntity.numberOfItems, 20938);
    assert.match(HTML, /"@type": "CollectionPage"/);
    assert.match(HTML, /"numberOfItems": 20938/);
    assert.doesNotMatch(HTML, /cause of sinking/i);
  });

  it("keeps crawlable intro text and internal links", () => {
    assert.match(HTML, /About this catalogue browser/);
    for (const href of ["/globe/", "/year/", "/category/", "/places/", "/explore/"]) {
      assert.match(HTML, new RegExp(`href="${href}"`));
    }
  });

  it("labels unavailable catalogue fields as Not in catalogue", () => {
    assert.match(HTML, /id="discover-cause"[^>]*disabled/);
    assert.match(HTML, /Not in catalogue/);
    assert.match(HTML, /id="discover-conflict"/);
    assert.match(HTML, /id="discover-category"/);
  });

  it("exposes search, live count, skeleton, and compare link", () => {
    assert.match(HTML, /id="discover-q"/);
    assert.match(HTML, /aria-live="polite"/);
    assert.match(HTML, /wx-skeleton/);
    assert.match(HTML, /id="discover-compare"/);
    assert.match(HTML, /Compare selected/);
  });
});
