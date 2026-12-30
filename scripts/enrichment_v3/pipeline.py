#!/usr/bin/env python3
"""
A8 (Integration Engineer) — Production Autonomous Enrichment Pipeline (v3).

Connects all specialist agents in strict research-first execution order:
  STEP 1-6  : A1 (MaritimeResearchAgent) + A2 (SourceRetrievalAgent)
  STEP 7    : A3 (VesselIdentityAgent)
  STEP 8    : A4 (GeographicIntelligenceAgent)
  STEP 9    : A5 (HistoricalVerificationAgent)
  STEP 10   : A6 (IndependentEvidenceAuditor)
  STEP 12   : A7 (Authoritative Binary PASS/FAIL DecisionEngine)
  STEP 13   : A8/A10 Atomic persistence, checkpoints, telemetry & separate PASS/FAIL outputs.

Zero human-review or quarantine states.
Never modifies data/incidents.js directly (use migration.py for auditable migration).
"""

from __future__ import annotations

import argparse
import concurrent.futures
from datetime import datetime, timezone
import json
import re
import sys
from pathlib import Path
from typing import Any, Optional

from .cache_and_limits import (
    CheckpointManager,
    DiskCache,
    HostRateLimiter,
    RunTelemetry,
    atomic_write_json,
)
from .contracts import (
    RetrievedSource,
    canonicalize_source_url,
    slugify_name,
    validate_v3_record_contract,
)
from .decision_engine import evaluate_autonomous_decision
from .evidence_auditor import audit_evidence_independently
from .geo_intelligence import GeographicIntelligenceAgent
from .historical_verification import verify_historical_facts
from .llm_gateway import GroundedLLMGateway
from .migration import parse_incidents_js
from .research_agent import MaritimeResearchAgent, build_grounded_description
from .source_retrieval import SourceRetrievalAgent

ROOT = Path(__file__).resolve().parents[2]
INCIDENTS_JS = ROOT / "data" / "incidents.js"
ENRICHMENTS_V3_DIR = ROOT / "data" / "enrichments" / "v3"


def load_catalogue_records(incidents_path: Path = INCIDENTS_JS) -> list[dict[str, Any]]:
    """Read-only loader for data/incidents.js (never mutates the catalogue).

    Preserves catalogue_index and disambiguates duplicate slugs so zero records are dropped.
    """
    _, records, _ = parse_incidents_js(incidents_path)
    seen: dict[str, int] = {}
    for idx, r in enumerate(records):
        r["catalogue_index"] = idx
        base = slugify_name(r.get("slug") or r.get("name") or "")
        count = seen.get(base, 0)
        seen[base] = count + 1
        r["slug"] = base if count == 0 else f"{base}-{idx}"
    return records


class AutonomousEnrichmentPipeline:
    """End-to-end research-first autonomous enrichment orchestrator."""

    def __init__(
        self,
        *,
        cache: Optional[DiskCache] = None,
        limiter: Optional[HostRateLimiter] = None,
        offline: bool = False,
        max_iterations: int = 3,
        use_llm: bool = False,
    ) -> None:
        self.cache = cache or DiskCache()
        self.limiter = limiter or HostRateLimiter()
        self.retriever = SourceRetrievalAgent(cache=self.cache, limiter=self.limiter, offline=offline)
        self.researcher = MaritimeResearchAgent(retriever=self.retriever, max_iterations=max_iterations)
        self.geo = GeographicIntelligenceAgent(cache=self.cache, limiter=self.limiter, offline=offline)
        self.llm = GroundedLLMGateway(cache=self.cache, enabled=(use_llm and not offline))

    def enrich_record(
        self,
        record: dict[str, Any],
        *,
        injected_sources: Optional[list[RetrievedSource]] = None,
        injected_provenance_override: Optional[dict[str, Any]] = None,
        proposed_lat: Any = None,
        proposed_lon: Any = None,
    ) -> dict[str, Any]:
        """Execute all 13 research-first steps for one shipwreck record."""
        before_values = {
            "name": record.get("name"),
            "date": record.get("date"),
            "deaths": record.get("deaths"),
            "cls": record.get("cls"),
            "sea": record.get("sea"),
            "lat": record.get("lat"),
            "lon": record.get("lon"),
            "desc": record.get("desc"),
            "src": record.get("src"),
        }

        # STEPS 1-7: Multi-iteration research (A1 + A2 + A3)
        research_res = self.researcher.research_record(record, injected_sources=injected_sources)
        matched_sources: list[RetrievedSource] = research_res["identity"]["matched_sources"]

        # STEP 9 (pre-check): Historical verification & reconciliation (A5)
        hist_res = verify_historical_facts(record, matched_sources)

        # STEP 11: Iterative Feedback Loop — if identity is unresolved/weak OR a material contradiction
        # occurred on a live run, search the internet more broadly for 2-3 independent references and re-verify!
        if injected_sources is None and not self.retriever.offline and (
            research_res["identity"]["identity_status"] in ("UNRESOLVED", "AMBIGUOUS", "MISMATCH")
            or hist_res.get("material_contradictions")
        ):
            research_res = self.researcher.expand_research_for_contradiction(record, research_res)
            matched_sources = research_res["identity"]["matched_sources"]
            hist_res = verify_historical_facts(record, matched_sources)

        # STEP 8: Geographic intelligence & precision classification (A4)
        geo_res = self.geo.assess_geography(
            record,
            matched_sources,
            proposed_lat=proposed_lat,
            proposed_lon=proposed_lon,
        )

        # Assemble grounded after_values + per-field provenance
        after_values = dict(before_values)
        field_provenance: dict[str, Any] = {}

        # Date upgrade / multi-source consensus correction
        date_rec = hist_res["date_reconciliation"]
        if date_rec.get("resolved_date") and date_rec["status"] in ("RECOVERED", "PRECISION_REFINEMENT", "CORROBORATED_CORRECTION"):
            after_values["date"] = date_rec["resolved_date"]
            field_provenance["date"] = {
                "before": before_values["date"],
                "after": after_values["date"],
                "source_url": date_rec.get("source_url"),
                "corroborating_urls": date_rec.get("corroborating_urls", []),
                "derivation": date_rec["status"],
            }

        # Casualty recovery or multi-source consensus correction
        cas_rec = hist_res["casualty_reconciliation"]
        if cas_rec["status"] in ("RECOVERED", "CORROBORATED_CORRECTION") and cas_rec.get("resolved_deaths") is not None:
            after_values["deaths"] = cas_rec["resolved_deaths"]
            field_provenance["deaths"] = {
                "before": before_values["deaths"],
                "after": after_values["deaths"],
                "source_url": cas_rec.get("source_url"),
                "corroborating_urls": cas_rec.get("corroborating_urls", []),
                "derivation": cas_rec["status"],
            }

        # Vessel classification recovery (only if previously unknown/other)
        cls_rec = hist_res["class_reconciliation"]
        if cls_rec["status"] == "RECOVERED" and cls_rec.get("resolved_cls"):
            after_values["cls"] = cls_rec["resolved_cls"]
            best_url = matched_sources[0].url if matched_sources else None
            field_provenance["cls"] = {
                "before": before_values["cls"],
                "after": after_values["cls"],
                "source_url": best_url,
                "derivation": "historical_terminology_ontology",
            }

        # Grounded description enrichment (deterministic first; optional FreeLLMAPI synthesis only if enabled)
        new_desc, desc_url = build_grounded_description(record, matched_sources)
        desc_derivation = "retrieved_passage_summary"
        orig_desc_len = len(str(before_values["desc"] or "").strip())
        if self.llm.enabled and (not new_desc or (new_desc == before_values["desc"] and orig_desc_len < 80)):
            llm_desc, llm_url = self.llm.synthesize_grounded_summary(record, matched_sources)
            if llm_desc and llm_url:
                new_desc, desc_url = llm_desc, llm_url
                desc_derivation = "freellmapi_grounded_synthesis"
        if new_desc and new_desc != before_values["desc"] and desc_url:
            after_values["desc"] = new_desc
            field_provenance["desc"] = {
                "before": before_values["desc"],
                "after": new_desc,
                "source_url": desc_url,
                "derivation": desc_derivation,
            }

        # Geographic recovery (only when original coords were missing/invalid and no fabrication)
        if not geo_res.get("fabrication_detected") and geo_res.get("lat") is not None and geo_res.get("lon") is not None:
            if before_values["lat"] != geo_res["lat"] or before_values["lon"] != geo_res["lon"]:
                after_values["lat"] = geo_res["lat"]
                after_values["lon"] = geo_res["lon"]
                field_provenance["coordinates"] = {
                    "before": [before_values["lat"], before_values["lon"]],
                    "after": [geo_res["lat"], geo_res["lon"]],
                    "precision": geo_res["coordinate_precision"],
                    "source_url": geo_res.get("source_url"),
                    "derivation": geo_res["derivation"],
                }

        # Merge ONLY the top-1 highest-scoring matched Wikipedia article + its paired Wikidata QID
        # (plus any verified Tier 1-2 non-Wikimedia sources) to prevent secondary search-hit pollution!
        orig_src = before_values["src"] or []
        if isinstance(orig_src, str):
            orig_src = [orig_src]
        canon_existing = {canonicalize_source_url(u) for u in orig_src if isinstance(u, str) and u.strip()}
        merged_urls = [u for u in orig_src if isinstance(u, str) and u.strip()]

        per_score = {
            canonicalize_source_url(p["url"]): float(p.get("match_score", 0.0))
            for p in research_res["identity"].get("per_source", [])
        }
        credible_matched = [
            s for s in matched_sources
            if s.ok and s.source_tier <= 3 and not s.is_circular_mirror
        ]
        wiki_candidates = sorted(
            [s for s in credible_matched if s.source_type == "wikipedia"],
            key=lambda s: per_score.get(canonicalize_source_url(s.url), 0.0),
            reverse=True,
        )
        selected_for_src: list[RetrievedSource] = []
        if wiki_candidates:
            top_wiki = wiki_candidates[0]
            selected_for_src.append(top_wiki)
            top_qid = top_wiki.structured_facts.get("wikidata_qid")
            if top_qid:
                paired_wd = next(
                    (s for s in credible_matched if s.source_type == "wikidata" and s.structured_facts.get("wikidata_qid") == top_qid),
                    None,
                )
                if paired_wd:
                    selected_for_src.append(paired_wd)
        else:
            # No Wikipedia match -> keep top-1 Wikidata entity if present
            wd_candidates = sorted(
                [s for s in credible_matched if s.source_type == "wikidata"],
                key=lambda s: per_score.get(canonicalize_source_url(s.url), 0.0),
                reverse=True,
            )
            if wd_candidates:
                selected_for_src.append(wd_candidates[0])
        # Always include verified Tier 1-2 non-Wikimedia sources
        for s in credible_matched:
            if s.source_tier <= 2 and s.source_type not in ("wikipedia", "wikidata"):
                selected_for_src.append(s)

        for s in selected_for_src:
            cu = canonicalize_source_url(s.url)
            if cu not in canon_existing:
                canon_existing.add(cu)
                merged_urls.append(cu)
        if merged_urls != orig_src:
            after_values["src"] = merged_urls

        if injected_provenance_override:
            field_provenance.update(injected_provenance_override)

        # STEP 10: Independent Evidence Auditor (A6)
        audit_res = audit_evidence_independently(
            record=record,
            all_sources=research_res["sources"],
            identity_result=research_res["identity"],
            geo_result=geo_res,
            historical_result=hist_res,
            proposed_after=after_values,
            field_provenance=field_provenance,
        )

        # STEP 12: Single Authoritative Binary PASS/FAIL Decision Engine (A7)
        result = evaluate_autonomous_decision(
            record=record,
            research_result=research_res,
            geo_result=geo_res,
            historical_result=hist_res,
            audit_result=audit_res,
            before_values=before_values,
            after_values=after_values,
            field_provenance=field_provenance,
        )

        # Contract self-verification (guarantees zero legacy human-review leakage)
        contract_errors = validate_v3_record_contract(result)
        if contract_errors:
            raise RuntimeError(f"v3 contract violation on {result.get('slug')}: {contract_errors}")

        return result

    def run_batch(
        self,
        records: list[dict[str, Any]],
        run_dir: Path,
        *,
        max_workers: int = 4,
        retry_failed: bool = False,
    ) -> dict[str, Any]:
        """STEP 13: Resumable concurrent batch runner with separate PASS/FAIL outputs."""
        run_dir = Path(run_dir)
        records_dir = run_dir / "records"
        records_dir.mkdir(parents=True, exist_ok=True)
        checkpoint = CheckpointManager(run_dir / "checkpoint.json")
        telemetry = RunTelemetry(records_total=len(records))

        # Deduplicate input records by slug
        unique_records: list[dict[str, Any]] = []
        seen_slugs: set[str] = set()
        for rec in records:
            slug = slugify_name(rec.get("slug") or rec.get("name") or "")
            if slug in seen_slugs:
                continue
            seen_slugs.add(slug)
            rec_copy = dict(rec)
            rec_copy["slug"] = slug
            unique_records.append(rec_copy)

        to_process: list[dict[str, Any]] = []
        existing_results: dict[str, dict[str, Any]] = {}
        for rec in unique_records:
            slug = rec["slug"]
            prev = checkpoint.get_outcome(slug)
            rec_file = records_dir / f"{slug}.json"
            if prev == "PASS" and rec_file.exists():
                existing_results[slug] = json.loads(rec_file.read_text(encoding="utf-8"))
                continue
            if prev == "FAIL" and not retry_failed and rec_file.exists():
                existing_results[slug] = json.loads(rec_file.read_text(encoding="utf-8"))
                continue
            to_process.append(rec)

        def _worker(rec: dict[str, Any]) -> dict[str, Any]:
            try:
                res = self.enrich_record(rec)
            except Exception as exc:
                slug = rec.get("slug") or slugify_name(rec.get("name", ""))
                res = {
                    "schema_version": "enrichment-v3.0",
                    "slug": slug,
                    "catalogue_index": rec.get("catalogue_index"),
                    "outcome": "FAIL",
                    "research_status": "EXHAUSTED",
                    "identity_status": "UNRESOLVED",
                    "evidence_status": "UNSUPPORTED",
                    "verification_status": "INSUFFICIENT_DATA",
                    "decision_reason": f"FAIL (WORKER_ERROR): {type(exc).__name__}: {exc}",
                    "sources_consulted": [],
                    "unresolved_issues": [f"worker_exception:{type(exc).__name__}"],
                    "research_attempts": 0,
                    "final_confidence": 0.0,
                    "before_values": dict(rec),
                    "after_values": dict(rec),
                    "field_provenance": {},
                    "reconciliation_notes": [],
                    "geo_assessment": {},
                    "audit_findings": [],
                    "failure_diagnostics": {
                        "failure_category": "INCIDENT_EXISTENCE",
                        "what_was_missing": ["worker_execution"],
                        "what_was_searched": [],
                        "sources_consulted": [],
                        "why_insufficient": f"Unhandled worker exception: {type(exc).__name__}: {exc}",
                        "what_prevented_pass": "Record processing raised an exception (isolated so batch continues).",
                    },
                }
            atomic_write_json(records_dir / f"{res['slug']}.json", res)
            checkpoint.record(res["slug"], res["outcome"], res["research_attempts"], res["final_confidence"])
            return res

        workers = max(1, min(6, max_workers))
        if workers == 1 or len(to_process) <= 1:
            for rec in to_process:
                res = _worker(rec)
                existing_results[res["slug"]] = res
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                for res in pool.map(_worker, to_process):
                    existing_results[res["slug"]] = res

        ordered = [existing_results[r["slug"]] for r in unique_records if r["slug"] in existing_results]
        passed = [r for r in ordered if r["outcome"] == "PASS"]
        failed = [r for r in ordered if r["outcome"] == "FAIL"]

        telemetry.records_total = len(ordered)
        telemetry.passed = len(passed)
        telemetry.failed = len(failed)
        telemetry.http_requests = self.retriever.http_requests
        telemetry.cache_hits = self.cache.hits
        telemetry.cache_misses = self.cache.misses
        telemetry.llm_calls = self.llm.calls
        telemetry.llm_tokens = self.llm.tokens

        summary = {
            "schema_version": "enrichment-v3.0",
            "run_at_utc": datetime.now(timezone.utc).isoformat(),
            "run_dir": str(run_dir),
            "counts": {
                "total": len(ordered),
                "PASS": len(passed),
                "FAIL": len(failed),
                "pass_rate": round(len(passed) / len(ordered), 4) if ordered else 0.0,
            },
            "telemetry": telemetry.snapshot(),
        }

        checkpoint.flush_snapshot()
        atomic_write_json(run_dir / "passed_records.json", passed)
        atomic_write_json(run_dir / "failed_records.json", failed)
        atomic_write_json(run_dir / "run_summary.json", summary)
        with open(run_dir / "run_history.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(summary, ensure_ascii=False) + "\n")
        return summary


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Wreckship Autonomous Enrichment Pipeline v3")
    parser.add_argument("--run-id", default="pilot-v3", help="Output run identifier under data/enrichments/v3/")
    parser.add_argument("--slugs", nargs="*", help="Specific wreck slugs to process")
    parser.add_argument("--offset", type=int, default=0, help="Start catalogue index (0-based) when --slugs not provided")
    parser.add_argument("--limit", type=int, default=10, help="Max records when --slugs not provided")
    parser.add_argument("--workers", type=int, default=3, help="Concurrent worker threads (1-6)")
    parser.add_argument("--retry-failed", action="store_true", help="Re-process previously failed records")
    parser.add_argument("--offline", action="store_true", help="Disable outbound HTTP (use cache only)")
    parser.add_argument("--use-llm", action="store_true", help="Enable optional FreeLLMAPI grounded synthesis (127.0.0.1:31415)")
    args = parser.parse_args(argv)

    if not re.fullmatch(r"[A-Za-z0-9._-]+", args.run_id) or ".." in args.run_id:
        parser.error(f"Invalid --run-id '{args.run_id}': only [A-Za-z0-9._-] without '..' allowed.")
    run_dir = (ENRICHMENTS_V3_DIR / args.run_id).resolve()
    if not run_dir.is_relative_to(ENRICHMENTS_V3_DIR.resolve()):
        parser.error("Invalid --run-id: path escapes data/enrichments/v3/")

    catalogue = load_catalogue_records()
    if args.slugs:
        wanted = {slugify_name(s) for s in args.slugs}
        selected = [r for r in catalogue if r["slug"] in wanted]
    else:
        start = max(0, args.offset)
        end = start + max(1, args.limit)
        selected = catalogue[start:end]

    pipe = AutonomousEnrichmentPipeline(offline=args.offline, use_llm=args.use_llm)
    summary = pipe.run_batch(
        selected,
        run_dir,
        max_workers=args.workers,
        retry_failed=args.retry_failed,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
