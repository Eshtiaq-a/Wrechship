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

from .contracts import RetrievedSource, publisher_family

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
    if not s or s.lower() in ("unknown", "n/a", "none", "null", "-"):
        return None

    # Preserve ancient/historical era strings (e.g. "Late 7th century BC", "1st century AD", "1940s")
    if re.search(r"\b(?:bc|bce|ad|ce|century|dynasty|bronze age)\b|\b1[5-9]\d0s\b|\b20[0-2]0s\b", s, re.I):
        return {"year": None, "month": None, "day": None, "precision": "era", "iso": s}

    # YYYY-MM-DD (validate real calendar date)
    m = re.search(r"\b(1[5-9]\d{2}|20[0-2]\d)-(\d{1,2})-(\d{1,2})\b", s)
    if m:
        y, mo, da = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            date(y, mo, da)
            return {"year": y, "month": mo, "day": da, "precision": "day", "iso": f"{y:04d}-{mo:02d}-{da:02d}"}
        except ValueError:
            pass

    # ISO YYYY-MM (month precision — previously fell through to year-only!)
    m = re.search(r"\b(1[5-9]\d{2}|20[0-2]\d)-(0[1-9]|1[0-2])\b(?!-\d)", s)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        return {"year": y, "month": mo, "day": None, "precision": "month", "iso": f"{y:04d}-{mo:02d}"}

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


def extract_all_dates_from_passage(passage: str, *, strict_loss_only: bool = False) -> list[dict[str, Any]]:
    """Extract historical dates from a passage, prioritizing sinking/loss dates over launch/career/discovery dates.

    When strict_loss_only=True (used when recovering a missing/Unknown catalogue date), ONLY dates from
    explicit loss/sinking sentences without discovery/build/launch/hijacking cues are returned.
    """
    text = str(passage or "")
    loss_cue = re.compile(
        r"\b(sank|sunk|sinking|torpedoed|foundered|capsized|grounded|ran aground|wrecked|scuttled|bombed|mined|destroyed|lost at sea|collided and sank|went down|broke in two)\b",
        re.I,
    )
    non_loss_cue = re.compile(
        r"\b(ordered|keel|launched|laid down|built in|completed|christened|commissioned|decommissioned|recommissioned|entered service|transferred to|discovered|found in|excavated|raised in|recovered in|salvaged|hijacked|seized|patrol|voyage|departed|sailed from|set sail|refit|renamed|scrapped|broken up|published|report published|issued on|last updated|updated on|released on)\b",
        re.I,
    )
    active_sink_other = re.compile(
        r"\b(?:(?:she|it)\s+(?:sank|torpedoed|destroyed|sunk)|helped\s+(?:to\s+)?sink|aircraft\s+(?:sank|helped\s+sink)|submarine\s+sank\s+the\s+oiler)\s+(?:the\s+)?(?:hms|uss|ss|mv|sms|u-\d+|german|british|american|japanese|italian|merchant|cargo|submarine|oiler|cruiser)?",
        re.I,
    )

    candidates: list[tuple[int, dict[str, Any]]] = []
    seen_iso: set[str] = set()
    context_year: Optional[int] = None
    for sent in re.split(r"(?<=[.!?])\s+", text):
        has_loss = bool(loss_cue.search(sent)) and not bool(active_sink_other.search(sent))
        has_non_loss = bool(non_loss_cue.search(sent))
        sent_years = re.findall(r"\b(1[5-9]\d{2}|20[0-2]\d)\b", sent)
        if sent_years:
            context_year = int(sent_years[-1])
        if strict_loss_only:
            if not has_loss or has_non_loss:
                continue
            priority = 3
        else:
            if has_loss and not has_non_loss:
                priority = 3
            elif has_loss:
                priority = 2
            elif has_non_loss:
                # Never emit pure launch/build/commission dates as sinking contradictions!
                continue
            else:
                priority = 1
        is_loss_flag = priority >= 2
        for pat in (
            r"\b(1[5-9]\d{2}|20[0-2]\d)-(\d{1,2})-(\d{1,2})\b",
            r"\b\d{1,2}\s+[A-Za-z]+\s+(?:1[5-9]\d{2}|20[0-2]\d)\b",
            r"\b[A-Za-z]+\s+\d{1,2},?\s+(?:1[5-9]\d{2}|20[0-2]\d)\b",
            r"\b[A-Za-z]+\s+(?:1[5-9]\d{2}|20[0-2]\d)\b",
        ):
            for m in re.finditer(pat, sent):
                pd = parse_historical_date(m.group(0))
                if pd and pd.get("year") is not None and pd["iso"] not in seen_iso:
                    seen_iso.add(pd["iso"])
                    pd["is_loss"] = is_loss_flag
                    candidates.append((priority, pd))
        # Cross-sentence year inheritance for yearless day+month ("On 5 April", "evening of 8 May") & anaphoric month ("that November")
        inh_year = int(sent_years[-1]) if sent_years else context_year
        if inh_year is not None:
            for pat_dm in (
                r"\b(\d{1,2})\s+([A-Za-z]+)\b(?!\s+(?:1[5-9]\d{2}|20[0-2]\d))",
                r"\b([A-Za-z]+)\s+(\d{1,2})\b(?!,?\s+(?:1[5-9]\d{2}|20[0-2]\d))",
            ):
                for m in re.finditer(pat_dm, sent):
                    g1, g2 = m.group(1), m.group(2)
                    if g1.isdigit():
                        da, mo = int(g1), MONTH_MAP.get(g2.lower())
                    else:
                        mo, da = MONTH_MAP.get(g1.lower()), int(g2)
                    if mo and 1 <= da <= 31:
                        iso = f"{inh_year:04d}-{mo:02d}-{da:02d}"
                        if iso not in seen_iso:
                            seen_iso.add(iso)
                            candidates.append((priority, {"year": inh_year, "month": mo, "day": da, "precision": "day", "iso": iso, "is_loss": is_loss_flag}))
            if is_loss_flag:
                for m in re.finditer(r"\b(?:in|that|during|of)\s+(january|february|march|april|may|june|july|august|september|october|november|december)\b", sent, re.I):
                    mo = MONTH_MAP.get(m.group(1).lower())
                    if mo:
                        iso = f"{inh_year:04d}-{mo:02d}"
                        if iso not in seen_iso:
                            seen_iso.add(iso)
                            candidates.append((priority, {"year": inh_year, "month": mo, "day": None, "precision": "month", "iso": iso, "is_loss": True}))
    if not candidates and not strict_loss_only:
        # Only fall back to first date in text if the sentence containing it is NOT a pure launch/laid-down/commission sentence
        for sent in re.split(r"(?<=[.!?])\s+", text):
            if non_loss_cue.search(sent) and not loss_cue.search(sent):
                continue
            fallback = parse_historical_date(sent)
            if fallback and fallback.get("year") is not None:
                return [fallback]
    candidates.sort(key=lambda pair: (pair[0], {"day": 3, "month": 2, "year": 1}.get(pair[1]["precision"], 0)), reverse=True)
    return [pd for _, pd in candidates]


def extract_all_casualties_from_passage(passage: str, *, target_year: Optional[int] = None) -> list[int]:
    """Extract documented death tolls from retrieved passage text, excluding wounded, survivors, comparison ships, and dates."""
    text = str(passage or "")
    # Split into sentences and skip comparison-ship sentences (e.g. "worst since Admiral Nakhimov (423)")
    kept_sents: list[str] = []
    for sent in re.split(r"(?<=[.!?])\s+", text):
        if re.search(r"\b(?:worst|deadliest|second only to|since the sinking of|compared to|surpassing)\b", sent, re.I):
            continue
        # If target_year is known and sentence explicitly names a DIFFERENT year (e.g. 1941 Pearl Harbor on 1947 tow), skip it
        if target_year is not None:
            s_years = [int(y) for y in re.findall(r"\b(1[5-9]\d{2}|20[0-2]\d)\b", sent)]
            if s_years and all(abs(y - target_year) > 1 for y in s_years):
                continue
        kept_sents.append(sent)
    filtered = " ".join(kept_sents)

    # Mask survivor/rescued, wounded/injured, reported-missing, AND equipment/aircraft losses (e.g. "46 aircraft lost")
    masked = re.sub(
        r"\b(?:only\s+|around\s+|about\s+|approximately\s+|over\s+|up to\s+)?\d[\d,]*\s+(?:people|passengers|crew(?:\s+members)?|sailors|men|persons|souls|others|aboard)?\s*(?:were\s+|are\s+)?(?:reported\s+)?(?:survived|survivors|saved|rescued|picked up|wounded|injured|hurt|hospitalized|made it ashore|reached shore|missing)\b",
        " ",
        filtered,
        flags=re.I,
    )
    masked = re.sub(
        r"\b\d[\d,]*\s+(?:aircraft|planes?|fighters?|bombers?|helicopters?|boats?|lifeboats?|guns?|torpedoes?|anchors?|masts?)\b",
        " ",
        masked,
        flags=re.I,
    )
    masked = re.sub(
        r"\b(?:and\s+|with\s+)?(?:wounded|injured|survivors?|rescued|saved)\s*(?:[:of]+)?\s*\d[\d,]*\b",
        " ",
        masked,
        flags=re.I,
    )
    # Mask calendar month-day phrases (e.g. "March 25" or "25 March") so day numbers aren't parsed as deaths
    month_pat = "|".join(MONTH_MAP.keys())
    masked = re.sub(rf"\b(?:(?:{month_pat})\s+\d{{1,2}}|\d{{1,2}}\s+(?:{month_pat}))\b", " ", masked, flags=re.I)

    patterns = (
        r"\b(?:approximately|about|over|around|more than|estimated|nearly|at least|between)?\s*(\d{1,3}(?:,\d{3})+|\d{1,5})(?:\s*(?:to|and|[-–—])\s*(\d{1,3}(?:,\d{3})+|\d{1,5}))?\s+(?:fatalities|deaths|dead|killed|perished|lives lost)\b",
        r"(?:killing|killed|lives lost|lost (?:their )?(?:lives|men|crew|passengers|souls|sailors|hands)|died|deaths|fatalities|perished|death toll(?:\s+of)?)[^.\n]{0,45}?\b(?:approximately|about|over|around|more than|estimated|nearly|at least|between|~)?\s*(\d{1,3}(?:,\d{3})+|\d{1,5})(?:\s*(?:to|and|[-–—])\s*(\d{1,3}(?:,\d{3})+|\d{1,5}))?\b",
        r"\b(?:approximately|about|over|around|more than|estimated|nearly|at least|between)?\s*(\d{1,3}(?:,\d{3})+|\d{1,5})(?:\s*(?:to|and|[-–—])\s*(\d{1,3}(?:,\d{3})+|\d{1,5}))?\s+(?:people|passengers|crew|sailors|men|lives|persons|souls)\s+(?:died|perished|were killed|lost their lives|drowned)",
    )
    found: list[int] = []
    seen: set[int] = set()
    for pat in patterns:
        for m in re.finditer(pat, masked, flags=re.I):
            for grp in (m.group(1), m.group(2)):
                if not grp:
                    continue
                try:
                    val = int(grp.replace(",", ""))
                    if 1700 <= val <= 2035 and "," not in grp:
                        span_start = max(0, m.start() - 24)
                        ctx = masked[span_start : m.end() + 24].lower()
                        if target_year is not None and val == target_year:
                            continue
                        if re.search(rf"\b(?:in|on|since|by|from|around|circa|year|of|{month_pat})\s+{val}\b", ctx):
                            continue
                    if 0 <= val <= 20000 and val not in seen:
                        seen.add(val)
                        found.append(val)
                except ValueError:
                    pass
    found.sort(reverse=True)
    return found


def extract_casualties_from_passage(passage: str) -> Optional[int]:
    """Return the primary (largest total) casualty figure from a passage."""
    vals = extract_all_casualties_from_passage(passage)
    return vals[0] if vals else None


def reconcile_dates(
    orig_raw: Any,
    ext_dates: list[tuple[dict[str, Any], str]],
) -> dict[str, Any]:
    """Reconcile catalogue date against external retrieved dates."""
    orig = parse_historical_date(orig_raw)
    # Never overwrite a valid ancient/historical era (e.g. "Late 7th century BC", "1940s") with a modern discovery year!
    if orig and orig.get("precision") == "era":
        return {
            "status": "PRESERVED",
            "resolved_date": orig["iso"],
            "contradiction": False,
            "note": f"Preserved historical/ancient era '{orig['iso']}'.",
            "source_url": None,
        }
    if not ext_dates:
        return {
            "status": "PRESERVED" if orig else "UNRESOLVED",
            "resolved_date": orig["iso"] if orig else None,
            "contradiction": False,
            "note": "No external date retrieved; preserved existing date." if orig else "Date remains unknown.",
            "source_url": None,
        }

    # Prefer the most precise external date (day > month > year); if orig is present,
    # check same-year / adjacent-year candidates first so launch dates do not shadow sinking dates.
    prec_rank = {"day": 3, "month": 2, "year": 1}
    if orig:
        same_year = [pair for pair in ext_dates if pair[0]["year"] == orig["year"]]
        if same_year:
            def _same_year_key(pair: tuple[dict[str, Any], str]) -> tuple[int, int, int]:
                ext = pair[0]
                is_loss = 1 if ext.get("is_loss") else 0
                pr = prec_rank.get(ext["precision"], 0)
                if orig["precision"] == "day" and ext["precision"] == "day":
                    try:
                        d1 = date(orig["year"], orig["month"], orig["day"])
                        d2 = date(ext["year"], ext["month"], ext["day"])
                        return (is_loss, pr, -abs((d1 - d2).days))
                    except ValueError:
                        pass
                if orig.get("month") is not None and ext.get("month") is not None:
                    return (is_loss, pr, -abs(orig["month"] - ext["month"]))
                return (is_loss, pr, 0)
            best_ext, best_url = max(same_year, key=_same_year_key)
        else:
            best_ext, best_url = max(ext_dates, key=lambda pair: (1 if pair[0].get("is_loss") else 0, prec_rank.get(pair[0]["precision"], 0)))
    else:
        best_ext, best_url = max(ext_dates, key=lambda pair: prec_rank.get(pair[0]["precision"], 0))

    if not orig:
        return {
            "status": "RECOVERED",
            "resolved_date": best_ext["iso"],
            "contradiction": False,
            "note": f"Recovered missing date {best_ext['iso']} from {best_url}.",
            "source_url": best_url,
        }

    # Check for multi-source consensus correction ONLY when >= 2 independent publisher families agree!
    iso_to_urls: dict[str, set[str]] = {}
    iso_to_pd: dict[str, dict[str, Any]] = {}
    for pd, url in ext_dates:
        iso_to_urls.setdefault(pd["iso"], set()).add(url)
        iso_to_pd[pd["iso"]] = pd
    consensus = [
        (iso, sorted(urls))
        for iso, urls in iso_to_urls.items()
        if len({publisher_family(u) for u in urls}) >= 2
        and prec_rank.get(iso_to_pd[iso]["precision"], 0) >= prec_rank.get(orig["precision"], 1)
    ]
    consensus.sort(key=lambda item: (len({publisher_family(u) for u in item[1]}), prec_rank.get(iso_to_pd[item[0]]["precision"], 0)), reverse=True)

    # Same year: check precision refinement (verifying month equality!) or +/- 2 day reporting variance
    if orig["year"] == best_ext["year"]:
        if prec_rank[best_ext["precision"]] > prec_rank[orig["precision"]]:
            if orig["precision"] == "month" and best_ext.get("month") is not None and orig["month"] != best_ext["month"]:
                return {
                    "status": "MATERIAL_CONTRADICTION",
                    "resolved_date": orig["iso"],
                    "contradiction": True,
                    "note": f"Material same-year month contradiction during refinement: catalogue={orig['iso']} vs retrieved={best_ext['iso']} ({best_url}).",
                    "source_url": best_url,
                }
            return {
                "status": "PRECISION_REFINEMENT",
                "resolved_date": best_ext["iso"],
                "contradiction": False,
                "note": f"Refined date precision from {orig['iso']} to {best_ext['iso']} ({best_url}).",
                "source_url": best_url,
            }
        if orig["precision"] == "day" and best_ext["precision"] == "month" and orig["month"] != best_ext["month"]:
            return {
                "status": "MATERIAL_CONTRADICTION",
                "resolved_date": orig["iso"],
                "contradiction": True,
                "note": f"Material same-year month contradiction: catalogue={orig['iso']} vs retrieved={best_ext['iso']} ({best_url}).",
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
                if consensus:
                    c_iso, c_urls = consensus[0]
                    return {
                        "status": "CORROBORATED_CORRECTION",
                        "resolved_date": c_iso,
                        "contradiction": False,
                        "note": f"Corrected catalogue date from {orig['iso']} to multi-source verified {c_iso} ({len(c_urls)} sources).",
                        "source_url": c_urls[0],
                        "corroborating_urls": c_urls,
                    }
                return {
                    "status": "MATERIAL_CONTRADICTION",
                    "resolved_date": orig["iso"],
                    "contradiction": True,
                    "note": f"Material same-year date contradiction ({delta} days apart): catalogue={orig['iso']} vs retrieved={best_ext['iso']} ({best_url}).",
                    "source_url": best_url,
                }
            except ValueError:
                pass
        if orig["precision"] == "month" and best_ext["precision"] == "month" and orig["month"] != best_ext["month"]:
            if consensus:
                c_iso, c_urls = consensus[0]
                return {
                    "status": "CORROBORATED_CORRECTION",
                    "resolved_date": c_iso,
                    "contradiction": False,
                    "note": f"Corrected catalogue date from {orig['iso']} to multi-source verified {c_iso} ({len(c_urls)} sources).",
                    "source_url": c_urls[0],
                    "corroborating_urls": c_urls,
                }
            return {
                "status": "MATERIAL_CONTRADICTION",
                "resolved_date": orig["iso"],
                "contradiction": True,
                "note": f"Material same-year month contradiction: catalogue={orig['iso']} vs retrieved={best_ext['iso']} ({best_url}).",
                "source_url": best_url,
            }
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

    # Multi-source consensus correction for genuine catalogue date errors (e.g. MV Sinar Bangun 2016 -> 2018)
    if consensus:
        c_iso, c_urls = consensus[0]
        return {
            "status": "CORROBORATED_CORRECTION",
            "resolved_date": c_iso,
            "contradiction": False,
            "note": f"Corrected catalogue date from {orig['iso']} to multi-source verified {c_iso} ({len(c_urls)} sources).",
            "source_url": c_urls[0],
            "corroborating_urls": c_urls,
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

    # Check ALL retrieved casualty figures to avoid false contradictions from subgroup counts
    # (e.g., "128 Americans" vs total "1,198" on RMS Lusitania).
    best_pair = min(ext_counts, key=lambda pair: abs(orig - pair[0]))
    ext_val, ext_url = best_pair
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

    # Multi-source consensus correction ONLY when >= 2 independent publisher families agree on a casualty count within 15%
    distinct_families = {publisher_family(u) for _, u in ext_counts}
    if len(distinct_families) >= 2:
        # Check if multiple publisher families agree closely with each other on an external casualty count
        url_best: dict[str, int] = {}
        for val, u in ext_counts:
            url_best.setdefault(u, val)
        vals = list(url_best.values())
        if vals:
            median_val = sorted(vals)[len(vals) // 2]
            agreeing = [u for u, v in url_best.items() if abs(v - median_val) <= max(15, int(max(v, median_val, 1) * 0.15))]
            if len({publisher_family(u) for u in agreeing}) >= 2:
                return {
                    "status": "CORROBORATED_CORRECTION",
                    "resolved_deaths": median_val,
                    "contradiction": False,
                    "note": f"Corrected catalogue deaths from {orig} to multi-source verified {median_val} ({len(agreeing)} sources).",
                    "source_url": agreeing[0],
                    "corroborating_urls": agreeing,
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

    orig_parsed = parse_historical_date(record.get("date"))
    orig_missing = orig_parsed is None
    target_year = orig_parsed.get("year") if orig_parsed else None

    for s in matched_sources:
        if not s.ok or s.source_tier > 3:
            continue
        passages.append(s.passage)
        sf = s.structured_facts or {}
        # Never treat OpenAlex academic paper publication_year as a shipwreck date
        # Also skip modern discovery/recovery dates on ancient/archaeological wrecks (BC/AD/Roman/ancient/century)
        is_ancient_passage = bool(re.search(r"\b(?:bc|bce|1st century|ancient\s+(?:greek|roman|phoenician|ship)|roman\s+ships?|bronze age|song dynasty|ming dynasty)\b", s.passage, re.I))
        if s.source_type != "academic_institution" and not (orig_missing and is_ancient_passage):
            for dk in ("sinking_date", "point_in_time", "date"):
                if sf.get(dk):
                    pd = parse_historical_date(sf[dk])
                    if pd and pd.get("year") is not None:
                        if dk == "sinking_date":
                            pd["is_loss"] = True
                        ext_dates.append((pd, s.url))
            # When recovering a missing date, require strict_loss_only=True so build/launch/discovery dates are never chosen!
            for pd_text in extract_all_dates_from_passage(s.passage, strict_loss_only=orig_missing):
                ext_dates.append((pd_text, s.url))

        if isinstance(sf.get("deaths"), int):
            # Only trust Wikidata P1120 if no year clash with the target incident (and not a towed-hulk sinking like USS Oklahoma 1947)
            wd_yr = None
            for dk in ("sinking_date", "point_in_time"):
                if sf.get(dk):
                    p = parse_historical_date(sf[dk])
                    if p and p.get("year"):
                        wd_yr = p["year"]
                        break
            is_unmanned_tow = bool(re.search(r"\b(?:under tow|being towed|hulk)\b", str(record.get("desc") or ""), re.I))
            if not is_unmanned_tow and (target_year is None or wd_yr is None or abs(wd_yr - target_year) <= 1):
                ext_deaths.append((sf["deaths"], s.url))
        for c_text in extract_all_casualties_from_passage(s.passage, target_year=target_year):
            ext_deaths.append((c_text, s.url))

    # Guard against partial confirmed-bodies undercounts (e.g. "3 confirmed dead and 164 missing" or "39 crew missing")
    combined_passages = " ".join(passages)
    missing_counts = [
        int(m.group(1).replace(",", ""))
        for m in re.finditer(
            r"\b(\d{1,3}(?:,\d{3})+|\d{1,5})\s+(?:people|passengers|crew(?:\s+members)?|sailors|men|persons|souls|others)?\s*(?:remain\s+)?(?:missing|presumed dead|unaccounted for)\b",
            combined_passages,
            flags=re.I,
        )
    ]
    if missing_counts and parse_casualty_count(record.get("deaths")) is None and ext_deaths:
        max_missing = max(missing_counts)
        top_val = max(v for v, _ in ext_deaths)
        # If a passage reports a much larger missing/presumed-dead toll than confirmed bodies recovered, do NOT write the partial subset!
        if max_missing > top_val:
            ext_deaths = []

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
