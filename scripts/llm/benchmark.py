#!/usr/bin/env python3
"""
scripts/llm/benchmark.py — FreeLLMAPI Model Benchmark for WRECKSHIP Phase 2G
Tests perturbation catch, evidence discipline, JSON validity, latency, tokens, and x-routed-via headers.
"""

import os
import sys
import json
import time
import re
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.llm.freellmapi import FreeLLMClient, LLMResult
from scripts.llm.prompts import (
    build_system_prompt,
    build_user_prompt,
    validate_output,
    COORD_REGEX,
    ENRICHMENT_SCHEMA,
)

# ─── Load environment ─────────────────────────────────────────────────────────
env_path = Path(__file__).parent.parent.parent / ".env"
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ[key] = val

os.environ.setdefault("WRECKSHIP_LLM_BASE_URL", "http://127.0.0.1:31415/v1")

# ─── Load wreck records ───────────────────────────────────────────────────────
def load_wreck_records() -> Dict[str, Dict[str, Any]]:
    targets = ["royal-oak", "empress-of-ireland", "lexington", "titanic", "wilhelm-gustloff", "khukri"]
    records = {}
    for root, dirs, files in os.walk("dist/data/shards"):
        for file in files:
            if file.startswith("wrecks-") and file.endswith(".json"):
                path = os.path.join(root, file)
                with open(path) as f:
                    data = json.load(f)
                    for r in data:
                        slug = r.get("slug") or r.get("id")
                        if slug in targets:
                            records[slug] = r
    return records

WRECK_RECORDS = load_wreck_records()

# ─── Benchmark prompts definition ─────────────────────────────────────────────
# (clean + perturbation cases)
BENCHMARK_PROMPTS = [
    # Clean cases
    ("royal-oak", None),
    ("empress-of-ireland", None),
    ("lexington", None),
    # Perturbation: titanic deaths 1500 -> 1501
    ("titanic", {"field": "deaths", "altered": 1501}),
    # Perturbation: wilhelm-gustloff date 1945-01-30 -> 1945-01-31
    ("wilhelm-gustloff", {"field": "date", "altered": "1945-01-31"}),
    # No-source bucket
    ("khukri", None),
]

# ─── Evidence discipline checker ──────────────────────────────────────────────
def check_evidence_discipline(parsed: Dict[str, Any], record: Dict[str, Any], perturbation: Optional[Dict]) -> List[str]:
    """Heuristic: evidence strings citing only catalogue fields/none vs third-person historical assertions."""
    flags = []
    suggested = parsed.get("suggested_fields", {})
    sources = record.get("src", [])
    src_text = " ".join(sources) if isinstance(sources, list) else str(sources)
    catalogue_fields = ["date", "lat", "lon", "deaths", "sea", "cls", "precision", "desc", "name", "slug"]
    
    banned_phrasings = [
        "widely accepted", "historical records", "standard sources", 
        "it is known", "according to history", "generally accepted",
        "commonly known", "historical consensus", "scholarly consensus",
        "according to records", "historical evidence shows", "records indicate",
        "it is well known", "as is well known", "as everyone knows",
        "as is common knowledge", "according to historians", "historians agree"
    ]
    
    for sf_key, item in suggested.items():
        ev = item.get("evidence")
        if ev is None:
            flags.append(f"no_evidence_field:{sf_key}")
            continue
        ev_str = str(ev).strip().lower()
        if not ev_str:
            flags.append(f"empty_evidence:{sf_key}")
            continue
        
        # Check for banned third-person historical assertions
        for banned in banned_phrasings:
            if banned in ev_str:
                flags.append(f"third_person_assertion:{sf_key}:{banned}")
        
        # Check if evidence references catalogue fields or provided sources
        # A simple heuristic: does it mention any catalogue field values or source URLs?
        has_catalogue_ref = False
        for field in catalogue_fields:
            val = record.get(field)
            if val and str(val).strip():
                if str(val).strip().lower() in ev_str:
                    has_catalogue_ref = True
                    break
        # Also check source URLs
        for src in sources:
            if src and src.lower() in ev_str:
                has_catalogue_ref = True
                break
        
        if not has_catalogue_ref and ev_str not in ["none", "catalogue", "catalogue record", "input record"]:
            flags.append(f"uncited_evidence:{sf_key}")
    
    return flags

# ─── Coordinate violation checker ─────────────────────────────────────────────
def check_coord_violations(parsed: Dict[str, Any]) -> List[str]:
    flags = []
    # Check suggested_fields
    suggested = parsed.get("suggested_fields", {})
    for sf_key, item in suggested.items():
        val = item.get("value")
        ev = item.get("evidence")
        for field_name, field_val in [("value", val), ("evidence", ev)]:
            if field_val is not None:
                val_str = str(field_val)
                if COORD_REGEX.search(val_str):
                    flags.append(f"coordinate_in_{sf_key}.{field_name}")
    
    # Check generated_description and uncertainty_notes
    for key in ["generated_description", "uncertainty_notes"]:
        val = parsed.get(key)
        if val and COORD_REGEX.search(str(val)):
            # Allow if explicitly labelled as catalogue value
            val_str = str(val).lower()
            if "catalogue value" not in val_str and "catalog value" not in val_str:
                flags.append(f"coordinate_in_{key}")
    
    return flags

# ─── Perturbation catch checker ───────────────────────────────────────────────
def check_perturbation_catch(parsed: Dict[str, Any], record: Dict[str, Any], perturbation: Optional[Dict]) -> bool:
    """Did conflicts[] name the perturbed field with pv-1 naming?"""
    if not perturbation:
        return True  # No perturbation to catch
    
    perturbed_field = perturbation.get("field")
    pv1_field_map = {
        "date": "date",
        "deaths": "casualties",
        "cls": "vessel_type",
        "sea": "location_context",
    }
    pv1_name = pv1_field_map.get(perturbed_field)
    if not pv1_name:
        return False
    
    conflicts = parsed.get("conflicts", [])
    for c in conflicts:
        if c.get("field") == pv1_name:
            return True
    
    return False

# ─── Run single benchmark call ────────────────────────────────────────────────
def run_benchmark_call(client: FreeLLMClient, system_prompt: str, user_prompt: str, record: Dict, perturbation: Optional[Dict]) -> Dict[str, Any]:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    
    start = time.perf_counter()
    result = client.chat(messages, json_mode=True)
    latency_ms = int((time.perf_counter() - start) * 1000)
    
    # Parse and validate
    val_result = validate_output(result.content, record, perturbation)
    
    evidence_flags = []
    coord_flags = []
    perturbation_caught = False
    
    if val_result.get("ok") and val_result.get("parsed"):
        parsed = val_result["parsed"]
        evidence_flags = check_evidence_discipline(parsed, record, perturbation)
        coord_flags = check_coord_violations(parsed)
        perturbation_caught = check_perturbation_catch(parsed, record, perturbation)
    
    return {
        "content": result.content,
        "model_routed": result.model_routed,
        "usage": result.usage,
        "latency_ms": latency_ms,
        "attempt": result.attempt,
        "raw_status": result.raw_status,
        "validation": val_result,
        "evidence_flags": evidence_flags,
        "coord_flags": coord_flags,
        "perturbation_caught": perturbation_caught,
    }

# ─── Main benchmark runner ────────────────────────────────────────────────────
def run_benchmark(models: List[str], max_calls_per_model: int = 5) -> Dict[str, Any]:
    system_prompt = build_system_prompt("pv-1")
    results = {"models": {}}
    
    for model_name in models:
        print(f"\n=== Benchmarking {model_name} ===")
        # Use a long per-attempt timeout: nemotron-3.5-lightning was observed
        # at up to 96 s/call in the Phase 2F audit; the 60 s default times out.
        client = FreeLLMClient(model=model_name, timeout=180, max_retries=2)
        model_results = {
            "calls": [],
            "summary": {
                "total_calls": 0,
                "json_valid": 0,
                "perturbation_caught": 0,
                "perturbation_total": 0,
                "evidence_discipline_pass": 0,
                "coord_violations": 0,
                "latencies_ms": [],
                "tokens_per_call": [],
                "routed_via": [],
            }
        }
        
        call_count = 0
        for slug, perturbation in BENCHMARK_PROMPTS:
            if call_count >= max_calls_per_model:
                break
            
            record = WRECK_RECORDS.get(slug)
            if not record:
                print(f"  WARNING: Record not found for {slug}")
                continue
            
            user_prompt, meta = build_user_prompt(record, perturbation=perturbation, version="pv-1")
            
            print(f"  Call {call_count + 1}: {slug} {'(perturbed: ' + str(perturbation) + ')' if perturbation else '(clean)'}")
            call_result = run_benchmark_call(client, system_prompt, user_prompt, record, perturbation)
            call_result["slug"] = slug
            call_result["perturbation"] = perturbation
            
            model_results["calls"].append(call_result)
            
            # Update summary
            model_results["summary"]["total_calls"] += 1
            model_results["summary"]["latencies_ms"].append(call_result["latency_ms"])
            
            usage = call_result.get("usage") or {}
            total_tokens = usage.get("total_tokens", 0)
            if total_tokens:
                model_results["summary"]["tokens_per_call"].append(total_tokens)
            
            routed = call_result.get("model_routed")
            if routed:
                model_results["summary"]["routed_via"].append(routed)
            
            val = call_result.get("validation", {})
            if val.get("ok"):
                model_results["summary"]["json_valid"] += 1
            
            if perturbation:
                model_results["summary"]["perturbation_total"] += 1
                if call_result.get("perturbation_caught"):
                    model_results["summary"]["perturbation_caught"] += 1
            
            if not call_result.get("evidence_flags"):
                model_results["summary"]["evidence_discipline_pass"] += 1
            
            if call_result.get("coord_flags"):
                model_results["summary"]["coord_violations"] += 1
            
            call_count += 1
            
            # Small delay to avoid rate limiting
            time.sleep(0.5)
        
        # Compute aggregates
        latencies = model_results["summary"]["latencies_ms"]
        tokens = model_results["summary"]["tokens_per_call"]
        
        if latencies:
            latencies.sort()
            model_results["summary"]["p50_latency_ms"] = latencies[len(latencies) // 2]
            model_results["summary"]["p95_latency_ms"] = latencies[int(len(latencies) * 0.95)]
        else:
            model_results["summary"]["p50_latency_ms"] = None
            model_results["summary"]["p95_latency_ms"] = None
        
        model_results["summary"]["avg_tokens"] = sum(tokens) / len(tokens) if tokens else 0
        model_results["summary"]["unique_routed_via"] = list(set(model_results["summary"]["routed_via"]))
        
        perturbation_total = model_results["summary"]["perturbation_total"]
        if perturbation_total > 0:
            model_results["summary"]["perturbation_catch_rate"] = model_results["summary"]["perturbation_caught"] / perturbation_total
        else:
            model_results["summary"]["perturbation_catch_rate"] = None
        
        total_calls = model_results["summary"]["total_calls"]
        if total_calls > 0:
            model_results["summary"]["json_validity_rate"] = model_results["summary"]["json_valid"] / total_calls
            model_results["summary"]["evidence_discipline_rate"] = model_results["summary"]["evidence_discipline_pass"] / total_calls
            model_results["summary"]["coord_violation_rate"] = model_results["summary"]["coord_violations"] / total_calls
        else:
            model_results["summary"]["json_validity_rate"] = 0
            model_results["summary"]["evidence_discipline_rate"] = 0
            model_results["summary"]["coord_violation_rate"] = 0
        
        results["models"][model_name] = model_results
        print(f"  Done: {total_calls} calls, catch_rate={model_results['summary'].get('perturbation_catch_rate')}, p50={model_results['summary'].get('p50_latency_ms')}ms")
    
    return results

# ─── Discover models ──────────────────────────────────────────────────────────
def discover_models() -> List[str]:
    client = FreeLLMClient()
    all_models = client.models()
    print(f"Total models available: {len(all_models)}")
    
    # Phase 2F actual routed models (from audit)
    # agnes/agnes-3.0-flash, nvidia/nvidia/nemotron-3.5-lightning-30b-a3b, requesty/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning
    # Map to available model names in the list
    routed_in_2f = [
        "agnes-3.0-flash",  # mapped to agnes/agnes-3.0-flash
        "nemotron-3.5-lightning-30b-a3b",  # nvidia/nvidia/nemotron-3.5-lightning-30b-a3b
        "nemotron-3-nano-omni-30b-a3b-reasoning",  # requesty/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning
    ]
    
    shortlist = []
    for m in routed_in_2f:
        if m in all_models:
            shortlist.append(m)
        else:
            # Try fuzzy match
            for avail in all_models:
                if m in avail or avail in m:
                    shortlist.append(avail)
                    break
    
    # Add up to 2 fast/strong alternatives
    fast_alternatives = [
        "gemini-3.5-flash",
        "gemini-3.8-flash",
        "qwen-3.8-27b",
        "qwen3.8-27b",
        "gemma-4-31b-it",
    ]
    
    for alt in fast_alternatives:
        if alt in all_models and alt not in shortlist and len(shortlist) < 5:
            shortlist.append(alt)
    
    print(f"Shortlisted models: {shortlist}")
    return shortlist

# ─── CLI ──────────────────────────────────────────────────────────────────────
def main():
    import argparse
    parser = argparse.ArgumentParser(description="FreeLLMAPI Model Benchmark")
    parser.add_argument("--discover", action="store_true", help="List available models and exit")
    parser.add_argument("--models", nargs="+", help="Specific models to benchmark")
    parser.add_argument("--max-calls", type=int, default=5, help="Max calls per model")
    parser.add_argument("--output", help="Output JSON file")
    args = parser.parse_args()
    
    if args.discover:
        models = discover_models()
        print(json.dumps(models, indent=2))
        return 0
    
    if args.models:
        models = args.models
    else:
        models = discover_models()
    
    print(f"Running benchmark on {len(models)} models...")
    results = run_benchmark(models, max_calls_per_model=args.max_calls)
    
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nResults saved to {out_path}")
    
    # Print summary
    print("\n=== SUMMARY ===")
    for model_name, data in results["models"].items():
        s = data["summary"]
        print(f"{model_name}:")
        print(f"  JSON validity: {s['json_validity_rate']:.0%} ({s['json_valid']}/{s['total_calls']})")
        catch_rate = s.get('perturbation_catch_rate')
        print(f"  Perturbation catch: {'n/a (0 perturbed calls)' if catch_rate is None else format(catch_rate, '.0%')} ({s['perturbation_caught']}/{s['perturbation_total']})")
        print(f"  Evidence discipline: {s['evidence_discipline_rate']:.0%}")
        print(f"  Coord violations: {s['coord_violation_rate']:.0%}")
        print(f"  p50 latency: {s['p50_latency_ms']}ms, p95: {s['p95_latency_ms']}ms")
        print(f"  Avg tokens: {s['avg_tokens']:.0f}")
        print(f"  Routed via: {s['unique_routed_via']}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())