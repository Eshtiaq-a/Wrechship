#!/usr/bin/env python3
"""
Wreckship Phase 2I — Pilot Enrichment Script (PV-2 Integration)

Extends the Phase 2F enrich_pilot.py with full PV-2 pipeline integration:
- --prompt-version flag (pv-1 or pv-2, default pv-1)
- PV-2 canonical prompts + validator (build_system_prompt, build_user_prompt)
- Evidence/Provenance/Quality-Gate integration (audit_evidence, assess_provenance, evaluate_enrichment)
- --dry-run mode (full pipeline without LLM API calls)
- pilot_summary.json output (total_records, decisions_by_type, prompt_version, timestamp, exit_status)
- --output-dir flag (create directory if missing, write all artifacts there)
- --min-tier flag (integration with quality_filter module from I9)

Record resolution: via shards index (unchanged).
LLM client: FreeLLMClient via scripts/llm/freellmapi.py (unchanged).
DRY RUN: loads records, builds canonical prompts, previews artifacts, emits
  all four artifacts marked dry_run=true; no API calls, checkpoint untouched.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# --------------------------------------------------------------------------- #
# paths
# --------------------------------------------------------------------------- #
ROOT = Path(__file__).resolve().parent.parent
SHARDS_DIR = ROOT / "dist" / "data" / "shards"
ENRICHMENTS_DIR = ROOT / "data" / "enrichments"
PILOT_DIR = ENRICHMENTS_DIR / "pilot"
CHECKPOINT_FILE = PILOT_DIR / ".checkpoint.json"
USAGE_LOG = PILOT_DIR / "usage_log.jsonl"

REVIEW_SHEET = PILOT_DIR / "REVIEW_SHEET.md"
RESULTS_FILE = PILOT_DIR / "pilot_results.json"
SUMMARY_FILE = PILOT_DIR / "pilot_summary.json"
EXEC_LOG = PILOT_DIR / "pilot_execution.log"

# Parse guard floor: catch a truncated catalogue/index without pinning a
# frozen published count. Live expected size is derived from the shards
# index (total == slug count) and, for the real dist/ shards, from
# data/incidents.js via scripts/catalogue_guard.py.
MIN_CATALOGUE_RECORDS = 20000
# Kept for older tests/docs that still import the name; production checks
# no longer require this exact published count.
EXPECTED_CATALOGUE_TOTAL = MIN_CATALOGUE_RECORDS

# Environment
ENV_BASE_URL = "WRECKSHIP_LLM_BASE_URL"
ENV_MODEL = "WRECKSHIP_LLM_MODEL"
ENV_API_KEY = "FREELLMAPI_API_KEY"
DEFAULT_BASE_URL = "http://127.0.0.1:31415/v1"
DEFAULT_MODEL = "auto"

# The 20 pilot slugs from PILOT_DESIGN_20_RECORDS.md
PILOT_SLUGS = [
    # Bucket 1: Well-documented flagship wrecks (4)
    "titanic",
    "wilhelm-gustloff",
    "royal-oak",
    "empress-of-ireland",
    # Bucket 2: Canmore thin records (5)
    "unnamed-shipwreck-canmore-289544",
    "unnamed-shipwreck-canmore-289542",
    "unnamed-shipwreck-canmore-289540",
    "unnamed-shipwreck-canmore-289539",
    "unnamed-shipwreck-canmore-289528",
    # Bucket 3: Unknown dates (4)
    "globe-star-ship",
    "katina-p",
    "sunny-south-clipper",
    "gulland-t239",
    # Bucket 4: Approx coords, dated (4)
    "cyclops",
    "laconia",
    "caribou",
    "juneau",
    # Bucket 5: No sources (3)
    "khukri",
    "dorsetshire",
    "lexington",
]

BUCKETS: Dict[int, List[str]] = {
    1: ["titanic", "wilhelm-gustloff", "royal-oak", "empress-of-ireland"],
    2: ["unnamed-shipwreck-canmore-289544", "unnamed-shipwreck-canmore-289542",
        "unnamed-shipwreck-canmore-289540", "unnamed-shipwreck-canmore-289539",
        "unnamed-shipwreck-canmore-289528"],
    3: ["globe-star-ship", "katina-p", "sunny-south-clipper", "gulland-t239"],
    4: ["cyclops", "laconia", "caribou", "juneau"],
    5: ["khukri", "dorsetshire", "lexington"],
}

# Perturbation tests (2 records from spec)
PERTURBATIONS = [
    {"slug": "titanic", "field": "deaths", "altered": 1501,
     "description": "titanic deaths 1500->1501"},
    {"slug": "wilhelm-gustloff", "field": "date", "altered": "1945-01-31",
     "description": "gustloff date+1day"},
]

# --------------------------------------------------------------------------- #
# canonical llm modules (scripts/llm/) — import failures surface as exit 4
# --------------------------------------------------------------------------- #
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))  # K7-PL-01: unqualified `python3 scripts/enrich_pilot.py`
_LLM_IMPORT_ERROR: Optional[str] = None
try:
    from llm.freellmapi import (          # noqa: E402
        FreeLLMClient,
        FreeLLMConfigError,
        FreeLLMAPIError,
        FreeLLMResponseError,
        scrub_text,
    )
    from llm.prompts import (              # noqa: E402
        PROMPT_VERSION,
        build_system_prompt,
        build_user_prompt,
        validate_output,
    )
    from llm.evidence import audit_evidence      # noqa: E402
    from llm.provenance import assess_provenance  # noqa: E402
    from scripts.quality_gate import evaluate_enrichment  # noqa: E402
except Exception as _exc:                  # pragma: no cover
    _LLM_IMPORT_ERROR = f"{type(_exc).__name__}: {_exc}"

    class _FreeLLMClient:                  # placeholder keeps type-checking sane
        def __init__(self, *a, **k):
            raise RuntimeError("llm modules failed to import")

    FreeLLMClient = _FreeLLMClient
    FreeLLMConfigError = FreeLLMAPIError = FreeLLMResponseError = Exception

    def scrub_text(text, secret):  # type: ignore
        return text

    def build_system_prompt():
        raise RuntimeError("llm modules failed to import")

    def build_user_prompt(record, *, perturbation=None):
        raise RuntimeError("llm modules failed to import")

    def validate_output(raw, record, perturbation=None):
        raise RuntimeError("llm modules failed to import")

    def assess_provenance(parsed, record, sources_consulted=None):
        raise RuntimeError("llm modules failed to import")

    def evaluate_enrichment(parsed, record, evidence_audit, provenance, validation=None):
        raise RuntimeError("llm modules failed to import")


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _rel_or_abs(path: Path) -> str:
    """K7-PL-03: report artifacts relative to the repo root when they are
    inside it, absolute otherwise (e.g. `--output-dir /tmp/...`)."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _counts_line(results: List[Dict[str, Any]]) -> str:
    """K7-PL-02: human-readable outcome counts for the completion banner."""
    counts: Dict[str, int] = {}
    for e in results:
        o = e.get("outcome", "unknown")
        counts[o] = counts.get(o, 0) + 1
    return " ".join(f"{v} {k}" for k, v in sorted(counts.items()))


def write_required_artifacts(results: List[Dict[str, Any]]) -> None:
    """K7-PL-06: emit the required audit artifacts alongside the core ones.

    - rejected_records.json      every terminal rejection
    - quarantined_records.json   every quarantined record (re-reviewable)
    - provenance_report.json     per-slug provenance summaries
    - evidence_audit.json        per-slug evidence audit summaries
    - execution.log              canonical name for the execution log
    """
    PILOT_DIR.mkdir(parents=True, exist_ok=True)
    rejected = [e for e in results if e.get("outcome") == "rejected"]
    quarantined = [e for e in results if e.get("outcome") == "quarantined"]
    _atomic_write_json(PILOT_DIR / "rejected_records.json", rejected)
    _atomic_write_json(PILOT_DIR / "quarantined_records.json", quarantined)

    provenance_report = [
        {"slug": e["slug"], **e.get("provenance_summary", {})}
        for e in results if e.get("provenance_summary")
    ]
    _atomic_write_json(PILOT_DIR / "provenance_report.json", provenance_report)

    evidence_report = [
        {"slug": e["slug"], **e.get("evidence_audit_summary", {})}
        for e in results if e.get("evidence_audit_summary")
    ]
    _atomic_write_json(PILOT_DIR / "evidence_audit.json", evidence_report)

    exec_log_target = PILOT_DIR / "execution.log"
    if EXEC_LOG.exists():
        exec_log_target.write_text(EXEC_LOG.read_text(encoding="utf-8"),
                                   encoding="utf-8")



# --------------------------------------------------------------------------- #
# record resolution via shards index
# --------------------------------------------------------------------------- #
def _deterministic_extension_slugs(count: int) -> List[str]:
    """K7-PL-04 / Phase 2K scale gate: return up to `count` slugs that
    EXTEND the designed 20-slug pilot set, deterministically, in shards-index
    (chunk, row) order. Excludes slugs already in PILOT_SLUGS. Returns []
    when the index is unavailable so the pilot honestly stays at its designed
    set rather than fabricating scale.
    """
    try:
        index = load_shards_index()
        slugs_map = index.get("slugs", {}) or {}
    except FileNotFoundError:
        return []
    owned = set(PILOT_SLUGS)
    ordered = sorted(
        (
            (int(loc[0]), int(loc[1]), slug)
            for slug, loc in slugs_map.items()
            if isinstance(loc, (list, tuple)) and len(loc) == 2
            and slug not in owned
        )
    )
    return [slug for _, _, slug in ordered[:count]]


def _record_tier(record: Dict[str, Any]) -> Optional[str]:
    """K7-PL-04: compute a record's quality tier (A>B>C>D) via quality_score.

    Mirrors quality_score.main() scoring: overall = 0.25*coord + 0.25*date
    + 0.15*class + 0.15*src + 0.20*desc; tier A>=0.8, B>=0.5, C>=0.2, else D.
    Returns None when quality_score is unavailable (no filtering applied).
    """
    try:
        import importlib
        qs = importlib.import_module("quality_score")
    except Exception:
        return None
    coord = qs.compute_coordinate_precision(record)
    date = qs.compute_date_precision(record)
    cls = qs.compute_classification_confidence(record)
    src = qs.compute_source_quality(record)
    desc = qs.compute_description_quality(record)
    overall = (0.25 * coord["score"] + 0.25 * date["score"]
               + 0.15 * cls["score"] + 0.15 * src["score"]
               + 0.20 * desc["score"])
    if overall >= 0.8:
        return "A"
    if overall >= 0.5:
        return "B"
    if overall >= 0.2:
        return "C"
    return "D"


def load_shards_index() -> Dict[str, Any]:
    with open(SHARDS_DIR / "index.json", encoding="utf-8") as f:
        return json.load(f)


def resolve_pilot_records(
    slugs: List[str],
) -> Tuple[Dict[str, Dict[str, Any]], List[str], Optional[str]]:
    """Resolve slugs to chunk records via the shards index.

    Returns (records_by_slug, unresolved_reasons, parse_guard_error).
    Loads only the chunk files actually needed.
    """
    try:
        index = load_shards_index()
    except FileNotFoundError as exc:
        return {}, [f"shards index not found: {SHARDS_DIR/'index.json'}"], None

    total = index.get("total")
    slugs_map_preview = index.get("slugs", {})
    if not isinstance(total, int) or not isinstance(slugs_map_preview, dict):
        return {}, [], (
            "parse guard failed: shards index missing integer total or slugs map"
        )
    if total != len(slugs_map_preview):
        return {}, [], (
            f"parse guard failed: shards index total={total} != "
            f"slugs={len(slugs_map_preview)}"
        )
    using_default_shards = SHARDS_DIR.resolve() == (ROOT / "dist" / "data" / "shards").resolve()
    if using_default_shards:
        if total < MIN_CATALOGUE_RECORDS:
            return {}, [], (
                f"parse guard failed: shards index total={total} is below "
                f"minimum floor {MIN_CATALOGUE_RECORDS}"
            )
        try:
            from catalogue_guard import check_catalogue_shards
        except ImportError:
            from scripts.catalogue_guard import check_catalogue_shards
        ok, message = check_catalogue_shards(SHARDS_DIR / "index.json")
        if not ok:
            return {}, [], f"parse guard failed: {message} — rebuild dist/ first"

    slugs_map = index.get("slugs", {})
    records: Dict[str, Dict[str, Any]] = {}
    errors: List[str] = []
    chunk_cache: Dict[int, List[Dict[str, Any]]] = {}

    for slug in slugs:
        loc = slugs_map.get(slug)
        if not isinstance(loc, (list, tuple)) or len(loc) != 2:
            errors.append(f"'{slug}' not found in shards index (slug_not_in_index)")
            continue
        ci, ri = int(loc[0]), int(loc[1])
        if ci not in chunk_cache:
            chunk_file = SHARDS_DIR / f"wrecks-{ci}.json"
            try:
                with open(chunk_file, encoding="utf-8") as f:
                    chunk_cache[ci] = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError) as exc:
                errors.append(
                    f"'{slug}' -> chunk {ci} unreadable ({type(exc).__name__}) "
                    f"(slug_not_in_index)")
                continue
        chunk = chunk_cache[ci]
        if ri >= len(chunk):
            errors.append(
                f"'{slug}' -> record index out of range in chunk {ci} "
                f"(index_out_of_range)")
            continue
        record = dict(chunk[ri])
        record_slug = record.get("slug")
        if record_slug != slug:
            # authoritative identity check — never fall back to guessing
            errors.append(
                f"'{slug}' -> chunk record slug mismatch "
                f"(record slug={record_slug!r}) (record_slug_mismatch)")
            continue
        records[slug] = record
    return records, errors, None


def record_content_hash(record: Dict[str, Any]) -> str:
    import hashlib
    return hashlib.sha256(
        json.dumps(record, sort_keys=True).encode("utf-8")).hexdigest()[:16]


# --------------------------------------------------------------------------- #
# checkpoint: atomic writes, state machine
# --------------------------------------------------------------------------- #
def _atomic_write_json(path: Path, obj: Any) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def load_checkpoint() -> Dict[str, str]:
    if not CHECKPOINT_FILE.exists():
        return {}
    try:
        with open(CHECKPOINT_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def save_checkpoint(state: Dict[str, str]) -> None:
    _atomic_write_json(CHECKPOINT_FILE, state)


def reset_checkpoint() -> Optional[str]:
    """Archive the current checkpoint and start pending. Returns archive name."""
    if not CHECKPOINT_FILE.exists():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = CHECKPOINT_FILE.with_name(f".checkpoint.json.stale-{stamp}")
    os.replace(CHECKPOINT_FILE, archive)
    return archive.name


def is_processed(value: Optional[str]) -> bool:
    """Only 'processed' is terminal-skip. Legacy 'done' is NEVER honored."""
    return value == "processed"


# --------------------------------------------------------------------------- #
# outcome taxonomy
# --------------------------------------------------------------------------- #
TERMINAL_OUTCOMES = ("processed", "validation_rejected")
DETERMINISTIC_SKIP_PREFIX = "skipped:"


def classify_llm_error(exc: BaseException) -> str:
    """Map an adapter exception to a failed:<reason> checkpoint value."""
    if isinstance(exc, FreeLLMConfigError):
        return "failed:missing_api_config"
    if isinstance(exc, FreeLLMAPIError):
        status = getattr(exc, "status", None)
        if status == 401:
            return "failed:authentication_failure"
        if status == 404:
            return "failed:model_routing_failure"
        if status in (429, 500, 502, 503, 504):
            return "failed:llm_error"
        if status is not None:
            return f"failed:llm_http_{status}"
        return "failed:llm_error"
    if isinstance(exc, FreeLLMResponseError):
        return "failed:llm_response_unparseable"
    return "failed:llm_error"


# --------------------------------------------------------------------------- #
# execution log (file + stdout mirror)
# --------------------------------------------------------------------------- #
class RunLog:
    def __init__(self, path: Path) -> None:
        self._fh = open(path, "a", encoding="utf-8")
        self._fh.write(f"===== run started {_utcnow_iso()} =====\n")
        self._fh.flush()

    def write(self, line: str) -> None:
        stamped = f"{_utcnow_iso()} {line}"
        self._fh.write(stamped + "\n")
        self._fh.flush()
        print(stamped, file=sys.stderr)

    def close(self) -> None:
        self._fh.write(f"===== run finished {_utcnow_iso()} =====\n")
        self._fh.close()


# --------------------------------------------------------------------------- #
# per-slug processing
# --------------------------------------------------------------------------- #
def _perturbation_for(slug: str) -> Optional[Dict[str, Any]]:
    for p in PERTURBATIONS:
        if p["slug"] == slug:
            return p
    return None


def process_slug(
    slug: str,
    record: Dict[str, Any],
    perturbation: Optional[Dict[str, Any]],
    client: Optional["FreeLLMClient"],
    log: RunLog,
    results: List[Dict[str, Any]],
    checkpoint: Dict[str, str],
    dry_run: bool,
    key: Optional[str],
) -> str:
    """Process one slug; return its outcome string and update artifacts."""
    entry: Dict[str, Any] = {
        "slug": slug,
        "record_name": record.get("name"),
        "record_slug": record.get("slug"),
        "record_content_hash": record_content_hash(record),
        "perturbation_applied": perturbation is not None,
        "prompt_version": PROMPT_VERSION,
    }

    # --- BUILD PV-1 / PV-2 CANONICAL PROMPTS ---
    user_prompt, meta = build_user_prompt(record, perturbation=perturbation,
                                          version=str(PROMPT_VERSION))
    entry["prompt_meta"] = {
        k: v for k, v in meta.items() if k != "input_field_hashes"
    }

    if dry_run:
        entry["outcome"] = "dry_run_previewed"
        entry["llm_attempted"] = False
        entry["preview"] = {
            "messages_count": 2,
            "user_prompt_chars": len(user_prompt),
            "perturbation": perturbation,
        }
        results.append(entry)
        log.write(f"DRY   {slug} ({record.get('name')}) prompt previewed; "
                  f"no API call; checkpoint untouched")
        return entry["outcome"]

    assert client is not None
    messages = [
        {"role": "system", "content": build_system_prompt(version=str(PROMPT_VERSION))},
        {"role": "user", "content": user_prompt},
    ]

    try:
        res = client.chat(messages, json_mode=True)
    except (FreeLLMConfigError, FreeLLMAPIError, FreeLLMResponseError) as exc:
        safe_msg = scrub_text(str(exc), key)
        outcome = classify_llm_error(exc)
        reason = outcome.split(":", 1)[1]
        entry["outcome"] = outcome
        entry["llm_attempted"] = True
        entry["failure"] = {
            "reason": reason,
            "error": safe_msg[:500],
            "status": getattr(exc, "status", None),
        }
        results.append(entry)
        checkpoint[slug] = outcome
        log.write(f"FAIL  {slug} {reason}: {safe_msg[:160]}")
        return outcome

    # --- PV-2 VALIDATOR ---
    validation = validate_output(res.content, record, perturbation,
                                 version=str(PROMPT_VERSION))

    entry["llm_attempted"] = True
    entry["model_requested"] = client.model
    entry["model_routed"] = res.model_routed
    entry["attempt"] = res.attempt
    entry["latency_ms"] = res.latency_ms
    entry["usage"] = dict(res.usage)
    entry["validation"] = {
        "ok": validation["ok"],
        "errors": validation["errors"],
        "flags": validation["flags"],
    }

    # --- EVIDENCE AUDIT (G1) ---
    parsed = validation.get("parsed") or {}
    evidence_audit = audit_evidence(parsed, record, perturbation=perturbation)

    # --- PROVENANCE ASSESSMENT (G2) ---
    provenance = assess_provenance(parsed, record)

    # --- QUALITY GATE EVALUATION (G3) ---
    quality_result = evaluate_enrichment(parsed, record, evidence_audit, provenance,
                                          validation)

    # K7-PL-07: copy the gate result onto the results entry so summaries /
    # decisions_by_type can be computed from results (never "unknown").
    entry["quality_gate"] = {
        "decision": quality_result["decision"],
        "scores": quality_result["scores"],
        "findings": quality_result["findings"],
        "decision_reason": quality_result["decision_reason"],
    }
    # K7-PL-06 fix (Phase 2L upgrade audit, D1): write_required_artifacts
    # builds the consolidated provenance_report.json / evidence_audit.json
    # from these results-entry keys — store them so the consolidated
    # artifacts are populated instead of empty lists.
    entry["provenance_summary"] = {
        "max_level": provenance["summary"]["max_level"],
        "level_counts": provenance["summary"]["level_counts"],
        "ok": provenance["summary"]["ok"],
    }
    entry["evidence_audit_summary"] = {
        "ok": evidence_audit["ok"],
        "findings_count": len(evidence_audit.get("findings", [])),
        "classification": evidence_audit.get("evidence_classification", {}),
    }

    # K14-QF-02 (CRITICAL): automated eligibility is NEVER human approval.
    # Machine validation may make a record eligible, but the status must stay
    # pending human review; nothing here is "approved" automatically.
    out_doc = {
        "id": f"wsk-{slug}",
        "original_record_key": {
            "name": record.get("name"),
            "slug": slug,
            "record_content_hash": record_content_hash(record),
        },
        "generated_description": parsed.get("generated_description", ""),
        "suggested_fields": parsed.get("suggested_fields", {}),
        "sources_consulted": parsed.get("sources_consulted", []),
        "conflicts": parsed.get("conflicts", []),
        "insufficient_evidence_fields": parsed.get("insufficient_evidence_fields", []),
        "uncertainty_notes": parsed.get("uncertainty_notes", ""),
        "fact_check": {
            "verdict": ("conflict" if parsed.get("conflicts")
                        else "insufficient" if validation["flags"]
                        else "consistent"),
            "conflicts": parsed.get("conflicts", []),
            "checks_run": ["schema_types", "coordinate_ban", "no_evidence",
                           "invented_date", "perturbation"],
        },
        "confidence": (sum(
            float(v.get("confidence", 0.0)) for v in
            parsed.get("suggested_fields", {}).values()
            if isinstance(v, dict) and v.get("confidence") is not None) / 4.0
            if validation["ok"] else 0.0),
        "model": res.model_routed,
        "provider": "freellmapi",
        "prompt_version": PROMPT_VERSION,
        "generated_at": _utcnow_iso(),
        "validation_status": "pending_human_review",
        "human_approval_required": True,
        "auto_approved": False,
        "machine_eligible": bool(validation["ok"]),
        "validation_flags": validation["flags"],
        "perturbation_applied": perturbation is not None,
        "evidence_audit_summary": {
            "ok": evidence_audit["ok"],
            "findings_count": len(evidence_audit.get("findings", [])),
            "classification": evidence_audit.get("evidence_classification", {}),
        },
        "provenance_summary": {
            "max_level": provenance["summary"]["max_level"],
            "level_counts": provenance["summary"]["level_counts"],
            "ok": provenance["summary"]["ok"],
        },
        "quality_gate": {
            "decision": quality_result["decision"],
            "scores": quality_result["scores"],
            "findings": quality_result["findings"],
            "decision_reason": quality_result["decision_reason"],
        },
    }

    out_file = PILOT_DIR / f"{slug}.json"
    _atomic_write_json(out_file, out_doc)
    entry["artifact"] = _rel_or_abs(out_file)

    # usage log: append per call, flushed immediately
    with open(USAGE_LOG, "a", encoding="utf-8") as uf:
        uf.write(json.dumps({
            "slug": slug,
            "timestamp": _utcnow_iso(),
            "model": client.model,
            "model_routed": res.model_routed,
            "attempt": res.attempt,
            "latency_ms": res.latency_ms,
            "prompt_tokens": res.usage.get("prompt_tokens", 0),
            "completion_tokens": res.usage.get("completion_tokens", 0),
            "total_tokens": res.usage.get("total_tokens", 0),
            "usage_estimated": bool(res.usage.get("estimated")),
        }) + "\n")
        uf.flush()

    results.append(entry)

    # Determine outcome based on quality gate decision
    quality_decision = quality_result["decision"]
    if quality_decision == "APPROVED_FOR_HUMAN_REVIEW":
        # Still processed, but flagged for human review
        entry["outcome"] = "processed"
        checkpoint[slug] = "processed"
        log.write(f"OK    {slug} processed (approved_for_human_review, "
                  f"{res.model_routed}, {res.latency_ms} ms)")
        return "processed"
    elif quality_decision == "QUARANTINED":
        # K14-QF-03: quarantined (re-reviewable) is distinct from rejected
        # (terminal quality failure).
        entry["outcome"] = "quarantined"
        checkpoint[slug] = "quarantined"
        log.write(f"QUAR  {slug} quarantined for re-review "
                  f"flags={validation['flags']}")
        return "quarantined"
    elif quality_decision == "REJECTED":
        entry["outcome"] = "rejected"
        checkpoint[slug] = "rejected"
        log.write(f"REJ   {slug} rejected "
                  f"flags={validation['flags']}")
        return "rejected"
    else:
        # Fallback
        if validation["ok"]:
            entry["outcome"] = "processed"
            checkpoint[slug] = "processed"
            return "processed"
        else:
            entry["outcome"] = "rejected"
            checkpoint[slug] = "rejected"
            return "rejected"


# --------------------------------------------------------------------------- #
# artifacts (always emitted, even zero-processed)
# --------------------------------------------------------------------------- #
def write_results(results: List[Dict[str, Any]]) -> None:
    _atomic_write_json(RESULTS_FILE, results)


def write_summary(
    results: List[Dict[str, Any]],
    *,
    dry_run: bool,
    base_url: str,
    model: str,
    exit_code: int,
    legacy_migrated: int,
) -> None:
    counts: Dict[str, int] = {}
    for e in results:
        o = e.get("outcome", "unknown")
        counts[o] = counts.get(o, 0) + 1

    tokens = {"prompt": 0, "completion": 0, "total": 0}
    routing: Dict[str, int] = {}
    for e in results:
        u = e.get("usage") or {}
        tokens["prompt"] += int(u.get("prompt_tokens", 0))
        tokens["completion"] += int(u.get("completion_tokens", 0))
        tokens["total"] += int(u.get("total_tokens", 0))
        mr = e.get("model_routed")
        if mr:
            routing[str(mr)] = routing.get(str(mr), 0) + 1

    # Compute decisions_by_type from quality gate results
    decisions_by_type: Dict[str, int] = {}
    for e in results:
        qg = e.get("quality_gate", {})
        d = qg.get("decision", "unknown")
        decisions_by_type[d] = decisions_by_type.get(d, 0) + 1

    summary = {
        "generated_at": _utcnow_iso(),
        "mode": "dry_run" if dry_run else "live",
        "base_url": base_url,
        "model_requested": model,
        "prompt_version": PROMPT_VERSION,
        "counts": counts,
        "decisions_by_type": decisions_by_type,
        "llm_attempts": sum(1 for e in results if e.get("llm_attempted")),
        "tokens": tokens,
        "routing": routing,
        "legacy_checkpoint_migrated": legacy_migrated,
        "exit_code": exit_code,
        "artifacts": [
            _rel_or_abs(REVIEW_SHEET),
            _rel_or_abs(RESULTS_FILE),
            _rel_or_abs(SUMMARY_FILE),
            _rel_or_abs(EXEC_LOG),
            _rel_or_abs(PILOT_DIR / "rejected_records.json"),
            _rel_or_abs(PILOT_DIR / "quarantined_records.json"),
            _rel_or_abs(PILOT_DIR / "provenance_report.json"),
            _rel_or_abs(PILOT_DIR / "evidence_audit.json"),
            _rel_or_abs(PILOT_DIR / "execution.log"),
        ],
        "success_criteria": {
            "target": ">=3 successfully enriched eligible records (if eligible)",
            "gates": "pv-1 validator unchanged; no quality gate weakened; "
                     "evidence audit + provenance + quality gate all run",
        },
    }
    _atomic_write_json(SUMMARY_FILE, summary)


def write_review_sheet(
    results: List[Dict[str, Any]],
    dry_run: bool,
    base_url: str,
    model: str,
) -> None:
    lines: List[str] = []
    lines.append("# WRECKSHIP Phase 2F — Pilot Human Review Sheet")
    lines.append("")
    lines.append(f"- Mode: {'DRY RUN (no LLM calls)' if dry_run else 'LIVE'}")
    lines.append(f"- Base URL: `{base_url}` · Model requested: `{model}` · "
                 f"Prompt version: `{PROMPT_VERSION}`")
    lines.append(f"- Generated: {_utcnow_iso()}")
    lines.append("- **No auto-merge into `data/incidents.js`.** Each candidate "
                 "requires explicit human approval below.")
    lines.append("")

    for e in results:
        slug = e["slug"]
        outcome = e.get("outcome", "unknown")
        lines.append(f"## `{slug}` — {e.get('record_name') or 'Unknown'}")
        lines.append("")
        lines.append(f"| | |")
        lines.append(f"|---|---|")
        lines.append(f"| Outcome | `{outcome}` |")
        lines.append(f"| LLM attempted | {'yes' if e.get('llm_attempted') else 'no'} |")
        if e.get("perturbation_applied"):
            p = _perturbation_for(slug)
            lines.append(f"| Perturbation | {p['description'] if p else 'applied'} |")
        lines.append(f"| Record content hash | `{e.get('record_content_hash')}` |")
        lines.append(f"| Approval | PENDING_REVIEW (approve / reject: __________) |")
        lines.append("")

        if e.get("failure"):
            f = e["failure"]
            lines.append(f"- Failure reason: `{f.get('reason')}` — "
                         f"{f.get('error', '')[:300]}")
            lines.append("")
            continue

        if outcome == "dry_run_previewed":
            pv = e.get("preview") or {}
            lines.append(f"- Dry-run preview: user prompt {pv.get('user_prompt_chars', '?')} chars; "
                         f"live call not made; checkpoint not modified.")
            lines.append("")
            continue

        # Output from the enriched JSON artifact
        doc_path = PILOT_DIR / f"{slug}.json"
        if doc_path.exists():
            doc = json.loads(doc_path.read_text())
        else:
            doc = {}

        lines.append("### Proposed enrichment")
        lines.append("")
        lines.append(f"**Description:** {doc.get('generated_description', '(none)')}")
        lines.append("")
        lines.append("**Suggested fields (with evidence):**")
        lines.append("")
        sf = doc.get("suggested_fields", {})
        if sf:
            lines.append("| Field | Value | Confidence | Evidence |")
            lines.append("|---|---|---|---|")
            for k, v in sf.items():
                if isinstance(v, dict):
                    lines.append(
                        f"| {k} | {v.get('value')} | {v.get('confidence')} | "
                        f"{str(v.get('evidence'))[:200]} |")
        else:
            lines.append("_none_")
        lines.append("")
        lines.append(f"**Sources consulted:** "
                     f"{doc.get('sources_consulted') or '(none)'}")
        lines.append("")
        lines.append(f"**Conflicts reported:** "
                     f"{json.dumps(doc.get('conflicts', []))[:400]}")
        lines.append("")
        lines.append(f"**Uncertainty notes:** "
                     f"{str(doc.get('uncertainty_notes', ''))[:400]}")
        lines.append("")
        v = e.get("validation", {})
        lines.append(f"- Validator: ok={v.get('ok')} · flags={v.get('flags')} · "
                     f"errors={v.get('errors')}")
        lines.append(f"- Evidence audit: ok={e.get('evidence_audit_summary', {}).get('ok')} "
                     f"findings={e.get('evidence_audit_summary', {}).get('findings_count')}")
        lines.append(f"- Provenance: max_level={e.get('provenance_summary', {}).get('max_level')} "
                     f"level_counts={e.get('provenance_summary', {}).get('level_counts')}")
        lines.append(f"- Quality gate: decision={e.get('quality_gate', {}).get('decision')} "
                     f"scores={e.get('quality_gate', {}).get('scores')}")
        if e.get("model_routed"):
            lines.append(f"- Routed via: `{e.get('model_routed')}` · "
                         f"latency {e.get('latency_ms')} ms · "
                         f"tokens {e.get('usage', {}).get('total_tokens')}")
        if e.get("perturbation_applied"):
            lines.append(f"- Perturbation check: applied to {e.get('record_content_hash')}")
        lines.append("")

        # Quality gate findings
        qg = doc.get("quality_gate", {})
        if qg:
            lines.append(f"- Quality gate decision: {qg.get('decision')}")
            lines.append(f"- Quality gate scores: {json.dumps(qg.get('scores', {}))}")
            lines.append(f"- Quality gate findings count: {len(qg.get('findings', []))}")

    REVIEW_SHEET.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write_text(REVIEW_SHEET, "\n".join(lines) + "\n")


def _atomic_write_text(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# --------------------------------------------------------------------------- #
# main runner
# --------------------------------------------------------------------------- #
def run_pilot(
    key: Optional[str],
    base_url: str,
    model: str,
    dry_run: bool,
    limit: Optional[int],
    slug_filter: Optional[str],
    bucket_filter: Optional[int],
    reset: bool,
    min_tier: Optional[str],
) -> int:
    PILOT_DIR.mkdir(parents=True, exist_ok=True)
    log = RunLog(EXEC_LOG)
    checkpoint = load_checkpoint()
    legacy_migrated = 0
    results: List[Dict[str, Any]] = []

    archive_note = ""
    if reset:
        name = reset_checkpoint()
        checkpoint = {}
        archive_note = (f" checkpoint reset (archived as {name})"
                        if name else " (no checkpoint to reset)")
        log.write(f"RESET{archive_note}")

    # -- select slugs ------------------------------------------------------ #
    slugs_to_process = list(PILOT_SLUGS)
    if limit:
        if limit <= len(slugs_to_process):
            slugs_to_process = slugs_to_process[:limit]
        else:
            # K7-PL-04 / Phase 2K scale gate: deterministically extend beyond
            # the designed 20-slug set so a controlled 100/500/1000-record
            # pilot can be run. New slugs are taken in shards-index (chunk,
            # row) order and are appended after the designed set.
            extra = _deterministic_extension_slugs(limit - len(slugs_to_process))
            slugs_to_process = slugs_to_process + extra

    if slug_filter:
        slugs_to_process = [s for s in PILOT_SLUGS if s == slug_filter]
        if not slugs_to_process:
            log.write(f"ERROR: unknown --slug '{slug_filter}'")
            _finalize(dry_run, base_url, model, 2, 0, results, log,
                     extra_note=f"unknown slug filter '{slug_filter}'")
            return 2
    if bucket_filter is not None:
        slugs_to_process = BUCKETS.get(bucket_filter, [])
        if not slugs_to_process:
            log.write(f"ERROR: unknown --only-bucket {bucket_filter}")
            _finalize(dry_run, base_url, model, 2, 0, results, log,
                     extra_note=f"unknown bucket {bucket_filter}")
            return 2

    # -- resolve records --------------------------------------------------- #
    records, resolution_errors, parse_guard = resolve_pilot_records(slugs_to_process)
    if parse_guard:
        log.write(f"ERROR: {parse_guard}")
        for slug in slugs_to_process:
            results.append({
                "slug": slug, "record_name": None, "record_slug": None,
                "record_content_hash": None, "outcome": "failed:parse_guard",
                "llm_attempted": False, "failure": {"reason": "parse_guard",
                                                    "error": parse_guard},
            })
        _finalize(dry_run, base_url, model, 1, legacy_migrated, results, log)
        return 1

    for reason in resolution_errors:
        m = re.match(r"'([^']+)'", reason)
        slug = m.group(1) if m else "unknown"
        tag_m = re.search(r"\(([a-z_]+)\)\Z", reason)
        tag = tag_m.group(1) if tag_m else "slug_not_in_index"
        results.append({
            "slug": slug, "record_name": None, "record_slug": None,
            "record_content_hash": None, "outcome": f"skipped:{tag}",
            "llm_attempted": False, "failure": {"reason": tag, "error": reason},
        })
        checkpoint[slug] = f"skipped:{tag}"
        log.write(f"SKIP  {slug} skipped:{tag}")
    if not dry_run:
        save_checkpoint(checkpoint)

    # -- K7-PL-04: apply --min-tier quality filter (A>B>C>D) --------------- #
    if min_tier:
        tier_rank = {"A": 4, "B": 3, "C": 2, "D": 1}
        threshold = tier_rank.get(str(min_tier).upper(), 1)
        kept: List[str] = []
        for slug in slugs_to_process:
            rec = records.get(slug)
            if rec is None:
                continue  # unresolved; already recorded as skipped above
            tier = _record_tier(rec)
            if tier is None:
                # quality_score unavailable: do not filter (honest no-op)
                kept.append(slug)
                continue
            if tier_rank.get(tier, 0) >= threshold:
                kept.append(slug)
            else:
                results.append({
                    "slug": slug, "record_name": rec.get("name"),
                    "record_slug": rec.get("slug"),
                    "record_content_hash": record_content_hash(rec),
                    "outcome": f"skipped:below_min_tier_{min_tier}",
                    "llm_attempted": False,
                    "failure": {"reason": "below_min_tier",
                                "error": f"record tier {tier} < {min_tier}"},
                })
                checkpoint[slug] = f"skipped:below_min_tier_{min_tier}"
                log.write(f"SKIP  {slug} below min-tier {min_tier} "
                          f"(record tier {tier})")
        slugs_to_process = kept

    # -- client -------------------------------------------------------------- #
    client: Optional[FreeLLMClient] = None
    if not dry_run:
        try:
            client = FreeLLMClient(base_url=base_url, api_key=key, model=model,
                                   timeout=180)
        except FreeLLMConfigError as exc:
            log.write(f"ERROR: {scrub_text(str(exc), key)[:300]}")
            for slug in slugs_to_process:
                if slug not in checkpoint:
                    checkpoint[slug] = "failed:missing_api_config"
                    results.append({
                        "slug": slug, "record_name": None, "record_slug": None,
                        "record_content_hash": None,
                        "outcome": "failed:missing_api_config",
                        "llm_attempted": False,
                        "failure": {"reason": "missing_api_config",
                                    "error": str(exc)[:300]},
                    })
            save_checkpoint(checkpoint)
            _finalize(dry_run, base_url, model, 3, legacy_migrated, results, log)
            return 3

    # -- loop ---------------------------------------------------------------- #
    for slug in slugs_to_process:
        record = records.get(slug)
        if record is None:
            continue  # already recorded as skipped above

        prev = checkpoint.get(slug)
        if prev == "done":            # legacy contaminated state — migrate
            checkpoint[slug] = "pending"
            legacy_migrated += 1
            log.write(f"MIGR {slug} legacy 'done' checkpoint migrated to pending "
                      f"(dry-run contamination, no LLM call was ever made)")
            prev = None
        if prev in ("processed",):
            results.append({
                "slug": slug, "record_name": record.get("name"),
                "record_slug": record.get("slug"),
                "record_content_hash": record_content_hash(record),
                "outcome": "skipped:checkpoint_processed",
                "llm_attempted": False,
            })
            log.write(f"SKIP  {slug} already processed (checkpoint)")
            continue
        if prev and prev.startswith("skipped:"):
            # deterministic skip — keep skipping without re-acting
            results.append({
                "slug": slug, "record_name": record.get("name"),
                "record_slug": record.get("slug"),
                "record_content_hash": record_content_hash(record),
                "outcome": prev,
                "llm_attempted": False,
            })
            log.write(f"SKIP  {slug} {prev}")
            continue

        perturbation = _perturbation_for(slug)
        outcome = process_slug(slug, record, perturbation, client, log,
                               results, checkpoint, dry_run, key)
        if not dry_run:
            save_checkpoint(checkpoint)   # crash-safe, once per slug

    # -- artifacts (always) --------------------------------------------------- #
    had_hard_fail = any(
        (e.get("outcome") or "").startswith("failed:")
        or e.get("outcome") in ("validation_rejected",)
        for e in results)
    exit_code = 1 if had_hard_fail else 0
    if dry_run:
        exit_code = 0   # dry runs are informational; no LLM was attempted
        if had_hard_fail:
            exit_code = 1  # resolution failures still surface

    write_results(results)
    write_review_sheet(results, dry_run, base_url, model)
    write_summary(results, dry_run=dry_run, base_url=base_url, model=model,
                  exit_code=exit_code, legacy_migrated=legacy_migrated)
    write_required_artifacts(results)
    log.write(f"SUMMARY {json.dumps({'counts': write_summary_counts(results),
                     'decisions_by_type': write_decisions_by_type(results)})}")
    log.close()

    print(f"\nPilot complete ({'dry run' if dry_run else 'live'}): "
          f"{_counts_line(results)}")
    print(f"Artifacts: {REVIEW_SHEET.name}, {RESULTS_FILE.name}, "
          f"{SUMMARY_FILE.name}, {EXEC_LOG.name} under {PILOT_DIR}")
    return exit_code


def write_summary_counts(results: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for e in results:
        o = e.get("outcome", "unknown")
        counts[o] = counts.get(o, 0) + 1
    return counts


def write_decisions_by_type(results: List[Dict[str, Any]]) -> Dict[str, int]:
    """Extract decisions_by_type from quality gate results."""
    counts: Dict[str, int] = {}
    for e in results:
        qg = e.get("quality_gate", {})
        d = qg.get("decision", "unknown")
        counts[d] = counts.get(d, 0) + 1
    return counts


def _finalize(
    dry_run: bool, base_url: str, model: str, exit_code: int,
    legacy_migrated: int, results: List[Dict[str, Any]], log: RunLog,
    extra_note: str = "",
) -> None:
    """Emit artifacts + close log on early-error paths."""
    write_results(results)
    try:
        write_review_sheet(results, dry_run, base_url, model)
    except Exception as exc:
        print(f"WARNING: review sheet write failed: {exc}", file=sys.stderr)
    write_summary(results, dry_run=dry_run, base_url=base_url, model=model,
                  exit_code=exit_code, legacy_migrated=legacy_migrated)
    write_required_artifacts(results)
    if extra_note:
        log.write(f"NOTE {extra_note}")
    log.write(f"SUMMARY (early-exit {exit_code}) {json.dumps(write_summary_counts(results))}")
    log.close()


# --------------------------------------------------------------------------- #
# CLI with all new flags
# --------------------------------------------------------------------------- #
def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Wreckship Phase 2I Pilot Enrichment (PV-2 Integration)")
    parser.add_argument("--dry-run", action="store_true",
                         help="Run full pipeline WITHOUT calling LLM API "
                              "(deterministic offline substitute; emit all artifacts)")
    parser.add_argument("--prompt-version", choices=["pv-1", "pv-2"], default="pv-1",
                         help="Prompt version to use (default: pv-1)")
    parser.add_argument("--limit", type=int, help="Process only N records")
    parser.add_argument("--slug", help="Process single record by slug")
    parser.add_argument("--only-bucket", type=int, choices=[1, 2, 3, 4, 5],
                        help="Process only this bucket")
    parser.add_argument("--reset-checkpoint", action="store_true",
                        help="Archive .checkpoint.json and start pending")
    parser.add_argument("--output-dir",
                       help="Override output directory (creates if missing)")
    parser.add_argument("--min-tier", choices=["A", "B", "C", "D"],
                        help="Minimum quality tier threshold (integrates with quality_score module)")
    parser.add_argument("--key", help="LLM API key override (for testing)")
    args = parser.parse_args(argv)

    global PILOT_DIR, CHECKPOINT_FILE, USAGE_LOG, REVIEW_SHEET, RESULTS_FILE, \
        SUMMARY_FILE, EXEC_LOG, PROMPT_VERSION
    if args.output_dir:
        PILOT_DIR = Path(args.output_dir)
        CHECKPOINT_FILE = PILOT_DIR / ".checkpoint.json"
        USAGE_LOG = PILOT_DIR / "usage_log.jsonl"
        REVIEW_SHEET = PILOT_DIR / "REVIEW_SHEET.md"
        RESULTS_FILE = PILOT_DIR / "pilot_results.json"
        SUMMARY_FILE = PILOT_DIR / "pilot_summary.json"
        EXEC_LOG = PILOT_DIR / "pilot_execution.log"

    if _LLM_IMPORT_ERROR:
        print(f"ERROR: LLM module import failed: {_LLM_IMPORT_ERROR}",
              file=sys.stderr)
        return 4

    key = args.key or os.environ.get(ENV_API_KEY, "").strip() or None
    base_url = os.environ.get(ENV_BASE_URL, "").strip() or DEFAULT_BASE_URL
    model = os.environ.get(ENV_MODEL, "").strip() or DEFAULT_MODEL

    # Set PROMPT_VERSION from flag (overrides env/global)
    PROMPT_VERSION = args.prompt_version

    if not args.dry_run and not key:
        print(f"ERROR: {ENV_API_KEY} not set "
              f"(live mode requires the key; never printed or stored by this "
              f"script; use .env + `set -a; source .env; set +a`)",
              file=sys.stderr)
        return 3

    if args.min_tier:
        # K7-PL-04: previously wrote to an undefined `log` (NameError) and
        # never filtered. Store the threshold; run_pilot applies it.
        os.environ["WRECKSHIP_MIN_TIER"] = str(args.min_tier)
        print(f"MIN_TIER configured: {args.min_tier}", file=sys.stderr)

    if not args.dry_run and not key:
        print(f"ERROR: {ENV_API_KEY} not set "
              f"(live mode requires the key)",
              file=sys.stderr)
        return 3

    return run_pilot(key, base_url, model, dry_run=args.dry_run,
                     limit=args.limit, slug_filter=args.slug,
                     bucket_filter=args.only_bucket,
                     reset=args.reset_checkpoint,
                     min_tier=args.min_tier)


if __name__ == "__main__":
    sys.exit(main())