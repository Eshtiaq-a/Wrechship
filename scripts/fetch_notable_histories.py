#!/usr/bin/env python3
"""
Fetch full historical narratives and verified Wikimedia Commons photographs
for the 200 Notable Shipwrecks listed in wrecks/index.html.

100% free ($0) using public Wikipedia & Wikimedia Commons APIs with full
CC BY-SA / Public Domain attribution.

Output: data/notable_histories.json
"""

from __future__ import annotations

import concurrent.futures
import html as html_lib
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
WRECKS_HTML = ROOT / "wrecks" / "index.html"
SHARDS_DIR = ROOT / "dist" / "data" / "shards"
OUT_PATH = ROOT / "data" / "notable_histories.json"

USER_AGENT = "WreckshipMaritimeArchive/1.0 (https://www.wreckship.me; educational maritime history)"

SKIP_SECTIONS = {
    "see also", "references", "notes", "footnotes", "citations", "sources",
    "bibliography", "further reading", "external links", "gallery",
    "in popular culture", "popular culture", "cultural impact", "media",
    "books", "films", "documentaries", "television", "literature",
    "explanatory notes", "works cited", "citations and notes",
    "references and notes", "secondary sources", "primary sources",
}

BAD_IMAGE_PATTERNS = re.compile(
    r"(flag_of_|coat_of_arms|ensign|naval_jack|emblem|crest|seal_of_|logo|icon|"
    r"ambox|question_book|commons-logo|wiki_letter|disambig|folder_hexagonal|"
    r"red_pog|blue_pog|location_dot|locator_map|blank_map|outline_map|"
    r"stub|padlock|edit-clear|crystal_clear|nuvola_|gnome-|tango_|"
    r"\.svg$|\.ogg$|\.ogv$|\.webm$|\.pdf$|\.djvu$|\.tif$|\.tiff$)",
    re.I,
)

# Manual title overrides for known ambiguous or tricky slugs among the 200 notable wrecks
TITLE_OVERRIDES: dict[str, str] = {
    "wilhelm-gustloff": "MV Wilhelm Gustloff",
    "goya": "MV Goya",
    "cap-arcona": "SS Cap Arcona",
    "general-von-steuben": "SS General von Steuben",
    "dona-paz": "MV Doña Paz",
    "lancastria": "RMS Lancastria",
    "junyo-maru": "Jun'yō Maru",
    "toyama-maru": "Toyama Maru",
    "armenia": "Soviet hospital ship Armenia",
    "yamato": "Japanese battleship Yamato",
    "bismarck": "German battleship Bismarck",
    "tamatsu-maru": "Tamatsu Maru",
    "oria": "SS Oria (1920)",
    "titanic": "Titanic",
    "lusitania": "RMS Lusitania",
    "arizona": "USS Arizona",
    "empress-of-ireland": "RMS Empress of Ireland",
    "mayasan-maru": "Mayasan Maru",
    "estonia": "MS Estonia",
    "nikkin-maru": "Nikkin Maru",
    "tango-maru": "Tango Maru",
    "kiangya": "SS Kiangya",
    "dong-fang-zhi-xing": "Sinking of Dongfang zhi Xing",
    "thielbek": "SS Thielbek",
    "moero": "Moero",
    "petrella": "SS Petrella",
    "yoshida-maru-no1": "Yoshida Maru No. 1",
    "rigel": "MS Rigel",
    "k-141-kursk": "Kursk submarine disaster",
    "lenin": "SS Lenin",
    "andrea-doria": "SS Andrea Doria",
    "costa-concordia": "Costa Concordia disaster",
    "hmhs-britannic": "HMHS Britannic",
    "edmund-fitzgerald": "SS Edmund Fitzgerald",
    "deepwater-horizon": "Deepwater Horizon explosion",
    "exxon-valdez": "Exxon Valdez oil spill",
    "mont-blanc": "SS Mont-Blanc",
    "hood": "HMS Hood",
    "vasa": "Vasa (ship)",
    "carpathia": "RMS Carpathia",
    "tek-sing": "Tek Sing",
    "thistlegorm": "SS Thistlegorm",
    "sultana": "Sultana (steamboat)",
    "cressy-aboukir-hogue": "Action of 22 September 1914",
    "gallia": "SS Gallia",
    "toya-maru": "Tōya Maru",
    "queen-mary": "HMS Queen Mary",
    "indefatigable": "HMS Indefatigable (1909)",
    "good-hope": "HMS Good Hope (1901)",
    "eastland": "SS Eastland",
    "mediterranean-migrant-shipwreck-18-apr-2015": "19 April 2015 Mediterranean Sea migrant shipwreck",
    "vanguard": "HMS Vanguard (1909)",
    "royal-oak": "HMS Royal Oak (08)",
    "general-slocum": "PS General Slocum",
    "al-salam-boccaccio-98": "MS al-Salam Boccaccio 98",
    "al-salam-boccaccio-98-2": "MS al-Salam Boccaccio 98",
    "la-provence": "SS La Provence",
    "bulwark": "HMS Bulwark (1899)",
    "indianapolis": "USS Indianapolis (CA-35)",
    "defence": "HMS Defence (1763)",
    "princess-of-the-stars": "MV Princess of the Stars",
    "invincible": "HMS Invincible (1907)",
    "bukoba": "MV Bukoba",
    "blenheim-java": "HMS Blenheim (1761)",
    "lefort": "Russian ship of the line Lefort",
    "mendi": "SS Mendi",
    "athos": "SS Athos",
    "blucher": "SMS Blücher",
    "st-george": "HMS St George (1785)",
    "salem-express": "MV Salem Express",
    "repulse": "HMS Repulse (1916)",
    "leon-gambetta": "French cruiser Léon Gambetta",
    "queen-charlotte": "HMS Queen Charlotte (1790)",
    "tampomas-ii": "MV Tampomas II",
    "san-telmo": "San Telmo (1788)",
    "admiral-nakhimov": "SS Admiral Nakhimov",
    "kawachi": "Japanese battleship Kawachi",
    "princess-alice": "SS Princess Alice (1865)",
    "la-bourgogne": "SS La Bourgogne",
    "utopia": "SS Utopia",
    "sewol": "Sinking of MV Sewol",
    "prince-of-wales": "HMS Prince of Wales (53)",
    "ara-general-belgrano": "ARA General Belgrano",
    "herald-of-free-enterprise": "MS Herald of Free Enterprise",
    "senopati-nusantara": "MV Senopati Nusantara",
    "principessa-mafalda": "SS Principessa Mafalda",
    "spice-islander-i": "MV Spice Islander I",
    "nyerere": "MV Nyerere",
    "victoria": "HMS Victoria (1887)",
    "thresher": "USS Thresher (SSN-593)",
    "ghazi": "PNS Ghazi",
    "iolaire": "HMY Iolaire",
    "sindhurakshak": "INS Sindhurakshak (S63)",
    "cheonan": "ROKS Cheonan sinking",
    "ara-san-juan": "ARA San Juan (S-42)",
    "conception": "Sinking of MV Conception",
    "morro-castle": "SS Morro Castle (1930)",
    "bayesian": "Sinking of Bayesian",
    "titan-submersible": "Titan submersible implosion",
    "torrey-canyon": "SS Torrey Canyon",
    "scharnhorst": "German battleship Scharnhorst",
    "sinfra": "SS Sinfra",
    "awa-maru": "Awa Maru (1943)",
    "le-joola": "MV Le Joola",
    "arisan-maru": "Arisan Maru",
    "gaetano-donizetti": "SS Gaetano Donizetti",
    "kamakura-maru": "MV Kamakura Maru",
    "principe-umberto": "SS Principe Umberto",
    "hawaii-maru": "Hawaii Maru",
    "teiyo-maru": "Teiyō Maru",
    "hong-moh": "SS Hong Moh",
    "bismarck-sea": "USS Bismarck Sea",
    "nazreen-1": "MV Nasrin-1",
    "lake-albert-boat-disaster": "2014 Lake Albert boat disaster",
}


def api_get(url: str, retries: int = 3) -> dict[str, Any] | None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            if attempt + 1 < retries:
                time.sleep(0.8 * (attempt + 1))
    return None


def ascii_fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c))


def strip_html(s: str) -> str:
    if not s:
        return ""
    text = re.sub(r"<[^>]+>", "", s)
    text = html_lib.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def extract_wiki_title_from_url(url: str) -> str | None:
    m = re.match(r"^https?://en\.wikipedia\.org/wiki/([^#?]+)", url or "")
    if not m:
        return None
    title = urllib.parse.unquote(m.group(1)).replace("_", " ").strip()
    if title.lower().startswith(("list of ", "category:", "portal:", "file:", "template:")):
        return None
    return title


def parse_year(date_str: str) -> str:
    m = re.search(r"\b(1[5-9]\d{2}|20\d{2})\b", str(date_str or ""))
    return m.group(1) if m else ""


def search_wikipedia_title(name: str, year: str, sea: str) -> str | None:
    queries = [
        f'"{name}" shipwreck OR sinking OR vessel {year}'.strip(),
        f"{name} ship {year}".strip(),
        f"{name} maritime disaster",
    ]
    name_tokens = [t for t in re.findall(r"[a-z0-9]{3,}", ascii_fold(name).lower()) if t not in {"hms", "uss", "rms", "mv", "ms", "ss", "ijn", "sms", "ara", "ins", "pns", "the", "ship", "sinking"}]
    for q in queries:
        params = urllib.parse.urlencode({
            "action": "query",
            "list": "search",
            "srsearch": q,
            "srlimit": 6,
            "format": "json",
            "utf8": 1,
        })
        data = api_get(f"https://en.wikipedia.org/w/api.php?{params}")
        if not data:
            continue
        results = data.get("query", {}).get("search", [])
        best_title = None
        best_score = -1.0
        for item in results:
            title = item.get("title", "")
            tl = ascii_fold(title).lower()
            snip = ascii_fold(strip_html(item.get("snippet", ""))).lower()
            if tl.startswith("list of ") or "(disambiguation)" in tl:
                continue
            sc = 0.0
            for tok in name_tokens:
                if tok in tl:
                    sc += 3.0
                elif tok in snip:
                    sc += 1.0
            if year and (year in tl or year in snip):
                sc += 2.5
            if any(k in tl or k in snip for k in ("shipwreck", "sank", "sinking", "torpedoed", "vessel", "liner", "ferry", "submarine", "battleship", "cruiser", "destroyer", "freighter", "steamer", "tanker", "wreck")):
                sc += 2.0
            if sc > best_score and sc >= 4.0:
                best_score = sc
                best_title = title
        if best_title:
            return best_title
    return None


def clean_paragraph(text: str) -> str:
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"\[(?:citation needed|clarification needed|note \d+|better source needed|verify)\]", "", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_wiki_extract(extract: str) -> tuple[list[str], list[dict[str, Any]]]:
    """Parse MediaWiki plain-text extract with == Heading == markers into lead + structured chapters."""
    if not extract:
        return [], []
    lines = extract.splitlines()
    lead_paras: list[str] = []
    sections: list[dict[str, Any]] = []
    cur_heading: str | None = None
    cur_paras: list[str] = []

    def flush():
        nonlocal cur_heading, cur_paras
        if cur_heading is None:
            for p in cur_paras:
                cp = clean_paragraph(p)
                if len(cp) >= 40:
                    lead_paras.append(cp)
        else:
            hl = cur_heading.strip().lower()
            if hl not in SKIP_SECTIONS and not any(hl.startswith(s) for s in ("list of ", "references", "see also", "external links", "bibliography", "further reading")):
                cleaned = [clean_paragraph(p) for p in cur_paras if len(clean_paragraph(p)) >= 45]
                if cleaned:
                    sections.append({"heading": cur_heading.strip(), "paragraphs": cleaned[:5]})
        cur_paras = []

    heading_re = re.compile(r"^(={2,4})\s*(.+?)\s*\1\s*$")
    for line in lines:
        s = line.strip()
        if not s:
            continue
        m = heading_re.match(s)
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            if level == 2:
                flush()
                cur_heading = title
            elif level == 3 and cur_heading is not None:
                # Merge meaningful level-3 subheadings as distinct readable chapters if not skip
                if title.lower() not in SKIP_SECTIONS and cur_heading.lower() not in SKIP_SECTIONS:
                    flush()
                    cur_heading = title
        else:
            cur_paras.append(s)
    flush()

    # Trim lead to max 3 rich paragraphs and sections to max 6 richest historical chapters
    lead_paras = lead_paras[:3]
    # Keep total story focused (~1,600 words max) so JSON stays compact & reading flow is crisp
    selected_sections: list[dict[str, Any]] = []
    total_words = sum(len(p.split()) for p in lead_paras)
    for sec in sections:
        if len(selected_sections) >= 6 or total_words >= 1550:
            break
        kept_paras = []
        for p in sec["paragraphs"]:
            w = len(p.split())
            if total_words + w > 1750 and kept_paras:
                break
            kept_paras.append(p)
            total_words += w
        if kept_paras:
            selected_sections.append({"heading": sec["heading"], "paragraphs": kept_paras})

    return lead_paras, selected_sections


def fetch_commons_image_info(file_title: str) -> dict[str, str] | None:
    """Fetch verified Commons image URLs (hero 1280px, card 640px) + license/credit."""
    if not file_title or BAD_IMAGE_PATTERNS.search(file_title):
        return None
    full_title = file_title if file_title.startswith("File:") else f"File:{file_title}"
    params = urllib.parse.urlencode({
        "action": "query",
        "titles": full_title,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1280,
        "format": "json",
        "utf8": 1,
    })
    data = api_get(f"https://en.wikipedia.org/w/api.php?{params}")
    if not data:
        return None
    pages = data.get("query", {}).get("pages", {})
    for page in pages.values():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = info.get("mime", "")
        if not mime.startswith("image/") or "svg" in mime or "tiff" in mime:
            continue
        w = int(info.get("width") or 0)
        h = int(info.get("height") or 0)
        if w < 300 or h < 200:
            continue
        hero_url = info.get("thumburl") or info.get("url") or ""
        if not hero_url.startswith("https://upload.wikimedia.org/"):
            continue
        # Derive 640px card thumbnail URL from thumburl if present
        card_url = re.sub(r"/\d+px-([^/]+)$", r"/640px-\1", hero_url)
        meta = info.get("extmetadata") or {}
        artist = strip_html((meta.get("Artist") or {}).get("value", ""))[:120]
        license_name = strip_html((meta.get("LicenseShortName") or {}).get("value", ""))[:60]
        caption = strip_html((meta.get("ImageDescription") or {}).get("value", ""))[:220]
        commons_url = info.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(full_title.replace(' ', '_'))}"
        return {
            "hero_url": hero_url,
            "card_url": card_url,
            "width": w,
            "height": h,
            "artist": artist or "Wikimedia Commons contributor",
            "license": license_name or "Public Domain / CC",
            "caption": caption,
            "commons_url": commons_url,
        }
    return None


def fetch_article_bundle(title: str) -> dict[str, Any] | None:
    params = urllib.parse.urlencode({
        "action": "query",
        "titles": title,
        "redirects": 1,
        "prop": "extracts|pageimages|images|info",
        "explaintext": 1,
        "exsectionformat": "wiki",
        "piprop": "name|thumbnail",
        "pithumbsize": 1280,
        "imlimit": 20,
        "inprop": "url",
        "format": "json",
        "utf8": 1,
    })
    data = api_get(f"https://en.wikipedia.org/w/api.php?{params}")
    if not data:
        return None
    pages = data.get("query", {}).get("pages", {})
    for pid, page in pages.items():
        if str(pid) == "-1" or page.get("missing") is not None:
            return None
        resolved_title = page.get("title", title)
        if resolved_title.lower().startswith("list of "):
            return None
        extract = page.get("extract") or ""
        if len(extract.strip()) < 150:
            return None
        lead, sections = parse_wiki_extract(extract)
        if not lead:
            return None

        # Resolve best photograph: try lead pageimage first, then article images
        image_data = None
        page_image = page.get("pageimage")
        if page_image and not BAD_IMAGE_PATTERNS.search(page_image):
            image_data = fetch_commons_image_info(page_image)
        if not image_data:
            for im in (page.get("images") or []):
                im_title = im.get("title", "")
                if BAD_IMAGE_PATTERNS.search(im_title):
                    continue
                if re.search(r"\.(jpe?g|png|webp)$", im_title, re.I):
                    image_data = fetch_commons_image_info(im_title)
                    if image_data:
                        break

        word_count = sum(len(p.split()) for p in lead) + sum(
            len(p.split()) for s in sections for p in s["paragraphs"]
        )
        lead_excerpt = lead[0]
        if len(lead_excerpt) > 210:
            lead_excerpt = lead_excerpt[:207].rsplit(" ", 1)[0].rstrip(",;:") + "…"

        return {
            "wiki_title": resolved_title,
            "wiki_url": page.get("fullurl") or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(resolved_title.replace(' ', '_'))}",
            "lead_excerpt": lead_excerpt,
            "lead": lead,
            "sections": sections,
            "word_count": word_count,
            "read_minutes": max(1, round(word_count / 210)),
            "image": image_data,
        }
    return None


def load_notable_records() -> list[dict[str, Any]]:
    html = WRECKS_HTML.read_text(encoding="utf-8")
    pairs = re.findall(r'<li><a href="/wreck/([^/"]+)/">([^<]+)</a>', html)
    idx = json.loads((SHARDS_DIR / "index.json").read_text(encoding="utf-8"))
    shards: dict[int, list[dict]] = {}
    out = []
    for rank, (slug, label) in enumerate(pairs, start=1):
        lookup = idx["slugs"].get(slug) or idx["slugs"].get(idx.get("aliases", {}).get(slug, ""))
        if not lookup:
            continue
        sid, ridx = lookup
        if sid not in shards:
            shards[sid] = json.loads((SHARDS_DIR / f"wrecks-{sid}.json").read_text(encoding="utf-8"))
        rec = shards[sid][ridx]
        out.append({
            "rank": rank,
            "slug": slug,
            "display_name": html_lib.unescape(label),
            "rec": rec,
        })
    return out


def process_one(item: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    slug = item["slug"]
    rec = item["rec"]
    name = item["display_name"]
    year = parse_year(rec.get("date", ""))
    sea = str(rec.get("sea") or "")

    # 1. Determine best Wikipedia article title
    title = TITLE_OVERRIDES.get(slug)
    if not title:
        srcs = rec.get("src") or []
        if isinstance(srcs, str):
            srcs = [srcs]
        for u in srcs:
            t = extract_wiki_title_from_url(str(u))
            if t:
                title = t
                break
    if not title:
        title = search_wikipedia_title(name, year, sea)

    bundle = fetch_article_bundle(title) if title else None
    if not bundle and title:
        # Fallback search if direct URL title didn't work
        alt = search_wikipedia_title(name, year, sea)
        if alt and alt != title:
            bundle = fetch_article_bundle(alt)

    entry: dict[str, Any] = {
        "rank": item["rank"],
        "slug": slug,
        "name": name,
        "date": str(rec.get("date") or "Unknown"),
        "year": int(year) if year.isdigit() else None,
        "cls": str(rec.get("cls") or "other"),
        "deaths": rec.get("deaths"),
        "sea": sea or "Unknown location",
        "lat": rec.get("lat"),
        "lon": rec.get("lon"),
        "precision": str(rec.get("precision") or "unknown"),
        "catalog_desc": str(rec.get("desc") or ""),
    }

    if bundle:
        entry.update(bundle)
    else:
        desc = entry["catalog_desc"] or f"{name} is a documented maritime disaster recorded in the Wreckship archive."
        entry.update({
            "wiki_title": None,
            "wiki_url": None,
            "lead_excerpt": desc[:207] + ("…" if len(desc) > 207 else ""),
            "lead": [desc],
            "sections": [],
            "word_count": len(desc.split()),
            "read_minutes": 1,
            "image": None,
        })

    return slug, entry


def main() -> None:
    items = load_notable_records()
    print(f"Fetching full histories & Wikimedia images for {len(items)} notable wrecks...")

    results: dict[str, dict[str, Any]] = {}
    with_history = 0
    with_sections = 0
    with_image = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(process_one, it) for it in items]
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            slug, entry = fut.result()
            results[slug] = entry
            done += 1
            if entry.get("wiki_url"):
                with_history += 1
            if entry.get("sections"):
                with_sections += 1
            if entry.get("image"):
                with_image += 1
            if done % 25 == 0 or done == len(items):
                print(f"  [{done}/{len(items)}] histories={with_history}, multi-section={with_sections}, photos={with_image}")

    # Preserve canonical rank order
    ordered = {k: results[k] for k in sorted(results, key=lambda s: results[s]["rank"])}
    payload = {
        "schema_version": "notable-histories-v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "license_notice": "Historical narratives adapted from Wikipedia under CC BY-SA 4.0; archival photographs from Wikimedia Commons under their respective Public Domain / CC licenses.",
        "count": len(ordered),
        "stats": {
            "with_history": with_history,
            "with_sections": with_sections,
            "with_image": with_image,
        },
        "wrecks": ordered,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size_kb = OUT_PATH.stat().st_size / 1024
    print(f"Saved {OUT_PATH} ({size_kb:.1f} KB) — {with_history}/200 histories, {with_sections}/200 multi-section, {with_image}/200 real photos!")


if __name__ == "__main__":
    main()
