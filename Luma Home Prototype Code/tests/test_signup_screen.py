"""The first screens a new owner sees (sign-up), read in a real browser, light and dark.

Found Dec 16 on the first real build of the Mac app: the app went light on Dec 8, the sign-up card went white with it,
and its words stayed white. The line under "Hi. I'm Luma.", "I already have an account", every label and whatever was
typed into a box couldn't be read. Nothing had seen it: the app walk's Luma is signed up already, so it never opens
this screen. Here a Luma that has met nobody is opened, the first five screens are walked, and every word is read
against what's behind it (4.5 to 1, or 3 to 1 for big words; a hint inside an empty box, 3 to 1).

Skipped where node has no Playwright. `LUMA_SIGNUP_SHOTS=<folder>` keeps a picture of every step."""
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from luma.agent.runtime import Agent
from luma.control.server import make_server
from luma.memory.store import Store

HERE = Path(__file__).parent


def browser():
    node = shutil.which("node")
    if not node:
        return False
    try:
        return subprocess.run([node, "-e", "require.resolve('playwright')"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


@unittest.skipUnless(browser(), "node with Playwright isn't here")
class TheFirstScreens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        cls.store = Store(root / "s.db", root / "k")          # a Luma that has met nobody
        cls.agent = Agent(store=cls.store, use_model=False)

        def no_internet(*a, **k):                             # Luma Cloud can't be reached: the account waits on this computer
            from luma.integrations.providers import ProviderError
            raise ProviderError("offline")
        cls.agent.cloud._call = no_internet
        cls.server = make_server(cls.agent, 0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

        class Restart(BaseHTTPRequestHandler):                # what a restart does to an open window: a new pass, the old one dead
            def do_GET(self):
                cls.server.control_context.owner_session = secrets.token_urlsafe(32)
                cls.restarts += 1
                self.send_response(200); self.end_headers(); self.wfile.write(b"ok")

            def log_message(self, *a): pass
        cls.restarts = 0
        cls.side = ThreadingHTTPServer(("127.0.0.1", 0), Restart)
        threading.Thread(target=cls.side.serve_forever, daemon=True).start()
        out = subprocess.run([shutil.which("node"), str(HERE / "signup_screen.cjs"), f"http://127.0.0.1:{cls.server.server_port}/desktop/", os.environ.get("LUMA_SIGNUP_SHOTS", ""),
                              f"http://127.0.0.1:{cls.side.server_port}/restart"],
                             capture_output=True, text=True, timeout=300)
        cls.report = json.loads(out.stdout.strip().splitlines()[-1]) if out.stdout.strip() else {"crashed": out.stderr[-400:]}

    @classmethod
    def tearDownClass(cls):
        cls.side.shutdown()
        cls.side.server_close()
        cls.server.control_context.stop.set()
        cls.server.shutdown()
        cls.server.server_close()
        cls.store.close()
        cls.temp.cleanup()

    def steps(self, theme):
        self.assertNotIn("crashed", self.report, self.report.get("crashed"))
        return {s["name"]: s for s in self.report["themes"][theme]}

    def test_it_opens_on_a_new_luma_with_no_errors_and_all_five_screens_come(self):
        self.assertNotIn("crashed", self.report, self.report.get("crashed"))
        self.assertEqual(self.report["errors"], [])
        for theme in ("light", "dark"):
            steps = self.steps(theme)
            self.assertEqual(list(steps), ["1-hello", "2-name", "3-birthday", "4-sign", "5-account"], theme)
            self.assertTrue(all(s["open"] for s in steps.values()), theme)
            self.assertIn("I'm Luma", steps["1-hello"]["text"])
            self.assertIn("I already have an account", steps["5-account"]["text"])

    def test_every_screens_button_can_be_clicked_where_it_stands_however_small_the_window(self):
        """Found Dec 16 in the real Mac app, whose window opens 780 tall: on "A few of your favorites" and on the last
        screen the button was below the card's edge with no scroll bar. Real clicks on every screen before them worked;
        there was simply nothing to click. A browser test that clicks would have scrolled it into view and passed."""
        self.assertNotIn("crashed", self.report, self.report.get("crashed"))
        for theme in ("light", "dark", "small"):
            for name, step in self.steps(theme).items():
                self.assertIsNotNone(step["button"], (theme, name, "the screen has no button"))
                self.assertTrue(step["button"]["reached"], (theme, name, step["button"]))
        small = self.steps("small")
        self.assertEqual(list(small), ["1-hello", "2-name", "3-birthday", "4-sign", "5-account", "6-people", "7-favorites", "8-done"])
        self.assertIn("Finish", small["7-favorites"]["button"]["words"])
        self.assertIn("Start talking", small["8-done"]["button"]["words"])
        self.assertTrue(self.report.get("closed"), "and the last button lets them in")

    def test_luma_restarting_while_the_window_is_open_locks_nobody_out(self):
        """Found Dec 16 on the owner's Mac: Luma had been restarted while the window sat on "Make your Luma account", and
        "Create my account" answered "Unauthorized device request" in red: the window's pass belonged to the Luma that had
        stopped. Here Luma's pass is changed at that very moment, with the account half typed; the window gets the new
        one by itself and the same press goes through. (The walk's last pass is that restart: without the fix it stops at
        the account screen, and the test of every screen's button fails with it.)"""
        self.assertNotIn("crashed", self.report, self.report.get("crashed"))
        self.assertEqual(self.restarts, 1)
        self.assertTrue(self.report.get("restarted"))
        self.assertFalse(self.report.get("refused"), "the window said: Unauthorized device request")
        self.assertIn("8-done", self.steps("small"))
        self.assertTrue(self.report.get("closed"))

    def test_every_word_can_be_read_against_what_is_behind_it(self):
        for theme in ("light", "dark"):
            faint = []
            for name, step in self.steps(theme).items():
                self.assertGreaterEqual(len(step["rows"]), 3, (theme, name, "the screen's words weren't found"))
                for row in step["rows"]:
                    if row["over"]:
                        continue                              # over the night sky: the next test's
                    need = 3.0 if (row["big"] or row["kind"] == "hint") else 4.5
                    if row["ratio"] < need:
                        faint.append((name, row["text"], row["cls"], row["ratio"]))
            self.assertEqual(faint, [], theme)

    def test_what_they_type_can_be_read(self):
        for theme in ("light", "dark"):
            typed = [r for r in self.steps(theme)["2-name"]["rows"] if r["kind"] == "typed"]
            self.assertEqual(sorted(r["text"] for r in typed), ["Rivera", "Sam"], theme)
            self.assertTrue(all(r["ratio"] >= 4.5 for r in typed), (theme, typed))

    def test_the_sign_is_shown_in_light_words_on_its_night_sky_whatever_the_theme(self):
        for theme in ("light", "dark"):
            sky = [r for r in self.steps(theme)["4-sign"]["rows"] if r["over"]]
            self.assertGreaterEqual(len(sky), 3, (theme, "the reveal's words weren't found"))
            self.assertEqual([r for r in sky if r["light"] < 0.3 and "su-go" not in r["cls"]], [], theme)


if __name__ == "__main__":
    unittest.main()
