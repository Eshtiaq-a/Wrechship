#!/usr/bin/env python3
"""Build the expansion catalogue index and meta tables.

Reads data/incidents.js (via scripts/incidents_io.mjs) and shard slugs from
dist/data/shards/index.json. Writes dist/data/expansion/index.json and meta.json.

Unknown stays unknown. Recorded deaths of 0 stay 0. periodId, regionId, and
oceanId are derived; they are null when the source fields do not decide them.
No Natural Earth polygons are used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / "data" / "incidents.js"
IO_JS = ROOT / "scripts" / "incidents_io.mjs"
SHARDS_INDEX = ROOT / "dist" / "data" / "shards" / "index.json"
DEFAULT_OUT = ROOT / "dist" / "data" / "expansion"

GENERATOR_VERSION = "expansion-index-2"
INDEX_FORMAT = "columns-v1"
DICT_FIELDS = (
    "cls",
    "deathsKind",
    "precision",
    "seaId",
    "periodId",
    "regionId",
    "oceanId",
)
RANGE_DEATHS = re.compile(r"^\d+\s*-\s*\d+$")

ROW_FIELDS = (
    "slug",
    "name",
    "year",
    "yearFrom",
    "yearTo",
    "yearApprox",
    "date",
    "lat",
    "lon",
    "cls",
    "deaths",
    "deathsKind",
    "deathsText",
    "seaId",
    "precision",
    "periodId",
    "regionId",
    "oceanId",
)

# DATA-AUDIT known-year periods. Year 2149 is parseable and sits outside this table.
PERIODS = (
    ("pre-1800", "Before 1800", None, 1799),
    ("1800-1869", "1800–1869", 1800, 1869),
    ("1870-1913", "1870–1913", 1870, 1913),
    ("1914-1918", "1914–1918", 1914, 1918),
    ("1919-1938", "1919–1938", 1919, 1938),
    ("1939-1945", "1939–1945", 1939, 1945),
    ("1946-1999", "1946–1999", 1946, 1999),
    ("2000-2026", "2000–2026", 2000, 2026),
)

# Coarse derived boxes. First match wins. Open-ocean points stay null.
REGIONS = (
    ("arctic", "Arctic (derived)", lambda lat, lon: lat >= 66.5),
    ("antarctic", "Antarctic (derived)", lambda lat, lon: lat <= -60.0),
    (
        "europe",
        "Europe (derived)",
        lambda lat, lon: -25.0 <= lon <= 45.0 and 34.0 <= lat < 66.5,
    ),
    (
        "africa",
        "Africa (derived)",
        lambda lat, lon: -20.0 <= lon <= 52.0 and -36.0 <= lat < 34.0,
    ),
    (
        "north-america",
        "North America (derived)",
        lambda lat, lon: -170.0 <= lon <= -50.0 and 13.0 <= lat < 66.5,
    ),
    (
        "south-america",
        "South America (derived)",
        lambda lat, lon: -82.0 <= lon <= -34.0 and -56.0 <= lat < 13.0,
    ),
    (
        "asia",
        "Asia (derived)",
        lambda lat, lon: 45.0 < lon <= 150.0 and -11.0 <= lat < 66.5,
    ),
    (
        "oceania",
        "Oceania (derived)",
        lambda lat, lon: (
            (110.0 <= lon <= 180.0 or -180.0 <= lon <= -140.0) and -50.0 <= lat < 13.0
        ),
    ),
)

OCEANS = (
    ("atlantic", "Atlantic Ocean"),
    ("pacific", "Pacific Ocean"),
    ("indian", "Indian Ocean"),
    ("arctic", "Arctic Ocean"),
    ("southern", "Southern Ocean"),
)

UNKNOWN_DATES = {"", "unknown", "-", "n/a"}
# Point years stay inside the catalogue window. 830 CE is below the old 1200 floor.
YEAR_MIN = 1
YEAR_MAX = 2149
ISO_DATE = re.compile(r"^(\d{3,4})-\d{2}(?:-\d{2})?$")
YEAR_RANGE = re.compile(r"(?<!\d)(\d{3,4})\s*[–—-]\s*(\d{3,4})(?!\d)")
YEAR_TOKEN = re.compile(r"(?<!\d)(\d{3,4})(?!\d)")
BCE_MARK = re.compile(r"\b(?:BCE|BC)\b", re.I)
APPROX_MARK = re.compile(r"(?:\bapproximately\b|\bcirca\b|\bc\.)", re.I)
UNKNOWN_DEATHS = {"", "unknown", "n/a"}
WEAK_SEAS = {
    "international waters",
    "in international waters",
    "unknown",
    "of europe",
    "of asia",
    "of oceania",
    "of south america",
    "of north america",
    "africa",
}
WATER_BODY = re.compile(
    r"\b("
    r"sea|ocean|gulf|strait|straits|bay|lake|river|channel|harbour|harbor|"
    r"sound|firth|bight|shoal|canal|banks?|waters|estuary|fjord|lagoon|"
    r"narrows|roads|roadstead|flow|minch|belt|bight"
    r")\b",
    re.I,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_catalogue() -> list[dict]:
    result = subprocess.run(
        ["node", str(IO_JS), "load"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr or "failed to load incidents")
    rows = json.loads(result.stdout)
    if not isinstance(rows, list):
        raise RuntimeError("catalogue loader did not return a list")
    return rows


def load_shard_slugs(path: Path, expected_n: int) -> list[str]:
    if not path.is_file():
        raise FileNotFoundError(
            f"shard index missing: {path}. Run python3 scripts/generate_shards.py first."
        )
    index = json.loads(path.read_text(encoding="utf-8"))
    total = int(index["total"])
    chunk_size = int(index["chunkSize"])
    if total != expected_n:
        raise RuntimeError(f"shard total {total} != catalogue {expected_n}")
    slugs: list[str | None] = [None] * total
    seen: set[str] = set()
    for slug, pair in index["slugs"].items():
        chunk, offset = int(pair[0]), int(pair[1])
        pos = chunk * chunk_size + offset
        if pos < 0 or pos >= total:
            raise RuntimeError(f"shard slug {slug} maps outside catalogue")
        if slugs[pos] is not None:
            raise RuntimeError(f"duplicate shard position {pos}")
        if slug in seen:
            raise RuntimeError(f"duplicate shard slug {slug}")
        slugs[pos] = slug
        seen.add(slug)
    missing = [i for i, slug in enumerate(slugs) if not slug]
    if missing:
        raise RuntimeError(f"shard index missing {len(missing)} catalogue positions")
    return [str(slug) for slug in slugs]


def _signed_year(token: str, bce: bool) -> int | None:
    year = int(token)
    if year < YEAR_MIN or year > YEAR_MAX:
        return None
    return -year if bce else year


def _decade_key(year: int) -> tuple[int, int]:
    """Decade bucket. CE 1500–1509 share a key; 1500 and 1525 do not.

    BCE years are negative, so the key uses the absolute year. -1200 and -1209
    share a decade; -1200 and -1210 do not.
    """
    sign = -1 if year < 0 else 1
    return sign, abs(year) // 10


def parse_date(date_value) -> dict:
    """Parse a catalogue date into year fields. The verbatim string stays in date.

    BCE/BC years are negative: '1200 BCE' is -1200. CE/AD markers do not change
    the sign. 'Approximately', 'circa', and 'c.' set yearApprox.
    A year range sets yearFrom and yearTo. year stays set only when both ends
    fall in one decade; otherwise year is null. ISO dates such as 1418-01-01
    are single years, not ranges. Century-only strings stay unknown.
    Point dates set yearFrom and yearTo to that same year.
    """
    raw = str(date_value or "").strip()
    empty = {
        "year": None,
        "yearFrom": None,
        "yearTo": None,
        "yearApprox": False,
    }
    if raw.lower() in UNKNOWN_DATES:
        return empty
    approx = bool(APPROX_MARK.search(raw))
    bce = bool(BCE_MARK.search(raw))

    iso = ISO_DATE.fullmatch(raw)
    if iso:
        year = _signed_year(iso.group(1), bce)
        if year is None:
            return empty
        return {"year": year, "yearFrom": year, "yearTo": year, "yearApprox": approx}

    range_match = YEAR_RANGE.search(raw)
    if range_match:
        start = _signed_year(range_match.group(1), bce)
        end = _signed_year(range_match.group(2), bce)
        if start is None or end is None:
            return empty
        year_from, year_to = (start, end) if start <= end else (end, start)
        year = year_from if _decade_key(year_from) == _decade_key(year_to) else None
        return {
            "year": year,
            "yearFrom": year_from,
            "yearTo": year_to,
            "yearApprox": approx,
        }

    match = YEAR_TOKEN.search(raw)
    if not match:
        return {**empty, "yearApprox": approx}
    year = _signed_year(match.group(1), bce)
    if year is None:
        return {**empty, "yearApprox": approx}
    return {"year": year, "yearFrom": year, "yearTo": year, "yearApprox": approx}


def parse_year(date_value) -> int | None:
    """Return the single year for a catalogue date, or None.

    See parse_date. Cross-decade ranges return None even though the bounds are known.
    """
    return parse_date(date_value)["year"]


def catalogue_date(date_value) -> str | None:
    raw = str(date_value or "").strip()
    if raw.lower() in UNKNOWN_DATES:
        return None
    return raw


def parse_deaths(value) -> tuple[int | None, str, str | None]:
    """Return (deaths, deathsKind, deathsText).

    deathsKind is integer | range | text | unknown.
    Integer deaths stay integers, including recorded 0.
    A true range is two integers separated by a hyphen, e.g. 4800-7000.
    Other recorded casualty strings are text and are never used as numbers.
    Unknown stays (None, "unknown", None). Missing is not treated as zero.
    """
    if isinstance(value, bool):
        return None, "text", str(value)
    if isinstance(value, int):
        return value, "integer", None
    if isinstance(value, float) and value.is_integer():
        return int(value), "integer", None
    raw = str(value if value is not None else "").strip()
    if raw.lower() in UNKNOWN_DEATHS:
        return None, "unknown", None
    if re.fullmatch(r"-?\d+", raw):
        return int(raw), "integer", None
    if RANGE_DEATHS.fullmatch(raw):
        return None, "range", raw
    return None, "text", raw


def slugify(text: str) -> str:
    folded = "".join(
        ch
        for ch in unicodedata.normalize("NFKD", text or "")
        if not unicodedata.combining(ch)
    )
    slug = re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")
    return slug or "unknown"


def period_id(year: int | None) -> str | None:
    if year is None:
        return None
    for pid, _label, start, end in PERIODS:
        if start is None:
            if year <= end:
                return pid
        elif start <= year <= end:
            return pid
    return None


def region_id(lat, lon) -> str | None:
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return None
    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0):
        return None
    for rid, _label, pred in REGIONS:
        if pred(lat_f, lon_f):
            return rid
    return None


def ocean_id(sea_value) -> str | None:
    """Named ocean if the sea string says so; else named-sea slug; else None.

    international waters, continent-list labels, and place names without a
    water-body token stay null. No polygon lookup.
    """
    raw = str(sea_value or "").strip()
    key = raw.lower()
    if key in WEAK_SEAS or not raw:
        return None
    if re.search(r"\batlantic\b", key):
        return "atlantic"
    if re.search(r"\bpacific\b", key):
        return "pacific"
    if re.search(r"\bindian ocean\b", key):
        return "indian"
    if re.search(r"\barctic ocean\b", key):
        return "arctic"
    if re.search(r"\bsouthern ocean\b", key):
        return "southern"
    if WATER_BODY.search(raw):
        return slugify(raw)
    return None


def sea_id(sea_value) -> str:
    raw = str(sea_value or "").strip() or "international waters"
    return slugify(raw)


def build_rows(records: list[dict], slugs: list[str]) -> list[dict]:
    if len(records) != len(slugs):
        raise RuntimeError("catalogue and shard slug counts differ")
    rows = []
    for rec, slug in zip(records, slugs):
        parsed = parse_date(rec.get("date"))
        year = parsed["year"]
        deaths, deaths_kind, deaths_text = parse_deaths(rec.get("deaths"))
        sea = rec.get("sea")
        rows.append(
            {
                "slug": slug,
                "name": str(rec.get("name") or ""),
                "year": year,
                "yearFrom": parsed["yearFrom"],
                "yearTo": parsed["yearTo"],
                "yearApprox": parsed["yearApprox"],
                "date": catalogue_date(rec.get("date")),
                "lat": rec.get("lat"),
                "lon": rec.get("lon"),
                "cls": str(rec.get("cls") or ""),
                "deaths": deaths,
                "deathsKind": deaths_kind,
                "deathsText": deaths_text,
                "seaId": sea_id(sea),
                "precision": str(rec.get("precision") or ""),
                "periodId": period_id(year),
                "regionId": region_id(rec.get("lat"), rec.get("lon")),
                "oceanId": ocean_id(sea),
            }
        )
    return rows


def id_table(pairs: list[tuple[str, str]], notes: str) -> dict:
    return {
        "derived": True,
        "notes": notes,
        "labels": {pid: label for pid, label in pairs},
    }


def build_meta(records: list[dict], rows: list[dict], catalogue_sha: str) -> dict:
    sea_labels: dict[str, str] = {}
    ocean_labels = {oid: label for oid, label in OCEANS}
    for rec, row in zip(records, rows):
        sea_labels[row["seaId"]] = str(rec.get("sea") or "international waters")
        oid = row["oceanId"]
        if oid and oid not in ocean_labels:
            ocean_labels[oid] = str(rec.get("sea") or oid)

    def coverage(field: str) -> dict:
        known = sum(1 for row in rows if row[field] is not None)
        return {"known": known, "unknown": len(rows) - known}

    return {
        "n": len(rows),
        "generated": f"{GENERATOR_VERSION}:{catalogue_sha}",
        "catalogueSha256": catalogue_sha,
        "generator": GENERATOR_VERSION,
        "fields": {
            "slug": "Shard-index slug for this catalogue row.",
            "name": "Catalogue name.",
            "year": "Single year parsed from date, or null if unknown or a cross-decade range. BCE years are negative.",
            "yearFrom": "Earlier bound of the parsed date. Equals year for a point date. null if unknown.",
            "yearTo": "Later bound of the parsed date. Equals year for a point date. null if unknown.",
            "yearApprox": "True when the catalogue date says Approximately, circa, or c.",
            "date": "Catalogue date string, verbatim, or null if unknown.",
            "lat": "Catalogue latitude.",
            "lon": "Catalogue longitude.",
            "cls": "Catalogue class label.",
            "deaths": "Integer deaths, including recorded 0. null unless deathsKind is integer.",
            "deathsKind": "integer | range | text | unknown. Text figures are not numbers.",
            "deathsText": "Original range or text casualty string. null for integer and unknown.",
            "seaId": "Slug of the catalogue sea string.",
            "precision": "Catalogue coordinate precision.",
            "periodId": "Derived from year using DATA-AUDIT period buckets. null if year unknown or outside the table.",
            "regionId": "Derived from lat/lon boxes. null when the point falls outside the boxes.",
            "oceanId": "Derived: named ocean in the sea string, else named-sea slug, else null. No polygons.",
        },
        "derivation": {
            "year": (
                "BCE/BC years are negative, so 1200 BCE is -1200. CE years keep "
                "their sign, including years below 1200 such as 830 CE. "
                "Approximately, circa, and c. set yearApprox and do not change the year. "
                "A range of two 3- or 4-digit years sets yearFrom and yearTo. "
                "columns-v1 stores those bounds in yearRanges only when they are not the single year, "
                "so the raw index stays inside the size budget. "
                "year is the earlier end only when both ends fall in one decade "
                "(same sign and the same absolute year // 10); otherwise year is null. "
                "ISO dates such as 1418-01-01 are point years, not ranges. "
                "The catalogue date string is kept verbatim. Century-only dates stay unknown."
            ),
            "periodId": (
                "DATA-AUDIT buckets: pre-1800, 1800–1869, 1870–1913, 1914–1918, "
                "1919–1938, 1939–1945, 1946–1999, 2000–2026. Period is not conflict. "
                "Year 2149 is outside the table, so periodId is null."
            ),
            "regionId": (
                "Coarse lat/lon boxes, first match: arctic, antarctic, europe, "
                "africa, north-america, south-america, asia, oceania. Derived, "
                "not a catalogue country. Open-ocean points outside the boxes are null."
            ),
            "oceanId": (
                "No Natural Earth data. If sea names Atlantic/Pacific/Indian Ocean/"
                "Arctic Ocean/Southern Ocean, that ocean id is used. Else a named "
                "water body keeps a sea slug. international waters, continent-list "
                "labels, and place names without a water-body token are null."
            ),
            "deaths": (
                "Catalogue integers, including 0, stay integers with deathsKind=integer. "
                "Hyphen ranges such as 4800-7000 are deathsKind=range. Other recorded "
                "strings (estimates, 500+, parenthetical notes) are deathsKind=text. "
                "Range and text set deaths to null and deathsText to the original. "
                "Text values are never parsed as numbers. Unknown stays unknown."
            ),
        },
        "coverage": {
            "year": coverage("year"),
            "deaths": {
                "integer": sum(1 for row in rows if row["deathsKind"] == "integer"),
                "recordedZero": sum(1 for row in rows if row["deaths"] == 0),
                "range": sum(1 for row in rows if row["deathsKind"] == "range"),
                "text": sum(1 for row in rows if row["deathsKind"] == "text"),
                "unknown": sum(1 for row in rows if row["deathsKind"] == "unknown"),
            },
            "periodId": coverage("periodId"),
            "regionId": coverage("regionId"),
            "oceanId": coverage("oceanId"),
        },
        "periods": id_table(
            [(pid, label) for pid, label, _s, _e in PERIODS],
            "Derived from parsed year. Unknown year → unknown bucket, not a period id.",
        ),
        "regions": id_table(
            [(rid, label) for rid, label, _pred in REGIONS],
            "Derived lat/lon boxes. Labels include '(derived)'. Not catalogue countries.",
        ),
        "oceans": {
            "derived": True,
            "notes": (
                "Derived from the catalogue sea string. Named-sea ids appear when "
                "no ocean name is present. Unknown ocean is null, not a guessed basin."
            ),
            "labels": dict(sorted(ocean_labels.items())),
        },
        "seas": {
            "derived": False,
            "notes": "Slug of the catalogue sea field, including international waters.",
            "labels": dict(sorted(sea_labels.items())),
        },
    }


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=False)
    path.write_text(text + "\n", encoding="utf-8")


def pack_index(rows: list[dict]) -> dict:
    """Columnar wire format that stays inside the raw/gzip budget.

    slug is stored only when it differs from slugify(name). Dictionary fields
    store integer offsets. expand_index() restores the contract row objects.
    """
    dicts: dict[str, list] = {field: [] for field in DICT_FIELDS}
    offsets: dict[str, dict] = {field: {} for field in DICT_FIELDS}
    # yearFrom/yearTo are expanded onto every row, but stored only for ranges.
    columns: dict[str, list] = {
        field: [] for field in ROW_FIELDS if field not in {"slug", "yearFrom", "yearTo"}
    }
    exceptions: dict[str, str] = {}
    year_ranges: dict[str, list[int]] = {}

    for i, row in enumerate(rows):
        name = row["name"]
        slug = row["slug"]
        if slug != slugify(name):
            exceptions[str(i)] = slug
        year_from = row["yearFrom"]
        year_to = row["yearTo"]
        year = row["year"]
        if year_from is not None and (year is None or year_from != year or year_to != year):
            year_ranges[str(i)] = [year_from, year_to]
        for field in columns:
            value = row[field]
            if field in DICT_FIELDS:
                if value is None:
                    columns[field].append(None)
                else:
                    table = offsets[field]
                    if value not in table:
                        table[value] = len(dicts[field])
                        dicts[field].append(value)
                    columns[field].append(table[value])
            else:
                columns[field].append(value)

    return {
        "n": len(rows),
        "format": INDEX_FORMAT,
        "fields": list(ROW_FIELDS),
        "slugRule": (
            "slug = slugExceptions[i] if present, else slugify(name). "
            "slugify: NFKD, strip combining marks, lowercase, non-alnum to hyphen."
        ),
        "dicts": dicts,
        "columns": columns,
        "slugExceptions": exceptions,
        "yearRanges": year_ranges,
    }


def expand_index(doc: dict) -> list[dict]:
    rows_in = doc.get("rows")
    if isinstance(rows_in, list) and rows_in and isinstance(rows_in[0], dict):
        return rows_in
    if doc.get("format") != INDEX_FORMAT:
        raise RuntimeError(f"unsupported index format {doc.get('format')}")
    n = int(doc["n"])
    columns = doc["columns"]
    dicts = doc["dicts"]
    exceptions = doc.get("slugExceptions") or {}
    year_ranges = doc.get("yearRanges") or {}
    rows = []
    for i in range(n):
        name = columns["name"][i]
        slug = exceptions.get(str(i)) or slugify(name)
        values = {"slug": slug, "name": name}
        for field in ROW_FIELDS:
            if field in {"slug", "name", "yearFrom", "yearTo"}:
                continue
            value = columns[field][i]
            if field in DICT_FIELDS and value is not None:
                value = dicts[field][value]
            values[field] = value
        bounds = year_ranges.get(str(i))
        if isinstance(bounds, list) and len(bounds) == 2:
            values["yearFrom"] = bounds[0]
            values["yearTo"] = bounds[1]
        else:
            values["yearFrom"] = values["year"]
            values["yearTo"] = values["year"]
        rows.append({field: values[field] for field in ROW_FIELDS})
    return rows


def generate(out_dir: Path, shards_index: Path) -> dict:
    catalogue_sha = sha256_file(CATALOGUE)
    records = load_catalogue()
    slugs = load_shard_slugs(shards_index, len(records))
    rows = build_rows(records, slugs)
    meta = build_meta(records, rows, catalogue_sha)
    meta["indexFormat"] = INDEX_FORMAT
    meta["indexExpansion"] = (
        "dist/data/expansion/index.json is columns-v1. Expand to contract rows "
        "with fields slug, name, year, yearFrom, yearTo, yearApprox, date, lat, lon, cls, deaths, deathsKind, deathsText, "
        "seaId, precision, periodId, regionId, oceanId. Dictionary columns hold "
        "integer offsets into dicts, including deathsKind. "
        "slugExceptions overrides slugify(name). "
        "yearRanges[i] is [yearFrom, yearTo] when the bounds are not the single year; "
        "otherwise yearFrom and yearTo equal year."
    )
    index_doc = pack_index(rows)
    restored = expand_index(index_doc)
    if restored != rows:
        raise RuntimeError("packed index did not round-trip to contract rows")
    write_json(out_dir / "index.json", index_doc)
    write_json(out_dir / "meta.json", meta)
    return {"n": len(rows), "sha": catalogue_sha, "out": str(out_dir)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--shards-index", type=Path, default=SHARDS_INDEX)
    args = parser.parse_args(argv)
    try:
        info = generate(args.out_dir, args.shards_index)
    except (OSError, RuntimeError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"[expansion-index] {exc}", file=sys.stderr)
        return 1
    print(f"[expansion-index] n={info['n']} sha={info['sha']} out={info['out']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
