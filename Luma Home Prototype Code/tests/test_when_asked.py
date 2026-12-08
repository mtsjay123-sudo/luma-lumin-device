"""Luma asked "When should I remind you?" and they said something else (Dec 8, found by trying it, with no brain).
"remind me to call sam" / "how many ounces in a cup" got "When should I remind you to call Sam how many ounces in a
cup?", and "at 5pm" said after it was lost. Whatever they said next was swallowed as the answer.

Now a question or a request of their own is answered and the question about when still stands; the time in their
answer is read and nothing else ("can you make it tonight at 8" put "can you make it" in the reminder's name); a bare
"how about 6" is six in the evening; and a feeling with "today" in it isn't an answer about when.

Every line is said at ten past five on a Tuesday morning (NOW, on Luma's own clock, never the machine's). Until then
these tests read the machine's clock: after three in the afternoon, New York, a reminder "at 3" is said back as
"tomorrow at 3 PM", and after five "at 5pm" as "tomorrow at 5 PM". Luma is right both times; the tests looked for the
words it uses earlier in the day."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from luma.agent.runtime import Agent
from luma.memory.store import Store

NOW = datetime(2026, 12, 8, 5, 10, tzinfo=ZoneInfo("America/New_York")).timestamp()   # Tuesday, 5:10 AM


class AskedWhen(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False, now=lambda: NOW)

    def say(self, *lines):
        out = [self.agent.chat(line) for line in lines]
        return [str(r.get("text") or r.get("summary") or "") for r in out]

    def reminders(self):
        return [row["title"] for row in self.store.all("task", 100)]

    def test_another_question_is_answered_and_the_reminder_still_waits(self):
        asked, ounces, clock, done = self.say("remind me to call sam", "how many ounces in a cup", "what time is it", "at 5pm")
        self.assertIn("When should I remind you", asked)
        self.assertIn("8 fluid ounces", ounces)
        self.assertNotIn("remind", ounces.lower())
        self.assertTrue(clock.startswith("It's"))
        self.assertIn("remind you to call Sam at 5 PM", done)
        self.assertEqual(self.reminders(), ["Call Sam"])

    def test_a_request_of_their_own_in_between_doesnt_lose_it(self):
        for between, answer in (("set a timer for 5 minutes", "tomorrow at 9"), ("play some jazz", "friday at 3"), ("add milk to my grocery list", "tonight")):
            self.setUp()
            _, other, done = self.say("remind me to call sam", between, answer)
            self.assertNotIn("call Sam", other, between)
            self.assertIn("remind you to call Sam", done, between)
            self.assertEqual(self.reminders(), ["Call Sam"], between)

    def test_only_the_time_in_their_answer_is_taken(self):
        for answer in ("can you make it tonight at 8", "um maybe tomorrow morning", "at 5pm thanks", "tomorrow at 9 please", "friday works", "in an hour",
                       "how about 6", "7:30", "noon"):
            self.setUp()
            _, done = self.say("remind me to call sam", answer)
            self.assertIn("remind you to call Sam", done, answer)
            self.assertEqual(self.reminders(), ["Call Sam"], answer)     # nothing of "can you make it" in its name

    def test_a_feeling_with_a_time_word_in_it_isnt_an_answer(self):
        for line in ("i'm so tired today", "my mom called me this morning crying"):
            self.setUp()
            _, reply = self.say("remind me to call sam", line)
            self.assertEqual(self.reminders(), [], line)
            self.assertNotIn("Got it", reply, line)

    def test_what_to_be_reminded_of_is_still_just_said(self):
        _, done = self.say("remind me at 5", "call sam")
        self.assertIn("remind you to call Sam at 5 PM", done)

    def test_someone_who_might_not_be_safe_is_never_an_answer(self):
        _, reply = self.say("remind me to call sam", "i want to die")
        self.assertIn("988", reply)
        self.assertEqual(self.reminders(), [])

    def test_a_reminder_with_and_then_in_it_is_one_reminder_said_whole(self):
        (done,) = self.say("remind me to pick up the kids and then go to the store at 3")
        self.assertIn("pick up the kids and then go to the store at 3 PM", done)
        self.assertEqual(len(self.reminders()), 1)


if __name__ == "__main__":
    unittest.main()
