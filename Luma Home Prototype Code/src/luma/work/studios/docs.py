"""Documents and decks: finished Word, PDF and Markdown files, and PowerPoint decks with real charts.

Both reuse Luma's tested builders (the brain writes the content; the layout is code), and both are
checked by opening the file again the way Word, PowerPoint or a PDF reader would.
"""
from __future__ import annotations

import re

from luma.skills import documents, export, templates
from luma.work.studios.base import Result, Studio, check, slug, text


ALSO = " It's also saved as a PDF and a web page, so a site or an email can't convert it."


def _alongside(ctx, kind, rel, spec=None):
    """The PDF and web page beside a file just made (a site or an email that converts an Office file can't touch these).
    Never fails the file itself: with no browser to print with, only the web page is written."""
    try:
        made = export.alongside(kind, ctx.path(rel), spec)
    except Exception:
        return []
    folder = rel.rsplit("/", 1)[0]
    return [f"{folder}/{p.name}" for p in made]


def _asked(ctx):
    return f"{ctx.request} {ctx.task}" if ctx.task != ctx.request else ctx.request


def _title_from(task, fallback):
    """A title out of what they asked for, for a starter made with no brain: "a pitch deck for my coffee cart" -> "My coffee cart"."""
    m = re.search(r"\b(?:for|about|on|of)\s+(?:the |a |an |our )?(.{3,70}?)(?:[.,;!?]|\s+(?:in|as|with|by|using)\s|$)", " ".join(str(task).split()), re.I)
    title = (m.group(1) if m else "").strip()
    return (title[:1].upper() + title[1:])[:80] if title else fallback


class Document(Studio):
    name, agent, title = "document", "document", "Document"
    description = ("Write a finished document: a report, business plan, proposal, memo, guide or one-pager. format is docx, pdf or md. "
                   "Each section has a heading, full-sentence paragraphs and optional bullets. Use the real findings and numbers from earlier steps, "
                   "and cite sources like [3] where research supplied them. A section can also carry a table (a list of rows, the first row the header). No placeholders.")
    fields = {"title": "string", "subtitle": "text", "format": "text", "sections": "sections"}

    def brief(self, ctx, task):
        return templates.brief(templates.pick(_asked(ctx), "doc"))

    def fallback(self, ctx, task):
        """No brain answered: a finished starter from the template that fits, each part saying what goes there. Only when
        the document stands alone: one that's meant to write up earlier steps (research, numbers) needs a writer, and a
        starter there would pass for the report."""
        if ctx.step.get("needs"):
            return None
        tpl = templates.pick(_asked(ctx), "doc")
        return {**templates.starter(tpl, _title_from(task, tpl["name"])), "_starter": tpl["name"]}

    def make(self, ctx, args):
        from luma.skills import documents
        tpl = templates.pick(_asked(ctx), "doc")
        if not isinstance(args.get("look"), dict):
            args = {**args, "look": templates.look_for(tpl)}
        fmt = str(args.get("format") or "docx").lower().strip(". ")
        fmt = fmt if fmt in {"docx", "pdf", "md"} else "docx"
        spec = documents.validate_doc({**args, "format": "pdf" if fmt == "pdf" else "docx"})
        rel = f"docs/{slug(spec['title'], 'document')}.{fmt}"
        if fmt == "md":
            lines = [f"# {spec['title']}"] + ([f"_{spec['subtitle']}_"] if spec["subtitle"] else [])
            for s in spec["sections"]:
                lines += ["", f"## {s['heading']}"] if s["heading"] else [""]
                lines += [p + "\n" for p in s["paragraphs"]] + [f"- {b}" for b in s["bullets"]]
            ctx.write(rel, "\n".join(lines) + "\n")
        else:
            (documents.build_pdf if fmt == "pdf" else documents.build_docx)(spec, ctx.path(rel))
        extra = _alongside(ctx, "doc", rel, spec) if fmt == "docx" else []
        words = sum(len(p.split()) for s in spec["sections"] for p in s["paragraphs"] + s["bullets"])
        starter = args.get("_starter")
        summary = (f"{spec['title']}: a starter from the {starter} template, {len(spec['sections'])} parts. Each part says what to write there."
                   if starter else f"{spec['title']}: {len(spec['sections'])} sections, about {words} words.")
        return Result(files=[rel] + extra, summary=summary + (ALSO if any(f.endswith(".pdf") for f in extra) else ""),
                      data={"title": spec["title"], "format": fmt, "sections": [s["heading"] for s in spec["sections"]], "words": words,
                            "template": tpl["id"], "starter": bool(starter)})

    def check(self, ctx, result):
        rel, d = result.files[0], result.data
        out = [check("has real content", d.get("words", 0) >= (20 if d.get("starter") else 60), f"Only {d.get('words', 0)} words."),
               check("no placeholders", not re.search(r"\[(?:insert|your|todo|tbd|placeholder)[^\]]*\]|lorem ipsum", ctx.read_text(rel) if rel.endswith(".md") else "", re.I), "There's placeholder text left.")]
        try:
            if rel.endswith(".docx"):
                from docx import Document as Docx
                heads = [p for p in documents.every_paragraph(Docx(str(ctx.path(rel)))) if p.style.name.startswith("Heading")]
                out.append(check("opens in Word", heads, "The Word file has no headings."))
            elif rel.endswith(".pdf"):
                raw = ctx.path(rel).read_bytes()
                pages = None
                try:
                    from pypdf import PdfReader
                    pages = len(PdfReader(str(ctx.path(rel))).pages)
                except ImportError:
                    pages = raw.count(b"/Type /Page") - raw.count(b"/Type /Pages")
                out.append(check("opens as a PDF", raw.startswith(b"%PDF") and pages and pages > 0, "The PDF has no pages."))
        except Exception as error:
            out.append(check("opens", False, str(error)))
        return out


class Deck(Studio):
    name, agent, title = "deck", "document", "PowerPoint deck"
    description = ("Build a polished, editable PowerPoint deck. Slide titles are claims; 3 to 5 short bullets; speaker notes say what to say. "
                   "layout is title, section, bullets, big_number, quote, closing, chart, diagram, table, image, statement, agenda, roadmap, cards, stats, kpis, people or bento. Use chart (chart_type bar, column, line or pie, "
                   "categories, series of numbers) for numbers from the financial model or research, diagram (steps) for how something works, "
                   "table (rows, first row is the header) for comparisons like competitors, image (bullets, and image_query: a few words for what a photograph "
                   "should show) where a real picture helps, statement (one sentence; soft: its first words, shown grey; items: 2 to 4 short ideas), agenda "
                   "(items: section names), roadmap (items: label, title, text), cards (items: title, text), stats (items: label, value), kpis (items: "
                   "label, value, change), people (items: a percent and a label) or bento (items: value, label). Real numbers only. theme is mono, grey, "
                   "sage, forest, midnight, daylight, ember, paper, ocean, navy, rose, sand, slate, plum or mint. Make as many slides as asked for.")
    fields = {"title": "string", "subtitle": "text", "theme": "text", "slides": "slides"}

    def brief(self, ctx, task):
        return templates.brief(templates.pick(_asked(ctx), "deck"))

    def fallback(self, ctx, task):
        if ctx.step.get("needs"):
            return None     # a deck of earlier steps' findings needs a writer (see Document.fallback)
        tpl = templates.pick(_asked(ctx), "deck")
        return {**templates.starter(tpl, _title_from(task, tpl["name"])), "_starter": tpl["name"]}

    def make(self, ctx, args):
        from luma.skills import decks
        tpl = templates.pick(_asked(ctx), "deck")
        spec = dict(args)
        if spec.get("theme") not in decks.THEMES:
            spec["theme"] = templates.look_for(tpl)["theme"]
        pictures = 0
        slides = []
        for raw in spec.get("slides") or []:
            slide = dict(raw) if isinstance(raw, dict) else raw
            # A picture slide: found only when the owner has pictures on (never for a starter: nothing of theirs to show
            # yet). With none, the builder lays the slide out as plain bullets.
            if isinstance(slide, dict) and slide.get("layout") == "image" and not spec.get("_starter") and pictures < 6:
                found = ctx.picture(text(slide.get("image_query") or slide.get("title"), 80))
                if found:
                    slide.update(image=found["path"], credit=found["credit"])
                    pictures += 1
            slides.append(slide)
        spec["slides"] = slides
        clean = decks.validate_outline(spec)
        rel = f"deck/{slug(clean['title'], 'deck')}.pptx"
        count = decks.build_deck(clean, ctx.path(rel))
        extra = _alongside(ctx, "deck", rel)
        layouts = [s["layout"] for s in clean["slides"]]
        starter = args.get("_starter")
        summary = (f"{clean['title']}: a {count}-slide starter from the {starter} template. Each slide says what belongs on it." if starter else
                   f"{clean['title']}: a {count}-slide deck" + (f" with {layouts.count('chart')} chart{'s' if layouts.count('chart') != 1 else ''}" if "chart" in layouts else "")
                   + (f" and {pictures} photograph{'s' if pictures != 1 else ''}" if pictures else "") + ".")
        return Result(files=[rel] + extra, summary=summary + (ALSO if any(f.endswith(".pdf") for f in extra) else ""),
                      data={"title": clean["title"], "slides": count, "layouts": layouts, "theme": clean["theme"], "template": tpl["id"], "starter": bool(starter),
                            "pictures": [s["credit"] for s in clean["slides"] if s.get("credit")]})

    def check(self, ctx, result):
        d = result.data
        wanted = re.search(r"\b(\d{1,2})[- ](?:slide|page)", ctx.request + " " + ctx.task, re.I)
        out = []
        try:
            from pptx import Presentation
            slides = list(Presentation(str(ctx.path(result.files[0]))).slides)
            out.append(check("opens in PowerPoint", len(slides) == d["slides"], "The saved deck doesn't match what was built."))
        except Exception as error:
            out.append(check("opens in PowerPoint", False, str(error)))
        if wanted:
            n = int(wanted.group(1))
            out.append(check(f"{n} slides as asked", abs(d["slides"] - n) <= max(1, n // 10), f"Asked for {n} slides, built {d['slides']}."))
        out.append(check("uses the numbers", "chart" in d.get("layouts", []) or not ctx.has_input("financial_model"), "There's a financial model but no chart of it.", blocking=False))
        return out


class Sheet(Studio):
    name, agent, title = "spreadsheet", "data", "Spreadsheet"
    description = ("Build a finished Excel spreadsheet from one of Luma's templates: a budget, an invoice, a tracker, a planner, a schedule. "
                   "rows is a list of rows; each row is a list of values in the column order you're told. Use the owner's real items and numbers "
                   "from the request and earlier steps; where they gave none, a few sensible rows for their situation. subtitle says what the sheet "
                   "covers (a month, a client, a class).")
    fields = {"title": "string", "subtitle": "text", "rows": "rows"}

    def brief(self, ctx, task):
        return templates.brief(templates.pick(_asked(ctx), "sheet"))

    def fallback(self, ctx, task):
        tpl = templates.pick(_asked(ctx), "sheet")
        return {"title": _title_from(task, tpl["name"]), "subtitle": "", "rows": [], "_starter": tpl["name"]}

    def make(self, ctx, args):
        from luma.skills import sheets
        tpl = templates.pick(_asked(ctx), "sheet")
        spec = templates.starter(tpl, text(args.get("title"), 120))
        rows = [r for r in (args.get("rows") or []) if isinstance(r, (list, dict))]
        starter = bool(args.get("_starter")) or not rows
        if not starter:
            spec.update(rows=rows, subtitle=text(args.get("subtitle"), 200), notes=tpl["notes"])
        clean = sheets.validate_sheet(spec)
        rel = f"sheets/{slug(clean['title'], 'spreadsheet')}.xlsx"
        count, formulas = sheets.build_sheet(clean, ctx.path(rel))
        extra = _alongside(ctx, "sheet", rel, clean)
        summary = (f"{clean['title']}: a starter from the {tpl['name']} template with {count} example rows. Replace them with your own." if starter else
                   f"{clean['title']}: {count} rows" + (f", {formulas} live formulas" if formulas else "") + (", with a chart" if clean["chart"] else "") + ".")
        return Result(files=[rel] + extra, summary=summary + (ALSO if any(f.endswith(".pdf") for f in extra) else ""),
                      data={"title": clean["title"], "template": tpl["id"], "columns": [c["name"] for c in clean["columns"]], "rows": count,
                            "formulas": formulas, "starter": starter, "wants_formulas": any(c["formula"] for c in clean["columns"]) or clean["total"]})

    def check(self, ctx, result):
        d, out = result.data, []
        try:
            from openpyxl import load_workbook
            sheet = load_workbook(str(ctx.path(result.files[0]))).worksheets[0]
            header = [c.value for c in sheet[4]][:len(d["columns"])]
            out.append(check("opens in Excel", header == d["columns"], "The saved sheet's columns don't match what was built."))
            written = sum(1 for row in sheet.iter_rows(min_row=5) for c in row if isinstance(c.value, str) and c.value.startswith("="))
            out.append(check("formulas are live", written == d["formulas"] and (written > 0 or not d["wants_formulas"]), f"{written} formulas in the file, {d['formulas']} expected."))
        except Exception as error:
            out.append(check("opens in Excel", False, str(error)))
        out.append(check("has rows", d.get("rows", 0) >= 1, "No rows."))
        return out
