#!/usr/bin/env python3
"""
Wreckship Autonomous New Shipwreck Discovery & Ingestion Pipeline (v1).

Workflow:
  1. Harvest brand-new shipwreck candidates from free ($0) public sources:
     - Wikipedia shipwreck categories (2023-2026+)
     - Wikidata SPARQL (Q852190 with coordinates + English Wikipedia sitelink)
  2. Multi-layer deduplication against all 20,930+ existing records in
     data/incidents.js + anti-noise pre-filter + persistent seen-state.
  3. Validate every novel candidate through Autonomous Enrichment v3
     (all 13 steps: research, source retrieval, identity, geo, historical
     verification, independent evidence audit, binary PASS/FAIL).
  4. Save auditable artifacts in data/discovery/runs/<run_id>/.
  5. Safe atomic --apply (with SHA-256 backup + --rollback) to append verified
     PASS records to data/incidents.js (+0 Cloudflare static HTML files!).

Default mode is strictly --dry-run (never mutates data/incidents.js unless
--apply is explicitly passed).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from scripts.enrichment_v3.cache_and_limits import DiskCache, HostRateLimiter, atomic_write_json
from scripts.enrichment_v3.contracts import canonicalize_source_url
from scripts.enrichment_v3.migration import (
    INCIDENTS_JS,
    format_incidents_js_array,
    parse_incidents_js,
    sha256_file,
)
from scripts.enrichment_v3.pipeline import AutonomousEnrichmentPipeline

from .dedup_filter import CatalogueDedupIndex, prefilter_candidate
from .sources import (
    DEFAULT_WIKI_CATEGORIES,
    discover_from_google_news_rss,
    discover_from_maritime_rss,
    discover_from_uk_maib,
    discover_from_wikidata_sparql,
    discover_from_wikipedia_categories,
)

ALL_SOURCES = ["uk_maib", "gcaptain", "splash247", "marine_insight", "google_news", "wikipedia", "wikidata"]
from .validator_bridge import validate_candidate_through_v3

ROOT = Path(__file__).resolve().parents[2]
DISCOVERY_DIR = ROOT / "data" / "discovery"
SEEN_STATE_PATH = DISCOVERY_DIR / "seen_candidates.json"
BACKUPS_DIR = DISCOVERY_DIR / "backups"


def _load_seen_state(path: Path = SEEN_STATE_PATH) -> dict[str, Any]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"seen_urls": [], "seen_qids": [], "updated_at": None}


def _save_seen_state(state: dict[str, Any], path: Path = SEEN_STATE_PATH) -> None:
    state["seen_urls"] = sorted(set(state.get("seen_urls", [])))
    state["seen_qids"] = sorted(set(state.get("seen_qids", [])))
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    atomic_write_json(path, state)


def _candidate_keys(cand: dict[str, Any]) -> tuple[list[str], Optional[str]]:
    urls = [canonicalize_source_url(str(u)) for u in (cand.get("src") or []) if isinstance(u, str)]
    qid = cand.get("wikidata_qid")
    return [u for u in urls if u], str(qid) if qid else None


def run_discovery(
    *,
    sources: list[str],
    categories: Optional[list[str]] = None,
    min_year: int = 2022,
    max_year: int = 2026,
    limit: int = 30,
    workers: int = 4,
    ignore_seen: bool = False,
    incidents_path: Path = INCIDENTS_JS,
    run_id: Optional[str] = None,
) -> dict[str, Any]:
    """Execute end-to-end discovery -> dedup -> v3 validation (dry-run safe)."""
    cache = DiskCache()
    limiter = HostRateLimiter()
    v3_pipeline = AutonomousEnrichmentPipeline(cache=cache, limiter=limiter, offline=False, max_iterations=2)

    _, catalogue, _ = parse_incidents_js(incidents_path)
    dedup_index = CatalogueDedupIndex(catalogue)

    seen_state = _load_seen_state()
    seen_urls = set() if ignore_seen else set(seen_state.get("seen_urls", []))
    seen_qids = set() if ignore_seen else set(seen_state.get("seen_qids", []))

    if "all" in sources:
        sources = list(ALL_SOURCES)

    buckets: list[list[dict[str, Any]]] = []
    if "uk_maib" in sources:
        buckets.append(
            discover_from_uk_maib(limit=max(limit, 30), cache=cache, limiter=limiter)
        )
    for feed_key in ("gcaptain", "splash247", "marine_insight"):
        if feed_key in sources:
            buckets.append(
                discover_from_maritime_rss(feeds=[feed_key], limit_per_feed=max(limit, 20), cache=cache, limiter=limiter)
            )
    if "google_news" in sources:
        buckets.append(
            discover_from_google_news_rss(limit_per_query=max(limit, 20), cache=cache, limiter=limiter)
        )
    if "wikipedia" in sources:
        buckets.append(
            discover_from_wikipedia_categories(
                categories=categories or DEFAULT_WIKI_CATEGORIES,
                limit_per_category=max(limit, 30),
                cache=cache,
                limiter=limiter,
            )
        )
    if "wikidata" in sources:
        buckets.append(
            discover_from_wikidata_sparql(
                min_year=min_year,
                max_year=max_year,
                limit=max(limit, 40),
                cache=cache,
                limiter=limiter,
            )
        )

    # Round-robin interleave across all active sources so every batch gets balanced coverage
    raw_candidates: list[dict[str, Any]] = []
    max_bucket = max((len(b) for b in buckets), default=0)
    for i in range(max_bucket):
        for b in buckets:
            if i < len(b):
                raw_candidates.append(b[i])

    # Deduplicate & pre-filter before invoking v3
    novel_candidates: list[dict[str, Any]] = []
    duplicates_skipped: list[dict[str, Any]] = []
    prefilter_rejected: list[dict[str, Any]] = []
    batch_seen_urls: set[str] = set()

    for cand in raw_candidates:
        urls, qid = _candidate_keys(cand)
        if any(u in batch_seen_urls for u in urls):
            continue
        if (not ignore_seen) and (any(u in seen_urls for u in urls) or (qid and qid in seen_qids)):
            duplicates_skipped.append({"name": cand.get("name"), "reason": "previously_evaluated_seen_state"})
            continue

        pre_err = prefilter_candidate(cand)
        if pre_err:
            prefilter_rejected.append({"name": cand.get("name"), "src": cand.get("src"), "reason": pre_err})
            continue

        dup_err = dedup_index.check_duplicate(cand)
        if dup_err:
            duplicates_skipped.append({"name": cand.get("name"), "src": cand.get("src"), "reason": dup_err})
            continue

        for u in urls:
            batch_seen_urls.add(u)
        novel_candidates.append(cand)
        if len(novel_candidates) >= limit:
            break

    # Validate novel candidates through Autonomous Enrichment v3
    passed: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    def _validate_one(cand: dict[str, Any]) -> dict[str, Any]:
        return validate_candidate_through_v3(cand, v3_pipeline, dedup_index)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = [ex.submit(_validate_one, c) for c in novel_candidates]
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            status = res.get("status")
            cand_ref = res.get("candidate") or {}
            urls, qid = _candidate_keys(cand_ref)
            seen_state["seen_urls"].extend(urls)
            if qid:
                seen_state["seen_qids"].append(qid)

            if status == "PASS":
                # Guard against duplicate collisions within the same discovery batch
                rec = res["canonical_record"]
                in_batch_dup = dedup_index.check_duplicate(rec)
                if in_batch_dup:
                    duplicates_skipped.append({"name": rec.get("name"), "reason": f"in_batch_{in_batch_dup}"})
                else:
                    dedup_index.add_record(rec)
                    passed.append(res)
            elif status == "DUPLICATE":
                duplicates_skipped.append({"name": cand_ref.get("name"), "reason": res.get("reason")})
            else:
                failed.append({
                    "name": cand_ref.get("name"),
                    "src": cand_ref.get("src"),
                    "discovery_source": cand_ref.get("discovery_source"),
                    "reason": res.get("reason"),
                })

    _save_seen_state(seen_state)

    rid = run_id or datetime.now(timezone.utc).strftime("disc-%Y%m%dT%H%M%SZ")
    run_dir = DISCOVERY_DIR / "runs" / rid
    run_dir.mkdir(parents=True, exist_ok=True)

    summary = {
        "run_id": rid,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": sources,
        "catalogue_existing_count": len(catalogue),
        "raw_harvested": len(raw_candidates),
        "prefilter_rejected": len(prefilter_rejected),
        "duplicates_skipped": len(duplicates_skipped),
        "v3_evaluated": len(novel_candidates),
        "v3_passed_new_wrecks": len(passed),
        "v3_failed": len(failed),
        "cloudflare_static_files_added": 0,
        "output_dir": str(run_dir),
    }

    atomic_write_json(run_dir / "passed_new_wrecks.json", passed)
    atomic_write_json(run_dir / "failed_new_wrecks.json", failed)
    atomic_write_json(run_dir / "duplicate_skipped.json", duplicates_skipped)
    atomic_write_json(run_dir / "prefilter_rejected.json", prefilter_rejected)
    atomic_write_json(run_dir / "summary.json", summary)
    return summary


def apply_discovered_wrecks(
    passed_json_path: Path,
    *,
    incidents_path: Path = INCIDENTS_JS,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Atomically append verified PASS wrecks to data/incidents.js with full rollback backup."""
    passed_items = json.loads(Path(passed_json_path).read_text(encoding="utf-8"))
    if not isinstance(passed_items, list):
        raise ValueError("passed_new_wrecks.json must be a JSON array")

    prefix, catalogue, suffix = parse_incidents_js(incidents_path)
    dedup_index = CatalogueDedupIndex(catalogue)

    to_append: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for item in passed_items:
        if item.get("status") != "PASS" or not isinstance(item.get("canonical_record"), dict):
            skipped.append({"name": item.get("name"), "reason": "not_pass_status"})
            continue
        rec = item["canonical_record"]
        dup = dedup_index.check_duplicate(rec)
        if dup:
            skipped.append({"name": rec.get("name"), "reason": f"already_in_catalogue:{dup}"})
            continue
        dedup_index.add_record(rec)
        to_append.append(rec)

    before_count = len(catalogue)
    before_sha = sha256_file(incidents_path)

    if dry_run or not to_append:
        return {
            "mode": "dry_run" if dry_run else "no_changes",
            "before_count": before_count,
            "would_append": len(to_append),
            "skipped": len(skipped),
            "before_sha256": before_sha,
            "records": [r["name"] for r in to_append],
        }

    # Create timestamped backup + rollback manifest BEFORE touching incidents.js
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    backup_path = BACKUPS_DIR / f"incidents.backup.{ts}.js"
    backup_path.write_bytes(incidents_path.read_bytes())

    new_catalogue = catalogue + to_append
    new_text = prefix + format_incidents_js_array(new_catalogue) + suffix
    tmp_path = incidents_path.with_suffix(".js.discovery.tmp")
    tmp_path.write_text(new_text, encoding="utf-8")
    os.replace(tmp_path, incidents_path)

    after_sha = sha256_file(incidents_path)
    manifest_path = BACKUPS_DIR / f"apply_manifest.{ts}.json"
    manifest = {
        "applied_at": datetime.now(timezone.utc).isoformat(),
        "passed_json_path": str(passed_json_path),
        "incidents_path": str(incidents_path),
        "backup_path": str(backup_path),
        "before_count": before_count,
        "after_count": len(new_catalogue),
        "appended_count": len(to_append),
        "skipped_count": len(skipped),
        "before_sha256": before_sha,
        "after_sha256": after_sha,
        "appended_names": [r["name"] for r in to_append],
    }
    atomic_write_json(manifest_path, manifest)
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def rollback_discovery_apply(manifest_path: Path) -> dict[str, Any]:
    """Restore data/incidents.js byte-for-byte from a discovery apply manifest."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    backup_path = Path(manifest["backup_path"])
    incidents_path = Path(manifest["incidents_path"])
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup not found: {backup_path}")
    tmp_path = incidents_path.with_suffix(".js.rollback.tmp")
    tmp_path.write_bytes(backup_path.read_bytes())
    os.replace(tmp_path, incidents_path)
    restored_sha = sha256_file(incidents_path)
    if restored_sha != manifest["before_sha256"]:
        raise RuntimeError(f"Rollback SHA mismatch: {restored_sha} != {manifest['before_sha256']}")
    return {
        "status": "rolled_back",
        "incidents_path": str(incidents_path),
        "restored_sha256": restored_sha,
        "restored_count": manifest["before_count"],
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Wreckship Autonomous New Shipwreck Discovery Pipeline (v1)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_disc = sub.add_parser("discover", help="Discover, deduplicate, and v3-validate new shipwrecks (dry-run)")
    p_disc.add_argument("--sources", default="all", help="Comma-separated: all,uk_maib,gcaptain,splash247,marine_insight,google_news,wikipedia,wikidata")
    p_disc.add_argument("--min-year", type=int, default=2022)
    p_disc.add_argument("--max-year", type=int, default=2026)
    p_disc.add_argument("--limit", type=int, default=25, help="Max novel candidates to send through v3")
    p_disc.add_argument("--workers", type=int, default=4)
    p_disc.add_argument("--ignore-seen", action="store_true")
    p_disc.add_argument("--run-id", default=None)

    p_app = sub.add_parser("apply", help="Safely append verified PASS wrecks to data/incidents.js")
    p_app.add_argument("passed_json", type=Path)
    p_app.add_argument("--confirm", action="store_true", help="Actually write data/incidents.js (omit for dry-run)")

    p_rb = sub.add_parser("rollback", help="Restore data/incidents.js from an apply manifest")
    p_rb.add_argument("manifest_json", type=Path)

    args = parser.parse_args(argv)

    if args.cmd == "discover":
        src_list = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
        summary = run_discovery(
            sources=src_list,
            min_year=args.min_year,
            max_year=args.max_year,
            limit=args.limit,
            workers=args.workers,
            ignore_seen=args.ignore_seen,
            run_id=args.run_id,
        )
        print(json.dumps(summary, indent=2))
        return 0

    if args.cmd == "apply":
        res = apply_discovered_wrecks(args.passed_json, dry_run=(not args.confirm))
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "rollback":
        res = rollback_discovery_apply(args.manifest_json)
        print(json.dumps(res, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
