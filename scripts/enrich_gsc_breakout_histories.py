#!/usr/bin/env python3
"""
Enrich top Google Search Console (GSC) breakout shipwreck pages in
data/notable_histories.json with verified Wikipedia full histories and
strictly ship-only Wikimedia Commons archival photographs ($0).

Does NOT add new static HTML files (preserving the Cloudflare Pages
20,000-file limit) — functions/wreck/[slug].js automatically serves
full editorial dossiers for ANY slug present in data/notable_histories.json.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from fetch_notable_histories import (
    OUT_PATH,
    SHARDS_DIR,
    fetch_article_bundle,
    parse_year,
    search_wikipedia_title,
)

# Strictly reject non-ship images (people, portraits, maps, memorials, gravestones,
# newspapers, documents, buildings, clouds, logos, flags)
NON_SHIP_IMAGE_RE = re.compile(
    r"(portrait|captain|admiral|commander|officer|sailor|crew_member|survivor|victim|"
    r"person|man_|woman_|people|crowd|troop|battalion|soldier|disembark|"
    r"memorial|monument|plaque|grave|cemetery|tomb|"
    r"newspaper|headline|front_page|poster|stamp|coin|medal|badge|patch|insignia|"
    r"map|chart|route|track|diagram|cross_section|blueprint|plan_of|location|"
    r"building|bridge|street|city|town|church|cathedral|museum|court|inquiry|"
    r"flag|ensign|emblem|crest|coat_of_arms|logo|icon|symbol|cloud|mushroom)",
    re.I,
)

# Exact verified Wikipedia titles for top GSC breakout wrecks
GSC_TARGETS: dict[str, str | None] = {
    "marchioness": "Marchioness disaster",
    "tsms-lakonia": "TSMS Lakonia",
    "lakonia": "TSMS Lakonia",
    "musashi": "Japanese battleship Musashi",
    "hardy": "HMS Hardy (H87)",
    "mol-comfort": "MOL Comfort",
    "szent-istvan": "SMS Szent István",
    "kronan": "Kronan (ship)",
    "salem-express1991": "MV Salem Express",
    "fearless": "HMS Fearless (H67)",
    "hawaii-maru": None,   # auto-search Wikipedia
    "pentalina-b": None,   # auto-search Wikipedia
}


def is_clean_ship_image(img: dict[str, Any] | None) -> tuple[bool, str]:
    if not img:
        return False, "no image"
    hay = " ".join([
        str(img.get("hero_url") or ""),
        str(img.get("commons_url") or ""),
        str(img.get("caption") or ""),
    ])
    m = NON_SHIP_IMAGE_RE.search(hay)
    if m:
        return False, f"rejected non-ship keyword: {m.group(0)}"
    return True, "clean"


def load_shard_record(slug: str, idx: dict, shards: dict[int, list[dict]]) -> dict | None:
    lu = idx["slugs"].get(slug)
    if not lu:
        return None
    sid, ridx = lu
    if sid not in shards:
        shards[sid] = json.loads((SHARDS_DIR / f"wrecks-{sid}.json").read_text(encoding="utf-8"))
    return shards[sid][ridx]


def main() -> None:
    payload = json.loads(OUT_PATH.read_text(encoding="utf-8"))
    wrecks: dict[str, dict[str, Any]] = payload["wrecks"]
    idx = json.loads((SHARDS_DIR / "index.json").read_text(encoding="utf-8"))
    shards: dict[int, list[dict]] = {}

    next_rank = max((int(v.get("rank") or 0) for v in wrecks.values()), default=200) + 1
    added = 0
    upgraded = 0

    for slug, explicit_title in GSC_TARGETS.items():
        rec = load_shard_record(slug, idx, shards)
        if not rec:
            print(f"[SKIP] {slug}: not found in shards/index.json")
            continue

        existing = wrecks.get(slug)
        if existing and existing.get("sections") and len(existing.get("sections", [])) >= 2:
            print(f"[KEEP] {slug}: already has {len(existing['sections'])} sections ({existing.get('word_count')} words)")
            continue

        name = str(rec.get("name") or slug)
        year = parse_year(rec.get("date", ""))
        sea = str(rec.get("sea") or "")
        title = explicit_title or search_wikipedia_title(name, year, sea)
        bundle = fetch_article_bundle(title) if title else None
        if not bundle:
            print(f"[MISS] {slug} (title={title!r}): no Wikipedia article found")
            continue

        # Strictly validate image is a ship/wreck photo, NEVER a person/map/memorial
        img = bundle.get("image")
        ok_img, img_reason = is_clean_ship_image(img)
        if not ok_img:
            if img:
                print(f"  [IMG PURGED] {slug}: {img_reason} -> {img.get('commons_url')}")
            bundle["image"] = None
        else:
            print(f"  [IMG KEPT]   {slug}: {img.get('commons_url')} | caption={img.get('caption', '')[:90]}")

        rank = existing["rank"] if existing else next_rank
        if not existing:
            next_rank += 1
            added += 1
        else:
            upgraded += 1

        entry: dict[str, Any] = {
            "rank": rank,
            "slug": slug,
            "name": name,
            "date": str(rec.get("date") or "Unknown"),
            "year": int(year) if year.isdigit() else None,
            "cls": str(rec.get("cls") or "other"),
            "deaths": rec.get("deaths"),
            "sea": sea or "Unknown location",
            "lat": rec.get("lat"),
            "lon": rec.get("lon"),
            "precision": str(rec.get("precision") or "unknown"),
            "catalog_desc": str(rec.get("desc") or ""),
        }
        entry.update(bundle)
        wrecks[slug] = entry
        print(
            f"[OK]   {slug:20s} -> {bundle['wiki_title']!r} | "
            f"{len(bundle['sections'])} chapters, {bundle['word_count']} words, "
            f"img={'YES' if bundle['image'] else 'NO'}"
        )

    # Recompute stats
    payload["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    payload["count"] = len(wrecks)
    payload["stats"] = {
        "with_history": sum(1 for v in wrecks.values() if v.get("wiki_url")),
        "with_sections": sum(1 for v in wrecks.values() if v.get("sections")),
        "with_image": sum(1 for v in wrecks.values() if v.get("image")),
    }
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size_kb = OUT_PATH.stat().st_size / 1024
    print(
        f"\nSaved {OUT_PATH} ({size_kb:.1f} KB): total={payload['count']} "
        f"(+{added} added, {upgraded} upgraded) | stats={payload['stats']}"
    )


if __name__ == "__main__":
    main()
