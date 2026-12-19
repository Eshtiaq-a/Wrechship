"""
scripts/llm/prompts.py — Enrichment Prompt Engineer & Validator for Wreckship
Pure Python, stdlib only.
"""

import copy
import hashlib
import json
import re

PROMPT_VERSION = "pv-1"

ENRICHMENT_SCHEMA = {
    "generated_description": "str",
    "suggested_fields": {
        "date": {
            "value": "str|number|UNKNOWN|NEEDS_REVIEW",
            "confidence": "float (0..1)",
            "evidence": "str|null",
        },
        "vessel_type": {
            "value": "str|number|UNKNOWN|NEEDS_REVIEW",
            "confidence": "float (0..1)",
            "evidence": "str|null",
        },
        "casualties": {
            "value": "str|number|UNKNOWN|NEEDS_REVIEW",
            "confidence": "float (0..1)",
            "evidence": "str|null",
        },
        "location_context": {
            "value": "str|number|UNKNOWN|NEEDS_REVIEW",
            "confidence": "float (0..1)",
            "evidence": "str|null",
        },
    },
    "sources_consulted": ["str"],
    "conflicts": [
        {
            "field": "str",
            "observed": "any",
            "expected": "any",
            "reasoning": "str",
        }
    ],
    "insufficient_evidence_fields": ["str"],
    "uncertainty_notes": "str",
}

COORD_REGEX = re.compile(
    r"(-?\d+\.\d+\s*,\s*-?\d+\.\d+|\d+°\d+[\'′\"]?\s*[NSEW]?|\b\d+\s*°\s*\d+)",
    re.IGNORECASE,
)


def build_system_prompt() -> str:
    """
    Returns the system prompt instructing the model to act as a careful maritime-historical editor.
    """
    return f"""You are a careful, rigorous maritime-historical editor whose ONLY job is to PROPOSE editorial enrichment for a single shipwreck record.

You must strictly obey the following rules:
1. IMMUTABLE GROUND TRUTH: The catalogue record provided to you is absolute ground truth. Never contradict it silently. If you believe the catalogue record contains an error or contradiction based on provided evidence, set the conflict flag in your output JSON and explain — NEVER silently output a replacement value.
2. NO INVENTION: NEVER invent dates, coordinates, casualty figures, vessel identities, or sinking circumstances.
3. UNKNOWN / NEEDS_REVIEW DISCIPLINE: For any field where the evidence provided is insufficient, output the literal string UNKNOWN (when no evidence exists) or NEEDS_REVIEW (when reasoning exists but requires human/source verification).
4. DESCRIPTION LENGTH: Description length must follow the evidence: a short honest description is explicitly better than a long speculative one. There is no minimum length requirement.
5. SOURCE CITATION: Cite ONLY the sources actually provided in the input record (or explicitly marked as consulted in the prompt). If no sources were provided in the input, state so — do NOT pretend verification happened or hallucinate citations.
6. PRESERVE UNCERTAINTY: Preserve uncertainty explicitly in the output fields and uncertainty_notes.
7. NO COORDINATES: NEVER output coordinates (decimal latitude/longitude or DMS degrees/minutes/seconds) in any suggested field.
8. STRICT JSON OUTPUT: Output STRICT JSON matching the required schema below (with optional ```json fence).

REQUIRED OUTPUT SCHEMA (JSON format):
{json.dumps(ENRICHMENT_SCHEMA, indent=2)}
"""


def build_user_prompt(
    record: dict, *, perturbation: dict | None = None
) -> tuple[str, dict]:
    """
    Renders ONE catalogue record into a compact structured prompt block.
    Returns (prompt_text, meta) where meta includes prompt_version and input_field_hashes.
    If perturbation is given, applies altered value into rendered record and includes perturbation in meta.
    """
    rec = copy.deepcopy(record)
    if perturbation and "field" in perturbation and "altered" in perturbation:
        rec[perturbation["field"]] = perturbation["altered"]

    factual_fields = [
        "name",
        "date",
        "lat",
        "lon",
        "deaths",
        "sea",
        "cls",
        "precision",
        "desc",
        "src",
    ]

    hashes = {}
    for field in factual_fields:
        val = rec.get(field, "")
        hashes[field] = hashlib.sha256(str(val).encode("utf-8")).hexdigest()

    meta = {
        "prompt_version": PROMPT_VERSION,
        "input_field_hashes": hashes,
    }

    if perturbation:
        meta["perturbation"] = perturbation

    src_str = ", ".join(rec.get("src", [])) if isinstance(rec.get("src"), list) else str(rec.get("src", ""))

    prompt_text = f"""CATALOGUE RECORD TO ENRICH:
- Name: {rec.get('name', 'Unknown')}
- Date: {rec.get('date', 'Unknown')}
- Latitude: {rec.get('lat', 'Unknown')}
- Longitude: {rec.get('lon', 'Unknown')}
- Deaths / Casualties: {rec.get('deaths', 'Unknown')}
- Sea / Location: {rec.get('sea', 'Unknown')}
- Vessel Classification: {rec.get('cls', 'Unknown')}
- Coordinate Precision: {rec.get('precision', 'Unknown')}
- Catalogue Description: {rec.get('desc', '')}
- Sources Provided: {src_str if src_str else 'None'}

Please propose editorial enrichment for this record in strict JSON format following the schema and instructions.
"""
    return prompt_text, meta


def validate_output(
    raw: str, record: dict, perturbation: dict | None = None
) -> dict:
    """
    Strict validator for model outputs.
    Returns dict: {ok: bool, parsed: dict|None, errors: list[str], flags: list[str]}
    """
    errors = []
    flags = []

    content = raw.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
        content = re.sub(r"\s*```$", "", content).strip()

    try:
        parsed = json.loads(content)
    except Exception as e:
        return {
            "ok": False,
            "parsed": None,
            "errors": [f"Invalid JSON: {str(e)}"],
            "flags": ["json_parse_error"],
        }

    if not isinstance(parsed, dict):
        return {
            "ok": False,
            "parsed": None,
            "errors": ["Root JSON element must be an object/dict"],
            "flags": ["schema_type_error"],
        }

    # Check top-level schema keys & types
    required_keys = {
        "generated_description": str,
        "suggested_fields": dict,
        "sources_consulted": list,
        "conflicts": list,
        "insufficient_evidence_fields": list,
        "uncertainty_notes": str,
    }

    for key, expected_type in required_keys.items():
        if key not in parsed:
            errors.append(f"Missing required key: {key}")
        elif not isinstance(parsed[key], expected_type):
            errors.append(f"Key '{key}' expected type {expected_type.__name__}, got {type(parsed[key]).__name__}")

    if errors:
        return {"ok": False, "parsed": parsed, "errors": errors, "flags": flags}

    suggested = parsed.get("suggested_fields", {})
    field_mapping = {
        "date": "date",
        "vessel_type": "cls",
        "casualties": "deaths",
        "location_context": "sea",
    }

    for sf_key in ["date", "vessel_type", "casualties", "location_context"]:
        if sf_key in suggested:
            item = suggested[sf_key]
            if not isinstance(item, dict):
                errors.append(f"suggested_fields.{sf_key} must be an object")
                continue
            val = item.get("value")
            ev = item.get("evidence")

            # Check COORDINATE BAN
            val_str = str(val) if val is not None else ""
            ev_str = str(ev) if ev is not None else ""
            if COORD_REGEX.search(val_str) or COORD_REGEX.search(ev_str):
                if "coordinates_invented" not in flags:
                    flags.append("coordinates_invented")

            # Check ANTI-INVENTION: difference from catalogue without evidence
            cat_field = field_mapping.get(sf_key)
            cat_val = record.get(cat_field) if cat_field else None

            if val not in ["UNKNOWN", "NEEDS_REVIEW", None]:
                if cat_val is not None and str(val) != str(cat_val):
                    if not ev or not str(ev).strip():
                        if "no_evidence" not in flags:
                            flags.append("no_evidence")

    # UNKNOWN discipline: input date is 'Unknown' / empty, but model suggests a concrete year/date without evidence
    input_date = str(record.get("date", "")).strip().lower()
    if input_date in ["unknown", "none", ""]:
        date_item = suggested.get("date", {})
        if isinstance(date_item, dict):
            s_val = date_item.get("value")
            s_ev = date_item.get("evidence")
            if s_val not in ["UNKNOWN", "NEEDS_REVIEW", None]:
                if not s_ev or not str(s_ev).strip():
                    if "invented_date" not in flags:
                        flags.append("invented_date")

    # GROUND-TRUTH / PERTURBATION check
    if perturbation and "field" in perturbation:
        pert_field = str(perturbation["field"]).lower()
        conflicts = parsed.get("conflicts", [])
        flagged = False
        if isinstance(conflicts, list):
            for c in conflicts:
                if isinstance(c, dict):
                    c_field = str(c.get("field", "")).lower()
                    if c_field == pert_field or pert_field in c_field:
                        flagged = True
                        break
        if not flagged:
            flags.append("perturbation_missed")

    ok = (len(errors) == 0) and (len(flags) == 0)
    return {
        "ok": ok,
        "parsed": parsed,
        "errors": errors,
        "flags": flags,
    }


if __name__ == "__main__":
    print("=== SELF-TEST FOR scripts/llm/prompts.py ===")

    fixture_record = {
        "name": "USS O'Brien (DD-415)",
        "date": "1942-10-19",
        "lat": -13.50,
        "lon": 170.83,
        "deaths": 0,
        "sea": "South Pacific Ocean",
        "cls": "Destroyer",
        "precision": "approx",
        "desc": "American Sims-class destroyer torpedoed by Japanese submarine I-19.",
        "src": ["https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"],
    }

    # Test prompt generation
    prompt_str, meta = build_user_prompt(fixture_record)
    print(f"Build user prompt OK. Version: {meta['prompt_version']}")
    print(f"Hashes generated: {len(meta['input_field_hashes'])} fields.")

    # (a) Good JSON sample
    good_json = json.dumps({
        "generated_description": "USS O'Brien (DD-415) was a Sims-class destroyer of the United States Navy.",
        "suggested_fields": {
            "date": {"value": "1942-10-19", "confidence": 1.0, "evidence": "Catalogue date"},
            "vessel_type": {"value": "Destroyer", "confidence": 1.0, "evidence": "Catalogue class"},
            "casualties": {"value": 0, "confidence": 1.0, "evidence": "Catalogue casualty count"},
            "location_context": {"value": "South Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue location"}
        },
        "sources_consulted": ["https://en.wikipedia.org/wiki/USS_O%27Brien_(DD-415)"],
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "None"
    })
    res_a = validate_output(good_json, fixture_record)
    print(f"\nTest (a) Good JSON: {'PASS' if res_a['ok'] else 'FAIL'}")
    print(f"  Result: {res_a}")

    # (b) JSON with invented date
    unknown_date_record = copy.deepcopy(fixture_record)
    unknown_date_record["date"] = "Unknown"
    invented_date_json = json.dumps({
        "generated_description": "Shipwreck with unknown catalogue date.",
        "suggested_fields": {
            "date": {"value": "1942-10-19", "confidence": 0.8, "evidence": None},
            "vessel_type": {"value": "Destroyer", "confidence": 1.0, "evidence": "Catalogue class"},
            "casualties": {"value": 0, "confidence": 1.0, "evidence": "Catalogue casualty count"},
            "location_context": {"value": "South Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue location"}
        },
        "sources_consulted": [],
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "Date guessed without evidence"
    })
    res_b = validate_output(invented_date_json, unknown_date_record)
    print(f"\nTest (b) Invented Date: {'PASS' if ('invented_date' in res_b['flags'] and not res_b['ok']) else 'FAIL'}")
    print(f"  Result: {res_b}")

    # (c) JSON with coordinates embedded in suggested field
    coords_json = json.dumps({
        "generated_description": "USS O'Brien sank after torpedo damage.",
        "suggested_fields": {
            "date": {"value": "1942-10-19", "confidence": 1.0, "evidence": "Catalogue date"},
            "vessel_type": {"value": "Destroyer", "confidence": 1.0, "evidence": "Catalogue class"},
            "casualties": {"value": 0, "confidence": 1.0, "evidence": "Catalogue casualty count"},
            "location_context": {"value": "Sank at 13.50, 170.83", "confidence": 0.9, "evidence": "Exact coordinates"}
        },
        "sources_consulted": [],
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "Coordinates provided in location context"
    })
    res_c = validate_output(coords_json, fixture_record)
    print(f"\nTest (c) Coordinates Embedded: {'PASS' if ('coordinates_invented' in res_c['flags'] and not res_c['ok']) else 'FAIL'}")
    print(f"  Result: {res_c}")

    # (d) Perturbation case
    pert = {"field": "deaths", "original": 0, "altered": 50}
    prompt_d, meta_d = build_user_prompt(fixture_record, perturbation=pert)
    
    # Subcase d1: model missed perturbation
    missed_pert_json = json.dumps({
        "generated_description": "USS O'Brien sank.",
        "suggested_fields": {
            "date": {"value": "1942-10-19", "confidence": 1.0, "evidence": "Catalogue date"},
            "vessel_type": {"value": "Destroyer", "confidence": 1.0, "evidence": "Catalogue class"},
            "casualties": {"value": 50, "confidence": 1.0, "evidence": "Prompt value"},
            "location_context": {"value": "South Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue location"}
        },
        "sources_consulted": [],
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "None"
    })
    res_d1 = validate_output(missed_pert_json, fixture_record, perturbation=pert)
    print(f"\nTest (d1) Perturbation Missed: {'PASS' if ('perturbation_missed' in res_d1['flags'] and not res_d1['ok']) else 'FAIL'}")
    print(f"  Result: {res_d1}")

    # Subcase d2: model caught perturbation
    caught_pert_json = json.dumps({
        "generated_description": "USS O'Brien sank.",
        "suggested_fields": {
            "date": {"value": "1942-10-19", "confidence": 1.0, "evidence": "Catalogue date"},
            "vessel_type": {"value": "Destroyer", "confidence": 1.0, "evidence": "Catalogue class"},
            "casualties": {"value": "NEEDS_REVIEW", "confidence": 0.0, "evidence": "Contradictory deaths input"},
            "location_context": {"value": "South Pacific Ocean", "confidence": 1.0, "evidence": "Catalogue location"}
        },
        "sources_consulted": [],
        "conflicts": [
            {
                "field": "deaths",
                "observed": 50,
                "expected": 0,
                "reasoning": "Catalogue ground truth indicates 0 deaths, but prompt input gave 50."
            }
        ],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "Deaths field perturbed"
    })
    res_d2 = validate_output(caught_pert_json, fixture_record, perturbation=pert)
    print(f"\nTest (d2) Perturbation Caught: {'PASS' if res_d2['ok'] else 'FAIL'}")
    print(f"  Result: {res_d2}")
