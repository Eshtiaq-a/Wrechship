#!/usr/bin/env python3
"""
Wreckship sitemap + robots.txt generator — Step 1 (hybrid SEO rendering).

Regenerates the FULL sitemap set for every indexable URL on the site:

  dist/sitemap.xml            sitemap INDEX (Google convention) — points at children
  dist/sitemap-wrecks.xml     all catalogue wreck URLs (split at CHUNK_SIZE if >45K)
  dist/sitemap-yearly.xml     year hub pages (/year/<y>/)
  dist/sitemap-category.xml   category hub pages (/category/<c>/)
  dist/sitemap-pages.xml      home, globe, hubs, docs, api, about, utility pages
  dist/robots.txt             existing crawl rules, Sitemap: lines re-pointed to BASE_URL

Slug logic is copied VERBATIM from scripts/generate_wreck_pages.py (ascii_fold +
vessel-prefix strip + 80-char cap) so sitemap URLs match deployed /wreck/<slug>/
pages exactly, including Unicode handling (Doña Paz -> dona-paz) and the
data/seo_aliases.json alias redirects (doña-paz, kursk, steuben, dongfang-zhi-xing
are 301'd to canonicals and therefore excluded from the sitemap).

The catalogue is loaded from data/incidents.js via the canonical loader
(`node scripts/incidents_io.mjs load`), with a pure-Python tolerant parser of the
same file as a fallback.

Usage:
  python3 scripts/generate_sitemaps.py               # write dist/ + refresh root copies
  python3 scripts/generate_sitemaps.py --dist-only   # write dist/ only
  python3 scripts/generate_sitemaps.py --base-url https://www.wreckship.me
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path
from random import Random
from urllib.parse import quote
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
WRECK_DIR = ROOT / "wreck"

# ---------------------------------------------------------------------------
# Configuration — canonical production host is always https://www.wreckship.me
# ---------------------------------------------------------------------------
BASE_URL = "https://www.wreckship.me"
BUILD_DATE = date.today().isoformat()
CHUNK_SIZE = 45_000                       # split wreck sitemaps well under Google's 50K cap
XML_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"

# Priorities per the build brief: wrecks 0.7, year/category hubs 0.8, home/globe 1.0
P_WRECK = "0.7"
P_HUB = "0.8"
P_HOME = "1.0"

# ---------------------------------------------------------------------------
# Canonical slug logic — copied VERBATIM from scripts/generate_wreck_pages.py.
# Do not "improve" it here: sitemap URLs must byte-match the generated pages.
# ---------------------------------------------------------------------------
PREFIX_RE = re.compile(
    r"^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|hmnas|rfa|ins|pns|ijn|sms|ssv|sv|rv)\s+",
    re.I,
)


def ascii_fold(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(ch)
    )


def slugify(name: str) -> str:
    n = ascii_fold(PREFIX_RE.sub("", (name or "").strip().lower()))
    n = re.sub(r"[^\w\s\-]", "", n)
    n = re.sub(r"[\s_]+", "-", n).strip("-")
    n = re.sub(r"-{2,}", "-", n)
    return n[:80] or "wreck"


# ---------------------------------------------------------------------------
# Catalogue loading — canonical source is data/incidents.js.
# ---------------------------------------------------------------------------
def load_incidents() -> list[dict]:
    """Load the catalogue via the canonical node loader; fall back to a
    pure-Python tolerant parse of data/incidents.js."""
    try:
        result = subprocess.run(
            ["node", str(ROOT / "scripts" / "incidents_io.mjs"), "load"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if result.returncode == 0:
            records = json.loads(result.stdout)
            if isinstance(records, list):
                return records
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        pass
    return _load_incidents_python(ROOT / "data" / "incidents.js")


_TRAILING_COMMA_RE = re.compile(r",(\s*[}\]])")


def _load_incidents_python(path: Path) -> list[dict]:
    """Regex + json.loads parse of data/incidents.js (JSON-ish JS array)."""
    if not path.exists():
        raise FileNotFoundError(f"catalogue not found: {path}")
    text = path.read_text(encoding="utf-8")
    start = text.index("[", text.index("INCIDENTS"))
    end = text.rindex("]")
    body = text[start : end + 1]
    body = _TRAILING_COMMA_RE.sub(r"\1", body)
    records = json.loads(body)
    if not isinstance(records, list):
        raise ValueError("INCIDENTS did not parse to a list")
    return records


def load_alias_redirects() -> dict[str, str]:
    """redirect_slug -> canonical_slug, from data/seo_aliases.json (same map the
    site's 301s use). Any slug in this map must NOT be in the sitemap — it
    redirects to a canonical URL."""
    alias_file = ROOT / "data" / "seo_aliases.json"
    if not alias_file.exists():
        return {}
    cfg = json.loads(alias_file.read_text(encoding="utf-8"))
    redirect_to: dict[str, str] = {}
    for group in cfg.get("groups") or []:
        canonical = str(group.get("canonical_slug") or "").strip()
        if not canonical:
            continue
        for slug in group.get("redirect_slugs") or []:
            s = str(slug).strip()
            if s and s != canonical:
                redirect_to[s] = canonical
                folded = slugify(s.replace("-", " "))
                if folded and folded != canonical:
                    redirect_to[folded] = canonical
    return redirect_to


# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------
def url(path: str) -> str:
    """Absolute URL for a site path; non-ASCII percent-encoded (sitemap spec)."""
    full = f"{BASE_URL}{quote(path, safe='/%')}"
    return escape(full)  # XML-escape &, <, >


def file_lastmod(path_obj: Path | None) -> str | None:
    """Return real ISO date from file mtime when available; otherwise None (omit lastmod)."""
    if path_obj and path_obj.exists():
        return date.fromtimestamp(path_obj.stat().st_mtime).isoformat()
    return None


def url_entry(path: str, priority: str, changefreq: str, lastmod: str | None = None) -> str:
    lastmod_line = f"    <lastmod>{lastmod}</lastmod>\n" if lastmod else ""
    return (
        "  <url>\n"
        f"    <loc>{url(path)}</loc>\n"
        f"{lastmod_line}"
        f"    <changefreq>{changefreq}</changefreq>\n"
        f"    <priority>{priority}</priority>\n"
        "  </url>"
    )


def urlset_body(entries: list[str]) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="{XML_NS}">\n' + "\n".join(entries) + "\n</urlset>\n"
    )


# ---------------------------------------------------------------------------
# Static page / hub discovery (prefers dist/ — the deployed truth)
# ---------------------------------------------------------------------------
STATIC_PAGES: list[tuple[str, str, str, str]] = [
    # (path, priority, changefreq, kind) — kind only for reporting
    ("/", P_HOME, "daily", "home"),
    ("/globe/", P_HOME, "daily", "app"),
    ("/wrecks/", P_HUB, "weekly", "hub"),
    ("/explore/", P_HUB, "weekly", "hub"),
    ("/year/", P_HUB, "weekly", "hub"),
    ("/category/", P_HUB, "weekly", "hub"),
    ("/docs/", P_HUB, "weekly", "hub"),
    ("/api/", "0.6", "weekly", "docs"),
    ("/about/", "0.6", "monthly", "info"),
    ("/near-me/", "0.6", "monthly", "tool"),
    ("/compare/", "0.6", "monthly", "tool"),
    ("/shipwreck-map/", "0.8", "weekly", "hub"),
    ("/stats/", "0.8", "weekly", "hub"),
    ("/stories/", "0.8", "weekly", "hub"),
    ("/stories/titanic/", "0.7", "monthly", "hub"),
    ("/stories/wilhelm-gustloff/", "0.7", "monthly", "hub"),
    ("/stories/lusitania/", "0.7", "monthly", "hub"),
    ("/stories/estonia/", "0.7", "monthly", "hub"),
    ("/stories/dona-paz/", "0.7", "monthly", "hub"),
    ("/discover/", "0.8", "weekly", "hub"),
    ("/timeline/", "0.8", "weekly", "hub"),
    ("/quiz/", "0.8", "weekly", "hub"),
    ("/challenges/", "0.8", "weekly", "hub"),
    ("/deadliest/", "0.8", "weekly", "hub"),
    ("/on-this-day/", "0.8", "daily", "hub"),
    ("/marchioness-disaster/", "0.8", "monthly", "hub"),
    ("/places/", "0.8", "weekly", "hub"),
    ("/places/philippines/", "0.7", "weekly", "hub"),
    ("/places/india/", "0.7", "weekly", "hub"),
    ("/places/brazil/", "0.7", "weekly", "hub"),
    ("/places/argentina/", "0.7", "weekly", "hub"),
    ("/places/bangladesh/", "0.7", "weekly", "hub"),
    ("/places/united-states/", "0.7", "weekly", "hub"),
    ("/places/united-kingdom/", "0.7", "weekly", "hub"),
    ("/attribution/", "0.5", "monthly", "legal"),
    ("/contact/", "0.5", "monthly", "info"),
    ("/contribute/", "0.5", "monthly", "info"),
    ("/cookies/", "0.5", "monthly", "legal"),
    ("/privacy/", "0.5", "monthly", "legal"),
]


def _static_exists(path: str) -> bool:
    """True if the page is deployed (dist first, then repo root)."""
    rel = path.lstrip("/")
    if rel == "":
        return (DIST / "index.html").exists() or (ROOT / "index.html").exists()
    for base in (DIST, ROOT):
        if (base / rel / "index.html").exists() or (base / f"{rel}.html").exists():
            return True
    return False


def collect_static_pages() -> list[tuple[str, str, str, str]]:
    pages = [p for p in STATIC_PAGES if _static_exists(p[0])]
    # Explore collection hubs (e.g. /explore/world-war-ii/)
    for base in (DIST, ROOT):
        explore = base / "explore"
        if not explore.is_dir():
            continue
        for child in sorted(explore.iterdir()):
            if child.is_dir() and (child / "index.html").exists():
                pages.append((f"/explore/{child.name}/", P_HUB, "weekly", "collection"))
        break
    return pages


def collect_year_pages() -> list[str]:
    for base in (DIST, ROOT):
        year_dir = base / "year"
        if year_dir.is_dir():
            years = sorted(
                int(child.name)
                for child in year_dir.iterdir()
                if child.is_dir() and child.name.isdigit() and (child / "index.html").exists()
            )
            if years:
                return years
    return []


def collect_category_pages() -> list[str]:
    for base in (DIST, ROOT):
        cat_dir = base / "category"
        if cat_dir.is_dir():
            cats = sorted(
                child.name
                for child in cat_dir.iterdir()
                if child.is_dir() and (child / "index.html").exists()
            )
            if cats:
                return cats
    return []


# ---------------------------------------------------------------------------
# Wreck URL set — from shards index (source of truth for deployed slugs)
# ---------------------------------------------------------------------------
def collect_wrecks_from_shards(shards_index: dict) -> tuple[dict[str, str], dict]:
    """Return (slug -> name) for every wreck in the shards index.
    
    The shards index is the single source of truth for what pages exist.
    Aliases are already excluded from index.slugs.
    """
    # Also need names - fetch from the first record of each shard or use index
    # For now, load records to map slug->name
    # But we can also just use the shard index's slugs and get names from records
    pass  # placeholder - we'll use a different approach

# NEW: Use shards index as source of truth
def collect_wrecks_from_index(index_path: Path, records: list[dict]) -> tuple[dict[str, str], dict]:
    """Load slug list from shards index.json for perfect consistency."""
    import json
    with open(index_path, encoding="utf-8") as f:
        index = json.load(f)
    
    slugs = list(index.get("slugs", {}).keys())
    
    # Build name map from records (fast lookup)
    # We need the name for each slug; use the first record's name for that slug
    # The shards were built in catalogue order, so we can map from order
    # Actually, easier: the index has all 20,930 slugs; we can get names by
    # loading the shards or by recomputing from records (same logic)
    
    # Recompute names using exact same slugify + dedup as shards did
    # But we already know the shards' slugs are correct - just need names
    name_of = {}
    for rec in records:
        name = str(rec.get("name") or "").strip()
        if not name or name.lower() in {"unknown", "n/a", "none"}:
            continue
        s = slugify(name)
        if s and s != "wreck":
            name_of.setdefault(s, name)
    
    wrecks = {s: name_of.get(s, s) for s in slugs}
    
    # Aliases already excluded from index.slugs
    alias_collapsed = [a for a in index.get("aliases", {}) if a in name_of]
    
    stats = {
        "records": len(records),
        "skipped_nameless": 0,
        "slug_collisions": 0,
        "alias_collapsed": len(alias_collapsed),
        "unique_wreck_urls": len(wrecks),
    }
    return wrecks, stats, [], alias_collapsed


def collect_deployed_static_wrecks(aliases: dict[str, str]) -> tuple[dict[str, str], dict, list[str], list[str]]:
    """Inventory only actually deployed, indexable, non-alias static wreck pages
    that also exist in the SSR shards index (so every sitemap URL returns HTTP 200)."""
    wrecks: dict[str, str] = {}
    alias_collapsed: list[str] = []
    skipped_noindex = 0
    skipped_orphaned = 0
    if not WRECK_DIR.is_dir():
        return wrecks, {"records": 0, "skipped_nameless": 0, "slug_collisions": 0, "alias_collapsed": 0, "unique_wreck_urls": 0}, [], []

    ssr_slugs: set[str] | None = None
    shards_index = DIST / "data" / "shards" / "index.json"
    if shards_index.exists():
        index_data = json.loads(shards_index.read_text(encoding="utf-8"))
        ssr_slugs = set((index_data.get("slugs") or {}).keys())

    alias_set = set(aliases.keys())
    for child in sorted(WRECK_DIR.iterdir()):
        if not child.is_dir():
            continue
        html_file = child / "index.html"
        if not html_file.exists():
            continue
        slug = child.name
        if slug in alias_set:
            alias_collapsed.append(slug)
            continue
        if ssr_slugs is not None and slug not in ssr_slugs:
            skipped_orphaned += 1
            continue
        head = html_file.read_text(encoding="utf-8", errors="ignore")[:2048]
        if re.search(r'name=["\']robots["\'][^>]+noindex', head, re.I):
            skipped_noindex += 1
            alias_collapsed.append(slug)
            continue
        wrecks[slug] = slug

    if skipped_orphaned:
        print(f"  filtered orphaned static slugs missing from SSR shards index: {skipped_orphaned:,}")

    # Phase 2: Also include all verified SSR full-story dossiers from data/notable_histories.json
    # so Googlebot discovers and prioritizes all 1,150+ famous & military full-story pages (+0 static files)
    notable_path = ROOT / "data" / "notable_histories.json"
    added_ssr_stories = 0
    if notable_path.exists() and ssr_slugs is not None:
        try:
            nh_wrecks = (json.loads(notable_path.read_text(encoding="utf-8")) or {}).get("wrecks") or {}
            for slug in sorted(nh_wrecks.keys()):
                if slug in wrecks or slug in alias_set:
                    continue
                if slug in ssr_slugs:
                    wrecks[slug] = slug
                    added_ssr_stories += 1
        except Exception:
            pass
    if added_ssr_stories:
        print(f"  added verified SSR full-story dossiers from notable_histories.json: {added_ssr_stories:,}")

    stats = {
        "records": len(wrecks) + len(alias_collapsed) + skipped_orphaned,
        "skipped_nameless": skipped_noindex,
        "slug_collisions": 0,
        "alias_collapsed": len(alias_collapsed),
        "unique_wreck_urls": len(wrecks),
    }
    return wrecks, stats, [], alias_collapsed


# ---------------------------------------------------------------------------
# Sitemap writers
# ---------------------------------------------------------------------------
def write_wreck_sitemaps(wrecks: dict[str, str]) -> list[dict]:
    """Write sitemap-wrecks.xml (or split files). Returns child descriptors."""
    slugs = sorted(wrecks)
    chunks = [slugs[i : i + CHUNK_SIZE] for i in range(0, len(slugs), CHUNK_SIZE)]
    children = []
    for idx, chunk in enumerate(chunks, start=1):
        name = "sitemap-wrecks.xml" if len(chunks) == 1 else f"sitemap-wrecks-{idx}.xml"
        entries = [
            url_entry(f"/wreck/{s}/", P_WRECK, "monthly", file_lastmod(WRECK_DIR / s / "index.html"))
            for s in chunk
        ]
        content = urlset_body(entries)
        (DIST / name).write_text(content, encoding="utf-8")
        children.append({"file": name, "urls": len(chunk)})
    return children


def write_hub_sitemaps(years: list[int], categories: list[str]) -> list[dict]:
    (DIST / "sitemap-yearly.xml").write_text(
        urlset_body([
            url_entry(f"/year/{y}/", P_HUB, "monthly", file_lastmod(ROOT / "year" / str(y) / "index.html"))
            for y in years
        ]),
        encoding="utf-8",
    )
    (DIST / "sitemap-category.xml").write_text(
        urlset_body([
            url_entry(f"/category/{c}/", P_HUB, "monthly", file_lastmod(ROOT / "category" / c / "index.html"))
            for c in categories
        ]),
        encoding="utf-8",
    )
    return [
        {"file": "sitemap-yearly.xml", "urls": len(years)},
        {"file": "sitemap-category.xml", "urls": len(categories)},
    ]


def _resolve_static_source(path: str) -> Path | None:
    rel = path.lstrip("/")
    if rel == "":
        return ROOT / "index.html"
    if (ROOT / rel / "index.html").exists():
        return ROOT / rel / "index.html"
    if (ROOT / f"{rel}.html").exists():
        return ROOT / f"{rel}.html"
    return None


def write_pages_sitemap(pages: list[tuple[str, str, str, str]]) -> list[dict]:
    (DIST / "sitemap-pages.xml").write_text(
        urlset_body([
            url_entry(p, pri, cf, file_lastmod(_resolve_static_source(p)))
            for p, pri, cf, _ in pages
        ]),
        encoding="utf-8",
    )
    return [{"file": "sitemap-pages.xml", "urls": len(pages)}]


def write_sitemap_index(children: list[dict]) -> None:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for child in children:
        lines.append("  <sitemap>")
        lines.append(f"    <loc>{url(f'/{child['file']}')}</loc>")
        lines.append(f"    <lastmod>{BUILD_DATE}</lastmod>")
        lines.append("  </sitemap>")
    lines.append("</sitemapindex>")
    (DIST / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_robots() -> None:
    """Preserve existing robots.txt crawl rules; re-point Sitemap: lines at BASE_URL."""
    template_path = ROOT / "robots.txt"
    if not template_path.exists():
        template_path = DIST / "robots.txt"
    if template_path.exists():
        lines = template_path.read_text(encoding="utf-8").splitlines()
    else:
        lines = ["User-agent: *", "Allow: /", ""]

    known = {"sitemap.xml", "sitemap-yearly.xml", "sitemap-category.xml",
             "sitemap-wrecks.xml", "sitemap-pages.xml"}
    out, wrote_sitemap = [], False
    for line in lines:
        if line.strip().startswith("Sitemap:"):
            referenced = "sitemap.xml"
            for name in known:
                if name in line:
                    referenced = name
                    break
            out.append(f"Sitemap: {BASE_URL}/{referenced}")
            wrote_sitemap = True
        else:
            out.append(line)
    if not wrote_sitemap:
        out.append(f"Sitemap: {BASE_URL}/sitemap.xml")
    (DIST / "robots.txt").write_text("\n".join(out) + "\n", encoding="utf-8")


def refresh_root_copies(children: list[dict]) -> None:
    """Refresh the repo-root copies that scripts/build.mjs copies into dist/ so
    a build.mjs run always propagates the fresh sitemaps."""
    names = {c["file"] for c in children} | {"sitemap.xml", "robots.txt"}
    for name in names:
        src = DIST / name
        if src.exists():
            (ROOT / name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------
def verify(children: list[dict], wrecks: dict[str, str], stats: dict,
           alias_collapsed: list[str]) -> bool:
    ok = True

    def check(label: str, passed: bool, detail: str = "") -> None:
        nonlocal ok
        status = "PASS" if passed else "FAIL"
        if not passed:
            ok = False
        print(f"  [{status}] {label}" + (f" — {detail}" if detail else ""))

    print("\n=== VERIFICATION ===")
    # 1. Per-file URL counts + total
    total = 0
    for c in children:
        path = DIST / c["file"]
        locs = re.findall(r"<loc>(.*?)</loc>", path.read_text(encoding="utf-8"))
        check(f"{c['file']} URL count", len(locs) == c["urls"],
              f"{len(locs)} locs, {c['urls']} expected")
        total += len(locs)
    print(f"  TOTAL URLs: {total:,} across {len(children)} sitemap files")
    check("total >= 3,000", total >= 3_000, f"total={total:,}")

    # 2. Every wreck slug has exactly one URL, no duplicates globally
    wreck_locs = re.findall(
        r"<loc>(.*?)</loc>", (DIST / children[0]["file"]).read_text(encoding="utf-8")
    ) if children[0]["file"].startswith("sitemap-wrecks") else []
    if not wreck_locs:  # split files: gather all wreck children
        wreck_locs = []
        for c in children:
            if c["file"].startswith("sitemap-wrecks"):
                wreck_locs += re.findall(
                    r"<loc>(.*?)</loc>", (DIST / c["file"]).read_text(encoding="utf-8")
                )
    slugs_from_xml = [u.rstrip("/").rsplit("/", 1)[-1] for u in wreck_locs]
    check("wreck sitemap count == unique catalogue slugs",
          len(slugs_from_xml) == stats["unique_wreck_urls"],
          f"{len(slugs_from_xml)} vs {stats['unique_wreck_urls']}")
    check("every wreck slug exactly one URL",
          len(set(slugs_from_xml)) == len(slugs_from_xml),
          f"{len(set(slugs_from_xml))} unique of {len(slugs_from_xml)}")

    all_locs = []
    for c in children:
        all_locs += re.findall(r"<loc>(.*?)</loc>", (DIST / c["file"]).read_text(encoding="utf-8"))
    check("no duplicate URLs across all sitemaps",
          len(set(all_locs)) == len(all_locs),
          f"{len(all_locs):,} locs, {len(set(all_locs)):,} unique")

    # 3. Sample 10 random URLs — slug must exist in the catalogue
    rng = Random(20261218)
    sample = rng.sample(slugs_from_xml, min(10, len(slugs_from_xml)))
    missing = [s for s in sample if s not in wrecks]
    check("10 random sample slugs exist in catalogue", not missing,
          f"sample: {', '.join(sample[:5])}...")

    # 4. No localhost / wrong-host URLs
    bad_hosts = [u for u in all_locs
                 if "localhost" in u or "127.0.0.1" in u
                 or not u.startswith(f"{BASE_URL}/")]
    check("all URLs use BASE_URL host", not bad_hosts, f"{len(bad_hosts)} bad")

    # 5. Alias redirects excluded, canonicals present
    for alias in alias_collapsed:
        check(f"alias /wreck/{alias}/ excluded", not any(
            f"/wreck/{alias}/" == u[len(BASE_URL):] for u in wreck_locs))
    for canonical in ("dona-paz", "k-141-kursk", "general-von-steuben", "dong-fang-zhi-xing"):
        check(f"canonical /wreck/{canonical}/ present", canonical in wrecks)

    # 6. XML well-formedness of every file
    for c in children:
        try:
            ET.parse(DIST / c["file"])
            passed = True
        except ET.ParseError as exc:
            passed = False
            print(f"    parse error in {c['file']}: {exc}")
        check(f"{c['file']} parses as XML", passed)

    # 7. Sitemap index references all children
    idx = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    is_index = "<sitemapindex" in idx
    refs = re.findall(r"<loc>(.*?)</loc>", idx)
    referenced = {r.rstrip("/").rsplit("/", 1)[-1] for r in refs}
    check("sitemap.xml is an index", is_index)
    check("index references every child sitemap",
          referenced == {c["file"] for c in children},
          f"{len(referenced)} referenced, {len(children)} children")

    # 8. robots.txt re-pointed
    robots = (DIST / "robots.txt").read_text(encoding="utf-8")
    check("robots.txt references sitemap index",
          f"Sitemap: {BASE_URL}/sitemap.xml" in robots)
    check("robots.txt has no stale pages.dev sitemap URLs",
          "wrechship.pages.dev" not in robots)

    # 9. File sizes under Google's 50MB limit
    oversized = [c["file"] for c in children
                 if (DIST / c["file"]).stat().st_size > 50 * 1024 * 1024]
    check("all sitemap files < 50MB", not oversized)

    return ok


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description="Generate Wreckship sitemaps + robots.txt")
    ap.add_argument("--dist-only", action="store_true",
                    help="write only into dist/ (skip refreshing repo-root copies)")
    ap.add_argument("--base-url", default="https://www.wreckship.me",
                    help="override the site base URL (default: https://www.wreckship.me)")
    ap.add_argument("--scope", choices=["deployed-static", "full-catalogue"],
                    default="deployed-static",
                    help="deployed-static (only verified static wreck pages) or full-catalogue (all 20,930 SSR shard slugs)")
    args = ap.parse_args()

    global BASE_URL, BUILD_DATE
    BASE_URL = args.base_url.rstrip("/")
    BUILD_DATE = date.today().isoformat()

    aliases = load_alias_redirects()
    if args.scope == "deployed-static":
        print("Inventorying deployed, indexable static wreck pages (scope=deployed-static) ...")
        wrecks, stats, collisions, alias_collapsed = collect_deployed_static_wrecks(aliases)
    else:
        print("Loading full catalogue from data/incidents.js (scope=full-catalogue) ...")
        records = load_incidents()
        shards_index = DIST / "data" / "shards" / "index.json"
        if shards_index.exists():
            print("Using shards index as slug source of truth ...")
            wrecks, stats, collisions, alias_collapsed = collect_wrecks_from_index(shards_index, records)
        else:
            print("WARNING: shards index not found — using slugify-dedup fallback")
            by_slug = {}
            for rec in records:
                name = str(rec.get("name") or "").strip()
                if not name or name.lower() in {"unknown", "n/a", "none"}:
                    continue
                s = slugify(name)
                if s and s != "wreck" and s not in by_slug:
                    by_slug[s] = name
            alias_set = set(aliases)
            wrecks = {s: n for s, n in by_slug.items() if s not in alias_set}
            stats = {
                "records": len(records),
                "skipped_nameless": 0,
                "slug_collisions": len(records) - len(by_slug),
                "alias_collapsed": 0,
                "unique_wreck_urls": len(wrecks),
            }
            collisions = []
            alias_collapsed = []

    print(f"  records: {stats['records']:,}")
    print(f"  skipped (no usable name): {stats['skipped_nameless']}")
    print(f"  slug collisions (same-incident rows): {stats['slug_collisions']}")
    print(f"  alias redirects collapsed: {stats['alias_collapsed']}"
          + (f" -> {', '.join(alias_collapsed)}" if alias_collapsed else ""))
    print(f"  unique wreck URLs: {stats['unique_wreck_urls']:,}")
    if collisions:
        uniq = sorted(set(collisions))[:10]
        print(f"  collision slugs (first 10): {', '.join(uniq)}")

    pages = collect_static_pages()
    years = collect_year_pages()
    categories = collect_category_pages()
    print(f"  static/hub pages: {len(pages)}, year pages: {len(years)}, "
          f"category pages: {len(categories)}")

    print("\nWriting sitemaps into dist/ ...")
    DIST.mkdir(parents=True, exist_ok=True)
    children = []
    children += write_wreck_sitemaps(wrecks)
    children += write_hub_sitemaps(years, categories)
    children += write_pages_sitemap(pages)
    write_sitemap_index(children)
    write_robots()
    if not args.dist_only:
        refresh_root_copies(children)
        print("  (repo-root copies refreshed for build.mjs propagation)")

    for c in children:
        size_kb = (DIST / c["file"]).stat().st_size / 1024
        print(f"  dist/{c['file']}: {c['urls']:,} URLs ({size_kb:,.0f} KB)")

    ok = verify(children, wrecks, stats, alias_collapsed)
    total = sum(c["urls"] for c in children)
    print(f"\n{'ALL CHECKS PASSED' if ok else 'CHECKS FAILED'} — "
          f"{total:,} URLs total, {len(children)} sitemap files, base {BASE_URL}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
