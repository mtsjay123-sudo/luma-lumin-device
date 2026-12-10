"""Every deck, document and spreadsheet Luma makes also comes as a PDF and as an HTML page (the owner, Dec 10:
"making it pdf export possible is how you bypass that, or html doc, so that these sites don't compress or convert").

An Office file changes when a site opens it: Google Drive, a mail preview or an upload page converts it, swaps its
fonts and moves things. A PDF is fixed, and an HTML page shows anywhere. Both are printed by Luma's own browser
(Chromium, through Playwright), so nothing else is needed: no Office, no LibreOffice, no Keynote.

  * A deck is read back from the finished .pptx, shape by shape (where it sits, its fill, its words, its picture, its
    chart, its table), and drawn as one page a slide: the PDF is the deck as built, not a second design of it.
  * A document is drawn from its content in the same look as its Word file (editorial, columns, contract, agreement,
    letter).
  * A spreadsheet is drawn from its rows with every calculated cell and total worked out, and its chart.

Nothing leaves the machine: pictures are put inside the page, and the page may not fetch anything (every request but
the page's own is refused). With no browser, nothing is made and the caller says so.
"""
from __future__ import annotations

import base64
import html
import math
import os
import re
from pathlib import Path

FONTS = "'Helvetica Neue', Inter, Helvetica, Arial, sans-serif"
CONDENSED = "'Arial Narrow', 'Helvetica Neue Condensed', 'Roboto Condensed', 'Helvetica Neue', Arial, sans-serif"
TYPEWRITER = "'Courier New', Courier, monospace"
EMU = 9525          # EMUs in one CSS pixel (96 a inch)
e = html.escape


# -- printing ------------------------------------------------------------------------------------------------------
def to_pdf(page_html, path, width=None, height=None, paper="Letter"):
    """Print an HTML page to a PDF with Luma's browser. Returns True when a PDF was written."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("LUMA_BROWSER_EXECUTABLE") or None)
            try:
                page = browser.new_page()
                # The page is ours and complete: it may fetch nothing (no fonts, no pictures, no trackers from anywhere).
                page.route("**/*", lambda route: route.abort() if not route.request.url.startswith(("data:", "about:")) else route.continue_())
                page.set_content(page_html, wait_until="load")
                options = {"path": str(path), "print_background": True, "prefer_css_page_size": True}
                if width and height:
                    options.update(width=f"{width}px", height=f"{height}px", margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
                else:
                    options["format"] = paper
                page.pdf(**options)
            finally:
                browser.close()
        return path.exists() and path.stat().st_size > 500
    except Exception:
        return False


def _page(title, css, body):
    return (f"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{e(title)}</title><style>{css}</style></head><body>{body}</body></html>")


# -- decks -----------------------------------------------------------------------------------------------------------
def _rgb(color_format):
    try:
        if color_format.type is not None and color_format.rgb is not None:
            return "#" + str(color_format.rgb)
    except (AttributeError, TypeError, ValueError):
        pass
    return None


def _fill(shape):
    try:
        fill = shape.fill
        if fill.type == 1:          # solid
            return _rgb(fill.fore_color)
    except Exception:
        pass
    return None


def _line(shape):
    try:
        if shape.line.fill.type == 1:
            return _rgb(shape.line.color), max(0.5, (shape.line.width or 9525) / 12700)
    except Exception:
        pass
    return None, 0


def _box(shape):
    return (f"left:{shape.left / EMU:.2f}px;top:{shape.top / EMU:.2f}px;width:{shape.width / EMU:.2f}px;"
            f"height:{shape.height / EMU:.2f}px;")


def _text(frame, color_default="#000"):
    """A text frame as HTML: each paragraph, each run with its size, weight, colour and spacing."""
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    anchor = {MSO_ANCHOR.MIDDLE: "center", MSO_ANCHOR.BOTTOM: "flex-end"}.get(frame.vertical_anchor, "flex-start")
    parts = []
    for para in frame.paragraphs:
        align = {PP_ALIGN.CENTER: "center", PP_ALIGN.RIGHT: "right"}.get(para.alignment, "left")
        spacing = para.line_spacing if isinstance(para.line_spacing, float) else 1.0
        after = para.space_after.pt if para.space_after is not None else 0
        runs, biggest = [], 0
        for run in para.runs:
            f = run.font
            size = f.size.pt if f.size else 18
            biggest = max(biggest, size)
            style = [f"font-size:{size}pt"]
            if f.bold:
                style.append("font-weight:700")
            color = _rgb(f.color) or color_default
            style.append(f"color:{color}")
            spc = run.font._rPr.get("spc") if run.font._rPr is not None else None
            if spc:
                style.append(f"letter-spacing:{int(spc) / 100}pt")
            if f.name and "Narrow" in f.name:
                style.append(f"font-family:{CONDENSED}")
            runs.append(f"<span style='{';'.join(style)}'>{e(run.text).replace(chr(10), '<br>').replace(chr(11), '<br>')}</span>")
        line = f"line-height:{spacing * 1.2:.3f};" if biggest else ""
        parts.append(f"<p style='margin:0 0 {after}pt;text-align:{align};{line}'>{''.join(runs) or '&nbsp;'}</p>")
    return f"<div class=tf style='justify-content:{anchor}'>{''.join(parts)}</div>"


def _chart_svg(chart, w, h):
    """The chart as an SVG drawn the way the deck draws it: no box, no value axis, the numbers on the points."""
    from pptx.enum.chart import XL_CHART_TYPE
    try:
        plot = chart.plots[0]
        categories = [str(c) for c in plot.categories]
        series = [(s.name, [v or 0 for v in s.values], s) for s in plot.series]
    except Exception:
        return ""
    kind = chart.chart_type
    text = "#000"
    try:
        text = _rgb(chart.font.color) or text
    except Exception:
        pass

    def color(s, i):
        for getter in (lambda: s.format.line.color, lambda: s.format.fill.fore_color):
            try:
                c = _rgb(getter())
                if c:
                    return c
            except Exception:
                pass
        return ["#111", "#888", "#bbb", "#555"][i % 4]
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{w:.0f}' height='{h:.0f}' viewBox='0 0 {w:.0f} {h:.0f}' "
           f"font-family=\"{FONTS}\" font-size='14'>"]
    if kind in (XL_CHART_TYPE.DOUGHNUT, XL_CHART_TYPE.PIE):
        values = series[0][1]
        total = sum(values) or 1
        cx, cy, r = w / 2, h / 2 - 12, min(w, h) / 2 - 30
        start = -math.pi / 2
        for i, v in enumerate(values):
            try:
                c = _rgb(plot.series[0].points[i].format.fill.fore_color) or "#888"
            except Exception:
                c = "#888"
            end = start + 2 * math.pi * v / total
            large = 1 if end - start > math.pi else 0
            x1, y1, x2, y2 = cx + r * math.cos(start), cy + r * math.sin(start), cx + r * math.cos(end), cy + r * math.sin(end)
            out.append(f"<path d='M{cx:.1f},{cy:.1f} L{x1:.1f},{y1:.1f} A{r:.1f},{r:.1f} 0 {large} 1 {x2:.1f},{y2:.1f} Z' fill='{c}' stroke='white' stroke-width='2'/>")
            mid = (start + end) / 2
            out.append(f"<text x='{cx + (r + 16) * math.cos(mid):.1f}' y='{cy + (r + 16) * math.sin(mid):.1f}' text-anchor='middle' "
                       f"fill='{text}' font-weight='700'>{round(100 * v / total)}%</text>")
            start = end
        out.append(f"<circle cx='{cx:.1f}' cy='{cy:.1f}' r='{r * 0.5:.1f}' fill='var(--bg, transparent)'/>")
        legend = "  ·  ".join(e(c) for c in categories)
        out.append(f"<text x='{w / 2:.1f}' y='{h - 4:.1f}' text-anchor='middle' fill='{text}'>{legend}</text>")
        return "".join(out) + "</svg>"
    top, bottom, left, right = 34, 30, 12, 12
    lo = min(0, min(min(v) for _, v, _ in series))
    hi = max(max(v) for _, v, _ in series) or 1
    n = len(categories)
    span = (w - left - right) / max(1, n)
    y = lambda v: top + (h - top - bottom) * (1 - (v - lo) / ((hi - lo) or 1))
    x = lambda i: left + span * (i + 0.5)
    muted = text + "99"
    for i, c in enumerate(categories):
        out.append(f"<text x='{x(i):.1f}' y='{h - 8:.1f}' text-anchor='middle' fill='{muted}' font-size='12'>{e(c)}</text>")
    line_kinds = (XL_CHART_TYPE.LINE_MARKERS, XL_CHART_TYPE.LINE)
    if kind in line_kinds:
        for i in range(n):
            out.append(f"<line x1='{x(i):.1f}' x2='{x(i):.1f}' y1='{top - 14}' y2='{h - bottom}' stroke='{muted}' stroke-width='0.6' opacity='0.5'/>")
    for k, (name, values, s) in enumerate(series):
        c = color(s, k)
        if kind in line_kinds:
            pts = [(x(i), y(v)) for i, v in enumerate(values)]
            d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                mx = (x0 + x1) / 2
                d += f" C{mx:.1f},{y0:.1f} {mx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
            out.append(f"<path d='{d}' fill='none' stroke='{c}' stroke-width='3'/>")
            for (px, py), v in zip(pts, values):
                out.append(f"<circle cx='{px:.1f}' cy='{py:.1f}' r='5' fill='{c}'/>")
                out.append(f"<text x='{px:.1f}' y='{py - 12:.1f}' text-anchor='middle' fill='{text}' font-size='12'>{_num(v)}</text>")
        else:
            bw = span * 0.6 / len(series)
            for i, v in enumerate(values):
                bx = x(i) - span * 0.3 + k * bw
                out.append(f"<rect x='{bx:.1f}' y='{min(y(v), y(0)):.1f}' width='{bw:.1f}' height='{abs(y(0) - y(v)):.1f}' fill='{c}'/>")
                out.append(f"<text x='{bx + bw / 2:.1f}' y='{min(y(v), y(0)) - 6:.1f}' text-anchor='middle' fill='{text}' font-size='12'>{_num(v)}</text>")
    if len(series) > 1:
        out.append(f"<text x='{w / 2:.1f}' y='14' text-anchor='middle' fill='{text}' font-size='12'>{'  ·  '.join(e(s[0]) for s in series)}</text>")
    return "".join(out) + "</svg>"


def _num(v):
    return f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}".rstrip("0").rstrip(".")


def _table(table, w):
    rows = []
    for r, row in enumerate(table.rows):
        cells = []
        for cell in row.cells:
            run = next((rn for p in cell.text_frame.paragraphs for rn in p.runs), None)
            f = run.font if run else None
            style = [f"height:{row.height / EMU:.1f}px"]
            if f is not None:
                style += [f"font-size:{f.size.pt if f.size else 14}pt", f"color:{_rgb(f.color) or '#000'}", "font-weight:700" if f.bold else ""]
            border = cell._tc.tcPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}lnB") if cell._tc.tcPr is not None else None
            color = None
            if border is not None:
                clr = border.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr")
                color = "#" + clr.get("val") if clr is not None else None
            if color:
                style.append(f"border-bottom:{'1.5px' if r == 0 else '1px'} solid {color}")
            cells.append(f"<td style='{';'.join(s for s in style if s)}'>{e(cell.text)}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table class=t style='width:{w:.1f}px'>{''.join(rows)}</table>"


def deck_html(pptx_path):
    """A finished .pptx as one HTML page: each slide a 1280 by 720 page, every shape where the deck put it."""
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
    deck = Presentation(str(pptx_path))
    W, H = deck.slide_width / EMU, deck.slide_height / EMU
    slides = []
    for slide in deck.slides:
        bg = "#fff"
        try:
            bg = _rgb(slide.background.fill.fore_color) or bg
        except Exception:
            pass
        items = []
        for shape in slide.shapes:
            box = _box(shape)
            if shape.__class__.__name__ == "Connector":
                x1, y1, x2, y2 = shape.begin_x / EMU, shape.begin_y / EMU, shape.end_x / EMU, shape.end_y / EMU
                color, weight = _rgb(shape.line.color) or "#000", max(0.5, (shape.line.width or 9525) / 12700)
                length, angle = math.hypot(x2 - x1, y2 - y1), math.degrees(math.atan2(y2 - y1, x2 - x1))
                items.append(f"<div class=s style='left:{x1:.1f}px;top:{y1 - weight / 2:.1f}px;width:{length:.1f}px;height:0;"
                             f"border-top:{weight:.2f}pt solid {color};transform-origin:0 0;transform:rotate({angle:.2f}deg)'></div>")
            elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                blob = base64.b64encode(shape.image.blob).decode()
                cl, cr, ct, cb = shape.crop_left, shape.crop_right, shape.crop_top, shape.crop_bottom
                iw = shape.width / EMU / max(0.01, 1 - cl - cr)
                ih = shape.height / EMU / max(0.01, 1 - ct - cb)
                items.append(f"<div class=s style='{box}overflow:hidden'><img alt='' src='data:{shape.image.content_type};base64,{blob}' "
                             f"style='position:absolute;width:{iw:.1f}px;height:{ih:.1f}px;left:{-cl * iw:.1f}px;top:{-ct * ih:.1f}px'></div>")
            elif getattr(shape, "has_chart", False) and shape.has_chart:
                items.append(f"<div class=s style='{box}'>{_chart_svg(shape.chart, shape.width / EMU, shape.height / EMU)}</div>")
            elif getattr(shape, "has_table", False) and shape.has_table:
                items.append(f"<div class=s style='{box}'>{_table(shape.table, shape.width / EMU)}</div>")
            elif shape.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
                items.append(f"<div class=s style='{box}'>{_text(shape.text_frame)}</div>")
            elif shape.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE:
                fill, (line, weight) = _fill(shape), _line(shape)
                style = box + (f"background:{fill};" if fill else "") + (f"border:{weight:.2f}pt solid {line};box-sizing:border-box;" if line else "")
                small = min(shape.width, shape.height) / EMU
                kind = shape.auto_shape_type
                if kind == MSO_SHAPE.OVAL:
                    style += "border-radius:50%;"
                elif kind == MSO_SHAPE.ROUNDED_RECTANGLE:
                    adj = shape.adjustments[0] if len(shape.adjustments) else 0.16667
                    style += f"border-radius:{adj * small:.1f}px;"
                elif kind == MSO_SHAPE.ROUND_2_SAME_RECTANGLE:
                    adj = shape.adjustments[0] if len(shape.adjustments) else 0.16667
                    style += f"border-radius:{adj * small:.1f}px {adj * small:.1f}px 0 0;"
                inner = _text(shape.text_frame) if shape.has_text_frame and shape.text_frame.text.strip() else ""
                items.append(f"<div class=s style='{style}'>{inner}</div>")
        slides.append(f"<section class=slide style='background:{bg};--bg:{bg}'>{''.join(items)}</section>")
    css = (f"@page{{size:{W:.0f}px {H:.0f}px;margin:0}}*{{box-sizing:border-box}}html,body{{margin:0;padding:0;background:#777}}"
           f"body{{font-family:{FONTS};-webkit-font-smoothing:antialiased}}"
           f".slide{{position:relative;width:{W:.0f}px;height:{H:.0f}px;overflow:hidden;margin:0 auto 24px;break-after:page}}"
           f".s{{position:absolute}}.tf{{display:flex;flex-direction:column;height:100%;width:100%;overflow:visible}}"
           f".tf p{{white-space:pre-wrap;overflow-wrap:break-word}}.t{{border-collapse:collapse;table-layout:fixed}}"
           f".t td{{padding:0 10px 0 4px;vertical-align:middle}}"
           f"@media print{{body{{background:none}}.slide{{margin:0}}}}"
           f"@media screen and (max-width:1300px){{.slide{{zoom:calc(100vw / {W:.0f}px)}}}}")
    title = Path(pptx_path).stem.replace("-", " ")
    try:
        title = deck.core_properties.title or title
    except Exception:
        pass
    return _page(title, css, "".join(slides)), (W, H)


# -- documents ---------------------------------------------------------------------------------------------------------
def doc_html(spec):
    """A document in the same look as its Word file, as a printable page."""
    look = spec.get("look") or {}
    style = {"band": "editorial", "rule": "editorial", "classic": "editorial", "plain": "editorial"}.get(look.get("style"), look.get("style") or "editorial")
    accent = "#" + str(look.get("accent") or "111111")
    title, subtitle, meta = spec["title"], spec.get("subtitle") or "", spec.get("meta") or []

    def words(section, numbered=None):
        out, count = [], 0
        for text in section["paragraphs"]:
            count += 1
            out.append(f"<p>{f'<b>{numbered}.{count}</b>&ensp;' if numbered else ''}{e(text)}</p>")
        if section["bullets"]:
            if numbered:
                for text in section["bullets"]:
                    count += 1
                    out.append(f"<p><b>{numbered}.{count}</b>&ensp;{e(text)}</p>")
            else:
                out.append("<ul>" + "".join(f"<li>{e(b)}</li>" for b in section["bullets"]) + "</ul>")
        if section.get("table"):
            rows = section["table"]
            out.append("<table class=data>" + "".join("<tr>" + "".join(f"<{'th' if r == 0 else 'td'}>{e(c)}</{'th' if r == 0 else 'td'}>" for c in row) + "</tr>"
                                                    for r, row in enumerate(rows)) + "</table>")
        return "".join(out)
    body = []
    if style in {"editorial", "letter"}:
        if subtitle and style == "editorial":
            body.append(f"<p class=kicker>{e(subtitle)}</p>")
        body.append(f"<h1 class='{style}'>{e(title)}</h1>")
        if subtitle and style == "letter":
            body.append(f"<p class=sub>{e(subtitle)}</p>")
        body.append("<hr class=rule>")
        n = 0
        for s in spec["sections"]:
            if s["heading"]:
                n += 1
                if style == "editorial":
                    body.append(f"<p class=num>{n:02d}</p>")
                body.append(f"<h2>{e(s['heading'])}</h2>")
            body.append(words(s))
    elif style in {"columns", "contract"}:
        if style == "contract":
            brand = meta[0][1].split(",")[0] if meta else ""
            cover = [f"<p class=brand>{e(brand)}</p>" if brand else "", f"<h1 class=cover>{e(title)}</h1><hr class=rule>"]
            pairs = meta[:2] or ([("Prepared by", subtitle)] if subtitle else [])
            if pairs:
                cover.append("<div class=pairs>" + "".join(f"<div><b>{e(k.upper().rstrip(':'))}:</b><br>{'<br>'.join(e(v.strip().upper()) for v in val.split(',') if v.strip())}</div>"
                                                         for k, val in pairs) + "</div>")
            body.append(f"<section class=coverpage>{''.join(cover)}</section>")
        else:
            body.append(f"<h1 class=cond>{e(title)}</h1>" + (f"<p class=sub>{e(subtitle)}</p>" if subtitle else "") + "<hr class=rule>")
        body.append("<div class=rows>" + "".join(f"<div class=row><h2 class=cond>{e(s['heading'])}</h2><div>{words(s)}</div></div>" for s in spec["sections"]) + "</div>")
    else:   # agreement
        head = "".join(f"<div><b>{e(k.upper())}</b><br>{e(v.upper())}</div>" for k, v in meta[:3])
        side = (f"<p>{e(subtitle.upper())}</p>" if subtitle else "") + "".join(
            f"<p><b>{e(k.upper())}</b><br>{'<br>'.join(e(x.strip().upper()) for x in v.split(',') if x.strip())}</p>" for k, v in meta[3:6])
        n, clauses = 0, []
        for s in spec["sections"]:
            if s["heading"]:
                n += 1
                clauses.append(f"<h2 class=clause>{n}. {e(s['heading'].upper())}</h2>")
            clauses.append(words(s, n if s["heading"] else None))
        body.append(f"<div class=agreehead><div>● ●</div>{head}</div><h1 class=agree>{e(title)}</h1>"
                    f"<div class=agreebody><aside>{side}</aside><div class=justify>{''.join(clauses)}</div></div>")
    css = (f"@page{{size:Letter;margin:22mm 20mm}}*{{box-sizing:border-box}}body{{font:10.5pt/1.5 {FONTS};color:#111;margin:0 auto;max-width:760px;"
           f"padding:24px;-webkit-font-smoothing:antialiased}}@media print{{body{{padding:0;max-width:none}}}}"
           f"h1{{font-size:34pt;line-height:1;letter-spacing:-.02em;margin:0 0 12pt}}h1.letter{{font-size:22pt}}"
           f"h2{{font-size:15pt;margin:0 0 6pt;letter-spacing:-.01em}}p{{margin:0 0 7pt}}ul{{padding-left:16pt;margin:0 0 8pt}}li{{margin:2pt 0}}"
           f".kicker{{font-size:7.5pt;letter-spacing:.08em;text-transform:uppercase;color:#6b6b6b;margin-bottom:18pt}}.sub{{color:#6b6b6b;font-size:10pt}}"
           f".num{{font-size:7.5pt;font-weight:700;color:{accent};margin:14pt 0 0;letter-spacing:.06em}}hr.rule{{border:0;border-top:1.2pt solid #111;margin:6pt 0 16pt}}"
           f".cond{{font-family:{CONDENSED};text-transform:uppercase;font-weight:700;font-stretch:condensed}}h1.cond{{font-size:40pt}}"
           f".rows .row{{display:grid;grid-template-columns:2.05in 1fr;border-top:1pt solid #111;padding:12pt 0 8pt;break-inside:avoid}}"
           f".rows h2{{font-size:19pt;line-height:1;margin:0}}.rows .row>div{{font-size:9.5pt}}.rows ul{{list-style:'—  '}}"
           f".coverpage{{height:9.2in;display:flex;flex-direction:column;justify-content:flex-end;break-after:page;position:relative}}"
           f".brand{{position:absolute;top:0;right:0;font-family:{CONDENSED};font-weight:700;text-transform:uppercase;font-size:13pt}}"
           f"h1.cover{{font-family:{CONDENSED};text-transform:uppercase;font-size:54pt;line-height:.88;font-weight:700;margin:0 0 18pt}}"
           f".pairs{{display:grid;grid-template-columns:1fr 1fr;font:8.5pt/1.4 {TYPEWRITER};margin-bottom:.4in}}"
           f".agreehead{{display:grid;grid-template-columns:1.2fr 1fr 1fr 1fr;font-size:7pt;letter-spacing:.03em;margin-bottom:40pt}}"
           f"h1.agree{{font-weight:400;text-transform:uppercase;font-size:30pt;letter-spacing:-.01em;margin-bottom:30pt}}"
           f".agreebody{{display:grid;grid-template-columns:1.75in 1fr;gap:12pt}}aside{{font-size:7.5pt;letter-spacing:.03em}}"
           f".justify{{text-align:justify;font-size:9.5pt}}h2.clause{{font-size:10pt;margin:16pt 0 8pt}}h2.clause:first-child{{margin-top:0}}"
           f"table.data{{border-collapse:collapse;width:100%;margin:4pt 0 10pt;font-size:9.5pt}}table.data th{{text-align:left;font-size:7.5pt;"
           f"letter-spacing:.06em;text-transform:uppercase;color:#6b6b6b;border-bottom:1.2pt solid #111;padding:4pt 6pt 4pt 0}}"
           f"table.data td{{border-bottom:.6pt solid #d6d6d6;padding:5pt 6pt 5pt 0}}"
           f"@media (max-width:640px){{.rows .row,.agreebody{{grid-template-columns:1fr}}.agreehead{{grid-template-columns:1fr 1fr}}h1{{font-size:28pt}}}}")
    return _page(title, css, "".join(body))


# -- spreadsheets ------------------------------------------------------------------------------------------------------
def sheet_values(spec):
    """The rows as a spreadsheet shows them: every calculated column worked out, and the total row."""
    columns = spec["columns"]
    shown, sums = [], {}
    for values in spec["rows"]:
        entered, known, row = iter(values), {}, []
        for c, col in enumerate(columns):
            if col["formula"]:
                try:
                    v = float(eval(re.sub(r"\{([^{}]+)\}", lambda m: repr(float(known.get(m.group(1).strip().lower()) or 0)), col["formula"]), {"__builtins__": {}}))
                except (ZeroDivisionError, ValueError, TypeError, SyntaxError):
                    v = None
            else:
                v = next(entered, None)
            known[col["name"].lower()] = v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0
            if col["type"] in {"money", "number"} and col["sum"] and isinstance(v, (int, float)):
                sums[c] = sums.get(c, 0.0) + float(v)
            row.append(v)
        shown.append(row)
    total = None
    if spec.get("total"):
        total = [("Total" if c == 0 and col["type"] == "text" else sums.get(c) if col["type"] in {"money", "number"} and col["sum"] else "")
                 for c, col in enumerate(columns)]
    return shown, total


def _cell(value, kind):
    if value is None or value == "":
        return ""
    if kind == "check":
        return "✓" if str(value).strip().lower() in {"yes", "y", "true", "1", "x", "✓"} else ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if kind == "money":
            return f"−{abs(value):,.2f}" if value < 0 else f"{value:,.2f}"
        if kind == "percent":
            return f"{value * 100:.0f}%" if abs(value) <= 1.5 else f"{value:.0f}%"
        return _num(value)
    return e(str(value))


def sheet_html(spec):
    columns = spec["columns"]
    rows, total = sheet_values(spec)
    right = lambda col: col["type"] in {"money", "number", "percent"}
    head = "".join(f"<th class='{'r' if right(c) else ''}'>{e(c['name'])}</th>" for c in columns)
    body = "".join("<tr>" + "".join(f"<td class='{'r' if right(c) else ''}{' neg' if isinstance(v, (int, float)) and not isinstance(v, bool) and v < 0 and c['type'] == 'money' else ''}'>"
                                    f"{_cell(v, c['type'])}</td>" for v, c in zip(row, columns)) + "</tr>" for row in rows)
    foot = ("<tr class=total>" + "".join(f"<td class='{'r' if right(c) else ''}'>{_cell(v, c['type']) if v != 'Total' else 'Total'}</td>"
                                         for v, c in zip(total, columns)) + "</tr>") if total else ""
    chart = ""
    if spec.get("chart"):
        labels = [str(r[spec["chart"]["labels"]]) for r in rows]
        values = [float(r[spec["chart"]["values"]] or 0) if isinstance(r[spec["chart"]["values"]], (int, float)) else 0 for r in rows]
        chart = _sheet_chart(spec["chart"]["type"], labels, values, "#" + str((spec.get("look") or {}).get("accent") or "111111"),
                             columns[spec["chart"]["values"]]["name"])
    notes = "".join(f"<p class=note>{e(n)}</p>" for n in spec.get("notes") or [])
    css = (f"@page{{size:Letter landscape;margin:16mm}}body{{font:10.5pt/1.4 {FONTS};color:#111;margin:0 auto;max-width:1100px;padding:24px;"
           f"-webkit-font-smoothing:antialiased}}@media print{{body{{padding:0}}}}h1{{font-size:24pt;letter-spacing:-.02em;margin:0 0 2pt}}"
           f".sub{{color:#7a7a7a;font-size:10pt;margin:0 0 18pt}}.wrap{{overflow-x:auto}}table{{border-collapse:collapse;min-width:100%}}"
           f"th{{font-size:8.5pt;font-weight:700;color:#7a7a7a;text-align:left;border-bottom:1.5pt solid #111;padding:6pt 10pt 6pt 0;white-space:nowrap}}"
           f"td{{border-bottom:.6pt solid #e3e3e3;padding:6pt 10pt 6pt 0;white-space:nowrap}}.r{{text-align:right}}.neg{{color:#c8361f}}"
           f"tr.total td{{border-top:1.5pt solid #111;border-bottom:0;font-weight:700;font-size:12pt}}.note{{color:#7a7a7a;font-size:9pt;margin:4pt 0}}"
           f".chart{{margin:22pt 0 8pt;max-width:640px}}")
    body = (f"<h1>{e(spec['title'])}</h1><p class=sub>{e(spec.get('subtitle') or '')}</p><div class=wrap><table><thead><tr>{head}</tr></thead>"
            f"<tbody>{body}{foot}</tbody></table></div>{notes}{chart}")
    return _page(spec["title"], css, body)


def _sheet_chart(kind, labels, values, accent, name):
    w, h = 640, 300
    out = [f"<svg class=chart xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' font-family=\"{FONTS}\" font-size='12'>"
           f"<text x='0' y='14' font-weight='700' fill='#111'>{e(name)}</text>"]
    if kind == "pie":
        shades = [accent, "#111111", "#5c5c5c", "#8c8c8c", "#b5b5b5", "#d6d6d6", "#ebebeb"]
        total = sum(values) or 1
        cx, cy, r, start = 140, 160, 110, -math.pi / 2
        for i, (label, v) in enumerate(zip(labels, values)):
            end = start + 2 * math.pi * v / total
            large = 1 if end - start > math.pi else 0
            out.append(f"<path d='M{cx},{cy} L{cx + r * math.cos(start):.1f},{cy + r * math.sin(start):.1f} A{r},{r} 0 {large} 1 "
                       f"{cx + r * math.cos(end):.1f},{cy + r * math.sin(end):.1f} Z' fill='{shades[i % len(shades)]}' stroke='white' stroke-width='2'/>")
            out.append(f"<rect x='300' y='{40 + i * 22}' width='12' height='12' fill='{shades[i % len(shades)]}'/>"
                       f"<text x='320' y='{50 + i * 22}' fill='#111'>{e(label)}  {round(100 * v / total)}%</text>")
            start = end
    else:
        hi, lo = max(values + [0]) or 1, min(values + [0])
        n = max(1, len(values))
        span = (w - 20) / n
        y = lambda v: 30 + (h - 70) * (1 - (v - lo) / ((hi - lo) or 1))
        pts = []
        for i, (label, v) in enumerate(zip(labels, values)):
            x = 10 + span * (i + 0.5)
            out.append(f"<text x='{x:.1f}' y='{h - 8}' text-anchor='middle' fill='#7a7a7a' font-size='11'>{e(label[:14])}</text>")
            if kind == "bar":
                out.append(f"<rect x='{x - span * 0.3:.1f}' y='{min(y(v), y(0)):.1f}' width='{span * 0.6:.1f}' height='{abs(y(0) - y(v)):.1f}' fill='{accent}'/>")
            pts.append((x, y(v)))
            out.append(f"<text x='{x:.1f}' y='{y(v) - 6:.1f}' text-anchor='middle' fill='#111' font-size='11'>{_num(v)}</text>")
        if kind == "line" and pts:
            out.append(f"<polyline points='{' '.join(f'{a:.1f},{b:.1f}' for a, b in pts)}' fill='none' stroke='{accent}' stroke-width='3'/>")
    return "".join(out) + "</svg>"


# -- one call for the studios ----------------------------------------------------------------------------------------
def alongside(kind, made, spec=None):
    """Write `made`'s PDF and HTML beside it. kind is deck, doc or sheet; spec is the validated spec (doc and sheet).
    Returns the paths written (an empty list when there's no browser to print with)."""
    made = Path(made)
    page_path, pdf_path = made.with_suffix(".html"), made.with_suffix(".pdf")
    if kind == "deck":
        page, (w, h) = deck_html(made)
        size = {"width": w, "height": h}
    elif kind == "doc":
        page, size = doc_html(spec), {}
    else:
        page, size = sheet_html(spec), {}
    page_path.write_text(page, encoding="utf-8")
    written = [page_path]
    if kind == "sheet":
        ok = to_pdf(page, pdf_path, paper="Letter")
    else:
        ok = to_pdf(page, pdf_path, **size)
    if ok:
        written.insert(0, pdf_path)
    return written
