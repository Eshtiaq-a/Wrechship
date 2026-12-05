#!/usr/bin/env python3
"""Generate static 1200×630 Open Graph cards (requires Pillow)."""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SOCIAL = ROOT / "assets" / "social"
WRECKS = SOCIAL / "wrecks"
W, H = 1200, 630


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    if Path(path).exists():
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_card(path: Path, title: str, subtitle: str, eyebrow: str = "WRECKSHIP") -> None:
    img = Image.new("RGB", (W, H), "#03060c")
    draw = ImageDraw.Draw(img)
    for i in range(40):
        y = int(H * i / 40)
        shade = 12 + i
        draw.line([(0, y), (W, y)], fill=(shade, 18 + i // 2, 28 + i // 3))
    draw.rectangle([0, 0, 18, H], fill="#2dd4bf")
    draw.text((56, 72), eyebrow, font=font(34, True), fill="#2dd4bf")
    f_title = font(58, True)
    words = title.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=f_title) <= W - 120:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    y = 170
    for line in lines[:3]:
        draw.text((56, y), line, font=f_title, fill="#e0e5ec")
        y += 72
    draw.text((56, min(y + 18, 480)), subtitle[:90], font=font(28), fill="#7c93a6")
    draw.text(
        (56, 560),
        "Educational historical record · Not for navigation",
        font=font(22),
        fill="#4a5c6c",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=True)


def main() -> int:
    SOCIAL.mkdir(parents=True, exist_ok=True)
    draw_card(
        SOCIAL / "og-default.png",
        "Shipwrecks & maritime incidents",
        "Interactive 3D map and verified historical catalogue",
    )
    draw_card(
        SOCIAL / "og-explore.png",
        "Explore maritime history",
        "Categories, wartime themes, and notable wreck collections",
    )
    draw_card(
        SOCIAL / "og-wrecks.png",
        "Notable shipwreck directory",
        "200 curated records with sources and map links",
    )

    count = 0
    for d in sorted((ROOT / "wreck").iterdir()):
        if not d.is_dir():
            continue
        html_path = d / "index.html"
        if not html_path.exists():
            continue
        html = html_path.read_text(encoding="utf-8", errors="ignore")
        if "noindex" in html:
            continue
        h1 = re.search(r"<h1>(.*?)</h1>", html)
        sub = re.search(r'<div class="subtitle">(.*?)</div>', html)
        name = re.sub(r"<[^>]+>", "", h1.group(1)) if h1 else d.name
        subtitle = re.sub(r"<[^>]+>", "", sub.group(1)) if sub else "Maritime incident"
        draw_card(WRECKS / f"{d.name}.png", name, subtitle)
        count += 1
    print(f"wrote brand cards + {count} wreck cards to {SOCIAL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
