#!/usr/bin/env python3
"""
A8 (Integration Engineer) — Auditable Autonomous Catalogue Migration & Rollback Engine.

Requirements (Part 7):
  1. Never silently destroy original source information.
  2. Preserve before-and-after values + provenance for every changed factual field.
  3. Atomic writes + backup snapshot + full rollback manifest.
  4. Prevent duplicate records and vessel identity collisions.
  5. Publish ONLY records with outcome == "PASS" passing the v3 contract.
  6. Defaults strictly to --dry-run (never mutates data/incidents.js unless explicitly applied).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from .cache_and_limits import atomic_write_json
from .contracts import canonicalize_source_url, slugify_name, validate_v3_record_contract
from .geo_intelligence import is_valid_coord

ROOT = Path(__file__).resolve().parents[2]
INCIDENTS_JS = ROOT / "data" / "incidents.js"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_incidents_js(path: Path) -> tuple[str, list[dict[str, Any]], str]:
    """Parse data/incidents.js (supporting unquoted JS object keys) preserving prefix & suffix."""
    raw = path.read_text(encoding="utf-8")
    m = re.search(r"(const\s+INCIDENTS\s*=\s*)(\[[\s\S]*\])(\s*;?\s*)$", raw)
    if not m:
        raise ValueError(f"Unable to locate INCIDENTS array in {path}")
    prefix = raw[: m.start(2)]
    body = m.group(2)
    suffix = m.group(3)
    try:
        records = json.loads(body)
    except json.JSONDecodeError:
        json_body = re.sub(r'(?m)^(\s*)([A-Za-z_][A-Za-z0-9_]*):(\s)', r'\1"\2":\3', body)
        try:
            records = json.loads(json_body)
        except json.JSONDecodeError:
            json_body = re.sub(r'([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*:)', r'\1"\2"\3', body)
            records = json.loads(json_body)
    return prefix, records, suffix


def format_incidents_js_array(records: list[dict[str, Any]]) -> str:
    """Serialize records in the repository's canonical incidents.js style (unquoted keys)."""
    dumped = json.dumps(records, indent=1, ensure_ascii=False)
    return re.sub(r'(?m)^(\s*)"([A-Za-z_][A-Za-z0-9_]*)":(\s)', r"\1\2:\3", dumped)


def plan_migration(
    passed_records_path: Path,
    incidents_path: Path = INCIDENTS_JS,
) -> dict[str, Any]:
    """Compute a deterministic, collision-checked migration plan without mutating the catalogue."""
    passed = json.loads(Path(passed_records_path).read_text(encoding="utf-8"))
    if not isinstance(passed, list):
        raise ValueError("passed_records.json must contain a JSON array")

    _, catalogue, _ = parse_incidents_js(incidents_path)
    by_slug: dict[str, list[int]] = {}
    for idx, rec in enumerate(catalogue):
        s = slugify_name(rec.get("name", ""))
        by_slug.setdefault(s, []).append(idx)

    staged_changes: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    collisions: list[dict[str, Any]] = []
    seen_batch_slugs: set[str] = set()
    seen_base_slugs: set[str] = set()

    for entry in passed:
        errs = validate_v3_record_contract(entry)
        slug = str(entry.get("slug") or "")
        if errs or entry.get("outcome") != "PASS":
            skipped.append({"slug": slug, "reason": f"contract_or_outcome_rejected:{errs or entry.get('outcome')}"})
            continue
        if slug in seen_batch_slugs:
            collisions.append({"slug": slug, "reason": "duplicate_slug_in_enrichment_batch"})
            continue
        seen_batch_slugs.add(slug)

        cat_idx = entry.get("catalogue_index")
        before_name = str((entry.get("before_values") or {}).get("name") or "").strip()
        if (
            isinstance(cat_idx, int)
            and 0 <= cat_idx < len(catalogue)
            and before_name
            and slugify_name(catalogue[cat_idx].get("name", "")) == slugify_name(before_name)
        ):
            idx = cat_idx
            base_s = slugify_name(catalogue[idx].get("name", ""))
            if base_s in seen_base_slugs:
                collisions.append({"slug": slug, "reason": f"duplicate_vessel_base_slug_in_batch:{base_s}"})
                continue
            seen_base_slugs.add(base_s)
        else:
            indices = by_slug.get(slug, [])
            if len(indices) == 0:
                skipped.append({"slug": slug, "reason": "slug_not_found_in_catalogue"})
                continue
            if len(indices) > 1:
                collisions.append({"slug": slug, "reason": f"identity_collision_multiple_catalogue_rows:{indices}"})
                continue
            idx = indices[0]
            seen_base_slugs.add(slug)
        orig = catalogue[idx]
        after = entry.get("after_values") or {}
        prov = entry.get("field_provenance") or {}
        field_diffs: dict[str, dict[str, Any]] = {}

        # Safe field-level updates preserving existing source URLs and never dropping data
        for field in ("date", "deaths", "cls", "desc"):
            if field in prov and after.get(field) not in (None, "") and after.get(field) != orig.get(field):
                val = after.get(field)
                if field == "desc" and re.search(r"\b(?:remote-sensing|photogrammetric|this paper|this study|abstract:|journal of)\b", str(val), re.I):
                    continue
                if field == "deaths" and isinstance(val, int) and 1700 <= val <= 2035:
                    if str(val) in str(orig.get("date") or "") or str(val) in str(after.get("date") or ""):
                        continue
                field_diffs[field] = {
                    "before": orig.get(field),
                    "after": val,
                    "provenance": prov[field],
                }

        # Coordinates only updated when original was missing/invalid and precision is verified
        if (
            not is_valid_coord(orig.get("lat"), orig.get("lon"))
            and "coordinates" in prov
            and prov["coordinates"].get("precision") in ("EXACT_WRECK_SITE", "VERIFIED_NEARBY")
        ):
            if is_valid_coord(after.get("lat"), after.get("lon")):
                field_diffs["lat"] = {"before": orig.get("lat"), "after": after["lat"], "provenance": prov["coordinates"]}
                field_diffs["lon"] = {"before": orig.get("lon"), "after": after["lon"], "provenance": prov["coordinates"]}

        # Additive source URL merge (never destroys original source URLs; deduplicates canonicalized Wikidata URLs)
        orig_src = orig.get("src") or []
        if isinstance(orig_src, str):
            orig_src = [orig_src]
        after_src = after.get("src") or []
        canon_seen = {canonicalize_source_url(u) for u in orig_src if u}
        merged_src = [u for u in orig_src if u]
        for u in after_src:
            if not u:
                continue
            cu = canonicalize_source_url(u)
            if cu not in canon_seen:
                canon_seen.add(cu)
                merged_src.append(cu)
        if merged_src != orig_src:
            field_diffs["src"] = {
                "before": orig_src,
                "after": merged_src,
                "provenance": {"derivation": "additive_verified_source_merge"},
            }

        if field_diffs:
            staged_changes.append({
                "catalogue_index": idx,
                "slug": slug,
                "name": orig.get("name"),
                "confidence": entry.get("final_confidence"),
                "changes": field_diffs,
            })

    return {
        "schema_version": "enrichment-v3.0",
        "catalogue_path": str(incidents_path),
        "catalogue_sha256_before": sha256_file(incidents_path),
        "catalogue_record_count": len(catalogue),
        "passed_candidates_checked": len(passed),
        "staged_updates": len(staged_changes),
        "collisions": collisions,
        "skipped": skipped,
        "changes": staged_changes,
    }


def apply_migration(
    plan: dict[str, Any],
    backup_dir: Path,
    incidents_path: Path = INCIDENTS_JS,
    *,
    skip_collisions: bool = False,
) -> dict[str, Any]:
    """Atomically apply a verified migration plan with pre-migration backup & rollback manifest."""
    if plan.get("collisions") and not skip_collisions:
        raise RuntimeError(f"Refusing migration due to {len(plan['collisions'])} identity/duplicate collisions.")

    current_sha = sha256_file(incidents_path)
    if current_sha != plan["catalogue_sha256_before"]:
        raise RuntimeError("Catalogue SHA-256 changed since plan was generated; aborting apply.")

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_file = (backup_dir / f"incidents.pre_migration.{ts}.js").resolve()
    backup_file.write_bytes(incidents_path.read_bytes())

    prefix, catalogue, suffix = parse_incidents_js(incidents_path)
    for item in plan["changes"]:
        rec = catalogue[item["catalogue_index"]]
        for field, diff in item["changes"].items():
            rec[field] = diff["after"]

    new_content = prefix + format_incidents_js_array(catalogue) + suffix
    tmp = incidents_path.with_suffix(f".tmp.{os.getpid()}")
    tmp.write_text(new_content, encoding="utf-8")
    # Post-write integrity validation before atomic swap (M3)
    try:
        _, parsed_back, _ = parse_incidents_js(tmp)
        if len(parsed_back) != len(catalogue):
            raise RuntimeError(f"Post-write record count mismatch: {len(parsed_back)} != {len(catalogue)}")
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    os.replace(tmp, incidents_path)

    after_sha = sha256_file(incidents_path)
    manifest = {
        "schema_version": "enrichment-v3.0",
        "applied_at": ts,
        "incidents_path": str(incidents_path),
        "backup_path": str(backup_file),
        "sha256_before": current_sha,
        "sha256_after": after_sha,
        "records_updated": len(plan["changes"]),
        "total_records": len(catalogue),
    }
    atomic_write_json(backup_dir / f"rollback_manifest.{ts}.json", manifest)
    return manifest


def rollback_migration(manifest_path: Path, *, force: bool = False) -> dict[str, Any]:
    """Restore data/incidents.js byte-for-byte from a rollback manifest (with clobber protection)."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    backup_path = Path(manifest["backup_path"])
    if not backup_path.is_absolute():
        backup_path = (ROOT / backup_path).resolve()
    incidents_path = Path(manifest["incidents_path"])
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file missing: {backup_path}")
    # Prevent silently clobbering newer batches applied after this manifest
    if not force and manifest.get("sha256_after") and incidents_path.exists():
        cur_sha = sha256_file(incidents_path)
        if cur_sha != manifest["sha256_after"]:
            raise RuntimeError(
                f"Refusing rollback: current incidents.js SHA ({cur_sha[:12]}) != manifest sha256_after "
                f"({manifest['sha256_after'][:12]}); a newer migration may have been applied. Pass force=True to override."
            )
    backup_bytes = backup_path.read_bytes()
    actual_sha = hashlib.sha256(backup_bytes).hexdigest()
    if actual_sha != manifest["sha256_before"]:
        raise RuntimeError("Backup SHA-256 mismatch; aborting rollback.")
    tmp = incidents_path.with_suffix(f".rollback.{os.getpid()}")
    tmp.write_bytes(backup_bytes)
    os.replace(tmp, incidents_path)
    return {
        "restored": True,
        "incidents_path": str(incidents_path),
        "restored_sha256": sha256_file(incidents_path),
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Wreckship v3 Auditable Migration & Rollback Tool")
    parser.add_argument("--run-dir", help="Enrichment v3 run directory containing passed_records.json")
    parser.add_argument("--apply", action="store_true", help="Apply migration (default is --dry-run)")
    parser.add_argument("--skip-collisions", action="store_true", help="Apply non-colliding staged updates while skipping flagged duplicate-slug rows")
    parser.add_argument("--rollback", help="Path to rollback_manifest.*.json to restore original catalogue")
    args = parser.parse_args(argv)

    if args.rollback:
        res = rollback_migration(Path(args.rollback))
        print(json.dumps(res, indent=2))
        return 0

    if not args.run_dir:
        parser.error("--run-dir is required unless --rollback is specified")

    run_dir = Path(args.run_dir)
    plan = plan_migration(run_dir / "passed_records.json")
    atomic_write_json(run_dir / "migration_plan.json", plan)
    if args.apply:
        manifest = apply_migration(plan, run_dir / "backups", skip_collisions=args.skip_collisions)
        print(json.dumps(manifest, indent=2))
    else:
        print(json.dumps({
            "mode": "dry_run",
            "catalogue_unchanged": True,
            "staged_updates": plan["staged_updates"],
            "collisions": len(plan["collisions"]),
            "skipped": len(plan["skipped"]),
        }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
