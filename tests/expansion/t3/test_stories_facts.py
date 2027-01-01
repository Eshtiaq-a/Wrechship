#!/usr/bin/env python3
"""Every rendered T3 story fact must map to a pass/fix item. Fail/unverifiable text is absent."""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SLUGS = ["titanic", "wilhelm-gustloff", "lusitania", "estonia", "dona-paz"]
RESEARCH = ROOT / "data/expansion/stories/research"
VERIFY = ROOT / "data/expansion/stories/verification"
STORIES = ROOT / "stories"


def fail(msg: str) -> None:
    print("FAIL:", msg)
    raise SystemExit(1)


def items_of(research: dict) -> list[dict]:
    out = []
    for key in ("catalogue_items", "sourced", "events", "interpretation", "related"):
        out.extend(research.get(key) or [])
    return out


def visible_text(raw: str) -> str:
    text = re.sub(r"<script[\s\S]*?</script>", " ", raw, flags=re.I)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(text)


def main() -> None:
    hub = STORIES / "index.html"
    if not hub.exists():
        fail("missing stories/index.html — run python3 scripts/build_stories.py")
    hub_html = hub.read_text(encoding="utf-8")
    if 'href="https://www.wreckship.me/stories/"' not in hub_html:
        fail("hub canonical missing")

    for slug in SLUGS:
        research = json.loads((RESEARCH / f"{slug}.json").read_text(encoding="utf-8"))
        verification = json.loads((VERIFY / f"{slug}.json").read_text(encoding="utf-8"))
        page_path = STORIES / slug / "index.html"
        if not page_path.exists():
            fail(f"missing {page_path}")
        raw = page_path.read_text(encoding="utf-8")
        text = visible_text(raw)
        verdicts = verification["items"]
        research_items = {it["id"]: it for it in items_of(research)}

        rendered_ids = set(re.findall(r'data-item-id="([^"]+)"', raw))
        extra_ids = set()
        for group in re.findall(r'data-item-ids="([^"]+)"', raw):
            extra_ids.update(group.split())
        all_rendered = rendered_ids | extra_ids

        if f'https://www.wreckship.me/stories/{slug}/' not in raw:
            fail(f"{slug}: canonical missing")
        if '"@type": "Article"' not in raw:
            fail(f"{slug}: Article JSON-LD missing")
        if "BreadcrumbList" not in raw:
            fail(f"{slug}: breadcrumbs missing")
        wreck_href = "/wreck/estonia/" if slug == "estonia" else f"/wreck/{slug}/"
        if wreck_href not in raw:
            fail(f"{slug}: missing wreck link {wreck_href}")
        if slug == "estonia" and 'href="/wreck/estonia/"' not in raw:
            fail("estonia story must link to /wreck/estonia/")
        if "/compare/?ids=" not in raw or "/timeline/" not in raw or "/quiz/" not in raw:
            fail(f"{slug}: missing compare/timeline/quiz links")
        if "Accessed " not in raw:
            fail(f"{slug}: sources missing access date")

        for item_id, rec in verdicts.items():
            verdict = rec.get("verdict")
            item = research_items[item_id]
            if verdict in ("pass", "fix"):
                if item_id not in rendered_ids:
                    fail(f"{slug}: pass/fix item not rendered: {item_id}")
                if verdict == "pass":
                    claim = item["claim"]
                    value = item.get("value")
                    value_text = ""
                    if isinstance(value, str):
                        value_text = value
                    elif isinstance(value, (int, float)):
                        value_text = str(value)
                    elif isinstance(value, dict) and "lat" in value:
                        value_text = str(value["lat"])
                    if claim not in text and (not value_text or value_text not in text):
                        fail(f"{slug}: pass historian text missing for {item_id}")
                else:
                    corrected = rec.get("corrected_text") or ""
                    attr = re.search(
                        rf'data-item-id="{re.escape(item_id)}"[^>]*data-corrected-text="([^"]*)"',
                        raw,
                    )
                    if not attr:
                        fail(f"{slug}: fix item missing data-corrected-text for {item_id}")
                    if html.unescape(attr.group(1)) != corrected:
                        fail(f"{slug}: fix corrected_text mismatch for {item_id}")
                    quotes = re.findall(r"'([^']{8,})'|\"([^\"]{8,})\"", corrected)
                    flat = [a or b for a, b in quotes]
                    if flat:
                        if not any(q in text for q in flat):
                            fail(f"{slug}: fix corrected quote missing for {item_id}")
                    elif corrected.startswith("Claim:"):
                        claim_bit = corrected[6:].split(" Quote:")[0].split(" Add ")[0].strip()
                        if claim_bit and claim_bit not in text:
                            fail(f"{slug}: fix corrected claim missing for {item_id}")
                    for leak in (
                        "Replace BMI quotes",
                        "Keep the Lawphil quote",
                        "Keep Britannica quote",
                        "Replace Britannica quote",
                        "Quote from the PDF",
                        "PDF text, not a pipe-joined",
                    ):
                        if leak in text:
                            fail(f"{slug}: fact-check editor note leaked into story text: {leak}")
            elif verdict in ("fail", "unverifiable"):
                if item_id in all_rendered:
                    fail(f"{slug}: dropped item rendered: {item_id}")
                if item["claim"] and item["claim"] in text:
                    fail(f"{slug}: fail/unverifiable claim text appears: {item_id}")
            else:
                fail(f"{slug}: unknown verdict {verdict} for {item_id}")

        for item_id in all_rendered:
            rec = verdicts.get(item_id)
            if not rec or rec.get("verdict") not in ("pass", "fix"):
                fail(f"{slug}: rendered id is not pass/fix: {item_id}")

        if slug == "estonia":
            if 'href="/wreck/estonia/"' not in raw:
                fail("estonia story must link to /wreck/estonia/")
            if 'href="/wreck/estonia-2/"' in raw or 'href="/compare/?ids=estonia,estonia-2' in raw:
                fail("estonia story must not navigate to estonia-2")

        print(f"PASS {slug}: rendered {len(rendered_ids)} fact articles")

    print("PASS test_stories_facts")


if __name__ == "__main__":
    main()
    sys.exit(0)
