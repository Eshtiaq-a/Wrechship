"""
scripts/llm/provenance.py — Provenance Trust Assessor for WRECKSHIP Phase 2G (G2)
Pure Python, stdlib only. Offline-first trust hierarchy.

Trust hierarchy (documented in module docstring):
- LEVEL 0 — no evidence.
- LEVEL 1 — model-provided citation or quotation, NOT independently verified.
- LEVEL 2 — source URL validated (well-formed, http(s), host in record src
  or sources_consulted), content NOT retrieved.
- LEVEL 3 — source content independently retrieved AND a relevant passage
  identified. (Requires fetch function; offline default is level 2.)
- LEVEL 4 — retrieved passage directly supports the claim AND its context
  checked. (Requires fetch function; offline default is level 2.)

A model-generated quotation MUST NEVER automatically qualify as independently
verified. Level 3/4 require actual content retrieval.

OFFLINE CONSTRAINT: assess_provenance() returns trust_level 0..2 only.
Never 3 or 4 without a fetch function that successfully retrieves content.
"""

import hashlib
import re
from datetime import datetime, timezone

TRUST_LEVELS = (0, 1, 2, 3, 4)

_URL_RE = re.compile(r"https?://[^\s<>\[\]{}]+", re.IGNORECASE)
_WELL_FORMED_RE = re.compile(r"^https?://", re.IGNORECASE)


def _norm_url(u: str) -> str:
    """Normalize a URL for comparison: lowercase, strip whitespace, drop
    scheme, drop trailing slash."""
    if u is None:
        return ""
    s = str(u).strip().lower()
    s = re.sub(r"^https?://", "", s)
    s = s.rstrip("/")
    return s


def _is_well_formed_url(u: str) -> bool:
    """Check if a string is a well-formed http(s) URL."""
    return bool(_WELL_FORMED_RE.match(u))


def _find_urls(text: str) -> list[str]:
    """Extract URLs from free text."""
    if not text:
        return []
    out: list[str] = []
    for m in _URL_RE.finditer(str(text)):
        u = m.group(0)
        out.append(u)
    return out


def _has_input_anchor(evidence: str) -> bool:
    """Check if evidence anchors to input catalogue fields or record keys."""
    if not evidence:
        return False
    ev_lower = evidence.lower()

    # Phrase-level anchors
    phrase_anchors = (
        "catalogue field", "catalog field", "input field",
        "record states", "record shows", "record gives",
        "record provides", "per the record", "per the catalogue",
        "from the record", "from the catalogue"
    )
    for phrase in phrase_anchors:
        if phrase in ev_lower:
            return True

    # Word-level anchors: "catalogue" or "catalog" as a word,
    # plus "field" nearby
    # Match "catalogue" or "catalog" as a standalone word
    if re.search(r"\bcatalog(ue)?\b", ev_lower):
        return True

    # Match "input" as a word indicating input field reference
    if re.search(r"\binput\b", ev_lower):
        return True

    return False


def assess_provenance(parsed: dict, record: dict,
                      sources_consulted: list[str] | None = None) -> dict:
    """
    OFFLINE provenance assessment (trust_level 0..2 only).

    For each field in parsed.suggested_fields:
    - If evidence cites a URL present in record["src"] or sources_consulted
      AND the URL is well-formed -> trust_level 2.
    - Else if evidence anchors to input fields ("catalogue field", "record
      states") -> trust_level 1.
    - Else if evidence is non-empty (model claim) -> trust_level 1.
    - Else (no evidence at all) -> trust_level 0.

    Returns:
      {"fields": {field: {"trust_level": 0..2, "reason": str, "url": str|None,
                          "url_valid": bool|None}},
       "summary": {"level_counts": {0:n,1:n,2:n}, "max_level": int, "ok": bool},
       "errors": [], "flags": []}
    """
    parsed = parsed if isinstance(parsed, dict) else {}
    record = record if isinstance(record, dict) else {}

    suggested = parsed.get("suggested_fields")
    if not isinstance(suggested, dict):
        suggested = {}

    # Normalize record source URLs
    record_src_raw = record.get("src") or []
    if not isinstance(record_src_raw, list):
        record_src_raw = [record_src_raw]
    record_src_normalized = set()
    for u in record_src_raw:
        norm = _norm_url(u)
        if norm and _is_well_formed_url(u):
            record_src_normalized.add(norm)

    # Normalize sources_consulted URLs
    sc = sources_consulted or []
    if not isinstance(sc, list):
        sc = [sc]
    sc_normalized = set()
    for u in sc:
        norm = _norm_url(u)
        if norm and _is_well_formed_url(u):
            sc_normalized.add(norm)

    fields_result: dict[str, dict] = {}
    level_counts = {0: 0, 1: 0, 2: 0}
    errors: list[str] = []
    flags: list[str] = []

    for sf_key, item in suggested.items():
        if not isinstance(item, dict):
            errors.append(f"malformed_suggested_field:{sf_key}")
            continue

        evidence = item.get("evidence")
        if evidence is None:
            evidence = ""

        ev_str = str(evidence)
        ev_lower = ev_str.lower()
        trust_level = 0
        reason = ""
        url: str | None = None
        url_valid: bool | None = None

        # Extract well-formed URLs from evidence text
        urls_in_evidence = _find_urls(ev_str)
        evidence_urls_normalized: set[str] = set()
        first_ev_url: str | None = None
        for u in urls_in_evidence:
            if _is_well_formed_url(u):
                url_valid = True
            else:
                url_valid = False
            if first_ev_url is None:
                first_ev_url = u
            norm = _norm_url(u)
            if norm:
                evidence_urls_normalized.add(norm)

        # Trust provenance of any cited URL (K3-PR-02 / K3-PR-07):
        #   - in record["src"]        -> LEVEL 2 (catalogue-anchored, unverified)
        #   - in sources_consulted    -> UNTRUSTED, capped at LEVEL 1
        #   - anywhere else           -> FABRICATED citation, LEVEL 0 + flag
        cited_record_url: str | None = None
        cited_sc_url: str | None = None
        for u in evidence_urls_normalized:
            if u in record_src_normalized:
                cited_record_url = u
            elif u in sc_normalized and cited_sc_url is None:
                cited_sc_url = u

        has_input_anchor = _has_input_anchor(ev_str)
        has_evidence = bool(ev_str.strip())

        if cited_record_url is not None:
            trust_level = 2
            url = cited_record_url
            reason = (f"URL {cited_record_url} present in record src; "
                      "content not retrieved")
        elif cited_sc_url is not None:
            trust_level = 1
            url = cited_sc_url
            reason = ("Cites an unverified (sources_consulted) URL not in "
                      "record src; untrusted, capped at level 1")
            flags.append("untrusted_source_cited")
        elif first_ev_url is not None:
            trust_level = 0
            url = first_ev_url
            reason = ("Cited URL not found in record src or "
                      "sources_consulted")
            flags.append("fabricated_citation")
        elif has_input_anchor:
            trust_level = 1
            reason = ("Evidence anchors to input catalogue field, "
                      "not independently verified")
        elif has_evidence:
            trust_level = 1
            url = first_ev_url
            reason = "Model-provided citation not independently verified"
        else:
            trust_level = 0
            reason = "No evidence provided"

        fields_result[sf_key] = {
            "trust_level": trust_level,
            "reason": reason,
            "url": url,
            "url_valid": url_valid,
        }
        level_counts[trust_level] += 1

    # K3-PR-01: max_level is the ACTUAL highest level present, not the mode.
    max_level = max((l for l in (0, 1, 2) if level_counts.get(l, 0) > 0),
                    default=0)

    ok = max_level >= 1  # ok if at least some evidence found

    # K3-PR-06: surface real errors/flags (never hardcoded empty).
    # K3-PR-08: material value mismatch with the catalogue baseline. A
    # suggested value that differs from the record's own field value is
    # surfaced as a flag (advisory — never downgrades trust offline), so
    # an explicit conflict cannot be silently buried under trust_level 2.
    _FIELD_TO_RECORD = {
        "date": "date",
        "vessel_type": "cls",
        "casualties": "deaths",
        "location_context": "sea",
        "name": "name",
    }
    for sf_key, item in suggested.items():
        if not isinstance(item, dict):
            continue
        rec_key = _FIELD_TO_RECORD.get(sf_key, sf_key)
        baseline = record.get(rec_key)
        cand = item.get("value")
        if baseline is None or cand is None:
            continue
        b_norm = str(baseline).strip().lower()
        c_norm = str(cand).strip().lower()
        if b_norm and c_norm and b_norm != c_norm:
            flag_key = f"material_discrepancy:{sf_key}"
            if flag_key not in flags:
                flags.append(flag_key)
    return {
        "fields": fields_result,
        "summary": {
            "level_counts": level_counts,
            "max_level": max_level,
            "ok": ok,
        },
        "errors": errors,
        "flags": flags,
    }


def verify_source_content(url: str, claim: str,
                          fetch=None) -> dict:
    """
    Verify source content by retrieving it and checking for claim-relevant
    passage.

    fetch: callable(url) -> (http_status: int, body: str|bytes) | None.
      Default None.

    - fetch=None -> {"verified": False, "trust_level": 2,
      "reason": "retrieval_not_performed"} — honest, never fabricated.

    K3-PR-03 hardening:
      - Only 2xx counts as retrieval success (3xx/4xx/5xx are failures).
      - An empty claim can never be verified.
      - A negated claim ("did NOT sink ...") in the body is NOT verification.
    """
    if fetch is None:
        return {
            "verified": False,
            "trust_level": 2,
            "reason": "retrieval_not_performed",
            "retrieved_at": None,
            "source_hash": None,
        }

    # K3-PR-03: an empty/blank claim can never be verified (no level 3/4).
    if claim is None or not str(claim).strip():
        return {
            "verified": False,
            "trust_level": 0,
            "reason": "empty_claim",
            "retrieved_at": None,
            "source_hash": None,
        }

    # Execute fetch
    try:
        result = fetch(url)
    except Exception:
        return {
            "verified": False,
            "trust_level": 0,
            "reason": f"fetch_failed: {url}",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "source_hash": None,
        }

    if result is None:
        return {
            "verified": False,
            "trust_level": 0,
            "reason": f"fetch_returned_none: {url}",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "source_hash": None,
        }

    if not isinstance(result, (list, tuple)) or len(result) < 2:
        return {
            "verified": False,
            "trust_level": 0,
            "reason": f"fetch_invalid_format: {url}",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "source_hash": None,
        }

    status, body = result[0], result[1]

    # K3-PR-04: body may be bytes; normalise for hashing / searching.
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8", "replace")
        except Exception:
            body = str(body)

    # Record retrieval metadata
    retrieved_at = datetime.now(timezone.utc).isoformat()
    source_hash = (hashlib.sha256(body.encode("utf-8")).hexdigest()
                   if body else None)

    # K3-PR-03: only 2xx is a genuine success. 3xx (redirect) is NOT final
    # content and must not be treated as verified.
    if not isinstance(status, int) or status < 200 or status >= 300:
        return {
            "verified": False,
            "trust_level": 0,
            "reason": f"http_status_{status}",
            "retrieved_at": retrieved_at,
            "source_hash": source_hash,
        }

    # Search body for claim-relevant passage
    claim_lower = str(claim).lower()
    body_lower = str(body).lower()

    # K3-PR-03: negation detection — if the claim appears only in a
    # negated form (e.g. "did NOT sink on 1945-01-31"), it is NOT
    # verification.
    negation_markers = (
        "did not", "does not", "do not", "was not", "were not",
        "never", "no record", "not recorded", "no evidence", "absent",
        "failed to", "no mention",
    )
    idx = body_lower.find(claim_lower)
    if idx >= 0:
        preceding = body_lower[max(0, idx - 60):idx]
        is_negated = any(
            re.search(r"\b" + re.escape(m) + r"\b", preceding)
            for m in negation_markers
        )
        if is_negated:
            return {
                "verified": False,
                "trust_level": 0,
                "reason": "claim_negated_in_retrieved_content",
                "retrieved_at": retrieved_at,
                "source_hash": source_hash,
            }

    if idx >= 0:
        # Relevant passage found -> trust_level 3 (4 if confirming context).
        start = max(0, idx - 200)
        end = min(len(body_lower), idx + len(claim_lower) + 200)
        context = body_lower[start:end]
        confirming_phrases = (
            "confirms", "shows", "indicates", "demonstrates",
            "proves", "establishes", "verified", "evidence"
        )
        has_confirming = any(p in context for p in confirming_phrases)
        if len(context) > 50 and has_confirming:
            return {
                "verified": True,
                "trust_level": 4,
                "reason": ("retrieved passage directly supports claim "
                           "with confirming context"),
                "retrieved_at": retrieved_at,
                "source_hash": source_hash,
            }
        return {
            "verified": True,
            "trust_level": 3,
            "reason": "retrieved passage directly supports claim",
            "retrieved_at": retrieved_at,
            "source_hash": source_hash,
        }
    else:
        # Claim not found in body -> retrieval happened but claim not supported
        return {
            "verified": False,
            "trust_level": 0,
            "reason": "claim_not_found_in_retrieved_content",
            "retrieved_at": retrieved_at,
            "source_hash": source_hash,
        }


def evidence_trust_level(
    evidence_classification: str | None,
    provenance_field: dict | None) -> int:
    """
    Combine G1 evidence classification (verified|plausible|unverifiable|conflicting)
    + G2 provenance trust_level (0..4) into the final review-sheet LEVEL 0..4.

    Mapping:
      evidence_classification \ trust_level    0    1    2    3    4
      ------------------------------------------------------------
      verified          ->       0    1    2    3    4
      plausible         ->       0    1    2    3    4
      unverifiable      ->       0    1    2    0    0
      conflicting       ->       0    1    2    0    0

    Notes:
    - Level 3/4 require actual retrieval (provenance trust_level 3/4).
      Without retrieval (trust_level <= 2), verified/plausible max at 2.
    - unverifiable or conflicting claims never upgrade beyond level 2
      without explicit retrieval that changes the classification.
    - Model citation alone (trust_level 1) never auto-upgrades beyond 1
      unless content is retrieved and checked.
    """
    if evidence_classification is None or provenance_field is None:
        return 0

    classification = str(evidence_classification).lower()
    raw_trust = provenance_field.get("trust_level", 0) if isinstance(
        provenance_field, dict) else 0

    # K3-PR-05: coerce to a clamped int 0..4. None / str / NaN / float /
    # bool must never leak through as a trust level.
    if isinstance(raw_trust, bool):
        raw_trust = int(raw_trust)
    try:
        trust_level = int(raw_trust)
    except (TypeError, ValueError):
        trust_level = 0
    if trust_level != trust_level:  # NaN guard (float('nan'))
        trust_level = 0
    trust_level = max(0, min(4, trust_level))

    if classification in ("verified", "plausible"):
        # verified/plausible: trust_level applies (offline caps at 2 in practice)
        return trust_level
    elif classification in ("unverifiable", "conflicting"):
        # K3-PR-05: conflicting/unverifiable never exceed level 2;
        # retrieval of level 3/4 does NOT upgrade them (table row: 0 1 2 0 0).
        return trust_level if 0 <= trust_level <= 2 else 0
    else:
        return 0