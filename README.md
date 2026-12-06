# news-card-generator

Render a daily news summary as a **6-card 1080×1080 social deck** from one JSON file.

![deck](examples/preview_deck.jpg)

Each card is an illustration panel on top and a dark typographic panel below, with
four card types:

| Type | Used for | Extra fields |
| --- | --- | --- |
| `cover` | opening card: date, big number, one-line hook | `big`, `foot` |
| `point` | one takeaway per card | `big`, `foot`, `kicker` |
| `impact` | "why it matters" card, heavier headline | `head_size` |
| `end` | 3-line recap plus a call to action | `lines`, `cta`, `cta2` |

## Usage

```bash
python3 card_renderer.py examples/deck.json -o out/
python3 card_renderer.py examples/deck.json -o out/ --sheet
```

```
01 cover   -> out/01_cover.jpg
02 point   -> out/02_point.jpg
03 point   -> out/03_point.jpg
04 impact  -> out/04_impact.jpg
05 point   -> out/05_point.jpg
06 end     -> out/06_end.jpg
contact sheet: out/contact_sheet.jpg
```

`--sheet` writes a contact sheet of the whole deck for a quick visual check
before posting.

## The deck file

A deck is a JSON **list of cards**. Only `headline` is required — everything else
falls back to a default.

```json
[
  {
    "type": "cover",
    "brand": "DAILY BRIEF",
    "num": "01 / 06",
    "accent": "#7CE3A8",
    "big": "DEC 06",
    "headline": "Five things that moved the tech world today",
    "foot": "A 60-second read."
  },
  {
    "type": "point",
    "kicker": "OPEN MODELS",
    "big": "1",
    "headline": "An open-weight model matches last year's frontier at a tenth of the cost",
    "foot": "The price-per-token gap is already showing up in production bills."
  }
]
```

### Card fields

| Field | Meaning | Default |
| --- | --- | --- |
| `type` | `cover` / `point` / `impact` / `end` | `point` |
| `headline` | main sentence, word-wrapped to fit | required |
| `big` | huge display text above the headline (number, date, symbol) | none |
| `kicker` | small accent line above the headline | none |
| `foot` | supporting paragraph under the headline | none |
| `lines` | recap lines, for `end` | `[]` |
| `cta`, `cta2` | call to action, for `end` | none |
| `art` | path to the illustration (jpg/png) | procedural gradient |
| `accent` | hex colour for rules, bullets, kickers | `#7CE3A8` |
| `panel` | hex colour of the lower text panel | `#0E1218` |
| `brand`, `num` | small header labels, top-left / top-right | `""` |
| `y_bias` | 0..1 vertical crop bias of the art | `0.5` |
| `big_size`, `head_size` | font sizes in px | `116` / `46` |
| `out` | output filename | `NN_<type>.jpg` |
| `panel_height` | height of the art panel | `600` |

If `art` is missing, the renderer draws a soft gradient panel seeded from the
headline text, so a deck is postable without any image assets. Drop in your own
illustrations with `"art": "art/02.jpg"` when you have them.

## Design rules the code enforces

* **Fixed grid** — art panel 600 px, accent rule, 68 px side padding, so every
  card in a deck lines up when scrolled as a carousel.
* **Text is measured, not guessed** — headlines and supporting lines are wrapped
  with `textlength` and drawn by their visual top edge, so long copy pushes down
  instead of overflowing.
* **Legibility** — body copy sits at ~90% white on a dark panel; the accent colour
  is used only for rules, kickers and bullets.

## Install

```bash
python3 -m pip install -r requirements.txt   # Pillow
```

Fonts are looked up in this order: `--font-dir`, common system font folders
(Linux, macOS, Windows), then `./fonts`. Noto Sans / Noto Serif CJK are preferred
and fall back to DejaVu or Liberation, so both Latin and Korean/Japanese/Chinese
copy render. If no TrueType font is found at all, Pillow's bitmap default is used
(ASCII only).

## Project structure

```
news-card-generator/
├── card_renderer.py
├── requirements.txt
├── LICENSE
└── examples/
    ├── deck.json        # 6-card sample deck
    └── preview_deck.jpg # contact sheet of that deck
```

## Extending

* **New layout** — add a branch on `card["type"]` in `render()`; the header,
  wrapping and colour helpers are shared.
* **Other sizes** — `W`, `H` and `PANEL_TOP` at the top of `card_renderer.py` are
  the only geometry constants (1080×1350 4:5 or 1080×1920 9:16 both work).
* **A series in one run** — pass a deck per episode and loop:

```bash
for d in decks/*.json; do python3 card_renderer.py "$d" -o "out/$(basename "$d" .json)/"; done
```

## License

MIT — see [LICENSE](LICENSE).
