"""Setting Luma up on a computer, the easy way (the owner, Dec 16: "the setup menus should look like this video, make
mine even better ... instant control is easy to set up as well as connectors, one stop shop").

The screen is `control/web/setup.js`; what it stands on is here: what's really set up (so each row ticks itself), the
one real thing Luma does on the desktop when they tap (a note, never written over anything), and asking macOS for the
one permission instant control needs. macOS and the Desktop are stood in for; nothing here touches a real one."""
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from luma.agent.runtime import Agent
from luma.control import setup
from luma.memory.store import Store


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "home"
        (self.home / "Desktop").mkdir(parents=True)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)
        patch = mock.patch("luma.control.setup.Path.home", return_value=self.home)
        patch.start(); self.addCleanup(patch.stop)


class Mac:
    """osascript and open, stood in for. `trusted` is what macOS would answer; `ran` is everything asked of it."""

    def __init__(self, trusted=False):
        self.trusted, self.ran = trusted, []

    def run(self, cmd, **kw):
        self.ran.append(cmd)
        if cmd[0] == "osascript":
            return types.SimpleNamespace(returncode=0, stdout="true\n" if self.trusted else "false\n", stderr="")
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")


class TheNote(Base):
    def test_a_note_is_left_on_the_desktop_and_says_only_what_is_true(self):
        self.agent.set_profile({**(self.store.setting("personality") or {}), "name": "Jay"})
        out = setup.act(self.agent, {"action": "note"})
        path = Path(out["note"]["path"])
        self.assertEqual(path.parent, self.home / "Desktop")
        said = path.read_text(encoding="utf-8")
        self.assertIn("Jay", said)
        self.assertIn("Luma", said)
        self.assertNotRegex(said, r"(?i)\b(AI|assistant|program|chatbot)\b", "Luma never calls itself one (rule 1)")
        self.assertTrue(out["tried"], "and the first thing on the list is ticked")

    def test_it_never_writes_over_anything(self):
        theirs = self.home / "Desktop" / "A note from Luma.txt"
        theirs.write_text("mine, keep out", encoding="utf-8")
        first = Path(setup.act(self.agent, {"action": "note"})["note"]["path"])
        second = Path(setup.act(self.agent, {"action": "note"})["note"]["path"])
        self.assertEqual(theirs.read_text(encoding="utf-8"), "mine, keep out")
        self.assertEqual(len({theirs, first, second}), 3)

    def test_a_desktop_macos_wont_open_is_said_plainly(self):
        with mock.patch("luma.control.setup._write", side_effect=PermissionError("Operation not permitted")):
            with self.assertRaises(ValueError) as told:
                setup.act(self.agent, {"action": "note"})
        self.assertIn("Allow", str(told.exception))
        self.assertNotIn("Errno", str(told.exception))

    def test_only_the_note_luma_left_can_be_shown(self):
        """Showing a file in Finder takes no path from the page: only the note this Luma wrote."""
        mac = Mac()
        with mock.patch("luma.control.setup.sys.platform", "darwin"):
            with self.assertRaises(ValueError):
                setup.act(self.agent, {"action": "reveal", "path": "/etc/passwd"}, run=mac.run)
            self.assertEqual(mac.ran, [])
            path = setup.act(self.agent, {"action": "note"})["note"]["path"]
            setup.act(self.agent, {"action": "reveal", "path": "/etc/passwd"}, run=mac.run)
        self.assertEqual(mac.ran, [["open", "-R", path]])

    def test_never_in_kids_mode(self):
        self.agent.store.set_setting("mode", "kids")
        with self.assertRaises(ValueError):
            setup.act(self.agent, {"action": "note"})
        self.assertEqual(list((self.home / "Desktop").iterdir()), [])


class InstantControl(Base):
    def test_one_tap_turns_both_switches_on_and_asks_macos_once(self):
        mac = Mac(trusted=False)
        with mock.patch("luma.control.setup.sys.platform", "darwin"):
            out = setup.act(self.agent, {"action": "instant"}, run=mac.run)
        on = self.agent.link.computer.settings()
        self.assertTrue(on["control"] and on["quick"])
        self.assertEqual(out["instant"], {"can": True, "on": True, "allowed": False, "done": False})
        self.assertTrue(any(c[0] == "open" and "Privacy_Accessibility" in c[-1] for c in mac.ran), "the right page of System Settings is opened for them")
        self.assertTrue(any(c[0] == "osascript" and "AXIsProcessTrustedWithOptions" in " ".join(c) for c in mac.ran), "and macOS is asked to show its own prompt")

    def test_it_ticks_itself_once_macos_says_yes(self):
        mac = Mac(trusted=False)
        with mock.patch("luma.control.setup.sys.platform", "darwin"):
            setup.act(self.agent, {"action": "instant"}, run=mac.run)
            self.assertFalse(setup.view(self.agent, check=True, run=mac.run)["instant"]["done"])
            mac.trusted = True     # they flipped the switch in System Settings
            seen = setup.view(self.agent, check=True, run=mac.run)
        self.assertEqual(seen["instant"], {"can": True, "on": True, "allowed": True, "done": True})

    def test_macos_allowing_it_is_not_the_owner_switching_it_on(self):
        """Trusted by macOS already (an earlier install), but the owner hasn't tapped: nothing is on, nothing is done."""
        mac = Mac(trusted=True)
        with mock.patch("luma.control.setup.sys.platform", "darwin"):
            seen = setup.view(self.agent, check=True, run=mac.run)
        self.assertEqual(seen["instant"], {"can": True, "on": False, "allowed": True, "done": False})
        self.assertFalse(self.agent.link.computer.settings()["quick"])

    def test_a_computer_that_isnt_a_mac_is_told_so_and_nothing_is_switched(self):
        with mock.patch("luma.control.setup.sys.platform", "linux"):
            seen = setup.view(self.agent, check=True)
            with self.assertRaises(ValueError) as told:
                setup.act(self.agent, {"action": "instant"})
        self.assertFalse(seen["instant"]["can"])
        self.assertIn("Mac", str(told.exception))
        self.assertFalse(self.agent.link.computer.settings()["control"])

    def test_macos_isnt_asked_on_every_look(self):
        """The page looks every couple of seconds while it waits; only a look that asks for it runs anything."""
        mac = Mac()
        with mock.patch("luma.control.setup.sys.platform", "darwin"):
            setup.view(self.agent, run=mac.run)
        self.assertEqual(mac.ran, [])

    def test_a_mac_that_doesnt_answer_is_not_yet_never_an_error(self):
        def hangs(cmd, **kw):
            raise __import__("subprocess").TimeoutExpired(cmd, 5)
        with mock.patch("luma.control.setup.sys.platform", "darwin"):
            seen = setup.view(self.agent, check=True, run=hangs)
        self.assertFalse(seen["instant"]["allowed"])


class WhatIsSetUp(Base):
    def test_a_fresh_luma_has_done_nothing_and_says_what_there_is(self):
        with mock.patch("luma.control.setup.sys.platform", "darwin"):
            seen = setup.view(self.agent)
        self.assertEqual([i["id"] for i in seen["list"]], ["tried", "instant", "home", "phone", "passwords", "apps"])
        self.assertEqual((seen["done"], seen["of"]), (0, 6))
        self.assertFalse(seen["finished"])

    def test_each_row_is_read_from_what_is_really_there(self):
        from luma.agent import yeses
        yeses.set_keys(self.agent, "first password 1", "second password 2")
        self.agent.link.computer.allow("apps", True)
        setup.act(self.agent, {"action": "note"})
        with mock.patch("luma.control.setup.sys.platform", "linux"):
            seen = setup.view(self.agent)
        done = {i["id"]: i["done"] for i in seen["list"]}
        self.assertTrue(done["tried"] and done["passwords"])
        self.assertFalse(done["home"] or done["phone"] or done["apps"])
        self.assertNotIn("instant", done, "what this computer can't do isn't on its list")
        self.assertEqual((seen["done"], seen["of"]), (2, 5))
        self.assertTrue(seen["computer"]["apps"])

    def test_folders_are_shared_in_one_tap_and_only_the_three(self):
        for name in ("Documents", "Downloads"):
            (self.home / name).mkdir()
        with mock.patch("luma.control.computer.Path.home", return_value=self.home):
            seen = setup.act(self.agent, {"action": "folders"})
        self.assertEqual(sorted(Path(f).name for f in self.agent.link.computer.settings()["folders"]), ["Desktop", "Documents", "Downloads"])
        self.assertEqual(seen["computer"]["folders"], 3)

    def test_finishing_is_remembered_and_nothing_personal_is_in_the_view(self):
        self.assertFalse(setup.view(self.agent)["finished"])
        setup.act(self.agent, {"action": "finish"})
        seen = setup.view(self.agent)
        self.assertTrue(seen["finished"])
        self.assertNotIn("password", str(seen).lower().replace("passwords", ""))

    def test_in_luma_desktop_the_app_asks_macos_so_nobody_is_asked_twice(self):
        mac = Mac(trusted=False)
        with mock.patch("luma.control.setup.sys.platform", "darwin"):
            setup.act(self.agent, {"action": "instant", "quiet": True}, run=mac.run)
        self.assertTrue(self.agent.link.computer.settings()["quick"])
        self.assertFalse(any("AXIsProcessTrustedWithOptions" in " ".join(c) or c[0] == "open" for c in mac.ran))

    def test_getting_started_can_be_put_away_and_brought_back(self):
        self.assertFalse(setup.view(self.agent)["hidden"])
        self.assertTrue(setup.act(self.agent, {"action": "hide"})["hidden"])
        self.assertFalse(setup.act(self.agent, {"action": "again"})["hidden"])

    def test_an_action_it_doesnt_know_is_refused(self):
        with self.assertRaises(ValueError):
            setup.act(self.agent, {"action": "rm -rf"})


if __name__ == "__main__":
    unittest.main()
