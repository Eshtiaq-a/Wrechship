#!/usr/bin/env python3
"""
Wreckship incident ingest automation.

Add shipwreck / maritime-incident records to data/incidents.js without
hand-editing the catalogue.

Examples:
  # Full automatic pipeline (Wikipedia year lists + Wikidata)
  python3 scripts/ingest_incidents.py auto --dry-run
  python3 scripts/ingest_incidents.py auto

  # Dry-run pull of recently touched Wikidata shipwrecks
  python3 scripts/ingest_incidents.py from-wikidata --since 2025-01-01 --dry-run

  # Import a CSV dropped into data/incoming/
  python3 scripts/ingest_incidents.py from-csv data/incoming/new_wrecks.csv

  # Add one incident from the CLI
  python3 scripts/ingest_incidents.py add \\
    --name "Example Ferry" --date 2026-03-01 --lat 23.7 --lon 90.4 \\
    --cls ferry --deaths 12 --sea "Buriganga River" \\
    --desc "Capsized after collision." --src "https://example.com"

  # Validate the catalogue
  python3 scripts/ingest_incidents.py validate
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
DATA_JS = ROOT / "data" / "incidents.js"
IO_JS = ROOT / "scripts" / "incidents_io.mjs"
STATE_FILE = ROOT / "data" / "ingest_state.json"
UA = "WreckshipIngest/1.0 (https://www.wreckship.me; educational shipwreck catalogue)"

# Local import for Wikipedia discovery
sys.path.insert(0, str(ROOT / "scripts"))
try:
    from wikipedia_shipwrecks import discover_wikipedia_years  # type: ignore
except Exception:  # pragma: no cover
    discover_wikipedia_years = None  # type: ignore

VALID_CLS = {
    "military",
    "ferry",
    "passenger_ferry",
    "submarine",
    "submersible",
    "cargo",
    "cargo_merchant",
    "enviro",
    "environmental",
    "other",
    "unknown",
}


@dataclass
class Stats:
    considered: int = 0
    added: int = 0
    skipped_dup: int = 0
    skipped_invalid: int = 0


def run_node_load() -> list[dict[str, Any]]:
    result = subprocess.run(
        ["node", str(IO_JS), "load"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr or "failed to load incidents.js")
    return json.loads(result.stdout)


def run_node_save(records: list[dict[str, Any]]) -> None:
    payload = json.dumps(records, ensure_ascii=False)
    result = subprocess.run(
        ["node", str(IO_JS), "save"],
        cwd=str(ROOT),
        input=payload,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr or "failed to save incidents.js")
    if result.stderr:
        print(result.stderr.strip(), file=sys.stderr)


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def strip_markup(value: str) -> str:
    """Remove HTML/script-ish markup from catalogue text fields."""
    cleaned = re.sub(r"<[^>]*>", "", value or "")
    cleaned = cleaned.replace("<", "").replace(">", "")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def safe_http_url(value: str) -> str | None:
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        parsed = urllib.parse.urlparse(raw)
    except Exception:
        return None
    if parsed.scheme not in {"http", "https"}:
        return None
    if not parsed.netloc:
        return None
    return raw


def record_key(rec: dict[str, Any]) -> str:
    name = normalize_name(str(rec.get("name", "")))
    date = str(rec.get("date", "")).strip().lower()
    try:
        lat = f"{float(rec['lat']):.3f}"
        lon = f"{float(rec['lon']):.3f}"
    except (KeyError, TypeError, ValueError):
        lat, lon = "", ""
    return f"{name}|{date}|{lat}|{lon}"


def soft_name_key(rec: dict[str, Any]) -> str:
    """Name-only key used to avoid re-adding famous vessels with slightly different coords."""
    return normalize_name(str(rec.get("name", "")))


def valid_coords(lat: Any, lon: Any) -> bool:
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False
    if not math.isfinite(lat_f) or not math.isfinite(lon_f):
        return False
    if lat_f < -90 or lat_f > 90 or lon_f < -180 or lon_f > 180:
        return False
    if lat_f == 0 and lon_f == 0:
        return False
    return True


def normalize_record(raw: dict[str, Any]) -> dict[str, Any] | None:
    name = strip_markup(str(raw.get("name") or ""))
    if not name or name.lower() in {"unknown", "n/a", "ship"}:
        # Still allow Unknown if coords+desc are rich, but prefer skipping blanks
        if not strip_markup(str(raw.get("desc") or "")):
            return None

    lat = raw.get("lat")
    lon = raw.get("lon")
    if not valid_coords(lat, lon):
        return None

    cls = str(raw.get("cls") or "cargo").strip().lower() or "cargo"
    if cls not in VALID_CLS:
        cls = "cargo"

    deaths = raw.get("deaths", "Unknown")
    if deaths is None or deaths == "":
        deaths = "Unknown"
    elif isinstance(deaths, str):
        deaths = strip_markup(deaths) or "Unknown"
        if re.fullmatch(r"-?\d+", deaths):
            deaths = int(deaths)
    elif isinstance(deaths, float) and deaths.is_integer():
        deaths = int(deaths)

    src = raw.get("src") or []
    if isinstance(src, str):
        src = [src] if src.strip() else []
    if not isinstance(src, list):
        src = []
    src = [u for u in (safe_http_url(str(s)) for s in src) if u]

    desc = strip_markup(str(raw.get("desc") or ""))
    if len(desc) < 11:
        # Keep short but useful; worker filters <10 later. Pad lightly if empty.
        if not desc:
            desc = f"{name} maritime incident."
        if len(desc) <= 10:
            desc = desc + " Documented shipwreck/incident record."

    precision = str(raw.get("precision") or "approx").strip().lower()
    if precision not in {"exact", "approx"}:
        precision = "approx"

    sea = strip_markup(str(raw.get("sea") or "international waters")) or "international waters"
    event_date = strip_markup(str(raw.get("date") or "Unknown")) or "Unknown"

    return {
        "name": name or "Unknown",
        "date": event_date,
        "lat": round(float(lat), 6),
        "lon": round(float(lon), 6),
        "cls": cls,
        "deaths": deaths,
        "sea": sea,
        "precision": precision,
        "desc": desc[:600],
        "src": src[:8],
    }


def merge_records(
    existing: list[dict[str, Any]],
    incoming: Iterable[dict[str, Any]],
    *,
    strict_name_dedupe: bool = True,
) -> tuple[list[dict[str, Any]], Stats]:
    stats = Stats()
    by_key = {record_key(r): r for r in existing}
    by_name = {soft_name_key(r): r for r in existing if soft_name_key(r)}

    out = list(existing)
    for raw in incoming:
        stats.considered += 1
        rec = normalize_record(raw)
        if not rec:
            stats.skipped_invalid += 1
            continue
        key = record_key(rec)
        name_key = soft_name_key(rec)
        if key in by_key:
            stats.skipped_dup += 1
            continue
        if strict_name_dedupe and name_key and name_key in by_name:
            stats.skipped_dup += 1
            continue
        out.append(rec)
        by_key[key] = rec
        if name_key:
            by_name[name_key] = rec
        stats.added += 1
    return out, stats


def load_state() -> dict[str, Any]:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def http_get_json(url: str, timeout: int = 90, retries: int = 3) -> Any:
    import time as _time

    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 — network soft-fail with backoff
            last_err = exc
            _time.sleep(2 ** attempt)
    raise RuntimeError(last_err)


def parse_wkt_point(value: str) -> tuple[float, float] | None:
    # Point(lon lat)
    m = re.search(r"Point\(\s*([-\d\.]+)\s+([-\d\.]+)\s*\)", value or "", re.I)
    if not m:
        return None
    lon = float(m.group(1))
    lat = float(m.group(2))
    return lat, lon


def _wikidata_binding_to_row(b: dict[str, Any]) -> dict[str, Any] | None:
    label = b.get("itemLabel", {}).get("value")
    coord = b.get("coord", {}).get("value")
    parsed = parse_wkt_point(coord or "")
    if not label or not parsed:
        return None
    lat, lon = parsed
    when = (b.get("when") or {}).get("value")
    date = when[:10] if when else "Unknown"
    deaths_raw = (b.get("deaths") or {}).get("value")
    deaths: Any = "Unknown"
    if deaths_raw is not None:
        try:
            deaths = int(float(deaths_raw))
        except ValueError:
            deaths = str(deaths_raw)
    article = (b.get("article") or {}).get("value")
    item = b.get("item", {}).get("value")
    desc = (b.get("desc") or {}).get("value") or f"{label} — shipwreck recorded in Wikidata."
    src = [u for u in (article, item) if u]
    blob = f"{label} {desc}".lower()
    cls = "cargo"
    if "submarine" in blob:
        cls = "submarine"
    elif "submersible" in blob:
        cls = "submersible"
    elif any(k in blob for k in ("ferry", "passenger", "liner", "cruise")):
        cls = "ferry"
    elif any(k in blob for k in ("hms ", "uss ", "battleship", "destroyer", "frigate", "cruiser")):
        cls = "military"
    return {
        "name": label,
        "date": date,
        "lat": lat,
        "lon": lon,
        "cls": cls,
        "deaths": deaths,
        "sea": "international waters",
        "precision": "approx",
        "desc": desc,
        "src": src,
    }


def fetch_wikidata(since: str, limit: int) -> list[dict[str, Any]]:
    """Fetch shipwreck items modified on/after since (YYYY-MM-DD)."""
    since_dt = f"{since}T00:00:00Z"
    query = f"""
SELECT ?item ?itemLabel ?coord ?when ?deaths ?article ?modified ?desc WHERE {{
  ?item wdt:P31 wd:Q852190 ;
        wdt:P625 ?coord ;
        schema:dateModified ?modified .
  OPTIONAL {{ ?item wdt:P585 ?when . }}
  OPTIONAL {{ ?item wdt:P1120 ?deaths . }}
  OPTIONAL {{ ?item schema:description ?desc . FILTER(LANG(?desc) = "en") }}
  OPTIONAL {{
    ?article schema:about ?item ;
             schema:isPartOf <https://en.wikipedia.org/> .
  }}
  FILTER(?modified >= "{since_dt}"^^xsd:dateTime)
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
ORDER BY DESC(?modified)
LIMIT {int(limit)}
"""
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode(
        {"format": "json", "query": query}
    )
    data = http_get_json(url, timeout=120)
    rows = []
    for b in data.get("results", {}).get("bindings", []):
        row = _wikidata_binding_to_row(b)
        if row:
            rows.append(row)
    return rows


def fetch_wikidata_by_sinking_date(since: str, limit: int) -> list[dict[str, Any]]:
    """Fetch shipwrecks whose point-in-time (P585) is on/after since."""
    since_dt = f"{since}T00:00:00Z"
    query = f"""
SELECT ?item ?itemLabel ?coord ?when ?deaths ?article ?desc WHERE {{
  ?item wdt:P31/wdt:P279* wd:Q852190 ;
        wdt:P625 ?coord ;
        wdt:P585 ?when .
  OPTIONAL {{ ?item wdt:P1120 ?deaths . }}
  OPTIONAL {{ ?item schema:description ?desc . FILTER(LANG(?desc) = "en") }}
  OPTIONAL {{
    ?article schema:about ?item ;
             schema:isPartOf <https://en.wikipedia.org/> .
  }}
  FILTER(?when >= "{since_dt}"^^xsd:dateTime)
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
ORDER BY DESC(?when)
LIMIT {int(limit)}
"""
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode(
        {"format": "json", "query": query}
    )
    try:
        data = http_get_json(url, timeout=120)
    except Exception as exc:
        print(f"wikidata sinking-date query failed: {exc}")
        return []
    rows = []
    for b in data.get("results", {}).get("bindings", []):
        row = _wikidata_binding_to_row(b)
        if row:
            rows.append(row)
    return rows


def read_csv(path: Path) -> list[dict[str, Any]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            # Flexible headers
            def pick(*names: str) -> str:
                for n in names:
                    for k, v in row.items():
                        if k and k.strip().lower() == n.lower() and v is not None and str(v).strip():
                            return str(v).strip()
                return ""

            src_raw = pick("src", "source", "sources", "url")
            src = [s.strip() for s in re.split(r"[|;]", src_raw) if s.strip()] if src_raw else []
            rows.append(
                {
                    "name": pick("name", "ship", "vessel", "wreck"),
                    "date": pick("date", "sunk", "sunk_date", "year"),
                    "lat": pick("lat", "latitude"),
                    "lon": pick("lon", "lng", "longitude"),
                    "cls": pick("cls", "class", "category", "type") or "cargo",
                    "deaths": pick("deaths", "casualties", "fatalities") or "Unknown",
                    "sea": pick("sea", "waters", "location", "area") or "international waters",
                    "precision": pick("precision") or "approx",
                    "desc": pick("desc", "description", "notes", "details"),
                    "src": src,
                }
            )
        return rows


def read_json(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "incidents" in data:
        data = data["incidents"]
    if not isinstance(data, list):
        raise ValueError("JSON must be an array of incidents")
    return data


def cmd_validate(_: argparse.Namespace) -> int:
    records = run_node_load()
    bad_coords = [r for r in records if not valid_coords(r.get("lat"), r.get("lon"))]
    missing_desc = [r for r in records if len(str(r.get("desc") or "")) <= 10]
    print(f"records: {len(records)}")
    print(f"invalid_coords: {len(bad_coords)}")
    print(f"short_desc: {len(missing_desc)}")
    if bad_coords:
        print("examples invalid coords:")
        for r in bad_coords[:5]:
            print(" -", r.get("name"), r.get("lat"), r.get("lon"))
    return 0 if not bad_coords else 1


def cmd_scrub(args: argparse.Namespace) -> int:
    """Remove invalid-coordinate rows from data/incidents.js."""
    records = run_node_load()
    kept = [r for r in records if valid_coords(r.get("lat"), r.get("lon"))]
    removed = len(records) - len(kept)
    print(f"records={len(records)} kept={len(kept)} removed_invalid_coords={removed}")
    if args.dry_run:
        print("dry-run: no files written")
        return 0
    if removed == 0:
        print("nothing to scrub")
        return 0
    run_node_save(kept)
    print(f"updated {DATA_JS}")
    return 0


def apply_and_maybe_write(
    incoming: list[dict[str, Any]],
    *,
    dry_run: bool,
    strict_name_dedupe: bool = True,
) -> int:
    existing = run_node_load()
    merged, stats = merge_records(existing, incoming, strict_name_dedupe=strict_name_dedupe)
    print(
        f"considered={stats.considered} added={stats.added} "
        f"skipped_dup={stats.skipped_dup} skipped_invalid={stats.skipped_invalid} "
        f"total={len(merged)}"
    )
    if dry_run:
        print("dry-run: no files written")
        if stats.added:
            preview = [normalize_record(r) for r in incoming]
            preview = [r for r in preview if r]
            for r in preview[:10]:
                if record_key(r) not in {record_key(x) for x in existing}:
                    if not strict_name_dedupe or soft_name_key(r) not in {
                        soft_name_key(x) for x in existing
                    }:
                        print(" +", r["name"], r["date"], r["lat"], r["lon"])
        return 0
    if stats.added == 0:
        print("nothing to write")
        return 0
    run_node_save(merged)
    print(f"updated {DATA_JS}")
    return 0


def cmd_from_wikidata(args: argparse.Namespace) -> int:
    rows = fetch_wikidata(args.since, args.limit)
    print(f"fetched {len(rows)} wikidata candidates since {args.since}")
    code = apply_and_maybe_write(rows, dry_run=args.dry_run, strict_name_dedupe=not args.allow_name_dupes)
    if not args.dry_run:
        state = load_state()
        state["wikidata_last_since"] = args.since
        state["wikidata_last_run"] = datetime.now(timezone.utc).isoformat()
        state["wikidata_last_fetched"] = len(rows)
        save_state(state)
    return code


def cmd_from_csv(args: argparse.Namespace) -> int:
    rows = read_csv(Path(args.path))
    return apply_and_maybe_write(rows, dry_run=args.dry_run, strict_name_dedupe=not args.allow_name_dupes)


def cmd_from_json(args: argparse.Namespace) -> int:
    rows = read_json(Path(args.path))
    return apply_and_maybe_write(rows, dry_run=args.dry_run, strict_name_dedupe=not args.allow_name_dupes)


def cmd_add(args: argparse.Namespace) -> int:
    row = {
        "name": args.name,
        "date": args.date,
        "lat": args.lat,
        "lon": args.lon,
        "cls": args.cls,
        "deaths": args.deaths,
        "sea": args.sea,
        "precision": args.precision,
        "desc": args.desc,
        "src": args.src or [],
    }
    return apply_and_maybe_write([row], dry_run=args.dry_run, strict_name_dedupe=not args.allow_name_dupes)


def cmd_from_incoming(args: argparse.Namespace) -> int:
    incoming_dir = ROOT / "data" / "incoming"
    incoming_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(
        [
            p
            for p in incoming_dir.iterdir()
            if p.is_file() and p.suffix.lower() in {".csv", ".json"} and not p.name.startswith(".")
        ]
    )
    if not files:
        print(f"no CSV/JSON files in {incoming_dir}")
        return 0
    all_rows: list[dict[str, Any]] = []
    for path in files:
        print(f"reading {path.name}")
        if path.suffix.lower() == ".csv":
            all_rows.extend(read_csv(path))
        else:
            all_rows.extend(read_json(path))
    return apply_and_maybe_write(
        all_rows, dry_run=args.dry_run, strict_name_dedupe=not args.allow_name_dupes
    )


def cmd_auto(args: argparse.Namespace) -> int:
    """
    End-to-end discovery pipeline for newly documented wrecks:
      1) Wikipedia List of shipwrecks in YYYY (current + prior years)
      2) Wikidata items modified recently
      3) Wikidata items with recent sinking dates
      4) Optional CSV/JSON drops in data/incoming/
    """
    if discover_wikipedia_years is None:
        print("wikipedia discovery module unavailable", file=sys.stderr)
        return 2

    now = datetime.now(timezone.utc)
    years = [now.year - i for i in range(max(1, int(args.years)))]
    years = sorted(set(years), reverse=True)

    all_rows: list[dict[str, Any]] = []
    print(f"auto: wikipedia years={years}")
    wiki_rows = discover_wikipedia_years(
        years,
        geocode=not args.skip_geocode,
        max_geocode=int(args.max_geocode),
    )
    print(f"auto: wikipedia geocoded={len(wiki_rows)}")
    all_rows.extend(wiki_rows)

    since = args.since or (now - timedelta(days=int(args.lookback_days))).strftime("%Y-%m-%d")
    print(f"auto: wikidata modified since={since}")
    try:
        wd_mod = fetch_wikidata(since, int(args.limit))
        print(f"auto: wikidata modified={len(wd_mod)}")
        all_rows.extend(wd_mod)
    except Exception as exc:
        print(f"auto: wikidata modified failed: {exc}")

    print(f"auto: wikidata sinking-date since={since}")
    wd_when = fetch_wikidata_by_sinking_date(since, int(args.limit))
    print(f"auto: wikidata sinking-date={len(wd_when)}")
    all_rows.extend(wd_when)

    if not args.skip_incoming:
        incoming_dir = ROOT / "data" / "incoming"
        if incoming_dir.exists():
            for path in sorted(incoming_dir.iterdir()):
                if not path.is_file() or path.name.startswith("."):
                    continue
                if path.suffix.lower() == ".csv":
                    print(f"auto: incoming csv {path.name}")
                    all_rows.extend(read_csv(path))
                elif path.suffix.lower() == ".json":
                    print(f"auto: incoming json {path.name}")
                    all_rows.extend(read_json(path))

    before = len(run_node_load())
    code = apply_and_maybe_write(
        all_rows, dry_run=args.dry_run, strict_name_dedupe=not args.allow_name_dupes
    )
    after = before if args.dry_run else len(run_node_load())

    state = load_state()
    state["auto_last_run"] = now.isoformat()
    state["auto_years"] = years
    state["auto_since"] = since
    state["auto_candidates"] = len(all_rows)
    state["auto_catalogue_before"] = before
    state["auto_catalogue_after"] = after
    state["auto_dry_run"] = bool(args.dry_run)
    if not args.dry_run:
        save_state(state)
    else:
        # Still persist geocode cache via wikipedia module; keep state informative on stdout.
        print(json.dumps({k: state[k] for k in state if k.startswith("auto_")}, indent=2))
    return code


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Ingest maritime incidents into data/incidents.js")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--dry-run", action="store_true", help="Preview changes without writing")
        sp.add_argument(
            "--allow-name-dupes",
            action="store_true",
            help="Allow same vessel name if coords/date differ",
        )

    sp = sub.add_parser("validate", help="Validate current catalogue")
    sp.set_defaults(func=cmd_validate)

    sp = sub.add_parser("scrub", help="Remove invalid-coordinate rows from the catalogue")
    sp.add_argument("--dry-run", action="store_true")
    sp.set_defaults(func=cmd_scrub)

    sp = sub.add_parser("from-wikidata", help="Pull recently modified Wikidata shipwrecks")
    sp.add_argument("--since", default="2025-01-01", help="ISO date YYYY-MM-DD")
    sp.add_argument("--limit", type=int, default=200, help="Max SPARQL rows")
    add_common(sp)
    sp.set_defaults(func=cmd_from_wikidata)

    sp = sub.add_parser(
        "auto",
        help="Discover new wrecks from Wikipedia year lists + Wikidata and merge into the catalogue",
    )
    sp.add_argument("--years", type=int, default=2, help="Include current year and N-1 prior years")
    sp.add_argument("--lookback-days", type=int, default=45, help="Wikidata lookback window")
    sp.add_argument("--since", default="", help="Override Wikidata since date (YYYY-MM-DD)")
    sp.add_argument("--limit", type=int, default=300, help="Max Wikidata rows per query")
    sp.add_argument("--max-geocode", type=int, default=150, help="Max Nominatim lookups per run")
    sp.add_argument("--skip-geocode", action="store_true", help="Skip Nominatim geocoding")
    sp.add_argument("--skip-incoming", action="store_true", help="Ignore data/incoming drops")
    add_common(sp)
    sp.set_defaults(func=cmd_auto)

    sp = sub.add_parser("from-csv", help="Import incidents from a CSV file")
    sp.add_argument("path")
    add_common(sp)
    sp.set_defaults(func=cmd_from_csv)

    sp = sub.add_parser("from-json", help="Import incidents from a JSON file")
    sp.add_argument("path")
    add_common(sp)
    sp.set_defaults(func=cmd_from_json)

    sp = sub.add_parser("from-incoming", help="Import all CSV/JSON files in data/incoming/")
    add_common(sp)
    sp.set_defaults(func=cmd_from_incoming)

    sp = sub.add_parser("add", help="Add a single incident from CLI flags")
    sp.add_argument("--name", required=True)
    sp.add_argument("--date", required=True)
    sp.add_argument("--lat", type=float, required=True)
    sp.add_argument("--lon", type=float, required=True)
    sp.add_argument("--cls", default="cargo")
    sp.add_argument("--deaths", default="Unknown")
    sp.add_argument("--sea", default="international waters")
    sp.add_argument("--precision", default="approx", choices=["exact", "approx"])
    sp.add_argument("--desc", required=True)
    sp.add_argument("--src", action="append", default=[])
    add_common(sp)
    sp.set_defaults(func=cmd_add)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
