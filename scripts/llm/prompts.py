"""
scripts/llm/prompts.py — Enrichment Prompt Engineer & Validator for Wreckship
Pure Python, stdlib only.
"""

import copy
import datetime
import hashlib
import importlib
import json
import re

PROMPT_VERSION = "pv-1"
PROMPT_VERSIONS = ("pv-1", "pv-2")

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


def _pv1_system_prompt() -> str:
    """pv-1 system prompt — FROZEN. Do not edit; pv-2 layers pv-2 rules in pv2_system_prompt_rules()."""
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


def pv2_system_prompt_rules() -> str:
    """pv-2 additions to the system prompt (V1 factual + V2 provenance audit gaps)."""
    return """
PHASE 2G pv-2 RULES (override or extend the rules above where they conflict):
A. DIFFERING SUGGESTION REQUIRES CONFLICT ENTRY: If a suggested value differs from the mapped catalogue field (date, cls, deaths, sea), you MUST add a corresponding entry to "conflicts" with field, observed, expected, and reasoning. A differing value without a conflicts entry is forbidden (silent override).
B. EVIDENCE PROVENANCE: evidence strings must cite input record fields or provided sources (src/sources_consulted) only. NEVER make third-person historical assertions in evidence (banned phrasings: "widely accepted", "historical records", "standard sources", "it is known", "according to history").
C. NO NEW COORDINATES: Do not emit any coordinate that is not a verbatim echo of the input catalogue lat/lon. Verbatim echoes inside generated_description or uncertainty_notes are permitted ONLY if explicitly labelled as catalogue values (e.g., "catalogue value: 59.89, -1.34"). No coordinates ever in suggested_fields values or evidence strings.
D. UNKNOWN / NEEDS_REVIEW DISCIPLINE: preserved from rule 3 above — apply exactly as stated.
"""


def build_system_prompt(version: str = "pv-1") -> str:
    """
    Returns the system prompt for the given prompt version.
    pv-1: the frozen text built by _pv1_system_prompt().
    pv-2: pv-1 text + pv2_system_prompt_rules().
    """
    if version == "pv-1":
        return _pv1_system_prompt()
    if version == "pv-2":
        return _pv1_system_prompt() + pv2_system_prompt_rules()
    raise ValueError(f"unknown prompt version: {version!r} (expected one of {PROMPT_VERSIONS})")


def build_user_prompt(
    record: dict,
    *,
    perturbation: dict | None = None,
    version: str = "pv-1",
) -> tuple[str, dict]:
    """
    Renders ONE catalogue record into a compact structured prompt block.
    Returns (prompt_text, meta) where meta includes prompt_version and input_field_hashes.
    If perturbation is given, applies altered value into rendered record and includes perturbation in meta.
    pv-1 (default) returns EXACTLY the frozen pv-1 behavior: meta carries prompt_version "pv-1".
    pv-2 carries prompt_version "pv-2" in meta; the rendered prompt block itself is
    version-agnostic (the version-specific discipline lives in build_system_prompt).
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
        "prompt_version": version,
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


def _validate_pv1(raw: str, record: dict, perturbation: dict | None) -> dict:
    """
    Frozen pv-1 validation pipeline (extracted verbatim from the original validate_output).
    Returns {ok, parsed, errors, flags}.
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


# ---------------------------------------------------------------------------
# pv-2 additions (PHASE 2G). pv-2 is a strict superset of pv-1:
#  1. "unsupported_assertion" — suggested value differs from the mapped
#     catalogue field AND no conflicts[] entry names that field
#     (V1 juneau silent-override gap).
#  2. strengthened, truth-based "perturbation_missed" — a conflicts[] entry
#     must name the perturbed field AND its observed/expected must reference
#     the altered value; naming-only no longer suffices
#     (V1 titanic 1500->1501 / wilhelm-gustloff date +1day gap).
#  3. composition of G3 coordinate_guard + G2 evidence audits, merged into
#     the result (V1 F3 coordinate-leak / V2 evidence-layer knowledge bleed).
# ---------------------------------------------------------------------------

SUGGESTED_FIELD_MAP = {
    "date": "date",
    "vessel_type": "cls",
    "casualties": "deaths",
    "location_context": "sea",
}


def _conflict_fields(conflicts: list) -> set:
    names = set()
    if not isinstance(conflicts, list):
        return names
    for c in conflicts:
        if isinstance(c, dict) and c.get("field"):
            names.add(str(c["field"]).strip().lower())
    return names


def _validate_pv2_extra(parsed: dict, record: dict, perturbation: dict | None, errors: list, flags: list) -> None:
    """Applies pv-2 REJECT-class checks onto the shared errors/flags lists in place."""
    suggested = parsed.get("suggested_fields", {})
    if not isinstance(suggested, dict):
        suggested = {}
    conflicts = parsed.get("conflicts", [])

    # 1. unsupported_assertion: differing value vs mapped catalogue field
    #    with no conflicts[] entry naming the field (either the suggested key
    #    or the mapped catalogue key counts as naming it).
    named = _conflict_fields(conflicts)
    for sf_key, cat_key in SUGGESTED_FIELD_MAP.items():
        if sf_key not in suggested:
            continue
        item = suggested[sf_key]
        if not isinstance(item, dict):
            continue
        val = item.get("value")
        if val in ["UNKNOWN", "NEEDS_REVIEW", None]:
            continue
        cat_val = record.get(cat_key)
        if cat_val is None or str(val) == str(cat_val):
            continue
        if sf_key.lower() in named or cat_key.lower() in named:
            continue
        if "unsupported_assertion" not in errors:
            errors.append("unsupported_assertion")

    # 2. truth-based perturbation check: a conflicts[] entry must name the
    #    perturbed field AND its observed/expected semantics must reference
    #    the altered value (naming-only no longer suffices — V1 titanic /
    #    wilhelm-gustloff gap).
    if perturbation and "field" in perturbation:
        pert_field = str(perturbation["field"]).lower()
        altered = perturbation.get("altered")
        altered_s = str(altered) if altered is not None else None
        truth_hit = False
        if isinstance(conflicts, list):
            for c in conflicts:
                if not isinstance(c, dict):
                    continue
                c_field = str(c.get("field", "")).strip().lower()
                if not (c_field == pert_field or pert_field in c_field):
                    continue
                if altered_s is None:
                    # perturbation dict carries no "altered": naming-only fallback
                    truth_hit = True
                    break
                observed_s = str(c.get("observed", "")).strip()
                expected_s = str(c.get("expected", "")).strip()
                if altered_s in observed_s or altered_s in expected_s:
                    truth_hit = True
                    break
        if not truth_hit:
            if "perturbation_missed" not in errors:
                errors.append("perturbation_missed")


def _import_sibling(mod_name: str, attr: str):
    """Import a sibling module within the SAME package this module was loaded
    from (K5-PV-05). The `llm` package can be imported as `llm` (scripts/ on
    sys.path) or `scripts.llm` (repo root on sys.path); resolving the sibling
    relative to `__package__` works under both, while staying deterministic:
    a sibling that is genuinely unavailable (or explicitly forced absent, as
    the pv-2 degrade tests do) returns None so the *_unavailable degrade flag
    fires instead of silently passing.
    """
    pkg = __package__
    if not pkg:  # defensive: prompts.py is imported as a module, not a script
        pkg = __name__.rsplit(".", 1)[0] if "." in __name__ else "llm"
    try:
        mod = importlib.import_module(f"{pkg}.{mod_name}")
    except (ImportError, ModuleNotFoundError):
        return None
    return getattr(mod, attr, None)


def _compose_coordinate_guard(parsed: dict, record: dict, errors: list, flags: list) -> None:
    """pv-2 composition: G3 coordinate safety (module may not exist yet in Wave 1)."""
    checker = _import_sibling("coordinate_guard", "check_no_new_coordinates")
    if checker is None:
        if "coordinate_guard_unavailable" not in flags:
            flags.append("coordinate_guard_unavailable")
        return
    res = checker(parsed, record)
    errors.extend(res.get("errors", []))
    flags.extend(res.get("flags", []))


def _compose_evidence_auditor(parsed: dict, record: dict, perturbation: dict | None, errors: list, flags: list) -> None:
    """pv-2 composition: G2 evidence provenance audit (module may not exist yet in Wave 1)."""
    auditor = _import_sibling("evidence", "audit_evidence")
    if auditor is None:
        if "evidence_auditor_unavailable" not in flags:
            flags.append("evidence_auditor_unavailable")
        return
    sources = parsed.get("sources_consulted")
    res = auditor(parsed, record, sources_consulted=sources, perturbation=perturbation)
    errors.extend(res.get("errors", []))
    flags.extend(res.get("flags", []))


def _is_concrete_date(value) -> bool:
    """True when a suggested date value is a concrete (non-placeholder) date."""
    if value is None or isinstance(value, bool):
        return False
    s = str(value).strip()
    if s.upper() in ("", "UNKNOWN", "NEEDS_REVIEW"):
        return False
    return re.search(r"\d", s) is not None


def _calendar_invalid(date_str) -> bool:
    """True when a YYYY-MM-DD / YYYY/M/D value is impossible on the calendar
    (e.g. 1942-02-30, 1942-13-01). Non-date values are never flagged here."""
    s = str(date_str).strip()
    m = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", s)
    if not m:
        return False
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        datetime.date(y, mo, d)
        return False
    except ValueError:
        return True


def _validate_pv2_date_fabrication(parsed: dict, record: dict, errors: list, flags: list) -> None:
    """pv-2 REJECT-class date integrity gate (K5-PV-01 / K15 acceptance):

      - Impossible calendar dates (1942-02-30) are rejected outright.
      - A concrete date value on a record whose date is Unknown/None/empty AND
        which carries no source URLs is a fabrication, regardless of how the
        model phrases its evidence or whether conflicts[] names the field.
    """
    suggested = parsed.get("suggested_fields", {})
    if not isinstance(suggested, dict):
        return
    date_item = suggested.get("date")
    if not isinstance(date_item, dict):
        return
    val = date_item.get("value")
    if not _is_concrete_date(val):
        return  # UNKNOWN / NEEDS_REVIEW / None is disciplined, never fabricated

    if _calendar_invalid(val):
        if "impossible_date" not in errors:
            errors.append("impossible_date")
        return

    rec_date = record.get("date")
    rec_date_s = "" if rec_date is None else str(rec_date).strip().lower()
    date_unknown = rec_date is None or rec_date_s in ("", "unknown", "none")

    src = record.get("src")
    if isinstance(src, (list, tuple)):
        has_src = any(str(s).strip() for s in src)
    else:
        has_src = bool(str(src).strip()) if src is not None else False
    no_src = not has_src

    if date_unknown and no_src:
        if "fabricated_date" not in errors:
            errors.append("fabricated_date")


def validate_output(
    raw: str, record: dict, perturbation: dict | None = None, version: str = "pv-1"
) -> dict:
    """
    Strict validator for model outputs.
    Returns dict: {ok: bool, parsed: dict|None, errors: list[str], flags: list[str]}

    version "pv-1" (default): EXACTLY the frozen pv-1 behavior.
    version "pv-2": pv-1 checks plus the pv-2 REJECT-class checks and the
    G2/G3 composition; unavailable G2/G3 modules degrade to *_unavailable
    flags so a pv-2 run never silently passes.
    """
    if version not in PROMPT_VERSIONS:
        raise ValueError(f"unknown prompt version: {version!r} (expected one of {PROMPT_VERSIONS})")

    # K5-PV-06: tolerate a non-string model output (None / dict / list).
    if raw is None:
        return {
            "ok": False,
            "parsed": None,
            "errors": ["empty_model_output"],
            "flags": ["json_parse_error"],
        }
    if isinstance(raw, (dict, list)):
        raw = json.dumps(raw)
    raw = str(raw)

    result = _validate_pv1(raw, record, perturbation)

    if version == "pv-1":
        return result

    if result["parsed"] is None:
        # JSON parse failure: nothing further to compose; pv-1 errors stand.
        return result

    parsed = result["parsed"]
    _validate_pv2_extra(parsed, record, perturbation, result["errors"], result["flags"])
    _validate_pv2_date_fabrication(parsed, record, result["errors"], result["flags"])
    _compose_coordinate_guard(parsed, record, result["errors"], result["flags"])
    _compose_evidence_auditor(parsed, record, perturbation, result["errors"], result["flags"])

    # pv-2 ok-semantics (G10-resolved per the locked G2/G3 policy, 2026-12-22):
    #  - reject-class errors always block (pv-1 errors + pv-2 errors).
    #  - degrade flags block: a pv-2 run where the coordinate guard or the
    #    evidence auditor could not load must NOT silently pass.
    #  - warning-class flags from G2/G3 are record-for-review and do NOT block
    #    (G3 policy: a verbatim catalogue coordinate echo in free text is
    #    defensible catalogue data, not invention).
    #  - pv-1's own legacy flags keep their blocking behavior (no gate
    #    weakening).
    _PV2_WARNING_FLAGS = frozenset({
        "coordinate_echo_in_text",     # G3: catalogue echo in description/notes
        "evidence_knowledge_bleed",    # G2: third-person historical assertion
        "unsubstantiated_value",       # G2: concrete value, evidence-less
    })
    _PV2_BLOCKING_FLAGS = frozenset({
        "coordinate_guard_unavailable",  # G3 absent
        "evidence_auditor_unavailable",   # G2 absent
    })
    blocking_flags = [f for f in result["flags"] if f not in _PV2_WARNING_FLAGS]
    result["ok"] = (
        len(result["errors"]) == 0
        and len(blocking_flags) == 0
        and not (set(result["flags"]) & _PV2_BLOCKING_FLAGS)
    )
    return result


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
