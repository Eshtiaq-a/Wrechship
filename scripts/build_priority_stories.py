#!/usr/bin/env python3
"""
Internal Priority-Tiered Full-Story & Ship-Only Photo Enricher ($0).

Internally ranks all 20,930 catalogue wrecks (never exposed as a UI category)
so the most-searched shipwrecks receive full multi-chapter server-rendered
stories + verified ship-only Wikimedia Commons archival photographs in
data/notable_histories.json (+0 Cloudflare static files!).

Internal Priority Tiers:
  Tier 1 (HIGHEST — MUST): Military warships & submarines (by class OR naval
                           vessel prefix/type: HMS, USS, IJN, SMS, U-, HMCS,
                           HMAS, INS, ARA, KMS, battleship, cruiser, destroyer,
                           submarine, aircraft carrier, frigate, corvette, etc.)
  Tier 2 (HIGH)          : High-casualty & famous passenger / ferry / liner
                           disasters (ferry class or >= 20 recorded casualties)
  Tier 3 (MEDIUM)        : Notable historic cargo, environmental & iconic
                           Wikipedia-documented shipwrecks (e.g. Brother Jonathan)

Usage:
  python3 scripts/build_priority_stories.py --limit 300 --workers 8
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import time
from pathlib import Path
from typing import Any

from enrich_gsc_breakout_histories import is_clean_ship_image
from fetch_notable_histories import (
    OUT_PATH,
    SHARDS_DIR,
    extract_wiki_title_from_url,
    fetch_article_bundle,
    parse_year,
)

NAVAL_NAME_RE = re.compile(
    r"^(?:hms|uss|ijn|sms|hmcs|hmas|hmnzs|ins|ara|kms|orp|rfa|usns|uscgc|hmhs|hmt|rn|fs|u-\d+|i-\d+|ro-\d+|k-\d+|b-\d+)\b|"
    r"\b(battleship|cruiser|destroyer|submarine|aircraft carrier|escort carrier|frigate|corvette|minesweeper|gunboat|sloop|torpedo boat|u-boat|monitor|ironclad|dreadnought|warship|patrol boat|landing ship)\b",
    re.I,
)

# Famous & regularly searched shipwrecks (treasure ships, iconic liners, famous warships,
# modern high-search disasters, polar expeditions, and famous diving wrecks)
FAMOUS_SEARCHED_RE = re.compile(
    r"\b(titanic|lusitania|britannic|bismarck|yamato|musashi|tirpitz|scharnhorst|graf spee|"
    r"yorktown|lexington|hornet|enterprise|akagi|kaga|soryu|hiryu|shokaku|zuikaku|shinano|"
    r"prince of wales|repulse|ark royal|barham|courageous|glorious|royal oak|sheffield|coventry|"
    r"general belgrano|moskva|arizona|oklahoma|indianapolis|maine|monitor|hunley|cyclops|"
    r"thresher|scorpion|kursk|san juan|mary rose|vasa|kronan|queen anne'?s revenge|whydah|"
    r"atocha|san jose|san josé|endurance|erebus|terror|edmund fitzgerald|andrea doria|"
    r"costa concordia|estonia|sewol|herald of free enterprise|dona paz|wilhelm gustloff|"
    r"empress of ireland|general slocum|eastland|sultana|exxon valdez|amoco cadiz|"
    r"torrey canyon|prestige|marchioness|lakonia|brother jonathan|central america|yongala|"
    r"thistlegorm|gairsoppa|carpathia|waratah|valencia|medusa|méduse|batavia|vrouw maria|"
    r"birkenhead|alabama|kearsarge|graf zeppelin|blucher|blücher|szent istvan|szent istván|"
    r"oceanos|salem express|golden ray|mol comfort|wakashio|rena|el faro|bounty|bayesian|rubymar)\b",
    re.I,
)


def parse_deaths_int(val: Any) -> int:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return max(0, int(val))
    m = re.search(r"\d+", str(val or "").replace(",", ""))
    return int(m.group(0)) if m else 0


def internal_priority_score(rec: dict[str, Any], wiki_title: str) -> tuple[int, int, str]:
    """Return (tier_rank_asc, score_desc, tier_label). Lower tier_rank = higher priority."""
    name = str(rec.get("name") or "")
    cls = str(rec.get("cls") or "other").lower()
    desc = str(rec.get("desc") or "")
    deaths = parse_deaths_int(rec.get("deaths"))

    # Tier 0: Famous & regularly searched wrecks (iconic vessels or >= 100 casualties)
    if FAMOUS_SEARCHED_RE.search(name) or FAMOUS_SEARCHED_RE.search(wiki_title) or deaths >= 100:
        score = 20000 + min(deaths, 10000) + (2000 if FAMOUS_SEARCHED_RE.search(name) else 0)
        return (0, score, "P0_FAMOUS_SEARCHED")

    is_military = (
        cls in {"military", "submarine"}
        or bool(NAVAL_NAME_RE.search(name))
        or bool(NAVAL_NAME_RE.search(wiki_title))
        or bool(re.search(r"\b(warship|battleship|cruiser|destroyer|submarine|u-boat|aircraft carrier|navy|naval|torpedoed|sunk in action)\b", desc, re.I))
    )
    if is_military:
        score = 10000 + min(deaths, 5000) + (500 if cls == "submarine" or "submarine" in name.lower() or "u-" in name.lower() else 0)
        return (1, score, "P1_MILITARY_NAVAL")

    is_passenger = (
        cls == "ferry"
        or deaths >= 20
        or bool(re.search(r"\b(passenger|liner|ferry|steamer|cruise|steamship|paddle steamer)\b", f"{name} {desc}", re.I))
    )
    if is_passenger:
        score = 5000 + min(deaths, 5000)
        return (2, score, "P2_PASSENGER_HIGH_CASUALTY")

    score = 1000 + min(deaths, 2000) + (200 if len(desc) >= 80 else 0)
    return (3, score, "P3_HISTORIC_NOTABLE")


def collect_priority_candidates(existing_slugs: set[str]) -> list[dict[str, Any]]:
    idx = json.loads((SHARDS_DIR / "index.json").read_text(encoding="utf-8"))
    shards: dict[int, list[dict]] = {}
    candidates: list[dict[str, Any]] = []

    for slug, (sid, ridx) in idx["slugs"].items():
        if slug in existing_slugs:
            continue
        if sid not in shards:
            shards[sid] = json.loads((SHARDS_DIR / f"wrecks-{sid}.json").read_text(encoding="utf-8"))
        rec = shards[sid][ridx]
        srcs = rec.get("src") or []
        if isinstance(srcs, str):
            srcs = [srcs]
        wiki_title = None
        for u in srcs:
            t = extract_wiki_title_from_url(str(u))
            if t:
                wiki_title = t
                break
        if not wiki_title:
            continue

        tier, score, tier_label = internal_priority_score(rec, wiki_title)
        candidates.append({
            "slug": slug,
            "rec": rec,
            "wiki_title": wiki_title,
            "tier": tier,
            "score": score,
            "tier_label": tier_label,
        })

    # Sort: Tier 1 Military first, then highest score within each tier
    candidates.sort(key=lambda c: (c["tier"], -c["score"], c["slug"]))
    return candidates


def fetch_one(item: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    slug = item["slug"]
    rec = item["rec"]
    bundle = fetch_article_bundle(item["wiki_title"])
    if not bundle:
        return slug, None

    # Strict ship-only image gate (zero people/troops/portraits/maps/memorials)
    img = bundle.get("image")
    ok_img, _ = is_clean_ship_image(img)
    if not ok_img:
        bundle["image"] = None

    year = parse_year(rec.get("date", ""))
    entry: dict[str, Any] = {
        "slug": slug,
        "name": str(rec.get("name") or slug),
        "date": str(rec.get("date") or "Unknown"),
        "year": int(year) if year.isdigit() else None,
        "cls": str(rec.get("cls") or "other"),
        "deaths": rec.get("deaths"),
        "sea": str(rec.get("sea") or "Unknown location"),
        "lat": rec.get("lat"),
        "lon": rec.get("lon"),
        "precision": str(rec.get("precision") or "unknown"),
        "catalog_desc": str(rec.get("desc") or ""),
        "internal_priority": item["tier_label"],
    }
    entry.update(bundle)
    return slug, entry


def main() -> None:
    ap = argparse.ArgumentParser(description="Build internal priority-tiered full stories for Wreckship")
    ap.add_argument("--limit", type=int, default=250, help="Max new priority wrecks to fetch in this wave")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--tier", type=int, default=0, help="Optional: restrict to specific tier (1, 2, or 3; 0=all in priority order)")
    ap.add_argument("--must-include", default="brother-jonathan", help="Comma-separated slugs to always include first")
    args = ap.parse_args()

    payload = json.loads(OUT_PATH.read_text(encoding="utf-8"))
    wrecks: dict[str, dict[str, Any]] = payload["wrecks"]

    candidates = collect_priority_candidates(set(wrecks.keys()))
    tier_counts = {0: 0, 1: 0, 2: 0, 3: 0}
    for c in candidates:
        tier_counts[c["tier"]] += 1
    print(f"Remaining dedicated-Wikipedia wrecks: total={len(candidates)} | P0_FAMOUS={tier_counts[0]} | P1_MILITARY={tier_counts[1]} | P2_PASSENGER={tier_counts[2]} | P3_HISTORIC={tier_counts[3]}")

    if args.tier in (0, 1, 2, 3) and "--tier" in __import__("sys").argv:
        candidates = [c for c in candidates if c["tier"] == args.tier]

    must_slugs = [s.strip() for s in args.must_include.split(",") if s.strip()]
    must_items = [c for c in candidates if c["slug"] in must_slugs]
    rest_items = [c for c in candidates if c["slug"] not in must_slugs]
    batch = (must_items + rest_items)[: args.limit]
    print(f"Fetching full chaptered stories + ship-only photos for {len(batch)} priority wrecks...")

    next_rank = max((int(v.get("rank") or 0) for v in wrecks.values()), default=211) + 1
    added = 0
    added_img = 0
    added_sections = 0
    by_tier = {"P0_FAMOUS_SEARCHED": 0, "P1_MILITARY_NAVAL": 0, "P2_PASSENGER_HIGH_CASUALTY": 0, "P3_HISTORIC_NOTABLE": 0}

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        futs = [ex.submit(fetch_one, it) for it in batch]
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            slug, entry = fut.result()
            done += 1
            if entry:
                entry["rank"] = next_rank
                next_rank += 1
                wrecks[slug] = entry
                added += 1
                by_tier[entry["internal_priority"]] = by_tier.get(entry["internal_priority"], 0) + 1
                if entry.get("image"):
                    added_img += 1
                if entry.get("sections"):
                    added_sections += 1
            if done % 50 == 0 or done == len(batch):
                print(f"  [{done}/{len(batch)}] added={added}, chapters={added_sections}, ship_photos={added_img}, tiers={by_tier}")

    payload["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    payload["count"] = len(wrecks)
    payload["stats"] = {
        "with_history": sum(1 for v in wrecks.values() if v.get("wiki_url")),
        "with_sections": sum(1 for v in wrecks.values() if v.get("sections")),
        "with_image": sum(1 for v in wrecks.values() if v.get("image")),
    }
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size_mb = OUT_PATH.stat().st_size / (1024 * 1024)
    print(f"Saved {OUT_PATH} ({size_mb:.2f} MB) — total={payload['count']} (+{added} new stories) | stats={payload['stats']}")


if __name__ == "__main__":
    main()
