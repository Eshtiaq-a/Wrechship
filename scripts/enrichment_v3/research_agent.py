#!/usr/bin/env python3
"""
A1 (Maritime Research Agent) — Research-First Multi-Iteration Discovery Engine.

Implements Steps 1-6 and Step 11 (bounded iterative research) of the v3 workflow:
  1. Diagnose missing fields & questionable values in the original catalogue record.
  2. Build an incident-specific multi-query research plan (aliases, prefixes, year+name,
     existing catalogue URLs, Wikidata entities).
  3. Execute up to `max_iterations` (default 3) bounded research cycles:
     - Iteration 1: Direct catalogue URLs + primary name/year Wikipedia & Wikidata lookup.
     - Iteration 2: Alias & naval/merchant prefix expansion + shipwreck context query.
     - Iteration 3: Broadened base-name + region/sea search if material gaps remain.
  4. Ground every extracted factual claim to its retrieved passage + URL.
  5. Optional FreeLLMAPI (http://127.0.0.1:31415) grounded narrative synthesis ONLY
     when retrieved passages exist and deterministic summary is insufficient.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from .contracts import RetrievedSource
from .geo_intelligence import is_valid_coord
from .historical_verification import parse_historical_date, parse_casualty_count
from .source_retrieval import SourceRetrievalAgent
from .vessel_identity import generate_vessel_aliases, resolve_vessel_identity, strip_vessel_prefix


def diagnose_record_gaps(record: dict[str, Any]) -> list[str]:
    """STEP 2: Identify missing fields and questionable existing values."""
    gaps: list[str] = []
    date_parsed = parse_historical_date(record.get("date"))
    if not date_parsed:
        gaps.append("missing_date")
    elif date_parsed["precision"] == "year":
        gaps.append("year_only_date")

    if not is_valid_coord(record.get("lat"), record.get("lon")):
        gaps.append("missing_or_invalid_coordinates")

    desc = str(record.get("desc") or "").strip()
    if len(desc) < 60:
        gaps.append("sparse_description")

    if parse_casualty_count(record.get("deaths")) is None:
        gaps.append("unknown_casualties_optional")

    cls = str(record.get("cls") or "").strip().lower()
    if not cls or cls in ("unknown", "other"):
        gaps.append("unclassified_vessel_type")

    src = record.get("src")
    has_http_src = False
    if isinstance(src, list):
        has_http_src = any(isinstance(u, str) and u.startswith("http") for u in src)
    elif isinstance(src, str) and src.startswith("http"):
        has_http_src = True
    if not has_http_src:
        gaps.append("no_catalogue_source_url")

    return gaps


def build_research_plan(record: dict[str, Any]) -> dict[str, Any]:
    """STEP 3: Build an incident-specific multi-iteration research plan."""
    name = str(record.get("name") or "").strip()
    cls = str(record.get("cls") or "").strip()
    sea = str(record.get("sea") or "").strip()
    parsed_date = parse_historical_date(record.get("date"))
    year_str = str(parsed_date["year"]) if parsed_date else ""

    aliases = generate_vessel_aliases(name, cls)
    primary = aliases[0] if aliases else name

    # Existing HTTP URLs in catalogue
    raw_src = record.get("src") or []
    if isinstance(raw_src, str):
        raw_src = [raw_src]
    existing_urls = [u.strip() for u in raw_src if isinstance(u, str) and u.strip().startswith("http")]

    # Iteration 1 queries: exact/primary vessel + year
    iter1_queries = [f"{primary} shipwreck {year_str}".strip(), f"{primary} ship {year_str}".strip()]
    # Iteration 2 queries: alternative aliases / naval prefixes
    iter2_queries = [f"{al} shipwreck" for al in aliases[1:4]]
    if year_str and len(aliases) > 1:
        iter2_queries.insert(0, f"{aliases[1]} {year_str} ship")
    # Iteration 3 queries: broadened base name + sea/region
    iter3_queries = []
    if sea and sea.lower() not in ("unknown", "international waters"):
        iter3_queries.append(f"{aliases[-1] if aliases else primary} {sea} wreck")
    iter3_queries.append(f'"{primary}" sank OR sunk OR shipwreck')

    return {
        "vessel_name": name,
        "aliases": aliases,
        "existing_urls": existing_urls[:4],
        "iterations": [
            {"iteration": 1, "queries": [q for q in iter1_queries if q]},
            {"iteration": 2, "queries": [q for q in iter2_queries if q]},
            {"iteration": 3, "queries": [q for q in iter3_queries if q]},
        ],
    }


class MaritimeResearchAgent:
    """A1: Executes bounded multi-iteration research using A2 & A3."""

    def __init__(
        self,
        retriever: SourceRetrievalAgent,
        max_iterations: int = 3,
    ) -> None:
        self.retriever = retriever
        self.max_iterations = max(1, min(3, max_iterations))

    def research_record(
        self,
        record: dict[str, Any],
        *,
        injected_sources: Optional[list[RetrievedSource]] = None,
    ) -> dict[str, Any]:
        """Run bounded research iterations and return retrieved sources + queries + status."""
        gaps = diagnose_record_gaps(record)
        plan = build_research_plan(record)
        sources: list[RetrievedSource] = []
        queries_run: list[str] = []
        fetched_titles: set[str] = set()
        fetched_qids: set[str] = set()
        attempts = 0

        # Allow deterministic fixture/adversarial testing with injected sources
        if injected_sources is not None:
            sources.extend(injected_sources)
            sources = self.retriever.deduplicate_and_detect_circular(sources)
            identity = resolve_vessel_identity(record, sources)
            return {
                "gaps_identified": gaps,
                "research_plan": plan,
                "queries_executed": ["injected_test_sources"],
                "research_attempts": 1,
                "sources": sources,
                "identity": identity,
                "research_status": "RESOLVED" if identity["matched_sources"] else "EXHAUSTED",
            }

        # Step 4-5 (Pre-check): verify existing catalogue URLs first
        for url in plan["existing_urls"]:
            queries_run.append(f"direct_url:{url}")
            src_obj = self.retriever.fetch_direct_url(url)
            sources.append(src_obj)
            qid = (src_obj.structured_facts or {}).get("wikidata_qid")
            if qid and qid not in fetched_qids:
                fetched_qids.add(qid)
                sources.append(self.retriever.fetch_wikidata_entity(qid))

        # Fast cached pre-check for year-only historical merchant ships (e.g. "1905", "1911", "1925")
        # that live in Wikipedia's 'List of shipwrecks in <Year>' tables (avoids 10+ unrelated search calls!)
        verified_early = False
        date_raw_pre = str(record.get("date") or "").strip()
        if not plan["existing_urls"] and re.fullmatch(r"1[89]\d{2}|20[0-2]\d", date_raw_pre):
            lt_pre = f"List of shipwrecks in {date_raw_pre}"
            row_src = self.retriever.fetch_wikipedia_list_row(lt_pre, str(record.get("name") or ""), date_raw_pre)
            if row_src:
                fetched_titles.add(lt_pre.lower())
                sources.append(row_src)
                quick_id = resolve_vessel_identity(record, [row_src])
                if quick_id["identity_status"] == "VERIFIED" and row_src.ok and not row_src.is_circular_mirror:
                    attempts += 1
                    queries_run.append(f"list_row:{lt_pre}")
                    verified_early = True

        # Iterative search cycles (up to max_iterations, stopping immediately on first VERIFIED vessel match)
        for iter_spec in ([] if verified_early else plan["iterations"][: self.max_iterations]):
            attempts += 1
            for query in iter_spec["queries"]:
                queries_run.append(query)
                titles = self.retriever.search_wikipedia(query, limit=3)
                for title in titles[:2]:
                    t_key = title.lower().strip()
                    if t_key in fetched_titles:
                        continue
                    fetched_titles.add(t_key)
                    wiki_src = self.retriever.fetch_wikipedia_page(title)
                    sources.append(wiki_src)
                    # Check identity immediately on this Wikipedia page before wasting calls on unrelated hits/QIDs!
                    quick_id = resolve_vessel_identity(record, [wiki_src])
                    if quick_id["identity_status"] == "VERIFIED" and wiki_src.ok and not wiki_src.is_circular_mirror:
                        qid = (wiki_src.structured_facts or {}).get("wikidata_qid")
                        if qid and qid not in fetched_qids:
                            fetched_qids.add(qid)
                            sources.append(self.retriever.fetch_wikidata_entity(qid))
                        verified_early = True
                        break
                    # Only fetch Wikidata for plausible candidates (score >= 0.45) to avoid wasting HTTP on mismatches
                    if quick_id.get("best_match_score", 0.0) >= 0.45:
                        qid = (wiki_src.structured_facts or {}).get("wikidata_qid")
                        if qid and qid not in fetched_qids:
                            fetched_qids.add(qid)
                            sources.append(self.retriever.fetch_wikidata_entity(qid))
                if verified_early:
                    break

            if verified_early:
                break

            # Fast cached monthly/yearly List-of-shipwrecks check after iteration 1 if standalone search didn't verify
            if attempts == 1:
                date_raw = str(record.get("date") or "")
                m_my = re.search(
                    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(1[89]\d{2}|20[0-2]\d)\b",
                    date_raw,
                    re.I,
                )
                m_y = re.search(r"\b(1[89]\d{2}|20[0-2]\d)\b", date_raw)
                list_cands = []
                if m_my:
                    list_cands.append(f"List of shipwrecks in {m_my.group(1).capitalize()} {m_my.group(2)}")
                if m_y:
                    list_cands.append(f"List of shipwrecks in {m_y.group(1)}")
                for lt in list_cands:
                    if lt.lower() not in fetched_titles:
                        row_src = self.retriever.fetch_wikipedia_list_row(lt, str(record.get("name") or ""), m_y.group(1) if m_y else "")
                        if row_src:
                            fetched_titles.add(lt.lower())
                            sources.append(row_src)
                            break

            # Also search Wikidata on iteration 1 if no QID was linked via Wikipedia
            if attempts == 1 and not fetched_qids and plan["aliases"]:
                wd_q = plan["aliases"][0]
                queries_run.append(f"wikidata:{wd_q}")
                for qid in self.retriever.search_wikidata(wd_q, limit=2):
                    if qid not in fetched_qids:
                        fetched_qids.add(qid)
                        sources.append(self.retriever.fetch_wikidata_entity(qid))

            sources = self.retriever.deduplicate_and_detect_circular(sources)
            identity = resolve_vessel_identity(record, sources)

            # Stop early when identity is VERIFIED and we have >= 1 credible non-circular Tier 1-3 source
            credible_matched = [
                s for s in identity["matched_sources"]
                if s.ok and s.source_tier <= 3 and not s.is_circular_mirror
            ]
            if identity["identity_status"] == "VERIFIED" and len(credible_matched) >= 1:
                break

        sources = self.retriever.deduplicate_and_detect_circular(sources)
        identity = resolve_vessel_identity(record, sources)
        credible_matched = [
            s for s in identity["matched_sources"]
            if s.ok and s.source_tier <= 3 and not s.is_circular_mirror
        ]

        if identity["identity_status"] == "VERIFIED" and credible_matched:
            r_status = "RESOLVED"
        elif credible_matched:
            r_status = "PARTIAL"
        elif sources:
            r_status = "EXHAUSTED"
        else:
            r_status = "NOT_FOUND"

        return {
            "gaps_identified": gaps,
            "research_plan": plan,
            "queries_executed": queries_run,
            "research_attempts": attempts,
            "sources": sources,
            "identity": identity,
            "research_status": r_status,
        }

    def expand_research_for_contradiction(
        self,
        record: dict[str, Any],
        prior_result: dict[str, Any],
    ) -> dict[str, Any]:
        """Step 11 Feedback Loop: When A3/A5/A6 finds a contradiction or weak match, search the web
        more broadly for 2-3 independent references about the exact shipwreck to establish consensus."""
        name = str(record.get("name") or "").strip()
        base = strip_vessel_prefix(name) or name
        m_y = re.search(r"\b(1[5-9]\d{2}|20[0-2]\d)\b", str(record.get("date") or ""))
        year = m_y.group(1) if m_y else ""

        sources = list(prior_result.get("sources", []))
        queries_run = list(prior_result.get("queries_executed", []))
        attempts = int(prior_result.get("research_attempts", 1))
        seen_wiki = {s.title.lower() for s in sources if s.source_type == "wikipedia"}
        seen_urls = {s.url.lower() for s in sources}

        # Step 11A: Deep-body Wikipedia expansion (up to 16,000 chars) on candidate articles + List-of-shipwrecks row extraction
        for s in list(sources):
            if s.source_type == "wikipedia" and s.ok:
                if s.title.lower().startswith("list of shipwrecks in "):
                    row_src = self.retriever.fetch_wikipedia_list_row(s.title, name, year)
                    if row_src:
                        s.passage = row_src.passage
                        s.structured_facts.update(row_src.structured_facts)
                elif len(s.passage) < 12000:
                    deep_txt = self.retriever.fetch_wikipedia_deep(s.title, max_chars=16000)
                    if deep_txt and len(deep_txt) > len(s.passage):
                        s.passage = deep_txt
            # Also fetch 1-2 Tier 1-2 external citations from verified Wikipedia page for independent 2-publisher corroboration
            if s.source_type == "wikipedia" and s.ok and not s.title.lower().startswith("list of shipwrecks in "):
                for ext_url in self.retriever.fetch_wikipedia_extlinks(s.title, limit=2):
                    if ext_url.lower() not in seen_urls:
                        seen_urls.add(ext_url.lower())
                        sources.append(self.retriever.fetch_direct_url(ext_url))

        # Step 11A-2: Direct Month+Year OR Year-only List of shipwrecks lookup (cached per month/year — ultra-fast & exact!)
        m_my = re.search(
            r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(1[89]\d{2}|20[0-2]\d)\b",
            str(record.get("date") or ""),
            re.I,
        )
        list_candidates: list[str] = []
        if m_my:
            list_candidates.append(f"List of shipwrecks in {m_my.group(1).capitalize()} {m_my.group(2)}")
        if year:
            list_candidates.append(f"List of shipwrecks in {year}")
        for list_title in list_candidates:
            if list_title.lower() not in seen_wiki:
                row_src = self.retriever.fetch_wikipedia_list_row(list_title, name, year)
                if row_src:
                    seen_wiki.add(list_title.lower())
                    sources.append(row_src)
                    break

        # Fast-path exit if Step 11A/11A-2 already resolved identity cleanly!
        sources = self.retriever.deduplicate_and_detect_circular(sources)
        identity = resolve_vessel_identity(record, sources)
        credible_fast = [s for s in identity["matched_sources"] if s.ok and s.source_tier <= 3 and not s.is_circular_mirror]
        if identity["identity_status"] == "VERIFIED" and len(credible_fast) >= 1 and any(s.structured_facts.get("list_row_matched") for s in credible_fast):
            return {
                **prior_result,
                "queries_executed": queries_run,
                "research_attempts": attempts,
                "sources": sources,
                "identity": identity,
                "research_status": "RESOLVED",
            }

        # Step 11B: Naval-designation & disaster-event escalation queries
        extra_queries = [
            f'"{base}" shipwreck {year}'.strip(),
            f"{base} sinking disaster",
            f"{base} ship {year} sunk".strip(),
        ]
        if re.fullmatch(r"u-\d+", base, re.I):
            extra_queries.insert(0, f"German submarine {base.upper()}")
        elif re.fullmatch(r"i-\d+", base, re.I):
            extra_queries.insert(0, f"Japanese submarine {base.upper()}")
        elif re.fullmatch(r"s-\d+", base, re.I):
            extra_queries.insert(0, f"Soviet submarine {base.upper()}")
        elif re.fullmatch(r"uc-\d+|ub-\d+", base, re.I):
            extra_queries.insert(0, f"SM {base.upper()}")
        for q in extra_queries:
            if q in queries_run:
                continue
            attempts += 1
            queries_run.append(q)
            # 1. Wikipedia deep search
            for title in self.retriever.search_wikipedia(q, limit=3):
                if title.lower() in seen_wiki:
                    continue
                seen_wiki.add(title.lower())
                src = self.retriever.fetch_wikipedia_page(title)
                sources.append(src)
                qid = src.structured_facts.get("wikidata_qid")
                if qid:
                    wd = self.retriever.fetch_wikidata_entity(qid)
                    sources.append(wd)
            # 2. Tier 2 $0 academic corroboration via OpenAlex JSON API
            for oa_src in self.retriever.search_openalex_maritime(base, year, limit=2):
                if oa_src.url.lower() not in seen_urls:
                    seen_urls.add(oa_src.url.lower())
                    sources.append(oa_src)

            sources = self.retriever.deduplicate_and_detect_circular(sources)
            identity = resolve_vessel_identity(record, sources)
            credible = [s for s in identity["matched_sources"] if s.ok and s.source_tier <= 3 and not s.is_circular_mirror]
            if len(credible) >= 2 and identity["identity_status"] == "VERIFIED":
                break

        sources = self.retriever.deduplicate_and_detect_circular(sources)
        identity = resolve_vessel_identity(record, sources)
        credible_matched = [
            s for s in identity["matched_sources"]
            if s.ok and s.source_tier <= 3 and not s.is_circular_mirror
        ]
        r_status = "RESOLVED" if (identity["identity_status"] == "VERIFIED" and credible_matched) else (
            "PARTIAL" if credible_matched else ("EXHAUSTED" if sources else "NOT_FOUND")
        )
        return {
            **prior_result,
            "queries_executed": queries_run,
            "research_attempts": attempts,
            "sources": sources,
            "identity": identity,
            "research_status": r_status,
        }


def _split_sentences_safe(text: str) -> list[str]:
    """Abbreviation-safe sentence splitter (strips MediaWiki == headers ==, IPA, and protects St., Mt., U.S., and middle initials)."""
    clean = re.sub(r"={2,}\s*[^=\n]{1,80}\s*={2,}", " ", str(text or ""))
    clean = re.sub(r"[\xa0\r\n\t]+", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    # Protect common abbreviations AND single-letter middle initials (e.g. "USS Hugh L. Scott", "USS George F. Elliott")
    protected = re.sub(r"\b(St|Mt|Dr|Mr|Mrs|Ms|Gen|Adm|Capt|Lt|Cmdr|Jr|Sr|No|Vol|U\.S|H\.M\.S|R\.M\.S|U\.S\.S|S\.S)\.", r"\1<DOT>", clean)
    protected = re.sub(r"\b([A-Z])\.(?=\s+[A-Z])", r"\1<DOT>", protected)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", protected)
    return [p.replace("<DOT>", ".").strip() for p in parts if p.strip()]


_INCIDENT_PROSE_RE = re.compile(
    r"\b(sank|sunk|sinking|torpedoed|capsized|foundered|grounded|ran aground|collided|collision|wreck|shipwreck|disaster|bombed|mined|scuttled|caught fire|explosion|lost|perished|killed|died|missing)\b",
    re.I,
)


def build_grounded_description(
    record: dict[str, Any],
    matched_sources: list[RetrievedSource],
) -> tuple[str, Optional[str]]:
    """Produce a grounded incident-preserving description from retrieved Tier 1-3 passages (zero invention)."""
    orig_desc = str(record.get("desc") or "").strip()
    best_src = None
    for s in sorted(matched_sources, key=lambda x: (x.source_tier, -len(x.passage))):
        # Exclude synthetic pipe-delimited Wikidata stub summaries & set-index/disambiguation leads
        if s.source_type == "wikidata":
            continue
        if not (s.ok and s.source_tier <= 3 and not s.is_circular_mirror and len(s.passage) >= 80):
            continue
        if s.structured_facts.get("is_disambiguation"):
            continue
        if re.search(r"\b(?:(?:ships?|vessels?|warships?|submarines?|steamers?|boats?)\s+(?:of\s+[^.]{0,40}\s+)?(?:have been named|have borne the name)|following ships|(?:may|can|might|most commonly|usually|often)\s+refer(?:s)?\s+to|oil painting|painting by|cruise line|was an? (?:american|british) author)\b", s.passage[:260], re.I):
            continue
        best_src = s
        break

    if not best_src:
        return orig_desc, None

    sentences = _split_sentences_safe(best_src.passage)
    if not sentences:
        return orig_desc, None

    # Always include the lead sentence + first incident/sinking sentence if not already in sentences[:2]
    chosen = sentences[:2]
    if not _INCIDENT_PROSE_RE.search(" ".join(chosen)):
        inc_sent = next((s for s in sentences[2:8] if _INCIDENT_PROSE_RE.search(s)), None)
        if inc_sent:
            chosen = [sentences[0], inc_sent]
        else:
            # Never overwrite an existing incident description with pure ship-construction trivia!
            if orig_desc:
                return orig_desc, None

    concise = " ".join(chosen).strip()
    if len(concise) > 420:
        # Prefer ending cleanly at the last complete sentence within 420 chars (never truncate mid-sentence if avoidable)
        fit_sents: list[str] = []
        for s_item in chosen:
            candidate = " ".join(fit_sents + [s_item]).strip()
            if len(candidate) <= 420:
                fit_sents.append(s_item)
            else:
                break
        if fit_sents and len(" ".join(fit_sents)) >= 60:
            concise = " ".join(fit_sents).strip()
        else:
            concise = concise[:417].rsplit(" ", 1)[0].rstrip(",;:") + "..."

    if len(orig_desc) < 80 and len(concise) >= 60:
        return concise, best_src.url
    return orig_desc or concise, best_src.url
