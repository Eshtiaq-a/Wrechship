#!/usr/bin/env python3
"""Integrity checks for SEO aliases, collections, redirects, and related ranking."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_wreck_pages as gen  # noqa: E402


def fail(msg: str) -> None:
    raise AssertionError(msg)


def test_ascii_slugify() -> None:
    assert gen.slugify("MV Doña Paz") == "dona-paz"
    assert gen.normalize_name("MV Doña Paz") == gen.normalize_name("Dona Paz")


def test_alias_indexes() -> None:
    cfg = gen.load_alias_config()
    by_name, redirects = gen.build_alias_indexes(cfg)
    assert "dona paz" in by_name
    assert redirects.get("doña-paz") == "dona-paz"
    assert redirects.get("kursk") == "k-141-kursk"
    assert redirects.get("steuben") == "general-von-steuben"


def test_seo_eligibility_blocks_unnamed() -> None:
    bad = {
        "name": "Unnamed vessel 2026-01-01",
        "desc": "x" * 80,
        "src": ["https://example.com"],
        "deaths": 10,
    }
    assert not gen.is_seo_eligible(bad)
    good = {
        "name": "RMS Titanic",
        "desc": "Struck an iceberg and sank on her maiden voyage with heavy loss of life.",
        "src": ["https://en.wikipedia.org/wiki/Titanic"],
        "deaths": 1500,
        "cls": "ferry",
    }
    assert gen.is_seo_eligible(good)


def test_related_excludes_self_and_caps() -> None:
    pool = [
        ("titanic", {"name": "RMS Titanic", "cls": "ferry", "date": "1912-04-15", "sea": "North Atlantic", "deaths": 1500, "desc": "x" * 50, "src": ["https://en.wikipedia.org/wiki/Titanic"]}),
        ("lusitania", {"name": "RMS Lusitania", "cls": "ferry", "date": "1915-05-07", "sea": "North Atlantic", "deaths": 1198, "desc": "x" * 50, "src": ["https://en.wikipedia.org/wiki/RMS_Lusitania"]}),
        ("empress", {"name": "RMS Empress of Ireland", "cls": "ferry", "date": "1914-05-29", "sea": "St. Lawrence River", "deaths": 1012, "desc": "x" * 50, "src": ["https://en.wikipedia.org/wiki/RMS_Empress_of_Ireland"]}),
        ("arizona", {"name": "USS Arizona", "cls": "military", "date": "1941-12-07", "sea": "Pearl Harbor", "deaths": 1177, "desc": "x" * 50, "src": ["https://en.wikipedia.org/wiki/USS_Arizona"]}),
    ]
    related = gen.related_incidents(pool[0][1], "titanic", pool, limit=5)
    slugs = [s for s, _, _ in related]
    assert "titanic" not in slugs
    assert len(related) <= 5
    assert any(s == "lusitania" for s in slugs)


def test_redirect_stubs_and_canonical_pages() -> None:
    dona = (ROOT / "wreck" / "dona-paz" / "index.html").read_text(encoding="utf-8")
    alias = (ROOT / "wreck" / "doña-paz" / "index.html").read_text(encoding="utf-8")
    assert 'rel="canonical" href="https://www.wreckship.me/wreck/dona-paz/"' in dona
    assert "noindex" in alias
    assert "BreadcrumbList" in dona
    assert "Related incidents" in dona
    assert "/assets/social/wrecks/dona-paz.png" in dona


def test_collections_allowlist_published() -> None:
    cfg = json.loads((ROOT / "data" / "seo_collections.json").read_text(encoding="utf-8"))
    published = 0
    for spec in cfg["collections"]:
        path = ROOT / "explore" / spec["slug"] / "index.html"
        if path.exists():
            html = path.read_text(encoding="utf-8")
            assert "BreadcrumbList" in html
            assert f"/explore/{spec['slug']}/" in html
            published += 1
    assert published >= 7


def test_netlify_alias_block() -> None:
    toml = (ROOT / "netlify.toml").read_text(encoding="utf-8")
    assert "BEGIN SEO_ALIAS_REDIRECTS" in toml
    assert 'to = "/wreck/dona-paz/"' in toml
    assert 'to = "/404.html"' in toml


def test_consent_gate_in_analytics() -> None:
    js = (ROOT / "analytics.js").read_text(encoding="utf-8")
    assert "analyticsAllowed" in js
    assert "function track" in js
    assert "anonymize_ip" in js


def test_sitemap_excludes_alias_stubs() -> None:
    sm = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    assert "https://www.wreckship.me/wreck/dona-paz/" in sm
    assert "https://www.wreckship.me/wreck/doña-paz/" not in sm
    assert "https://www.wreckship.me/explore/" in sm
    assert "https://www.wreckship.me/explore/world-war-ii/" in sm


def main() -> int:
    tests = [
        test_ascii_slugify,
        test_alias_indexes,
        test_seo_eligibility_blocks_unnamed,
        test_related_excludes_self_and_caps,
        test_redirect_stubs_and_canonical_pages,
        test_collections_allowlist_published,
        test_netlify_alias_block,
        test_consent_gate_in_analytics,
        test_sitemap_excludes_alias_stubs,
    ]
    passed = 0
    for fn in tests:
        fn()
        print("PASS", fn.__name__)
        passed += 1
    print(f"\n{passed}/{len(tests)} integrity tests passed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print("FAIL", exc)
        raise SystemExit(1)
