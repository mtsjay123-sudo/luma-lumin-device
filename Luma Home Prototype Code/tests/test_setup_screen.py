"""The setup screen, walked in a real browser against a real Luma (the owner, Dec 16: "make mine even better ...
one stop shop"). It opens by itself on a computer that hasn't been set up, does one real thing (a note on a stand-in
Desktop), turns on what's tapped and ticks each row from what Luma says is true, and never opens by itself again.

macOS is stood in for: it says "not allowed", then "allowed" a moment after it's asked, the way it does when someone
flips the switch. Skipped where node has no Playwright. `LUMA_SETUP_SHOTS=<folder>` keeps pictures of every step."""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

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


class Mac:
    """Says no until it's asked, then yes a second and a half later: someone flipping the switch in System Settings."""

    def __init__(self):
        self.asked_at, self.ran = None, []
        self.real = subprocess.run

    def run(self, cmd, **kw):
        if cmd and cmd[0] in {"osascript", "open"}:
            self.ran.append(list(cmd))
            if cmd[0] == "open" or "AXIsProcessTrustedWithOptions" in " ".join(cmd):
                self.asked_at = self.asked_at or time.monotonic()
            yes = self.asked_at is not None and time.monotonic() - self.asked_at > 1.5
            return types.SimpleNamespace(returncode=0, stdout="true\n" if yes and cmd[0] == "osascript" else "false\n", stderr="")
        return self.real(cmd, **kw)


@unittest.skipUnless(browser(), "node with Playwright isn't here")
class TheSetupScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        cls.home = root / "home"
        for name in ("Desktop", "Documents", "Downloads"):
            (cls.home / name).mkdir(parents=True)
        cls.store = Store(root / "s.db", root / "k")
        cls.store.set_setting("signed_up", True)
        cls.store.set_setting("luma_account_pending", {"email": "sam@example.invalid", "name": "Sam"})  # past the account screen
        cls.agent = Agent(store=cls.store, use_model=False)
        cls.agent.set_profile({**(cls.store.setting("personality") or {}), "name": "Sam"})
        cls.mac = Mac()
        cls.patches = [mock.patch("luma.control.setup.Path.home", return_value=cls.home), mock.patch("luma.control.computer.Path.home", return_value=cls.home),
                       mock.patch("luma.control.setup.sys.platform", "darwin"), mock.patch("luma.control.setup.subprocess.run", cls.mac.run)]
        for p in cls.patches:
            p.start()
        cls.server = make_server(cls.agent, 0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        shots = os.environ.get("LUMA_SETUP_SHOTS", "")
        out = subprocess.run([shutil.which("node"), str(HERE / "setup_screen.cjs"), f"http://127.0.0.1:{cls.server.server_port}/desktop/", shots, "1280x820"],
                             capture_output=True, text=True, timeout=300)
        cls.report = json.loads(out.stdout.strip().splitlines()[-1]) if out.stdout.strip() else {"crashed": out.stderr[-400:]}
        # a second, narrow window on a Luma that's been set up once: the screen must stay closed, and still fit when opened by hand
        out = subprocess.run([shutil.which("node"), "-e", NARROW, f"http://127.0.0.1:{cls.server.server_port}/desktop/", shots], capture_output=True, text=True, timeout=120)
        cls.narrow = json.loads(out.stdout.strip().splitlines()[-1]) if out.stdout.strip() else {"crashed": out.stderr[-400:]}

    @classmethod
    def tearDownClass(cls):
        cls.server.control_context.stop.set()
        cls.server.shutdown()
        cls.server.server_close()
        for p in cls.patches:
            p.stop()
        cls.store.close()
        cls.temp.cleanup()

    def steps(self):
        self.assertNotIn("crashed", self.report, self.report.get("crashed"))
        return {s["name"]: s for s in self.report["sizes"]["1280x820"]["steps"]}

    def test_it_opens_by_itself_greets_by_name_and_has_no_errors(self):
        steps = self.steps()
        self.assertEqual(self.report["errors"], [])
        self.assertTrue(steps["1-hello"]["open"])
        self.assertIn("Hey, Sam.", steps["1-hello"]["text"])
        self.assertIn("Skip for now", steps["1-hello"]["buttons"])

    def test_nothing_runs_off_the_window_and_every_button_can_be_hit_and_named(self):
        for name, s in self.steps().items():
            self.assertEqual((s["wide"], s["small"], s["unnamed"]), ([], [], 0), name)

    def test_the_one_thing_it_does_is_real(self):
        steps = self.steps()
        notes = list((self.home / "Desktop").glob("A note from Luma*.txt"))
        self.assertEqual(len(notes), 1)
        self.assertIn("Sam", notes[0].read_text(encoding="utf-8"))
        self.assertIn("Done. It's on your Desktop.", steps["3-tried"]["text"])
        self.assertIn("Show in Finder", steps["3-tried"]["buttons"])

    def test_instant_control_is_one_tap_and_ticks_itself_when_macos_says_yes(self):
        steps = self.steps()
        self.assertIn("Waiting for macOS", steps["5-waiting-for-macos"]["text"])
        self.assertIn("flip its switch", steps["5-waiting-for-macos"]["text"])
        on = self.agent.link.computer.settings()
        self.assertTrue(on["control"] and on["quick"] and on["apps"])
        self.assertEqual(len(on["folders"]), 3)
        done = steps["6-computer-done"]["text"]
        self.assertEqual(done.count("\nDone\n"), 3, done)   # three rows ticked (the fourth "Done." is Luma saying the note is there)
        self.assertNotIn("Waiting for macOS", done)
        self.assertTrue(any(c[0] == "open" and "Privacy_Accessibility" in c[-1] for c in self.mac.ran), "the right page of System Settings was opened")

    def test_their_things_are_one_place_and_one_button_each(self):
        text = self.steps()["7-connect"]["text"]
        for words in ("Your home", "Your phone", "Your passwords", "Your apps", "Sealed on this computer. Never sent anywhere."):
            self.assertIn(words, text)
        for label in ("Find my devices", "Pair", "Set up", "Choose", "Finish"):
            self.assertIn(label, self.steps()["7-connect"]["buttons"])

    def test_it_says_how_far_along_and_leaves_the_rest_on_home(self):
        r = self.report["sizes"]["1280x820"]
        self.assertIn("You're set, Sam.", self.steps()["8-done"]["text"])
        self.assertIn("2 of 6 ready", self.steps()["8-done"]["text"])
        self.assertTrue(r["closed"])
        self.assertIn("Getting started", r["card"])
        self.assertIn("2 of 6", r["card"])
        self.assertIn("Connect your home", r["card"], "the next thing not done yet")
        self.assertIn("Your home", r["again"], "opened from Home it goes straight to that step")

    def test_it_never_opens_by_itself_again_and_fits_a_narrow_window(self):
        self.assertFalse(self.report["sizes"]["1280x820"]["reopened"])
        self.assertNotIn("crashed", self.narrow, self.narrow.get("crashed"))
        self.assertFalse(self.narrow["opened_by_itself"])
        self.assertEqual((self.narrow["wide"], self.narrow["small"]), ([], []))


NARROW = r"""
const { chromium } = require("playwright");
(async () => {
  const [url, out] = process.argv.slice(1);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 390, height: 780 }, deviceScaleFactor: 1 });
  await page.goto(url, { waitUntil: "networkidle" });
  await page.waitForTimeout(900);
  const r = { opened_by_itself: Boolean(await page.locator(".lsu").count()) };
  await page.evaluate(() => window.LumaSetup && document.querySelector(".lsu-start .lsu-start-go") && document.querySelector(".lsu-start .lsu-start-go").click());
  await page.waitForSelector(".lsu", { timeout: 6000 });
  await page.waitForTimeout(500);
  Object.assign(r, await page.evaluate(() => {
    const lsu = document.querySelector(".lsu");
    return { wide: [...lsu.querySelectorAll("*")].filter((e) => { const b = e.getBoundingClientRect(); return b.width && (b.right > innerWidth + 1 || b.left < -1); }).map((e) => e.className || e.tagName).slice(0, 5),
             small: [...lsu.querySelectorAll("button")].filter((b) => { const q = b.getBoundingClientRect(); return q.width && (q.height < 36 || q.width < 36); }).map((b) => b.textContent.trim()).slice(0, 5) };
  }));
  if (out) await page.screenshot({ path: out + "/390x780-connect.png" });
  await browser.close();
  console.log(JSON.stringify(r));
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""


if __name__ == "__main__":
    unittest.main()
