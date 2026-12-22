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

    audit_evidence(parsed, record, sources_consulted=None, perturbation=None)
        -> {"ok": bool, "errors": [str], "flags": [str],
            "evidence_classification": {field: "verified|plausible|unverifiable|conflicting"}}

    summarize_evidence(audit) -> {"verified": n, "plausible": n,
                                   "unverifiable": n, "conflicting": n,
                                   "total": n, "ok": bool,
                                   "errors": [str], "flags": [str]}

CHECK_RESULT discipline:
  errors  => REJECT (validation_rejected). Every error string is auditable:
             "<rule>: <which field> | <which evidence (excerpt)> | <why>".
  flags   => WARNING (recorded, may still pass per the check owner's policy;
             for pv-2 composition, prompts.py treats any flag as reject).

Classification semantics per field:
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
    "from the record",
    "from the catalogue",
    "from the input",
    "from the prompt",
    "matches the catalogue",
    "matches the catalog",
    "matches the input",
    "matches the prompt",
    "in the input",
    "in the record",
    "in the catalogue",
    "in the prompt",
    "of the input",
    "of the record",
    "of the catalogue",
    "of the prompt",
    "catalogue field",
    "catalog field",
    "input field",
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
    """Normalize a URL for comparison: lowercase, strip whitespace, drop a
    single trailing slash, and drop the scheme (http vs https is not
    significant for provenance — V2 §2.1 observed the model preserved the
    original scheme verbatim, but a scheme swap is still the same source)."""
    if u is None:
        return ""
    s = str(u).strip().lower()
    s = re.sub(r"^https?://", "", s)
    s = s.rstrip("/")
    return s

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
    """Return the first normalized URL from url_set that appears in text."""
    if not text or not url_set:
        return None
    low = str(text).lower()
    for norm in sorted(url_set):
        if not norm:
            continue
        # match the netloc+path part anywhere in the (lowercased) text
        if norm in low:
            return norm
    return None

def _is_absence_statement(entry: str) -> bool:
    low = str(entry).lower()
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
    """Candidate string forms of a suggested value, for conflict matching."""
    if value is None:
        return []
    s = str(value).strip()
    forms = {s}
    if isinstance(value, int) and not isinstance(value, bool):
        forms.add(str(value))
    # "9,343" <-> "9343"
    if re.fullmatch(r"[\d,]+", s):
        forms.add(s.replace(",", ""))
    # "5,000 - 9,343" style ranges: add the endpoints
    m = re.match(r"^([\d,]+)\s*[-–—to]+\s*([\d,]+)$", s, re.IGNORECASE)
    if m:
        forms.add(m.group(1).replace(",", ""))
        forms.add(m.group(2).replace(",", ""))
    return [f for f in forms if f]

# ---------------------------------------------------------------------------
# Core audit
# ---------------------------------------------------------------------------

def audit_evidence(
    parsed: dict,
    record: dict,
    sources_consulted: list[str] | None = None,
    perturbation: dict | None = None,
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

    Returns CHECK_RESULT plus "evidence_classification".
    """
    parsed = parsed if isinstance(parsed, dict) else {}
    record = record if isinstance(record, dict) else {}
    errors: list[str] = []
    flags: list[str] = []
    classification: dict[str, str] = {}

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

    # URLs the model *claims* to have consulted (provided = record src ∪
    # the model's own list, for the purpose of treating a cited-URL as a
    # source reference in evidence text).
    provided_urls: set[str] = set()
    for u in sources_consulted:
        for sub in _find_urls(u):
            provided_urls.add(_norm_url(sub))
    # URLs that are actually provided by the record (for evidence citation
    # credit).
    provided_record_urls = record_src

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
        urls_in_entry = _find_urls(entry)
        if not urls_in_entry:
            # Not a URL: allowed only as an explicit absence statement.
            if not _is_absence_statement(entry):
                errors.append(
                    "fabricated_citation: sources_consulted entry is neither a "
                    f"provided source URL nor an explicit absence statement: "
                    f"{_excerpt(entry)}"
                )
            continue
        for sub in urls_in_entry:
            if _norm_url(sub) not in record_src:
                errors.append(
                    "fabricated_citation: URL in sources_consulted is not in "
                    f"record['src']: {sub}"
                )

    # URLs quoted inside evidence strings must also be provided ones —
    # a citation invented in the evidence layer is the same failure.
    suggested = parsed.get("suggested_fields")
    if not isinstance(suggested, dict):
        suggested = {}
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
            errors.append(
                f"fabricated_citation: evidence[{sf_key}] cites a URL not in "
                f"record['src']: {sub}"
            )

    # ---- checks 2..n: per-field classification + bleed/substantiation ----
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
        # Baseline value for conflict detection:
        #  - perturbed field: the perturbation's "original" (pre-perturbation
        #    truth), falling back to the catalogue field value;
        #  - unperturbed field: the catalogue record's field value.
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
            continue

        # (b) conflicting (classification only) — the evidence claims the
        #     value matches/consistent with the catalogue while it differs
        #     from the baseline value. With a perturbation the baseline is
        #     the pre-perturbation truth; without one it is the record's
        #     field value. Not a REJECT: the perturbation gate in
        #     prompts.py is the reject layer for missed perturbations.
        if value_differs_from_baseline and _claims_matches_catalogue(ev):
            classification[sf_key] = "conflicting"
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

        # (d) WARNING: evidence_knowledge_bleed — third-person historical
        #     assertion with no reference to input fields or provided
        #     sources. A short restatement that merely echoes the value
        #     (<= 7 words and contains the value) is not an assertion;
        #     longer narrative or authority phrasing without any anchor is.
        if not anchored and not cites_url and not cites_consulted_url:
            restates_value_only = bool(
                val_forms and val_forms[0] in ev and len(ev.split()) < 8
            )
            narrative = bool(ev.strip()) and len(ev.split()) >= 5
            if (banned or (narrative and not restates_value_only)) \
                    and "evidence_knowledge_bleed" not in flags:
                flags.append("evidence_knowledge_bleed")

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
    }

def summarize_evidence(audit: dict) -> dict:
    """
    Counts per classification category, for run summaries.
    `audit` is the dict returned by audit_evidence().
    """
    counts = {c: 0 for c in CATEGORIES}
    cls = audit.get("evidence_classification") or {}
    for cat in cls.values():
        if cat in counts:
            counts[cat] += 1
    return {
        **counts,
        "total": len(cls),
        "ok": bool(audit.get("ok", False)),
        "errors": list(audit.get("errors", [])),
        "flags": list(audit.get("flags", [])),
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
    assert r["ok"] and r["flags"] == []
    assert all(v == "verified" for v in r["evidence_classification"].values())

    fab = dict(clean)
    fab["sources_consulted"] = list(OBR["src"]) + [
        "https://en.wikipedia.org/wiki/USS_Flying_Fish_(AM-241)"]
    r2 = audit_evidence(fab, OBR)
    print(f"\nSelf-test (fabricated URL) ok={r2['ok']} errors={r2['errors']}")
    assert not r2["ok"] and "fabricated_citation" in r2["errors"][0]

    print("\nAll self-tests passed.")
