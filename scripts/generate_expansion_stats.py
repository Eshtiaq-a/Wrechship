#!/usr/bin/env python3
"""Write expansion stats-summary.json and stats-summary.csv from the index.

Unknown years and unknown deaths stay in unknown buckets. Recorded zeros stay
zeros. Integer death sums exclude ranges and unknown values.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "dist" / "data" / "expansion"

sys.path.insert(0, str(ROOT / "scripts"))
import generate_expansion_index as index_gen  # noqa: E402


def load_json(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"missing {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def count_known(rows: list[dict], field: str) -> dict:
    known = sum(1 for row in rows if row.get(field) is not None)
    return {"known": known, "unknown": len(rows) - known}


def tally(rows: list[dict], field: str) -> dict[str, int]:
    counts: Counter[str] = Counter()
    unknown = 0
    for row in rows:
        value = row.get(field)
        if value is None or value == "":
            unknown += 1
        else:
            counts[str(value)] += 1
    out = dict(sorted(counts.items()))
    out["unknown"] = unknown
    return out


def build_summary(index_doc: dict, meta: dict) -> dict:
    rows = index_gen.expand_index(index_doc)
    n = len(rows)
    if int(index_doc.get("n", n)) != n:
        raise RuntimeError("index n does not match row count")

    integer_deaths = [
        row["deaths"] for row in rows if row.get("deathsKind") == "integer"
    ]
    range_count = sum(1 for row in rows if row.get("deathsKind") == "range")
    text_count = sum(1 for row in rows if row.get("deathsKind") == "text")
    unknown_deaths = sum(1 for row in rows if row.get("deathsKind") == "unknown")
    years = [row["year"] for row in rows if isinstance(row.get("year"), int)]

    return {
        "n": n,
        "generated": meta.get("generated"),
        "catalogueSha256": meta.get("catalogueSha256"),
        "year": {
            "known": len(years),
            "unknown": n - len(years),
            "min": min(years) if years else None,
            "max": max(years) if years else None,
        },
        "deaths": {
            "integer": len(integer_deaths),
            "integerSum": sum(integer_deaths),
            "recordedZero": sum(1 for value in integer_deaths if value == 0),
            "range": range_count,
            "text": text_count,
            "unknown": unknown_deaths,
        },
        "period": tally(rows, "periodId"),
        "region": tally(rows, "regionId"),
        "ocean": tally(rows, "oceanId"),
        "cls": tally(rows, "cls"),
        "precision": tally(rows, "precision"),
        "sea": tally(rows, "seaId"),
        "notes": {
            "unknownDeaths": "Unknown deaths are excluded from integerSum. They are not treated as 0.",
            "recordedZero": "recordedZero counts catalogue integer 0 only.",
            "range": "True hyphen ranges are counted separately and excluded from integerSum.",
            "text": "Recorded text figures are counted separately and never used as numbers.",
            "period": "period counts use derived periodId. unknown includes undated rows and years outside the period table.",
            "region": "region counts use derived lat/lon boxes.",
            "ocean": "ocean counts use derived named-ocean or named-sea ids. No polygons.",
        },
    }


def write_csv(path: Path, summary: dict) -> None:
    rows_out: list[tuple[str, str, str]] = []

    def add(section: str, key: str, value) -> None:
        rows_out.append((section, key, "" if value is None else str(value)))

    add("catalogue", "n", summary["n"])
    add("catalogue", "generated", summary["generated"])
    add("catalogue", "catalogueSha256", summary["catalogueSha256"])
    for key, value in summary["year"].items():
        add("year", key, value)
    for key, value in summary["deaths"].items():
        add("deaths", key, value)
    for section in ("period", "region", "ocean", "cls", "precision", "sea"):
        for key, value in summary[section].items():
            add(section, key, value)

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("section", "key", "value"))
        writer.writerows(rows_out)


def generate(data_dir: Path) -> dict:
    index_doc = load_json(data_dir / "index.json")
    meta = load_json(data_dir / "meta.json")
    summary = build_summary(index_doc, meta)
    json_path = data_dir / "stats-summary.json"
    csv_path = data_dir / "stats-summary.csv"
    json_path.write_text(
        json.dumps(summary, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    write_csv(csv_path, summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DIR)
    args = parser.parse_args(argv)
    try:
        summary = generate(args.data_dir)
    except (OSError, RuntimeError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"[expansion-stats] {exc}", file=sys.stderr)
        return 1
    print(
        "[expansion-stats] n={n} years={yk}/{yu} deaths_unknown={du} zeros={z} out={out}".format(
            n=summary["n"],
            yk=summary["year"]["known"],
            yu=summary["year"]["unknown"],
            du=summary["deaths"]["unknown"],
            z=summary["deaths"]["recordedZero"],
            out=args.data_dir,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
