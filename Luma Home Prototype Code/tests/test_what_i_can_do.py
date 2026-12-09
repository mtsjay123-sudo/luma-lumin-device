"""Asked "what can you do", Luma says a short answer out loud and offers the rest (Dec 9). The crowd simulation, a million
made-up people: the whole list, 448 words, about three minutes out loud on a lamp, was 89,147 turns "far too long to say".
The whole list is for "everything you can do", "the full list", or a yes as the very next thing said."""
import tempfile
import unittest
from pathlib import Path

from luma.agent import abilities
from luma.agent.runtime import Agent
from luma.memory.store import Store


class WhatICanDo(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)

    def say(self, text):
        return self.agent.chat(text)["text"]

    def test_asked_plainly_the_answer_is_short_enough_to_say(self):
        out = self.say("what can you do")
        self.assertTrue(out.startswith("Here's what I can do"))
        self.assertLessEqual(len(out.split()), 60)
        self.assertTrue(out.endswith("Want the whole list?"))

    def test_a_yes_right_after_gets_the_whole_list(self):
        self.say("what can you do")
        self.assertGreater(len(self.say("yes").split()), 200)

    def test_a_bare_ok_is_not_a_yes(self):
        # the crowd, Dec 9: "ok" after the offer got all 448 words; it's how people say "got it"
        self.say("what can you do")
        self.assertLess(len(self.say("ok").split()), 200)

    def test_a_yes_later_doesnt(self):
        self.say("what can you do")
        self.say("what time is it")
        self.assertLess(len(self.say("yes").split()), 200)

    def test_asked_for_everything_gets_everything(self):
        for said in ("tell me everything you can do", "what can you do? the full list"):
            self.assertGreater(len(self.say(said).split()), 200, said)

    def test_the_short_one_says_nothing_luma_cant(self):
        self.assertNotIn("unlock", abilities.SHORT.lower())
        self.assertIn("with your OK", abilities.SHORT)
        self.assertIn("once you connect them", abilities.short({}))
        self.assertEqual(abilities.short({"mail": True, "calendar": True}), abilities.SHORT)


if __name__ == "__main__":
    unittest.main()
