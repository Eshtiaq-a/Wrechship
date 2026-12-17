#!/usr/bin/env python3
"""
Generate chunked JSON shards + slug index for Cloudflare Pages dynamic
wreck renderer (functions/wreck/[slug].js).

- 20,930 catalogue records → 20,930 content slugs (deduped by normalized name + alias groups)
- Static file precedence: existing 5,534 pages in dist/wreck/ served FIRST
- Function serves only catalogue slugs NOT already static (≈15,400)
- Alias slugs (5) mapped to canonical in index.json "aliases"
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IO_JS = ROOT / "scripts" / "incidents_io.mjs"
ALIAS_FILE = ROOT / "data" / "seo_aliases.json"
DEFAULT_OUT = ROOT / "dist" / "data" / "shards"

CHUNK_SIZE = 750

PREFIX_RE = re.compile(
    r"^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|hmnas|rfa|ins|pns|ijn|sms|ssv|sv|rv)\s+",
    re.I,
)
FAMOUS = re.compile(
    r"titanic|lusitania|wilhelm\s*gustloff|empress\s*of\s*ireland|edmund\s*fitzgerald|"
    r"thistlegorm|costa\s*concordia|estonia|kursk|bismarck|hood|arizona|yamato|"
    r"britannic|carpathia|dona\s*paz|doña\s*paz|lancastria|cap\s*arcona|goya|"
    r"general\s*von\s*steuben|mary\s*rose|vasa|andrea\s*doria|ocean\s*osprey|"
    r"exxon\s*valdez|deepwater|halifax\s*explosion|dong\s*fang",
    re.I,
)


def load_incidents() -> list[dict]:
    result = subprocess.run(
        ["node", str(IO_JS), "load"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr or "failed to load incidents")
    return json.loads(result.stdout)


def ascii_fold(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(ch)
    )


def normalize_name(name: str) -> str:
    n = ascii_fold(PREFIX_RE.sub("", (name or "").strip().lower()))
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"\s+", " ", n).strip()
    return n


def slugify(name: str) -> str:
    n = ascii_fold(PREFIX_RE.sub("", (name or "").strip().lower()))
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"[\s_]+", "-", n).strip("-")
    n = re.sub(r"-{2,}", "-", n)
    return n[:80] or "wreck"


def deaths_num(val) -> int:
    if isinstance(val, (int, float)):
        return int(val)
    m = re.search(r"\d+", str(val or ""))
    return int(m.group(0)) if m else 0


def score(rec: dict) -> float:
    s = 0.0
    s += min(deaths_num(rec.get("deaths")), 8000) / 10.0
    desc = str(rec.get("desc") or "")
    if len(desc) > 120:
        s += 40
    elif len(desc) > 40:
        s += 20
    src = rec.get("src") or []
    if isinstance(src, list) and src:
        s += 35 + min(len(src), 3) * 5
        if any("wikipedia.org" in str(u) for u in src):
            s += 25
    if rec.get("precision") == "exact":
        s += 12
    if FAMOUS.search(str(rec.get("name") or "")):
        s += 220
    name = str(rec.get("name") or "")
    if name and name.lower() not in {"unknown", "n/a"}:
        s += 8
    return s


def is_seo_eligible(rec: dict) -> bool:
    name = str(rec.get("name") or "").strip()
    if not name or name.lower() in {"unknown", "n/a", "ship"}:
        return False
    if re.match(r"^unnamed\b", name, re.I):
        return False
    if re.match(r"^(two|three|four|several)\s+unknown\b", name, re.I):
        return False
    desc = str(rec.get("desc") or "").strip()
    if len(desc) < 40:
        return False
    src = rec.get("src") if isinstance(rec.get("src"), list) else []
    has_wiki = any("wikipedia.org" in str(u) for u in src)
    if not src and not FAMOUS.search(name):
        return False
    if not has_wiki and deaths_num(rec.get("deaths")) < 20 and not FAMOUS.search(name):
        return False
    return True


def load_alias_cfg() -> dict:
    return json.loads(ALIAS_FILE.read_text(encoding="utf-8")) if ALIAS_FILE.exists() else {"groups": []}


def build_alias_indexes(cfg: dict) -> tuple[dict[str, dict], dict[str, str]]:
    by_name: dict[str, dict] = {}
    redirect_to: dict[str, str] = {}
    for group in cfg.get("groups") or []:
        canonical = str(group.get("canonical_slug") or "").strip()
        if not canonical:
            continue
        for raw in group.get("match_names") or []:
            key = normalize_name(str(raw))
            if key:
                by_name[key] = group
        for slug in group.get("redirect_slugs") or []:
            s = str(slug).strip()
            if s and s != canonical:
                redirect_to[s] = canonical
                folded = slugify(s.replace("-", " "))
                if folded and folded != canonical:
                    redirect_to[folded] = canonical
    return by_name, redirect_to


def event_year(rec: dict):
    raw = str(rec.get("date") or "")
    m = re.search(r"(18|19|20)\d{2}", raw)
    return int(m.group(0)) if m else None


def sea_tokens(sea: str) -> set[str]:
    stop = {
        "the", "of", "off", "near", "and", "in", "on", "to", "a", "an", "from",
        "coast", "island", "islands", "river", "bay", "strait", "sea", "ocean",
        "waters", "international", "unknown",
    }
    parts = re.split(r"[^a-z0-9]+", ascii_fold(sea or "").lower())
    return {p for p in parts if len(p) > 2 and p not in stop}


def normalize_cls(cls: str) -> str:
    c = (cls or "").lower()
    return {"passenger_ferry": "ferry", "cargo_merchant": "cargo", "enviro": "environmental"}.get(c, c)


def build_related(
    records: list[dict],
    slugs: dict[int, str],
    display_names: dict[int, str],
    pool_cap: int = 200,
) -> dict[int, list[list[str]]]:
    """Deterministic related links per record. Mirrors the static build's
    ranking: same category+year > same category+nearby year > shared sea
    tokens, tie-broken by documentation score. Returns idx -> [[slug, name]...]."""
    year_of = {i: event_year(r) for i, r in enumerate(records)}
    cls_of = {i: normalize_cls(str(r.get("cls") or "")) for i, r in enumerate(records)}
    tokens_of = {i: sea_tokens(str(r.get("sea") or "")) for i, r in enumerate(records)}
    nkey_of = {i: normalize_name(str(r.get("name") or "")) for i, r in enumerate(records)}
    score_of = {i: score(r) for i, r in enumerate(records)}

    by_year_cls: dict[tuple, list[int]] = {}
    by_token: dict[str, list[int]] = {}
    for i in range(len(records)):
        y = year_of[i]
        if y is not None:
            by_year_cls.setdefault((y, cls_of[i]), []).append(i)
        for t in tokens_of[i]:
            by_token.setdefault(t, []).append(i)
    # Bound token pools: best-scored records first (deterministic)
    for t in by_token:
        pool = by_token[t]
        if len(pool) > pool_cap:
            pool.sort(key=lambda j: (-score_of[j], str(records[j].get("name") or "").lower(), j))
            by_token[t] = pool[:pool_cap]

    rel: dict[int, list[list[str]]] = {}
    for i in range(len(records)):
        candidates: dict[int, float] = {}
        y = year_of[i]

        def consider(pool: list[int], pts: float) -> None:
            for j in pool:
                if j == i or nkey_of[j] == nkey_of[i]:
                    continue
                candidates[j] = candidates.get(j, 0.0) + pts

        if y is not None:
            consider(by_year_cls.get((y, cls_of[i]), []), 6.0)
            for dy in (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5):
                consider(by_year_cls.get((y + dy, cls_of[i]), []), 2.0)
        for t in tokens_of[i]:
            consider(by_token.get(t, []), 1.5)

        ranked = sorted(
            candidates.items(),
            key=lambda kv: (
                -kv[1],
                abs((year_of[kv[0]] or 0) - (y or 0)),
                str(records[kv[0]].get("name") or "").lower(),
            ),
        )
        out: list[list[str]] = []
        seen: set[str] = set()
        for j, _pts in ranked:
            slug_j = slugs.get(j)
            if not slug_j or slug_j in seen or slug_j == slugs.get(i):
                continue
            seen.add(slug_j)
            out.append([slug_j, display_names.get(j) or str(records[j].get("name") or "")])
            if len(out) >= 6:
                break
        rel[i] = out
    return rel


def main() -> int:
    out_dir = DEFAULT_OUT
    if "--out" in sys.argv:
        out_dir = Path(sys.argv[sys.argv.index("--out") + 1])

    records = load_incidents()
    total = len(records)
    print(f"[shards] catalogue records: {total}")

    alias_cfg = load_alias_cfg()
    alias_by_name, config_redirects = build_alias_indexes(alias_cfg)

    # ------------------------------------------------------------------
    # Rank ALL records by score (alias-group dedup, best score wins)
    # This matches generate_wreck_pages.py pick_top(limit=None)
    # ------------------------------------------------------------------
    best: dict[str, dict] = {}
    alias_names: dict[str, set[str]] = {}

    for idx, rec in enumerate(records):
        name = str(rec.get("name") or "").strip()
        if not name or name.lower() in {"unknown", "n/a", "ship"}:
            continue
        try:
            lat = float(rec["lat"])
            lon = float(rec["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue

        # Note: we do NOT filter by is_seo_eligible — ALL valid records get pages
        nkey = normalize_name(name)
        if not nkey:
            continue
        group = alias_by_name.get(nkey)
        key = f"alias:{group['id']}" if group else nkey
        cand = dict(rec)
        cand["_score"] = score(cand)
        cand["_cat_index"] = idx
        if group:
            cand["_alias_group"] = group
            if group.get("preferred_name"):
                cand["_preferred_name"] = str(group["preferred_name"])
            alias_names.setdefault(key, set()).add(name)
            if group.get("preferred_name"):
                alias_names[key].add(str(group["preferred_name"]))
        prev = best.get(key)
        if not prev or cand["_score"] > prev["_score"]:
            if prev and prev.get("_alias_names"):
                cand["_alias_names"] = set(prev["_alias_names"])
            best[key] = cand
        if key in alias_names:
            best[key].setdefault("_alias_names", set()).update(alias_names[key])
            best[key]["_alias_names"].add(name)

    ranked = sorted(best.values(), key=lambda r: r["_score"], reverse=True)

    # ------------------------------------------------------------------
    # Assign canonical slugs in score order (winner first gets base slug)
    # ------------------------------------------------------------------
    used_slugs: set[str] = set()
    dynamic_slug_of: dict[int, str] = {}
    aliases: dict[str, str] = {}

    def dedupe(base: str) -> str:
        slug = base
        i = 2
        while slug in used_slugs or slug in aliases:
            slug = f"{base}-{i}"
            i += 1
        return slug

    for rec in ranked:
        idx = rec["_cat_index"]
        group = rec.get("_alias_group") or {}
        forced = str(group.get("canonical_slug") or "").strip()
        base = forced or slugify(str(rec.get("_preferred_name") or rec["name"]))
        slug = dedupe(base)
        used_slugs.add(slug)
        dynamic_slug_of[idx] = slug
        if group:
            for alias_slug in group.get("redirect_slugs") or []:
                a = str(alias_slug).strip()
                if a and a != slug and a not in aliases:
                    aliases[a] = slug

    # Remaining records (not in ranked = non-eligible or no name/coords) get slugs too
    for idx, rec in enumerate(records):
        if idx in dynamic_slug_of:
            continue
        base = slugify(str(rec.get("name") or ""))
        slug = dedupe(base)
        used_slugs.add(slug)
        dynamic_slug_of[idx] = slug

    # Config alias redirects always win
    for a, c in config_redirects.items():
        aliases.setdefault(a, c)

    print(f"[shards] content slugs assigned: {len(dynamic_slug_of)}")
    print(f"[shards] alias redirects       : {len(aliases)}")
    assert len(dynamic_slug_of) == total

    # ------------------------------------------------------------------
    # Verify against existing static slugs (for info only)
    # ------------------------------------------------------------------
    static_dir = ROOT / "wreck"
    static_slugs = {d.name for d in static_dir.iterdir() if d.is_dir()} if static_dir.exists() else set()
    matched = static_slugs & set(dynamic_slug_of.values())
    print(f"[shards] static slugs total    : {len(static_slugs)}")
    print(f"[shards] static slugs matched  : {len(matched)}")
    print(f"[shards] static slugs orphaned : {len(static_slugs - matched)} (served statically, not in catalogue)")

    # ------------------------------------------------------------------
    # Build related links (deterministic, mirrors static build)
    # ------------------------------------------------------------------
    display_names = {}
    for idx, rec in enumerate(records):
        nkey = normalize_name(str(rec.get("name") or ""))
        group = alias_by_name.get(nkey)
        display_names[idx] = str(group.get("preferred_name")) if group and group.get("preferred_name") else str(rec.get("name") or "")

    related = build_related(records, dynamic_slug_of, display_names)

    # ------------------------------------------------------------------
    # Write chunks + index (catalogue order for stable chunk boundaries)
    # ------------------------------------------------------------------
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("wrecks-*.json"):
        old.unlink()

    order = [dynamic_slug_of[i] for i in range(total)]
    chunks: list[list[dict]] = []
    slugs_index: dict[str, list[int]] = {}
    for start in range(0, total, CHUNK_SIZE):
        chunk_records = []
        for offset in range(len(records[start : start + CHUNK_SIZE])):
            rec = dict(records[start + offset])
            i = start + offset
            rec["slug"] = order[i]
            rec["rel"] = related.get(i, [])
            chunk_records.append(rec)
        chunk_id = len(chunks)
        chunks.append(chunk_records)
        for offset in range(len(chunk_records)):
            slugs_index[order[start + offset]] = [chunk_id, offset]

    for chunk_id, chunk_records in enumerate(chunks):
        p = out_dir / f"wrecks-{chunk_id}.json"
        p.write_text(
            json.dumps(chunk_records, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

    index_doc = {
        "v": 1,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "base": "https://wrechship.pages.dev",
        "total": total,
        "chunkSize": CHUNK_SIZE,
        "chunks": len(chunks),
        "slugs": slugs_index,
        "aliases": aliases,
    }
    (out_dir / "index.json").write_text(
        json.dumps(index_doc, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    sizes = sorted(
        (p.stat().st_size for p in out_dir.glob("wrecks-*.json")), reverse=True
    )
    index_bytes = (out_dir / "index.json").stat().st_size

    print(f"[shards] chunks               : {len(chunks)} x {CHUNK_SIZE}")
    print(f"[shards] max chunk bytes      : {sizes[0] if sizes else 0}")
    print(f"[shards] index.json bytes     : {index_bytes}")
    print(f"[shards] total files to add   : {len(chunks) + 1} (chunks + index)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
