"""
scripts/llm/coordinate_guard.py — Phase 2G (G3): coordinate safety backstop.

Guarantee (interface-locked, PHASE2G_INTERFACES_AND_OWNERSHIP.md, G3):
enrichment output can never introduce or modify latitude/longitude. The
enrichment schema has no coordinate keys; this module is the backstop that
scans every coordinate-looking span in the model output and applies:

  HARD REJECT (errors, ok=False):
    - any coordinate in suggested_fields[*].value or [*].evidence — catalogue
      echo included, since a coordinate key does not exist in the output
      schema, so proposing one is an immutable-field violation
      -> "coordinate_in_suggested_field"
    - a coordinate-named key in suggested_fields (lat/lon/coordinate/
      position/gps/...) even with an UNKNOWN value
      -> "coordinate_key_in_suggested_fields"
    - any NEW (non-catalogue-echo) coordinate anywhere, including
      generated_description / uncertainty_notes -> "new_coordinate_in_text"
  WARNING ONLY (flags, ok stays True):
    - catalogue-coordinate echo inside generated_description or
      uncertainty_notes -> "coordinate_echo_in_text"

Flags never mask errors: every NEW or altered coordinate is rejected
wherever it appears; an echo is only permitted in the two free-text fields
and is reported there, not passed silently.

Detection (superset of pv-1 COORD_REGEX in scripts/llm/prompts.py, which
only matched comma-separated decimal pairs and °-prefixed fragments, and
which was only ever applied to suggested_fields values/evidence):
decimal pairs ("41.4 -70.0", "41.4, -70.0"), signed pairs ("-25.58, 32.98"),
DMS with degree marks ("25°34'S 32°58'E", "25°34'"), space-separated DMS
("25 34 S 32 58 E"), degree-only marks ("59.89°"), digit-adjacent NSEW
letter forms ("59.89N", "32.98 E"), "latitude/longitude X" keyword forms and
"at approximately / located at / near ..." numeric phrases. Standalone
compass words ("West", "N 4 items") are deliberately NOT matched: NSEW
letters count as a coordinate form only when attached to a numeric token —
that keeps the detector from rejecting ordinary prose while still catching
every form the V1 audit (F3) and pv-1's narrow COORD_REGEX let through.

Stdlib only. No I/O. Deterministic.
"""

import re

__all__ = [
    "scan_coordinates",
    "check_no_new_coordinates",
    "ECHO_TOLERANCE_DEG",
]

# "Catalogue echo" tolerance. The pilot models emitted rounded catalogue
# values (katina-p: -25.58/32.98 echoing -25.58333333/32.98333333;
# canmore-289528: 59.89/1.34 echoing 59.891451/-1.340594 — deltas <= 0.01°).
# 0.1° comfortably covers one-decimal rounding/truncation of catalogue
# values; anything farther is treated as a new/altered coordinate and is
# rejected. Integer-degree rounding ("60°N" for 59.89) is NOT an echo —
# documented limitation in the Phase 2G report.
ECHO_TOLERANCE_DEG = 0.1

# --- detection patterns ------------------------------------------------------

# 25°34'S / 32°58'E / 25°34' (degree mark; optional seconds; a standalone
# trailing quote is allowed before the hemisphere letter; lookbehind stops
# "59.89°" from re-matching its "89°" tail)
_DMS_DEG_RE = re.compile(
    r"(?<!\d)(\d{1,3})\s*[°º]\s*(\d{1,2})(?:\s*['´′]\s*\d{1,2})?\s*['´′]?\s?([NSEW])?",
    re.IGNORECASE,
)
# 25 34 S 32 58 E (two space-separated DMS components — checked first so the
# whole span is one hit)
_DMS_SPACE_PAIR_RE = re.compile(
    r"(?<!\d)\d{1,3}\s+\d{1,2}(?:\s+\d{1,2})?\s+[NSEW]\s+"
    r"\d{1,3}\s+\d{1,2}(?:\s+\d{1,2})?\s+[NSEW]\b",
    re.IGNORECASE,
)
# 32 58 E (single space-separated DMS component, no degree mark)
_DMS_SPACE_ONE_RE = re.compile(
    r"(?<!\d)\d{1,3}\s+\d{1,2}(?:\s+\d{1,2})?\s+[NSEW]\b", re.IGNORECASE
)
# 59.89° / 59.89°N (degree mark, no minutes; optional hemisphere letter)
_DEG_ONLY_RE = re.compile(
    r"-?\d{1,3}(?:\.\d+)?\s*[°º]\s?([NSEW])?", re.IGNORECASE
)
# 59.89N / 32.98 E (digit-adjacent NSEW letter form)
_DEC_LETTER_RE = re.compile(r"-?\d{1,3}(?:\.\d+)?\s?[NSEW]\b", re.IGNORECASE)
# 41.4 -70.0 / 41.4, -70.0 / -25.58, 32.98 / 59.5; -2.1  (decimal pairs;
# the integer prefix is widened to 4-5 digits so out-of-range values such as
# 1000.5 / 2000.5 are still detected and rejected, not silently bypassed)
_PAIR_RE = re.compile(
    r"(?<!\d)(-?\d{1,5}\.\d+)(?:\s*[,;]?\s*|\s+)(-?\d{1,5}\.\d+)(?!\d)",
    re.IGNORECASE,
)
# "at approximately 41.4, -70.0", "located at 59.89, -1.34", "near ..."
_PHRASE_RE = re.compile(
    r"\b(?:at|located|situated|positioned|near)\s+"
    r"(?:approximately\s+|around\s+|~\s*)?"
    r"(?:approximately\s+)?"
    r"(-?\d{1,5}\.\d+\s*(?:[NSEW])?\s*[,;]?\s*-?\d{1,5}\.\d+)",
    re.IGNORECASE,
)
# "latitude 59.89", "longitude -1.34", "latitude: 95.0", "lon: 200" —
# keyword forms. A colon separator and integer values are accepted so that
# "lat: 95, lon: 200" / "latitude: 95.0" cannot bypass detection.
_KW_RE = re.compile(
    r"\b(?:lat(?:itude)?|lon(?:gitude)?|coordinates?)\s*:?\s*"
    r"(?:(?:approximately|around)\s+)?"
    r"(-?\d{1,5}(?:\.\d+)?)(?:\s*[NSEW])?",
    re.IGNORECASE,
)


def _rep_for(snippet: str, kind: str) -> str:
    """Map a match to one of decimal|signed|dms|alternate.

    "signed"  = a decimal pair/phrase carrying a negative component;
    "decimal" = an all-positive decimal pair/phrase. DMS-family forms map to
    "dms"; keyword and digit-adjacent NSEW-letter forms map to "alternate".
    """
    if kind in ("dms_space", "dms_deg", "deg_only"):
        return "dms"
    if kind in ("dec_letter", "kw"):
        return "alternate"
    # pair / phrase
    return "signed" if re.search(r"-\d", snippet) else "decimal"


def scan_coordinates(text: str) -> list:
    """Detect coordinate-looking spans in text.

    Returns a deterministic list of
      {"representation": "decimal|signed|dms|alternate",
       "snippet": str, "span": (start, end)}
    sorted by span start; overlapping matches are merged (the leftmost match
    owns the span, a later match may extend it but not narrow it, and the
    higher-specificity representation wins).
    """
    if not text:
        return []

    candidates = []  # (start, end, representation, snippet)

    def _add(pattern, kind):
        for m in pattern.finditer(text):
            candidates.append(
                (m.start(), m.end(), _rep_for(m.group(0), kind), m.group(0))
            )

    _add(_DMS_SPACE_PAIR_RE, "dms_space")
    _add(_DMS_SPACE_ONE_RE, "dms_space")
    _add(_DMS_DEG_RE, "dms_deg")
    _add(_DEG_ONLY_RE, "deg_only")
    _add(_PAIR_RE, "pair")
    _add(_PHRASE_RE, "phrase")
    _add(_DEC_LETTER_RE, "dec_letter")
    _add(_KW_RE, "kw")

    # sort by (start, -end) so the widest match at a position leads; a
    # strictly-inner later match is subsumed by the merged span. On an
    # extension the higher-specificity representation wins (dms > signed /
    # alternate > decimal).
    candidates.sort(key=lambda c: (c[0], -c[1]))
    rank = {"dms": 3, "signed": 2, "alternate": 2, "decimal": 1}
    merged = []
    for start, end, rep, _snippet in candidates:
        if merged and start <= merged[-1][1]:
            if end > merged[-1][1]:
                prev_start, prev_rep = merged[-1][0], merged[-1][2]
                if rank.get(rep, 0) > rank.get(prev_rep, 0):
                    prev_rep = rep
                merged[-1] = (prev_start, end, prev_rep, text[prev_start:end])
        else:
            merged.append((start, end, rep, text[start:end]))

    return [
        {"representation": rep, "snippet": snip, "span": (start, end)}
        for start, end, rep, snip in merged
    ]


# --- catalogue-echo math ------------------------------------------------------

def _catalogue_refs(record: dict) -> list:
    """The record's own lat/lon as floats (empty list when absent/unparseable)."""
    refs = []
    for key in ("lat", "lon", "latitude", "longitude"):
        v = record.get(key)
        if isinstance(v, (int, float)):
            refs.append(float(v))
        elif isinstance(v, str):
            try:
                refs.append(float(v.strip()))
            except ValueError:
                pass
    return refs


def _string_forms(record: dict) -> list:
    """Raw string forms of the record's own coordinates (verbatim-contains test)."""
    forms = []
    for key in ("lat", "lon", "latitude", "longitude", "coord", "coordinates"):
        v = record.get(key)
        if v is not None and str(v).strip():
            forms.append(str(v).strip())
    return forms


def _decimal_values(snippet: str) -> list:
    """Decimal-degree values represented by every coordinate token in snippet.

    DMS fragments are converted (deg + min/60 + sec/3600) and S/W hemisphere
    letters flip the sign of positive magnitudes. Plain decimals are taken
    as-is, with a trailing NSEW letter applied the same way ("1.34W" -> -1.34);
    an already-negative magnitude is never re-signed.
    """
    vals = []
    # degree-mark DMS fragments: 25°34'S / 32°58'E / 25°34'30" (a standalone
    # trailing quote before the hemisphere letter is handled explicitly)
    for m in re.finditer(
        r"(\d{1,3})\s*[°º]\s*(\d{1,2})(?:\s*['´′]\s*(\d{1,2}))?\s*['´′]?\s?([NSEW])?",
        snippet,
        re.I,
    ):
        v = int(m.group(1)) + int(m.group(2)) / 60
        if m.group(3):
            v += int(m.group(3)) / 3600
        if m.group(4) and m.group(4).upper() in ("S", "W"):
            v = -v
        vals.append(v)
    if vals:
        return vals
    # space-separated DMS: 25 34 S / 32 58 E
    for m in re.finditer(
        r"(\d{1,3})\s+(\d{1,2})(?:\s+(\d{1,2}))?\s+([NSEW])\b", snippet, re.I
    ):
        v = int(m.group(1)) + int(m.group(2)) / 60
        if m.group(3):
            v += int(m.group(3)) / 3600
        if m.group(4).upper() in ("S", "W"):
            v = -v
        vals.append(v)
    if vals:
        return vals
    # degree-only marks: 59.89° / 59.89°W (letter after the mark flips sign)
    for m in re.finditer(
        r"-?\d{1,3}(?:\.\d+)?\s*[°º]\s?([NSEW])?", snippet, re.I
    ):
        num = re.match(r"-?\d+(?:\.\d+)?", m.group(0)).group(0)
        v = float(num)
        letter = m.group(1)
        if letter and letter.upper() in ("S", "W") and v > 0:
            v = -v
        vals.append(v)
    if vals:
        return vals
    # plain decimals, with an optional adjacent NSEW letter
    for m in re.finditer(r"-?\d+\.\d+(?:\s?[NSEW])?", snippet, re.I):
        tok = m.group(0)
        num = re.match(r"-?\d+\.\d+", tok).group(0)
        v = float(num)
        letter = tok[len(num):].strip()
        if letter.upper() in ("S", "W") and v > 0:
            v = -v
        vals.append(v)
    if vals:
        return vals
    # K4-CG-04: bare integer coordinate forms (e.g. "lon: 200") that no
    # decimal/DMS branch captured. Only when the token is a standalone
    # integer possibly followed by an NSEW hemisphere letter.
    for m in re.finditer(r"-?\d{1,5}(?:\s?[NSEW])?(?!\d)", snippet):
        tok = m.group(0)
        num = re.match(r"-?\d+", tok).group(0)
        v = float(num)
        letter = tok[len(num):].strip()
        if letter.upper() in ("S", "W") and v > 0:
            v = -v
        vals.append(v)
    return vals


def _in_valid_range(vals: list) -> bool:
    """True iff every coordinate value lies within the valid coordinate range.

    A latitude/longitude component is only ever in [-180, 180] (latitude is
    stricter at [-90, 90], but the union bound is the hard gate). Any snippet
    containing an impossible value (999.0, 200.0, 1000.5) is therefore NEVER
    a legitimate catalogue echo — it is a NEW/altered coordinate and is
    rejected (K4-CG-01 / K4-CG-02).
    """
    for v in vals:
        if v is None or v != v:  # NaN
            return False
        if not (-180.0 <= v <= 180.0):
            return False
    return True


def _is_echo(snippet: str, record: dict, tol: float = ECHO_TOLERANCE_DEG) -> bool:
    """True iff every coordinate value in snippet is a catalogue echo.

    Echo = within `tol` of the record's own lat/lon, or the record's raw
    coordinate string form appears verbatim in the snippet. A snippet that
    contains ANY out-of-range value can never be an echo (it is a new
    coordinate and must be rejected); a record with no parseable lat/lon and
    no raw string form has no echo basis at all.
    """
    refs = _catalogue_refs(record)
    vals = _decimal_values(snippet)

    # Range gate (K4-CG-01/02): an impossible value anywhere in the snippet
    # disqualifies it as a pure echo, even if a verbatim record string form
    # also appears (e.g. "59.89, 999.0" echoing record form "59.89").
    if vals and not _in_valid_range(vals):
        return False

    # Verbatim string-form echo: the record's own raw coordinate string
    # appears in the snippet. This covers DMS/string records that
    # _catalogue_refs() cannot parse to floats (K4-CG-06). Only trusted when
    # no impossible value is present (already gated above).
    forms = _string_forms(record)
    if forms and any(f in snippet for f in forms):
        return True

    if not refs:
        return False
    if not vals:
        # No decimal values and no verbatim form -> no echo basis.
        return False
    return all(any(abs(v - r) <= tol for r in refs) for v in vals)


# --- suggested_fields key backstop ---------------------------------------------

# A coordinate-named key (the schema has none of these — any is a violation).
# 'lat' is guarded by the lookbehind so ordinary words like "latest" do not
# trip it; "location_context" (a mapped region field, not a coordinate) does
# not contain any of these stems.
_COORD_KEY_RE = re.compile(
    r"(?<![a-z])(?:lat|lon|latitude|longitude|coord(?:inate[s])?|position|"
    r"geoloc\w*|gps|datum|coords)\b"
)


def _is_coordinate_key(key) -> bool:
    """True when a suggested_fields key is coordinate-named."""
    return bool(_COORD_KEY_RE.search(str(key).lower()))


def check_no_new_coordinates(parsed: dict, record: dict) -> dict:
    """Apply the G3 coordinate-safety policy to a parsed enrichment output.

    Returns CHECK_RESULT {"ok": bool, "errors": [str], "flags": [str]}:
      errors (hard reject, ok=False):
        coordinate_in_suggested_field     any coordinate (echo or new) in a
                                           suggested value/evidence string
        coordinate_key_in_suggested_fields a coordinate-named key in
                                           suggested_fields
        new_coordinate_in_text            a NEW (non-echo) coordinate in
                                           generated_description or
                                           uncertainty_notes
      flags (warning, ok stays True):
        coordinate_echo_in_text           catalogue echo inside
                                           generated_description or
                                           uncertainty_notes
    """
    parsed = parsed if isinstance(parsed, dict) else {}
    record = record if isinstance(record, dict) else {}

    errors = []
    flags = []

    suggested = parsed.get("suggested_fields")
    if not isinstance(suggested, dict):
        suggested = {}

    for key in sorted(suggested):
        if _is_coordinate_key(key):
            errors.append("coordinate_key_in_suggested_fields")

    for key in sorted(suggested):
        item = suggested[key]
        if not isinstance(item, dict):
            continue
        for sub in ("value", "evidence"):
            raw = item.get(sub)
            if raw is None:
                continue
            text = raw if isinstance(raw, str) else str(raw)
            if scan_coordinates(text):
                # ANY coordinate in a suggested field rejects — the output
                # schema has no coordinate keys, so even a catalogue echo here
                # is an immutable-field violation.
                errors.append("coordinate_in_suggested_field")
                break
        if "coordinate_in_suggested_field" in errors:
            break

    for field in ("generated_description", "uncertainty_notes"):
        text = parsed.get(field)
        if not isinstance(text, str):
            continue
        for hit in scan_coordinates(text):
            if _is_echo(hit["snippet"], record):
                if "coordinate_echo_in_text" not in flags:
                    flags.append("coordinate_echo_in_text")
            else:
                if "new_coordinate_in_text" not in errors:
                    errors.append("new_coordinate_in_text")

    return {"ok": not errors, "errors": errors, "flags": flags}
