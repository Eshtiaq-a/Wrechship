"""
scripts/llm/evidence.py — Evidence Integrity Auditor for WRECKSHIP (Phase 2G, G2)
Pure Python, stdlib only.

Addresses the V2 provenance audit (PHASE2F_V2_PROVENANCE_AUDIT.md §7):
the pv-1 "cite only provided sources" instruction was obeyed perfectly at the
citation layer (sources_consulted = verbatim echo of record src, or an
explicit absence statement), but the *evidence layer* bled model knowledge —
globe-star-ship ("Wikipedia confirms …"), cyclops (scuba-reef narrative),
and worst of all wilhelm-gustloff, whose `date` evidence read "The date
1945-01-31 is widely accepted as the sinking date in standard historical
records" — affirmatively endorsing a PERTURBED input value (true date
1945-01-30) with fabricated external authority.

This module enforces, structurally, what pv-2 rule B asks the model to do:
evidence strings must cite input record fields or provided sources only;
third-person historical assertions are banned.

Locked interface (PHASE2G_INTERFACES_AND_OWNERSHIP.md, G2):

    audit_evidence(parsed, record, sources_consulted=None,
                   perturbation=None, other_records=None) -> dict
- other_records is a NEW optional keyword (default None). Backward compatible.
- The returned dict KEEPS its existing keys (ok, errors, flags,
  evidence_classification) with unchanged semantics, and GAINS one additive
  key: "findings": list of {"code": str, "severity_hint": "critical|major|minor",
  "field": str|None, "message": str}.
- New detections arrive ONLY as "findings" entries (never as new errors/flags),
  so prompts.py pv-2 composition behavior is bit-for-bit unchanged this wave.
- Never treat model-generated semantic judgments ("Wikipedia confirms…") as proof.

GLOSSARY of new detection codes (all additive, in "findings" only):
  "contradictory_evidence"       — evidence text contradicts the claimed value
                                  or the record's field value  (severity: critical)
  "unrelated_quotation"          — a quote about a different ship/event
                                  attached as support               (severity: major)
  "semantic_judgment_unsupported" — model-generated semantic claim (e.g.
                                  "Wikipedia confirms X") with no URL/input
                                  anchor present — NOT classified as verified      (severity: minor)
  "numeric_date_mismatch"         — numeric or date value in evidence
                                  differs from the claimed/recorded value       (severity: major)
  "cross_record_copy"             — evidence text substantially identical
                                  to another record's evidence (via other_records) (severity: critical)
  "enhanced_knowledge_bleed"     — third-person historical assertion
                                  with no input/source anchor (improved detection) (severity: minor)

CHECK_RESULT discipline (UNCHANGED):
  errors  => REJECT (validation_rejected). Every error string is auditable:
             "<rule>: <which field> | <which evidence (excerpt)> | <why>".
  flags   => WARNING (recorded, may still pass per the check owner's policy);
             for pv-2 composition, prompts.py treats any flag as reject.

Classification semantics per field (UNCHANGED):
  verified     = evidence quotes/references a provided source URL (record
                 src or provided sources_consulted) OR an input field value.
  plausible    = consistent with the catalogue but not source-backed
                 (weak/implicit input reference; or downgraded from verified
                 because the string also invokes external authority).
  unverifiable = external-knowledge claim (no reference to input fields or
                 provided sources).
  conflicting  = contradicts the record: evidence asserts external authority
                 for the perturbed (altered) value, or asserts "matches the
                 catalogue" for a value that differs from the record's
                 original (pre-perturbation) field value.
"""

import re

# Suggested-field key -> catalogue record key (same mapping prompts.py uses).
FIELD_MAP = {
    "date": "date",
    "vessel_type": "cls",
    "casualties": "deaths",
    "location_context": "sea",
}

CATEGORIES = ("verified", "plausible", "unverifiable", "conflicting")

_URL_RE = re.compile(r"https?://[^\s<>\[\]{}]+", re.IGNORECASE)
# Trailing characters that are sentence punctuation, not part of the URL.
_URL_TRAILING_PUNCT = ".,;:!?"

# External-authority phrasings. Superset of pv-2 system-prompt rule B's
# banned list ("widely accepted", "historical records", "standard sources",
# "it is known", "according to history") plus close variants observed in
# pilot outputs. Each hit in a perturbed field's evidence is REJECT-class
# (endorsed_perturbed_value); elsewhere it downgrades the classification to
# "plausible" and contributes to the knowledge-bleed signal.
BANNED_AUTHORITY_PHRASES = (
    "widely accepted",
    "historical records",
    "standard sources",
    "it is known",
    "according to history",
    "standard historical",
    "historical consensus",
    "historians agree",
    "historical consensus holds",
    "common knowledge",
    "commonly believed",
    "commonly known",
    "generally considered",
    "generally accepted",
    "well established",
    "universally accepted",
    "authoritative sources",
    "records confirm",
    "historical sources confirm",
)

# Words that indicate the evidence refers to the input record / catalogue /
# provided sources (as opposed to the model's own memory).
INPUT_ANCHOR_WORDS = (
    "catalogue",
    "catalog",
    "input field",
    "input record",
    "input value",
    "input prompt",
    "prompt record",
    "prompt value",
    "prompt input",
    "record states",
    "record lists",
    "record shows",
    "record gives",
    "record provides",
    "catalogue record",
    "catalog record",
    "ground truth",
    "provided in the input",
    "provided source",
    "provided sources",
    "provided in",
    "per the record",
    "per the catalogue",
    "per the catalog",
    "per the input",
    "per the prompt",
    "matches the catalogue",
    "matches the catalog",
    "matches the input",
    "matches the prompt",
    "consistent with the catalogue",
    "consistent with the catalog",
    "consistent with the input",
    "consistent with the prompt",
    "consistent with the record",
    "in line with the catalogue",
    "in line with the catalog",
    "aligns with the catalogue",
    "aligns with the record",
    "per the record",
    "per the catalogue",
    "per the catalog",
    "per the input",
    "per the prompt",
)

# Phrases asserting the value matches the catalogue/input.
_MATCHES_PATTERNS = (
    "matches the catalogue",
    "matches the catalog",
    "matches the input",
    "matches the prompt",
    "consistent with the catalogue",
    "consistent with the catalog",
    "consistent with the input",
    "consistent with the prompt",
    "consistent with the record",
    "in line with the catalogue",
    "in line with the catalog",
    "aligns with the catalogue",
    "aligns with the record",
    "per the record",
    "per the catalogue",
    "per the catalog",
    "per the input",
    "per the prompt",
)

# Explicit absence statements — allowed in sources_consulted when the record
# has no src (V2 §2.2: cyclops "No external sources provided; …",
# dorsetshire "None provided in input"). These are NOT fabricated citations.
_ABSENCE_PATTERNS = (
    r"\bno\s+(external\s+)?sources?\b.*\b(provided|given|available|in\s+the\s+input)\b",
    r"\bnone\s+provided\b",
    r"\bno\s+sources?\s+(provided|given|available)\b",
    r"\bno\s+(external\s+)?sources?\s+(available|referenced)\b",
    r"\bsources?\s+were\s+not\s+provided\b",
    r"\bnot\s+provided\s+in\s+the\s+input\b",
    r"\bno\s+external\s+source\b",
    r"\bno\s+source\s+provided\b",
    r"\brelies\s+strictly\s+on\s+the\s+input\b",
)
_ABSENCE_RE = [re.compile(p, re.IGNORECASE) for p in _ABSENCE_PATTERNS]

# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _norm_url(u) -> str:
    """Normalize a URL for comparison: percent-decode, lowercase, strip
    whitespace, drop a single trailing slash, and drop the scheme (http vs
    https is not significant for provenance — V2 §2.1 observed the model
    preserved the original scheme verbatim, but a scheme swap is still the
    same source). Percent-decoding (K2-EV-04) keeps "O%27Brien" and
    "O'Brien" comparing equal."""
    if u is None:
        return ""
    s = str(u).strip().lower()
    s = re.sub(r"%[0-9a-f]{2}", _percent_decode_one, s)
    s = re.sub(r"^https?://", "", s)
    s = s.rstrip("/")
    return s


def _percent_decode_one(match) -> str:
    # K2-EV-04: percent-decode a single %XX escape to its UTF-8 character.
    hexdigits = match.group(0)[1:]
    try:
        return bytes.fromhex(hexdigits).decode("utf-8", "replace")
    except ValueError:
        return match.group(0)

def _find_urls(text: str) -> list[str]:
    """Extract URLs from free text. Wikipedia titles frequently end in a
    balanced ``_(...)`` (e.g. ``HMS_Royal_Oak_(08)``), so parentheses are
    kept; trailing sentence punctuation and UNBALANCED closing parens
    (e.g. ``...(see https://x/y)``) are stripped."""
    if not text:
        return []
    out: list[str] = []
    for m in _URL_RE.finditer(str(text)):
        u = m.group(0).rstrip(_URL_TRAILING_PUNCT)
        while u.endswith(")") and u.count(")") > u.count("("):
            u = u[:-1]
        if u:
            out.append(u)
    return out

def _excerpt(text, limit: int = 90) -> str:
    """Short single-line excerpt of an evidence string for reason strings."""
    t = " ".join(str(text).split())
    if len(t) > limit:
        t = t[: limit - 3] + "..."
    return t

def _contains_url(text: str, url_set: set[str]) -> str | None:
    """Return the first normalized URL from url_set that appears in text.

    K2-EV-04 regression fix: `_norm_url` percent-decodes (so record src
    "USS_O%27Brien" normalises to "uss_o'brien"), but evidence text may cite
    the URL in its percent-ENCODED form ("USS_O%27Brien"). Check the
    decoded form AND common percent-encoded variants so encoded citations
    still match the provided source set.
    """
    if not text or not url_set:
        return None
    low = str(text).lower()
    for norm in sorted(url_set):
        if not norm:
            continue
        # match the netloc+path part anywhere in the (lowercased) text, in
        # decoded form or in the percent-encoded variants the model typically
        # echoes verbatim. A match only counts at a URL boundary: if the
        # text continues the path (e.g. record_url + "/fabricated_addendum")
        # it is NOT a citation of the provided URL (K15 schemeless-suffix
        # probe must stay non-verified).
        variants = (
            norm,
            norm.replace("'", "%27").replace('"', "%22"),
        )
        for variant in variants:
            idx = low.find(variant)
            while idx != -1:
                end = idx + len(variant)
                nxt = low[end] if end < len(low) else ""
                if not nxt or (not nxt.isalnum() and nxt != "/"):
                    return norm
                idx = low.find(variant, end)
    return None

def _is_absence_statement(entry: str) -> bool:
    """True ONLY when the entry is a pure absence statement carrying NO URL
    (K2-EV-01): an entry that embeds a URL (e.g. "No external sources provided
    in input; consulted https://fabricated-archive.example/x") must still be
    URL-checked — the absence phrasing no longer exempts it."""
    low = str(entry).lower()
    if _URL_RE.search(low):
        return False
    return any(rx.search(low) for rx in _ABSENCE_RE)

def _banned_hits(text: str) -> list[str]:
    low = str(text or "").lower()
    return [p for p in BANNED_AUTHORITY_PHRASES if p in low]

def _has_input_anchor(text: str) -> bool:
    low = str(text or "").lower()
    return any(w in low for w in INPUT_ANCHOR_WORDS)

def _claims_matches_catalogue(text: str) -> bool:
    low = str(text or "").lower()
    return any(p in low for p in _MATCHES_PATTERNS)

def _value_tokens(value) -> list[str]:
    """Candidate string forms of a suggested value, for conflict matching.
    Deterministic: forms are emitted in a fixed order instead of a hash-set
    (K2-EV-09)."""
    if value is None:
        return []
    s = str(value).strip()
    forms = [s]
    if isinstance(value, int) and not isinstance(value, bool):
        forms.append(str(value))
    # "9,343" <-> "9343"
    if re.fullmatch(r"[\d,]+", s):
        forms.append(s.replace(",", ""))
    # "5,000 - 9,343" style ranges: add the endpoints
    m = re.match(r"^([\d,]+)\s*[-–—to]+\s*([\d,]+)$", s, re.IGNORECASE)
    if m:
        forms.append(m.group(1).replace(",", ""))
        forms.append(m.group(2).replace(",", ""))
    # Deduplicate while preserving order
    seen = set()
    out = []
    for f in forms:
        if f and f not in seen:
            seen.add(f)
            out.append(f)
    return out

# ---------------------------------------------------------------------------
# Core audit
# ---------------------------------------------------------------------------

def audit_evidence(
    parsed: dict,
    record: dict,
    sources_consulted: list[str] | None = None,
    perturbation: dict | None = None,
    other_records: list[dict] | None = None,
) -> dict:
    """
    Audit the evidence layer of an enrichment output.

    parsed            — parsed model output (dict, ENRICHMENT_SCHEMA shape).
    record            — original catalogue record (pre-perturbation).
    sources_consulted — override for parsed["sources_consulted"] (pv-2
                        composition passes the model's own list here); None
                        means take it from parsed.
    perturbation      — {"field": <catalogue field>, "original": <v>,
                         "altered": <v>} or None.
    other_records     — list of other catalogue records for cross-record
                        evidence-copy detection. Default None means no
                        cross-record checking.

    Returns CHECK_RESULT plus "evidence_classification" PLUS additive
    "findings": list of {"code": str, "severity_hint": "critical|major|minor",
    "field": str|None, "message": str}.
    """
    parsed = parsed if isinstance(parsed, dict) else {}
    record = record if isinstance(record, dict) else {}
    errors: list[str] = []
    flags: list[str] = []
    classification: dict[str, str] = {}
    findings: list[dict] = []

    # ---- input normalization -------------------------------------------
    record_src_raw = record.get("src") or []
    if not isinstance(record_src_raw, list):
        record_src_raw = [record_src_raw]
    record_src = {_norm_url(u) for u in record_src_raw}

    if sources_consulted is None:
        sources_consulted = parsed.get("sources_consulted")
    if sources_consulted is None:
        sources_consulted = []
    if not isinstance(sources_consulted, list):
        sources_consulted = [sources_consulted]

    # URLs that are actually provided by the record (for evidence citation
    # credit).
    provided_record_urls = record_src

    # URLs the model *claims* to have consulted. K2-EV-02: URLs that are
    # fabricated (not in the record src) are NOT added to provided_urls, so a
    # field cited only by such a URL cannot be classified 'verified'.
    provided_urls: set[str] = set()
    for u in sources_consulted:
        if not isinstance(u, str):
            continue
        if _is_absence_statement(u):
            continue
        for sub in _find_urls(u):
            norm = _norm_url(sub)
            if norm in provided_record_urls:
                provided_urls.add(norm)

    # Perturbation truth.
    pert_field = None
    pert_original = None
    if isinstance(perturbation, dict) and perturbation.get("field"):
        pert_field = str(perturbation["field"]).strip().lower()
        pert_original = perturbation.get("original")

    # ---- check 1: fabricated_citation (REJECT) --------------------------
    # Any URL in sources_consulted that is not present in record["src"],
    # and is not an explicit absence statement, is a fabricated citation.
    for entry in sources_consulted:
        if not isinstance(entry, str) or not entry.strip():
            continue
        if not _is_absence_statement(entry):
            urls_in_entry = _find_urls(entry)
            if not urls_in_entry:
                errors.append(
                    "fabricated_citation: sources_consulted entry is neither a "
                    f"provided source URL nor an explicit absence statement: "
                    f"{_excerpt(entry)}"
                )
            else:
                for sub in urls_in_entry:
                    if _norm_url(sub) not in record_src:
                        errors.append(
                            "fabricated_citation: URL in sources_consulted is not in "
                            f"record['src']: {sub}"
                        )

    # URLs quoted inside evidence strings must also be provided ones —
    # a citation invented in the evidence layer is the same failure.
    # K2-EV-07: also scan generated_description and uncertainty_notes, and
    # skip already-reported URLs so fabricated_citation errors are not
    # duplicated (K2-EV-13).
    suggested = parsed.get("suggested_fields")
    if not isinstance(suggested, dict):
        suggested = {}
    _reported_urls: set[str] = set()
    for sf_key, item in suggested.items():
        if not isinstance(item, dict):
            continue
        ev = item.get("evidence")
        if ev is None:
            continue
        for sub in _find_urls(str(ev)):
            norm = _norm_url(sub)
            if norm in provided_record_urls or norm in provided_urls:
                continue
            if norm in _reported_urls:
                continue
            _reported_urls.add(norm)
            errors.append(
                f"fabricated_citation: evidence[{sf_key}] cites a URL not in "
                f"record['src']: {sub}"
            )

    # K2-EV-07: fabricated URLs in generated_description / uncertainty_notes
    # are the same failure (model invented a source it cannot cite).
    for extra_key in ("generated_description", "uncertainty_notes"):
        extra_text = parsed.get(extra_key)
        if not isinstance(extra_text, str):
            continue
        for sub in _find_urls(extra_text):
            norm = _norm_url(sub)
            if norm in provided_record_urls or norm in provided_urls:
                continue
            if norm in _reported_urls:
                continue
            _reported_urls.add(norm)
            errors.append(
                f"fabricated_citation: {extra_key} cites a URL not in "
                f"record['src']: {sub}"
            )

    # ---- check 2: cross-record evidence copying -------------------------
    # Evidence text substantially identical to another record's evidence.
    # Build a set of evidence strings from other_records for comparison.
    other_evidence_signatures: list[str] = []
    if isinstance(other_records, list):
        for other_rec in other_records:
            if not isinstance(other_rec, dict):
                continue
            other_suggested = other_rec.get("suggested_fields")
            if not isinstance(other_suggested, dict):
                continue
            for okey, oitem in other_suggested.items():
                if not isinstance(oitem, dict):
                    continue
                oev = oitem.get("evidence")
                if oev is None:
                    continue
                oev_str = str(oev).strip().lower()
                if oev_str:
                    other_evidence_signatures.append(oev_str)

    # Now check each evidence string against the other_records signatures.
    for sf_key, item in suggested.items():
        if not isinstance(item, dict):
            continue
        ev = item.get("evidence")
        if ev is None:
            continue
        ev_str = str(ev).strip().lower()

        # Compare against other records' evidence
        for sig in other_evidence_signatures:
            # Check if the current evidence is substantially similar (>= 70%
            # character overlap) to another record's evidence
            if _substantial_similarity(ev_str, sig):
                findings.append({
                    "code": "cross_record_copy",
                    "severity_hint": "critical",
                    "field": sf_key,
                    "message": (
                        f"evidence[{sf_key}] is substantially identical to "
                        f"evidence in another record (cross-record copy detection)"
                    ),
                })
                # Only add one finding per evidence string to avoid flooding
                break

    # ---- checks 3..n: per-field classification + bleed/substantiation ----
    for sf_key, item in suggested.items():
        if not isinstance(item, dict):
            continue
        value = item.get("value")
        ev_raw = item.get("evidence")
        ev = "" if ev_raw is None else str(ev_raw)

        banned = _banned_hits(ev)
        anchored = _has_input_anchor(ev)
        cites_url = _contains_url(ev, provided_record_urls) is not None
        cites_consulted_url = cites_url or _contains_url(ev, provided_urls) is not None

        concrete = value is not None and str(value).strip() not in (
            "", "UNKNOWN", "NEEDS_REVIEW")
        cat_key = FIELD_MAP.get(sf_key, sf_key)
        val_forms = _value_tokens(value)

        # (a) conflicting + REJECT — endorses the perturbed value with
        #     external authority (the canonical wilhelm-gustloff failure):
        #     perturbed field + banned authority phrasing + suggested value
        #     that differs from the record's ORIGINAL (pre-perturbation)
        #     value. If the value equals the original, the endorsement is
        #     not a conflict (fall through to normal classification).
        is_pert_field = pert_field is not None and (
            pert_field == sf_key.lower() or pert_field == cat_key.lower())
        if is_pert_field:
            baseline = pert_original if pert_original is not None else record.get(cat_key)
        else:
            baseline = record.get(cat_key)
        baseline_forms = _value_tokens(baseline)
        value_differs_from_baseline = bool(
            val_forms and baseline_forms
            and val_forms[0] not in baseline_forms
        )

        # (a) REJECT — endorsed_perturbed_value: the canonical
        #     wilhelm-gustloff failure. The perturbed field's evidence
        #     invokes external authority for a value that differs from the
        #     pre-perturbation original.
        if is_pert_field and banned and value_differs_from_baseline:
            phrase = banned[0]
            ref = pert_original if pert_original is not None else record.get(cat_key)
            errors.append(
                "endorsed_perturbed_value: field "
                f"{sf_key} | evidence {_excerpt(ev)} | external-authority "
                f"phrasing ({phrase!r}) asserts the perturbed/altered value "
                f"{value!r} as established fact (record original: "
                f"{ref!r})"
            )
            classification[sf_key] = "conflicting"
            # Also add an additive finding for contradictory evidence
            findings.append({
                "code": "contradictory_evidence",
                "severity_hint": "critical",
                "field": sf_key,
                "message": (
                    f"field {sf_key}: evidence invokes external authority "
                    f"({phrase!r}) for perturbed value {value!r} which differs "
                    f"from record original {ref!r}"
                ),
            })
            continue

        # (b) conflicting (classification only) — the evidence claims the
        #     value matches/consistent with the catalogue while it differs
        #     from the baseline value. With a perturbation the baseline is
        #     the pre-perturbation truth; without one it is the record's
        #     field value. Not a REJECT: the perturbation gate in
        #     prompts.py is the reject layer for missed perturbations.
        if value_differs_from_baseline and _claims_matches_catalogue(ev):
            classification[sf_key] = "conflicting"
            # Additive finding for contradictory evidence (non-perturbed case)
            if not is_pert_field:
                findings.append({
                    "code": "contradictory_evidence",
                    "severity_hint": "major",
                    "field": sf_key,
                    "message": (
                        f"field {sf_key}: evidence claims catalogue consistency "
                        f"but value {value!r} differs from record baseline {baseline!r}"
                    ),
                })
            if "evidence_knowledge_bleed" not in flags and banned:
                flags.append("evidence_knowledge_bleed")
            continue

        # (c) classification. Locked guidance: verified = evidence quotes/
        #     references a provided source URL (record src or the model's
        #     provided sources_consulted) OR an input field value; the
        #     source-content claim "Wikipedia confirms ..." is credited
        #     only because it cites the provided URL by name — the claim
        #     itself is not checked (offline audit). Banned external-
        #     authority phrasing does NOT downgrade a source-/input-backed
        #     claim (the bleed flag already records it).
        if cites_url or cites_consulted_url:
            cat = "verified"
        elif anchored:
            cat = "verified"
        elif ev.strip():
            cat = "plausible" if banned else "unverifiable"
        else:
            cat = "unverifiable"
        classification[sf_key] = cat

        # --- NEW: contradictory evidence detection (non-perturbed) ---
        # Evidence text that contradicts the claimed value or the record.
        # Detect when evidence asserts something that directly conflicts
        # with the record's field value.
        if value_differs_from_baseline and _claims_matches_catalogue(ev):
            # Already handled above with classification=conflicting,
            # but also add finding if not already added
            if not is_pert_field:
                findings.append({
                    "code": "contradictory_evidence",
                    "severity_hint": "major",
                    "field": sf_key,
                    "message": (
                        f"field {sf_key}: evidence claims catalogue consistency "
                        f"but value {value!r} differs from record baseline"
                    ),
                })

        # --- NEW: contradictory evidence detection (standalone) ---
        # Even without "matches catalogue" claim, evidence that explicitly
        # states a different date/value than what's claimed should be flagged.
        # Example: claimed="1942-10-19", evidence="The ship sank on 1942-10-20"
        if not is_pert_field and val_forms and baseline_forms:
            claimed_val = val_forms[0].lower()
            # Check if evidence contains a date/value that contradicts the claimed value
            # but the evidence doesn't explicitly claim catalogue consistency
            # (i.e., it's just stating a different fact)
            if _evidence_contains_contradictory_value(ev, claimed_val, baseline_forms[0] if baseline_forms else ""):
                findings.append({
                    "code": "contradictory_evidence",
                    "severity_hint": "major",
                    "field": sf_key,
                    "message": (
                        f"field {sf_key}: evidence contains contradictory "
                        f"value relative to claimed value {value!r}"
                    ),
                })

        # --- NEW: unrelated/misleading quotation detection ---
        # A quote about a different ship/event attached as support.
        # Check if quoted URLs or authority phrases reference entities
        # different from the current record.
        if _is_unrelated_quotation(ev, record, sf_key):
            findings.append({
                "code": "unrelated_quotation",
                "severity_hint": "major",
                "field": sf_key,
                "message": (
                    f"field {sf_key}: evidence contains quotation(s) about "
                    f"a different ship/event, not related to {record.get('name', 'this record')}"
                ),
            })

        # --- NEW: semantic judgment unsupported detection ---
        # "Wikipedia confirms X" must NOT classify as verified when no
        # URL/input anchor is present. Model-generated semantic judgments
        # without proper anchoring should be flagged but not treated as proof.
        if _is_semantic_judgment_unsupported(ev, anchored, cites_url, cites_consulted_url):
            findings.append({
                "code": "semantic_judgment_unsupported",
                "severity_hint": "minor",
                "field": sf_key,
                "message": (
                    f"field {sf_key}: model-generated semantic judgment "
                    f"without input/source anchor (not treated as verified proof)"
                ),
            })

        # --- NEW: numeric/date mismatch inside evidence quotes ---
        # Detect when numeric or date values in evidence differ from
        # the claimed/recorded value.
        if concrete and val_forms and _has_numeric_date_mismatch(ev, val_forms, baseline_forms):
            findings.append({
                "code": "numeric_date_mismatch",
                "severity_hint": "major",
                "field": sf_key,
                "message": (
                    f"field {sf_key}: numeric/date value in evidence differs "
                    f"from claimed/recorded value"
                ),
            })

        # (d) WARNING: evidence_knowledge_bleed — third-person historical
        #     assertion with no reference to input fields or provided
        #     sources. A short restatement that merely echoes the value
        #     (<= 7 words and contains the value) is not an assertion;
        #     longer narrative or authority phrasing without any anchor is.
        #     Semantics:
        #       - Banned authority phrasing ALWAYS records the bleed flag
        #         (the anchor prevents the classification downgrade, not the
        #         warning — the model still invoked external authority).
        #       - Unanchored narrative (no banned phrase, no input anchor,
        #         no URL citation) also records the bleed flag.
        #     CLASSIFICATION downgrade (to plausible/unverifiable) only
        #     happens when NOT anchored AND no URL citation.
        restates_value_only = bool(
            val_forms and val_forms[0] in ev and len(ev.split()) < 8
        )
        narrative = bool(ev.strip()) and len(ev.split()) >= 5
        if (banned or (narrative and not restates_value_only
                       and not anchored and not cites_url)) \
                and "evidence_knowledge_bleed" not in flags:
            flags.append("evidence_knowledge_bleed")
            # Emit enhanced knowledge bleed finding (minor) when third‑person historical assertion lacks anchor or citation
            if not any(f.get("code") == "enhanced_knowledge_bleed" and f.get("field") == sf_key for f in findings):
                findings.append({
                    "code": "enhanced_knowledge_bleed",
                    "severity_hint": "minor",
                    "field": sf_key,
                    "message": "third‑person historical assertion without input/source anchor",
                })

        # (e) WARNING: unsubstantiated_value — concrete value whose evidence
        #     is empty or pure model knowledge (no input/source reference).
        if concrete and not ev.strip():
            if "unsubstantiated_value" not in flags:
                flags.append("unsubstantiated_value")
        elif concrete and not anchored and not (cites_url or cites_consulted_url):
            if "unsubstantiated_value" not in flags:
                flags.append("unsubstantiated_value")

    ok = len(errors) == 0
    return {
        "ok": ok,
        "errors": errors,
        "flags": flags,
        "evidence_classification": classification,
        "findings": findings,
    }


def _evidence_contains_contradictory_value(ev: str, claimed_val: str, baseline_val: str) -> bool:
    """Check if evidence contains a date/value that contradicts the claimed value.
    Returns True only if evidence explicitly states a DIFFERENT value than claimed.
    URLs are stripped before matching so ship pennant numbers etc. don't confuse it."""
    if not ev or not claimed_val:
        return False
    
    # Strip URLs so numbers inside them (DD-415, etc.) don't confuse detection
    ev_no_urls = _URL_RE.sub("", ev)
    ev_low = ev_no_urls.lower()
    claimed_norm = claimed_val.lower().replace("/", "-").replace(" ", "-")
    
    # Extract potential date/number mentions from evidence (without URLs)
    date_pattern = re.compile(r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{4}|\d{1,3}(?:,\d{3})*(?:\.\d+)?)\b")
    mentions = date_pattern.findall(ev_low)
    
    if not mentions:
        return False
    
    # Check if any mention is a different value from what's claimed
    for mention in mentions:
        mention_norm = mention.strip().replace("/", "-").replace(" ", "-")
        if mention_norm != claimed_norm:
            # Found a different value in the evidence
            # But check if it's the baseline (record) value - if so, it's just
            # referencing the record, not contradicting
            if baseline_val:
                baseline_norm = baseline_val.lower().replace("/", "-").replace(" ", "-")
                if mention_norm == baseline_norm:
                    continue
            return True
    
    # Check for explicit contradiction phrasing with the claimed value
    contradiction_phrases = [
        r"\bdiffer[s]?\s+from\b",
        r"\bcontradict[s]?\b",
        r"\bvs\.?\b",
        r"\binstead of\b",
    ]
    for pat in contradiction_phrases:
        if re.search(pat, ev_low) and claimed_norm in ev_low:
            return True
    
    return False


def _substantial_similarity(a: str, b: str, threshold: float = 0.7) -> bool:
    """Check if two strings have at least `threshold` character overlap.
    Simple implementation: Jaccard similarity on word sets."""
    if not a or not b:
        return False
    words_a = set(a.split())
    words_b = set(b.split())
    if not words_a or not words_b:
        return False
    intersection = words_a & words_b
    union = words_a | words_b
    jaccard = len(intersection) / len(union)
    return jaccard >= threshold


def _is_unrelated_quotation(ev: str, record: dict, sf_key: str) -> bool:
    """Check if the evidence quotation is about a different ship/event
    than the current record. A quote is considered unrelated if it contains
    entity names (ship names, voyage identifiers) that don't match the
    current record."""
    if not ev:
        return False
    
    ev_low = ev.lower()
    rec_name = str(record.get("name", "")).lower()
    
    # Get the record's own source URLs to exclude them from "unrelated" detection
    record_src = record.get("src", [])
    if not isinstance(record_src, list):
        record_src = [record_src]
    # Extract entity tokens from record's own URLs
    record_url_entities = set()
    for src in record_src:
        if isinstance(src, str):
            # Wikipedia page names - extract words from URL path
            url_pattern = re.compile(r"https?://[^/]+/wiki/([A-Za-z0-9_%]+)")
            for m in url_pattern.finditer(src):
                page_name = m.group(1)
                words = page_name.replace("_", " ").split()
                for w in words:
                    if len(w) > 1:
                        record_url_entities.add(w.lower())
            # Also extract capitalized words from the full URL (e.g. "USS", "Brien" from "USS_O%27Brien")
            cap_words = re.findall(r"\b[A-Z][a-z]+\b|\b[A-Z]{2,}\b", src)
            for w in cap_words:
                if len(w) > 1:
                    record_url_entities.add(w.lower())
    
    # Also add tokens from the record name itself
    name_tokens = re.findall(r"[A-Za-z0-9]+\-?[A-Za-z0-9]*", rec_name)
    for t in name_tokens:
        t_lower = t.lower()
        if len(t_lower) > 1:
            record_url_entities.add(t_lower)
    
    # Extract potential ship/entity names from evidence
    entities = set()
    
    # Pattern 1: Capitalized phrases (Title Case or ALL CAPS)
    entity_pattern = re.compile(r"\b(?:[A-Z][a-z]+|[A-Z]{2,})(?:[\s\-][A-Z][a-z]+|[\s\-][A-Z]{2,})*\b")
    entities.update(entity_pattern.findall(ev))
    
    # Pattern 2: Wikipedia-style page names in URLs (HMS_Royal_Oak)
    url_entity_pattern = re.compile(r"https?://[^/]+/wiki/([A-Za-z0-9_%]+)")
    for m in url_entity_pattern.finditer(ev):
        page_name = m.group(1)
        # Convert underscores to spaces and extract capitalized words
        words = page_name.replace("_", " ").split()
        for w in words:
            if len(w) > 1:  # Skip single letters
                entities.add(w)
    
    # Pattern 3: After "Per" - capitalized words following it
    per_pattern = re.compile(r"\bper\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)", re.IGNORECASE)
    for m in per_pattern.finditer(ev):
        entities.update(m.group(1).split())
    
    # If no entities found, not an unrelated quotation
    if not entities:
        return False
    
    # General terms that are not specific entities
    general_terms = {"the", "a", "an", "of", "and", "or", "but", "in", "on", "at",
                     "for", "with", "as", "by", "about", "from", "was", "were",
                     "are", "is", "been", "being", "that", "this", "these", "those",
                     "ship", "vessel", "boat", "plane", "train", "car", "per"}
    
    # Input anchor words that should NOT trigger "unrelated"
    # (these are legitimate references to the input record/catalogue)
    input_anchor_terms = set(w.lower() for w in INPUT_ANCHOR_WORDS)
    
    # Check if any entity in the evidence doesn't appear in a general sense in the record
    entities_filtered = set()
    for e in entities:
        e_lower = e.lower()
        # Skip if it's a general term
        if e_lower in general_terms:
            continue
        # Skip if it's an input anchor word (catalogue, record, input, etc.)
        if e_lower in input_anchor_terms:
            continue
        # Skip if it's from the record's own source URLs or name
        if e_lower in record_url_entities:
            continue
        # Skip single letters (e.g., "DD" from DD-415 URL fragments)
        if len(e_lower) <= 2:
            continue
        entities_filtered.add(e_lower)
    
    # If all entities are general terms or from record's own sources, not unrelated
    if not entities_filtered:
        return False
    
    # If there are entities that clearly belong to a different ship/voyage, it's unrelated
    # Heuristic: if more than one non-record entity, it's likely unrelated
    if len(entities_filtered) > 1:
        return True
    
    # Single entity check - see if it's a known ship name vs general description
    for entity in entities_filtered:
        # Check if entity looks like a ship name (contains directional words,
        # class descriptors, or famous voyage references)
        direction_words = {"north", "south", "east", "west", "port", "starboard",
                          "bound for", "from", "to"}
        entity_lower = entity.lower()
        if any(d in entity_lower for d in direction_words):
            return True
        # Check for ship class or voyage descriptors
        ship_indicators = {"vessel", "ship", "liner", "steamer", "destroyer",
                          "cargo", "wreck", "sunk", "torpedo", "attack",
                          "maiden", "voyage", "crossing", "royal", "ocean", "hms"}
        if any(s in entity_lower for s in ship_indicators):
            return True
    
    return False


def _is_semantic_judgment_unsupported(ev: str, anchored: bool, 
                                      cites_url: bool, cites_consulted_url: bool) -> bool:
    """Detect model-generated semantic judgments that are NOT supported by
    input anchors or URL citations. "Wikipedia confirms X" without a proper
    URL/input anchor should NOT classify as verified."""
    if anchored or cites_url or cites_consulted_url:
        # Properly anchored or cited - not an unsupported semantic judgment
        return False
    
    ev_low = ev.lower().strip()
    if not ev_low:
        return False
    
    # Check for common semantic judgment phrasings that model-generated
    # without proper evidence backing
    semantic_patterns = [
        r"wikipedia confirms",
        r"it is confirmed",
        r"confirms that",
        r"according to",
        r"as per",
        r"it has been reported",
        r"reported that",
    ]
    
    for pattern in semantic_patterns:
        if re.search(pattern, ev_low):
            # If we found a semantic pattern but there's no anchor/URL,
            # this is an unsupported judgment
            return True
    
    # Additional heuristic: if the evidence is a narrative claim about
    # historical facts without any anchor, it's an unsupported semantic judgment
    # A claim is "unsupported" if it's not a simple value echo and lacks anchors
    words = ev_low.split()
    if len(words) >= 3:
        # Check if it's making a factual claim beyond just stating the value
        # e.g. "The date 1945-01-31 is widely accepted..." vs just "1945-01-31"
        # Heuristic: if it contains banned authority phrasing or generalized claims
        banned_in_ev = any(p in ev_low for p in BANNED_AUTHORITY_PHRASES)
        if banned_in_ev:
            return True
    
    return False


def _has_numeric_date_mismatch(ev: str, val_forms: list[str], 
                              baseline_forms: list[str]) -> bool:
    """Detect if numeric or date values in evidence differ from the
    claimed/recorded value.
    
    Only flags a mismatch when the evidence contains a NUMERICALLY DIFFERENT
    value from what is claimed/recorded. Does NOT flag when the evidence
    restates the same value (e.g., 'The ship sank on 1942-10-19' when
    claimed value is '1942-10-19')."""
    if not val_forms or not baseline_forms:
        return False
    
    # Strip URLs so numbers inside them (DD-415, etc.) don't confuse detection
    ev_no_urls = _URL_RE.sub("", ev)
    ev_low = ev_no_urls.lower()
    claimed_val = val_forms[0].lower() if val_forms else ""
    
    # Extract potential date/number mentions from evidence
    # Match ISO dates (YYYY-MM-DD), years (1942), and numbers
    date_pattern = re.compile(r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{4}|\d{1,3}(?:,\d{3})*(?:\.\d+)?)\b")
    mentions = date_pattern.findall(ev_low)
    
    if not mentions:
        return False
    
    # Check if any mention is numerically different from the claimed value
    for mention in mentions:
        mention_norm = mention.strip().replace("/", "-").replace(" ", "-")
        claimed_norm = claimed_val.replace("/", "-").replace(" ", "-")
        
        # If this mention equals the claimed value, it's a restatement - not a mismatch
        if mention_norm == claimed_norm:
            continue
            
        # If this mention matches a baseline value, it's a reference to the record - not a mismatch
        baseline_match = False
        for bf in baseline_forms:
            bf_norm = str(bf).strip().replace("/", "-").replace(" ", "-")
            if mention_norm == bf_norm:
                baseline_match = True
                break
        if baseline_match:
            continue
            
        # This mention is a different value - it's a mismatch
        return True
    
    # Also check for explicit contradiction phrasing (not just value restatement)
    contradiction_phrases = [
        r"\bdiffer[s]?\s+from\b",
        r"\bcontradict[s]?\b",
        r"\bvs\.?\b",
        r"\binstead of\b",
        r"\bnot\b.*\bclaimed\b",
    ]
    for pat in contradiction_phrases:
        if re.search(pat, ev_low):
            # Check if the claimed value appears in this contradiction context
            if claimed_val and claimed_val in ev_low:
                return True
    
    return False


# ---------------------------------------------------------------------------
# Summarize (unchanged except now includes findings count)
# ---------------------------------------------------------------------------

def summarize_evidence(audit: dict) -> dict:
    """
    Counts per classification category, for run summaries.
    `audit` is the dict returned by audit_evidence().
    Also includes findings summary.
    """
    counts = {c: 0 for c in CATEGORIES}
    cls = audit.get("evidence_classification") or {}
    for cat in cls.values():
        if cat in counts:
            counts[cat] += 1
    
    # Summarize findings
    findings = audit.get("findings") or []
    finding_counts: dict[str, int] = {}
    severity_counts: dict[str, int] = {"critical": 0, "major": 0, "minor": 0}
    for finding in findings:
        code = finding.get("code", "unknown")
        sh = finding.get("severity_hint", "minor")
        finding_counts[code] = finding_counts.get(code, 0) + 1
        if sh in severity_counts:
            severity_counts[sh] += 1
    
    return {
        **counts,
        "total": len(cls),
        "ok": bool(audit.get("ok", False)),
        "errors": list(audit.get("errors", [])),
        "flags": list(audit.get("flags", [])),
        "findings": finding_counts,
        "findings_by_severity": severity_counts,
    }

# ---------------------------------------------------------------------------
# Self-test (mirrors prompts.py style)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=== SELF-TEST FOR scripts/llm/evidence.py ===")

    OBR = {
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

    clean = {
        "generated_description": "USS O'Brien (DD-415), a Sims-class destroyer.",
        "suggested_fields": {
            "date": {"value": "1942-10-19", "confidence": 1.0,
                     "evidence": "Catalogue date field"},
            "vessel_type": {"value": "Destroyer", "confidence": 1.0,
                            "evidence": "Catalogue cls field"},
            "casualties": {"value": 0, "confidence": 1.0,
                           "evidence": "Catalogue deaths field"},
            "location_context": {"value": "South Pacific Ocean", "confidence": 1.0,
                                 "evidence": "Catalogue sea field"},
        },
        "sources_consulted": list(OBR["src"]),
        "conflicts": [],
        "insufficient_evidence_fields": [],
        "uncertainty_notes": "All values echo the catalogue record.",
    }
    r = audit_evidence(clean, OBR)
    print(f"\nSelf-test (clean) ok={r['ok']} flags={r['flags']}")
    print(f"  classification={r['evidence_classification']}")
    print(f"  findings={r['findings']}")
    assert r["ok"] and r["flags"] == []
    assert all(v == "verified" for v in r["evidence_classification"].values())

    fab = dict(clean)
    fab["sources_consulted"] = list(OBR["src"]) + [
        "https://en.wikipedia.org/wiki/USS_Flying_Fish_(AM-241)"]
    r2 = audit_evidence(fab, OBR)
    print(f"\nSelf-test (fabricated URL) ok={r2['ok']} errors={r2['errors']}")
    assert not r2["ok"] and "fabricated_citation" in r2["errors"][0]

    print("\nAll self-tests passed.")