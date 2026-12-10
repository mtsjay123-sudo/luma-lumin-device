"""Every deck, document and spreadsheet Luma makes also comes as a PDF and a web page (the owner, Dec 10: "Making it pdf
export possible is how you bypass that or html doc so that these sites don't compress or convert"). A site or an email
that converts an Office file leaves a PDF as it is. The PDF is printed by Luma's own browser from a page that fetches
nothing; with no browser, the web page is still written and the file itself is never lost."""
from __future__ import annotations

import http.server
import os
import tempfile
import threading
import unittest
from pathlib import Path

from luma.skills import decks, documents, export, sheets
from luma.skills import templates as T


def browser():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch(executable_path=os.environ.get("LUMA_BROWSER_EXECUTABLE") or None).close()
        return True
    except Exception:
        return False


HAS_BROWSER = browser()
KIND = {"pitch": "deck", "key-results": "deck", "board-meeting": "deck", "resume": "doc", "client-contract": "doc", "lab-report": "doc",
        "cover-letter": "doc", "invoice": "sheet", "monthly-budget": "sheet"}


def pdf_text(path):
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    return len(reader.pages), " ".join(page.extract_text() or "" for page in reader.pages)


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)


@unittest.skipUnless(HAS_BROWSER, "needs Playwright's Chromium")
class ThePDF(Folder):
    def test_a_deck_has_a_page_for_every_slide_and_its_words(self):
        for tpl_id in ("pitch", "key-results", "board-meeting"):
            tpl = T.get(KIND[tpl_id], tpl_id)
            spec = decks.validate_outline({**T.starter(tpl, "Ridge Coffee"), "theme": T.look_for(tpl)["theme"]})
            made = self.root / f"{tpl_id}.pptx"
            count = decks.build_deck(spec, made)
            written = export.alongside("deck", made)
            self.assertEqual([p.suffix for p in written], [".pdf", ".html"], tpl_id)
            pages, words = pdf_text(written[0])
            self.assertEqual(pages, count, tpl_id)
            self.assertIn("Ridge Coffee", words, tpl_id)
            self.assertIn("Ridge Coffee", written[1].read_text(encoding="utf-8"))

    def test_a_document_keeps_its_look_and_words(self):
        for tpl_id in ("resume", "client-contract", "lab-report", "cover-letter"):
            tpl = T.get(KIND[tpl_id], tpl_id)
            spec = documents.validate_doc({**T.starter(tpl, "Sam Lee"), "look": T.look_for(tpl)})
            made = documents.build_docx(spec, self.root / f"{tpl_id}.docx")
            written = export.alongside("doc", made, spec)
            pages, words = pdf_text(written[0])
            self.assertGreaterEqual(pages, 1, tpl_id)
            first = next((s["heading"] for s in spec["sections"] if s["heading"]), spec["sections"][0]["paragraphs"][0] if spec["sections"][0]["paragraphs"] else spec["title"])
            self.assertIn(first.split()[0].lower(), words.lower(), tpl_id)  # headings are set in capitals in some looks
            self.assertIn(spec["title"], written[1].read_text(encoding="utf-8"))

    def test_a_spreadsheet_shows_what_its_formulas_work_out_to(self):
        spec = sheets.validate_sheet({**T.starter(T.get(KIND["invoice"], "invoice"), "Invoice for Ridge Dental"),
                                      "rows": [["Logo design", 10, 80], ["Business cards", 2, 45.5]]})
        made = self.root / "invoice.xlsx"
        sheets.build_sheet(spec, made)
        written = export.alongside("sheet", made, spec)
        _, words = pdf_text(written[0])
        for want in ("Invoice for Ridge Dental", "Logo design", "800", "91", "891"):
            self.assertIn(want, words)

    def test_a_pdf_document_is_printed_in_the_documents_own_look(self):
        spec = documents.validate_doc({"title": "Trip plan", "format": "pdf", "look": {"style": "agreement", "accent": "111111"},
                                       "meta": [["Prepared for", "Sam"]], "sections": [{"heading": "Days", "paragraphs": ["Day one is the coast."]}]})
        path = documents.build_pdf(spec, self.root / "trip.pdf")
        _, words = pdf_text(path)
        self.assertIn("Day one is the coast", words)
        self.assertIn("prepared for", words.lower())  # set in capitals

    def test_the_page_it_prints_fetches_nothing(self):
        hits = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a):
                pass
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_address[1]}"
        page = (f"<!doctype html><link rel=stylesheet href='{url}/a.css'><img src='{url}/b.png'>"
                f"<script src='{url}/c.js'></script><p>{'words ' * 200}</p>")
        self.assertTrue(export.to_pdf(page, self.root / "x.pdf"))
        self.assertEqual(hits, [])


class WithNoBrowser(Folder):
    def test_the_web_page_is_still_written_and_the_file_stands(self):
        old = os.environ.get("LUMA_BROWSER_EXECUTABLE")
        os.environ["LUMA_BROWSER_EXECUTABLE"] = str(self.root / "no-such-browser")
        self.addCleanup(lambda: os.environ.__setitem__("LUMA_BROWSER_EXECUTABLE", old) if old is not None else os.environ.pop("LUMA_BROWSER_EXECUTABLE", None))
        spec = sheets.validate_sheet(T.starter(T.get(KIND["monthly-budget"], "monthly-budget"), "June"))
        made = self.root / "june.xlsx"
        sheets.build_sheet(spec, made)
        written = export.alongside("sheet", made, spec)
        self.assertEqual([p.suffix for p in written], [".html"])
        self.assertTrue(made.exists())
        self.assertFalse((self.root / "june.pdf").exists())
        page = written[0].read_text(encoding="utf-8")
        self.assertNotIn("<script", page)
        self.assertNotIn("http://", page.replace("http://www.w3.org", ""))
        self.assertNotIn("https://", page)


class ThePageIsSafe(Folder):
    def test_what_someone_typed_is_never_markup(self):
        spec = documents.validate_doc({"title": "<script>alert(1)</script>", "sections": [{"heading": "<b>x</b>", "paragraphs": ["<img src=x onerror=alert(1)>"]}]})
        page = export.doc_html(spec)
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img src=x", page)
        spec = sheets.validate_sheet({**T.starter(T.get(KIND["invoice"], "invoice"), "<script>x</script>"), "rows": [["<img src=x onerror=1>", 1, 2]]})
        page = export.sheet_html(spec)
        self.assertNotIn("<script>x", page)
        self.assertNotIn("<img src=x", page)


@unittest.skipUnless(HAS_BROWSER, "needs Playwright's Chromium")
class TheAgentsHandThemOver(unittest.TestCase):
    def test_a_studio_lists_the_file_first_then_its_pdf_and_web_page(self):
        import work_fakes
        from luma.memory.store import Store
        from luma.work.engine import Engine
        from luma.work.projects import Projects
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            projects = Projects(Store(root / "s.db", root / "k"), root / "projects")
            for ask, ext in (("make a pitch deck for my coffee cart", "pptx"), ("write my resume", "docx"), ("make me a monthly budget spreadsheet", "xlsx")):
                project = projects.create("Work")
                run = Engine(projects, search=work_fakes.search, render=False).start(project["id"], ask)
                step = run["steps"][0]
                self.assertEqual(step["state"], "done", (ask, step.get("checks")))
                self.assertEqual([f.rsplit(".", 1)[1] for f in step["files"]], [ext, "pdf", "html"], ask)
                self.assertIn("also saved as a PDF and a web page", step["summary"])
                for rel in step["files"]:
                    self.assertTrue(projects.path(project["id"], rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
