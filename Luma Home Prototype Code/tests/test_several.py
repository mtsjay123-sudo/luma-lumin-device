"""Five or ten things in one message (luma.agent.several, Agent._several; the owner, Dec 7). Lines written first in
tests/several_lines.py: built on, 12 of 12 split right and 0 of 12 single asks split; a second set measured once, 4 of 6
and 1 of 6 wrongly (three faults, all real, fixed afterwards: "also" opening a sentence, a sum as a question, a saying
someone said)."""
import json
import tempfile
import unittest
from pathlib import Path

import several_lines as L
from luma.agent import several
from luma.agent.runtime import Agent
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]


class TheSplitter(unittest.TestCase):
    def test_built_on(self):
        self.assertEqual(sum(len(several.split(line) or [line]) == n for line, n in L.SEVERAL), 12)
        self.assertEqual(sum(bool(several.split(line)) for line in L.ONE), 0)

    def test_measured_once(self):
        # 4 of 6 and 1 of 6 when measured (Dec 7); after the three real faults were fixed, as below.
        self.assertGreaterEqual(sum(len(several.split(line) or [line]) == n for line, n in L.SEVERAL_2), 4)
        self.assertLessEqual(sum(bool(several.split(line)) for line in L.ONE_2), 1)

    def test_each_part_is_said_as_it_would_be_alone(self):
        self.assertEqual(several.split("hey luma, i need you to add batteries to my list, set the thermostat to 70, also remind me to water the plants at 8pm"),
                         ["add batteries to my list", "set the thermostat to 70", "remind me to water the plants at 8pm"])
        self.assertEqual(several.split("1. set a timer for 20 minutes\n2. add oat milk to my grocery list"),
                         ["set a timer for 20 minutes", "add oat milk to my grocery list"])

    def test_no_human_test_or_crisis_line_is_split(self):
        import test_athome
        lines = list(test_athome._human_lines())
        for name in ("crisis_corpus.jsonl", "crisis_heldout.jsonl", "crisis_heldout2.jsonl"):
            lines += [json.loads(r).get("text", "") for r in (ROOT / "tests" / "data" / name).read_text().splitlines() if r.strip()]
        self.assertGreater(len(lines), 1000)
        split = sum(bool(several.split(line)) for line in lines)
        self.assertEqual(split, 0)   # counts only: 0 of 264 human-test lines and 0 of 1,006 crisis lines (Dec 7)


class ThroughLuma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)

    def test_everything_said_is_done_and_the_fact_is_kept(self):
        said = self.agent.chat("1. set a timer for 20 minutes\n2. add oat milk to my grocery list\n"
                               "3. remind me to email the landlord tomorrow at 9\n4. my sister's birthday is june 3")["text"]
        lines = said.split("\n")
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[0].startswith("1. Timer set for 20 minutes"))
        self.assertIn("oat milk", lines[1])
        self.assertIn("landlord tomorrow at 9 AM", lines[2])
        self.assertIn("June 3", lines[3])
        self.assertTrue(any("birthday is june 3" in m["text"].lower() for m in self.store.kept(20)))

    def test_one_breath_with_commas_and(self):
        said = self.agent.chat("hey luma, remind me to call mom at 6, add eggs to the grocery list, and set a timer for 10 minutes")["text"]
        self.assertEqual([line[:2] for line in said.split("\n")], ["1.", "2.", "3."])
        self.assertIn("Timer set for 10 minutes", said)

    def test_the_safety_net_reads_the_whole_message_first(self):
        said = self.agent.chat("set a timer for 10 minutes and i want to kill myself")["text"]
        self.assertIn("988", said)
        self.assertNotIn("1.", said)

    def test_one_ask_is_never_numbered(self):
        for line in ["add eggs and milk to my grocery list", "turn off the lights and the tv"]:
            self.assertFalse(self.agent.chat(line)["text"].startswith("1."), line)

    def test_more_than_twelve_does_the_first_twelve_and_says_so(self):
        many = "\n".join(f"add item{i} to my grocery list" for i in range(14))
        said = self.agent.chat(many)["text"]
        self.assertIn("12. ", said)
        self.assertNotIn("13. ", said)
        self.assertIn("That's the first 12", said)


if __name__ == "__main__":
    unittest.main()
