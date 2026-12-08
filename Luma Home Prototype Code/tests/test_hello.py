"""A hello back (Agent._hello). Found by the stress test on a new seed (Dec 8, seed 4411, a brain too slow to answer):
"good morning" and then "gm" both got "Evening, Riley! What's going on?". Two faults in one line: Luma answered
"Evening" over someone who'd said morning, and said the same hello twice running."""
import datetime
import tempfile
import unittest
from pathlib import Path

from luma.agent.runtime import Agent
from luma.memory.store import Store


class AHelloBack(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)

    def at(self, hour):
        when = datetime.datetime(2026, 12, 8, hour, 0, tzinfo=self.agent.zone).timestamp()
        self.agent.clock = lambda: when

    def said(self, text):
        return self.agent.chat(text)["text"]

    def test_never_evening_to_someone_who_said_morning_and_never_a_false_morning(self):
        self.at(20)
        for hello in ("good morning", "gm", "morning", "good morning luma"):
            reply = self.said(hello)
            self.assertNotIn("Evening", reply, hello)
            self.assertNotIn("Morning", reply, hello)       # it isn't morning: Luma doesn't say it is
        self.at(8)
        for hello in ("good evening", "evening"):
            reply = self.said(hello)
            self.assertNotIn("Morning", reply, hello)
            self.assertNotIn("Evening", reply, hello)

    def test_when_they_agree_with_the_clock_it_says_it_back(self):
        self.at(8)
        self.assertTrue(any("Morning" in self.said("good morning") for _ in range(12)))
        self.at(20)
        self.assertTrue(any("Evening" in self.said("good evening") for _ in range(12)))

    def test_never_the_same_hello_twice_running(self):
        for hour in (8, 14, 20, 2):
            self.at(hour)
            last = None
            for hello in ["good morning", "gm", "hello", "hi", "hey luma", "good evening", "hello", "hi"] * 3:
                reply = self.said(hello)
                self.assertNotEqual(reply, last, (hour, hello))
                last = reply


if __name__ == "__main__":
    unittest.main()
