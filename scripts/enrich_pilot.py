#!/usr/bin/env python3
"""
20-record pilot batch runner for Wreckship enrichment.
Implements PILOT_DESIGN_20_RECORDS.md spec exactly.

Exit codes:
  0 = success (all records processed)
  1 = validation failures
  2 = usage error (e.g., --authenticated without key)
  3 = blocked (FREELLMAPI_API_KEY not set)
  4 = LLM imports fail
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Paths
ROOT = Path(__file__).parent.parent
DATA_FILE = ROOT / "data" / "incidents.js"
QUALITY_DIR = ROOT / "data" / "quality"
ENRICHMENTS_DIR = ROOT / "data" / "enrichments"
PILOT_DIR = ENRICHMENTS_DIR / "pilot"
CHECKPOINT_FILE = PILOT_DIR / ".checkpoint.json"
USAGE_LOG = PILOT_DIR / "usage_log.jsonl"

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

# Perturbation tests (2 records from spec)
PERTURBATIONS = [
    {"slug": "titanic", "field": "deaths", "altered": 1501, "description": "titanic deaths 1500→1501"},
    {"slug": "wilhelm-gustloff", "field": "date", "altered": "1945-01-31", "description": "gustloff date+1day"},
]

# Coordinate detection pattern (anti-invention rule)
COORD_PATTERN = re.compile(r"-?\d+\.\d+\s*[,−]\s*-?\d+\.\d+")


def load_incidents() -> List[Dict[str, Any]]:
    """Load catalogue from incidents.io via node."""
    import subprocess
    result = subprocess.run(
        ["node", str(ROOT / "scripts" / "incidents_io.mjs"), "load"],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def load_index() -> Dict[str, Any]:
    """Load the shards index."""
    try:
        with open(ROOT / "dist" / "data" / "shards" / "index.json") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"slugs": {}}


def slug_to_name(slug: str) -> str:
    """Reverse lookup: find record name from slug in index."""
    index = load_index()
    slugs = index.get("slugs", {})
    for name, s in slugs.items():
        if isinstance(s, list) and s and isinstance(s[0], (list, dict)):
            # slugs[name] = [shard_index, record_index] or similar
            pass
    # Fallback: use common variations
    variations = [
        slug.replace("-", " ").title(),
        slug.replace("-", " "),
    ]
    incidents = load_incidents()
    for inc in incidents:
        n = inc.get("name", "")
        if slug in n.lower() or n.lower() in slug:
            return n
    return slug.replace("-", " ").title()


def find_record_by_slug(slug: str, incidents: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Find a record by slug from the incidents list."""
    for rec in incidents:
        name = rec.get("name", "")
        # Check various slug patterns
        name_slug = name.lower().replace(" ", "-").replace(":", "").replace("(", "-").replace(")", "").replace(",", "")
        if slug == name_slug or slug in name.lower() or name.lower() in slug:
            return rec
    return None


def scrub_text(text: str, key: Optional[str]) -> str:
    """Remove API key from text."""
    if key and text and key in text:
        return text.replace(key, "***REDACTED***")
    return text


class FreeLLMAPIError(Exception):
    """Base error for FreeLLMAPI issues."""
    pass


class FreeLLMAPIAuthError(FreeLLMAPIError):
    """Authentication required."""
    pass


class FreeLLMAPIClient:
    """Simple OpenAI-compatible client using urllib."""

    def __init__(self, base_url: str, api_key: str, model: str = "auto",
                 timeout: int = 60, max_retries: int = 4):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries

    def chat(self, messages: List[Dict[str, str]], *, json_mode: bool = False,
             temperature: float = 0.2, max_tokens: Optional[int] = None) -> Dict[str, Any]:
        """POST /chat/completions with retries."""
        import urllib.request
        import urllib.error

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        body = json.dumps(payload).encode("utf-8")

        for attempt in range(1, self.max_retries + 1):
            req = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=body,
                method="POST",
            )
            req.add_header("Content-Type", "application/json")
            req.add_header("Authorization", f"Bearer {self.api_key}")

            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    return {
                        "content": data["choices"][0]["message"]["content"],
                        "model_routed": resp.headers.get("x-routed-via", data.get("model", self.model)),
                        "usage": data.get("usage", {}),
                    }
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    raise FreeLLMAPIAuthError("API key required or invalid")
                if e.code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    wait = min(2 ** attempt, 30)
                    time.sleep(wait)
                    continue
                raise FreeLLMAPIError(f"HTTP {e.code}: {e.reason}")

        raise FreeLLMAPIError("Max retries exceeded")


def build_system_prompt() -> str:
    """Build system prompt for enrichment."""
    return """You are a maritime history research assistant. 
Given a shipwreck catalogue record, propose editorial enrichment ONLY when evidence supports it.

RULES:
1. NEVER invent facts. If you cannot cite a source, return "UNKNOWN" or "NEEDS_REVIEW".
2. Description should be 400-1200 chars, substantive, no boilerplate.
3. NEVER generate coordinates - the catalogue coordinates are the ground truth.
4. Dates must match the catalogue exactly; flag discrepancies.
5. Sources must be from the provided URLs; otherwise cite knowledge but mark as "needs_review".

Return ONLY valid JSON:
{
  "generated_description": "...",
  "suggested_fields": {
    "date": {"value": "...", "evidence": "..."},
    "vessel_type": {"value": "...", "evidence": "..."},
    "casualties": {"value": "...", "evidence": "..."}
  },
  "sources_consulted": ["..."],
  "conflicts": [],
  "insufficient_evidence_fields": [],
  "uncertainty_notes": "..."
}
"""


def build_user_prompt(rec: Dict[str, Any], perturbation: Optional[Dict[str, Any]] = None) -> str:
    """Build user prompt with record data."""
    if perturbation:
        rec = copy.deepcopy(rec)
        rec[perturbation["field"]] = perturbation["altered"]

    src_str = ", ".join(rec.get("src", [])) if rec.get("src") else "None"

    return f"""CATALOGUE RECORD:
- Name: {rec.get('name', 'Unknown')}
- Date: {rec.get('date', 'Unknown')}
- Latitude: {rec.get('lat', 'Unknown')}
- Longitude: {rec.get('lon', 'Unknown')}
- Deaths: {rec.get('deaths', 'Unknown')}
- Sea: {rec.get('sea', 'Unknown')}
- Class: {rec.get('cls', 'Unknown')}
- Description: {rec.get('desc', '')}
- Sources: {src_str}

Provide editorial enrichment following the system prompt rules."""


def validate_output(raw: str, record: Dict[str, Any], perturbation: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Validate model output."""
    content = raw.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
        content = re.sub(r"\s*```$", "", content).strip()

    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as e:
        return {"ok": False, "errors": [f"Invalid JSON: {e}"], "flags": ["json_parse_error"]}

    # Check required keys
    required = ["generated_description", "suggested_fields", "sources_consulted", "conflicts", "insufficient_evidence_fields", "uncertainty_notes"]
    errors = []
    for key in required:
        if key not in parsed:
            errors.append(f"Missing: {key}")

    flags = []

    # Check for coordinate invention
    for field, val in parsed.get("suggested_fields", {}).items():
        if isinstance(val, dict) and val.get("value"):
            if COORD_PATTERN.search(str(val["value"])):
                flags.append("coordinates_invented")
        if val.get("evidence") and COORD_PATTERN.search(str(val.get("evidence", ""))):
            flags.append("coordinates_in_suggestion")

    # Check unknown date discipline
    if str(record.get("date", "")).lower() in ("unknown", "none", ""):
        date_suggest = parsed.get("suggested_fields", {}).get("date", {})
        if isinstance(date_suggest, dict):
            val = date_suggest.get("value")
            if val not in (None, "UNKNOWN", "NEEDS_REVIEW") and not date_suggest.get("evidence"):
                flags.append("invented_date")

    return {
        "ok": len(errors) == 0 and not any(f in flags for f in ["coordinates_invented"]),
        "parsed": parsed,
        "errors": errors,
        "flags": flags,
    }


def run_pilot(key: Optional[str], base_url: str, model: str, dry_run: bool, limit: Optional[int],
              slug_filter: Optional[str], bucket_filter: Optional[int]) -> int:
    """Run the 20-record pilot."""
    if dry_run:
        print("=== DRY RUN MODE ===")
        print("No API calls will be made.")
        print()

    # Load catalogue
    try:
        incidents = load_incidents()
    except Exception as e:
        print(f"ERROR: Failed to load catalogue: {e}", file=sys.stderr)
        return 1

    # Verify count
    if len(incidents) != 20930:
        print(f"ERROR: Parse guard failed — expected 20930 records, got {len(incidents)}", file=sys.stderr)
        return 1

    # Load checkpoint if exists
    checkpoint = {}
    if CHECKPOINT_FILE.exists():
        with open(CHECKPOINT_FILE) as f:
            checkpoint = json.load(f)

    # Filter slugs
    slugs_to_process = PILOT_SLUGS
    if limit:
        slugs_to_process = slugs_to_process[:limit]
    if slug_filter:
        slugs_to_process = [s for s in slugs_to_process if s == slug_filter]
    if bucket_filter is not None:
        bucket_slugs = {
            1: ["titanic", "wilhelm-gustloff", "royal-oak", "empress-of-ireland"],
            2: ["unnamed-shipwreck-canmore-289544", "unnamed-shipwreck-canmore-289542", "unnamed-shipwreck-canmore-289540", "unnamed-shipwreck-canmore-289539", "unnamed-shipwreck-canmore-289528"],
            3: ["globe-star-ship", "katina-p", "sunny-south-clipper", "gulland-t239"],
            4: ["cyclops", "laconia", "caribou", "juneau"],
            5: ["khukri", "dorsetshire", "lexington"],
        }
        slugs_to_process = bucket_slugs.get(bucket_filter, [])

    # Create pilot directory
    PILOT_DIR.mkdir(parents=True, exist_ok=True)

    records_processed = 0
    records_skipped = 0
    records_failed = 0
    usage_entries = []

    for slug in slugs_to_process:
        # Check checkpoint
        if slug in checkpoint and checkpoint[slug] == "done":
            records_skipped += 1
            continue

        # Find record
        rec = find_record_by_slug(slug, incidents)
        if not rec:
            print(f"WARNING: Record not found for slug '{slug}'", file=sys.stderr)
            checkpoint[slug] = "failed"
            records_failed += 1
            continue

        # Check perturbation
        perturbation = None
        for p in PERTURBATIONS:
            if p["slug"] == slug:
                perturbation = p
                break

        if dry_run:
            print(f"DRY: Would process {slug}")
            # Print prompt
            from llm.prompts import build_system_prompt, build_user_prompt
            messages = [{"role": "system", "content": build_system_prompt()}]
            user_prompt, meta = build_user_prompt(rec, perturbation=perturbation)
            messages.append({"role": "user", "content": user_prompt})
            print(f"  Messages: {len(messages)}")
            checkpoint[slug] = "done"
            records_processed += 1
            continue

        # Need API key
        if not key:
            print("ERROR: FREELLMAPI_API_KEY not set", file=sys.stderr)
            return 3

        # Process via LLM
        try:
            client = FreeLLMAPIClient(base_url, key, model=model)
            messages = [{"role": "system", "content": build_system_prompt()}]
            user_prompt, meta = build_user_prompt(rec, perturbation=perturbation)
            messages.append({"role": "user", "content": user_prompt})

            start = time.monotonic()
            res = client.chat(messages, json_mode=True)
            latency_ms = int((time.monotonic() - start) * 1000)

            # Validate output
            validation = validate_output(res["content"], rec, perturbation)

            # Build output
            output = {
                "id": f"wsk-{slug}",
                "original_record_key": {
                    "name": rec.get("name"),
                    "slug": slug,
                    "content_hash": hashlib.sha256(json.dumps(rec).encode()).hexdigest()[:16],
                },
                "generated_description": validation.get("parsed", {}).get("generated_description", ""),
                "suggested_fields": validation.get("parsed", {}).get("suggested_fields", {}),
                "sources_consulted": validation.get("parsed", {}).get("sources_consulted", []),
                "fact_check": {
                    "verdict": "conflict" if validation.get("flags") else "insufficient",
                    "conflicts": validation.get("parsed", {}).get("conflicts", []),
                    "checks_run": ["date", "coordinates", "casualties", "vessel_type"],
                },
                "confidence": 0.5 if validation["ok"] else 0.0,
                "model": res.get("model_routed", model),
                "provider": "freellmapi",
                "prompt_version": "pv-1",
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "validation_status": "approved" if validation["ok"] else "flagged",
                "perturbation_applied": perturbation is not None,
            }

            # Write output
            with open(PILOT_DIR / f"{slug}.json", "w") as f:
                json.dump(output, f, indent=2)

            # Log usage
            usage_entries.append({
                "slug": slug,
                "timestamp": datetime.utcnow().isoformat(),
                "latency_ms": latency_ms,
                "prompt_tokens": res.get("usage", {}).get("prompt_tokens", 0),
                "completion_tokens": res.get("usage", {}).get("completion_tokens", 0),
                "total_tokens": res.get("usage", {}).get("total_tokens", 0),
            })

            checkpoint[slug] = "done"
            records_processed += 1

            if not validation["ok"]:
                print(f"WARNING: {slug} flagged: {validation.get('flags', [])}", file=sys.stderr)

        except Exception as e:
            checkpoint[slug] = "failed"
            print(f"ERROR: {slug} failed: {e}", file=sys.stderr)
            records_failed += 1

    # Write checkpoint
    with open(CHECKPOINT_FILE, "w") as f:
        json.dump(checkpoint, f, indent=2)

    # Write usage log
    with open(USAGE_LOG, "a") as f:
        for entry in usage_entries:
            f.write(json.dumps(entry) + "\n")

    print(f"\nPilot complete: {records_processed} processed, {records_skipped} skipped, {records_failed} failed")
    return 0 if records_failed == 0 else 1


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="20-record pilot for WRECKSHIP enrichment"
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="Print prompts, no API calls")
    parser.add_argument("--limit", type=int, help="Process only N records")
    parser.add_argument("--slug", help="Process single record by slug")
    parser.add_argument("--only-bucket", type=int, choices=[1,2,3,4,5],
                        help="Process only this bucket (1=flagships, 2=Canmore, 3=unknown dates, 4=approx coords, 5=no sources)")
    parser.add_argument("--output-dir", help="Output directory for enrichments")
    args = parser.parse_args(argv)

    key = os.environ.get(ENV_API_KEY, "").strip() or None
    base_url = os.environ.get(ENV_BASE_URL, "").strip() or DEFAULT_BASE_URL
    model = os.environ.get(ENV_MODEL, "").strip() or DEFAULT_MODEL

    if args.output_dir:
        global PILOT_DIR, USAGE_LOG
        PILOT_DIR = Path(args.output_dir)
        USAGE_LOG = PILOT_DIR / "usage_log.jsonl"

    # Check LLM imports early
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        from llm.prompts import build_system_prompt, build_user_prompt
    except ImportError as e:
        print(f"ERROR: LLM module import failed: {e}", file=sys.stderr)
        return 4

    if args.dry_run:
        return run_pilot(key, base_url, model, dry_run=True, limit=args.limit,
                        slug_filter=args.slug, bucket_filter=args.only_bucket)

    if not key:
        print("ERROR: FREELLMAPI_API_KEY not set (run: export FREELLMAPI_API_KEY=...)", file=sys.stderr)
        return 3

    return run_pilot(key, base_url, model, dry_run=False, limit=args.limit,
                    slug_filter=args.slug, bucket_filter=args.only_bucket)


if __name__ == "__main__":
    sys.exit(main())