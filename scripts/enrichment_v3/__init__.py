"""
Wreckship Autonomous Maritime Intelligence & Enrichment Architecture (v3).

Permanent multi-agent architecture (O0 + A1-A10):
  - A1 (research_agent):          Research-first multi-iteration discovery
  - A2 (source_retrieval):        Real HTTP retrieval, 4-tier hierarchy, anti-circularity
  - A3 (vessel_identity):         Alias resolution, homonym/incident disambiguation
  - A4 (geo_intelligence):        Coordinate validation, Wikidata P625, Nominatim geocoding
  - A5 (historical_verification): Date precision, casualty range & vessel class reconciliation
  - A6 (evidence_auditor):        Independent citation & grounding verification
  - A7 (decision_engine/contracts): Authoritative binary PASS / FAIL engine (zero human review)
  - A8 (pipeline/migration):      Production orchestrator, resumable batches & auditable migration
  - A10 (cache_and_limits):       $0 disk caching, rate limiting, checkpoints & cost tracking
"""

SCHEMA_VERSION = "enrichment-v3.0"
__all__ = ["SCHEMA_VERSION"]
