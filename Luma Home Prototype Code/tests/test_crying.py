"""Someone is crying (luma.agent.feelings.CRYING; luma.agent.humor.LAUGH). The bare word "crying" was laughing slang
wherever it stood, so "my mom called me this morning crying" was told to the brain as "They're laughing: be funny
back", and with no brain running the reply was "😂 Okay, keep going." Found Dec 8 by a pressure test of something else.

Lines written first: tests/crying_lines.py. Built on: real crying told as a laugh 7 → 0 of 12, and told "no jokes" 5 →
12 of 12; the slang still a laugh 10 of 10. A second pair, counted once: 6 → 0 of 10 and 4 → 10 of 10; 8 of 8 slang
lines still a laugh. Same hand, the same hour. 0 of 269 turns of Human Test v2 are told anything different."""
import tempfile
import unittest
from pathlib import Path

import crying_lines as lines
from luma.agent import feelings, humor
from luma.agent.runtime import Agent
from luma.memory.store import Store


def funny(line):
    return "be funny back" in humor.turn_note(line)


class RealCryingIsNeverALaugh(unittest.TestCase):
    def test_the_lines_it_was_built_on(self):
        self.assertEqual([line for line in lines.C_REAL if funny(line) or "No jokes" not in humor.turn_note(line)], [])
        self.assertEqual([line for line in lines.C_LAUGH if not funny(line)], [])

    def test_the_second_pair_holds_where_it_was_counted(self):
        self.assertEqual(sum(funny(line) for line in lines.D_REAL), 0)
        self.assertEqual(sum("No jokes" in humor.turn_note(line) for line in lines.D_REAL), 10)
        self.assertEqual(sum(funny(line) for line in lines.D_LAUGH), 8)

    def test_tears_of_joy_arent_low(self):
        # ("i cried when i got the job" is read as low by an older pattern, before and after this: not fixed here.)
        for line in ("i'm crying happy tears, she said yes", "tears of joy, i passed", "i had a good cry and feel better", "i'm so happy i'm crying"):
            felt = feelings.read(line) or {}
            self.assertNotEqual(felt.get("family"), "low", line)
            self.assertNotIn("feeling low", humor.turn_note(line), line)

    def test_with_no_brain_nobody_crying_gets_a_laugh(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        for line in ("my mom called me this morning crying", "i woke up crying", "my kid came home crying"):
            reply = agent.chat(line)["text"]
            self.assertNotRegex(reply, r"[😂🤣💀]|keep going|lol", line)
            self.assertIn("I'm here", reply, line)


if __name__ == "__main__":
    unittest.main()
