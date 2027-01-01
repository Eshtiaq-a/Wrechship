#!/usr/bin/env python3
"""G5 acceptance tests — source_quality (Phase 2G).

Stdlib only (unittest; no pytest dependency in this repo). Runs from
anywhere: repo root is resolved relative to this file's parent
(tests/ -> repo root), so no CWD assumption.

Run: python3 -m unittest tests.test_source_quality -v
   or python3 tests/test_source_quality.py
"""

import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import source_quality as sq  # noqa: E402

# ---------------------------------------------------------------- fixtures

WIKIDATA_CANMORE = "http://www.wikidata.org/entity/Q103924153"
WIKIDATA_LEXINGTON = "https://www.wikidata.org/wiki/Q103778439"
WIKI_ARTICLE = "https://en.wikipedia.org/wiki/HMS_Royal_Oak_(08)"
WIKI_LIST_AFRICA = "https://en.wikipedia.org/wiki/List_of_shipwrecks_of_Africa"
WIKI_LIST_2026 = "https://en.wikipedia.org/wiki/List_of_shipwrecks_in_2026"
MUSEUM = "https://www.nationalmaritime.museum/ship/hms-royal-oak"
GOV = "https://www.navy.mil/ship/hms-royal-oak"
CANMORE = "https://canmore.org.uk/results.cfm?search=289544"
REGISTRY = "https://www.marinetraffic.com/en/ids/mmsi-4770000"
NEWS = "https://www.bbc.co.uk/news/uk-12345"
UNKNOWNDOM = "https://some-random-domain.example/case/42"

PILOT = [
    "royal-oak", "empress-of-ireland",
    "unnamed-shipwreck-canmore-289544", "unnamed-shipwreck-canmore-289542",
    "unnamed-shipwreck-canmore-289540", "unnamed-shipwreck-canmore-289539",
    "unnamed-shipwreck-canmore-289528",
    "globe-star-ship", "katina-p", "sunny-south-clipper", "gulland-t239",
    "cyclops", "laconia", "caribou", "juneau", "khukri", "dorsetshire",
    "lexington", "titanic", "wilhelm-gustloff",
]


def _pilot_records():
    idx = json.loads((REPO / "dist/data/shards/index.json").read_text())
    by = {}
    for i in range(idx["chunks"]):
        for r in json.loads((REPO / "dist/data/shards" /
                             f"wrecks-{i}.json").read_text()):
            by[r["slug"]] = r
    missing = [s for s in PILOT if s not in by]
    assert not missing, f"pilot slugs missing from shards: {missing}"
    return [by[s] for s in PILOT]


class TestClassifySource(unittest.TestCase):
    def test_wikidata(self):
        self.assertEqual(sq.classify_source(WIKIDATA_CANMORE)["class"],
                         "wikidata")
        self.assertEqual(sq.classify_source(WIKIDATA_LEXINGTON)["class"],
                         "wikidata")
        self.assertIn("Q", sq.classify_source(WIKIDATA_LEXINGTON)["reason"])

    def test_wikipedia_article_is_secondary(self):
        self.assertEqual(sq.classify_source(WIKI_ARTICLE)["class"],
                         "secondary")

    def test_list_page_is_aggregator(self):
        self.assertEqual(sq.classify_source(WIKI_LIST_AFRICA)["class"],
                         "aggregator")
        self.assertEqual(sq.classify_source(WIKI_LIST_2026)["class"],
                         "aggregator")

    def test_museum_and_gov_are_primary(self):
        for u in (MUSEUM, GOV, CANMORE):
            self.assertEqual(sq.classify_source(u)["class"], "primary", u)

    def test_registry_is_aggregator_and_news_is_secondary(self):
        self.assertEqual(sq.classify_source(REGISTRY)["class"], "aggregator")
        self.assertEqual(sq.classify_source(NEWS)["class"], "secondary")

    def test_unknown(self):
        r = sq.classify_source(UNKNOWNDOM)
        self.assertEqual(r["class"], "unknown")
        self.assertIn("no", r["reason"].lower())  # reason names the fallback
        self.assertEqual(sq.classify_source("")["class"], "unknown")


class TestAssessSupport(unittest.TestCase):
    @staticmethod
    def _rec(name="Globe Star", **kw):
        base = {"slug": "globe-star-ship", "name": name, "src": []}
        base.update(kw)
        return base

    def test_supported_identity_token_in_url(self):
        rec = self._rec(name="HMS Royal Oak")
        self.assertEqual(sq.assess_support(
            rec, "name", "HMS Royal Oak",
            "https://en.wikipedia.org/wiki/HMS_Royal_Oak_(08)"), "supported")

    def test_supported_year_token_in_url(self):
        rec = self._rec()
        self.assertEqual(sq.assess_support(rec, "date", "2026-03-14",
                                            WIKI_LIST_2026), "supported")

    def test_plausible_primary_date_and_casualties(self):
        rec = self._rec()
        self.assertEqual(sq.assess_support(rec, "date", "1945-01-30",
                                            MUSEUM), "plausible")
        self.assertEqual(sq.assess_support(rec, "deaths", "88", MUSEUM),
                         "plausible")

    def test_aggregator_cannot_back_casualty_or_detail(self):
        rec = self._rec()
        self.assertEqual(sq.assess_support(rec, "deaths", "31",
                                            WIKI_LIST_AFRICA),
                         "unverifiable")
        self.assertEqual(sq.assess_support(rec, "vessel_type", "cargo ship",
                                            WIKI_LIST_AFRICA),
                         "unverifiable")
        # but it CAN back identity / approximate date
        self.assertEqual(sq.assess_support(rec, "date", "1945",
                                           WIKI_LIST_AFRICA), "plausible")

    def test_wikidata_structured_plausible_narrative_unverifiable(self):
        rec = self._rec()
        self.assertEqual(sq.assess_support(rec, "date", "1900-06-01",
                                            WIKIDATA_LEXINGTON), "plausible")
        self.assertEqual(sq.assess_support(rec, "location_context",
                                           "North Sea", WIKIDATA_LEXINGTON),
                         "unverifiable")

    def test_unknown_class_is_unverifiable(self):
        rec = self._rec()
        self.assertEqual(sq.assess_support(rec, "date", "1945-01-30",
                                           UNKNOWNDOM), "unverifiable")

    def test_contradicted_date_vs_url_year(self):
        """Value year 1945 conflicts with a 2026 list page -> contradicted."""
        rec = self._rec()
        self.assertEqual(sq.assess_support(rec, "date", "1945-01-30",
                                           WIKI_LIST_2026), "contradicted")
        # matching year is NOT contradicted (falls to supported via token)
        self.assertNotEqual(sq.assess_support(rec, "date", "2026-02-01",
                                              WIKI_LIST_2026), "contradicted")


class TestBucketReport(unittest.TestCase):
    def test_reproduces_v2_bottlenecks_over_pilot(self):
        rep = sq.bucket_report(_pilot_records())
        self.assertEqual(rep["n_records"], 20)

        # Current shards: every Phase 2F pilot slug now has at least one source.
        # The six historically empty-src wrecks were later given Wikipedia /
        # Wikidata citations; keep asserting the live bucket counts.
        self.assertEqual(rep["zero_source_records"], 0)
        self.assertEqual(rep["zero_source_slugs"], [])

        # 10 single-source + 10 multi-source = 20 sourced pilot records
        self.assertEqual(rep["single_source_records"], 10)
        self.assertEqual(rep["multi_source_records"], 10)
        self.assertEqual(rep["total_source_urls"], 35)

        # V2 bottleneck #1: Africa list page backs exactly 4 records
        africa = [b for b in rep["generic_buckets"]
                  if "List_of_shipwrecks_of_Africa" in b["url"]]
        self.assertEqual(len(africa), 1)
        self.assertEqual(africa[0]["records_backed"], 4)
        self.assertEqual(africa[0]["class"], "aggregator")

        # V2 bottleneck #2: 5 Canmore records ride on distinct generic
        # wikidata Q-items (class-level concentration)
        on_generic = set(rep["single_source_on_generic_slugs"])
        canmore = [s for s in on_generic if "canmore" in s]
        self.assertEqual(len(canmore), 5)
        # lexington now cites a Wikipedia article, so it is no longer a
        # single-source generic Wikidata row.
        self.assertNotIn("lexington", on_generic)

        # class distribution over the current distinct pilot URLs
        cd = rep["class_distribution"]
        self.assertEqual(cd["wikidata"], 13)
        self.assertEqual(cd["aggregator"], 3)  # Africa + 20th-c + WW2 lists
        self.assertEqual(cd["secondary"], 15)
        self.assertEqual(cd["primary"], 0)
        self.assertEqual(cd["unknown"], 0)

    def test_synthetic_zero_and_empty(self):
        rep = sq.bucket_report(
            [{"slug": "a", "src": []},
             {"slug": "b", "src": ["http://x.example/1"]},
             {"slug": "c", "src": ["http://x.example/1"]}],
            generic_threshold=2)
        self.assertEqual(rep["zero_source_records"], 1)
        self.assertEqual(rep["single_source_records"], 2)  # b and c
        self.assertEqual(rep["multi_source_records"], 0)
        self.assertEqual(rep["class_distribution"]["unknown"], 1)
        self.assertEqual(rep["generic_buckets"][0]["url"],
                         "http://x.example/1")
        self.assertEqual(rep["generic_buckets"][0]["records_backed"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
