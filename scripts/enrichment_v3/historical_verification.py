#!/usr/bin/env python3
"""
A5 (Historical Verification Agent) — Date, Casualty & Vessel Class Reconciliation.

Distinguishes genuine material contradictions from compatible historical differences:
  - Date precision: "1912" vs "1912-04-15" -> PRECISION_REFINEMENT (not a contradiction!)
  - Date timezone/reporting: "1912-04-14" vs "1912-04-15" -> MINOR_REPORTING_VARIANCE
  - Casualty conventions: 1500 vs 1501 vs 1517 -> COMPATIBLE_ESTIMATE_VARIANCE
  - Vessel class ontology: "ocean liner" / "passenger ship" <-> "ferry"
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Optional

from .contracts import RetrievedSource

# Compatible vessel classification ontology
VESSEL_CLASS_ONTOLOGY: dict[str, tuple[str, ...]] = {
    "ferry": (
        "ferry", "passenger", "ocean liner", "liner", "cruise ship", "steamship",
        "passenger ship", "mail ship", "troopship", "emigrant ship", "ro-ro",
        "riverboat", "steamer", "packet",
    ),
    "military": (
        "military", "warship", "battleship", "cruiser", "destroyer", "frigate",
        "corvette", "aircraft carrier", "escort", "minesweeper", "gunboat",
        "sloop", "torpedo boat", "patrol", "naval", "dreadnought", "battlecruiser",
        "amphibious", "landing ship", "auxiliary cruiser", "armored cruiser",
        "hospital ship", "ironclad", "ship of the line", "galleon",
    ),
    "submarine": (
        "submarine", "submersible", "u-boat", "u boat", "underwater", "sub",
    ),
    "cargo": (
        "cargo", "merchant", "freighter", "bulk carrier", "container ship",
        "collier", "trawler", "fishing", "tanker", "oil tanker", "schooner",
        "barque", "brig", "clipper", "coaster", "barge", "tug", "liberty ship",
        "ore carrier", "grain ship", "tramp steamer", "merchantman",
    ),
    "enviro": (
        "enviro", "environmental", "oil spill", "supertanker", "tanker", "chemical tanker",
        "ecological", "pollution",
    ),
    "other": (
        "other", "yacht", "research vessel", "icebreaker", "dredger", "cable layer",
        "lightship", "whaler", "expedition", "training ship",
    ),
}

MONTH_MAP = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6,
    "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}


def parse_historical_date(raw: Any) -> Optional[dict[str, Any]]:
    """Parse ISO, month-year, natural English, or year-only dates with explicit precision."""
    s = str(raw or "").strip()
    if not s or s.lower() in ("unknown", "n/a", "none", "null"):
        return None

    # YYYY-MM-DD
    m = re.search(r"\b(1[5-9]\d{2}|20[0-2]\d)-(\d{1,2})-(\d{1,2})\b", s)
    if m:
        y, mo, da = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= da <= 31:
            return {"year": y, "month": mo, "day": da, "precision": "day", "iso": f"{y:04d}-{mo:02d}-{da:02d}"}

    # DD Month YYYY (e.g. "15 April 1912")
    m = re.search(r"\b(\d{1,2})\s+([A-Za-z]+)\s+(1[5-9]\d{2}|20[0-2]\d)\b", s)
    if m and m.group(2).lower() in MONTH_MAP:
        da, mo, y = int(m.group(1)), MONTH_MAP[m.group(2).lower()], int(m.group(3))
        if 1 <= da <= 31:
            return {"year": y, "month": mo, "day": da, "precision": "day", "iso": f"{y:04d}-{mo:02d}-{da:02d}"}

    # Month DD, YYYY (e.g. "April 15, 1912")
    m = re.search(r"\b([A-Za-z]+)\s+(\d{1,2}),?\s+(1[5-9]\d{2}|20[0-2]\d)\b", s)
    if m and m.group(1).lower() in MONTH_MAP:
        mo, da, y = MONTH_MAP[m.group(1).lower()], int(m.group(2)), int(m.group(3))
        if 1 <= da <= 31:
            return {"year": y, "month": mo, "day": da, "precision": "day", "iso": f"{y:04d}-{mo:02d}-{da:02d}"}

    # Month YYYY
    m = re.search(r"\b([A-Za-z]+)\s+(1[5-9]\d{2}|20[0-2]\d)\b", s)
    if m and m.group(1).lower() in MONTH_MAP:
        mo, y = MONTH_MAP[m.group(1).lower()], int(m.group(2))
        return {"year": y, "month": mo, "day": None, "precision": "month", "iso": f"{y:04d}-{mo:02d}"}

    # YYYY only
    m = re.search(r"\b(1[5-9]\d{2}|20[0-2]\d)\b", s)
    if m:
        y = int(m.group(1))
        return {"year": y, "month": None, "day": None, "precision": "year", "iso": f"{y:04d}"}

    return None


def parse_casualty_count(raw: Any) -> Optional[int]:
    """Parse integer or estimated casualty counts ('~1,500', '1500+', '1,517')."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)) and raw >= 0:
        return int(round(raw))
    s = str(raw).strip().lower()
    if not s or s in ("unknown", "n/a", "none", "null"):
        return None
    m = re.search(r"(\d[\d,]*)", s)
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


def extract_casualties_from_passage(passage: str) -> Optional[int]:
    """Extract documented casualty/death figures from retrieved passage text."""
    patterns = (
        r"(?:killing|killed|lost|died|deaths|fatalities|perished|lives lost)[^.\n]{0,45}?\b(?:approximately|about|over|around|more than|estimated|nearly|at least|~)?\s*(\d{1,3}(?:,\d{3})+|\d{1,5})\b",
        r"\b(?:approximately|about|over|around|more than|estimated|nearly|at least)?\s*(\d{1,3}(?:,\d{3})+|\d{1,5})\s+(?:people|passengers|crew|sailors|men|lives|persons|souls)\s+(?:died|perished|were killed|lost their lives|drowned)",
    )
    for pat in patterns:
        m = re.search(pat, str(passage or ""), flags=re.I)
        if m:
            try:
                val = int(m.group(1).replace(",", ""))
                if 0 <= val <= 20000:
                    return val
            except ValueError:
                pass
    return None


def reconcile_dates(
    orig_raw: Any,
    ext_dates: list[tuple[dict[str, Any], str]],
) -> dict[str, Any]:
    """Reconcile catalogue date against external retrieved dates."""
    orig = parse_historical_date(orig_raw)
    if not ext_dates:
        return {
            "status": "PRESERVED" if orig else "UNRESOLVED",
            "resolved_date": orig["iso"] if orig else None,
            "contradiction": False,
            "note": "No external date retrieved; preserved existing date." if orig else "Date remains unknown.",
            "source_url": None,
        }

    # Prefer the most precise external date (day > month > year)
    prec_rank = {"day": 3, "month": 2, "year": 1}
    best_ext, best_url = max(ext_dates, key=lambda pair: prec_rank.get(pair[0]["precision"], 0))

    if not orig:
        return {
            "status": "RECOVERED",
            "resolved_date": best_ext["iso"],
            "contradiction": False,
            "note": f"Recovered missing date {best_ext['iso']} from {best_url}.",
            "source_url": best_url,
        }

    # Same year: check precision refinement or +/- 2 day reporting variance
    if orig["year"] == best_ext["year"]:
        if prec_rank[best_ext["precision"]] > prec_rank[orig["precision"]]:
            return {
                "status": "PRECISION_REFINEMENT",
                "resolved_date": best_ext["iso"],
                "contradiction": False,
                "note": f"Refined date precision from {orig['iso']} to {best_ext['iso']} ({best_url}).",
                "source_url": best_url,
            }
        if orig["precision"] == "day" and best_ext["precision"] == "day":
            try:
                d1 = date(orig["year"], orig["month"], orig["day"])
                d2 = date(best_ext["year"], best_ext["month"], best_ext["day"])
                delta = abs((d1 - d2).days)
                if delta == 0:
                    return {
                        "status": "EXACT_MATCH",
                        "resolved_date": orig["iso"],
                        "contradiction": False,
                        "note": f"Exact date confirmed ({orig['iso']}).",
                        "source_url": best_url,
                    }
                if delta <= 2:
                    return {
                        "status": "MINOR_REPORTING_VARIANCE",
                        "resolved_date": orig["iso"],
                        "contradiction": False,
                        "note": f"Compatible {delta}-day reporting/timezone variance ({orig['iso']} vs {best_ext['iso']}).",
                        "source_url": best_url,
                    }
            except ValueError:
                pass
        return {
            "status": "COMPATIBLE_SAME_YEAR",
            "resolved_date": orig["iso"],
            "contradiction": False,
            "note": f"Same incident year confirmed ({orig['year']}).",
            "source_url": best_url,
        }

    # Adjacent year (+/- 1 year, e.g. Dec 31 / Jan 1 or approximate historical year)
    if abs(orig["year"] - best_ext["year"]) <= 1 and (orig["precision"] == "year" or best_ext["precision"] == "year"):
        return {
            "status": "MINOR_REPORTING_VARIANCE",
            "resolved_date": best_ext["iso"] if prec_rank[best_ext["precision"]] > prec_rank[orig["precision"]] else orig["iso"],
            "contradiction": False,
            "note": f"Compatible 1-year historical approximation ({orig['iso']} vs {best_ext['iso']}).",
            "source_url": best_url,
        }

    # Material multi-year contradiction!
    return {
        "status": "MATERIAL_CONTRADICTION",
        "resolved_date": orig["iso"],
        "contradiction": True,
        "note": f"Material date contradiction: catalogue={orig['iso']} vs retrieved={best_ext['iso']} ({best_url}).",
        "source_url": best_url,
    }


def reconcile_casualties(
    orig_raw: Any,
    ext_counts: list[tuple[int, str]],
) -> dict[str, Any]:
    """Reconcile casualty counts, allowing historical estimate ranges while flagging true contradictions."""
    orig = parse_casualty_count(orig_raw)
    if not ext_counts:
        return {
            "status": "PRESERVED" if orig is not None else "UNKNOWN_OPTIONAL",
            "resolved_deaths": orig,
            "contradiction": False,
            "note": "Preserved existing casualty figure." if orig is not None else "Casualty count optional/unknown.",
            "source_url": None,
        }

    ext_val, ext_url = ext_counts[0]
    if orig is None:
        return {
            "status": "RECOVERED",
            "resolved_deaths": ext_val,
            "contradiction": False,
            "note": f"Recovered documented casualty estimate ({ext_val}) from {ext_url}.",
            "source_url": ext_url,
        }

    diff = abs(orig - ext_val)
    larger = max(orig, ext_val, 1)
    # Historical estimate variance allowance: within max(15, 22% of larger)
    # Covers Titanic 1500 vs 1501 vs 1517, Lusitania 1195 vs 1198, etc.
    if diff == 0:
        return {
            "status": "EXACT_MATCH",
            "resolved_deaths": orig,
            "contradiction": False,
            "note": f"Casualty count confirmed ({orig}).",
            "source_url": ext_url,
        }
    if diff <= max(15, int(larger * 0.22)):
        return {
            "status": "COMPATIBLE_ESTIMATE_VARIANCE",
            "resolved_deaths": orig,
            "contradiction": False,
            "note": f"Compatible historical estimate range: catalogue={orig}, source={ext_val} ({ext_url}).",
            "source_url": ext_url,
        }

    return {
        "status": "MATERIAL_CONTRADICTION",
        "resolved_deaths": orig,
        "contradiction": True,
        "note": f"Material casualty discrepancy: catalogue={orig} vs source={ext_val} ({ext_url}).",
        "source_url": ext_url,
    }


def reconcile_vessel_class(orig_cls: Any, passages: list[str]) -> dict[str, Any]:
    """Verify vessel class compatibility using maritime terminology ontology."""
    cls_key = str(orig_cls or "unknown").strip().lower()
    if cls_key == "passenger_ferry":
        cls_key = "ferry"
    elif cls_key == "cargo_merchant":
        cls_key = "cargo"
    elif cls_key == "environmental":
        cls_key = "enviro"

    combined = " ".join(passages).lower()
    if not combined.strip():
        return {"status": "PRESERVED", "resolved_cls": cls_key, "compatible": True, "note": "Preserved catalogue class."}

    matched_classes = []
    for k, terms in VESSEL_CLASS_ONTOLOGY.items():
        if any(re.search(rf"\b{re.escape(t)}\b", combined) for t in terms):
            matched_classes.append(k)

    if cls_key in ("unknown", "", "other") and matched_classes:
        return {
            "status": "RECOVERED",
            "resolved_cls": matched_classes[0],
            "compatible": True,
            "note": f"Classified vessel as '{matched_classes[0]}' from historical terminology.",
        }

    if not matched_classes or cls_key in matched_classes:
        return {
            "status": "COMPATIBLE",
            "resolved_cls": cls_key,
            "compatible": True,
            "note": f"Vessel classification '{cls_key}' is compatible with historical terminology.",
        }

    # Historical dual-use ships (e.g. passenger liners converted to troopships/hospital ships, tankers in enviro spills)
    dual_use_pairs = {
        frozenset({"ferry", "military"}),
        frozenset({"cargo", "military"}),
        frozenset({"cargo", "enviro"}),
        frozenset({"ferry", "cargo"}),
    }
    if any(frozenset({cls_key, mc}) in dual_use_pairs for mc in matched_classes):
        return {
            "status": "COMPATIBLE_DUAL_USE",
            "resolved_cls": cls_key,
            "compatible": True,
            "note": f"Compatible historical dual-use classification ('{cls_key}' / {matched_classes}).",
        }

    return {
        "status": "TERMINOLOGY_NOTE",
        "resolved_cls": cls_key,
        "compatible": True,
        "note": f"Historical terminology mentions {matched_classes}; preserved catalogue class '{cls_key}'.",
    }


def verify_historical_facts(
    record: dict[str, Any],
    matched_sources: list[RetrievedSource],
) -> dict[str, Any]:
    """Run A5 historical reconciliation across date, casualties, and vessel classification."""
    ext_dates: list[tuple[dict[str, Any], str]] = []
    ext_deaths: list[tuple[int, str]] = []
    passages: list[str] = []

    for s in matched_sources:
        if not s.ok or s.source_tier > 3:
            continue
        passages.append(s.passage)
        sf = s.structured_facts or {}
        for dk in ("sinking_date", "point_in_time"):
            if sf.get(dk):
                pd = parse_historical_date(sf[dk])
                if pd:
                    ext_dates.append((pd, s.url))
        # Also parse explicit sinking/loss dates from passage text
        pd_text = parse_historical_date(s.passage)
        if pd_text:
            ext_dates.append((pd_text, s.url))

        if isinstance(sf.get("deaths"), int):
            ext_deaths.append((sf["deaths"], s.url))
        else:
            c_text = extract_casualties_from_passage(s.passage)
            if c_text is not None:
                ext_deaths.append((c_text, s.url))

    date_rec = reconcile_dates(record.get("date"), ext_dates)
    casualty_rec = reconcile_casualties(record.get("deaths"), ext_deaths)
    class_rec = reconcile_vessel_class(record.get("cls"), passages)

    contradictions = []
    if date_rec["contradiction"]:
        contradictions.append(date_rec["note"])
    if casualty_rec["contradiction"]:
        contradictions.append(casualty_rec["note"])

    if contradictions:
        v_status = "UNRESOLVED_CONTRADICTION"
    elif date_rec["status"] in ("PRECISION_REFINEMENT", "RECOVERED") or casualty_rec["status"] == "RECOVERED":
        v_status = "PRECISION_UPGRADED"
    elif matched_sources:
        v_status = "RECONCILED"
    else:
        v_status = "INSUFFICIENT_DATA"

    notes = [date_rec["note"], casualty_rec["note"], class_rec["note"]]
    return {
        "verification_status": v_status,
        "date_reconciliation": date_rec,
        "casualty_reconciliation": casualty_rec,
        "class_reconciliation": class_rec,
        "material_contradictions": contradictions,
        "reconciliation_notes": [n for n in notes if n],
    }
