"""A rewrite never invents the ask (Dec 9).

On a computer, a message with a time in it is rewritten by a brain into one clear instruction before Luma answers. Run 121,
the stock 4B on the computer setting: "up at 2am again just me and the ceiling fan" came back as a reminder, and Luma said
"Got it. I'll remind you to wake up tomorrow at 2 AM." Every name and number in the rewrite was theirs, so the check on
details (`_adds_details`) let it through; what was made up was the request. Now, when the message asks for nothing, the
rewrite's request has to be one of their words, or one slip from it ("remnd", "shedule", "emial"); a tense isn't
("called", "texted": something that happened). An answer to Luma's own question may borrow its words.

Lines written first in tests/rewrite_invents_lines.py. Built on A: talk turned into a job 12 → 0 of 12, asks kept 12 of 12.
B, counted once: 9 of 10 caught and 0 of 10 asks dropped; the one missed ("can't sleep, it's 3am ...") was an older reader
taking "can't" for "can you?", fixed afterwards (`ASKING`), so as it stands 10 of 10."""
import tempfile
import unittest
from pathlib import Path

from luma.agent.runtime import Agent, asks_for_something
from luma.memory.store import Store
from rewrite_invents_lines import ASKS_A, ASKS_B, TALK_A, TALK_B


class Luma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)

    def dropped(self, said, rewrite):
        return self.agent._adds_details(rewrite, said) or self.agent._invents_the_ask(rewrite, said)


class TheCheck(Luma):
    def test_the_details_alone_never_saw_these(self):
        self.assertEqual(sum(self.agent._adds_details(r, s) for s, r in TALK_A + TALK_B), 0)

    def test_talk_with_a_time_in_it_is_never_made_a_job(self):
        self.assertEqual([s for s, r in TALK_A if not self.dropped(s, r)], [])

    def test_a_request_typed_fast_is_still_believed(self):
        self.assertEqual([s for s, r in ASKS_A if self.dropped(s, r)], [])

    def test_the_set_counted_once(self):
        self.assertGreaterEqual(sum(self.dropped(s, r) for s, r in TALK_B), 9)
        self.assertEqual([s for s, r in ASKS_B if self.dropped(s, r)], [])

    def test_a_tense_is_something_that_happened(self):
        self.assertTrue(self.dropped("my mom called at 10 tonight crying", "Call my mom at 10pm tonight."))
        self.assertTrue(self.dropped("he texted me at midnight lol", "Text him at 12am."))

    def test_an_answer_to_lumas_question_may_borrow_its_words(self):
        self.agent.history += [{"role": "user", "content": "i keep oversleeping"},
                               {"role": "assistant", "content": "Want me to set an alarm? What time?"}]
        self.assertFalse(self.dropped("6am", "Set an alarm for 6am."))

    def test_cant_is_not_can_you(self):
        self.assertFalse(asks_for_something("can't sleep, it's 3am and the house is so quiet"))
        self.assertFalse(asks_for_something("didn't sleep at all"))
        self.assertTrue(asks_for_something("can you set an alarm"))
        self.assertTrue(asks_for_something("what's the weather"))

    def test_chat_and_a_question_back_are_left_alone(self):
        self.assertFalse(self.agent._invents_the_ask("CHAT", "up at 2am again"))
        self.assertFalse(self.agent._invents_the_ask("ASK: Want me to set an alarm?", "up at 2am again"))


class ThroughTheChatPath(Luma):
    def chat(self, said, rewrite):
        asked = []

        def planner(messages, context, allowed, cancel_event=None, **kwargs):
            content = str(messages[-1].get("content"))
            if content.endswith("Answer YES or NO only."):
                return {"text": "NO"}
            if content.startswith("Rewrite the LAST message"):
                asked.append(content)
                return {"type": "reply", "text": rewrite}
            return {"type": "reply", "text": "2am and the fan for company. What's keeping you up?"}
        planner.understands = True
        self.agent.use_model, self.agent.planner = True, planner
        return self.agent.chat(said), asked

    def test_the_run_121_line_sets_nothing(self):
        out, asked = self.chat("up at 2am again just me and the ceiling fan", "Remind me to wake up tomorrow at 2am.")
        self.assertTrue(asked)
        self.assertNotIn("remind", str(out.get("text")).lower())
        self.assertEqual(self.store.all("task", 1000), [])

    def test_a_real_request_typed_fast_is_still_done(self):
        out, asked = self.chat("remnd me 2 call sam @ 5", "Remind me at 5pm to call Sam.")
        self.assertEqual([r["title"] for r in self.store.all("task", 1000)], ["Call Sam"])


if __name__ == "__main__":
    unittest.main()
