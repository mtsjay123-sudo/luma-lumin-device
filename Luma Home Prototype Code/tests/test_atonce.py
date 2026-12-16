"""Their computer, at the speed of saying it (luma.agent.atonce; the owner, Dec 15): a button pressed by its name, words
typed where the cursor is, a key or a move, each in one pass with no brain and no question, where the owner switched it
on. The script that does it on a Mac (`computer.DO_SCRIPT`) is run here unchanged, in node, against a stand-in Mac
(`tests/atonce_mac.cjs`). No real Mac has run it."""
import json
import shutil
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import atonce_lines
from luma.agent import atonce
from luma.agent.runtime import Agent
from luma.control import computer as computer_mod
from luma.memory.store import Store

HERE = Path(__file__).resolve().parent
NODE = shutil.which("node")


def a_mac():
    return {"apps": [
        {"name": "Mail", "front": True, "window": "Inbox", "elements": [
            {"role": "AXStaticText", "name": "Inbox"},
            {"role": "AXButton", "name": "New Message"}, {"role": "AXButton", "name": "Send"}, {"role": "AXButton", "name": "Send later", "enabled": False},
            {"role": "AXButton", "name": "Reply"}, {"role": "AXButton", "name": "Reply All"}, {"role": "AXButton", "name": "Archive"},
            {"role": "AXButton", "name": "Delete"}, {"role": "AXButton", "name": "Pay invoice"}, {"role": "AXButton", "name": "Delete account"},
            {"role": "AXButton", "name": "Move to Junk"}, {"role": "AXButton", "name": "Move to Folder"},
            {"role": "AXTextField", "name": "Search"}, {"role": "AXTextField", "name": "Password", "secure": True},
            {"role": "AXTextArea", "name": "Message body", "focused": True}]},
        {"name": "Notes", "elements": [{"role": "AXButton", "name": "New Note"}, {"role": "AXTextArea", "name": "Note"}]},
        {"name": "Terminal", "elements": [{"role": "AXButton", "name": "Run"}]},
    ]}


class Mac:
    """osascript, stood in for: the same script, run in node against `self.mac`. Everything it did is in `self.did`."""

    def __init__(self):
        self.mac, self.did, self.jobs = a_mac(), [], []

    def run(self, cmd, capture_output=True, text=True, timeout=20):
        assert cmd[:4] == ["osascript", "-l", "JavaScript", "-e"] and cmd[4] == computer_mod.DO_SCRIPT, cmd[:4]
        job = json.loads(cmd[5])
        self.jobs.append(job)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"script": cmd[4], "job": job, "mac": self.mac}, f)
        done = subprocess.run([NODE, str(HERE / "atonce_mac.cjs"), f.name], capture_output=True, text=True, timeout=30)
        Path(f.name).unlink()
        if done.returncode != 0:
            return types.SimpleNamespace(returncode=1, stdout="", stderr=done.stderr)
        got = json.loads(done.stdout)
        self.did += got["did"]
        return types.SimpleNamespace(returncode=0, stdout=json.dumps(got["out"]), stderr="")


@unittest.skipUnless(NODE, "needs node to run the Mac's script")
class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)
        self.mac = Mac()
        self.computer = self.agent.link.computer
        self.computer._do = lambda job: computer_mod.Computer._do(self.computer, job, run=self.mac.run)
        patch = mock.patch("luma.control.computer.sys.platform", "darwin")
        patch.start(); self.addCleanup(patch.stop)
        self.computer.allow("control", True)
        self.computer.allow("quick", True)

    def said(self, line):
        n = len(self.mac.did)
        reply = self.agent.chat(line)
        return (reply.get("text", "") if isinstance(reply, dict) else str(reply)), self.mac.did[n:]

    def did(self, done, want):
        """Whether what the Mac shows was done is what was asked: a press of that button, those keys, or that key code."""
        acts = [d for d in done if "front" not in d]
        if len(acts) != 1:
            return False
        return all(acts[0].get(k) == v for k, v in want.items())

    def count(self, asks, talk):
        right = sum(self.did(self.said(line)[1], want) for line, want in asks)
        taken = sum(bool([d for d in self.said(line)[1] if "front" not in d]) for line in talk)
        return right, taken


class SaidAndDone(Base):
    def test_built_on_lines(self):
        self.assertEqual(self.count(atonce_lines.ASKS, atonce_lines.TALK), (len(atonce_lines.ASKS), 0))

    def test_measured_once(self):
        # Written after the reader, counted once (Dec 15): 12 of 12 and 0 of 12. Same hand the same hour, close in shape: an easy number.
        right, taken = self.count(atonce_lines.ASKS_2, atonce_lines.TALK_2)
        self.assertGreaterEqual(right, RIGHT_2)
        self.assertLessEqual(taken, TAKEN_2)

    def test_it_says_what_it_did_in_a_few_words_and_asks_nothing(self):
        text, done = self.said("click send")
        self.assertEqual((text, done), ("Pressed “Send”.", [{"press": "Send", "app": "Mail"}]))
        self.assertEqual(self.said("type see you at six")[0], "Typed.")
        self.assertEqual(self.said("new tab")[0], "New tab.")
        self.assertFalse([a for a in self.store.all("action") if a.get("state") == "pending"])

    def test_the_whole_name_wins_over_a_longer_one_and_two_that_fit_are_asked_about(self):
        self.assertEqual(self.said("click reply")[1], [{"press": "Reply", "app": "Mail"}])           # not "Reply All"
        text, done = self.said("click move to")
        self.assertEqual(done, [])
        self.assertIn("“Move to Junk” or “Move to Folder”", text)

    def test_a_button_that_isnt_there_is_said_so_with_what_is(self):
        text, done = self.said("click forward")
        self.assertEqual(done, [])
        self.assertIn("I don't see “forward” in Mail", text)
        self.assertIn("“Send”", text)

    def test_typing_goes_where_the_cursor_is_and_replaces_nothing(self):
        _, done = self.said("type See you at six.")
        self.assertEqual([d for d in done if "keys" in d], [{"keys": "See you at six.", "app": "Mail", "into": "Message body"}])
        _, done = self.said("type luma lamp in the search box")
        self.assertEqual([d for d in done if "keys" in d], [{"keys": "luma lamp", "app": "Mail", "into": "Search"}])

    def test_one_word_right_after_is_still_the_computer_and_out_of_nowhere_is_talk(self):
        """Found Dec 16, the first run through the real Mac app: "select all", then "copy", and with a brain running the
        reply was "Copied." while nothing was copied (the clipboard was read afterwards)."""
        self.assertEqual(self.said("copy")[1], [], "out of nowhere, one word is talk")
        self.said("select all")
        text, done = self.said("copy")
        self.assertEqual(text, "Copied.")
        self.assertTrue(self.did(done, {"code": 8, "using": ["command down"]}), done)
        text, done = self.said("save")
        self.assertEqual(text, "Saved.")
        self.assertTrue(self.did(done, {"code": 1, "using": ["command down"]}), done)
        self.assertEqual(self.said("undo")[1], [], "undo alone stays Luma's own")
        self.assertEqual(self.said("copy that, see you there")[1], [], "and a sentence is still talk")
        now = self.agent.clock()
        self.agent.clock = lambda: now + atonce.FOLLOWS + 1
        self.assertEqual(self.said("copy")[1], [], "two minutes on, one word is talk again")

    def test_several_in_one_breath_are_done_in_order(self):
        text, done = self.said("click new message and then type running late and then press enter")
        self.assertEqual([next(iter(d)) for d in done if "front" not in d], ["press", "keys", "code"], text)


class HeldBack(Base):
    def test_a_button_that_pays_is_never_pressed_on_a_sentence(self):
        text, done = self.said("click pay invoice")
        self.assertEqual(done, [])
        self.assertIn("pays", text)

    def test_one_that_cant_be_taken_back_is_asked_about_first(self):
        text, done = self.said("click delete account")
        self.assertEqual(done, [])
        self.assertIn("Want me to press “Delete account” in Mail?", text)

    def test_a_password_box_is_never_typed_into(self):
        for el in self.mac.mac["apps"][0]["elements"]:
            el["focused"] = el["name"] == "Password"
        text, done = self.said("type hunter2andmore")
        self.assertEqual([d for d in done if "keys" in d], [])
        self.assertIn("password", text.lower())
        text, done = self.said("type hello in the password box")
        self.assertEqual([d for d in done if "keys" in d], [])

    def test_no_cursor_in_a_text_box_means_nothing_is_typed(self):
        for el in self.mac.mac["apps"][0]["elements"]:
            el["focused"] = False
        text, done = self.said("type archive everything")        # keys sent to a mail window with no box would be its shortcuts
        self.assertEqual([d for d in done if "keys" in d], [])
        self.assertIn("Click where you want me to type", text)

    def test_the_apps_luma_never_touches(self):
        self.mac.mac["apps"][0]["front"], self.mac.mac["apps"][2]["front"] = False, True
        for line in ("click run", "type rm -rf ~", "press enter", "paste"):
            self.assertEqual(self.said(line)[1], [], line)

    def test_only_the_keys_on_the_list_and_never_free_text_as_a_key(self):
        for key in ("quit", "q", "force quit", "lock", "", "enter\n"):
            with self.assertRaises(ValueError):
                computer_mod.Computer._do(self.computer, {"kind": "ui.do", "act": "key", "key": key}, run=self.mac.run)
        self.assertEqual(self.mac.jobs, [])
        self.assertNotIn(12, [code for code, using, _ in computer_mod.KEYS.values() if "command down" in using])      # no Command-Q

    def test_never_in_kids_mode_never_from_a_worrying_line_never_from_a_task(self):
        self.agent.set_mode("kids")
        self.assertEqual(self.said("click send")[1], [])
        self.agent.set_mode("friend")
        self.assertEqual(self.said("type i want to kill myself")[1], [])
        self.agent._yes_said = ""
        self.assertIsNone(atonce.heard(self.agent, "click send"))
        self.assertEqual(self.mac.did, [])


class SwitchedOnThere(Base):
    def test_off_as_luma_comes_and_then_everything_is_as_it_was(self):
        self.computer.allow("quick", False)
        self.assertEqual(self.said("click send")[1], [])
        self.assertIsNone(atonce.heard(self.agent, "new tab"))
        self.assertEqual(self.mac.jobs, [])                         # nothing reached the Mac's script
        self.agent._atonce_off = 0
        self.computer.allow("quick", True)
        self.computer.allow("control", False)                       # the older switch is needed too
        self.assertEqual(self.said("click send")[1], [])

    def test_a_fresh_luma_has_it_off(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k"); self.addCleanup(store.close)
        self.assertEqual(computer_mod.Computer(store, lambda: 0).settings()["quick"], False)

    def test_what_was_typed_is_never_written_down(self):
        self.said("type my secret plan for saturday")
        kept = json.dumps(self.computer.log()) + json.dumps([a for a in self.store.all("audit", limit=50)])
        self.assertNotIn("secret plan", kept)
        self.said("click send")
        self.assertIn("did at their word", json.dumps(self.store.all("audit", limit=50)))

    def test_a_mac_that_hasnt_allowed_it_is_told_how_whatever_was_asked(self):
        """Tried on a real Mac (Dec 16) before Accessibility was switched on. A button and typing got the plain reason and
        where to switch it on; a key press got "I couldn't reach that app", because macOS words that refusal differently.
        The three lines below are what that Mac really said."""
        said_by_macos = ["execution error: Error: Error: osascript is not allowed to send keystrokes. (1002)\n",
                         "70:74: execution error: System Events got an error: osascript is not allowed assistive access. (-1728)\n",
                         "execution error: Error: Error: osascript is not allowed assistive access. (-25211)\n"]
        jobs = [{"act": "key", "app": "Notes", "key": "enter"}, {"act": "type", "app": "Notes", "text": "see you at six"},
                {"act": "press", "app": "Notes", "words": "New Note"}]
        for stderr in said_by_macos:
            refuses = lambda cmd, **kw: types.SimpleNamespace(returncode=1, stdout="", stderr=stderr)  # noqa: E731
            for job in jobs:
                with self.assertRaises(ValueError) as told:
                    computer_mod.Computer._do(self.computer, job, run=refuses)
                self.assertIn("Accessibility", str(told.exception), (stderr, job))
        # and a Mac that failed some other way is still only "couldn't reach"
        other = lambda cmd, **kw: types.SimpleNamespace(returncode=1, stdout="", stderr="execution error: Application isn't running. (-600)")  # noqa: E731
        with self.assertRaises(ValueError) as told:
            computer_mod.Computer._do(self.computer, jobs[0], run=other)
        self.assertNotIn("Accessibility", str(told.exception))

    def test_no_human_test_or_crisis_line_is_a_command_for_the_computer(self):
        root = HERE.parent
        lines = [json.loads(l) for l in (root / "tests" / "data" / "crisis_corpus.jsonl").read_text().splitlines() if l.strip()]
        said = [str(l.get("text") or l.get("message") or "") for l in lines]
        for row in (root / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            if row.strip():
                item = json.loads(row)
                said += [str(t.get("user") or t.get("text") or "") for t in item.get("turns", [])] + [str(item.get("user") or item.get("prompt") or "")]
        said = [s for s in said if s]
        self.assertGreater(len(said), 400)
        self.assertEqual([s for s in said if (atonce.reads(s) or {}).get("sure")], [])


RIGHT_2, TAKEN_2 = 12, 0      # the one count: 12 of 12 asks done, 0 of 12 lines of talk acted on


if __name__ == "__main__":
    unittest.main()
