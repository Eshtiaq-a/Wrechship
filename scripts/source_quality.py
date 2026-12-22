#!/usr/bin/env python3
"""G5 — Provenance & source-quality heuristics for WRECKSHIP Phase 2G.

Offline-only module: classifies source URLs from domain/path patterns,
assesses whether a given source can plausibly support a concrete claim
field, and produces source-coverage (bucket) statistics.

Hard rule (interface contract): this module NEVER invents sources or
citations. It only classifies and assesses the URLs a record actually
carries in its `src` list. Nothing here touches the network.

Classes (classify_source)
-------------------------
wikidata    — wikidata.org item pages (Q-ids), /wiki/Q… or /entity/Q…
aggregator  — list / index / timeline / registry pages (Wikipedia
              "List of …" articles, traffic-registry sites)
primary     — government (.gov / .gov.xx / mod.uk / gov.uk), museum
              (museum TLD / "museum" in host), wreck-survey sites
secondary   — ordinary Wikipedia article pages, news / trade press
unknown     — everything else; `reason` names the rule reached

Support policy (assess_support) — deliberately conservative:
  supported     the URL itself carries the claimed token (ship name,
                4-digit year embedded in the URL title or path).
  plausible      the source class is capable of supporting the field
                (capability matrix below) but content cannot be
                verified offline.
  unverifiable   the source class is not capable of supporting the
                field (e.g. a list page cited for casualty detail).
  contradicted   the claim's 4-digit year conflicts with the 4-digit
                year embedded in the URL (date-ish fields only).

Capability matrix (class -> which claim fields it can back):
  primary   : all concrete fields (date, deaths, vessel_type,
              location, name) — plausible
  secondary : all concrete fields — plausible
  aggregator: identity / existence / approximate date — plausible;
              casualty & detail fields — unverifiable
  wikidata  : structured fields (date, name, deaths, coordinates) —
              plausible; narrative detail fields — unverifiable
  unknown   : everything — unverifiable
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

# --------------------------------------------------------------------------
# classify_source
# --------------------------------------------------------------------------

# (compiled regex applied to the URL-decoded path title or host, description)
_WIKI_LIST_TITLE = re.compile(
    r"^(List_?of|List of|Index_?of|Index of|Timeline|Chronology|"
    r"Timeline_of|Chronology_of)",
    re.IGNORECASE,
)
_QID = re.compile(r"[Qq]\d+")
_YEAR_4DIGIT = re.compile(r"\b(1\d{3}|20\d{2}|2100)\b")

# host rules, checked in order. Matched host wins; description is the
# reason fragment.
_HOST_RULES: list[tuple[re.Pattern, str, str]] = [
    # -- primary: government & museum & wreck-survey --------------------
    (re.compile(r"(\.gov|\.mil|\.int|\.agency)(\.[a-z]{2})?$", re.I),
     "government / military domain (.gov / .mil / .gov.xx / .int)"),
    (re.compile(r"(^|\.)gov\.uk$", re.I), "UK government domain (gov.uk)"),
    (re.compile(r"(^|\.)mod\.uk$", re.I), "UK ministry domain (mod.uk)"),
    (re.compile(r"(\.museum$)|(^museum\.|\bmuseum\b)", re.I),
     "museum domain (museum TLD / 'museum' in host)"),
    (re.compile(r"^canmore(\.[a-z]{2,3}){0,2}$", re.I),
     "wreck-survey database (Canmore)"),
    # -- aggregator: registries / logs / traffic data -------------------
    (re.compile(r"(^|\.)shipwrecklog\.(com|net)$", re.I),
     "shipwreck incident log/registry"),
    (re.compile(r"(^|\.)marinetraffic\.com$", re.I),
     "vessel-traffic data registry"),
    (re.compile(r"(^|\.)vesseltracker\.com$", re.I),
     "vessel-traffic data registry"),
    # -- secondary: news & trade press ----------------------------------
    (re.compile(r"news\.", re.I), "news outlet (news.* host prefix)"),
    (re.compile(
        r"(^|\.)?(bbc\.co\.uk|bbc\.com|reuters\.com|apnews\.com|msn\.com|"
        r"independent\.co\.uk|kyivpost\.com|laodong\.vn|nbcrightnow\.com|"
        r"wcvb\.com|bangkokpost\.com|arubatoday\.com|fishingnews\.co\.uk|"
        r"maritime-executive\.com|balticshipping\.com)$", re.I),
     "known news / trade-press domain"),
]


def _host(url: str) -> str:
    try:
        return (urlparse(url).netloc or "").lower()
    except ValueError:
        return url.lower()


def _wiki_title(url: str) -> str:
    """Path title after /wiki/ on a wikipedia.org host, else ''."""
    p = urlparse(url)
    path = p.path or ""
    m = re.search(r"/wiki/(.+?)(#.*)?$", path)
    return m.group(1) if m else ""


def classify_source(url_or_page: str) -> dict:
    """Offline URL classifier. Returns {"class", "reason"}."""
    raw = (url_or_page or "").strip()
    if not raw:
        return {"class": "unknown", "reason": "empty input"}
    host = _host(raw)

    # 1) Wikidata item pages: Q-id under /wiki/ or /entity/
    m = urlparse(raw)
    path = (m.path or "").lower()
    qmatch = re.search(r"/(wiki|entity)/Q\d+", path, re.I)
    if host.endswith("wikidata.org") and qmatch:
        return {"class": "wikidata",
                "reason": "wikidata.org item page with Q-id in path"}

    # 2) Wikipedia pages
    if host.endswith("wikipedia.org"):
        title = _wiki_title(raw)
        if _WIKI_LIST_TITLE.match(title):
            return {"class": "aggregator",
                    "reason": "Wikipedia list/index/timeline page "
                               f"({title})"}
        if title:
            return {"class": "secondary",
                    "reason": "Wikipedia article page (non-list) "
                               f"({title})"}

    # 3) host-rule scan (primary -> aggregator -> secondary)
    for pattern, reason in _HOST_RULES:
        if pattern.search(host):
            cls = "primary" if reason.startswith(
                ("government", "UK government", "UK ministry", "museum",
                 "wreck-survey")) else \
                ("aggregator" if "registry" in reason or "log" in reason
                 else "secondary")
            return {"class": cls, "reason": reason}

    return {"class": "unknown",
            "reason": "no wikidata / wikipedia / gov / museum / "
                      "registry / news pattern matched "
                      f"(host={host or raw})"}


# --------------------------------------------------------------------------
# assess_support
# --------------------------------------------------------------------------

_DATE_FIELDS = {"date", "loss_date", "year", "sunk", "sinking_date"}
_CASUALTY_FIELDS = {"deaths", "casualties", "losses", "casualty_count"}
_DETAIL_FIELDS = {"vessel_type", "location_context", "location", "description",
                  "desc", "cause"}
_IDENTITY_FIELDS = {"name", "alias", "slug"}


def _years_in(text: str) -> set[int]:
    """4-digit years in text; underscores/dashes tokenized so 'in_2026' counts."""
    norm = re.sub(r"[^a-z0-9]+", " ", (text or "").lower())
    return {int(y) for y in _YEAR_4DIGIT.findall(norm)}


def _norm_tokens(text: str) -> list[str]:
    t = re.sub(r"[^a-z0-9]+", " ", (text or "").lower())
    return [w for w in t.split() if w]


def assess_support(record: dict, claim_field: str, value: Any, url: str) -> str:
    """Can `url` plausibly support `record[claim_field] = value`?

    Conservative, offline: content of the source is never fetched; only
    URL-visible tokens and class-based capability are used. See module
    docstring for the full policy.
    """
    field = (claim_field or "").lower()
    cls = classify_source(url)["class"]

    # 1) Contradiction: 4-digit year in the value conflicts with a 4-digit
    #    year embedded in the URL (list-page titles, /YYYY/ paths).
    #    Date-ish fields only, to avoid false positives on other values.
    if field in _DATE_FIELDS or (isinstance(value, str) and
                                 _years_in(value) and "date" in field):
        url_years = _years_in(urlparse(url).path or "")
        val_years = _years_in(str(value))
        if url_years and val_years and not (url_years & val_years):
            return "contradicted"

    # 2) URL-visible token support (the strongest offline signal).
    url_norm = re.sub(r"[^a-z0-9]+", " ", (urlparse(url).path or
                                           "").lower())
    if field in _IDENTITY_FIELDS and isinstance(value, str):
        toks = _norm_tokens(value)
        # require most significant tokens to appear (>= 2, or 1 if name is
        # one token)
        hit = sum(1 for t in toks if t in url_norm.split())
        if toks and hit >= max(1, min(2, len(toks))):
            return "supported"
    if field in _DATE_FIELDS and isinstance(value, str):
        vyears = _years_in(value)
        if vyears and vyears <= _years_in(urlparse(url).path or ""):
            return "supported"

    # 3) Capability matrix.
    if cls in ("primary", "secondary"):
        return "plausible"
    if cls == "wikidata":
        if field in _DETAIL_FIELDS:
            return "unverifiable"
        return "plausible"
    if cls == "aggregator":
        if field in _CASUALTY_FIELDS or field in _DETAIL_FIELDS:
            return "unverifiable"
        return "plausible"
    return "unverifiable"  # unknown source


# --------------------------------------------------------------------------
# bucket_report
# --------------------------------------------------------------------------

DEFAULT_GENERIC_THRESHOLD = 3


def bucket_report(records: list[dict],
                  generic_threshold: int = DEFAULT_GENERIC_THRESHOLD) -> dict:
    """Source-coverage stats over the records actually provided.

    Flags:
      - zero-source records (count + slugs)
      - single-source records (count + slugs)
      - generic-bucket pages: any page URL backing >= generic_threshold
        records (page-level concentration)
      - records whose single source is a generic-class page
        (wikidata Q-item / list page) — class-level concentration

    Never invents sources; works only on the `src` lists present.
    """
    n = len(records)
    slugs = [r.get("slug") or r.get("id") or "?" for r in records]

    zero_src = [s for r, s in zip(records, slugs)
                if not (r.get("src") or [])]
    single_src = [s for r, s in zip(records, slugs)
                  if len(r.get("src") or []) == 1]
    multi_src = [s for r, s in zip(records, slugs)
                 if len(r.get("src") or []) >= 2]

    # per-URL record backing (dedupe by slug within a record)
    backing = collections.defaultdict(set)
    classes: dict[str, dict] = {}
    total_urls = 0
    for r in records:
        s = r.get("slug") or r.get("id") or "?"
        for u in dict.fromkeys(r.get("src") or []):  # dedupe, keep order
            total_urls += 1
            backing[u].add(s)
            cls = classify_source(u)
            classes.setdefault(u, cls)

    class_distribution = collections.Counter(
        c["class"] for c in classes.values())

    generic_buckets = [
        {"url": u, "class": classes[u]["class"],
         "records_backed": len(backing[u])}
        for u in sorted(backing, key=lambda x: (-len(backing[x]), x))
        if len(backing[u]) >= generic_threshold
    ]

    generic_classes = {"wikidata", "aggregator"}
    single_on_generic = [
        s for r, s in zip(records, slugs)
        if len(r.get("src") or []) == 1
        and classes.get(r["src"][0], {}).get("class") in generic_classes
    ]
    records_on_generic = len({s for u, ss in backing.items()
                              for s in ss
                              if classes[u]["class"] in generic_classes})

    return {
        "n_records": n,
        "zero_source_records": len(zero_src),
        "zero_source_slugs": zero_src,
        "single_source_records": len(single_src),
        "single_source_slugs": single_src,
        "multi_source_records": len(multi_src),
        "total_source_urls": total_urls,
        "distinct_source_urls": len(backing),
        "class_distribution": {
            "primary": class_distribution.get("primary", 0),
            "secondary": class_distribution.get("secondary", 0),
            "aggregator": class_distribution.get("aggregator", 0),
            "wikidata": class_distribution.get("wikidata", 0),
            "unknown": class_distribution.get("unknown", 0),
        },
        "generic_buckets": generic_buckets,
        "records_on_generic_classes": records_on_generic,
        "single_source_on_generic_records": len(single_on_generic),
        "single_source_on_generic_slugs": single_on_generic,
    }


# --------------------------------------------------------------------------
# CLI — sample-based reporting over the shards
# --------------------------------------------------------------------------

PILOT_SLUGS = [
    "royal-oak", "empress-of-ireland",
    "unnamed-shipwreck-canmore-289544", "unnamed-shipwreck-canmore-289542",
    "unnamed-shipwreck-canmore-289540", "unnamed-shipwreck-canmore-289539",
    "unnamed-shipwreck-canmore-289528",
    "globe-star-ship", "katina-p", "sunny-south-clipper", "gulland-t239",
    "cyclops", "laconia", "caribou", "juneau", "khukri", "dorsetshire",
    "lexington", "titanic", "wilhelm-gustloff",
]


def _load_records(repo_root: Path, slugs: list[str]) -> list[dict]:
    idx = json.loads((repo_root / "dist/data/shards/index.json").read_text())
    chunks = [json.loads((repo_root / "dist/data/shards" /
                          f"wrecks-{i}.json").read_text())
              for i in range(idx["chunks"])]
    by_slug = {r["slug"]: r for c in chunks for r in c}
    return [by_slug[s] for s in slugs if s in by_slug]


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="G5 source-quality reporter")
    ap.add_argument("--repo-root", default=str(Path(__file__).resolve()
                    .parents[1]),
                    help="repo root (contains dist/data/shards)")
    ap.add_argument("--zero-sample", type=int, default=30,
                    help="random zero-src records to sample")
    ap.add_argument("--single-sample", type=int, default=30,
                    help="random single-src records to sample")
    ap.add_argument("--seed", type=int, default=20261222)
    ap.add_argument("--pilot", action="store_true", default=True,
                    help="always include the 20 pilot slugs")
    ap.add_argument("--json", action="store_true", help="machine output")
    args = ap.parse_args(argv)

    import random
    repo_root = Path(args.repo_root)
    idx = json.loads((repo_root / "dist/data/shards/index.json").read_text())
    chunks = [json.loads((repo_root / "dist/data/shards" /
                           f"wrecks-{i}.json").read_text())
               for i in range(idx["chunks"])]
    all_recs = [r for c in chunks for r in c]

    rng = random.Random(args.seed)
    zero = [r for r in all_recs if not (r.get("src") or [])]
    single = [r for r in all_recs if len(r.get("src") or []) == 1]
    zs = rng.sample(zero, min(args.zero_sample, len(zero)))
    ss = rng.sample(single, min(args.single_sample, len(single)))

    pilot = _load_records(repo_root, PILOT_SLUGS)
    sample = pilot + zs + ss

    rep = bucket_report(sample)
    rep["sampling"] = {
        "seed": args.seed,
        "pilot": PILOT_SLUGS,
        "zero_sample": [r["slug"] for r in zs],
        "single_sample": [r["slug"] for r in ss],
        "population": {"total_records": len(all_recs),
                       "zero_source": len(zero),
                       "single_source": len(single)},
    }
    if args.json:
        print(json.dumps(rep, indent=2, sort_keys=False))
    else:
        print(json.dumps(rep, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
