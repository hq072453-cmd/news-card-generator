#!/usr/bin/env python3
"""
news-card-generator :: card_renderer.py

Render a daily news summary as a 6-card 1080x1080 social deck.

Each card is an illustration panel on top and a dark typographic panel below,
with four card types:

    cover    big number/date + headline
    point    one takeaway, optional supporting line
    impact   same layout, heavier headline (for the "why it matters" card)
    end      3-line recap + call to action

A deck is a JSON list of cards. Only `headline` is required; everything else
has a sensible default. If `art` is missing the renderer draws a procedural
gradient panel from the card's accent colour, so a deck runs with no assets.

Usage
-----
  python card_renderer.py examples/deck.json -o out/
  python card_renderer.py examples/deck.json -o out/ --sheet   # + contact sheet
  python card_renderer.py examples/deck.json -o out/ --font-dir /path/to/fonts

Deck fields
-----------
  type       cover | point | impact | end            (default point)
  headline   main sentence, wrapped to fit
  big        huge display text above the headline (a number, a date, a symbol)
  kicker     small accent line above the headline
  foot       supporting paragraph under the headline
  lines      list of recap lines (type: end)
  cta, cta2  call to action lines (type: end)
  art        path to the illustration (jpg/png)
  accent     hex colour used for rules, bullets and kickers
  panel      hex colour of the lower text panel
  brand      small brand label, top-left
  num        small index label, top-right
  y_bias     0..1 vertical crop bias for the art (default 0.5)
  big_size, head_size   font sizes in px
"""

import argparse
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W = H = 1080
PANEL_TOP = 600
PAD = 68

FONT_CANDIDATES = {
    "serif": [
        "NotoSerifCJKkr-Regular.otf",
        "NotoSerifCJK-Regular.ttc",
        "DejaVuSerif.ttf",
        "LiberationSerif-Regular.ttf",
        "Georgia.ttf",
    ],
    "regular": [
        "NotoSansCJKkr-Regular.otf",
        "NotoSansCJK-Regular.ttc",
        "NotoSans-Regular.ttf",
        "DejaVuSans.ttf",
        "LiberationSans-Regular.ttf",
        "Arial.ttf",
    ],
    "bold": [
        "NotoSansCJKkr-Bold.otf",
        "NotoSansCJK-Bold.ttc",
        "NotoSans-Bold.ttf",
        "DejaVuSans-Bold.ttf",
        "LiberationSans-Bold.ttf",
        "Arial Bold.ttf",
    ],
}

FONT_DIRS = [
    "/usr/share/fonts",
    "/usr/local/share/fonts",
    os.path.expanduser("~/.fonts"),
    os.path.expanduser("~/Library/Fonts"),
    "C:/Windows/Fonts",
]

_cache = {}


def find_font(kind, font_dir=None):
    """Resolve a font file by searching --font-dir, system font folders, cwd."""
    dirs = ([font_dir] if font_dir else []) + FONT_DIRS + [os.getcwd(), os.path.join(os.getcwd(), "fonts")]
    for name in FONT_CANDIDATES[kind]:
        for directory in dirs:
            candidate = os.path.join(directory, name)
            if os.path.isfile(candidate):
                return candidate

    # Not every system puts fonts at the top level: walk a few levels down.
    for directory in dirs:
        if not os.path.isdir(directory):
            continue
        for root, subdirs, files in os.walk(directory):
            depth = root[len(directory):].count(os.sep)
            if depth >= 4:
                subdirs[:] = []
            for name in FONT_CANDIDATES[kind]:
                if name in files:
                    return os.path.join(root, name)
    return None


def font(size, kind="regular", font_dir=None):
    key = (size, kind, font_dir)
    if key in _cache:
        return _cache[key]
    path = find_font(kind, font_dir)
    if path:
        face = ImageFont.truetype(path, size)
    else:
        face = ImageFont.load_default(size=size)  # last resort, no CJK coverage
    _cache[key] = face
    return face


def hex_rgb(value, alpha=None):
    value = value.lstrip("#")
    rgb = tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    return rgb + (alpha,) if alpha is not None else rgb


def wrap(draw, text, face, max_w):
    """Greedy word wrap, breaking overlong words character by character."""
    lines = []
    for paragraph in str(text).split("\n"):
        current = ""
        for word in paragraph.split(" "):
            trial = f"{current} {word}".strip()
            if draw.textlength(trial, font=face) <= max_w:
                current = trial
                continue
            if current:
                lines.append(current)
            if draw.textlength(word, font=face) <= max_w:
                current = word
                continue
            part = ""
            for char in word:
                if draw.textlength(part + char, font=face) <= max_w:
                    part += char
                else:
                    lines.append(part)
                    part = char
            current = part
        if current:
            lines.append(current)
    return lines


def draw_ink(draw, x, y_top, text, face, fill, weight=0):
    """Draw text by its visual top edge (PIL anchors on the font box)."""
    bbox = draw.textbbox((0, 0), text, font=face, anchor="la")
    y = y_top - bbox[1]
    if weight:
        for dx in range(-weight, weight + 1):
            for dy in range(-weight, weight + 1):
                draw.text((x + dx, y + dy), text, font=face, fill=fill, anchor="la")
    else:
        draw.text((x, y), text, font=face, fill=fill, anchor="la")
    return bbox[3] - bbox[1]


def cover_crop(img, width, height, y_bias=0.5):
    iw, ih = img.size
    scale = max(width / iw, height / ih)
    img = img.resize((round(iw * scale) + 1, round(ih * scale) + 1), Image.LANCZOS)
    left = (img.width - width) // 2
    top = int((img.height - height) * y_bias)
    return img.crop((left, top, left + width, top + height))


def procedural_art(card, width, height):
    """Fallback illustration: soft diagonal gradient plus accent shapes."""
    accent = hex_rgb(card.get("accent", "#7CE3A8"))
    base = hex_rgb(card.get("panel", "#0E1218"))
    art = Image.new("RGB", (width, height), base)
    draw = ImageDraw.Draw(art, "RGBA")

    for y in range(height):
        t = y / max(1, height - 1)
        colour = tuple(round(base[i] + (accent[i] - base[i]) * (0.10 + 0.45 * (1 - t))) for i in range(3))
        draw.line([(0, y), (width, y)], fill=colour)

    seed = sum(ord(c) for c in str(card.get("headline", ""))) or 7
    for i in range(6):
        cx = (seed * (i + 3) * 37) % width
        cy = (seed * (i + 5) * 53) % height
        r = 60 + (seed * (i + 2)) % 190
        alpha = 26 + (i * 9) % 48
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=accent + (alpha,))
    return art


def render(card, out_path, font_dir=None):
    art_path = card.get("art")
    panel_h = int(card.get("panel_height", PANEL_TOP))

    if art_path and os.path.isfile(art_path):
        art = cover_crop(Image.open(art_path).convert("RGB"), W, panel_h, card.get("y_bias", 0.5))
    else:
        art = procedural_art(card, W, panel_h)

    accent = card.get("accent", "#7CE3A8")
    img = Image.new("RGB", (W, H), hex_rgb(card.get("panel", "#0E1218")))
    img.paste(art, (0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, panel_h, W, panel_h + 5], fill=hex_rgb(accent))

    # Header: brand on the left, index on the right, accent rule underneath.
    y = panel_h + 40
    brand_face = font(27, "bold", font_dir)
    brand = card.get("brand", "")
    brand_h = draw_ink(draw, PAD, y, brand, brand_face, (255, 255, 255, 220), 1) if brand else 0
    if card.get("num"):
        draw.text((W - PAD, y + 4), card["num"], font=font(24, "regular", font_dir),
                  fill=(255, 255, 255, 140), anchor="ra")
    if brand:
        draw.rectangle([PAD, y + brand_h + 13, PAD + 92, y + brand_h + 17], fill=hex_rgb(accent))
        y += brand_h + 46
    else:
        y += 20

    max_w = W - PAD * 2
    card_type = card.get("type", "point")
    headline = card.get("headline", "")

    if card.get("kicker"):
        draw_ink(draw, PAD, y, card["kicker"], font(27, "bold", font_dir), hex_rgb(accent, 255))
        y += 38

    if card_type == "end":
        head_face = font(card.get("head_size", 48), "bold", font_dir)
        for line in wrap(draw, headline, head_face, max_w):
            y += draw_ink(draw, PAD - 1, y, line, head_face, (255, 255, 255, 250), 1) + 10
        y += 10
        line_face = font(28, "regular", font_dir)
        for line in card.get("lines", []):
            y += 4
            draw.ellipse([PAD, y + 9, PAD + 11, y + 20], fill=hex_rgb(accent))
            for wrapped in wrap(draw, line, line_face, max_w - 40):
                y += draw_ink(draw, PAD + 32, y, wrapped, line_face, (226, 233, 240, 245)) + 8
            y += 4
        if card.get("cta"):
            y += 16
            y += draw_ink(draw, PAD, y, card["cta"], font(26, "bold", font_dir), hex_rgb(accent, 255), 1) + 8
            if card.get("cta2"):
                y += draw_ink(draw, PAD, y, card["cta2"], font(23, "regular", font_dir), (200, 210, 220, 235))
    else:
        if card.get("big"):
            big_face = font(card.get("big_size", 116), "serif", font_dir)
            draw_ink(draw, PAD - 2, y + 6, card["big"], big_face, (255, 255, 255, 255), 1)
            box = draw.textbbox((0, 0), card["big"], font=big_face)
            y += (box[3] - box[1]) + 42

        head_face = font(card.get("head_size", 46), "bold", font_dir)
        for line in wrap(draw, headline, head_face, max_w):
            y += draw_ink(draw, PAD - 1, y, line, head_face, (255, 255, 255, 248), 1) + 12
        y += 10

        if card.get("foot"):
            draw.rectangle([PAD, y + 2, PAD + 44, y + 5], fill=hex_rgb(accent))
            y += 20
            foot_face = font(25, "regular", font_dir)
            for line in wrap(draw, card["foot"], foot_face, max_w):
                y += draw_ink(draw, PAD, y, line, foot_face, (206, 214, 224, 240)) + 9

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    img.save(out_path, quality=94, subsampling=1)
    return out_path


def contact_sheet(paths, out_path, cols=3, cell=340):
    rows = (len(paths) + cols - 1) // cols
    gap = 12
    sheet = Image.new("RGB", (cols * cell + gap * (cols + 1), rows * cell + gap * (rows + 1)), (18, 18, 20))
    for i, path in enumerate(paths):
        thumb = Image.open(path).convert("RGB").resize((cell, cell), Image.LANCZOS)
        c, r = i % cols, i // cols
        sheet.paste(thumb, (gap + c * (cell + gap), gap + r * (cell + gap)))
    sheet.save(out_path, quality=92, optimize=True)
    return out_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render a JSON card deck to 1080x1080 cards.")
    parser.add_argument("deck", help="path to a deck JSON file")
    parser.add_argument("-o", "--out", required=True, help="output folder")
    parser.add_argument("--font-dir", default=None, help="folder holding NotoSansCJK/DejaVu fonts")
    parser.add_argument("--sheet", action="store_true", help="also write contact_sheet.jpg")
    args = parser.parse_args(argv)

    with open(args.deck, encoding="utf-8") as fh:
        deck = json.load(fh)
    if not isinstance(deck, list) or not deck:
        raise SystemExit("deck JSON must be a non-empty list of cards")

    os.makedirs(args.out, exist_ok=True)
    written = []
    for index, card in enumerate(deck, 1):
        name = card.get("out") or f"{index:02d}_{card.get('type', 'point')}.jpg"
        written.append(render(card, os.path.join(args.out, name), args.font_dir))
        print(f"{index:02d} {card.get('type', 'point'):7s} -> {written[-1]}")

    if args.sheet:
        print("contact sheet:", contact_sheet(written, os.path.join(args.out, "contact_sheet.jpg")))
    print(f"done: {len(written)} card(s) in {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
