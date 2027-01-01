#!/usr/bin/env python3
"""Small schema check for T3 historian research files."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RESEARCH = ROOT / "data/expansion/stories/research"
SCHEMA = ROOT / "docs/expansion/contracts/t3-research-schema.json"
INDEX = ROOT / "dist/data/shards/index.json"

SLUGS = ["titanic", "wilhelm-gustloff", "lusitania", "estonia", "dona-paz"]
DEATHS = {
    "titanic": 1500,
    "wilhelm-gustloff": 9343,
    "lusitania": 1198,
    "estonia": 852,
    "dona-paz": 4386,
}
KINDS = {"catalogue", "sourced", "interpretation"}
REQUIRED = [
    "schema",
    "slug",
    "catalogue",
    "sourced",
    "events",
    "interpretation",
    "related",
    "factCheck",
]


def fail(msg: str) -> None:
    print("FAIL:", msg)
    raise SystemExit(1)


def check_source(src: dict, where: str) -> None:
    for key in ("title", "publisher", "url", "accessed", "quote"):
        if key not in src or not str(src[key]).strip():
            fail(f"{where}: source missing {key}")
    if src["accessed"] != "2027-01-02":
        fail(f"{where}: accessed must be 2027-01-02")
    if not str(src["url"]).startswith("http"):
        fail(f"{where}: source url must be http(s)")


def check_item(item: dict, where: str, expect_kind: str | None = None) -> None:
    for key in ("id", "kind", "claim", "value", "sources"):
        if key not in item:
            fail(f"{where}: item missing {key}")
    if item["kind"] not in KINDS:
        fail(f"{where}: bad kind {item['kind']}")
    if expect_kind and item["kind"] != expect_kind:
        fail(f"{where}: expected kind {expect_kind}")
    if not item["sources"]:
        fail(f"{where}: empty sources")
    for i, src in enumerate(item["sources"]):
        check_source(src, f"{where}.sources[{i}]")


def main() -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    if schema.get("title") != "T3 historian research file":
        fail("schema title mismatch")

    slugs_index = None
    if INDEX.exists():
        slugs_index = json.loads(INDEX.read_text(encoding="utf-8")).get("slugs", {})

    for slug in SLUGS:
        path = RESEARCH / f"{slug}.json"
        if not path.exists():
            fail(f"missing {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        for key in REQUIRED:
            if key not in data:
                fail(f"{slug}: missing {key}")
        if data["slug"] != slug:
            fail(f"{slug}: slug field mismatch")
        if data["catalogue"]["deaths"] != DEATHS[slug]:
            fail(f"{slug}: catalogue deaths {data['catalogue']['deaths']} != {DEATHS[slug]}")
        if data["catalogue"]["slug"] != slug:
            fail(f"{slug}: catalogue.slug mismatch")
        if data["factCheck"].get("status") != "pending":
            fail(f"{slug}: historian must leave factCheck.status pending")
        if data.get("auto_approved") is True:
            fail(f"{slug}: auto_approved must not be true")

        counts = {"catalogue": 0, "sourced": 0, "interpretation": 0}
        for item in data.get("catalogue_items", []):
            check_item(item, f"{slug}.catalogue_items", "catalogue")
            counts["catalogue"] += 1
        for item in data["sourced"]:
            check_item(item, f"{slug}.sourced", "sourced")
            counts["sourced"] += 1
        for item in data["events"]:
            check_item(item, f"{slug}.events", "sourced")
            counts["sourced"] += 1
        for item in data["interpretation"]:
            check_item(item, f"{slug}.interpretation", "interpretation")
            if not item.get("held_by"):
                fail(f"{slug}: interpretation missing held_by")
            counts["interpretation"] += 1
        for item in data["related"]:
            check_item(item, f"{slug}.related", "catalogue")
            if not item.get("slug"):
                fail(f"{slug}: related item missing slug")
            if slugs_index is not None and item["slug"] not in slugs_index:
                fail(f"{slug}: related slug not in shard index: {item['slug']}")
            counts["catalogue"] += 1

        total = sum(counts.values())
        if total < 15 or total > 35:
            fail(f"{slug}: item count {total} outside 15-35")
        print(f"PASS {slug}: {counts} total={total}")

    print("PASS research_schema_test")


if __name__ == "__main__":
    main()
    sys.exit(0)
