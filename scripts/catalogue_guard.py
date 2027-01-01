#!/usr/bin/env python3
"""Catalogue integrity guard for Wreckship.

Fails closed when the protected catalogue or the shards index looks truncated
or internally inconsistent. The expected size is derived from
``data/incidents.js`` (source of truth) and cross-checked against
``dist/data/shards/index.json``. A minimum floor catches a wiped or badly
truncated catalogue even if both sides shrink together.

Usage:
  python3 scripts/catalogue_guard.py
  python3 scripts/catalogue_guard.py --shards dist/data/shards/index.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCIDENTS_JS = ROOT / "data" / "incidents.js"
DEFAULT_SHARDS_INDEX = ROOT / "dist" / "data" / "shards" / "index.json"
IO_JS = ROOT / "scripts" / "incidents_io.mjs"

# Floor is well below the published ~20k catalogue so ordinary growth is fine,
# but a truncated or emptied catalogue still fails the guard.
MIN_CATALOGUE_RECORDS = 20000


def load_catalogue_count() -> int:
    result = subprocess.run(
        ["node", str(IO_JS), "load"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "failed to load data/incidents.js")
    records = json.loads(result.stdout)
    if not isinstance(records, list):
        raise RuntimeError("catalogue loader did not return a list")
    return len(records)


def check_catalogue_shards(
    shards_index: Path | None = None,
    *,
    min_records: int = MIN_CATALOGUE_RECORDS,
) -> tuple[bool, str]:
    """Return (ok, message). Does not raise on guard failure."""
    index_path = Path(shards_index) if shards_index else DEFAULT_SHARDS_INDEX
    try:
        catalogue_count = load_catalogue_count()
    except Exception as exc:
        return False, f"catalogue load failed: {exc}"

    if catalogue_count < min_records:
        return False, (
            f"catalogue count {catalogue_count} is below minimum floor {min_records}"
        )

    if not index_path.exists():
        return False, f"shards index missing: {index_path}"

    try:
        idx = json.loads(index_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, f"shards index is invalid JSON: {exc}"

    total = idx.get("total")
    slugs = idx.get("slugs")
    if not isinstance(slugs, dict):
        return False, "shards index missing slugs map"

    if total != catalogue_count:
        return False, (
            f"shards index total={total} != catalogue count {catalogue_count}"
        )
    if len(slugs) != catalogue_count:
        return False, (
            f"shards index slugs={len(slugs)} != catalogue count {catalogue_count}"
        )
    if total != len(slugs):
        return False, f"shards index total={total} != slugs={len(slugs)}"

    return True, (
        f"catalogue/shards OK: {catalogue_count} records, "
        f"{idx.get('chunks')} chunks, floor {min_records}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--shards",
        default=str(DEFAULT_SHARDS_INDEX),
        help="path to dist/data/shards/index.json",
    )
    args = parser.parse_args()
    ok, message = check_catalogue_shards(Path(args.shards))
    print(message)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
