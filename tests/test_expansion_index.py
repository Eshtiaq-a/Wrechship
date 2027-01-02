#!/usr/bin/env python3
"""Honesty and contract tests for the expansion index and stats generators."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
CATALOGUE = ROOT / "data" / "incidents.js"
SHARDS_INDEX = ROOT / "dist" / "data" / "shards" / "index.json"
OUT_DIR = ROOT / "dist" / "data" / "expansion"
INDEX_PATH = OUT_DIR / "index.json"
META_PATH = OUT_DIR / "meta.json"
STATS_PATH = OUT_DIR / "stats-summary.json"
STATS_CSV = OUT_DIR / "stats-summary.csv"
INDEX_SCHEMA = ROOT / "docs" / "expansion" / "contracts" / "index-schema.json"
STATS_SCHEMA = ROOT / "docs" / "expansion" / "contracts" / "stats-schema.json"

ROW_FIELDS = [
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
]
DATE_CASES = {
    "1200 BCE": {"year": -1200, "yearFrom": -1200, "yearTo": -1200, "yearApprox": False},
    "830 CE (Approximately)": {"year": 830, "yearFrom": 830, "yearTo": 830, "yearApprox": True},
    "1500– 1525": {"year": None, "yearFrom": 1500, "yearTo": 1525, "yearApprox": False},
    "1495": {"year": 1495, "yearFrom": 1495, "yearTo": 1495, "yearApprox": False},
    "December 1565": {"year": 1565, "yearFrom": 1565, "yearTo": 1565, "yearApprox": False},
    "1418-01-01": {"year": 1418, "yearFrom": 1418, "yearTo": 1418, "yearApprox": False},
    "1510-01-01": {"year": 1510, "yearFrom": 1510, "yearTo": 1510, "yearApprox": False},
    "1608-10-20": {"year": 1608, "yearFrom": 1608, "yearTo": 1608, "yearApprox": False},
}
AUDIT_N = 20938
AUDIT_SHA = "1657f9cd9412ddebbc75b0e8e9f61c1695ddba4bde943535cd8aa258a20cd1dd"
GZIP_BUDGET = 450 * 1024
RAW_BUDGET = int(1.8 * 1024 * 1024)

sys.path.insert(0, str(SCRIPTS))
import generate_expansion_index as gen  # noqa: E402
import generate_expansion_stats as stats_gen  # noqa: E402


def load_catalogue() -> list[dict]:
    result = subprocess.run(
        ["node", str(SCRIPTS / "incidents_io.mjs"), "load"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def catalogue_sha() -> str:
    return hashlib.sha256(CATALOGUE.read_bytes()).hexdigest()


def parse_year(date_value) -> int | None:
    return gen.parse_year(date_value)


def ensure_shards() -> None:
    if SHARDS_INDEX.is_file():
        index = json.loads(SHARDS_INDEX.read_text(encoding="utf-8"))
        if int(index.get("total", 0)) == len(load_catalogue()):
            return
    subprocess.run(
        [sys.executable, str(SCRIPTS / "generate_shards.py")],
        cwd=str(ROOT),
        check=True,
    )


@pytest.fixture(scope="module")
def catalogue():
    return load_catalogue()


@pytest.fixture(scope="module")
def built(catalogue):
    ensure_shards()
    subprocess.run(
        [sys.executable, str(SCRIPTS / "generate_expansion_index.py")],
        cwd=str(ROOT),
        check=True,
    )
    subprocess.run(
        [sys.executable, str(SCRIPTS / "generate_expansion_stats.py")],
        cwd=str(ROOT),
        check=True,
    )
    index_doc = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    summary = json.loads(STATS_PATH.read_text(encoding="utf-8"))
    rows = gen.expand_index(index_doc)
    return {
        "index": index_doc,
        "rows": rows,
        "meta": meta,
        "stats": summary,
        "catalogue": catalogue,
    }


RANGE_DEATHS = re.compile(r"^\d+\s*-\s*\d+$")
TEXT_DEATHS = {
    "470 (est. 1600)",
    "1547 (est. 1800)",
    "1500 (est.)",
    "500+",
    "58 (53 children)",
}


def deaths_kind(value) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
        return "integer"
    raw = str(value if value is not None else "").strip()
    if raw.lower() in {"", "unknown", "n/a"}:
        return "unknown"
    if re.fullmatch(r"-?\d+", raw):
        return "integer"
    if RANGE_DEATHS.fullmatch(raw):
        return "range"
    return "text"


def expected_from_catalogue(catalogue: list[dict]) -> dict:
    years = []
    integer_deaths = []
    range_deaths = 0
    text_deaths = 0
    unknown_deaths = 0
    recorded_zero = 0
    unknown_year = 0
    literal_unknown_dates = 0
    for rec in catalogue:
        date = rec.get("date")
        if str(date).strip() == "Unknown":
            literal_unknown_dates += 1
        year = parse_year(date)
        if year is None:
            unknown_year += 1
        else:
            years.append(year)
        deaths = rec.get("deaths")
        kind = deaths_kind(deaths)
        if kind == "integer":
            integer_deaths.append(int(deaths))
            if int(deaths) == 0:
                recorded_zero += 1
        elif kind == "range":
            range_deaths += 1
        elif kind == "text":
            text_deaths += 1
        else:
            unknown_deaths += 1
    return {
        "n": len(catalogue),
        "knownYears": len(years),
        "unknownYears": unknown_year,
        "literalUnknownDates": literal_unknown_dates,
        "integerDeaths": len(integer_deaths),
        "integerSum": sum(integer_deaths),
        "recordedZero": recorded_zero,
        "rangeDeaths": range_deaths,
        "textDeaths": text_deaths,
        "unknownDeaths": unknown_deaths,
        "yearMin": min(years) if years else None,
        "yearMax": max(years) if years else None,
    }


def test_schemas_exist():
    index_schema = json.loads(INDEX_SCHEMA.read_text(encoding="utf-8"))
    stats_schema = json.loads(STATS_SCHEMA.read_text(encoding="utf-8"))
    assert index_schema["$defs"]["row"]["required"] == ROW_FIELDS
    assert index_schema["properties"]["format"]["const"] == "columns-v1"
    assert [item["const"] for item in index_schema["properties"]["fields"]["prefixItems"]] == ROW_FIELDS
    assert index_schema["properties"]["columns"]["required"] == [
        field for field in ROW_FIELDS if field not in {"slug", "yearFrom", "yearTo"}
    ]
    assert "yearRanges" in index_schema["required"]
    assert index_schema["$defs"]["meta"]["required"][-3:] == ["periods", "regions", "oceans"]
    assert "deathsKind" in index_schema["properties"]["dicts"]["required"]
    assert stats_schema["properties"]["deaths"]["required"] == [
        "integer",
        "integerSum",
        "recordedZero",
        "range",
        "text",
        "unknown",
    ]


def test_row_contract_and_slugs(built):
    catalogue = built["catalogue"]
    rows = built["rows"]
    meta = built["meta"]
    assert built["index"]["format"] == "columns-v1"
    assert built["index"]["fields"] == ROW_FIELDS
    shard = json.loads(SHARDS_INDEX.read_text(encoding="utf-8"))
    slugs = gen.load_shard_slugs(SHARDS_INDEX, len(catalogue))

    assert built["index"]["n"] == len(catalogue) == len(rows) == meta["n"]
    assert meta["catalogueSha256"] == catalogue_sha()
    assert list(rows[0].keys()) == ROW_FIELDS
    assert len({row["slug"] for row in rows}) == len(rows)

    for i, (rec, row) in enumerate(zip(catalogue, rows)):
        assert set(row) == set(ROW_FIELDS)
        assert row["slug"] == slugs[i]
        assert row["slug"] in shard["slugs"]
        assert row["name"] == rec["name"]
        assert row["lat"] == rec["lat"]
        assert row["lon"] == rec["lon"]
        assert row["cls"] == rec["cls"]
        assert row["precision"] == rec["precision"]
        assert "desc" not in row and "src" not in row


def test_unknown_and_zero_honesty(built):
    catalogue = built["catalogue"]
    rows = built["rows"]
    expected = expected_from_catalogue(catalogue)

    for rec, row in zip(catalogue, rows):
        parsed = gen.parse_date(rec.get("date"))
        year = parsed["year"]
        assert row["year"] == year
        assert row["yearFrom"] == parsed["yearFrom"]
        assert row["yearTo"] == parsed["yearTo"]
        assert row["yearApprox"] is parsed["yearApprox"]
        if rec.get("date") not in (None, "") and str(rec.get("date")).strip().lower() not in {"unknown", "-", "n/a"}:
            assert row["date"] == str(rec.get("date")).strip()
        if year is None:
            assert row["periodId"] is None
        deaths = rec.get("deaths")
        kind = deaths_kind(deaths)
        assert row["deathsKind"] == kind
        if kind == "integer":
            assert row["deaths"] == int(deaths)
            assert row["deathsText"] is None
            if int(deaths) == 0:
                assert row["deaths"] == 0
        elif kind == "unknown":
            assert row["deaths"] is None
            assert row["deathsText"] is None
        else:
            assert row["deaths"] is None
            assert row["deathsText"] == str(deaths)

    zeros = [row for row in rows if row["deaths"] == 0]
    unknown = [row for row in rows if row["deathsKind"] == "unknown"]
    assert len(zeros) == expected["recordedZero"]
    assert len(unknown) == expected["unknownDeaths"]
    assert all(row["deaths"] is None for row in unknown)


def test_derived_fields_documented(built):
    meta = built["meta"]
    rows = built["rows"]
    assert meta["periods"]["derived"] is True
    assert meta["regions"]["derived"] is True
    assert meta["oceans"]["derived"] is True
    assert "derived" in meta["fields"]["periodId"].lower()
    assert "derived" in meta["fields"]["regionId"].lower()
    assert "derived" in meta["fields"]["oceanId"].lower()
    assert "Natural Earth" in meta["derivation"]["oceanId"]

    period_ids = set(meta["periods"]["labels"])
    region_ids = set(meta["regions"]["labels"])
    ocean_ids = set(meta["oceans"]["labels"])
    sea_ids = set(meta["seas"]["labels"])

    for row in rows:
        if row["periodId"] is not None:
            assert row["periodId"] in period_ids
            assert row["year"] is not None
        if row["regionId"] is not None:
            assert row["regionId"] in region_ids
        if row["oceanId"] is not None:
            assert row["oceanId"] in ocean_ids
        assert row["seaId"] in sea_ids
        if row["seaId"] == "international-waters":
            assert row["oceanId"] is None


def test_stats_match_catalogue(built):
    expected = expected_from_catalogue(built["catalogue"])
    summary = built["stats"]
    rows = built["rows"]

    assert summary["n"] == expected["n"]
    assert summary["year"]["known"] == expected["knownYears"]
    assert summary["year"]["unknown"] == expected["unknownYears"]
    assert summary["year"]["min"] == expected["yearMin"]
    assert summary["year"]["max"] == expected["yearMax"]
    assert summary["deaths"]["integer"] == expected["integerDeaths"]
    assert summary["deaths"]["integerSum"] == expected["integerSum"]
    assert summary["deaths"]["recordedZero"] == expected["recordedZero"]
    assert summary["deaths"]["range"] == expected["rangeDeaths"]
    assert summary["deaths"]["text"] == expected["textDeaths"]
    assert summary["deaths"]["unknown"] == expected["unknownDeaths"]
    assert (
        summary["deaths"]["integer"]
        + summary["deaths"]["range"]
        + summary["deaths"]["text"]
        + summary["deaths"]["unknown"]
        == expected["n"]
    )
    assert "rangeOrText" not in summary["deaths"]
    assert sum(1 for row in rows if row["year"] is not None) == expected["knownYears"]
    assert STATS_CSV.is_file()
    csv_text = STATS_CSV.read_text(encoding="utf-8")
    assert csv_text.splitlines()[0] == "section,key,value"
    assert f"deaths,unknown,{expected['unknownDeaths']}" in csv_text
    assert f"deaths,recordedZero,{expected['recordedZero']}" in csv_text
    assert f"deaths,range,{expected['rangeDeaths']}" in csv_text
    assert f"deaths,text,{expected['textDeaths']}" in csv_text


def test_audit_cross_check(built):
    """Cross-check published audit figures against the live catalogue."""
    expected = expected_from_catalogue(built["catalogue"])
    sha = catalogue_sha()
    if expected["n"] == AUDIT_N and sha == AUDIT_SHA:
        assert expected["knownYears"] == 4336
        assert expected["unknownYears"] == 16602
        assert expected["literalUnknownDates"] == 16598
        assert expected["unknownDeaths"] == 20677
        assert expected["recordedZero"] == 20
        assert expected["integerDeaths"] == 248
        assert expected["integerSum"] == 209222
        assert expected["rangeDeaths"] == 8
        assert expected["textDeaths"] == 5
        assert expected["rangeDeaths"] + expected["textDeaths"] == 13
        periods = built["stats"]["period"]
        assert periods["pre-1800"] == 68
        assert periods["1800-1869"] == 77
        assert periods["1870-1913"] == 377
        assert periods["1914-1918"] == 270
        assert periods["1919-1938"] == 616
        assert periods["1939-1945"] == 1107
        assert periods["1946-1999"] == 1342
        assert periods["2000-2026"] == 478
        # 2149 is a known year outside the period table.
        assert periods["unknown"] == expected["unknownYears"] + 1
    else:
        pytest.skip("catalogue grew or SHA changed; audit cross-check is baseline-only")


def test_index_budget_and_determinism(built):
    raw = INDEX_PATH.read_bytes()
    gz = gzip.compress(raw, compresslevel=9, mtime=0)
    assert len(raw) <= RAW_BUDGET, f"index raw {len(raw)} exceeds {RAW_BUDGET}"
    assert len(gz) <= GZIP_BUDGET, f"index gzip {len(gz)} exceeds {GZIP_BUDGET}"

    first_index = INDEX_PATH.read_bytes()
    first_meta = META_PATH.read_bytes()
    first_stats = STATS_PATH.read_bytes()
    subprocess.run(
        [sys.executable, str(SCRIPTS / "generate_expansion_index.py")],
        cwd=str(ROOT),
        check=True,
    )
    subprocess.run(
        [sys.executable, str(SCRIPTS / "generate_expansion_stats.py")],
        cwd=str(ROOT),
        check=True,
    )
    assert INDEX_PATH.read_bytes() == first_index
    assert META_PATH.read_bytes() == first_meta
    assert STATS_PATH.read_bytes() == first_stats


def test_titanic_and_range_examples(built):
    rows = {row["slug"]: row for row in built["rows"]}
    titanic = rows.get("titanic")
    assert titanic is not None
    assert titanic["year"] == 1912
    assert titanic["deaths"] == 1500
    assert titanic["periodId"] == "1870-1913"

    estonia = rows.get("estonia")
    assert estonia is not None
    assert estonia["name"] != "Prestonian"
    assert estonia["deaths"] == 852

    ranges = [row for row in built["rows"] if row["deathsKind"] == "range"]
    texts = [row for row in built["rows"] if row["deathsKind"] == "text"]
    assert all(row["deaths"] is None for row in ranges + texts)
    assert all(RANGE_DEATHS.fullmatch(row["deathsText"]) for row in ranges)
    if catalogue_sha() == AUDIT_SHA:
        assert len(ranges) == 8
        assert {row["deathsText"] for row in texts} == TEXT_DEATHS
        assert built["stats"]["deaths"]["integerSum"] == 209222


def test_columns_v1_types_and_nulls(built):
    doc = built["index"]
    n = doc["n"]
    assert doc["format"] == "columns-v1"
    assert doc["fields"] == ROW_FIELDS
    for field in ROW_FIELDS:
        if field in {"slug", "yearFrom", "yearTo"}:
            continue
        assert len(doc["columns"][field]) == n
    assert isinstance(doc["yearRanges"], dict)
    for i, row in enumerate(built["rows"]):
        kind_off = doc["columns"]["deathsKind"][i]
        assert doc["dicts"]["deathsKind"][kind_off] == row["deathsKind"]
        if row["year"] is None:
            assert doc["columns"]["year"][i] is None
        if row["deathsKind"] != "integer":
            assert doc["columns"]["deaths"][i] is None
        if row["periodId"] is None:
            assert doc["columns"]["periodId"][i] is None
        if row["regionId"] is None:
            assert doc["columns"]["regionId"][i] is None
        if row["oceanId"] is None:
            assert doc["columns"]["oceanId"][i] is None
    meta = built["meta"]
    for table in ("periods", "regions", "oceans"):
        assert meta[table]["derived"] is True
        assert isinstance(meta[table]["labels"], dict)
        assert meta[table]["notes"]


def test_premodern_date_strings():
    for raw, expected in DATE_CASES.items():
        parsed = gen.parse_date(raw)
        assert parsed == expected, raw
        assert gen.catalogue_date(raw) == raw


def test_premodern_catalogue_rows(built):
    by_date = {}
    for rec, row in zip(built["catalogue"], built["rows"]):
        by_date.setdefault(str(rec.get("date")), row)
    expected_names = {
        "1200 BCE": "The Cape Gelidonya shipwreck",
        "830 CE (Approximately)": "Belitung shipwreck",
        "1500– 1525": "Highbourne Cay Wreck",
        "1495": "Gribshunden",
        "December 1565": "San Juan de Pasajes",
        "1418-01-01": "Grace Dieu",
        "1510-01-01": "Mary Rose",
        "1608-10-20": "HMS Prince Royal",
    }
    for raw, name in expected_names.items():
        row = by_date[raw]
        assert row["name"] == name
        assert row["date"] == raw
        parsed = DATE_CASES[raw]
        assert row["year"] == parsed["year"]
        assert row["yearFrom"] == parsed["yearFrom"]
        assert row["yearTo"] == parsed["yearTo"]
        assert row["yearApprox"] is parsed["yearApprox"]
    gelidonya = by_date["1200 BCE"]
    assert gelidonya["year"] == -1200
    assert gelidonya["periodId"] == "pre-1800"


def test_generators_reject_missing_index(tmp_path):
    missing = tmp_path / "missing.json"
    with pytest.raises(FileNotFoundError):
        gen.load_shard_slugs(missing, 1)
    with pytest.raises(FileNotFoundError):
        stats_gen.load_json(tmp_path / "nope.json")
