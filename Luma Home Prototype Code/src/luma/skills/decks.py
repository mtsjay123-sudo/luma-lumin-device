"""Build real, good-looking .pptx decks from a structured outline.

The model writes the content (titles, bullets, notes); this module owns the layout so every deck comes out clean and
consistent, whoever wrote it.

Dec 10, after the owner called the first library "extremely ugly" and sent what they meant (Swiss, editorial decks:
flat black, white, grey, sage and forest green; rounded cards; pill labels; huge tight numbers; a headline whose first
or last words are greyed; a roadmap on a line; KPI tiles with a small growth badge; rows of people): no gradients and
no glows any more. A theme is three flat surfaces (light, mid, dark) and two inks, and every layout knows which surface
it sits on, so a deck has the rhythm those references have (a dark cover, a grey statement, a white page of numbers).
"""
from __future__ import annotations

import datetime
import math
import re
from pathlib import Path

# light, mid, dark: the three surfaces. ink: text on light and mid. paper: text on dark (and the cards on dark).
# accent: dots, badges, the big section numeral; accent_ink: text on the accent. chrome: what sits at the top of a
# slide (dots, rule, pill or label). weight: how headlines are set. tones: a layout that sits on another surface here.
THEMES = {
    # The owner's references, one look each.
    "mono": {"light": "FFFFFF", "mid": "D9D9D9", "dark": "000000", "ink": "000000", "paper": "FFFFFF", "accent": "000000", "accent_ink": "FFFFFF",
             "chrome": "dots", "weight": "bold", "tones": {}},
    "grey": {"light": "FFFFFF", "mid": "EFEFEF", "dark": "0A0A0A", "ink": "0A0A0A", "paper": "FFFFFF", "accent": "E5432F", "accent_ink": "FFFFFF",
             "chrome": "label", "weight": "bold", "tones": {"stats": "dark", "people": "dark", "agenda": "light"}},
    "sage": {"light": "F7F7F5", "mid": "DCE3DD", "dark": "1A1A1A", "ink": "1A1A1A", "paper": "F7F7F5", "accent": "DCE3DD", "accent_ink": "1A1A1A",
             "deep": "AAB4AB", "chrome": "pill", "weight": "regular", "tones": {"title": "light", "roadmap": "light", "chart": "light"}},
    "forest": {"light": "FFFFFF", "mid": "E7EFE9", "dark": "0B3B1E", "ink": "0B3B1E", "paper": "FFFFFF", "accent": "5EE39C", "accent_ink": "0B3B1E",
               "chrome": "rule", "weight": "bold", "tones": {}},
    # The same system in other colours, so a library has range.
    "midnight": {"light": "F5F5F8", "mid": "E4E3EE", "dark": "0E0F1A", "ink": "0E0F1A", "paper": "FFFFFF", "accent": "8C7BFF", "accent_ink": "0E0F1A",
                 "chrome": "rule", "weight": "bold", "tones": {}},
    "daylight": {"light": "FBFAF7", "mid": "ECE9E2", "dark": "1C1B19", "ink": "1C1B19", "paper": "FBFAF7", "accent": "5B4BDB", "accent_ink": "FFFFFF",
                 "chrome": "dots", "weight": "bold", "tones": {}},
    "ember": {"light": "FAF6F2", "mid": "EFE4DA", "dark": "1F1410", "ink": "1F1410", "paper": "FAF6F2", "accent": "FF6A2B", "accent_ink": "1F1410",
              "chrome": "pill", "weight": "bold", "tones": {}},
    "paper": {"light": "FFFFFF", "mid": "F0F0F0", "dark": "111111", "ink": "111111", "paper": "FFFFFF", "accent": "2B59FF", "accent_ink": "FFFFFF",
              "chrome": "label", "weight": "bold", "tones": {"title": "light", "closing": "light"}},
    "ocean": {"light": "F4F8FB", "mid": "DEE9F1", "dark": "0B2538", "ink": "0B2538", "paper": "FFFFFF", "accent": "48B0E8", "accent_ink": "0B2538",
              "chrome": "rule", "weight": "bold", "tones": {}},
    "navy": {"light": "F5F7FB", "mid": "E2E8F2", "dark": "0B1B33", "ink": "0B1B33", "paper": "FFFFFF", "accent": "FFC857", "accent_ink": "0B1B33",
             "chrome": "rule", "weight": "bold", "tones": {}},
    "rose": {"light": "FFF8F6", "mid": "F5E2DD", "dark": "3A1D1A", "ink": "3A1D1A", "paper": "FFF8F6", "accent": "E0607A", "accent_ink": "FFFFFF",
             "deep": "E8C3BA", "chrome": "pill", "weight": "regular", "tones": {"title": "light"}},
    "sand": {"light": "FAF6EE", "mid": "ECE2CF", "dark": "2B2620", "ink": "2B2620", "paper": "FAF6EE", "accent": "C9903E", "accent_ink": "2B2620",
             "deep": "D9C7A6", "chrome": "pill", "weight": "regular", "tones": {}},
    "slate": {"light": "F3F4F6", "mid": "E1E5EA", "dark": "1B1F24", "ink": "1B1F24", "paper": "FFFFFF", "accent": "7DD3C0", "accent_ink": "1B1F24",
              "chrome": "dots", "weight": "bold", "tones": {}},
    "plum": {"light": "FAF6FC", "mid": "ECE0F2", "dark": "22132B", "ink": "22132B", "paper": "FFFFFF", "accent": "C792EA", "accent_ink": "22132B",
             "chrome": "pill", "weight": "bold", "tones": {}},
    "mint": {"light": "F4FBF7", "mid": "DBF0E4", "dark": "0F2A1F", "ink": "0F2A1F", "paper": "FFFFFF", "accent": "2FBF71", "accent_ink": "FFFFFF",
             "chrome": "rule", "weight": "bold", "tones": {}},
}
LAYOUTS = ("title", "section", "bullets", "big_number", "two_column", "quote", "closing", "chart", "diagram", "table", "image",
           "statement", "agenda", "roadmap", "cards", "stats", "kpis", "people", "bento")
CHARTS = ("bar", "column", "line", "pie")
TONES = ("light", "mid", "dark")
# Which surface a layout sits on unless the theme or the slide says otherwise.
TONE = {"title": "dark", "section": "dark", "statement": "mid", "agenda": "light", "roadmap": "dark", "cards": "light", "stats": "light",
        "kpis": "dark", "people": "light", "chart": "dark", "big_number": "light", "bullets": "light", "two_column": "light", "quote": "mid",
        "closing": "dark", "diagram": "light", "table": "light", "image": "light", "bento": "light"}
HEAD_FONT = "Helvetica Neue"      # Inter, Helvetica Neue and Arial all read as the same Swiss grotesk
BODY_FONT = "Helvetica Neue"
# How many items each layout of items takes.
ITEMS = {"statement": (0, 4), "agenda": (2, 8), "roadmap": (2, 5), "cards": (2, 4), "stats": (1, 4), "kpis": (2, 6), "people": (1, 3), "bento": (2, 6)}


def _clean(value, label, limit, required=True):
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()):
        raise ValueError(f"{label} needs text.")
    value = " ".join(value.split())
    if len(value) > limit:
        raise ValueError(f"{label} is too long for a slide (keep it under {limit} characters).")
    return value


def _bullets(value, label, required=False):
    if value is None:
        if required: raise ValueError(f"{label} needs at least one bullet.")
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(f"{label} must be a list of short lines.")
    items = [_clean(v, label, 180) for v in value if v.strip()]
    if required and not items:
        raise ValueError(f"{label} needs at least one bullet.")
    if len(items) > 6:
        raise ValueError(f"{label} has more than six bullets; split it into two slides.")
    return items


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or abs(value) > 1e15:
        raise ValueError(f"{label} must be a number.")
    return float(value)


def _chart(slide, where):
    kind = slide.get("chart_type") or "column"
    if kind not in CHARTS:
        raise ValueError(f"{where}: chart_type is one of {', '.join(CHARTS)}.")
    categories = [_clean(c, f"{where} category", 40) for c in (slide.get("categories") or [])]
    if not 1 <= len(categories) <= 12:
        raise ValueError(f"{where}: a chart needs 1 to 12 categories.")
    series = []
    for raw in (slide.get("series") or [])[:4]:
        if not isinstance(raw, dict):
            continue
        values = [_number(v, f"{where} value") for v in (raw.get("values") or [])]
        if len(values) != len(categories):
            raise ValueError(f"{where}: each series needs one value per category ({len(categories)}).")
        series.append({"name": _clean(raw.get("name") or "Series", f"{where} series name", 40), "values": values})
    if not series:
        raise ValueError(f"{where}: a chart needs at least one series of numbers.")
    if kind == "pie":
        series = series[:1]
        if any(v < 0 for v in series[0]["values"]) or not sum(series[0]["values"]):
            raise ValueError(f"{where}: a pie chart needs positive numbers.")
    return {"chart_type": kind, "categories": categories, "series": series}


def _table(slide, where):
    rows = [[_clean(str(c), f"{where} cell", 60, required=False) for c in row][:6] for row in (slide.get("rows") or []) if isinstance(row, list)]
    rows = [r for r in rows if any(r)][:9]
    if len(rows) < 2:
        raise ValueError(f"{where}: a table needs a header row and at least one row of data.")
    width = max(len(r) for r in rows)
    return [r + [""] * (width - len(r)) for r in rows]


def _percent(value):
    """The share a people row shows, 0 to 100, from what's written ("70%", "1 in 4", "0.3")."""
    text = str(value or "")
    one_in = re.search(r"(\d+(?:\.\d+)?)\s*(?:in|out of|of)\s*(\d+(?:\.\d+)?)", text)
    if one_in and float(one_in.group(2)):
        return max(0.0, min(100.0, 100 * float(one_in.group(1)) / float(one_in.group(2))))
    number = re.search(r"-?\d+(?:\.\d+)?", text.replace(",", ""))
    if not number:
        return None
    n = float(number.group())
    return max(0.0, min(100.0, n * 100 if "%" not in text and 0 < n <= 1 else n))


def _items(slide, layout, where):
    """The parts of a slide made of items (a roadmap's stages, a row of KPI tiles): each a small dict, any of label,
    title, text, value, change, bullets; a bare string is a title."""
    raw = slide.get("items")
    if raw is None:
        raw = slide.get("bullets") or slide.get("steps") or []     # a brain that gave bullets still gets its slide
    if not isinstance(raw, list):
        raise ValueError(f"{where}: items must be a list.")
    lo, hi = ITEMS[layout]
    out = []
    for item in raw[:hi]:
        if isinstance(item, str):
            item = {"title": item}
        if not isinstance(item, dict):
            continue
        row = {"label": _clean(item.get("label"), f"{where} label", 40, required=False),
               "title": _clean(item.get("title"), f"{where} item title", 60, required=False),
               "text": _clean(item.get("text"), f"{where} item text", 240, required=False),
               "value": _clean(str(item["value"]) if isinstance(item.get("value"), (int, float)) else item.get("value"), f"{where} value", 14, required=False),
               "change": _clean(item.get("change"), f"{where} change", 12, required=False),
               "bullets": [_clean(b, f"{where} item bullet", 120) for b in (item.get("bullets") or []) if isinstance(b, str) and b.strip()][:4],
               "image": str(item.get("image") or "") if item.get("image") and Path(str(item.get("image"))).is_file() else "",
               "credit": _clean(item.get("credit"), f"{where} credit", 160, required=False)}
        if layout in {"stats", "kpis", "people"} and not row["value"]:
            continue
        if layout == "people" and _percent(row["value"]) is None:
            continue
        if layout == "bento" and not (row["image"] or row["value"] or row["title"]):
            continue
        if layout in {"agenda", "roadmap", "cards", "statement"} and not row["title"]:
            continue
        out.append(row)
    if len(out) < lo:
        raise ValueError(f"{where}: a {layout} slide needs at least {lo} item{'s' if lo != 1 else ''}.")
    return out


def validate_outline(spec):
    """Check the whole outline before any file is written."""
    if not isinstance(spec, dict):
        raise ValueError("A deck needs a title and slides.")
    title = _clean(spec.get("title"), "Deck title", 90)
    subtitle = _clean(spec.get("subtitle"), "Deck subtitle", 160, required=False)
    theme = spec.get("theme") or "mono"
    if theme not in THEMES:
        raise ValueError("Choose a theme: " + ", ".join(THEMES) + ".")
    slides = spec.get("slides")
    if not isinstance(slides, list) or not 1 <= len(slides) <= 30:
        raise ValueError("A deck needs between 1 and 30 slides.")
    clean = []
    for index, slide in enumerate(slides, 1):
        where = f"Slide {index}"
        if not isinstance(slide, dict):
            raise ValueError(f"{where} must be an object.")
        layout = slide.get("layout") or "bullets"
        if layout not in LAYOUTS:
            raise ValueError(f"{where} has an unknown layout; use one of {', '.join(LAYOUTS)}.")
        row = {"layout": layout,
               "title": _clean(slide.get("title"), f"{where} title", 140 if layout == "statement" else 110, required=layout not in {"quote", "kpis", "people", "bento"}),
               "subtitle": _clean(slide.get("subtitle"), f"{where} subtitle", 240, required=False),
               "notes": _clean(slide.get("notes"), f"{where} notes", 2500, required=False),
               "kicker": _clean(slide.get("kicker"), f"{where} kicker", 40, required=False),
               "tone": slide.get("tone") if slide.get("tone") in TONES else ""}
        soft = _clean(slide.get("soft"), f"{where} soft words", 110, required=False)
        row["soft"] = soft if soft and soft.lower() in row["title"].lower() else ""   # the greyed words are words of the title
        if layout == "bullets":
            row["bullets"] = _bullets(slide.get("bullets"), f"{where} bullets", required=True)
        elif layout == "big_number":
            row["number"] = _clean(slide.get("number"), f"{where} number", 16)
            row["caption"] = _clean(slide.get("caption"), f"{where} caption", 200, required=False)
            row["bullets"] = _bullets(slide.get("bullets"), f"{where} bullets")[:3]
        elif layout == "two_column":
            row["left_title"] = _clean(slide.get("left_title"), f"{where} left heading", 60)
            row["right_title"] = _clean(slide.get("right_title"), f"{where} right heading", 60)
            row["left_bullets"] = _bullets(slide.get("left_bullets"), f"{where} left bullets", required=True)
            row["right_bullets"] = _bullets(slide.get("right_bullets"), f"{where} right bullets", required=True)
        elif layout == "quote":
            row["quote"] = _clean(slide.get("quote"), f"{where} quote", 280)
            row["attribution"] = _clean(slide.get("attribution"), f"{where} attribution", 100, required=False)
        elif layout in {"closing", "section", "title"}:
            row["bullets"] = _bullets(slide.get("bullets"), f"{where} bullets")[:4]
        elif layout == "chart":
            row.update(_chart(slide, where))
            row["caption"] = _clean(slide.get("caption"), f"{where} caption", 200, required=False)
            callout = slide.get("callout") if isinstance(slide.get("callout"), dict) else {}
            row["callout"] = {"value": _clean(str(callout.get("value") or ""), f"{where} callout value", 14, required=False),
                              "label": _clean(callout.get("label"), f"{where} callout label", 50, required=False),
                              "text": _clean(callout.get("text"), f"{where} callout text", 240, required=False)} if callout.get("value") else {}
        elif layout == "diagram":
            steps = [_clean(st, f"{where} step", 70) for st in (slide.get("steps") or []) if isinstance(st, str) and st.strip()]
            if not 2 <= len(steps) <= 6:
                raise ValueError(f"{where}: a diagram needs 2 to 6 steps.")
            row["steps"] = steps
        elif layout == "table":
            row["rows"] = _table(slide, where)
        elif layout == "image":
            # A picture beside the words. `image` is a file already on this computer (the studio puts it there, with
            # who to credit); a slide whose picture isn't there is laid out as plain bullets, so a deck always builds.
            row["bullets"] = _bullets(slide.get("bullets"), f"{where} bullets", required=True)[:5]
            image = slide.get("image")
            row["image"] = str(image) if image and Path(str(image)).is_file() else ""
            row["credit"] = _clean(slide.get("credit"), f"{where} credit", 160, required=False)
            if not row["image"]:
                row["layout"] = "bullets"
        elif layout in ITEMS:
            if layout == "bento":
                # A tile whose picture never came is left out; with fewer than two tiles left it's a page of numbers.
                kept = [i for i in (slide.get("items") or []) if not (isinstance(i, dict) and i.get("image_query") and not (i.get("image") and Path(str(i["image"])).is_file())
                                                                     and not i.get("value") and not i.get("title"))]
                slide = {**slide, "items": kept}
            row["items"] = _items(slide, layout, where)
            if layout == "bento" and len(row["items"]) < 2:
                raise ValueError(f"{where}: a bento slide needs at least two tiles.")
        clean.append(row)
    return {"title": title, "subtitle": subtitle, "theme": theme, "slides": clean}


def _mix(a, b, amount):
    """Blend two hex colors (0 = all a, 1 = all b)."""
    pa, pb = [int(a[i:i + 2], 16) for i in (0, 2, 4)], [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "".join(f"{round(x + (y - x) * amount):02X}" for x, y in zip(pa, pb))


def _light(color):
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b > 150


def safe_filename(title):
    stem = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")[:60] or "deck"
    return stem + ".pptx"


def _lines(text, width_in, size, factor):
    """About how many lines `text` takes at `size` points in a box `width_in` inches wide."""
    per = max(4.0, width_in * 72 / (size * factor))
    lines, used = 1, 0
    for word in str(text).split():
        n = len(word)
        if not used:
            used = n
        elif used + 1 + n <= per:
            used += 1 + n
        else:
            lines, used = lines + 1, n
    return lines


def _fit(text, width_in, top, bottom, lines, factor=0.55):
    """The biggest size from `top` down to `bottom` at which the text keeps to `lines` lines."""
    size = top
    while size > bottom and _lines(text, width_in, size, factor) > lines:
        size -= 2
    return size


def _surface(theme, tone):
    """The colours of one surface: its fill, its text, the greyed words, small print, hairlines and the cards on it."""
    t = THEMES[theme]
    bg = t[tone]
    fg = t["paper"] if tone == "dark" else t["ink"]
    card = t["paper"] if tone == "dark" else (t["light"] if tone == "mid" else t["mid"])
    if tone == "mid" and t["light"] == t["mid"]:
        card = "FFFFFF"
    return {"bg": bg, "fg": fg, "soft": _mix(fg, bg, 0.55 if tone == "dark" else 0.72), "muted": _mix(fg, bg, 0.42),
            "line": _mix(fg, bg, 0.72 if tone == "dark" else 0.8), "card": card, "card_fg": t["ink"] if _light(card) else t["paper"],
            "tone": tone}


def build_deck(spec, path):
    """Render a validated outline to `path`. Returns slide count."""
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.oxml.ns import qn
    from pptx.util import Emu, Pt

    spec = validate_outline(spec)
    T = THEMES[spec["theme"]]
    deck = Presentation()
    deck.slide_width, deck.slide_height = Emu(12192000), Emu(6858000)  # 16:9
    blank = deck.slide_layouts[6]
    inch = 914400
    W, H = 13.333, 7.5       # in inches, everywhere below
    M = 0.62
    year = datetime.date.today().year
    bold_heads = T["weight"] == "bold"
    head_factor = 0.56 if bold_heads else 0.52
    E = lambda v: int(v * inch)
    rgb = RGBColor.from_string
    ALIGN = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}
    ANCHOR = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}

    def write(slide, x, y, w, h, runs, size, color, bold=False, align="l", anchor="t", spacing=None, upper=False, track=None, font=BODY_FONT):
        """One text box. `runs` is a string or [(text, colour)] for a headline in two tones."""
        frame = slide.shapes.add_textbox(E(x), E(y), E(w), E(h)).text_frame
        frame.word_wrap = True
        frame.vertical_anchor = ANCHOR[anchor]
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        para = frame.paragraphs[0]
        para.alignment = ALIGN[align]
        para.line_spacing = spacing or (0.92 if size >= 34 else 1.12)
        if isinstance(runs, str):
            runs = [(runs, color)]
        spc = track if track is not None else (round(size * 100 * 0.08 / 10) if upper else -round(size * (3.2 if size >= 40 else 1.8 if size >= 20 else 0)))
        for text, tint in runs:
            if not text:
                continue
            run = para.add_run()
            run.text = text.upper() if upper else text
            run.font.size, run.font.bold, run.font.name = Pt(size), bold, font
            run.font.color.rgb = rgb(tint)
            if spc:
                run.font._rPr.set("spc", str(spc))
        return frame

    def head(slide, x, y, w, h, title, soft, size, s, align="l", anchor="t", color=None):
        """A headline: in the theme's weight, tight, with the greyed words (`soft`) in the surface's soft tone."""
        color = color or s["fg"]
        runs = [(title, color)]
        if soft:
            at = title.lower().find(soft.lower())
            runs = [(title[:at], color), (title[at:at + len(soft)], s["soft"]), (title[at + len(soft):], color)]
        return write(slide, x, y, w, h, runs, size, color, bold=bold_heads, align=align, anchor=anchor, font=HEAD_FONT)

    def plain(sp):
        # No theme style on anything drawn here: the default one gives every shape and line a drop shadow.
        style = sp._element.find(qn("p:style"))
        if style is not None:
            sp._element.remove(style)
        return sp

    def shape(slide, kind, x, y, w, h, fill=None, line=None, radius=None, weight=0.75):
        sp = plain(slide.shapes.add_shape(kind, E(x), E(y), E(w), E(h)))
        if fill:
            sp.fill.solid()
            sp.fill.fore_color.rgb = rgb(fill)
        else:
            sp.fill.background()
        if line:
            sp.line.color.rgb = rgb(line)
            sp.line.width = Pt(weight)
        else:
            sp.line.fill.background()
        if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
            sp.adjustments[0] = min(0.5, radius / max(0.01, min(w, h)))
        if sp.has_text_frame:
            sp.text_frame.text = ""
        return sp

    def card(slide, x, y, w, h, fill, radius=0.16, line=None):
        return shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=fill, line=line, radius=radius)

    def dot(slide, cx, cy, d, fill=None, line=None):
        return shape(slide, MSO_SHAPE.OVAL, cx - d / 2, cy - d / 2, d, d, fill=fill, line=line)

    def hairline(slide, x1, y1, x2, y2, color, weight=0.75):
        ln = plain(slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, E(x1), E(y1), E(x2), E(y2)))
        ln.line.color.rgb = rgb(color)
        ln.line.width = Pt(weight)
        return ln

    def pill(slide, x, y, text, s, size=9, fill=None, outline=True, color=None, upper=False, h=None, w=None):
        """A small rounded label; returns its width."""
        h = h or size / 72 * 2.1
        w = w or len(text) * size / 72 * (0.62 if upper else 0.54) + size / 72 * 1.9
        shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=fill, line=s["fg"] if outline and not fill else None, radius=h / 2)
        write(slide, x, y, w, h, text, size, color or s["fg"], align="c", anchor="m", upper=upper)
        return w

    def arrow_dot(slide, x, y, d, s):
        dot(slide, x + d / 2, y + d / 2, d, line=s["fg"])
        write(slide, x, y, d, d, "→", d * 72 * 0.42, s["fg"], align="c", anchor="m", track=0)

    def chrome(slide, s, kicker, number, cover=False):
        """What sits at the top of every slide, in the theme's own way."""
        style, top = T["chrome"], 0.42
        right = f"{spec['title']}  ·  {year}"
        if style == "dots":
            for i in range(3):
                dot(slide, M + 0.1 + i * 0.26, top + 0.12, 0.2, fill=s["fg"])
            if kicker:
                pill(slide, M + 0.84, top, kicker, s, size=9, h=0.25)
            write(slide, W - M - 5, top + 0.04, 5, 0.2, right, 7, s["fg"], align="r", upper=True)
        elif style == "rule":
            write(slide, M, top, 7, 0.2, kicker or spec["title"], 7.5, s["fg"], upper=True)
            write(slide, W - M - 2, top, 2, 0.2, f"{number:02d}", 7.5, s["fg"], align="r")
            hairline(slide, M, top + 0.3, W - M, top + 0.3, s["line"])
        elif style == "pill":
            arrow_dot(slide, M, top - 0.02, 0.32, s)
            if kicker:
                pill(slide, M + 0.44, top, kicker, s, size=7.5, upper=True, h=0.28)
            write(slide, W - M - 5, top + 0.06, 5, 0.2, right, 6.5, s["fg"], align="r", upper=True)
        else:   # label
            write(slide, M, top, 6, 0.24, kicker or "", 10, s["fg"])
            write(slide, W - M - 2, top, 2, 0.24, f"{number:02d}", 9, s["muted"], align="r")

    def pop(s):
        """The accent, or the surface's own ink where the accent wouldn't show on it."""
        a = T["accent"]
        return a if _light(a) != _light(s["bg"]) or abs(int(a[:2], 16) - int(s["bg"][:2], 16)) > 90 else s["fg"]

    def bullet_rows(slide, x, y, w, bottom, items, s, size=17, numbered=True):
        """Lines of text, each on its own row under a hairline, numbered small: how the references set a list."""
        room = bottom - y
        heights = [max(0.62, _lines(t, w - 0.7, size, 0.5) * size / 72 * 1.25 + 0.34) for t in items]
        scale = min(1.0, room / max(0.01, sum(heights)))
        if scale < 1.0:
            size = max(12, int(size * max(0.7, scale)))
            heights = [max(0.5, _lines(t, w - 0.7, size, 0.5) * size / 72 * 1.25 + 0.28) for t in items]
        for i, (text, h) in enumerate(zip(items, heights)):
            hairline(slide, x, y, x + w, y, s["line"])
            if numbered:
                write(slide, x, y + 0.17, 0.6, 0.3, f"{i + 1:02d}", 9, s["muted"])
            write(slide, x + (0.7 if numbered else 0), y + 0.14, w - (0.7 if numbered else 0), h - 0.14, text, size, s["fg"])
            y += h
        return y

    def person(slide, x, y, h, fill):
        """A little figure for a row of people: a round head and rounded shoulders."""
        head_d = h * 0.34
        dot(slide, x + h * 0.2, y + head_d / 2, head_d, fill=fill)
        shape(slide, MSO_SHAPE.ROUND_2_SAME_RECTANGLE, x, y + head_d + h * 0.05, h * 0.4, h - head_d - h * 0.05, fill=fill)

    def chart_box(slide, sl, x, y, w, h, s):
        """A real PowerPoint chart (editable), drawn the way the references draw one: no box, no value axis, the
        numbers on the points."""
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
        data = CategoryChartData()
        data.categories = sl["categories"]
        for series in sl["series"]:
            data.add_series(series["name"], series["values"])
        kind = {"bar": XL_CHART_TYPE.BAR_CLUSTERED, "column": XL_CHART_TYPE.COLUMN_CLUSTERED, "line": XL_CHART_TYPE.LINE_MARKERS, "pie": XL_CHART_TYPE.DOUGHNUT}[sl["chart_type"]]
        chart = slide.shapes.add_chart(kind, E(x), E(y), E(w), E(h), data).chart
        chart.has_title = False
        chart.font.size, chart.font.name = Pt(11), BODY_FONT
        chart.font.color.rgb = rgb(s["fg"])
        main = s["fg"] if s["tone"] == "dark" else T["ink"]
        palette = [main, T["accent"], s["soft"], s["muted"]]
        plot = chart.plots[0]
        if sl["chart_type"] == "pie":
            for i, point in enumerate(plot.series[0].points):
                point.format.fill.solid()
                point.format.fill.fore_color.rgb = rgb(palette[i] if i < 2 else _mix(s["soft"], s["bg"], min(0.8, 0.25 * (i - 1))))
                point.format.line.fill.background()
            plot.has_data_labels = True
            plot.data_labels.show_percentage, plot.data_labels.show_value = True, False
            plot.data_labels.number_format, plot.data_labels.number_format_is_linked = "0%", False
            plot.data_labels.font.size, plot.data_labels.font.bold = Pt(12), True
            plot.data_labels.font.color.rgb = rgb(s["bg"] if s["tone"] == "dark" else s["fg"])
        else:
            for i, series in enumerate(chart.series):
                tint = palette[i % len(palette)]
                if sl["chart_type"] == "line":
                    series.format.line.color.rgb = rgb(tint)
                    series.format.line.width = Pt(2.75)
                    series.smooth = True
                    series.marker.style, series.marker.size = XL_MARKER_STYLE.CIRCLE, 8
                    series.marker.format.fill.solid()
                    series.marker.format.fill.fore_color.rgb = rgb(tint)
                    series.marker.format.line.color.rgb = rgb(s["bg"])
                else:
                    series.format.fill.solid()
                    series.format.fill.fore_color.rgb = rgb(tint)
                    series.format.line.fill.background()
            if sl["chart_type"] in {"column", "bar"}:
                plot.gap_width, plot.overlap = 60, -10
            plot.has_data_labels = True
            labels = plot.data_labels
            labels.font.size = Pt(11)
            labels.font.color.rgb = rgb(s["fg"])
            labels.position = XL_LABEL_POSITION.ABOVE if sl["chart_type"] == "line" else XL_LABEL_POSITION.OUTSIDE_END
            chart.value_axis.visible = False
            chart.value_axis.has_major_gridlines = False
            cat = chart.category_axis
            cat.format.line.fill.background()
            cat.tick_labels.font.color.rgb = rgb(s["muted"])
            cat.tick_labels.font.size = Pt(11)
            if sl["chart_type"] == "line":
                cat.has_major_gridlines = True
                cat.major_gridlines.format.line.color.rgb = rgb(s["line"])
                cat.major_gridlines.format.line.width = Pt(0.75)
        chart.has_legend = len(sl["series"]) > 1 or sl["chart_type"] == "pie"
        if chart.has_legend:
            chart.legend.position = XL_LEGEND_POSITION.BOTTOM
            chart.legend.include_in_layout = False
            chart.legend.font.color.rgb = rgb(s["fg"])
            chart.legend.font.size = Pt(11)
        return chart

    def roadmap(slide, items, s, top, labels):
        """Stages on a line: a dot on the line over each, a pill with its label, a card with its title and words."""
        n = len(items)
        gap = 0.14
        col = (W - 2 * M - gap * (n - 1)) / n
        line_y = top
        hairline(slide, 0, line_y, W, line_y, s["fg"], 1.0)
        pill_y, card_y = line_y + 0.26, line_y + (0.66 if labels else 0.3)
        card_fill = s["card"]
        for i, item in enumerate(items):
            x = M + i * (col + gap)
            dot(slide, x + col / 2, line_y, 0.2, fill=s["fg"])
            if labels:
                shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, pill_y, col, 0.28, fill=_mix(s["fg"], s["bg"], 0.18) if s["tone"] == "dark" else _mix(s["card"], s["fg"], 0.08), radius=0.14)
                write(slide, x, pill_y, col, 0.28, item["label"] or f"Step {i + 1}", 12, s["card_fg"] if s["tone"] == "dark" else s["fg"], align="c", anchor="m")
            h = H - 0.7 - card_y if any(i["text"] or i["bullets"] for i in items) else min(2.2, H - 0.7 - card_y)
            card(slide, x, card_y, col, h, card_fill, radius=0.16)
            pad = 0.2
            size = _fit(item["title"], col - 2 * pad, 26 if n <= 4 else 22, 15, 2, head_factor)
            write(slide, x + pad, card_y + pad, col - 2 * pad, 1.0, item["title"], size, s["card_fg"], bold=bold_heads, font=HEAD_FONT)
            body = item["text"] or "; ".join(item["bullets"])
            if body:
                write(slide, x + pad, card_y + h - pad - 1.1, col - 2 * pad, 1.1, body, 11.5 if n <= 4 else 10.5, s["card_fg"], anchor="b", spacing=1.08)

    def picture(slide, file, x, y, w, h):
        """A picture filling its box, cropped evenly, never stretched."""
        pic = slide.shapes.add_picture(str(file), E(x), E(y))
        iw, ih = pic.image.size
        box, img = w / h, iw / ih
        if img > box:
            trim = (1 - box / img) / 2
            pic.crop_left = pic.crop_right = trim
        else:
            trim = (1 - img / box) / 2
            pic.crop_top = pic.crop_bottom = trim
        pic.left, pic.top, pic.width, pic.height = E(x), E(y), E(w), E(h)
        return pic

    sections = 0
    kicker_now = ""
    for number, sl in enumerate(spec["slides"], 1):
        slide = deck.slides.add_slide(blank)
        layout = sl["layout"]
        tone = sl["tone"] or T["tones"].get(layout) or TONE[layout]
        s = _surface(spec["theme"], tone)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(s["bg"])
        if layout == "section":
            sections += 1
            kicker_now = sl["title"]
        kicker = sl["kicker"] or (f"Section {sections}" if layout == "section" else kicker_now or spec["title"])
        if layout in {"kpis", "people", "bento"} and sl["title"] and not sl["kicker"] and len(sl["title"]) <= 32:
            kicker = sl["title"]      # these slides are all numbers: the title is the label at the top
        chrome(slide, s, kicker if layout != "title" else (sl["kicker"] or "Welcome"), number)
        bottom = H - 0.62

        if layout == "title":
            sub = sl["subtitle"] or spec["subtitle"]
            if T["chrome"] == "pill":
                # Centred, the subtitle carried on in the soft tone (the sage reference's welcome slide).
                runs = [(sl["title"] + (". " if sub and not sl["title"].endswith((".", "!", "?")) else " "), s["fg"]), (sub, s["soft"])] if sub else [(sl["title"], s["fg"])]
                text = sl["title"] + " " + sub
                size = _fit(text, 8.8, 56, 28, 5, 0.5)
                write(slide, (W - 9.0) / 2, 1.2, 9.0, 4.7, runs, size, s["fg"], bold=bold_heads, align="c", anchor="m", font=HEAD_FONT)
                tag = (sl["bullets"] or ["Get to know us"])[0][:30]
                pw = len(tag) * 7.5 / 72 * 0.62 + 0.3
                pill(slide, W - M - 0.5 - pw - 0.1, bottom - 0.3, tag, s, size=7.5, upper=True, h=0.3)
                arrow_dot(slide, W - M - 0.42, bottom - 0.36, 0.42, s)
            else:
                size = _fit(sl["title"], W - 2 * M, 104, 48, 2, head_factor)
                lines = _lines(sl["title"], W - 2 * M, size, head_factor)
                h = lines * size / 72 * 0.98 + 0.1
                head(slide, M, 4.55 - h, W - 2 * M, h, sl["title"], sl["soft"], size, s, anchor="b")
                hairline(slide, 0, 4.85, W, 4.85, s["fg"], 1.0)
                if sub:
                    write(slide, M, 5.15, 6.4, 1.2, sub, 16, s["fg"], spacing=1.15)
                if sl["bullets"]:
                    write(slide, W - M - 5.2, 5.15, 5.2, 1.4, "\n".join(sl["bullets"]), 11, s["muted"], align="r", spacing=1.3)

        elif layout == "section":
            numeral = f"{sections:02d}"
            ncolor = pop(s)
            write(slide, W - M - 7, 0.55, 7, 3.6, numeral, 230, ncolor, align="r", anchor="t", track=-900, font=HEAD_FONT)
            size = _fit(sl["title"], 7.4, 78, 40, 2, head_factor)
            head(slide, M, 2.5, 7.4, bottom - 2.5, sl["title"], sl["soft"], size, s, anchor="b")
            text = sl["subtitle"] or "  ·  ".join(sl["bullets"])
            if text:
                write(slide, W - M - 3.6, bottom - 1.2, 3.6, 1.2, text, 11, s["fg"], align="r", anchor="b", spacing=1.2)

        elif layout == "statement":
            items = sl["items"]
            width = 9.4 if items else 10.6
            size = _fit(sl["title"], width, 54, 30, 3 if items else 4, head_factor)
            top = 1.55 if items else 1.3
            head(slide, M, top, width, (4.4 if items else 5.4) - top, sl["title"], sl["soft"], size, s, anchor="b" if not items else "t")
            if sl["subtitle"] and not items:
                write(slide, M, 5.95, 7, 0.9, sl["subtitle"], 13, s["muted"])
            if items:
                n, gap = len(items), 0.16
                cw = (W - 2 * M - gap * (n - 1)) / n
                y = 4.55
                for i, item in enumerate(items):
                    x = M + i * (cw + gap)
                    card(slide, x, y, cw, 1.45, s["card"], radius=0.12)
                    dot(slide, x + cw - 0.28, y + 0.27, 0.2, fill=s["card_fg"])
                    write(slide, x + 0.22, y + 0.2, cw - 0.8, 1.05, item["title"], _fit(item["title"], cw - 0.5, 30, 16, 1, 0.5), s["card_fg"], anchor="b", font=HEAD_FONT)
                if sl["subtitle"]:
                    write(slide, M, 6.2, W - 2 * M, 0.5, sl["subtitle"], 11, s["muted"])

        elif layout == "agenda":
            items = sl["items"]
            write(slide, M, 1.35, 2.6, 0.4, sl["title"], 13, s["fg"])
            if sl["subtitle"]:
                write(slide, 3.6, 1.32, 6.4, 1.2, sl["subtitle"], 11, s["muted"], spacing=1.25)
            n = len(items)
            cols = n if n <= 4 else math.ceil(n / 2)
            rows = math.ceil(n / cols)
            x0, y0 = 3.6, 3.05 if sl["subtitle"] else 2.4
            cw = (W - M - x0) / cols
            rh = min(1.9, (bottom - y0) / rows)
            hairline(slide, x0 + cw - 0.25, y0 + 0.1, x0 + cw - 0.25, y0 + rh * rows - 0.2, s["line"])
            for i, item in enumerate(items):
                r, c = divmod(i, cols) if n > 4 else (0, i)
                if n > 4:
                    c, r = divmod(i, rows)     # down each column first, as a contents page reads
                x, y = x0 + c * cw, y0 + r * rh
                write(slide, x, y, cw - 0.3, 0.95, f"{i + 1:02d}", 60, s["fg"], bold=bold_heads, font=HEAD_FONT)
                write(slide, x + 0.03, y + 0.98, cw - 0.4, 0.5, item["title"], 10.5, s["muted"])

        elif layout == "roadmap":
            size = _fit(sl["title"], W - 2 * M, 76, 36, 1, head_factor)
            head(slide, M, 1.0, W - 2 * M, 1.3, sl["title"], sl["soft"], size, s, anchor="m")
            roadmap(slide, sl["items"], s, 2.5, any(i["label"] for i in sl["items"]))

        elif layout == "diagram":
            size = _fit(sl["title"], W - 2 * M, 48, 28, 1, head_factor)
            head(slide, M, 1.05, W - 2 * M, 1.0, sl["title"], sl["soft"], size, s, anchor="m")
            roadmap(slide, [{"label": f"Step {i + 1}", "title": step, "text": "", "bullets": []} for i, step in enumerate(sl["steps"])], s, 2.6, True)

        elif layout == "cards":
            items = sl["items"]
            size = _fit(sl["title"], W - 2 * M, 44, 26, 1, head_factor)
            head(slide, M, 1.0, W - 2 * M, 0.9, sl["title"], sl["soft"], size, s, anchor="m")
            n, gap = len(items), 0.18
            cw = (W - 2 * M - gap * (n - 1)) / n
            fills = [s["card"], T["dark"] if tone != "dark" else T["paper"], T.get("deep") or s["card"], T["dark"] if tone != "dark" else T["paper"]]
            for i, item in enumerate(items):
                x = M + i * (cw + gap)
                step = 0.3 if n == 3 else 0.18
                y = 2.2 + (i % 2) * step if n != 3 else 2.2 + [0, 0.32, 0.64][i]
                hsize = _fit(item["title"], cw - 0.1, 26, 16, 2, 0.5)
                hh = _lines(item["title"], cw - 0.1, hsize, 0.5) * hsize / 72 * 1.05
                write(slide, x, y, cw, hh + 0.05, item["title"], hsize, s["fg"], anchor="b", font=HEAD_FONT)
                cy = y + hh + 0.18
                fill = fills[i % len(fills)]
                fg = T["ink"] if _light(fill) else T["paper"]
                body = item["bullets"] or ([item["text"]] if item["text"] else [])
                bsize = 15 if n <= 3 else 13
                need = sum(_lines(("•  " if item["bullets"] else "") + b, cw - 0.55, bsize, 0.5) * bsize / 72 * 1.2 + 0.09 for b in body) + 0.75
                ch = min(bottom - cy, max(2.3, need))
                card(slide, x, cy, cw, ch, fill, radius=0.16)
                frame = write(slide, x + 0.25, cy + 0.3, cw - 0.5, ch - 0.5, "", bsize, fg)
                frame.paragraphs[0].text = ""
                for j, line in enumerate(body):
                    para = frame.paragraphs[0] if j == 0 else frame.add_paragraph()
                    para.space_after = Pt(6)
                    run = para.add_run()
                    run.text = ("•  " if item["bullets"] else "") + line
                    run.font.size, run.font.name = Pt(bsize), BODY_FONT
                    run.font.color.rgb = rgb(fg)

        elif layout == "stats":
            items = sl["items"]
            if tone == "dark":
                # The list of big numbers (the grey reference): a headline on the left, the numbers down the right.
                size = _fit(sl["title"], 4.6, 40, 24, 5, head_factor)
                head(slide, M, 1.3, 4.6, 3.4, sl["title"], sl["soft"], size, s)
                if sl["subtitle"]:
                    write(slide, M, bottom - 1.0, 4.3, 1.0, sl["subtitle"], 11, s["muted"], anchor="b")
                x0, n = 5.9, len(items)
                rh = (bottom - 1.15) / n
                for i, item in enumerate(items):
                    y = 1.15 + i * rh
                    if i:
                        hairline(slide, x0, y, W - M, y, s["line"])
                    write(slide, x0, y + 0.05, 4.4, rh - 0.1, item["value"], _fit(item["value"], 4.2, 96, 40, 1, 0.6), s["fg"], anchor="m", font=HEAD_FONT)
                    write(slide, 10.35, y + rh / 2 - 0.42, W - M - 10.35, 0.3, item["label"], 11, s["fg"], bold=True)
                    if item["text"]:
                        write(slide, 10.35, y + rh / 2 - 0.12, W - M - 10.35, 0.8, item["text"], 9, s["muted"], spacing=1.2)
            else:
                # Stat cards (the mono reference): a headline left, cards of numbers right, each with a pill label.
                size = _fit(sl["title"], 5.0, 60, 30, 4, head_factor)
                lines = _lines(sl["title"], 5.0, size, head_factor)
                head(slide, M, 1.35, 5.2, lines * size / 72 + 0.3, sl["title"], sl["soft"], size, s)
                if sl["subtitle"]:
                    write(slide, M, bottom - 1.3, 4.2, 1.3, sl["subtitle"], 12, s["fg"], anchor="b", spacing=1.15)
                n, gap = len(items), 0.12
                x0 = 6.2
                ch = min(1.75, (bottom - 1.2 - gap * (n - 1)) / n)
                y = 1.2 + (bottom - 1.2 - (ch * n + gap * (n - 1))) / 2
                for i, item in enumerate(items):
                    x = x0 + (0.9 if i == 0 and n > 1 else 0)
                    card(slide, x, y, W - M - x, ch, s["card"], radius=0.14)
                    label = item["label"] or item["title"]
                    if label:
                        pill(slide, x + 0.12, y + 0.12, label, s, size=15, fill=s["bg"], color=s["fg"], h=0.48)
                    write(slide, x + 0.3, y + 0.1, W - M - x - 0.45, ch - 0.12, item["value"], min(84, int(ch * 72 * 0.62)), s["card_fg"], bold=bold_heads,
                          align="r", anchor="b", font=HEAD_FONT)
                    y += ch + gap

        elif layout == "kpis":
            items = sl["items"]
            n = len(items)
            rows = {2: [2], 3: [3], 4: [2, 2], 5: [3, 2], 6: [2, 2, 2]}[n]
            shares = [(0.64, 0.36), (0.46, 0.54), (0.5, 0.5)]
            top, gap = (1.05, 0.16)
            rh = (bottom - top - gap * (len(rows) - 1)) / len(rows)
            k = 0
            for r, count in enumerate(rows):
                widths = shares[r % 3] if count == 2 else [1 / count] * count
                x = M
                for c in range(count):
                    item = items[k]
                    k += 1
                    w = (W - 2 * M - gap * (count - 1)) * widths[c]
                    y = top + r * (rh + gap)
                    card(slide, x, y, w, rh, s["card"], radius=0.08)
                    write(slide, x + 0.25, y + 0.2, w - 0.5, 0.35, item["label"] or item["title"], 15, s["card_fg"])
                    vsize = min(int(rh * 72 * 0.5), _fit(item["value"], w - 1.6, 72, 28, 1, 0.62))
                    write(slide, x + 0.22, y + rh - 0.18 - vsize / 72 * 1.05, w - 0.4, vsize / 72 * 1.05, item["value"], vsize, s["card_fg"], bold=bold_heads, anchor="b", font=HEAD_FONT)
                    if item["change"]:
                        vw = len(item["value"]) * vsize / 72 * 0.68
                        bx, by = x + 0.3 + vw + 0.15, y + rh - 0.2 - vsize / 72 * 0.95
                        text = item["change"] if item["change"][:1] in "▲▼+-−" else "▲ " + item["change"]
                        bw = len(text) * 10 / 72 * 0.6 + 0.24
                        shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, bx, by, bw, 0.26, fill=T["accent"], radius=0.03)
                        write(slide, bx, by, bw, 0.26, text, 10, T["accent_ink"], bold=True, align="c", anchor="m")
                    x += w + gap

        elif layout == "people":
            items = sl["items"]
            if len(items) == 1 and tone == "dark":
                # One share as a crowd (the grey reference): the line on the left, sixty-five figures on the right.
                item = items[0]
                size = _fit(sl["title"] or item["label"], 5.0, 44, 26, 4, head_factor)
                head(slide, M, 1.35, 5.2, 3.0, sl["title"] or item["label"], sl["soft"], size, s)
                write(slide, M, bottom - 1.25, 5, 0.9, item["value"], 52, s["fg"], bold=bold_heads, anchor="b", font=HEAD_FONT)
                if item["text"]:
                    write(slide, M, bottom - 0.3, 5, 0.3, item["text"], 9, s["muted"])
                x0, y0, cols, rws = 6.7, 2.3, 13, 5
                write(slide, x0, 1.55, 3, 0.3, item["label"] or "Insight", 9, s["fg"])
                hairline(slide, x0, 1.92, x0 + 2.1, 1.92, pop(s), 1.5)
                lit = round(_percent(item["value"]) / 100 * cols * rws)
                for j in range(cols * rws):
                    r, c = divmod(j, cols)
                    person(slide, x0 + c * 0.47, y0 + r * 0.78, 0.6, pop(s) if j < lit else s["soft"])
            else:
                n = len(items)
                rh = min(1.7, (bottom - 1.2) / n)
                y = 1.2 + (bottom - 1.2 - rh * n) / 2
                for item in items:
                    write(slide, M, y, 3.6, rh * 0.7, item["value"], min(88, int(rh * 72 * 0.6)), s["fg"], bold=bold_heads, align="r", anchor="b", font=HEAD_FONT)
                    if item["label"]:
                        write(slide, M, y + rh * 0.72, 3.6, 0.3, item["label"], 10, s["muted"], align="r")
                    lit = round(_percent(item["value"]) / 10)
                    for j in range(10):
                        person(slide, 4.55 + j * 0.62, y + rh * 0.12, rh * 0.62, s["fg"] if j < lit else s["soft"])
                    y += rh

        elif layout == "bento":
            tiles = sl["items"]
            n = len(tiles)
            rows = {2: [2], 3: [1, 2], 4: [2, 2], 5: [2, 3], 6: [3, 3]}[n]
            top, gap = 1.0, 0.14
            rh = (bottom + 0.2 - top - gap * (len(rows) - 1)) / len(rows)
            fills = [T["dark"], s["card"], T.get("deep") or _mix(s["card"], T["ink"], 0.18), s["card"]]
            k = 0
            for r, count in enumerate(rows):
                widths = {1: [1], 2: [0.5, 0.5], 3: [0.5, 0.25, 0.25]}[count]
                x = M
                for c in range(count):
                    tile = tiles[k]
                    w = (W - 2 * M - gap * (count - 1)) * widths[c]
                    y = top + r * (rh + gap)
                    if tile["image"]:
                        try:
                            picture(slide, tile["image"], x, y, w, rh)
                        except Exception:
                            card(slide, x, y, w, rh, s["card"], radius=0.18)
                    else:
                        fill = fills[k % len(fills)]
                        fg = T["ink"] if _light(fill) else T["paper"]
                        card(slide, x, y, w, rh, fill, radius=0.18)
                        big = tile["value"] or tile["title"]
                        centred = w > 5 and not tile["label"]
                        write(slide, x + 0.28, y + 0.25, w - 0.56, rh * 0.55, big, _fit(big, w - 0.6, 40, 18, 2, 0.55), fg,
                              align="c" if centred else "l", anchor="m" if centred else "t", font=HEAD_FONT)
                        small = tile["label"] or tile["text"]
                        if small:
                            write(slide, x + 0.28, y + rh - 0.75, w - 1.1, 0.55, small, 11, fg, anchor="b", spacing=1.05)
                        if w < 5:
                            bx = x + w - 0.62
                            card(slide, bx, y + rh - 0.62, 0.4, 0.4, T["paper"] if not _light(fill) or fill != T["paper"] else T["mid"], radius=0.1)
                            write(slide, bx, y + rh - 0.62, 0.4, 0.4, "→", 13, T["ink"], align="c", anchor="m", track=0)
                    x += w + gap
                    k += 1

        elif layout == "bullets":
            size = _fit(sl["title"], 4.7, 46, 26, 4, head_factor)
            lines = _lines(sl["title"], 4.7, size, head_factor)
            head(slide, M, 1.3, 4.9, lines * size / 72 + 0.3, sl["title"], sl["soft"], size, s)
            if sl["subtitle"]:
                write(slide, M, 1.4 + lines * size / 72 + 0.25, 4.6, 1.2, sl["subtitle"], 12, s["muted"], spacing=1.2)
            bullet_rows(slide, 6.1, 1.35, W - M - 6.1, bottom, sl["bullets"], s, size=21 if len(sl["bullets"]) <= 4 else 17)

        elif layout == "image":
            px = W / 2 + 0.2
            try:
                picture(slide, sl["image"], px, 1.05, W - M - px, bottom - 1.05 + 0.15)
            except Exception:
                card(slide, px, 1.05, W - M - px, bottom - 0.9, s["card"])
            size = _fit(sl["title"], 5.4, 42, 24, 3, head_factor)
            lines = _lines(sl["title"], 5.4, size, head_factor)
            head(slide, M, 1.25, 5.6, lines * size / 72 + 0.3, sl["title"], sl["soft"], size, s)
            bullet_rows(slide, M, 1.6 + lines * size / 72 + 0.3, 5.6, bottom - 0.35, sl["bullets"], s, size=14, numbered=False)
            if sl["credit"]:
                write(slide, M, bottom - 0.2, 5.6, 0.25, sl["credit"], 7.5, s["muted"])

        elif layout == "big_number":
            size = _fit(sl["title"], 7.0, 40, 24, 2, head_factor)
            head(slide, M, 1.25, 7.2, 1.4, sl["title"], sl["soft"], size, s)
            nsize = _fit(sl["number"], 7.2, 200, 80, 1, 0.6)
            write(slide, M - 0.06, 2.7, 7.6, bottom - 2.7, sl["number"], nsize, s["fg"], bold=bold_heads, anchor="b", track=-round(nsize * 5), font=HEAD_FONT)
            x0 = 8.4
            y = 2.75
            if sl["caption"]:
                hairline(slide, x0, y, W - M, y, s["line"])
                write(slide, x0, y + 0.2, W - M - x0, 1.4, sl["caption"], 15, s["fg"], spacing=1.18)
                y += 0.35 + _lines(sl["caption"], W - M - x0, 15, 0.5) * 0.27
            if sl["bullets"]:
                bullet_rows(slide, x0, y + 0.15, W - M - x0, bottom, sl["bullets"], s, size=12, numbered=False)

        elif layout == "two_column":
            size = _fit(sl["title"], W - 2 * M, 44, 26, 1, head_factor)
            head(slide, M, 1.05, W - 2 * M, 0.95, sl["title"], sl["soft"], size, s, anchor="m")
            if sl["subtitle"]:
                write(slide, M, 1.95, W - 2 * M, 0.4, sl["subtitle"], 12, s["muted"])
            gap = 0.18
            cw = (W - 2 * M - gap) / 2
            top = 2.45
            for i, (title, items) in enumerate(((sl["left_title"], sl["left_bullets"]), (sl["right_title"], sl["right_bullets"]))):
                x = M + i * (cw + gap)
                fill = s["card"] if i == 0 else (T["dark"] if tone != "dark" else T["paper"])
                fg = T["ink"] if _light(fill) else T["paper"]
                bsize = 18 if max(len(sl["left_bullets"]), len(sl["right_bullets"])) <= 4 else 15
                need = max(sum(_lines("•  " + b, cw - 0.75, bsize, 0.5) * bsize / 72 * 1.2 + 0.13 for b in group) for group in (sl["left_bullets"], sl["right_bullets"])) + 1.55
                ch = min(bottom - top, max(3.0, need))
                card(slide, x, top, cw, ch, fill, radius=0.18)
                write(slide, x + 0.35, top + 0.32, cw - 0.7, 0.6, title, 28, fg, font=HEAD_FONT, bold=bold_heads)
                frame = write(slide, x + 0.35, top + 1.15, cw - 0.7, ch - 1.4, "", bsize, fg)
                for j, line in enumerate(items):
                    para = frame.paragraphs[0] if j == 0 else frame.add_paragraph()
                    para.space_after = Pt(9)
                    run = para.add_run()
                    run.text = "•  " + line
                    run.font.size, run.font.name = Pt(bsize), BODY_FONT
                    run.font.color.rgb = rgb(fg)

        elif layout == "quote":
            size = _fit(sl["quote"], W - 2 * M - 1.2, 46, 24, 4, 0.5)
            write(slide, M, 1.0, 1.2, 1.4, "“", 120, pop(s), font=HEAD_FONT, track=0)
            write(slide, M, 2.0, W - 2 * M - 1.0, 3.6, sl["quote"], size, s["fg"], anchor="t", font=HEAD_FONT, spacing=1.05)
            if sl["attribution"]:
                hairline(slide, M, bottom - 0.65, M + 3.5, bottom - 0.65, s["fg"])
                write(slide, M, bottom - 0.5, W - 2 * M, 0.4, sl["attribution"], 9, s["fg"], upper=True)

        elif layout == "closing":
            size = _fit(sl["title"], W - 2 * M, 120, 54, 2, head_factor)
            lines = _lines(sl["title"], W - 2 * M, size, head_factor)
            h = lines * size / 72 * 0.98 + 0.1
            head(slide, M, 4.55 - h, W - 2 * M, h, sl["title"], sl["soft"], size, s, anchor="b")
            hairline(slide, 0, 4.85, W, 4.85, s["fg"], 1.0)
            if sl["subtitle"]:
                write(slide, M, 5.15, 6.0, 1.0, sl["subtitle"], 15, s["fg"])
            if sl["bullets"]:
                write(slide, 7.2, 5.15, W - M - 7.2, 1.6, "\n".join(sl["bullets"]), 13, s["fg"], spacing=1.4)

        elif layout == "chart":
            callout = sl.get("callout") or {}
            cw = W - 2 * M - (3.5 if callout else 0)
            size = _fit(sl["title"], cw, 40, 24, 2, head_factor)
            lines = _lines(sl["title"], cw, size, head_factor)
            head(slide, M, 1.05, cw, lines * size / 72 + 0.2, sl["title"], sl["soft"], size, s)
            top = 1.25 + lines * size / 72 + 0.3
            chart_box(slide, sl, M - 0.1, top, cw + 0.1, bottom - top - (0.4 if sl["caption"] else 0), s)
            if sl["caption"]:
                write(slide, M, bottom - 0.3, cw, 0.3, sl["caption"], 9.5, s["muted"])
            if callout:
                x = W - M - 3.25
                card(slide, x, 1.15, 3.25, bottom - 1.15, s["card"], radius=0.08)
                write(slide, x + 0.25, 1.35, 2.8, 1.0, callout["value"], _fit(callout["value"], 2.8, 60, 28, 1, 0.6), s["card_fg"], bold=bold_heads, font=HEAD_FONT)
                if callout["label"]:
                    write(slide, x + 0.27, 2.35, 2.8, 0.5, callout["label"], 14, s["card_fg"])
                if callout["text"]:
                    write(slide, x + 0.27, 3.0, 2.75, 2.5, callout["text"], 10, s["card_fg"], spacing=1.2)

        elif layout == "table":
            size = _fit(sl["title"], W - 2 * M, 44, 26, 1, head_factor)
            head(slide, M, 1.05, W - 2 * M, 0.95, sl["title"], sl["soft"], size, s, anchor="m")
            rows, cols = len(sl["rows"]), len(sl["rows"][0])
            top = 2.35
            rh = min(0.62, (bottom - top) / rows)
            frame = slide.shapes.add_table(rows, cols, E(M), E(top), E(W - 2 * M), E(rh * rows))
            table = frame.table
            table.first_row = table.horz_banding = False
            from lxml import etree
            from pptx.oxml.ns import qn
            for r, values in enumerate(sl["rows"]):
                table.rows[r].height = E(rh)
                for c, value in enumerate(values):
                    cell = table.cell(r, c)
                    cell.fill.background()
                    cell.margin_left, cell.margin_right = E(0.05 if c == 0 else 0.12), E(0.12)
                    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                    cell.text = value.upper() if r == 0 else value
                    for para in cell.text_frame.paragraphs:
                        for run in para.runs:
                            run.font.size = Pt(9 if r == 0 else (15 if rows <= 6 else 13))
                            run.font.bold = (r == 0) or (c == 0 and bold_heads)
                            run.font.name = BODY_FONT
                            run.font.color.rgb = rgb(s["muted"] if r == 0 else s["fg"])
                    pr = cell._tc.get_or_add_tcPr()
                    for side in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                        ln = etree.SubElement(pr, qn(side), w="9525" if side == "a:lnB" else "0")
                        if side == "a:lnB":
                            etree.SubElement(etree.SubElement(ln, qn("a:solidFill")), qn("a:srgbClr"), val=s["fg"] if r == 0 else s["line"])
                        else:
                            etree.SubElement(ln, qn("a:noFill"))
                    # The borders go before the fill in a cell's properties, as PowerPoint expects.
                    fills = [el for el in pr if el.tag in {qn("a:noFill"), qn("a:solidFill")}]
                    for el in fills:
                        pr.remove(el)
                        pr.append(el)

        if sl["notes"]:
            slide.notes_slide.notes_text_frame.text = sl["notes"]
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".partial.pptx")
    deck.save(str(temporary))
    retheme(temporary, HEAD_FONT, r"ppt/theme/theme\d+\.xml")
    temporary.replace(target)
    return len(spec["slides"])


def retheme(path, font, parts):
    """Name `font` as the theme's own fonts inside a saved Office file. Found Dec 10 by opening Luma's files in Keynote
    on the owner's Mac: the libraries' built-in themes name Calibri and Cambria (Windows fonts a Mac doesn't have), so
    Keynote said fonts were replaced, and Word's heading styles follow the theme's font over the one Luma set."""
    import re as _re
    import zipfile
    from pathlib import Path as _Path
    path = _Path(path)
    with zipfile.ZipFile(path) as zin:
        items = [(info, zin.read(info.filename)) for info in zin.infolist()]
    out = path.with_suffix(".theme" + path.suffix)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info, data in items:
            if _re.fullmatch(parts, info.filename):
                data = _re.sub(rb'(<a:(?:latin) typeface=")[^"]*(")', lambda m: m.group(1) + font.encode() + m.group(2), data)
            zout.writestr(info, data)
    out.replace(path)
