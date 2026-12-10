"""Build real, good-looking .xlsx spreadsheets from a small spec.

The content is rows of plain values; this module owns the look (a title band, a styled header, banded rows, number
formats, widths, a frozen header) and the arithmetic: a calculated column is a real Excel formula on every row, and the
total row is real SUM formulas, so changing a number in Excel or Numbers recalculates. Nothing is typed in as a number
that should be a formula.

    spec = {"title": "Monthly budget", "subtitle": "June", "look": {"accent": "0B6E99"},
            "columns": [{"name": "Item", "type": "text"}, {"name": "Planned", "type": "money"}, {"name": "Actual", "type": "money"},
                        {"name": "Difference", "type": "money", "formula": "{Actual}-{Planned}"}],
            "rows": [["Rent", 1200, 1200], ["Groceries", 400, 465]],     # values for the columns that aren't formulas
            "total": True, "chart": {"type": "bar", "labels": "Item", "values": "Actual"}}
"""
from __future__ import annotations

import re
from pathlib import Path

TYPES = ("text", "money", "number", "percent", "date", "check")
FORMATS = {"money": '#,##0.00;[Red]-#,##0.00', "number": "#,##0.##", "percent": "0%", "date": "mmm d, yyyy"}
CHARTS = ("bar", "line", "pie")
MAX_ROWS, MAX_COLS = 500, 14
DANGEROUS = re.compile(r"^[=+\-@\t\r]")   # a cell that a spreadsheet would run as a formula


def _text(value, limit=200):
    return " ".join(str(value if value is not None else "").split())[:limit]


def _safe(value):
    """Text a spreadsheet will show, never run: something that starts like a formula gets an apostrophe in front."""
    value = _text(value, 500)
    return "'" + value if DANGEROUS.match(value) and not re.fullmatch(r"-?\d+(?:\.\d+)?", value) else value


def _number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if value == value and abs(value) < 1e15 else None
    s = str(value or "").strip().replace(",", "").replace("$", "")
    pct = s.endswith("%")
    try:
        n = float(s.rstrip("%"))
    except ValueError:
        return None
    return n / 100 if pct else n


def validate_sheet(spec):
    """Check the whole spec before any file is written. A formula may use only its own row's columns, numbers and + - * / ( )."""
    if not isinstance(spec, dict):
        raise ValueError("A spreadsheet needs a title, columns and rows.")
    title = _text(spec.get("title"), 120)
    if not title:
        raise ValueError("The spreadsheet needs a title.")
    columns = []
    for raw in (spec.get("columns") or [])[:MAX_COLS]:
        raw = raw if isinstance(raw, dict) else {"name": raw}
        name = _text(raw.get("name"), 40)
        if not name or name.lower() in {c["name"].lower() for c in columns}:
            continue
        kind = raw.get("type") if raw.get("type") in TYPES else "text"
        formula = _text(raw.get("formula"), 200).lstrip("=")
        columns.append({"name": name, "type": kind if not formula or kind != "text" else "number", "formula": formula, "sum": raw.get("sum") is not False})
    if len(columns) < 2:
        raise ValueError("A spreadsheet needs at least two columns.")
    names = {c["name"].lower(): i for i, c in enumerate(columns)}
    for c in columns:
        if not c["formula"]:
            continue
        refs = re.findall(r"\{([^{}]+)\}", c["formula"])
        rest = re.sub(r"\{[^{}]+\}", "", c["formula"])
        if not refs or not re.fullmatch(r"[\d\s.+\-*/()]*", rest) or any(r.strip().lower() not in names for r in refs) \
                or any(columns[names[r.strip().lower()]]["type"] in {"text", "date", "check"} for r in refs) or c["name"].lower() in {r.strip().lower() for r in refs}:
            raise ValueError(f"The formula for {c['name']} can only add, subtract, multiply or divide other number columns in its row.")
    # A price for one of something isn't added up: in "{Quantity}*{Rate}" the rate's column gets no total (16 hours make
    # sense as a sum, $290 of hourly rates doesn't).
    for c in columns:
        for a, b in re.findall(r"\{([^{}]+)\}\s*\*\s*\{([^{}]+)\}", c["formula"]):
            pair = [columns[names[x.strip().lower()]] for x in (a, b)]
            if {pair[0]["type"], pair[1]["type"]} == {"money", "number"}:
                next(x for x in pair if x["type"] == "money")["sum"] = False
    entered = [c for c in columns if not c["formula"]]
    rows = []
    for raw in (spec.get("rows") or [])[:MAX_ROWS]:
        if isinstance(raw, dict):
            raw = [raw.get(c["name"]) for c in entered]
        if not isinstance(raw, (list, tuple)):
            continue
        row = []
        for c, value in zip(entered, list(raw) + [None] * len(entered)):
            if c["type"] in {"money", "number", "percent"}:
                n = _number(value)
                row.append(n if n is not None else (None if value in (None, "") else _safe(value)))
            elif c["type"] == "check":
                row.append("✓" if value in (True, "✓", "x", "X", "yes", "Yes", "done", "Done", 1) else "")
            else:
                row.append(_safe(value))
        if any(v not in (None, "") for v in row):
            rows.append(row)
    if not rows:
        raise ValueError("The spreadsheet needs at least one row.")
    look = spec.get("look") if isinstance(spec.get("look"), dict) else {}
    color = lambda key, fallback: (str(look.get(key) or "").lstrip("#").upper() if re.fullmatch(r"#?[0-9a-fA-F]{6}", str(look.get(key) or "")) else fallback)
    chart = spec.get("chart") if isinstance(spec.get("chart"), dict) else None
    if chart:
        labels, values = names.get(_text(chart.get("labels")).lower()), names.get(_text(chart.get("values")).lower())
        ok = chart.get("type") in CHARTS and labels is not None and values is not None and columns[values]["type"] in {"money", "number", "percent"}
        chart = {"type": chart["type"], "labels": labels, "values": values} if ok else None
    summable = any(c["type"] in {"money", "number"} and c["sum"] for c in columns)
    return {"title": title, "subtitle": _text(spec.get("subtitle"), 200), "columns": columns, "rows": rows, "total": bool(spec.get("total")) and summable,
            "chart": chart, "notes": [_text(n, 300) for n in (spec.get("notes") or [])[:6] if _text(n)],
            "look": {"accent": color("accent", "1F2937"), "soft": color("soft", "F3F4F6"), "ink": color("ink", "111827"), "font": _text(look.get("font"), 40) or "Helvetica Neue"}}


def build_sheet(spec, path):
    """Render a validated spec to `path`. Returns (rows, formulas written)."""
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, PieChart, Reference
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    spec = validate_sheet(spec)
    look, columns, rows = spec["look"], spec["columns"], spec["rows"]
    book = Workbook()
    sheet = book.active
    sheet.title = re.sub(r"[\[\]:*?/\\]", " ", spec["title"])[:31] or "Sheet"
    sheet.sheet_view.showGridLines = False
    width = len(columns)
    last = get_column_letter(width)
    font = look["font"]

    # Dec 10, the owner's references: a plain page. A big tight title in ink, the subtitle small and grey, a dark rule
    # under the column names, light rules between rows, no coloured band and no stripes.
    ink, muted = "111111", "7A7A7A"
    sheet.merge_cells(f"A1:{last}1")
    sheet["A1"] = spec["title"]
    sheet["A1"].font = Font(name=font, size=24, bold=True, color=ink)
    sheet["A1"].alignment = Alignment(vertical="bottom")
    sheet.row_dimensions[1].height = 40
    sheet.merge_cells(f"A2:{last}2")
    sheet["A2"] = spec["subtitle"]
    sheet["A2"].font = Font(name=font, size=10, color=muted)
    sheet["A2"].alignment = Alignment(vertical="top")
    sheet.row_dimensions[2].height = 20
    sheet.row_dimensions[3].height = 14

    head, first = 4, 5
    thin = Side(style="thin", color="E3E3E3")
    for c, col in enumerate(columns, 1):
        cell = sheet.cell(row=head, column=c, value=col["name"])
        cell.font = Font(name=font, size=9, bold=True, color=muted)
        cell.border = Border(bottom=Side(style="medium", color=ink))
        cell.alignment = Alignment(horizontal="left" if col["type"] in {"text", "date"} else "center" if col["type"] == "check" else "right", vertical="center")
    sheet.row_dimensions[head].height = 24

    letter = {col["name"].lower(): get_column_letter(i) for i, col in enumerate(columns, 1)}
    formulas = 0
    # Dec 10, found by opening the files in macOS's own previewer: a formula with no result stored beside it shows as 0
    # anywhere that doesn't calculate (Quick Look, a mail attachment, the iPhone's Files), so an emailed invoice read
    # $0.00. Each result is worked out here with the same arithmetic and stored with its formula; Excel and Numbers
    # still calculate it again when the file opens.
    results, sums = {}, {}
    for r, values in enumerate(rows):
        row, entered = first + r, iter(values)
        known = {}
        for c, col in enumerate(columns, 1):
            cell = sheet.cell(row=row, column=c)
            if col["formula"]:
                cell.value = "=" + re.sub(r"\{([^{}]+)\}", lambda m: f"{letter[m.group(1).strip().lower()]}{row}", col["formula"])
                formulas += 1
                try:
                    worked = eval(re.sub(r"\{([^{}]+)\}", lambda m: repr(float(known.get(m.group(1).strip().lower()) or 0)), col["formula"]), {"__builtins__": {}})
                    results[cell.coordinate] = known[col["name"].lower()] = float(worked)
                except (ZeroDivisionError, ValueError, TypeError, SyntaxError):
                    pass        # Excel shows its own #DIV/0! there
            else:
                cell.value = next(entered, None)
                known[col["name"].lower()] = cell.value if isinstance(cell.value, (int, float)) and not isinstance(cell.value, bool) else 0
            if col["type"] in {"money", "number"} and col["sum"]:
                sums[c] = sums.get(c, 0.0) + float(known.get(col["name"].lower()) or 0)
            cell.font = Font(name=font, size=11, color=ink)
            cell.border = Border(bottom=thin)
            if col["type"] in FORMATS:
                cell.number_format = FORMATS[col["type"]]
            cell.alignment = Alignment(horizontal="left" if col["type"] in {"text", "date"} else "center" if col["type"] == "check" else "right", vertical="center")
            sheet.row_dimensions[row].height = 22
    end = first + len(rows) - 1

    if spec["total"]:
        row = end + 1
        for c, col in enumerate(columns, 1):
            cell = sheet.cell(row=row, column=c)
            if c == 1 and col["type"] == "text":
                cell.value = "Total"
            elif col["type"] in {"money", "number"} and col["sum"]:
                cell.value = f"=SUM({get_column_letter(c)}{first}:{get_column_letter(c)}{end})"
                results[cell.coordinate] = sums.get(c, 0.0)
                cell.number_format = FORMATS[col["type"]]
                cell.alignment = Alignment(horizontal="right")
                formulas += 1
            cell.font = Font(name=font, size=13, bold=True, color=ink)
            cell.border = Border(top=Side(style="medium", color=ink))
        sheet.row_dimensions[row].height = 28

    for c, col in enumerate(columns, 1):
        longest = max([len(col["name"])] + [len(str(v)) for row in rows for v in [row[min(c - 1, len(row) - 1)]] if not col["formula"] and v is not None][:200])
        sheet.column_dimensions[get_column_letter(c)].width = max(12 if col["type"] != "check" else 8, min(46, longest + 4))
    sheet.freeze_panes = sheet.cell(row=first, column=1)
    sheet.auto_filter.ref = f"A{head}:{last}{end}"
    sheet.page_setup.orientation = "landscape" if width > 5 or spec["chart"] else "portrait"
    sheet.sheet_properties.pageSetUpPr.fitToPage = True     # prints one page wide, chart and all, however long it runs
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
    sheet.print_title_rows = f"{head}:{head}"

    note_row = end + (3 if spec["total"] else 2)
    for i, note in enumerate(spec["notes"]):
        cell = sheet.cell(row=note_row + i, column=1, value=note)
        cell.font = Font(name=font, size=9, color=muted)

    if spec["chart"]:
        kind = spec["chart"]["type"]
        chart = {"bar": BarChart, "line": LineChart, "pie": PieChart}[kind]()
        chart.title = columns[spec["chart"]["values"]]["name"]
        data = Reference(sheet, min_col=spec["chart"]["values"] + 1, min_row=head, max_row=end)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(Reference(sheet, min_col=spec["chart"]["labels"] + 1, min_row=first, max_row=end))
        chart.height, chart.width = 8, 14
        try:     # no box round the chart: it sits on the page like the table does
            from openpyxl.chart.shapes import GraphicalProperties
            from openpyxl.drawing.line import LineProperties
            chart.graphical_properties = GraphicalProperties(ln=LineProperties(noFill=True))
        except Exception:
            pass
        if kind == "pie":
            # The look's own tones, darkest first, instead of Excel's rainbow.
            from openpyxl.chart.series import DataPoint
            shades = [look["accent"], "111111", "5C5C5C", "8C8C8C", "B5B5B5", "D6D6D6", "EBEBEB"]
            for i in range(len(rows)):
                point = DataPoint(idx=i)
                point.graphicalProperties.solidFill = shades[i % len(shades)]
                point.graphicalProperties.line.solidFill = "FFFFFF"
                chart.series[0].dPt.append(point)
        if kind != "pie":
            chart.legend = None
            try:
                chart.series[0].graphicalProperties.solidFill = look["accent"]
                chart.series[0].graphicalProperties.line.solidFill = look["accent"]
            except Exception:
                pass
        sheet.add_chart(chart, f"{get_column_letter(width + 2)}{head}")

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".partial.xlsx")
    book.save(str(temporary))
    _store_results(temporary, results)
    temporary.replace(target)
    return len(rows), formulas


def _store_results(path, results):
    """Put each formula's worked-out result into the file beside the formula (openpyxl writes the formula alone)."""
    import zipfile
    if not results:
        return
    with zipfile.ZipFile(path) as zin:
        items = [(info, zin.read(info.filename)) for info in zin.infolist()]
    name = "xl/worksheets/sheet1.xml"

    def fill(match):
        value = results.get(match.group(1))
        if value is None:
            return match.group(0)
        shown = repr(round(value, 10)).rstrip("0").rstrip(".") if value != int(value) else str(int(value))
        return f'<c r="{match.group(1)}"{match.group(2)}><f>{match.group(3)}</f><v>{shown}</v></c>'
    out = path.with_suffix(".values.xlsx")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info, data in items:
            if info.filename == name:
                data = re.sub(r'<c r="([A-Z]+\d+)"([^>]*)><f>([^<]*)</f><v\s*/?>(?:</v>)?</c>', fill, data.decode("utf-8")).encode("utf-8")
            zout.writestr(info, data)
    out.replace(path)
