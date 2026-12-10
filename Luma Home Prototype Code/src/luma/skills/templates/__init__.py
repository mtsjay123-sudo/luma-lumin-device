"""Luma's template library (Dec 10): over a hundred starting points for PowerPoint decks, Word documents and Excel
spreadsheets, each its own structure for its own job (a pitch deck isn't a lesson, an invoice isn't a budget).

A template is a look and a skeleton. Luma's agents use one in two ways:
  * with a brain: the template's skeleton is the brief ("these slides, in this order"), and the brain writes the content;
  * with no brain: the skeleton becomes a finished starter file, every part holding a plain line that says what goes
    there. A starter says it's a starter; nothing in it pretends to be the owner's facts.

The catalogs are short lines, one per template (decks.py, docs.py, sheets.py), read here into full specs for the builders
in luma.skills (decks.build_deck, documents.build_docx, sheets.build_sheet).

    pick("a pitch deck for my coffee cart", "deck")   -> the template that fits (or the plain one of that kind)
    starter(template, "Coffee cart")                 -> a spec the builder can render as it stands
    brief(template)                                  -> what to tell a brain
"""
from __future__ import annotations

import re

KINDS = ("deck", "doc", "sheet")
PLAIN = {"deck": "general", "doc": "report", "sheet": "list"}
# A look: the deck theme it uses, and on white paper (Word, Excel) an accent dark enough to read, a soft fill, and how
# the top of a document is set.
LOOKS = {
    # Dec 10, from the owner's references: black, white and grey; grey with one red; sage; forest green.
    "mono": ("mono", "111111", "F2F2F2", "contract"), "grey": ("grey", "C8361F", "F2F2F2", "agreement"),
    "sage": ("sage", "3E5A46", "E6ECE7", "editorial"),
    "midnight": ("midnight", "4B3FC4", "EEECFB", "band"), "daylight": ("daylight", "5B4BDB", "F0EEE8", "rule"),
    "ember": ("ember", "B4501C", "FBEDE4", "band"), "forest": ("forest", "1F6B4A", "E6F2EC", "rule"),
    "paper": ("paper", "111827", "F3F4F6", "plain"), "ocean": ("ocean", "0B6E99", "E3EEF5", "band"),
    "navy": ("navy", "1E3A8A", "E6ECF8", "letter"), "rose": ("rose", "B03A52", "FBE9E4", "rule"),
    "sand": ("sand", "8A5A1F", "F3ECDD", "classic"), "slate": ("slate", "334155", "EEF1F4", "letter"),
    "plum": ("plum", "6B2D8F", "F3E9F8", "classic"), "mint": ("mint", "14875B", "DFF3E9", "band"),
}
SUFFIX = {"$": "money", "#": "number", "%": "percent", "@": "date", "?": "check", "^": "number"}   # ^: a number that's never added up (a rating, a day, a reading)
_ALL = None


def _split(text, sep=";"):
    return [part.strip() for part in str(text or "").split(sep) if part.strip()]


def _pairs(text, sep, keys):
    """ "a=b=c;d=e" -> [{keys[0]: a, keys[1]: b, keys[2]: c}, ...] """
    out = []
    for part in _split(text):
        bits = [b.strip() for b in part.split(sep, len(keys) - 1)]
        out.append({k: (bits[i] if i < len(bits) else "") for i, k in enumerate(keys)})
    return out


def _slide(line):
    parts = [p.strip() for p in line.split("|")]
    kind, get = parts[0], lambda i: parts[i] if len(parts) > i else ""
    if kind == "title":
        return {"layout": "title", "title": get(1), "subtitle": get(2), "kicker": get(3)}
    # Dec 10: the layouts of the owner's references.
    if kind == "statement":
        return {"layout": "statement", "title": get(1), "soft": get(2), "items": _split(get(3))}
    if kind == "agenda":
        return {"layout": "agenda", "title": get(1), "subtitle": get(2), "items": _split(get(3))}
    if kind == "roadmap":
        return {"layout": "roadmap", "title": get(1), "items": _pairs(get(2), ":", ("label", "title", "text"))}
    if kind == "cards":
        return {"layout": "cards", "title": get(1), "items": _pairs(get(2), ":", ("title", "text"))}
    if kind == "stats":
        return {"layout": "stats", "title": get(1), "soft": get(2), "items": _pairs(get(3), "=", ("label", "value", "text")), "subtitle": get(4),
                **({"tone": get(5)} if get(5) else {})}
    if kind == "kpis":
        return {"layout": "kpis", "title": get(1), "items": _pairs(get(2), "=", ("label", "value", "change"))}
    if kind == "people":
        return {"layout": "people", "title": get(1), "soft": get(3), "items": _pairs(get(2), "=", ("value", "label", "text")),
                **({"tone": "dark"} if get(3) else {})}
    if kind == "bento":
        return {"layout": "bento", "title": get(1), "items": _pairs(get(2), "=", ("value", "label"))}
    if kind == "section":
        return {"layout": "section", "title": get(1), "subtitle": get(2)}
    if kind == "bullets":
        return {"layout": "bullets", "title": get(1), "bullets": _split(get(2)), "soft": get(3)}
    if kind == "number":
        return {"layout": "big_number", "title": get(1), "number": get(2), "caption": get(3), "bullets": _split(get(4))}
    if kind == "two":
        left, right = get(2).partition(":"), get(3).partition(":")
        return {"layout": "two_column", "title": get(1), "left_title": left[0].strip(), "left_bullets": _split(left[2]),
                "right_title": right[0].strip(), "right_bullets": _split(right[2])}
    if kind == "quote":
        return {"layout": "quote", "title": "", "quote": get(1), "attribution": get(2)}
    if kind == "closing":
        return {"layout": "closing", "title": get(1), "bullets": _split(get(2))}
    if kind == "chart":
        pairs = [p.partition("=") for p in _split(get(3), ",")]
        callout = _pairs(get(5), "=", ("value", "label", "text"))
        return {"layout": "chart", "title": get(1), "chart_type": get(2) or "column", "categories": [p[0].strip() for p in pairs],
                "series": [{"name": "Example", "values": [float(p[2]) for p in pairs]}], "caption": get(4) or "Example numbers: put yours here.",
                **({"callout": callout[0]} if callout else {})}
    if kind == "steps":
        return {"layout": "diagram", "title": get(1), "steps": _split(get(2))}
    if kind == "table":
        return {"layout": "table", "title": get(1), "rows": [[c.strip() for c in row.split(",")] for row in get(2).split("/")]}
    if kind == "image":
        return {"layout": "image", "title": get(1), "bullets": _split(get(2)), "image_query": get(3)}
    raise ValueError(f"Unknown slide kind in a template: {kind}")


def _section(line):
    parts = [p.strip() for p in line.split("|")]
    get = lambda i: parts[i] if len(parts) > i else ""
    table = [[c.strip() for c in row.split(",")] for row in get(3).split("/")] if get(3) else []
    return {"heading": get(0), "paragraphs": [get(1)] if get(1) else [], "bullets": _split(get(2)), "table": table}


def _column(text):
    name, _, formula = text.partition("=")
    name = name.strip()
    marks = ""
    while name[-1:] in SUFFIX:          # "Rate^$": money that's never added up
        marks, name = name[-1] + marks, name[:-1].rstrip()
    kinds = [SUFFIX[m] for m in marks if m != "^"]
    kind = kinds[0] if kinds else ("number" if "^" in marks else "text")
    return {"name": name, "type": kind if not formula or kind != "text" else "number", "formula": formula.strip(), "sum": "^" not in marks}


def _cell(text):
    text = text.strip()
    return float(text) if re.fullmatch(r"-?\d+(?:\.\d+)?", text) else text


def _load():
    global _ALL
    if _ALL is not None:
        return _ALL
    from luma.skills.templates import decks, docs, sheets
    out, seen = [], set()
    for kind, rows in (("deck", decks.DECKS), ("doc", docs.DOCS), ("sheet", sheets.SHEETS)):
        for row in rows:
            ident, name, group, look, words = row[:5]
            if (kind, ident) in seen or look not in LOOKS:
                raise ValueError(f"Template {kind}/{ident}: a repeated id or an unknown look.")
            seen.add((kind, ident))
            t = {"id": ident, "kind": kind, "name": name, "group": group, "look": look, "words": [w.strip().lower() for w in words.split(",") if w.strip()]}
            if kind == "deck":
                t["slides"] = [_slide(line) for line in row[5]]
            elif kind == "doc":
                t["meta"] = [tuple(x.strip() for x in pair.partition(":")[::2]) for line in row[5] if line.startswith("meta|") for pair in _split(line[5:])]
                t["sections"] = [_section(line) for line in row[5] if not line.startswith("meta|")]
            else:
                t["columns"] = [_column(c) for c in row[5].split(",")]
                t["rows"] = [[_cell(c) for c in r.split(",")] for r in row[6].split("/")]
                extra = row[7] if len(row) > 7 else {}
                t["total"], t["chart"], t["notes"] = bool(extra.get("total")), extra.get("chart"), list(extra.get("notes", []))
            out.append(t)
    _ALL = out
    return out


def all_templates(kind=None):
    return [t for t in _load() if kind in (None, t["kind"])]


def get(kind, ident):
    return next((t for t in _load() if t["kind"] == kind and t["id"] == ident), None)


def _has(text, phrase):
    return re.search(r"(?<![a-z])" + re.escape(phrase).replace(r"\ ", r"[\s-]+") + r"(?:e?s)?(?![a-z])", text) is not None


def pick(request, kind):
    """The template of this kind that fits what they asked for: the one whose own words are in the request, longer
    phrases counting for more. Nothing of its own said, and it's the plain template of the kind."""
    text = " ".join(str(request or "").lower().split())
    best, score = None, 0
    for t in all_templates(kind):
        s = sum(len(w.split()) ** 2 + (0.5 if len(w) > 7 else 0) for w in t["words"] if _has(text, w))
        if t["id"] == PLAIN[kind]:
            s = min(s, 0.25)     # "spreadsheet" or "slides" names the kind of file, not a template: anything specific wins
        if s > score:
            best, score = t, s
    return best or get(kind, PLAIN[kind])


def kind_of(request):
    """Which kind of file a request names, if it names one (a deck, a document, a spreadsheet)."""
    text = str(request or "").lower()
    if re.search(r"\b(?:deck|slides?|slideshow|power ?point|pptx|presentation|keynote)\b", text):
        return "deck"
    if re.search(r"\b(?:spreadsheet|excel|xlsx|google sheet|workbook|tracker|budget|invoice|timesheet|planner|log|chart|calendar|gradebook|list)\b", text):
        return "sheet"
    if re.search(r"\b(?:document|doc|docx|word|letter|memo|report|resume|cv|essay|proposal|minutes|agenda|plan|brief|bio|faq|post|release)\b", text):
        return "doc"
    return None


# How a Word document is laid out follows what it is (a contract is set like a contract whatever its colour).
DOC_STYLE = {"service-agreement": "agreement", "statement-of-work": "agreement", "policy": "agreement", "procedure": "agreement",
             "client-contract": "contract", "project-proposal": "contract", "business-plan": "contract", "white-paper": "contract",
             "grant-proposal": "contract", "resume": "columns", "creative-brief": "columns", "project-brief": "columns", "case-study": "columns",
             "job-description": "columns", "performance-review": "columns", "incident-report": "columns", "product-requirements": "columns",
             "one-pager": "columns", "cover-letter": "letter", "offer-letter": "letter", "bio": "editorial",
             "nda": "agreement", "lease": "agreement", "bill-of-sale": "agreement", "loan-agreement": "agreement", "employee-handbook": "agreement",
             "roommate-agreement": "columns", "swot": "columns", "executive-summary": "columns", "product-listing": "columns", "status-report": "columns",
             "lab-report": "columns", "study-guide": "columns", "birth-plan": "columns", "doctor-visit": "columns", "sitter-notes": "columns",
             "video-script": "columns", "toast": "editorial", "eulogy": "editorial", "salary-negotiation": "letter", "offer-acceptance": "letter"}


def look_for(template, kind=None):
    theme, accent, soft, style = LOOKS[template["look"]]
    if template.get("kind") == "doc":
        style = DOC_STYLE.get(template["id"]) or ("letter" if template.get("group") == "Letters" else "editorial")
    return {"theme": theme, "accent": accent, "soft": soft, "style": style, "ink": "111111"}


def _named(template, title):
    title = " ".join(str(title or "").split())[:80]
    return title or template["name"]


def starter(template, title="", subtitle=""):
    """A spec the builder can render as it stands: the skeleton, with each part saying what goes there."""
    look, name = look_for(template), _named(template, title)
    note = subtitle or f"A starter from Luma's {template['name']} template. Replace each line with your own."
    if template["kind"] == "deck":
        slides = [dict(s) for s in template["slides"]]
        if slides and slides[0]["layout"] == "title":
            slides[0] = {**slides[0], "title": name, "subtitle": slides[0].get("subtitle") or note}
        return {"title": name, "subtitle": note, "theme": look["theme"], "slides": slides}
    if template["kind"] == "doc":
        return {"title": name, "subtitle": note, "format": "docx", "look": look, "meta": [list(m) for m in template.get("meta") or []],
                "sections": [dict(s) for s in template["sections"]]}
    return {"title": name, "subtitle": note, "look": look, "columns": [dict(c) for c in template["columns"]], "rows": [list(r) for r in template["rows"]],
            "total": template["total"], "chart": template["chart"], "notes": template["notes"] or ["The rows above are examples. Replace them with your own."]}


def brief(template):
    """What a brain is told: the template's skeleton, to fill with the real content of this request."""
    head = f'Use Luma\'s "{template["name"]}" template. Keep its structure and fill every part with real, specific content for this request (never the template\'s own example lines). '
    if template["kind"] == "deck":
        return head + "Slides, in this order (layout: what the slide is for): " + "; ".join(f'{s["layout"]}: {s.get("title") or "a quote"}' for s in template["slides"]) + \
            f'. theme is "{look_for(template)["theme"]}". ' + ITEM_FIELDS
    if template["kind"] == "doc":
        return head + "Sections, in this order: " + "; ".join(s["heading"] for s in template["sections"] if s["heading"]) + "."
    entered = [c["name"] for c in template["columns"] if not c["formula"]]
    return head + "Give rows as lists of values in this column order: " + ", ".join(entered) + \
        ". Calculated columns and the total are filled in by formulas, so leave them out. Numbers as numbers, no currency signs."


ITEM_FIELDS = ("Slides made of items give items, a list of small objects: statement (title is one sentence; soft: its first words, shown grey; "
               "items: 2 to 4 one-word ideas), agenda (items: section names), roadmap (items: label like a year, title, text), cards (items: title, "
               "text), stats (items: label, value like \"35%\"; subtitle: one line), kpis (items: label, value, change like \"20%\"), people (items: "
               "value as a percent, label), bento (items: value, label). Real numbers only: if you don't have one, use another layout.")


def catalog():
    """For the apps and for people asking what there is: every template's kind, name and group (no skeletons)."""
    return [{"kind": t["kind"], "id": t["id"], "name": t["name"], "group": t["group"]} for t in _load()]
