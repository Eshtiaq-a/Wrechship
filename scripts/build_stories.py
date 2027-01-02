#!/usr/bin/env python3
"""Generate static T3 disaster-story pages from verified research JSON.

Renders an item only when its fact-check verdict is pass (historian text) or
fix (fact-checker corrected_text exactly). Writes no new facts.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEARCH_DIR = ROOT / "data/expansion/stories/research"
VERIFY_DIR = ROOT / "data/expansion/stories/verification"
OUT_DIR = ROOT / "stories"

SLUGS = ["titanic", "wilhelm-gustloff", "lusitania", "estonia", "dona-paz"]
CANONICAL = "https://www.wreckship.me"
WRECK_HREF = {
    "titanic": "/wreck/titanic/",
    "wilhelm-gustloff": "/wreck/wilhelm-gustloff/",
    "lusitania": "/wreck/lusitania/",
    "estonia": "/wreck/estonia/",
    "dona-paz": "/wreck/dona-paz/",
}

SECTIONS = [
    ("summary", "Summary"),
    ("ship", "The ship"),
    ("timeline", "Timeline of events"),
    ("sinking", "The sinking"),
    ("casualties", "Casualties"),
    ("aftermath", "Aftermath and inquiries"),
    ("wreck", "The wreck today"),
    ("related", "Related wrecks"),
    ("sources", "Sources"),
]

SHIP_IDS = {
    "titanic-builder",
    "titanic-launch",
    "titanic-tonnage",
    "titanic-length",
    "titanic-operator-flag",
    "titanic-depart",
    "gustloff-builder",
    "gustloff-launch",
    "gustloff-tonnage-length",
    "gustloff-owner",
    "lusitania-builder",
    "lusitania-launch",
    "lusitania-dimensions",
    "lusitania-flag",
    "lusitania-unarmed",
    "lusitania-depart",
    "estonia-builder",
    "estonia-particulars",
    "estonia-flag-operator",
    "dona-operator",
    "dona-vector",
    "dona-flag",
}
SINKING_IDS = {
    "titanic-geo-inquiry",
    "titanic-carpathia-rescue",
    "gustloff-s13",
    "lusitania-sub-unidentified",
    "estonia-weather",
    "dona-geo",
}
WRECK_IDS = {
    "titanic-geo-wreck",
    "gustloff-geo",
    "lusitania-geo",
    "estonia-geo",
}
CASUALTY_IDS = {
    "titanic-casualties-range",
    "gustloff-casualties-range",
    "lusitania-casualties",
    "estonia-casualties",
    "dona-casualties-range",
}
CATALOGUE_LABELS = {
    "slug": "Catalogue slug",
    "name": "Catalogue name",
    "date": "Catalogue date",
    "deaths": "Catalogue deaths",
    "coords": "Catalogue coordinates",
    "sea": "Catalogue sea",
    "cls": "Catalogue class",
}
AFTERMATH_EVENT_IDS = {
    "titanic-ev-inquiry-report",
    "lusitania-ev-report",
    "estonia-ev-report",
    "dona-ev-bmi",
    "dona-ev-upi-report",
}

NAV_LOGO = (
    '<svg class="nav__compass" viewBox="0 0 28 28" aria-hidden="true">'
    '<circle cx="14" cy="14" r="13" fill="#ffffff"/>'
    '<polygon points="14,5 17.6,14 10.4,14" fill="#2548f5"/>'
    '<polygon points="14,23 17.6,14 10.4,14" fill="#0b0e18"/></svg>'
)


def e(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def all_items(research: dict) -> list[dict]:
    items = []
    for key in ("catalogue_items", "sourced", "events", "interpretation", "related"):
        items.extend(research.get(key) or [])
    return items


def verdict_map(verification: dict) -> dict:
    return verification.get("items") or {}


def renderable(item: dict, verdicts: dict) -> dict | None:
    rec = verdicts.get(item["id"]) or {}
    verdict = rec.get("verdict")
    if verdict not in ("pass", "fix"):
        return None
    out = dict(item)
    out["verdict"] = verdict
    out["corrected_text"] = rec.get("corrected_text") if verdict == "fix" else None
    return out


class CiteBook:
    def __init__(self) -> None:
        self.order: list[str] = []
        self.meta: dict[str, dict] = {}

    def add_sources(self, sources: list[dict]) -> list[int]:
        nums = []
        for src in sources or []:
            url = src.get("url") or ""
            if not url:
                continue
            if url not in self.meta:
                self.order.append(url)
                self.meta[url] = {
                    "title": src.get("title") or url,
                    "publisher": src.get("publisher") or "",
                    "accessed": src.get("accessed") or "",
                    "url": url,
                }
            n = self.order.index(url) + 1
            if n not in nums:
                nums.append(n)
        return nums

    def marks(self, nums: list[int]) -> str:
        bits = []
        for n in nums:
            bits.append(
                f'<a class="story-cite" href="#src-{n}" id="cite-{n}-{len(bits)}">{n}</a>'
            )
        if not bits:
            return ""
        return '<sup class="story-cites">' + "".join(bits) + "</sup>"


def format_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "; ".join(format_value(v) for v in value)
    if isinstance(value, dict):
        parts = []
        for key, val in value.items():
            label = str(key).replace("_", " ")
            parts.append(f"{label}: {format_value(val)}")
        return "; ".join(parts)
    return str(value)


def range_html(value) -> str:
    if not isinstance(value, dict):
        return f'<p class="story-range">{e(format_value(value))}</p>'
    rows = []
    for key, val in value.items():
        rows.append(
            f'<div class="story-range__row"><dt>{e(str(key).replace("_", " "))}</dt>'
            f"<dd>{e(format_value(val))}</dd></div>"
        )
    return f'<dl class="story-range">{"".join(rows)}</dl>'


def extract_quotes(text: str) -> list[str]:
    found = []
    for match in re.finditer(r"'([^']{8,})'|\"([^\"]{8,})\"", text or ""):
        quote = match.group(1) or match.group(2)
        if quote not in found:
            found.append(quote)
    return found


def corrected_claim(text: str) -> str | None:
    raw = (text or "").strip()
    if raw.startswith("Claim:"):
        rest = raw[6:].strip()
        rest = re.split(r"\s+(?:Quote:|Add |If the )", rest, maxsplit=1)[0].strip()
        return rest or None
    return None


def source_quotes(item: dict) -> list[str]:
    quotes = []
    for src in item.get("sources") or []:
        quote = (src.get("quote") or "").strip()
        if quote and quote not in quotes:
            quotes.append(quote)
    return quotes


def fact_html(item: dict, cites: CiteBook, *, as_range: bool = False) -> str:
    nums = cites.add_sources(item.get("sources") or [])
    marks = cites.marks(nums)
    kind = item.get("kind") or "sourced"
    held = item.get("held_by")
    verdict = item["verdict"]
    body_bits = []
    corrected_attr = ""
    if verdict == "fix":
        corrected = item.get("corrected_text") or ""
        corrected_attr = f' data-corrected-text="{e(corrected)}"'
        claim = corrected_claim(corrected) or (item.get("claim") or "")
        body_bits.append(f'<p class="story-fact__text">{e(claim)}</p>')
        formatted = format_value(item.get("value"))
        if formatted and not as_range:
            body_bits.append(f'<p class="story-fact__value">{e(formatted)}</p>')
        if as_range and formatted:
            body_bits.append(range_html(item.get("value")))
        quotes = extract_quotes(corrected)
        if not quotes:
            quotes = source_quotes(item)
        for quote in quotes:
            body_bits.append(f'<blockquote class="story-quote">{e(quote)}</blockquote>')
    else:
        claim = item.get("claim") or ""
        formatted = format_value(item.get("value"))
        cat_key = next((k for k in CATALOGUE_LABELS if item["id"].endswith("-cat-" + k)), None)
        if cat_key:
            body_bits.append(f'<p class="story-fact__label">{e(CATALOGUE_LABELS[cat_key])}</p>')
            if formatted:
                body_bits.append(f'<p class="story-fact__text">{e(formatted)}</p>')
        else:
            body_bits.append(f'<p class="story-fact__text">{e(claim)}</p>')
            if formatted:
                if as_range:
                    body_bits.append(range_html(item.get("value")))
                else:
                    body_bits.append(f'<p class="story-fact__value">{e(formatted)}</p>')
        for quote in source_quotes(item):
            body_bits.append(f'<blockquote class="story-quote">{e(quote)}</blockquote>')
    label = ""
    if kind == "interpretation":
        label = (
            '<p class="story-interpret-label">Interpretation'
            + (f" held by {e(held)}" if held else "")
            + "</p>"
        )
    related_link = ""
    related_slug = item.get("slug")
    if related_slug == "estonia-2":
        related_slug = None
    if related_slug:
        related_link = (
            f'<p class="story-related-link"><a href="/wreck/{e(related_slug)}/">'
            f'{e(item.get("name") or related_slug)}</a></p>'
        )
    return (
        f'<article class="story-fact wx-callout'
        f'{" wx-callout-interpret" if kind == "interpretation" else " wx-callout-fact"}"'
        f' data-item-id="{e(item["id"])}" data-verdict="{e(verdict)}"'
        f' data-kind="{e(kind)}"{corrected_attr}>'
        f"{label}{''.join(body_bits)}{related_link}"
        f'<p class="story-fact__cite">{marks}</p>'
        f"</article>"
    )


def section_for(item: dict) -> str:
    iid = item["id"]
    if item.get("kind") == "interpretation" or iid in AFTERMATH_EVENT_IDS:
        return "aftermath"
    if iid in CASUALTY_IDS or iid.endswith("-cat-deaths"):
        return "casualties"
    if iid in WRECK_IDS:
        return "wreck"
    if iid in SINKING_IDS:
        return "sinking"
    if iid in SHIP_IDS:
        return "ship"
    if iid.endswith("-cat-slug") or iid.endswith("-cat-name") or iid.endswith("-cat-date") or iid.endswith("-cat-sea") or iid.endswith("-cat-cls") or iid.endswith("-cat-coords"):
        return "summary"
    if item in () or iid.startswith("titanic-ev-") or "-ev-" in iid:
        if iid in AFTERMATH_EVENT_IDS:
            return "aftermath"
        if any(tok in iid for tok in ("collision", "founder", "torpedo", "sink", "visor", "mayday", "carpathia")):
            return "sinking"
        return "timeline"
    if item.get("slug") and item.get("kind") == "catalogue" and "-rel-" in iid:
        return "related"
    if "-rel-" in iid:
        return "related"
    return "summary"


def page_shell(
    *,
    title: str,
    description: str,
    canonical: str,
    json_ld: dict,
    body: str,
    story: bool,
) -> str:
    progress = ""
    if story:
        progress = (
            '<div class="story-progress" role="progressbar" aria-label="Reading progress"'
            ' aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">'
            '<span class="story-progress__fill"></span></div>'
        )
    return f"""<!doctype html>
<html lang="en" data-type="software" data-radius="sharp" data-ground="sky" data-buttons="solid" data-motion>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{e(canonical)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Wreckship">
<meta property="og:url" content="{e(canonical)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:image" content="{CANONICAL}/assets/social/og-default.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0a0d14">
<link rel="icon" href="/assets/icons/mark-initial.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Funnel+Display:wght@400..700&family=Funnel+Sans:wght@400..600&family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/assets/system.css">
<link rel="stylesheet" href="/assets/assets/ui/cards.css">
<link rel="stylesheet" href="/assets/assets/motion/motion.css">
<link rel="stylesheet" href="/assets/assets/layout/layout.css">
<link rel="stylesheet" href="/assets/expansion/expansion.css">
<link rel="stylesheet" href="/assets/expansion/features/stories/page.css">
<script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False, indent=2)}</script>
<script defer src="/assets/expansion/ui-kit.js"></script>
<script defer src="/assets/expansion/features/stories/ui.js"></script>
</head>
<body class="wx-page story-page" data-wx-kit>
{progress}
<header class="nav">
  <div class="wrap nav__bar">
    <a class="skip-link" href="#main-content">Skip to content</a>
    <a class="nav__logo" href="/">{NAV_LOGO}<span>Wreckship</span></a>
    <nav class="nav__links" aria-label="Main">
      <div class="nav__item"><a class="nav__link" href="/globe/">Globe</a></div>
      <div class="nav__item"><a class="nav__link" href="/stories/">Stories</a></div>
      <div class="nav__item"><a class="nav__link" href="/compare/">Compare</a></div>
      <div class="nav__item"><a class="nav__link" href="/about/">About</a></div>
    </nav>
    <div class="nav__actions">
      <a class="btn btn--primary" href="/globe/">Explore globe</a>
    </div>
    <button class="nav__toggle" type="button" aria-expanded="false" aria-label="Menu"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5h14M2 13h14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg></button>
  </div>
</header>
{body}
<footer class="story-footer">
  <div class="wrap">
    <p>Wreckship memorial stories. Catalogue facts stay distinct from sourced statements. Unknown stays unknown.</p>
    <p><a href="/stories/">All stories</a> · <a href="/timeline/">Timeline</a> · <a href="/quiz/">Quiz</a> · <a href="/compare/">Compare</a></p>
  </div>
</footer>
</body>
</html>
"""


def story_json_ld(slug: str, name: str, description: str, cites: CiteBook, date: str) -> dict:
    url = f"{CANONICAL}/stories/{slug}/"
    citations = [
        {"@type": "CreativeWork", "url": cites.meta[u]["url"], "name": cites.meta[u]["title"]}
        for u in cites.order
    ]
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "@id": url + "#article",
                "headline": name,
                "description": description,
                "url": url,
                "inLanguage": "en",
                "datePublished": date,
                "isAccessibleForFree": True,
                "author": {"@type": "Organization", "name": "Wreckship"},
                "publisher": {"@type": "Organization", "name": "Wreckship", "url": CANONICAL + "/"},
                "citation": citations,
                "mainEntityOfPage": url,
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Wreckship", "item": CANONICAL + "/"},
                    {"@type": "ListItem", "position": 2, "name": "Stories", "item": CANONICAL + "/stories/"},
                    {"@type": "ListItem", "position": 3, "name": name, "item": url},
                ],
            },
        ],
    }


def build_story(slug: str) -> str:
    research = load_json(RESEARCH_DIR / f"{slug}.json")
    verification = load_json(VERIFY_DIR / f"{slug}.json")
    verdicts = verdict_map(verification)
    items = []
    for raw in all_items(research):
        kept = renderable(raw, verdicts)
        if kept:
            items.append(kept)

    buckets: dict[str, list[dict]] = {key: [] for key, _ in SECTIONS}
    for item in items:
        buckets[section_for(item)].append(item)

    # Timeline holds departure and other non-sinking events; sinking keeps the loss sequence.
    timeline_events = [it for it in items if "-ev-" in it["id"] and section_for(it) == "timeline"]
    sinking_events = [it for it in items if "-ev-" in it["id"] and section_for(it) == "sinking"]
    buckets["timeline"] = timeline_events + [it for it in buckets["timeline"] if it not in timeline_events]
    buckets["sinking"] = sinking_events + [it for it in buckets["sinking"] if it not in sinking_events]

    cites = CiteBook()
    cat = research["catalogue"]
    name = cat["name"]
    date = cat["date"]
    wreck_href = WRECK_HREF[slug]
    compare_ids = ",".join(
        [slug]
        + [
            it["slug"]
            for it in items
            if it.get("slug") and it["slug"] not in (slug, "estonia-2")
        ][:2]
    )

    summary_bits = []
    name_item = next((it for it in items if it["id"].endswith("-cat-name")), None)
    date_item = next((it for it in items if it["id"].endswith("-cat-date")), None)
    sea_item = next((it for it in items if it["id"].endswith("-cat-sea")), None)
    deaths_item = next((it for it in items if it["id"].endswith("-cat-deaths")), None)
    lead_ids = [it["id"] for it in (name_item, date_item, sea_item, deaths_item) if it]
    lead_cites = []
    for it in (name_item, date_item, sea_item, deaths_item):
        if it:
            lead_cites.extend(cites.add_sources(it.get("sources") or []))
    lead_cites = list(dict.fromkeys(lead_cites))
    sea_text = f" in {cat['sea']}" if sea_item else ""
    deaths_text = f" Catalogue deaths: {cat['deaths']}." if deaths_item else ""
    summary_bits.append(
        f'<p class="story-lead" data-item-ids="{" ".join(lead_ids)}">'
        f"{e(name)} is the catalogue name for this record, dated {e(date)}{e(sea_text)}."
        f"{e(deaths_text)} {cites.marks(lead_cites)}</p>"
    )

    casualty_item = next((it for it in items if it["id"] in CASUALTY_IDS), None)
    if casualty_item:
        summary_bits.append(
            '<p class="story-lead-note">Casualty figures that differ are shown later as an attributed range.</p>'
        )

    nav_links = []
    section_html = []
    for key, label in SECTIONS:
        if key == "wreck" and not buckets["wreck"]:
            continue
        nav_links.append(f'<a href="#{key}">{e(label)}</a>')
        if key == "sources":
            continue
        inner = []
        if key == "summary":
            inner.extend(summary_bits)
        if key == "casualties":
            inner.append(
                '<p class="story-section-note">Where sources disagree, each figure is listed with its attribution. No single total is treated as exact unless the verified item says so.</p>'
            )
        for item in buckets[key]:
            inner.append(fact_html(item, cites, as_range=(item["id"] in CASUALTY_IDS)))
        if key == "related":
            inner.append(
                f'<p class="story-tools">Catalogue record: <a href="{e(wreck_href)}">{e(name)}</a>. '
                f'<a href="/compare/?ids={e(compare_ids)}">Compare related wrecks</a>. '
                f'<a href="/timeline/">Timeline</a>. <a href="/quiz/">Quiz</a>.</p>'
            )
        section_html.append(
            f'<section class="story-section" id="{key}" aria-labelledby="{key}-h">'
            f'<h2 id="{key}-h">{e(label)}</h2>{"".join(inner)}</section>'
        )

    source_items = []
    for i, url in enumerate(cites.order, start=1):
        meta = cites.meta[url]
        source_items.append(
            f'<li id="src-{i}"><a href="{e(url)}">{e(meta["title"])}</a>'
            f' — {e(meta["publisher"])}. Accessed {e(meta["accessed"])}.</li>'
        )
    section_html.append(
        '<section class="story-section" id="sources" aria-labelledby="sources-h">'
        '<h2 id="sources-h">Sources</h2>'
        f'<ol class="story-sources">{"".join(source_items)}</ol></section>'
    )

    description = f"{name}, {date}. Memorial account drawn only from fact-checked catalogue and source items."
    body = f"""
<main id="main-content" class="wx-main story-main">
  <div class="wrap story-wrap">
    <nav class="story-crumbs" aria-label="Breadcrumb">
      <a href="/">Wreckship</a> / <a href="/stories/">Stories</a> / <span>{e(name)}</span>
    </nav>
    <header class="wx-hero story-hero">
      <p class="pill"><span>Memorial story</span><span class="muted">{e(date)}</span></p>
      <h1>{e(name)}</h1>
      <p class="hero__lead">A sourced account of the loss. Interpretations are labelled with who holds them.</p>
      <p class="wx-meta"><a href="{e(wreck_href)}">Open the {e(name)} wreck record</a></p>
    </header>
    <div class="story-layout">
      <nav class="story-toc" aria-label="Sections">{"".join(nav_links)}</nav>
      <article class="story-article">
        {"".join(section_html)}
      </article>
    </div>
  </div>
</main>
"""
    return page_shell(
        title=f"{name} memorial story | Wreckship",
        description=description,
        canonical=f"{CANONICAL}/stories/{slug}/",
        json_ld=story_json_ld(slug, name, description, cites, date),
        body=body,
        story=True,
    )


def hub_card(slug: str) -> str:
    research = load_json(RESEARCH_DIR / f"{slug}.json")
    verification = load_json(VERIFY_DIR / f"{slug}.json")
    verdicts = verdict_map(verification)
    items = [renderable(it, verdicts) for it in all_items(research)]
    items = [it for it in items if it]
    name_item = next(it for it in items if it["id"].endswith("-cat-name"))
    date_item = next(it for it in items if it["id"].endswith("-cat-date"))
    deaths_item = next(it for it in items if it["id"].endswith("-cat-deaths"))
    name = format_value(name_item["value"]) if name_item["verdict"] == "pass" else name_item["corrected_text"]
    date = format_value(date_item["value"]) if date_item["verdict"] == "pass" else date_item["corrected_text"]
    deaths = format_value(deaths_item["value"]) if deaths_item["verdict"] == "pass" else deaths_item["corrected_text"]
    sea = research["catalogue"].get("sea") or ""
    sea_item = next((it for it in items if it["id"].endswith("-cat-sea")), None)
    sea_html = f'<p class="story-card-sea">{e(sea)}</p>' if sea_item else ""
    ids = " ".join(it["id"] for it in (name_item, date_item, deaths_item, sea_item) if it)
    return (
        f'<a class="wx-card story-card" href="/stories/{e(slug)}/" data-item-ids="{e(ids)}">'
        f'<h2 class="wx-card-title">{e(name)}</h2>'
        f'<p class="wx-card-meta"><span>{e(date)}</span><span>Catalogue deaths: {e(deaths)}</span></p>'
        f"{sea_html}</a>"
    )


def build_hub() -> str:
    cards = "\n".join(hub_card(slug) for slug in SLUGS)
    compare = ",".join(SLUGS)
    description = "Five fact-checked memorial stories: Titanic, Wilhelm Gustloff, Lusitania, MS Estonia, and Doña Paz."
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": CANONICAL + "/stories/#page",
                "name": "Memorial stories",
                "url": CANONICAL + "/stories/",
                "description": description,
                "isPartOf": {"@id": CANONICAL + "/#site"},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Wreckship", "item": CANONICAL + "/"},
                    {"@type": "ListItem", "position": 2, "name": "Stories", "item": CANONICAL + "/stories/"},
                ],
            },
        ],
    }
    body = f"""
<main id="main-content" class="wx-main story-main">
  <div class="wrap story-wrap">
    <nav class="story-crumbs" aria-label="Breadcrumb">
      <a href="/">Wreckship</a> / <span>Stories</span>
    </nav>
    <header class="wx-hero story-hero">
      <p class="pill"><span>Memorial stories</span><span class="muted">Five disasters</span></p>
      <h1>Stories</h1>
      <p class="hero__lead">Long-form accounts built only from fact-checked catalogue and source items. Each story links to the wreck record, compare, timeline, and quiz.</p>
      <p class="wx-meta"><a href="/compare/?ids={e(compare)}">Compare these five wrecks</a> · <a href="/timeline/">Timeline</a> · <a href="/quiz/">Quiz</a></p>
    </header>
    <div class="story-hub-grid">
      {cards}
    </div>
    <section class="wx-panel" aria-labelledby="stories-method-heading">
      <h2 id="stories-method-heading">How a story is built</h2>
      <p>Each memorial page is assembled from the research file and the fact-check file for that wreck. A statement is rendered only when the fact-check verdict is pass or fix. A pass keeps the historian text. A fix uses the corrected text exactly. Any other verdict is left off the page, so an unverified sentence is not published as a fact.</p>
      <p>Catalogue fields stay labelled as catalogue fields. Sourced statements stay attributed to their sources. A casualty range stays a range and is not turned into a single number. Unknown stays unknown. The five stories are Titanic, Wilhelm Gustloff, Lusitania, Estonia, and Doña Paz. Each page links back to the matching wreck record.</p>
      <p>These pages are educational catalogue reading. They are not a navigation aid and they are not a diving guide. Timeline and quiz links are present for the later routes. Until those routes land, the story text and the wreck record remain the sources to read.</p>
    </section>
  </div>
</main>
"""
    return page_shell(
        title="Memorial stories | Wreckship",
        description=description,
        canonical=CANONICAL + "/stories/",
        json_ld=json_ld,
        body=body,
        story=False,
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "index.html").write_text(build_hub(), encoding="utf-8")
    for slug in SLUGS:
        dest = OUT_DIR / slug
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "index.html").write_text(build_story(slug), encoding="utf-8")
        print(f"wrote stories/{slug}/index.html")
    print("wrote stories/index.html")


if __name__ == "__main__":
    main()
