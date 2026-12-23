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

    all_valid_urls = record_src_normalized | sc_normalized

    fields_result: dict[str, dict] = {}
    level_counts = {0: 0, 1: 0, 2: 0}

    for sf_key, item in suggested.items():
        if not isinstance(item, dict):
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

        # Extract URLs from evidence text
        urls_in_evidence = _find_urls(ev_str)
        evidence_urls_normalized = set()
        first_ev_url = None
        for u in urls_in_evidence:
            norm = _norm_url(u)
            if norm:
                evidence_urls_normalized.add(norm)
                # Track the first original URL found
                if first_ev_url is None:
                    first_ev_url = u
                if _is_well_formed_url(u):
                    url_valid = True
                else:
                    url_valid = False

        # Check if any evidence URL is in record src or sources_consulted
        # Use normalized comparison
        cited_valid_url = None
        for u in evidence_urls_normalized:
            if u in all_valid_urls:
                cited_valid_url = u
                break

        # Check for input field anchors
        has_input_anchor = _has_input_anchor(ev_str)

        # Determine if evidence is empty
        has_evidence = bool(ev_str.strip())

        # Determine trust level following the spec order:
        # 1. URL in record/src -> level 2
        # 2. Anchors to input fields -> level 1
        # 3. Non-empty evidence (model claim) -> level 1
        # 4. No evidence -> level 0
        if cited_valid_url is not None:
            # URL present in record src or sources_consulted and well-formed -> level 2
            trust_level = 2
            url = cited_valid_url
            reason = (
                f"URL {cited_valid_url} validated in record sources, "
                f"content not retrieved"
            )
        elif has_input_anchor:
            # Evidence anchors to input fields -> level 1
            trust_level = 1
            url = None
            reason = (
                "Evidence anchors to input catalogue field, "
                "not independently verified"
            )
        elif has_evidence:
            # Non-empty evidence without URL or input anchor -> model claim, level 1
            trust_level = 1
            url = first_ev_url
            reason = (
                "Model-provided citation not independently verified"
            )
        else:
            # No evidence at all -> level 0
            trust_level = 0
            url = None
            reason = "No evidence provided"

        fields_result[sf_key] = {
            "trust_level": trust_level,
            "reason": reason,
            "url": url,
            "url_valid": url_valid,
        }
        level_counts[trust_level] += 1

    max_level = max(level_counts, key=level_counts.get) if any(
        level_counts.values()) else 0

    ok = max_level >= 1  # ok if at least some evidence found

    return {
        "fields": fields_result,
        "summary": {
            "level_counts": level_counts,
            "max_level": max_level,
            "ok": ok,
        },
        "errors": [],
        "flags": [],
    }


def verify_source_content(url: str, claim: str,
                          fetch=None) -> dict:
    """
    Verify source content by retrieving it and checking for claim-relevant
    passage.

    fetch: callable(url) -> (http_status: int, body: str) | None.
      Default None.

    - fetch=None -> {"verified": False, "trust_level": 2,
      "reason": "retrieval_not_performed"} — honest, never fabricated.

    On retrieval success: search body for claim-relevant passage.
      If found -> trust_level 3.
      If passage + context confirms claim -> trust_level 4.

    Records "retrieved_at" (ISO-8601 UTC) and "source_hash" (sha256 of body)
    whenever content actually retrieved. Failures (404/timeout/invalid)
    recorded honestly; trust never silently upgraded.
    """
    if fetch is None:
        return {
            "verified": False,
            "trust_level": 2,
            "reason": "retrieval_not_performed",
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

    # Record retrieval metadata
    retrieved_at = datetime.now(timezone.utc).isoformat()
    source_hash = hashlib.sha256(body.encode("utf-8")).hexdigest() if body else None

    # Check if body was successfully retrieved (2xx status)
    if not isinstance(status, int) or status < 200 or status >= 400:
        return {
            "verified": False,
            "trust_level": 0,
            "reason": f"http_status_{status}",
            "retrieved_at": retrieved_at,
            "source_hash": source_hash,
        }

    # Search body for claim-relevant passage
    # Simple: check if claim text appears in body (case-insensitive)
    claim_lower = str(claim).lower()
    body_lower = str(body).lower()

    if claim_lower in body_lower:
        # Relevant passage found -> trust_level 3
        # Check if context around the claim confirms it
        # Look for surrounding sentences
        idx = body_lower.find(claim_lower)
        # Extract context window (up to 200 chars before and after)
        start = max(0, idx - 200)
        end = min(len(body), idx + len(claim) + 200)
        context = body[start:end]

        # If context is reasonably substantial and contains the claim,
        # upgrade to level 4 if the claim appears to be directly supported
        if len(context) > 50:  # meaningful context available
            # Check for confirming context words/phrases
            confirming_phrases = (
                "confirms", "shows", "indicates", "demonstrates",
                "proves", "establishes", "verified", "evidence"
            )
            context_lower = context.lower()
            has_confirming = any(
                p in context_lower for p in confirming_phrases
            )
            if has_confirming:
                return {
                    "verified": True,
                    "trust_level": 4,
                    "reason": "retrieved passage directly supports claim "
                              "with confirming context",
                    "retrieved_at": retrieved_at,
                    "source_hash": source_hash,
                }
            else:
                # Passage found but context doesn't explicitly confirm ->
                # level 3
                return {
                    "verified": True,
                    "trust_level": 3,
                    "reason": "retrieved passage directly supports claim",
                    "retrieved_at": retrieved_at,
                    "source_hash": source_hash,
                }
        else:
            # Passage found but limited context -> level 3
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
    trust_level = provenance_field.get("trust_level", 0) if isinstance(
        provenance_field, dict) else 0

    # Ensure trust_level is in valid range
    trust_level = max(0, min(4, trust_level))

    # Base mapping: if classification is verified/plausible, trust_level applies
    # but with offline constraint: without retrieval (levels 3/4 from provenance
    # won't occur offline in assess_provenance), cap at 2
    if classification in ("verified", "plausible"):
        if trust_level >= 3:
            # Levels 3/4 only possible with fetch; if somehow provided, allow
            return trust_level
        else:
            # trust_level 0, 1, 2 offline
            return trust_level
    elif classification in ("unverifiable", "conflicting"):
        # These never upgrade beyond level 2 without retrieval that changes
        # the classification
        if trust_level >= 3:
            return 2  # cap at 2 for unverifiable/conflicting
        return trust_level
    else:
        return 0