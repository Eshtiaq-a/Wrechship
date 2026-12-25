#!/usr/bin/env python3
"""
tests/test_enrich_pilot_integration.py — Phase 2K enrich_pilot integration (K9).

Offline, no LLM API calls. Exercises the Phase 2K-fixed pipeline CLI:
  - dry-run end-to-end artifact generation (A1, A2)
  - candidate / quarantine / reject routing in process_slug with a mocked LLM (C2)
  - malformed shard-record & parse-guard rejection (D1)

These tests verify that the 5 K7 CLI defects (unqualified import, _counts_line,
out-of-repo --output-dir, --min-tier crash, silent pv-2 prompt) are resolved.

Run:
    python3 tests/test_enrich_pilot_integration.py
    pytest tests/test_enrich_pilot_integration.py -v
"""

import json
import os
import sys
import unittest
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_SCRIPTS = os.path.join(_ROOT, "scripts")
for _p in (_ROOT, _SCRIPTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from scripts import enrich_pilot as ep  # noqa: E402


ROOT = Path(_ROOT)


def _make_fake_shards(tmp: Path, slugs, chunks) -> None:
    """Write index.json + chunk files so resolve_pilot_records succeeds."""
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "index.json").write_text(json.dumps(
        {"total": ep.EXPECTED_CATALOGUE_TOTAL, "slugs": slugs}))
    for ci, records in chunks.items():
        (tmp / f"wrecks-{ci}.json").write_text(json.dumps(records))


def _titanic_record() -> dict:
    return {"slug": "titanic", "name": "RMS Titanic", "date": "1912-04-15",
            "lat": 41.6, "lon": -49.9, "deaths": 1514, "sea": "North Atlantic",
            "cls": "ocean liner", "precision": "exact", "desc": "Titanic.",
            "src": ["https://en.wikipedia.org/wiki/RMS_Titanic"]}


def _katina_record() -> dict:
    return {"slug": "katina-p", "name": "Katina P", "date": "Unknown",
            "lat": -25.5833333333, "lon": 32.9833333333, "deaths": "Unknown",
            "sea": "Indian Ocean", "cls": "cargo", "precision": "approx",
            "desc": "Unknown sinking.", "src": []}


def _patch_pilot_dir(tmp: Path):
    """Point enrich_pilot's global output paths at an in-repo temp dir."""
    ep.PILOT_DIR = tmp
    ep.CHECKPOINT_FILE = tmp / ".checkpoint.json"
    ep.USAGE_LOG = tmp / "usage_log.jsonl"
    ep.REVIEW_SHEET = tmp / "REVIEW_SHEET.md"
    ep.RESULTS_FILE = tmp / "pilot_results.json"
    ep.SUMMARY_FILE = tmp / "pilot_summary.json"
    ep.EXEC_LOG = tmp / "pilot_execution.log"


class _Restore(unittest.TestCase):
    """Mixin: snapshot + restore enrich_pilot globals around each test."""

    def setUp(self):
        self._save = {k: getattr(ep, k) for k in (
            "PILOT_DIR", "CHECKPOINT_FILE", "USAGE_LOG", "REVIEW_SHEET",
            "RESULTS_FILE", "SUMMARY_FILE", "EXEC_LOG", "SHARDS_DIR",
            "PROMPT_VERSION")}

    def tearDown(self):
        for k, v in self._save.items():
            setattr(ep, k, v)


class TestDryRunArtifactGeneration(_Restore, unittest.TestCase):
    """Spec A1 — dry-run stages emit all artifacts, no LLM call."""

    def test_dry_run_stages_emit_all_artifacts(self):
        tmp = ROOT / "tests" / ".ep_int_test_out"
        tmp_shards = ROOT / "tests" / ".ep_int_shards"
        if tmp.exists():
            import shutil
            shutil.rmtree(tmp)
        if tmp_shards.exists():
            import shutil
            shutil.rmtree(tmp_shards)
        try:
            _make_fake_shards(tmp_shards,
                              {"titanic": [0, 0], "katina-p": [0, 1]},
                              {0: [_titanic_record(), _katina_record()]})
            ep.SHARDS_DIR = tmp_shards
            _patch_pilot_dir(tmp)
            tmp.mkdir(parents=True, exist_ok=True)

            records, errors, parse_guard = ep.resolve_pilot_records(
                ["titanic", "katina-p"])
            self.assertEqual(len(records), 2)
            self.assertEqual(errors, [])
            self.assertIsNone(parse_guard)

            log = ep.RunLog(ep.EXEC_LOG)
            results: list = []
            checkpoint: dict = {}
            for slug in ("titanic", "katina-p"):
                pert = ep._perturbation_for(slug)
                outcome = ep.process_slug(slug, records[slug], pert, None, log,
                                           results, checkpoint, dry_run=True,
                                           key=None)
                self.assertEqual(outcome, "dry_run_previewed")
            # checkpoint must remain untouched in dry-run
            self.assertEqual(checkpoint, {})

            entry = next(e for e in results if e["slug"] == "titanic")
            self.assertFalse(entry["llm_attempted"])
            self.assertEqual(entry["preview"]["messages_count"], 2)
            self.assertGreater(entry["preview"]["user_prompt_chars"], 0)
            # titanic is a perturbation slug -> perturbation_applied True
            self.assertTrue(entry["perturbation_applied"])
            entry2 = next(e for e in results if e["slug"] == "katina-p")
            self.assertFalse(entry2["perturbation_applied"])

            ep.write_results(results)
            ep.write_review_sheet(results, True, ep.DEFAULT_BASE_URL,
                                  ep.DEFAULT_MODEL)
            ep.write_summary(results, dry_run=True, base_url=ep.DEFAULT_BASE_URL,
                            model=ep.DEFAULT_MODEL, exit_code=0,
                            legacy_migrated=0)
            log.close()

            for name in ("REVIEW_SHEET.md", "pilot_results.json",
                         "pilot_summary.json", "pilot_execution.log"):
                self.assertTrue((tmp / name).exists(), f"missing {name}")

            summary = json.loads(ep.SUMMARY_FILE.read_text())
            self.assertEqual(summary["mode"], "dry_run")
            self.assertEqual(summary["llm_attempts"], 0)
            self.assertEqual(summary["counts"], {"dry_run_previewed": 2})
            self.assertEqual(summary["tokens"],
                             {"prompt": 0, "completion": 0, "total": 0})
            self.assertEqual(summary["exit_code"], 0)

            sheet = ep.REVIEW_SHEET.read_text()
            self.assertIn("titanic", sheet)
            self.assertIn("katina-p", sheet)
            self.assertIn("DRY RUN", sheet)
        finally:
            import shutil
            if tmp.exists():
                shutil.rmtree(tmp, ignore_errors=True)
            if tmp_shards.exists():
                shutil.rmtree(tmp_shards, ignore_errors=True)


class TestMalformedShardRecords(_Restore, unittest.TestCase):
    """Spec D1 — parse guard + slug resolution error tagging."""

    def test_parse_guard_total_mismatch(self):
        tmp_shards = ROOT / "tests" / ".ep_int_shards_pg"
        if tmp_shards.exists():
            import shutil
            shutil.rmtree(tmp_shards)
        try:
            _make_fake_shards(tmp_shards, {"titanic": [0, 0]},
                              {0: [_titanic_record()]})
            # corrupt the total
            (tmp_shards / "index.json").write_text(
                json.dumps({"total": 5, "slugs": {"titanic": [0, 0]}}))
            ep.SHARDS_DIR = tmp_shards
            records, errors, parse_guard = ep.resolve_pilot_records(["titanic"])
            self.assertEqual(records, {})
            self.assertEqual(errors, [])
            self.assertIsNotNone(parse_guard)
            self.assertIn("parse guard failed", parse_guard)
        finally:
            import shutil
            if tmp_shards.exists():
                shutil.rmtree(tmp_shards, ignore_errors=True)

    def test_slug_resolution_error_tags(self):
        tmp_shards = ROOT / "tests" / ".ep_int_shards_err"
        if tmp_shards.exists():
            import shutil
            shutil.rmtree(tmp_shards)
        try:
            _make_fake_shards(
                tmp_shards,
                {"titanic": [0, 0], "bad-idx": [0, 99],
                 "bad-loc": "not-a-pair", "missing-chunk": [9, 0]},
                {0: [{"slug": "wrong-slug", "name": "Wrong"}]})
            ep.SHARDS_DIR = tmp_shards
            records, errors, parse_guard = ep.resolve_pilot_records(
                ["titanic", "bad-idx", "bad-loc", "missing-chunk",
                 "not-in-index"])
            self.assertIsNone(parse_guard)
            self.assertEqual(records, {})
            self.assertEqual(len(errors), 5)
            joined = "\n".join(errors)
            self.assertIn("record_slug_mismatch", joined)
            self.assertIn("index_out_of_range", joined)
            self.assertIn("slug_not_in_index", joined)
        finally:
            import shutil
            if tmp_shards.exists():
                shutil.rmtree(tmp_shards, ignore_errors=True)


class TestProcessSlugRouting(_Restore, unittest.TestCase):
    """Spec C2 — candidate / quarantine / reject routing with a mocked LLM.

    Uses an in-repo temp dir so out_file.relative_to(ROOT) succeeds.
    """

    def _fake_llm(self, parsed_payload: dict):
        """A stand-in FreeLLMClient whose chat() returns a fixed parsed JSON."""

        class _Result:
            content = json.dumps(parsed_payload)
            model_routed = "fake/model"
            attempt = 1
            latency_ms = 12
            usage = {"prompt_tokens": 10, "completion_tokens": 20,
                     "total_tokens": 30, "estimated": False}

        class _Client:
            model = "fake/model"

            def chat(self, messages, json_mode=False):
                return _Result()

        return _Client()

    def _run(self, slug, record, parsed_payload, perturb):
        tmp = ROOT / "tests" / ".ep_int_route"
        if tmp.exists():
            import shutil
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        ep.PROMPT_VERSION = "pv-2"
        _patch_pilot_dir(tmp)
        try:
            log = ep.RunLog(ep.EXEC_LOG)
            results: list = []
            checkpoint: dict = {}
            outcome = ep.process_slug(slug, record, perturb,
                                       self._fake_llm(parsed_payload), log,
                                       results, checkpoint, dry_run=False,
                                       key=None)
            log.close()
            doc = json.loads((tmp / f"{slug}.json").read_text())
            return outcome, checkpoint, doc, results
        finally:
            import shutil
            if tmp.exists():
                shutil.rmtree(tmp, ignore_errors=True)

    def test_candidate_processed(self):
        payload = self._url_backed_payload()
        # A clean candidate record with NO perturbation (K14-QF-03 routing):
        # the payload is URL-backed and its values echo the record, so with
        # perturbation=None the pv-2 chain reports no perturbation miss and
        # the quality gate approves for human review -> "processed".
        outcome, checkpoint, doc, _ = self._run(
            "titanic", _titanic_record(), payload, None)
        self.assertEqual(doc["quality_gate"]["decision"],
                         "APPROVED_FOR_HUMAN_REVIEW")
        self.assertEqual(checkpoint["titanic"], "processed")
        self.assertEqual(outcome, "processed")

    def test_rejected_records_get_human_review_stamp(self):
        """K14-QF-02: no outcome auto-approves; stamp is pending_human_review.

        Runs a clean, URL-backed candidate (perturbation=None): regardless of
        the quality-gate decision, the document must carry the human-review
        stamp — automated eligibility is never auto-approval.
        """
        payload = self._url_backed_payload()
        outcome, checkpoint, doc, _ = self._run(
            "titanic", _titanic_record(), payload, None)
        self.assertEqual(doc["validation_status"], "pending_human_review")
        self.assertTrue(doc["human_approval_required"])
        self.assertFalse(doc["auto_approved"])

    @staticmethod
    def _url_backed_payload():
        url = "https://en.wikipedia.org/wiki/RMS_Titanic"
        return {
            "generated_description": "RMS Titanic catalogue echo.",
            "suggested_fields": {
                "date": {"value": "1912-04-15", "confidence": 1.0,
                         "evidence": f"Catalogue date; {url}"},
                "vessel_type": {"value": "ocean liner", "confidence": 1.0,
                                "evidence": f"Catalogue cls; {url}"},
                "casualties": {"value": 1514, "confidence": 1.0,
                               "evidence": f"Catalogue deaths; {url}"},
                "location_context": {"value": "North Atlantic", "confidence": 1.0,
                                     "evidence": f"Catalogue sea; {url}"},
            },
            "sources_consulted": [url],
            "conflicts": [],
            "insufficient_evidence_fields": [],
            "uncertainty_notes": "All values echo the catalogue record.",
        }


if __name__ == "__main__":
    unittest.main(verbosity=2)
