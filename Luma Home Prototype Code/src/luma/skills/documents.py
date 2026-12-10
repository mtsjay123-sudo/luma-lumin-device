"""Luma makes things: Word documents, PDFs, and small apps you can use right away.

A document is a title and sections (a heading, paragraphs, bullets) that Luma writes;
it becomes a .docx (opens in Word or Pages) or a PDF. A small app is one web page
built from a tested template (a tracker, a checklist, flashcards, a countdown) with
Luma's content dropped in as data, so it works the first time, offline, forever.
"""
from __future__ import annotations

import html
import json
import os
import re
from datetime import datetime

KINDS = ("tracker", "checklist", "flashcards", "countdown")


def _text(value, label, limit, required=True):
    value = " ".join(str(value or "").split())
    if required and not value:
        raise ValueError(f"The {label} is empty.")
    return value[:limit]


def safe_filename(title, ext):
    stem = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")[:60] or "luma"
    return f"{stem}.{ext}"


# -- documents -----------------------------------------------------------------
def validate_doc(spec):
    title = _text(spec.get("title"), "title", 140)
    fmt = str(spec.get("format") or "docx").lower().strip(". ")
    fmt = "pdf" if fmt == "pdf" else "docx"
    sections = []
    for raw in (spec.get("sections") or [])[:30]:
        if not isinstance(raw, dict):
            continue
        heading = _text(raw.get("heading"), "heading", 140, required=False)
        paragraphs = [_text(p, "paragraph", 2400, required=False) for p in (raw.get("paragraphs") or [])[:12]]
        bullets = [_text(b, "bullet", 400, required=False) for b in (raw.get("bullets") or [])[:16]]
        paragraphs, bullets = [p for p in paragraphs if p], [b for b in bullets if b]
        table = [[_text(c, "cell", 200, required=False) for c in row][:8] for row in (raw.get("table") or [])[:60] if isinstance(row, list)]
        table = [r for r in table if any(r)]
        if table:
            width = max(len(r) for r in table)
            table = [r + [""] * (width - len(r)) for r in table]
        if heading or paragraphs or bullets or table:
            sections.append({"heading": heading, "paragraphs": paragraphs, "bullets": bullets, "table": table if len(table) >= 2 else []})
    if not sections:
        raise ValueError("The document needs at least one section with something in it.")
    look = spec.get("look") if isinstance(spec.get("look"), dict) else {}
    hexes = lambda key, fallback: (str(look.get(key) or "").lstrip("#").upper() if re.fullmatch(r"#?[0-9a-fA-F]{6}", str(look.get(key) or "")) else fallback)
    style = look.get("style") if look.get("style") in STYLES else "editorial"
    meta = [(_text(m[0], "detail", 40, required=False), _text(m[1], "detail", 160, required=False)) for m in (spec.get("meta") or [])[:6]
            if isinstance(m, (list, tuple)) and len(m) == 2]
    return {"title": title, "meta": [m for m in meta if m[0] and m[1]], "subtitle": _text(spec.get("subtitle"), "subtitle", 200, required=False), "format": fmt, "sections": sections,
            "look": {"style": style, "accent": hexes("accent", "1F1F1F"), "ink": hexes("ink", "1F1F1F"), "soft": hexes("soft", "F2F2F2"),
                     "font": str(look.get("font") or "Helvetica Neue")[:40], "head_font": str(look.get("head_font") or look.get("font") or "Helvetica Neue")[:40]}}


STYLES = ("plain", "editorial", "columns", "contract", "agreement", "letter", "band", "rule", "classic")
# Dec 10: the owner's references set the looks. editorial: a Swiss page (a big tight title, a rule, numbered headings).
# columns: each section a row, its heading in condensed capitals on the left and its words on the right. contract: the
# same after a cover page (the title huge at the foot of the page, who made it and who it's for in a typewriter face).
# agreement: a thin header of details, the title in capitals, and numbered clauses (1., 1.1) beside a narrow column.
# letter: a letterhead and plain paragraphs. The first library's band, rule and classic are read as editorial.
OLD_STYLES = {"band": "editorial", "rule": "editorial", "classic": "editorial"}
CONDENSED = "Arial Narrow"
TYPEWRITER = "Courier New"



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


def every_paragraph(doc):
    """Every paragraph of a Word document, the ones inside tables (and tables in tables) too: the looks that set a
    section beside its heading keep both in a table."""
    def walk(tables):
        for table in tables:
            for row in table.rows:
                for cell in row.cells:
                    yield from cell.paragraphs
                    yield from walk(cell.tables)
    yield from doc.paragraphs
    yield from walk(doc.tables)


def every_table(doc):
    def walk(tables):
        for table in tables:
            yield table
            for row in table.rows:
                for cell in row.cells:
                    yield from walk(cell.tables)
    yield from walk(doc.tables)


def build_docx(spec, path):
    """A Word file, laid out in one of STYLES. Every heading is a real Word heading (the navigation pane and a screen
    reader see the sections), and every table a real table."""
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
    look = spec.get("look") or {"style": "editorial", "accent": "1F1F1F", "ink": "1F1F1F", "soft": "F2F2F2", "font": "Helvetica Neue", "head_font": "Helvetica Neue"}
    style = OLD_STYLES.get(look["style"], look["style"])
    if style == "plain":
        style = "editorial"
    ink_hex = look["ink"] if look["ink"] else "1F1F1F"
    accent_hex = look["accent"]
    muted_hex = "6B6B6B"
    line_hex = "CFCFCF"
    font, head_font = look["font"], look["head_font"]
    doc = Document()
    for section in doc.sections:
        section.left_margin = section.right_margin = Inches(0.9)
        section.top_margin, section.bottom_margin = Inches(0.8), Inches(0.8)
    width = doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = font, Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(ink_hex)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.2
    for name in ("Title", "Heading 1", "Heading 2", "List Bullet"):
        st = doc.styles[name]
        st.font.name = head_font if name != "List Bullet" else font
        st.font.color.rgb = RGBColor.from_string(ink_hex)
        st.font.italic = False
        # The default Title draws a blue line under itself; these looks draw their own.
        ppr = st.element.find(qn("w:pPr"))
        if ppr is not None:
            for border in ppr.findall(qn("w:pBdr")):
                ppr.remove(border)

    def fmt(run, size=None, bold=None, color=None, face=None, caps=False, track=None):
        if size: run.font.size = Pt(size)
        if bold is not None: run.font.bold = bold
        if color: run.font.color.rgb = RGBColor.from_string(color)
        if face:
            run.font.name = face
            fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
            for key in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                fonts.set(qn(key), face)
        if caps: run.font.all_caps = True
        if track is not None:
            spacing = OxmlElement("w:spacing")
            spacing.set(qn("w:val"), str(int(track * 20)))
            run._element.get_or_add_rPr().append(spacing)
        return run

    def para(where, text="", size=None, bold=None, color=None, face=None, caps=False, track=None, after=None, before=None, align=None,
             spacing=None, style=None):
        p = where.add_paragraph(style=style) if style else where.add_paragraph()
        if text:
            fmt(p.add_run(text), size, bold, color, face, caps, track)
        if after is not None: p.paragraph_format.space_after = Pt(after)
        if before is not None: p.paragraph_format.space_before = Pt(before)
        if spacing is not None: p.paragraph_format.line_spacing = spacing
        if align: p.alignment = {"c": WD_ALIGN_PARAGRAPH.CENTER, "r": WD_ALIGN_PARAGRAPH.RIGHT, "j": WD_ALIGN_PARAGRAPH.JUSTIFY}[align]
        return p

    def border(p, side="bottom", color=None, size=6, space=8):
        pr = p._p.get_or_add_pPr()
        borders = pr.find(qn("w:pBdr"))
        if borders is None:
            borders = OxmlElement("w:pBdr")
            pr.append(borders)
        edge = OxmlElement("w:" + side)
        for key, value in (("val", "single"), ("sz", str(size)), ("space", str(space)), ("color", color or ink_hex)):
            edge.set(qn("w:" + key), value)
        borders.append(edge)

    def bare(table):
        """A table with no lines of its own: the looks draw the ones they want."""
        pr = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            edge = OxmlElement("w:" + side)
            edge.set(qn("w:val"), "nil")
            borders.append(edge)
        pr.append(borders)
        return table

    def cell_line(cell, side, color, size=4):
        pr = cell._element.get_or_add_tcPr()
        borders = pr.find(qn("w:tcBorders"))
        if borders is None:
            borders = OxmlElement("w:tcBorders")
            pr.append(borders)
        edge = OxmlElement("w:" + side)
        for key, value in (("val", "single"), ("sz", str(size)), ("space", "0"), ("color", color)):
            edge.set(qn("w:" + key), value)
        borders.append(edge)

    def widths(table, inches):
        table.autofit = False
        for row in table.rows:
            for cell, w in zip(row.cells, inches):
                cell.width = Inches(w)

    def first(cell):
        """A cell's own first paragraph, emptied, to write into before adding more."""
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(4)
        return p

    def data_table(where, rows):
        """A section's table: capitals over a dark rule, light rules between rows, nothing else."""
        table = bare(where.add_table(rows=len(rows), cols=len(rows[0])))
        for r, values in enumerate(rows):
            for c, value in enumerate(values):
                cell = table.rows[r].cells[c]
                p = first(cell)
                fmt(p.add_run(value), 7.5 if r == 0 else 9.5, r == 0, muted_hex if r == 0 else ink_hex, caps=r == 0, track=0.6 if r == 0 else None)
                cell_line(cell, "bottom", ink_hex if r == 0 else line_hex, 6 if r == 0 else 4)
        return table

    def body(where, section, numbered=None, size=10.5, justify=False):
        """A section's words. numbered: the clause number for an agreement ("1"), so paragraphs read 1.1, 1.2."""
        count = 0
        for text in section["paragraphs"]:
            count += 1
            p = para(where, size=size, after=7, align="j" if justify else None)
            if numbered:
                fmt(p.add_run(f"{numbered}.{count}  "), size, True)
            fmt(p.add_run(text), size)
        for text in section["bullets"]:
            count += 1
            if numbered:
                p = para(where, size=size, after=5, align="j" if justify else None)
                fmt(p.add_run(f"{numbered}.{count}  "), size, True)
                fmt(p.add_run(text), size)
            else:
                p = para(where, style="List Bullet", after=3)
                fmt(p.add_run(text), size)
        if section.get("table"):
            data_table(where, section["table"])
            para(where, after=2)

    title, subtitle, meta = spec["title"], spec.get("subtitle") or "", spec.get("meta") or []

    if style in {"editorial", "letter"}:
        if style == "editorial" and subtitle:
            para(doc, subtitle, 7.5, False, muted_hex, caps=True, track=0.8, after=18)
        t = para(doc, title, 34 if style == "editorial" else 22, True, ink_hex, head_font, track=-0.8 if style == "editorial" else -0.3,
                 after=10, spacing=0.95, style="Title")
        if style == "letter" and subtitle:
            para(doc, subtitle, 9.5, False, muted_hex, after=0)
        border(t if style == "editorial" else doc.paragraphs[-1], color=ink_hex, size=8, space=12)
        para(doc, after=10)
        number = 0
        for section in spec["sections"]:
            if section["heading"]:
                number += 1
                if style == "editorial":
                    para(doc, f"{number:02d}", 7.5, True, accent_hex, after=0, before=14, track=0.6)
                h = para(doc, section["heading"], 15 if style == "editorial" else 12, True, ink_hex, head_font, track=-0.2, after=6, style="Heading 1")
                h.paragraph_format.space_before = Pt(0 if style == "editorial" else 12)
            body(doc, section, size=10.5 if style == "editorial" else 11)

    elif style in {"columns", "contract"}:
        if style == "contract":
            # Their own name or business, from what they gave; never the subtitle (on a starter that's the line
            # saying it's a starter, and Apple's preview showed it cut off in the corner of the cover).
            brand = meta[0][1].split(",")[0][:40] if meta else ""
            if brand:
                para(doc, brand, 13, True, ink_hex, CONDENSED, caps=True, align="r", after=0, spacing=0.9)
            para(doc, before=300 if len(title) < 30 else 250, after=0)
            t = para(doc, title, 54, True, ink_hex, CONDENSED, caps=True, after=18, spacing=0.88, style="Title")
            border(t, color=ink_hex, size=6, space=18)
            pairs = meta or ([("Prepared by", subtitle)] if subtitle else [])
            if pairs:
                grid = bare(doc.add_table(rows=1, cols=2))
                for i, (label, value) in enumerate(pairs[:2]):
                    cell = grid.rows[0].cells[i]
                    p = first(cell)
                    fmt(p.add_run(label.upper().rstrip(":") + ":"), 8.5, True, ink_hex, TYPEWRITER)
                    for line in value.split(","):
                        if line.strip():
                            fmt(para(cell, after=0).add_run(line.strip().upper()), 8.5, False, ink_hex, TYPEWRITER)
            para(doc).add_run().add_break(WD_BREAK.PAGE)
        else:
            t = para(doc, title, 40, True, ink_hex, CONDENSED, caps=True, after=4, spacing=0.9, style="Title")
            if subtitle:
                para(doc, subtitle, 10, False, muted_hex, after=0)
            border(doc.paragraphs[-1], color=ink_hex, size=6, space=14)
            para(doc, after=6)
        rows = bare(doc.add_table(rows=0, cols=2))
        left, right = 2.05, (width / 914400) - 2.05
        for section in spec["sections"]:
            row = rows.add_row()
            hcell, bcell = row.cells
            cell_line(hcell, "top", ink_hex, 6)
            cell_line(bcell, "top", ink_hex, 6)
            hp = first(hcell)
            hp.paragraph_format.space_before = Pt(12)
            if section["heading"]:
                hp.style = doc.styles["Heading 1"]
                fmt(hp.add_run(section["heading"]), 19, True, ink_hex, CONDENSED, caps=True)
                hp.paragraph_format.line_spacing = 1.0
                hp.paragraph_format.space_before = Pt(10)
                # A heading in a table row: "keep with next" would chain every row together, and a long table then
                # jumps whole to the next page and leaves the first one empty (seen on the lab report).
                hp.paragraph_format.keep_with_next = False
            bp = first(bcell)
            bp.paragraph_format.space_before = Pt(12)
            items = [("p", t) for t in section["paragraphs"]] + [("b", t) for t in section["bullets"]]
            for i, (kind, text) in enumerate(items):
                p = bp if i == 0 else para(bcell, after=6)
                if kind == "b":
                    fmt(p.add_run("—  "), 9.5, False, muted_hex)
                fmt(p.add_run(text), 9.5)
                p.paragraph_format.space_after = Pt(6)
            if section.get("table"):
                data_table(bcell, section["table"])
            para(bcell, after=8)
        widths(rows, [left, right])

    elif style == "agreement":
        top = bare(doc.add_table(rows=1, cols=max(2, min(4, len(meta) + 1))))
        p = first(top.rows[0].cells[0])
        fmt(p.add_run("● ●"), 9, True, ink_hex)
        for i, (label, value) in enumerate(meta[:3], 1):
            p = first(top.rows[0].cells[i])
            fmt(p.add_run(label.upper()), 7, True, ink_hex, track=0.3)
            fmt(para(top.rows[0].cells[i], after=0).add_run(value.upper()), 7, False, ink_hex, track=0.3)
        para(doc, before=30, after=0)
        para(doc, title, 30, False, ink_hex, head_font, caps=True, track=-0.4, spacing=0.95, after=30, style="Title")
        grid = bare(doc.add_table(rows=1, cols=2))
        side, main = grid.rows[0].cells
        sp = first(side)
        if subtitle:
            fmt(sp.add_run(subtitle.upper()), 7.5, False, ink_hex, track=0.3)
        for label, value in meta[3:6]:
            fmt(para(side, after=0, before=8).add_run(label.upper()), 7.5, True, ink_hex, track=0.3)
            for line in value.split(","):
                if line.strip():
                    fmt(para(side, after=0).add_run(line.strip().upper()), 7.5, False, ink_hex, track=0.3)
        number, mp = 0, first(main)
        for section in spec["sections"]:
            if section["heading"]:
                number += 1
                h = mp if (number == 1 and not mp.runs) else para(main)
                h.style = doc.styles["Heading 1"]
                h.paragraph_format.space_before, h.paragraph_format.space_after = Pt(0 if number == 1 else 16), Pt(8)
                fmt(h.add_run(f"{number}. {section['heading']}"), 10, True, ink_hex, font, caps=True)
            body(main, section, numbered=number if section["heading"] else None, size=9.5, justify=True)
        widths(grid, [1.75, (width / 914400) - 1.75])

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    retheme(path, head_font, r"word/theme/theme\d+\.xml")
    return path


def doc_html(spec):
    """The document as a clean, printable page (the PDF is printed from this)."""
    parts = [f"<h1>{html.escape(spec['title'])}</h1>"]
    if spec.get("subtitle"):
        parts.append(f"<p class=sub>{html.escape(spec['subtitle'])}</p>")
    for s in spec["sections"]:
        if s["heading"]:
            parts.append(f"<h2>{html.escape(s['heading'])}</h2>")
        parts += [f"<p>{html.escape(p)}</p>" for p in s["paragraphs"]]
        if s["bullets"]:
            parts.append("<ul>" + "".join(f"<li>{html.escape(b)}</li>" for b in s["bullets"]) + "</ul>")
        if s.get("table"):
            parts.append("<table>" + "".join("<tr>" + "".join(f"<{'th' if r == 0 else 'td'}>{html.escape(c)}</{'th' if r == 0 else 'td'}>" for c in row) + "</tr>"
                                             for r, row in enumerate(s["table"])) + "</table>")
    return ("<!doctype html><meta charset=utf-8><title>" + html.escape(spec["title"]) + "</title><style>"
            "@page{margin:22mm 20mm}body{font:11.5pt/1.55 -apple-system,'Helvetica Neue',Helvetica,Arial,sans-serif;color:#1f1b2e}"
            "h1{font-size:24pt;margin:0 0 4pt;letter-spacing:-.01em}h2{font-size:14pt;margin:18pt 0 6pt;color:#3b2f7a}"
            ".sub{color:#6b6680;margin:0 0 14pt}ul{padding-left:18pt}li{margin:3pt 0}p{margin:0 0 8pt}"
            "table{border-collapse:collapse;width:100%;margin:6pt 0 12pt}th,td{border:.5pt solid #c9c6d6;padding:4pt 6pt;text-align:left;font-size:10pt}th{background:#f1f0f6}"
            "</style>" + "".join(parts))


def build_pdf(spec, path):
    """A good-looking PDF printed by a browser; a plain one written directly if no browser is around."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("LUMA_BROWSER_EXECUTABLE") or None)
            try:
                page = browser.new_page()
                page.set_content(doc_html(spec), wait_until="load")
                page.pdf(path=str(path), format="Letter", print_background=True)
            finally:
                browser.close()
        if path.exists() and path.stat().st_size > 500:
            return path
    except Exception:
        pass
    path.write_bytes(simple_pdf(spec))
    return path


def _width(ch):
    if ch in "il.,;:'|!jt ()[]": return 0.30
    if ch in "mwMW@": return 0.85
    if ch.isupper(): return 0.68
    if ch.isdigit(): return 0.56
    return 0.52


def _wrap(text, size, room):
    lines, line, used = [], "", 0.0
    for word in text.split():
        w = sum(_width(c) for c in word + " ") * size
        if line and used + w > room:
            lines.append(line.rstrip()); line, used = "", 0.0
        line += word + " "; used += w
    if line.strip():
        lines.append(line.rstrip())
    return lines


def simple_pdf(spec):
    """A dependency-free PDF: Helvetica, headings, paragraphs, bullets, page breaks."""
    def esc(s):
        s = s.encode("latin-1", "replace").decode("latin-1")
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    W, H, M = 612, 792, 64
    pages, ops, y = [], [], H - M

    def put(text, font, size, gap_before=0, indent=0, bullet=False):
        nonlocal ops, y
        y -= gap_before
        for i, line in enumerate(_wrap(text, size, W - 2 * M - indent) or [""]):
            if y < M + size:
                pages.append(ops); ops = []; y = H - M
            y -= size * 1.35
            prefix = "- " if bullet and i == 0 else ("  " if bullet else "")
            ops.append(f"BT /{font} {size} Tf {M + indent} {y:.1f} Td ({esc(prefix + line)}) Tj ET")

    put(spec["title"], "F2", 22)
    if spec.get("subtitle"): put(spec["subtitle"], "F1", 12, 4)
    for s in spec["sections"]:
        if s["heading"]: put(s["heading"], "F2", 14, 14)
        for p in s["paragraphs"]: put(p, "F1", 11, 5)
        for b in s["bullets"]: put(b, "F1", 11, 2, indent=10, bullet=True)
    pages.append(ops)
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for page_ops in pages:
        stream = "\n".join(page_ops).encode("latin-1", "replace")
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream")
        content = len(objects)
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W} {H}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content} 0 R >>")
        kids.append(len(objects))
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>"
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        body = obj if isinstance(obj, bytes) else obj.encode("latin-1")
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


# -- small apps -------------------------------------------------------------------
def _list(value, limit, item_limit=120):
    if isinstance(value, list):
        items = value
    else:
        items = re.split(r"\s*(?:\n|;|,(?![^()]*\)))\s*", str(value or ""))
    return [_text(i, "item", item_limit, required=False) for i in items if str(i).strip()][:limit]


def validate_app(spec):
    title = _text(spec.get("title"), "title", 80)
    kind = str(spec.get("kind") or "").lower().strip()
    if kind not in KINDS:
        kind = "tracker"
    out = {"title": title, "kind": kind}
    if kind == "tracker":
        columns = _list(spec.get("columns"), 8, 40) or ["Date", "What", "Amount"]
        out["columns"] = [{"name": c, "type": "number" if re.search(r"amount|price|cost|\$|total|hours?|minutes?|miles?|km|reps|weight|lbs|kg|calories|count|qty|quantity", c, re.I)
                           else "date" if re.search(r"\bdate\b|\bday\b|when", c, re.I) else "text"} for c in columns]
    elif kind == "checklist":
        out["items"] = _list(spec.get("items"), 60) or ["First thing"]
    elif kind == "flashcards":
        cards = []
        for c in (spec.get("cards") or [])[:80]:
            if isinstance(c, dict) and str(c.get("front") or "").strip():
                cards.append({"front": _text(c.get("front"), "card", 300), "back": _text(c.get("back"), "answer", 600, required=False)})
        if not cards:
            raise ValueError("Flashcards need at least one card.")
        out["cards"] = cards
    else:
        when = str(spec.get("date") or "").strip()
        try:
            out["date"] = datetime.fromisoformat(when.replace("Z", "+00:00")).isoformat()
        except ValueError as error:
            raise ValueError("The countdown needs a date, like 2026-12-25.") from error
    return out


APP_CSS = """
:root{--bg:#f6f4fb;--card:rgba(255,255,255,.78);--ink:#1f1b2e;--muted:#6b6680;--line:rgba(31,27,46,.1);--a:#7c5cff;--b:#46c8ff}
@media (prefers-color-scheme:dark){:root{--bg:#121019;--card:rgba(32,28,44,.8);--ink:#f2effa;--muted:#a49fb8;--line:rgba(255,255,255,.1)}}
*{box-sizing:border-box}body{margin:0;min-height:100vh;font:15px/1.45 -apple-system,"Helvetica Neue",Helvetica,Arial,sans-serif;color:var(--ink);
background:radial-gradient(60vw 40vh at 10% 0%,rgba(124,92,255,.18),transparent),radial-gradient(50vw 40vh at 100% 100%,rgba(70,200,255,.16),transparent),var(--bg)}
main{max-width:760px;margin:0 auto;padding:28px 16px 60px}h1{font-size:26px;margin:0 0 4px;letter-spacing:-.01em}.sub{color:var(--muted);margin:0 0 18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:16px;backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);box-shadow:0 10px 30px -18px rgba(20,16,40,.35)}
button{font:inherit;border:0;border-radius:999px;padding:8px 14px;cursor:pointer;background:var(--line);color:var(--ink)}button.go{background:linear-gradient(135deg,var(--a),var(--b));color:#fff}
input,select{font:inherit;color:var(--ink);background:transparent;border:1px solid var(--line);border-radius:10px;padding:8px 10px;min-width:0;width:100%}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line)}th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
td.n,th.n{text-align:right}.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.grow{flex:1}.muted{color:var(--muted)}
.x{background:none;color:var(--muted);padding:2px 8px}.bar{height:8px;border-radius:99px;background:var(--line);overflow:hidden;margin:10px 0 14px}.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--a),var(--b));transition:width .4s}
li{list-style:none;display:flex;gap:10px;align-items:center;padding:8px 4px;border-bottom:1px solid var(--line)}ul{padding:0;margin:0}li.done span{text-decoration:line-through;color:var(--muted)}
.flash{min-height:220px;display:grid;place-items:center;text-align:center;font-size:22px;cursor:pointer;perspective:900px}.big{font-size:56px;font-weight:700;letter-spacing:-.02em}
"""

APP_JS = r"""
const D = JSON.parse(document.getElementById('luma-data').textContent);
const KEY = 'luma-app-' + D.title;
const load = (fallback) => { try { return JSON.parse(localStorage.getItem(KEY)) ?? fallback; } catch (_) { return fallback; } };
const save = (value) => { try { localStorage.setItem(KEY, JSON.stringify(value)); } catch (_) { /* preview: nothing kept */ } };
const h = (tag, attrs = {}, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) { if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (v !== false && v != null) e.setAttribute(k, v); } kids.flat().forEach((k) => e.append(k instanceof Node ? k : document.createTextNode(String(k)))); return e; };
const root = document.getElementById('app');
function tracker() {
  let rows = load([]);
  const draw = () => {
    const form = h('div', { class: 'row' }, D.columns.map((c) => h('input', { placeholder: c.name, type: c.type === 'number' ? 'number' : c.type === 'date' ? 'date' : 'text', step: 'any', 'data-c': c.name, class: 'grow' })),
      h('button', { class: 'go', onclick: () => { const r = {}; form.querySelectorAll('input').forEach((i) => r[i.dataset.c] = i.value); if (Object.values(r).some((v) => v)) { rows.push(r); save(rows); draw(); } } }, 'Add'));
    const nums = D.columns.filter((c) => c.type === 'number');
    const table = h('table', {}, h('tr', {}, D.columns.map((c) => h('th', { class: c.type === 'number' ? 'n' : '' }, c.name)), h('th')),
      rows.map((r, i) => h('tr', {}, D.columns.map((c) => h('td', { class: c.type === 'number' ? 'n' : '' }, r[c.name] || '')), h('td', {}, h('button', { class: 'x', title: 'Remove', onclick: () => { rows.splice(i, 1); save(rows); draw(); } }, '×')))),
      nums.length && rows.length ? h('tr', {}, D.columns.map((c, k) => h('td', { class: c.type === 'number' ? 'n' : 'muted' }, c.type === 'number' ? rows.reduce((s, r) => s + (parseFloat(r[c.name]) || 0), 0).toLocaleString(undefined, { maximumFractionDigits: 2 }) : k === 0 ? 'Total' : '')), h('td')) : '');
    const csv = h('button', { onclick: () => { const lines = [D.columns.map((c) => c.name).join(',')].concat(rows.map((r) => D.columns.map((c) => JSON.stringify(r[c.name] || '')).join(','))); const a = h('a', { href: 'data:text/csv;charset=utf-8,' + encodeURIComponent(lines.join('\n')), download: D.title + '.csv' }); document.body.append(a); a.click(); a.remove(); } }, 'Export CSV');
    root.replaceChildren(h('div', { class: 'card' }, form), h('div', { class: 'card', style: 'margin-top:14px;overflow:auto' }, rows.length ? table : h('p', { class: 'muted' }, 'Nothing yet. Add the first one above.')), h('div', { class: 'row', style: 'margin-top:12px' }, csv));
  };
  draw();
}
function checklist() {
  let items = load(D.items.map((t) => ({ t, done: false })));
  const draw = () => {
    const done = items.filter((i) => i.done).length;
    const input = h('input', { placeholder: 'Add something', class: 'grow', onkeydown: (e) => { if (e.key === 'Enter' && input.value.trim()) { items.push({ t: input.value.trim(), done: false }); save(items); draw(); } } });
    root.replaceChildren(h('div', { class: 'card' }, h('div', { class: 'muted' }, `${done} of ${items.length} done`), h('div', { class: 'bar' }, h('i', { style: `width:${items.length ? 100 * done / items.length : 0}%` })),
      h('ul', {}, items.map((it, i) => h('li', { class: it.done ? 'done' : '' }, h('input', { type: 'checkbox', checked: it.done || false, style: 'width:auto', onchange: () => { it.done = !it.done; save(items); draw(); } }), h('span', { class: 'grow' }, it.t), h('button', { class: 'x', onclick: () => { items.splice(i, 1); save(items); draw(); } }, '×')))),
      h('div', { class: 'row', style: 'margin-top:12px' }, input)));
  };
  draw();
}
function flashcards() {
  let order = D.cards.map((_, i) => i), at = 0, flipped = false, known = load([]);
  const draw = () => {
    const c = D.cards[order[at]];
    root.replaceChildren(h('div', { class: 'muted' }, `Card ${at + 1} of ${order.length} · ${known.length} known`),
      h('div', { class: 'card flash', style: 'margin-top:10px', onclick: () => { flipped = !flipped; draw(); } }, h('div', {}, flipped ? (c.back || '(no answer)') : c.front, h('div', { class: 'muted', style: 'font-size:13px;margin-top:10px' }, flipped ? 'Tap for the question' : 'Tap to see the answer'))),
      h('div', { class: 'row', style: 'margin-top:12px' }, h('button', { onclick: () => { at = (at - 1 + order.length) % order.length; flipped = false; draw(); } }, 'Back'),
        h('button', { onclick: () => { order.sort(() => Math.random() - 0.5); at = 0; flipped = false; draw(); } }, 'Shuffle'), h('span', { class: 'grow' }),
        h('button', { onclick: () => { if (!known.includes(order[at])) known.push(order[at]); save(known); at = (at + 1) % order.length; flipped = false; draw(); } }, 'Got it'),
        h('button', { class: 'go', onclick: () => { at = (at + 1) % order.length; flipped = false; draw(); } }, 'Next')));
  };
  draw();
}
function countdown() {
  const target = new Date(D.date);
  const tick = () => { let s = Math.max(0, Math.round((target - new Date()) / 1000)); const d = Math.floor(s / 86400); s %= 86400; const hh = Math.floor(s / 3600); s %= 3600; const m = Math.floor(s / 60);
    root.replaceChildren(h('div', { class: 'card', style: 'text-align:center;padding:36px 16px' }, h('div', { class: 'big' }, `${d}d ${hh}h ${m}m ${s}s`), h('div', { class: 'muted' }, 'until ' + target.toLocaleString()))); };
  tick(); setInterval(tick, 1000);
}
({ tracker, checklist, flashcards, countdown })[D.kind]();
"""


def app_html(spec):
    data = json.dumps(spec, ensure_ascii=False).replace("</", "<\\/")
    subtitle = {"tracker": "Add a row any time. Totals add themselves up.", "checklist": "Tick things off as you go.",
                "flashcards": "Tap a card to flip it.", "countdown": ""}[spec["kind"]]
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(spec['title'])}</title><style>{APP_CSS}</style><main><h1>{html.escape(spec['title'])}</h1>"
            f"<p class=sub>{html.escape(subtitle)} Made by Luma.</p><div id=app></div></main>"
            f"<script type=application/json id=luma-data>{data}</script><script>{APP_JS}</script></html>")


def build_app(spec, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(app_html(spec), encoding="utf-8")
    return path
