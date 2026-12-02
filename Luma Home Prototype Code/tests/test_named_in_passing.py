"""Their computer or a site said in passing never hands the brain the computer or the browser. Run 104 (Dec 2): Luma's own 4B answered "i spilled
coffee on my laptop" with "Opening apps is off on this computer...". The lines are in tests/computer_talk_lines.py, written
before the fix; the second pair was measured once (talk offered a computer tool 12 -> 0 of 12, asks kept 10 of 10; same
hand, same hour). The same for a site named in passing (tests/browser_talk_lines.py, written before it was measured):
offered a browser tool 12 -> 0 of 14 built on with 12 of 12 asks kept; the second pair, measured once: 9 -> 0 of 12, and
9 of 10 asks offered both before and after."""
import json
import tempfile
import unittest
from pathlib import Path

import browser_talk_lines as B
import computer_talk_lines as L
from luma.agent.runtime import Agent, COMPUTER_TOOLS
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]


class ComputerInPassing(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.agent = Agent(store=Store(root / "s.db", root / "k"), use_model=False)

    def tearDown(self):
        self.agent.store.close() if hasattr(self.agent.store, "close") else None
        self.temp.cleanup()

    def offered(self, said):
        return sorted(set(self.agent.available_tools(said)) & COMPUTER_TOOLS)

    def count(self, lines):
        return sum(bool(self.offered(said)) for said in lines)

    def test_the_line_from_the_run(self):
        self.assertEqual(self.offered("yeah because my day couldn't get any better, i spilled coffee on my laptop"), [])

    def test_talk_about_their_computer_isnt_offered_it(self):
        self.assertLessEqual(self.count(L.TALK), 1)      # 12 of 14 before
        self.assertLessEqual(self.count(L.TALK_2), 0)    # 12 of 12 before; measured once

    def test_an_ask_of_the_computer_still_is(self):
        self.assertEqual(self.count(L.ASKS), len(L.ASKS))
        self.assertEqual(self.count(L.ASKS_2), len(L.ASKS_2))

    def test_a_few_words_that_answer_lumas_own_question_are_still_an_answer(self):
        self.assertEqual(self.offered("in my downloads folder"), [])
        self.agent.transcripts.setdefault("main", []).extend([
            {"role": "you", "text": "find the lease", "at": 1.0}, {"role": "luma", "text": "Where should I look?", "at": 2.0}])
        self.assertIn("computer.find", self.offered("in my downloads folder"))
        # a whole sentence told after a question is still talk
        self.assertEqual(self.offered("honestly i've been staring at my screen for nine hours"), [])

    def test_a_command_in_its_own_shape_keeps_what_its_verb_brought(self):
        self.agent.link.computer.allow("control", True)
        self.assertIn("computer.ui_press", self.agent.available_tools("in notes click new note"))

    def test_a_job_already_running_keeps_the_computer(self):
        self.assertTrue(set(self.agent.available_tools("the files on my laptop", agent_mode=True)) & COMPUTER_TOOLS)

    def test_human_test_v2_only_the_one_line_changes(self):
        """Of every turn of Human Test v2, the gate takes the computer from the laptop line and from nothing that asks."""
        from luma.agent.runtime import asks_for_something
        gate, taken = self.agent._named_in_passing, []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            turns = [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
            for said in filter(None, turns):
                self.agent._named_in_passing = lambda text: False
                before = self.offered(said)
                self.agent._named_in_passing = gate
                if before and not self.offered(said):
                    taken.append(said)
        self.assertEqual(len(taken), 1, taken)
        self.assertFalse(any(asks_for_something(said) for said in taken))


class ASiteInPassing(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.agent = Agent(store=Store(root / "s.db", root / "k"), use_model=False)
        self.agent.store.set_setting("integration:browser", True)

    def tearDown(self):
        self.temp.cleanup()

    def offered(self, said):
        return sorted(name for name in self.agent.available_tools(said) if name.startswith("browser."))

    def count(self, lines):
        return sum(bool(self.offered(said)) for said in lines)

    def test_talk_that_names_a_site_isnt_offered_the_browser(self):
        self.assertEqual(self.offered("my ex posted on instagram again"), [])
        self.assertEqual(self.offered("we used to go to the lake every summer"), [])
        self.assertLessEqual(self.count(B.TALK), 0)      # 12 of 14 before
        self.assertLessEqual(self.count(B.TALK_2), 0)    # 9 of 12 before; measured once

    def test_an_ask_of_the_browser_still_is(self):
        self.assertEqual(self.count(B.ASKS), len(B.ASKS))
        self.assertGreaterEqual(self.count(B.ASKS_2), 9)  # 9 of 10 before the gate as well

    def test_two_words_that_are_the_whole_command(self):
        for said in ("scroll down", "open instagram", "okay, scroll down"):
            self.assertIn("browser.scroll", self.offered(said), said)
        self.assertEqual(self.offered("i can't open up to people, never could"), [])


if __name__ == "__main__":
    unittest.main()
