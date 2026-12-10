"""Luma's template library (Dec 10): over a hundred different starting points for decks, documents and spreadsheets,
each one built into a real file here and opened again the way PowerPoint, Word or Excel would; every spreadsheet formula
worked out a second way; the template picked from what someone asks for; and the agents using them, with a brain and
with none. Pictures are found only when the owner has them on, from one host, under licenses anyone may use."""
import io
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path

import template_lines as L
import work_fakes
from luma.skills import decks, documents, pictures, sheets
from luma.skills import templates as T
from luma.work import engine as E
from luma.work.engine import Engine, detect
from luma.work.projects import Projects

TOOL = {"deck": "deck", "doc": "document", "sheet": "spreadsheet"}


def build(t, folder, title=""):
    spec = T.starter(t, title)
    if t["kind"] == "deck":
        path = folder / f"{t['id']}.pptx"
        decks.build_deck(spec, path)
    elif t["kind"] == "doc":
        path = folder / f"{t['id']}.docx"
        documents.build_docx(documents.validate_doc(spec), path)
    else:
        path = folder / f"{t['id']}.xlsx"
        sheets.build_sheet(spec, path)
    return path


class TheLibrary(unittest.TestCase):
    def test_over_a_hundred_templates_each_its_own(self):
        every = T.all_templates()
        self.assertGreaterEqual(len(every), 100)
        for kind in T.KINDS:
            self.assertGreaterEqual(len(T.all_templates(kind)), 30, kind)
            self.assertIsNotNone(T.get(kind, T.PLAIN[kind]))
        self.assertEqual(len({(t["kind"], t["id"]) for t in every}), len(every))
        self.assertEqual(len({(t["kind"], t["name"]) for t in every}), len(every))
        # different in what they hold, not only in colour: no two share a skeleton
        shape = lambda t: (json.dumps([[s["layout"], s.get("title")] for s in t["slides"]]) if t["kind"] == "deck" else
                           json.dumps([s["heading"] or s["paragraphs"] for s in t["sections"]]) if t["kind"] == "doc" else json.dumps(t["columns"]))
        self.assertEqual(len({(t["kind"], shape(t)) for t in every}), len(every))
        self.assertGreaterEqual(len({t["look"] for t in every}), 10)
        for t in every:
            self.assertTrue(t["words"], t["id"])

    def test_every_deck_builds_and_opens_in_powerpoint(self):
        from pptx import Presentation
        with tempfile.TemporaryDirectory() as root:
            for t in T.all_templates("deck"):
                with self.subTest(t["id"]):
                    slides = list(Presentation(str(build(t, Path(root), "Coffee cart"))).slides)
                    self.assertEqual(len(slides), len(t["slides"]))
                    self.assertGreaterEqual(len(slides), 6)
                    words = " ".join(shape.text_frame.text for slide in slides for shape in slide.shapes if shape.has_text_frame)
                    self.assertIn("Coffee cart", words)
                    self.assertNotRegex(words, r"(?i)lorem ipsum|\[(?:insert|todo|tbd)")

    def test_every_document_builds_and_opens_in_word(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as root:
            for t in T.all_templates("doc"):
                with self.subTest(t["id"]):
                    doc = Document(str(build(t, Path(root), "Kitchen remodel")))
                    text = "\n".join(p.text for p in documents.every_paragraph(doc))
                    self.assertIn("Kitchen remodel", text)
                    self.assertGreaterEqual(len(text.split()), 30)
                    # Every section is a real Word heading, and every section's table a real table with its own header
                    # row (the looks lay pages out with tables too, so they're found by what's in them, not counted).
                    heads = [p.text for p in documents.every_paragraph(doc) if p.style.name.startswith("Heading")]
                    for s in t["sections"]:
                        if s["heading"]:
                            self.assertTrue(any(s["heading"] in h for h in heads), s["heading"])
                        if s["table"]:
                            self.assertTrue(any([c.text for c in tb.rows[0].cells] == s["table"][0] for tb in documents.every_table(doc)), s["table"][0])

    def test_every_spreadsheet_builds_and_every_formula_is_right(self):
        from openpyxl import load_workbook
        from openpyxl.utils import column_index_from_string
        with tempfile.TemporaryDirectory() as root:
            for t in T.all_templates("sheet"):
                with self.subTest(t["id"]):
                    sheet = load_workbook(str(build(t, Path(root)))).worksheets[0]
                    names = [c["name"] for c in t["columns"]]
                    self.assertEqual([c.value for c in sheet[4]][:len(names)], names)
                    spec = sheets.validate_sheet(T.starter(t))

                    def value(ref):   # what Excel would show in a cell, worked out here
                        cell = sheet[ref].value
                        if isinstance(cell, str) and cell.startswith("="):
                            self.assertRegex(cell, r"^=[A-Z0-9+\-*/(). ]+$", "only this row's cells and arithmetic")
                            return eval(re.sub(r"[A-Z]+\d+", lambda m: repr(float(value(m.group(0)) or 0)), cell[1:]), {"__builtins__": {}})
                        return cell
                    for r, row in enumerate(spec["rows"]):
                        entered = dict(zip([c["name"] for c in spec["columns"] if not c["formula"]], row))
                        for c, col in enumerate(spec["columns"], 1):
                            if not col["formula"]:
                                continue
                            cell = sheet.cell(row=5 + r, column=c)
                            self.assertEqual(int(re.findall(r"\d+", cell.value)[0]), 5 + r, "a formula points at its own row")
                            want = eval(re.sub(r"\{([^{}]+)\}", lambda m: repr(float(entered[next(n for n in entered if n.lower() == m.group(1).strip().lower())] or 0)),
                                               col["formula"]), {"__builtins__": {}})
                            self.assertAlmostEqual(value(cell.coordinate), want, places=6)
                            entered[col["name"]] = want     # a later column may use this one (net pay from gross pay)
                    if spec["total"]:
                        last = 5 + len(spec["rows"])
                        sums = [c.value for c in sheet[last] if isinstance(c.value, str) and c.value.startswith("=SUM(")]
                        self.assertTrue(sums)
                        for formula in sums:
                            col, top, col2, bottom = re.fullmatch(r"=SUM\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)", formula).groups()
                            self.assertEqual((col, int(top), int(bottom)), (col2, 5, last - 1))
                            self.assertIn(spec["columns"][column_index_from_string(col) - 1]["type"], {"money", "number"})
                    self.assertEqual(sheet.freeze_panes, "A5")

    def test_every_result_is_stored_beside_its_formula(self):
        # Found by opening the files in macOS's own previewer: a formula with no stored result shows as 0 wherever
        # nothing calculates (Quick Look, a mail attachment), so an invoice previewed as $0.00.
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as root:
            for t in T.all_templates("sheet"):
                with self.subTest(t["id"]):
                    path = build(t, Path(root))
                    formulas, shown = load_workbook(str(path)).worksheets[0], load_workbook(str(path), data_only=True).worksheets[0]
                    for row in formulas.iter_rows():
                        for cell in row:
                            if isinstance(cell.value, str) and cell.value.startswith("="):
                                self.assertIsInstance(shown[cell.coordinate].value, (int, float), cell.coordinate)
        with tempfile.TemporaryDirectory() as root:
            sheet = load_workbook(str(build(T.get("sheet", "invoice"), Path(root))), data_only=True).worksheets[0]
            self.assertEqual([sheet["D5"].value, sheet["D8"].value], [900, 1265])

    def test_a_price_for_one_and_a_day_of_the_month_are_never_added_up(self):
        # Seen in the first invoice built: the total row said the hourly rates came to $290.
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as root:
            row = lambda ident: [c.value for c in load_workbook(str(build(T.get("sheet", ident), Path(root)))).worksheets[0][5 + len(T.get("sheet", ident)["rows"])]]
            self.assertEqual(row("invoice"), ["Total", "=SUM(B5:B7)", None, "=SUM(D5:D7)"])                 # hours add up, rates don't
            self.assertEqual(row("bill-tracker")[:3], ["Total", None, "=SUM(C5:C9)"])                        # the day a bill is due doesn't
            self.assertEqual(row("car-log")[1], None)                                                        # nor the miles on the clock
            self.assertEqual(row("monthly-budget")[2:], ["=SUM(C5:C11)", "=SUM(D5:D11)", "=SUM(E5:E11)"])

    def test_a_spreadsheet_never_runs_what_someone_typed(self):
        spec = {"title": "Orders", "columns": [{"name": "Customer"}, {"name": "Total", "type": "money"}],
                "rows": [['=HYPERLINK("http://evil.example","click")', 10], ["+cmd|' /C calc'!A0", 5], ["@SUM(1+1)", 1], ["-12", 3], ["Real name", "=1+1"]]}
        clean = sheets.validate_sheet(spec)
        for row in clean["rows"][:3]:
            self.assertTrue(row[0].startswith("'"), row[0])
        self.assertEqual(clean["rows"][3][0], "-12")
        self.assertEqual(clean["rows"][4][1], "'=1+1")
        for bad in ("{Customer}*2", "SUM(A1:A9)", "{Total}+{Nothing}", "{Extra}*2", "{Total};1", '{Total}&"x"'):
            with self.subTest(bad), self.assertRaises(ValueError):
                sheets.validate_sheet({**spec, "columns": spec["columns"] + [{"name": "Extra", "type": "money", "formula": bad}]})

    def test_a_document_keeps_a_table_and_a_look(self):
        from docx import Document
        spec = documents.validate_doc({"title": "Minutes", "look": {"style": "band", "accent": "#0B6E99"},
                                       "sections": [{"heading": "Actions", "table": [["What", "Who"], ["Send the notes", "Rae"], ["Book the room"]]}]})
        self.assertEqual(spec["look"]["accent"], "0B6E99")
        self.assertEqual(spec["sections"][0]["table"][2], ["Book the room", ""])
        with tempfile.TemporaryDirectory() as root:
            doc = Document(str(documents.build_docx(spec, Path(root) / "m.docx")))
            # Dec 10: the first library's coloured band is laid out as the editorial look now, so the table is the first.
            self.assertEqual([c.text for c in doc.tables[0].rows[1].cells], ["Send the notes", "Rae"])
            for style in ("columns", "contract", "agreement"):
                doc = Document(str(documents.build_docx({**spec, "look": {**spec["look"], "style": style}}, Path(root) / f"{style}.docx")))
                rows = [[c.text for c in tb.rows[1].cells] for tb in documents.every_table(doc) if len(tb.rows) > 1 and len(tb.rows[1].cells) == 2]
                self.assertIn(["Send the notes", "Rae"], rows, style)
        self.assertEqual(documents.validate_doc({"title": "X", "look": {"style": "nonsense", "accent": "red"}, "sections": [{"heading": "A"}]})["look"]["style"], "editorial")
        self.assertIn("<table>", documents.doc_html(spec))


class PickedFromWhatTheyAsk(unittest.TestCase):
    def test_the_lines_it_was_built_on(self):
        for said, kind, want in L.A + L.PLAIN:
            with self.subTest(said):
                self.assertEqual(T.pick(said, kind)["id"], want)

    def test_the_second_set_counted_once(self):
        # 23 of 24 when first counted (Dec 10); the one miss, "a complaint letter" taken for a business letter, was a
        # real fault and was fixed afterwards. The floor is what was counted, not what it is now.
        right = sum(T.pick(said, kind)["id"] == want for said, kind, want in L.B)
        self.assertGreaterEqual(right, 23)

    def test_the_second_round_is_picked_and_sent_for(self):
        # Dec 10, the second round of templates. C was written before them and built on; D was written at the same
        # time, by the same hand, and counted once: 22 of 24 picked and 23 of 24 sent to the right studio. The three
        # misses (a basketball season, an insurance claim letter, "asking for a higher salary") were real faults and
        # were fixed afterwards. The floors are what was counted.
        for said, kind, want in L.C:
            with self.subTest(said):
                self.assertEqual(T.pick(said, kind)["id"], want)
                self.assertIn(TOOL[kind], detect(said))
        self.assertGreaterEqual(sum(T.pick(said, kind)["id"] == want for said, kind, want in L.D), 22)
        self.assertGreaterEqual(sum(TOOL[kind] in detect(said) for said, kind, _ in L.D), 23)
        # a script for a video is words to say, never a program; splitting bills in a sheet isn't pulling bills from files
        self.assertNotIn("code", detect("write a youtube video script about budgeting"))
        self.assertEqual(detect("split the bills with my roommates in a spreadsheet"), ["spreadsheet"])

    def test_every_template_can_be_asked_for_by_its_own_words(self):
        for t in T.all_templates():
            if t["id"] == T.PLAIN[t["kind"]]:
                continue
            with self.subTest(t["id"]):
                self.assertEqual(T.pick(f"please make me a {t['words'][0]}", t["kind"])["id"], t["id"])

    def test_the_agents_are_sent_for(self):
        # what someone asks for reaches the studio that makes that kind of file
        for said, kind, _ in L.A + L.B:
            with self.subTest(said):
                self.assertIn(TOOL[kind], detect(said))
        self.assertNotIn("spreadsheet", detect("pull the totals from these invoices into a spreadsheet"))
        self.assertNotIn("spreadsheet", detect("analyze my sales spreadsheet"))
        # what's being billed for isn't something to make: an invoice for logo work doesn't send the designer for a logo
        self.assertEqual(detect("i need an invoice for the logo design work as a pdf"), ["spreadsheet"])
        self.assertIn("graphics", detect("design a logo for my bakery and an invoice template"))


class AskedWhatThereIs(unittest.TestCase):
    def test_the_catalog_is_names_and_groups_for_the_apps(self):
        rows = T.catalog()
        self.assertEqual(len(rows), len(T.all_templates()))
        self.assertEqual(set(rows[0]), {"kind", "id", "name", "group"})
        self.assertGreaterEqual(len({r["group"] for r in rows}), 12)


class Brain:
    """A stand-in brain: answers a studio with what it was given to say, and keeps what it was asked."""

    def __init__(self, answers=None):
        self.answers, self.asked = answers or {}, []

    def __call__(self, prompt, fields, name, tier, cancel):
        self.asked.append((name, prompt))
        return self.answers.get(name)


class TheAgentsUseThem(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        from luma.memory.store import Store
        root = Path(self.tmp.name)
        self.projects = Projects(Store(root / "s.db", root / "k"), root / "projects")

    def run_it(self, request, think=None, **more):
        engine = Engine(self.projects, think=think, search=work_fakes.search, render=False, **more)
        project = self.projects.create("Work")
        run = engine.start(project["id"], request)
        return run, lambda rel: self.projects.path(project["id"], rel)

    def test_with_no_brain_each_kind_still_comes_out_finished(self):
        from docx import Document
        from openpyxl import load_workbook
        from pptx import Presentation
        run, path = self.run_it("make me a monthly budget spreadsheet")
        step = run["steps"][0]
        self.assertEqual((step["tool"], step["state"]), ("spreadsheet", "done"))
        self.assertIn("starter from the Monthly budget template", step["summary"])
        self.assertEqual(load_workbook(str(path(step["files"][0]))).worksheets[0]["E5"].value, "=C5-D5")
        run, path = self.run_it("write my resume")
        step = run["steps"][0]
        self.assertEqual((step["tool"], step["state"], step["data"]["template"]), ("document", "done", "resume"))
        self.assertIn("Experience", [p.text for p in documents.every_paragraph(Document(str(path(step["files"][0]))))])
        run, path = self.run_it("make a pitch deck for my coffee cart")
        step = run["steps"][0]
        self.assertEqual((step["tool"], step["state"], step["data"]["template"]), ("deck", "done", "pitch"))
        self.assertIn("starter from the Startup pitch deck template", step["summary"])
        first = list(Presentation(str(path(step["files"][0]))).slides)[0]
        self.assertIn("My coffee cart", " ".join(s.text_frame.text for s in first.shapes if s.has_text_frame))

    def test_a_report_on_research_still_needs_a_writer(self):
        run, _ = self.run_it("research the Atlanta food truck market and write a report")
        self.assertEqual(run["steps"][1]["state"], "attention")
        self.assertIn("No brain answered", run["steps"][1]["summary"])

    def test_a_brain_is_told_the_template_and_its_rows_get_the_formulas(self):
        from openpyxl import load_workbook
        brain = Brain({"work.spreadsheet": {"title": "Invoice for Ridge Dental", "subtitle": "Invoice 104, June 3",
                                            "rows": [["Logo design", 10, 80], ["Business cards", 2, 45.5]]}})
        run, path = self.run_it("i need an invoice for the logo design work", think=brain)
        step = run["steps"][0]
        self.assertEqual(step["state"], "done", step.get("checks"))
        name, prompt = brain.asked[0]
        self.assertIn('"Invoice" template', prompt)
        self.assertIn("Description, Quantity, Rate", prompt)
        self.assertIn("Calculated columns and the total are filled in by formulas", prompt)
        sheet = load_workbook(str(path(step["files"][0]))).worksheets[0]
        self.assertEqual([sheet["A5"].value, sheet["D5"].value, sheet["D6"].value, sheet["D7"].value], ["Logo design", "=B5*C5", "=B6*C6", "=SUM(D5:D6)"])
        self.assertNotIn("starter", step["summary"])
        self.assertNotIn("Design work", [c.value for row in sheet.iter_rows() for c in row])

    def test_a_brain_writes_a_deck_in_the_templates_shape_and_look(self):
        from pptx import Presentation
        slides = [{"layout": "title", "title": "Ridge Coffee"}, {"layout": "bullets", "title": "Mornings are broken", "bullets": ["Lines are 14 minutes long"]},
                  {"layout": "image", "title": "The cart", "bullets": ["Fits in one parking space"], "image_query": "coffee cart on a street 12 Elm St"}]
        brain = Brain({"work.deck": {"title": "Ridge Coffee", "subtitle": "", "theme": "", "slides": slides}})
        seen = []

        def picture(query, folder):
            from PIL import Image
            seen.append(query)
            folder.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (900, 600), (180, 120, 60)).save(folder / "p.jpg")
            return {"path": str(folder / "p.jpg"), "credit": "Photo: A cart by Sam Lee (CC BY, via Openverse)"}
        run, path = self.run_it("make a pitch deck for my coffee cart", think=brain, picture=picture)
        step = run["steps"][0]
        self.assertEqual(step["state"], "done", step.get("checks"))
        self.assertIn("problem", brain.asked[0][1].lower())
        self.assertIn('theme is "mono"', brain.asked[0][1])      # Dec 10: the pitch deck takes the black-and-white look
        self.assertEqual((step["data"]["theme"], step["data"]["layouts"]), ("mono", ["title", "bullets", "image"]))
        self.assertEqual(seen, ["coffee cart on a street 12 Elm St"])
        last = list(Presentation(str(path(step["files"][0]))).slides)[2]
        self.assertTrue(any(shape.shape_type == 13 for shape in last.shapes), "a picture on the slide")
        self.assertIn("Sam Lee", " ".join(s.text_frame.text for s in last.shapes if s.has_text_frame))
        self.assertIn("1 photograph", step["summary"])
        # with pictures off (as Luma comes) the same deck is built, the slide as plain bullets
        run, _ = self.run_it("make a pitch deck for my coffee cart", think=Brain(brain.answers))
        self.assertEqual((run["steps"][0]["state"], run["steps"][0]["data"]["layouts"][2]), ("done", "bullets"))

    def test_a_starter_never_goes_looking_for_pictures(self):
        seen = []
        run, _ = self.run_it("make a conference talk deck", picture=lambda q, f: seen.append(q))
        self.assertEqual((run["steps"][0]["state"], seen), ("done", []))


def jpeg(size=(800, 600)):
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", size, (90, 140, 200)).save(out, "JPEG")
    return out.getvalue()


class Pictures(unittest.TestCase):
    RESULTS = {"results": [{"id": "aaaaaaaa-1111", "license": "by-nc", "title": "No"}, {"id": "bbbbbbbb-2222", "license": "by-sa", "title": "No"},
                           {"id": "cccccccc-3333", "license": "by", "title": "Harbour at dawn", "creator": "Ada Park", "url": "https://elsewhere.example/x.jpg"},
                           {"id": "../../etc", "license": "cc0"}, {"id": "dddddddd-4444", "license": "cc0", "title": "Boats", "mature": True}]}

    def fetcher(self, picture=None, log=None):
        def fetch(url, limit):
            if log is not None:
                log.append(url)
            return json.dumps(self.RESULTS).encode() if "/v1/images/?" in url else (picture if picture is not None else jpeg())
        return fetch

    def test_only_a_few_plain_words_are_sent(self):
        self.assertEqual(pictures.words("coffee cart at 12 Elm St, call 555-0100 or rae@example.com now please"), "coffee cart at Elm St call")
        self.assertEqual(pictures.words("  123 !!! "), "")
        log = []
        pictures.search("a harbour at dawn 2024", self.fetcher(log=log))
        self.assertEqual(log, ["https://api.openverse.org/v1/images/?q=harbour+at+dawn&license=cc0%2Cpdm%2Cby&page_size=5&mature=false"])

    def test_only_licenses_anyone_may_use_and_only_from_openverse(self):
        found = pictures.search("harbour", self.fetcher())
        self.assertEqual([f["id"] for f in found], ["cccccccc-3333"])
        self.assertEqual(found[0]["thumbnail"], "https://api.openverse.org/v1/images/cccccccc-3333/thumb/")
        for url in ("https://elsewhere.example/x.jpg", "http://api.openverse.org/v1/images/", "https://api.openverse.org.evil.example/v1/"):
            with self.subTest(url), self.assertRaises(ValueError):
                pictures._get(url, 10)

    def test_what_comes_back_is_kept_as_pixels_with_its_credit(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as root:
            found = pictures.find("harbour at dawn", Path(root) / "pictures", self.fetcher())
            self.assertEqual(found["credit"], "Photo: Harbour at dawn by Ada Park (CC BY, via Openverse)")
            with Image.open(found["path"]) as kept:
                self.assertEqual((kept.format, kept.size), ("JPEG", (800, 600)))
            # not a picture, too small, or nothing found: no picture, and nothing kept
            for bad in (b"<html>not a picture</html>", jpeg((120, 90))):
                self.assertIsNone(pictures.find("harbour", Path(root) / "other", self.fetcher(bad)))
            self.assertFalse((Path(root) / "other").exists() and any((Path(root) / "other").iterdir()))
            self.assertIsNone(pictures.find("12345", Path(root) / "none", self.fetcher()))

            def down(url, limit):
                raise OSError("no network")
            self.assertIsNone(pictures.find("harbour", Path(root) / "none", down))

    def test_off_as_luma_comes_never_in_kids_mode_never_with_the_web_off(self):
        calls = []

        class Agent:
            def __init__(self, mode="adult", on=()):
                self.mode, self.on, self.use_model, self.planner, self.clock = mode, set(on), False, None, (lambda: 0.0)
                from luma.memory.store import Store
                root = Path(tempfile.mkdtemp())
                self.store, self.files_dir, self.rules, self.browser = Store(root / "s.db", root / "k"), root, None, None

            def integration_on(self, name):
                return name in self.on
        real = pictures.find
        pictures.find = lambda query, folder: calls.append(query) or {"path": "x", "credit": "c"}
        try:
            for agent in (Agent(), Agent(on={"web_search"}), Agent(on={"pictures"}), Agent(mode="kids", on={"pictures", "web_search"})):
                self.assertIsNone(E.for_agent(agent).picture("a harbour", Path("x")))
            self.assertEqual(calls, [])
            self.assertEqual(E.for_agent(Agent(on={"pictures", "web_search"})).picture("a harbour", Path("x"))["credit"], "c")
        finally:
            pictures.find = real


if __name__ == "__main__":
    unittest.main()
