"""Asked a name, the next message is kept as the answer only when it could be one (the crowd simulation, Dec 9: Luma had
asked "what's your sister's name?" and "sleep token was playing att the gym bro" was kept as her name)."""
import tempfile
import unittest
from pathlib import Path

from luma.agent.runtime import Agent
from luma.memory.store import Store


class ASentenceIsNotAName(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)

    def answer(self, said, about="my sister's name"):
        self.agent.asked_about = {"about": about, "at": self.agent.clock()}
        return self.agent._asked_answer(said, said.lower())

    def test_a_sentence_is_never_kept_as_a_name(self):
        for said in ("sleep token was playing att the gym bro", "my boss just said the meeting moved", "we went to the lake again lol"):
            self.assertIsNone(self.answer(said), said)

    def test_a_name_still_is(self):
        for said, name in (("priya", "Priya"), ("her name is dana", "Dana"), ("Mary Ann Lee", "Mary Ann Lee")):
            out = self.answer(said)
            self.assertIsNotNone(out, said)
            self.assertIn(name, out["text"], said)


if __name__ == "__main__":
    unittest.main()
