#!/usr/bin/env python3
"""
A3 (Vessel Identity Agent) — Alias Resolution, Homonym & Incident Disambiguation.

Responsibilities:
  - Generate historical vessel name aliases and naval/merchant prefixes.
  - Score identity relevance of every retrieved source against the target incident.
  - Distinguish ships with similar names, media/film pages (e.g. Titanic 1997 film),
    and different incidents involving the same vessel.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Optional

from .contracts import RetrievedSource
from .geo_intelligence import haversine_km, is_valid_coord

# Wikidata P31 instance_of Q-IDs that are NEVER an individual shipwreck/vessel
DISQUALIFIED_WIKIDATA_P31 = frozenset({
    "Q5",          # human
    "Q39594",      # bay
    "Q23442",      # island
    "Q37901",      # strait
    "Q7366",       # song
    "Q105543609",  # musical work / composition
    "Q134556",     # single (music)
    "Q559026",     # ship class
    "Q4167410",    # Wikimedia disambiguation page
    "Q22808320",   # Wikimedia human name / set-index disambiguation
    "Q11424",      # film
    "Q482994",     # album
    "Q7725634",    # literary work
    "Q101352",     # family name
    "Q3305213",    # painting (e.g. The Raft of the Medusa)
    "Q515",        # city (e.g. Bukoba)
    "Q3957",       # town (e.g. Arniston)
    "Q532",        # village
    "Q486972",     # human settlement
    "Q4830453",    # business / cruise line
    "Q783794",     # company
    "Q178561",     # battle
    "Q188055",     # siege (e.g. Siege of Zeila)
})

VESSEL_PREFIXES = (
    "rms", "ss", "hms", "mv", "ms", "uss", "ijn", "sms", "hmhs", "hmas",
    "hmcs", "hmnzs", "rfa", "usns", "uscgc", "sv", "fv", "mt", "rv", "tv",
    "ps", "ts", "tts", "tss", "tsms", "km", "st", "m/v", "s/s", "m/s",
    "h.m.s.", "r.m.s.", "u.s.s.",
)

MARITIME_KEYWORDS = (
    "ship", "vessel", "shipwreck", "wreck", "sank", "sunk", "sinking", "sunk by",
    "torpedoed", "foundered", "capsized", "capsizing", "grounded", "ran aground", "collision",
    "maritime", "ocean liner", "steamship", "ferry", "submarine", "destroyer",
    "battleship", "cruiser", "freighter", "tanker", "schooner", "brig", "frigate",
    "corvette", "trawler", "passenger", "cargo", "naval", "nautical", "voyage",
    "iceberg", "mine", "u-boat", "convoy", "lifeboat", "crew", "passengers",
)

NON_MARITIME_DISQUALIFIERS = (
    "film)", "(film)", "soundtrack", "album)", "television series", "video game",
    "novel)", "band)", "football club", "municipality", "politician", "actor",
    "playwright", "disambiguation", "-class ", "class battleship", "class cruiser",
    "class destroyer", "class submarine", "salvaged artifacts",
)

GENERIC_NAME_STOPWORDS = frozenset({
    "shipwreck", "wreck", "possibly", "the", "of", "in", "at", "off", "near",
    "unnamed", "unknown", "unidentified", "vessel", "ship", "boat", "and", "or",
    "for", "from", "with", "canmore", "site", "remains",
})


def normalize_text(raw: str) -> str:
    s = unicodedata.normalize("NFKD", str(raw or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    # Strip apostrophes without breaking words (e.g. "Jun'yō Maru" -> "junyo maru")
    s = s.replace("'", "").replace("\u2019", "").replace("\u2018", "")
    return re.sub(r"[^a-z0-9\s-]", " ", s.lower()).strip()


def strip_vessel_prefix(name: str) -> str:
    # Collapse dotted/slashed naval prefixes like "H.M.S.", "R.M.S.", "M/V" before tokenizing
    collapsed = re.sub(
        r"^\s*(?:h\.m\.s\.|r\.m\.s\.|u\.s\.s\.|s\.s\.|m\.v\.|m\.s\.|m/v|s/s|m/s)\s+",
        "",
        str(name or "").strip(),
        flags=re.I,
    )
    tokens = normalize_text(collapsed).split()
    plain_prefixes = {p.replace(".", "").replace("/", "") for p in VESSEL_PREFIXES}
    while tokens and tokens[0] in plain_prefixes:
        tokens.pop(0)
    return " ".join(tokens)


def generate_vessel_aliases(name: str, cls: str = "") -> list[str]:
    """Generate prioritized search aliases for a vessel name."""
    raw = str(name or "").strip()
    if not raw:
        return []
    aliases: list[str] = []
    seen: set[str] = set()

    def _add(val: str) -> None:
        v = re.sub(r"\s+", " ", val).strip()
        key = v.lower()
        if v and key not in seen:
            seen.add(key)
            aliases.append(v)

    _add(raw)
    # Strip trailing parenthetical qualifiers like "(ship)" or "(1912)"
    no_paren = re.sub(r"\s*\([^)]*\)\s*", " ", raw).strip()
    _add(no_paren)

    # Handle "Possibly ..." / "shipwreck possibly the X"
    m_poss = re.search(r"possibly\s+(?:the\s+)?(.+)$", no_paren, re.I)
    if m_poss:
        _add(m_poss.group(1))

    # Handle "Name - SS" or "Name, SS" inverted catalogue names
    m_inv = re.match(r"^(.+?)[,\s-]+(ss|mv|ms|hms|rms|uss|sms|fv|sv)$", no_paren, re.I)
    if m_inv:
        _add(f"{m_inv.group(2).upper()} {m_inv.group(1).strip()}")
        _add(m_inv.group(1).strip())

    # Base name without prefix
    base = strip_vessel_prefix(no_paren)
    if base and base != no_paren.lower():
        _add(base)

    # Diacritics-folded variant
    ascii_raw = unicodedata.normalize("NFKD", no_paren).encode("ascii", "ignore").decode("ascii").strip()
    _add(ascii_raw)

    # Context-appropriate prefix variants if unprefixed
    if base and base == normalize_text(no_paren):
        c = str(cls or "").lower()
        if c == "ferry":
            _add(f"MV {no_paren}")
            _add(f"SS {no_paren}")
            _add(f"RMS {no_paren}")
        elif c == "military":
            _add(f"HMS {no_paren}")
            _add(f"USS {no_paren}")
        elif c == "cargo":
            _add(f"SS {no_paren}")
            _add(f"MV {no_paren}")
        elif c == "submarine":
            _add(f"USS {no_paren}")
            _add(f"HMS {no_paren}")

    return aliases[:6]


def extract_years_from_text(text: str) -> list[int]:
    return [int(y) for y in re.findall(r"\b(1[5-9]\d{2}|20[0-2]\d)\b", str(text or ""))]


def assess_source_identity(
    record: dict[str, Any],
    source: RetrievedSource,
) -> dict[str, Any]:
    """Score whether a single retrieved source refers to the exact target vessel & incident."""
    if not source.ok or not source.passage:
        return {"match_score": 0.0, "status": "UNRESOLVED", "reasons": ["no_retrieved_passage"]}

    name = str(record.get("name") or "").strip()
    base_name = strip_vessel_prefix(name)
    base_tokens = [t for t in base_name.split() if len(t) >= 2]
    title_norm = normalize_text(source.title)
    passage_low = source.passage.lower()
    combined = f"{title_norm} {passage_low}"

    reasons: list[str] = []

    # 1. Disqualify obvious non-maritime homonyms, geographic features, songs, set-index/disambig pages, ship classes, and biographies
    title_low = source.title.lower().strip()
    if (title_low.startswith("list of ") and not source.structured_facts.get("list_row_matched")) or title_low.startswith("the wreck of the "):
        return {"match_score": 0.10, "status": "MISMATCH", "reasons": ["generic_list_or_song_page"]}
    if re.search(r"\b(?:bay|island|strait|peninsula|sound|cape|harbour|harbor)\b$", title_low):
        return {"match_score": 0.05, "status": "MISMATCH", "reasons": ["geographic_feature_page"]}
    for disq in NON_MARITIME_DISQUALIFIERS:
        if disq in title_low or (disq == "disambiguation" and "may refer to:" in passage_low):
            return {"match_score": 0.05, "status": "MISMATCH", "reasons": [f"non_maritime_page:{disq}"]}

    # Disqualify Wikipedia ship/vessel/warship set-index disambiguation pages, paintings, cities, companies, sieges
    if source.structured_facts.get("is_disambiguation"):
        return {"match_score": 0.05, "status": "MISMATCH", "reasons": ["wikipedia_disambiguation_page"]}
    lead_260 = passage_low[:260]
    if re.search(r"\b(?:(?:ships?|vessels?|warships?|submarines?|steamers?|boats?)\s+(?:of\s+[^.]{0,40}\s+)?(?:have been named|have borne the name)|following ships|(?:may|can|might|most commonly|usually|often)\s+refer(?:s)?\s+to|is a song\b|folk song|ballad by|is a bay of|ship class|oil painting|painting by|cruise line|is a (?:city|town|village|municipality)|was an? (?:american|british|french|german) (?:author|writer|stewardess|nurse))\b", lead_260):
        return {"match_score": 0.06, "status": "MISMATCH", "reasons": ["set_index_or_non_vessel_lead"]}
    if title_low.startswith(("siege of ", "the raft of ")):
        return {"match_score": 0.05, "status": "MISMATCH", "reasons": ["non_vessel_title_prefix"]}

    # Disqualify human biographies & disqualified Wikidata P31 classes
    if re.search(r"\b(?:was an? (?:italian|american|british|french|german|spanish|genoese)\s+(?:admiral|statesman|condottiero|passenger|survivor|politician|officer|captain)|survivor of the sinking|born\b[^.]{0,60}\bdied\b)\b", lead_260):
        return {"match_score": 0.08, "status": "MISMATCH", "reasons": ["human_biography_page"]}
    p31_all = source.structured_facts.get("instance_of_all") or (
        [source.structured_facts["instance_of"]] if source.structured_facts.get("instance_of") else []
    )
    if any(q in DISQUALIFIED_WIKIDATA_P31 for q in p31_all):
        return {"match_score": 0.05, "status": "MISMATCH", "reasons": [f"disqualified_wikidata_p31:{p31_all}"]}

    # Geo-consistency guard: reject sources > 1,000 km away UNLESS hemisphere sign-flip explains it (e.g. KM Zahro Express +6.05 vs -6.05)
    rec_lat, rec_lon = record.get("lat"), record.get("lon")
    src_lat, src_lon = source.structured_facts.get("lat"), source.structured_facts.get("lon")
    geo_close = False
    if is_valid_coord(rec_lat, rec_lon) and is_valid_coord(src_lat, src_lon):
        dist = haversine_km(float(rec_lat), float(rec_lon), float(src_lat), float(src_lon))
        geo_close = dist <= 120.0
        if dist > 1000.0:
            flip_lat = haversine_km(float(rec_lat), float(rec_lon), -float(src_lat), float(src_lon))
            flip_lon = haversine_km(float(rec_lat), float(rec_lon), float(src_lat), -float(src_lon))
            if min(flip_lat, flip_lon) <= 100.0:
                reasons.append("source_coord_hemisphere_sign_flip")
            else:
                return {"match_score": 0.12, "status": "MISMATCH", "reasons": ["extreme_geo_offset_gt_1000km"]}

    # Reject obvious vessel-type clash (e.g. passenger ferry record matched to a nuclear battlecruiser, or fishing trawler matched to an oil tanker)
    rec_cls = str(record.get("cls") or "").lower()
    rec_desc_low = str(record.get("desc") or "").lower()
    if rec_cls == "ferry" and re.search(r"\b(?:nuclear[- ]powered|kirov-class|guided[- ]missile|battlecruiser|aircraft carrier)\b", f"{title_low} {lead_260}"):
        return {"match_score": 0.10, "status": "MISMATCH", "reasons": ["ferry_vs_modern_warship_clash"]}
    if re.search(r"\b(?:trawler|fishing vessel|fishing boat|scallop|prawn)\b", rec_desc_low) and re.search(r"\b(?:oil tanker|crude oil tanker|supertanker|vlcc|suezmax|aframax|chemical tanker)\b", f"{title_low} {lead_260}"):
        return {"match_score": 0.10, "status": "MISMATCH", "reasons": ["trawler_vs_oil_tanker_clash"]}

    # 2. Maritime domain verification
    maritime_hits = sum(1 for kw in MARITIME_KEYWORDS if kw in combined)
    if maritime_hits == 0:
        return {"match_score": 0.10, "status": "MISMATCH", "reasons": ["no_maritime_context"]}

    score = 0.25  # maritime context baseline

    # 3. Vessel name / alias match — require distinctive vessel tokens in title (or lead-sentence rename/collision match)
    title_base = strip_vessel_prefix(source.title)
    title_tokens = [t for t in re.split(r"[\s-]+", title_base) if len(t) >= 2 and t not in GENERIC_NAME_STOPWORDS]
    # Handle slash-separated collisions ("HMHS Melbourne / HMAS Voyager") AND parenthetical aliases ("Sanchi (MT Sanchi)", "Seawise Giant (Knock Nevis)", "HMS Hostile (H55)")
    raw_candidates = [p.strip() for p in name.split("/") if p.strip()]
    expanded_parts: list[str] = []
    for p in (raw_candidates or [name]):
        no_par = re.sub(r"\s*\([^)]*\)\s*", " ", p).strip()
        if no_par:
            expanded_parts.append(strip_vessel_prefix(no_par))
        for m_par in re.finditer(r"\(([^)]+)\)", p):
            inner = strip_vessel_prefix(m_par.group(1).strip())
            if inner and not inner.isdigit() and not re.fullmatch(r"[a-z]{1,3}-?\d+", inner):
                expanded_parts.append(inner)
    name_parts = list(dict.fromkeys(p for p in expanded_parts if p))

    best_part_tokens = []
    for part in (name_parts or [base_name]):
        # Distinguish hull-only submarines ("u-852", "u-88", "i-2", "s-7") from named submarines with hull codes ("k-141 kursk")
        hull_match = re.search(r"\b(?:u|k|s|i|ub|uc)-\d+\b", part)
        non_hull_words = [
            t for t in re.split(r"[\s-]+", re.sub(r"\b(?:u|k|s|i|ub|uc)-\d+\b", " ", part))
            if len(t) >= 3 and not t.isdigit() and t not in GENERIC_NAME_STOPWORDS and t != "submarine"
        ]
        if hull_match and not non_hull_words:
            # Hull-only submarine: exact hull designation MUST be in title (blocks U-852 -> U-864!)
            toks = [t for t in re.split(r"\s+", part) if len(t) >= 2 and t not in GENERIC_NAME_STOPWORDS]
            best_part_tokens.append((part, toks, None))
        elif hull_match and non_hull_words:
            # Named submarine with hull code (e.g. "K-141 Kursk"): name in title + hull code in title or lead
            best_part_tokens.append((part, non_hull_words, hull_match.group(0)))
        else:
            part_no_hull = re.sub(r"\b[a-z]{1,3}-\d+\b", " ", part)
            toks = [t for t in re.split(r"[\s-]+", part_no_hull) if len(t) >= 2 and t not in GENERIC_NAME_STOPWORDS]
            if toks:
                best_part_tokens.append((part, toks, None))
    if not best_part_tokens:
        best_part_tokens = [(base_name, [t for t in base_tokens if t not in GENERIC_NAME_STOPWORDS] or base_tokens, None)]

    lead_norm = normalize_text(source.passage[:420])
    lead_nospace = re.sub(r"[\s-]+", "", lead_norm)
    is_event_title = bool(re.search(r"\b(?:oil spill|disaster|sinking|capsizing|explosion|collision|shipwreck)\b", title_norm))

    title_matched_part = False
    for part_str, mtoks, req_hull in best_part_tokens:
        missing_in_title = [t for t in mtoks if t not in title_tokens and t not in title_norm]
        if not missing_in_title:
            if req_hull is None or req_hull in title_norm or req_hull in lead_norm:
                title_matched_part = True
                break
        # Allow trailing numeric vessel registration code (e.g. "028" in "Lu Peng Yuan Yu 028") to appear in lead sentence
        non_num_missing = [t for t in missing_in_title if not t.isdigit()]
        num_missing = [t for t in missing_in_title if t.isdigit()]
        if (
            not non_num_missing
            and num_missing
            and len(mtoks) >= 3
            and "submarine" not in part_str
            and not re.search(r"\bu-\d+\b", part_str)
            and all(n in lead_norm for n in num_missing)
        ):
            title_matched_part = True
            reasons.append("title_name_plus_lead_hull_number")
            break
        # Event-titled disaster article fallback (e.g. "2024 Manila Bay oil spill" -> "MT Terranova" in lead + geo_close)
        part_nospace = re.sub(r"[\s-]+", "", part_str)
        if is_event_title and len(part_nospace) >= 6 and part_nospace in lead_nospace and (geo_close or not is_valid_coord(rec_lat, rec_lon)):
            title_matched_part = True
            reasons.append("event_title_lead_vessel_match")
            break
        # Renamed vessel case (e.g. "USS Sailfish (SS-192), originally USS Squalus")
        if part_str and len(part_str) >= 5 and re.search(rf"\b(?:originally|formerly|also known as|ex-|renamed)\b[^.]*\b{re.escape(part_str)}\b", lead_norm):
            title_matched_part = True
            reasons.append("lead_renamed_vessel_match")
            break

        # Verified List-of-shipwrecks row match (exact vessel row extracted from Wikipedia monthly shipwreck table)
        if (
            source.structured_facts.get("list_row_matched")
            and part_str
            and len(part_str) >= 3
            and re.search(rf"\b{re.escape(part_str)}\b", lead_norm)
        ):
            title_matched_part = True
            reasons.append("wikipedia_list_row_exact_vessel_match")
            break

    if not title_matched_part:
        return {"match_score": 0.18, "status": "MISMATCH", "reasons": [f"different_vessel_title:{title_base}"]}

    # Reject "USS Oklahoma City" matching "USS Oklahoma" (extra proper noun right after vessel name in title)
    if re.search(rf"\b{re.escape(base_name)}\s+city\b", title_base) and "city" not in base_name:
        return {"match_score": 0.15, "status": "MISMATCH", "reasons": ["city_suffix_different_ship"]}

    if base_name and (base_name == title_base or base_name in title_norm):
        score += 0.42
        reasons.append("title_name_match")
    else:
        score += 0.40
        reasons.append("title_tokens_match")

    # 4. Incident year compatibility (prefer sinking/incident-context years to block wrong-era homonyms like CV-16, R09, 1903 Athenia)
    rec_date_str = str(record.get("date") or "")
    rec_years = extract_years_from_text(rec_date_str)
    rec_has_exact_date = bool(re.search(r"\b\d{4}-\d{2}-\d{2}\b", rec_date_str))
    # Check if source explicitly states the ship is still in service / a museum ship / scrapped in a much later era
    if rec_years:
        target_y = rec_years[0]
        m_title_yr = re.search(r"\((\d{4})\)", source.title)
        if m_title_yr and abs(int(m_title_yr.group(1)) - target_y) > 35:
            return {"match_score": 0.14, "status": "MISMATCH", "reasons": [f"title_era_mismatch:{m_title_yr.group(1)}_vs_{target_y}"]}
        if re.search(r"\b(?:museum ship|still in service|currently in service|active service|commissioned in (?:19[5-9]\d|20\d\d))\b", lead_260) and target_y < 1950:
            return {"match_score": 0.14, "status": "MISMATCH", "reasons": ["modern_or_museum_ship_for_historical_wreck"]}

    src_years = extract_years_from_text(
        f"{source.passage} {source.structured_facts.get('sinking_date', '')} {source.structured_facts.get('point_in_time', '')} {source.structured_facts.get('date', '')}"
    )
    if rec_years and src_years:
        target_y = rec_years[0]
        min_diff = min(abs(target_y - sy) for sy in src_years)
        if min_diff == 0:
            score += 0.28
            reasons.append(f"exact_year_match:{target_y}")
        elif min_diff <= 1 and not rec_has_exact_date:
            score += 0.18
            reasons.append(f"adjacent_year_match:{target_y}")
        elif min_diff <= 2:
            # Allow +/- 2 year catalogue error so multi-source consensus in A5 can correct it (e.g. MV Sinar Bangun 2016 vs 2018)
            score += 0.04
            reasons.append(f"near_year_variance:{min_diff}y")
        else:
            # Strong signal of a different ship with the same name (e.g. USS Lexington CV-16 1943 vs CV-2 1942)!
            score = min(score - 0.45, 0.28)
            reasons.append(f"year_mismatch:record={target_y},source={src_years[:3]}")
    elif maritime_hits >= 3:
        score += 0.10
        reasons.append("strong_maritime_context")

    score = max(0.0, min(1.0, round(score, 3)))
    if score >= 0.72:
        status = "VERIFIED"
    elif score >= 0.50:
        status = "PROBABLE"
    elif score >= 0.32:
        status = "AMBIGUOUS"
    else:
        status = "MISMATCH"

    return {"match_score": score, "status": status, "reasons": reasons}


def resolve_vessel_identity(
    record: dict[str, Any],
    sources: list[RetrievedSource],
) -> dict[str, Any]:
    """Aggregate identity assessments across all retrieved sources for a record."""
    per_source: list[dict[str, Any]] = []
    verified_sources: list[RetrievedSource] = []
    probable_sources: list[RetrievedSource] = []

    for s in sources:
        res = assess_source_identity(record, s)
        per_source.append({"url": s.url, "title": s.title, **res})
        if res["status"] == "VERIFIED":
            verified_sources.append(s)
        elif res["status"] == "PROBABLE":
            probable_sources.append(s)

    if verified_sources:
        overall = "VERIFIED"
        best_score = max(p["match_score"] for p in per_source)
    elif probable_sources:
        overall = "PROBABLE"
        best_score = max(p["match_score"] for p in per_source)
    elif any(p["status"] == "AMBIGUOUS" for p in per_source):
        overall = "AMBIGUOUS"
        best_score = max(p["match_score"] for p in per_source)
    elif any(p["status"] == "MISMATCH" for p in per_source):
        overall = "MISMATCH"
        best_score = max((p["match_score"] for p in per_source), default=0.0)
    else:
        overall = "UNRESOLVED"
        best_score = 0.0

    return {
        "identity_status": overall,
        "best_match_score": round(best_score, 3),
        "matched_sources": verified_sources + probable_sources,
        "per_source": per_source,
    }
