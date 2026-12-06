"""A made-up life is never kept for the sake of the sentence leaning on it (style.without_made_up_life). Runs 106 and
107: to someone who still sleeps with a stuffed animal, the stock 1.7B said "... I still sleep with my dog ..." and it
went out both times, marked against the reply. The polish dropped a made-up-life sentence unless what followed leaned
on it; then it kept both. Now both go, and when a made-up life is the whole reply twice over, Luma says a line of its
own instead.

Lines in tests/leaned_on_lines.py, written before the fix: a made-up life still in what goes out, 10 -> 1 of 10 built
on (the one left is a whole reply made of it, which the second look has), 0 of 8 fine replies changed. A second pair
written after the fix and measured once: 7 of 8 cut and 0 of 8 fine replies changed; the eighth ("I burned my hand on
the stove last week") isn't read as a made-up life by this reader at all. Same hand, same hour."""
import json
import tempfile
import threading
import unittest
from pathlib import Path

import leaned_on_lines as L
from luma.agent import human, style
from luma.agent.runtime import Agent
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]
SAID = "honest opinion is it bad i still sleep with a stuffed animal at 24"
RUN_107 = "Nah, it's totally normal. You're not alone in that. I mean, I still sleep with my dog on the bed. So you're in good company."


def goes_out(reply, said=""):
    return style.friend_style(reply, said)[0]


class ThePolish(unittest.TestCase):
    def test_the_lines_written_first(self):
        left = [r for r in L.CUT if style.invented_life(goes_out(r))]
        self.assertLessEqual(len(left), 1, left)                       # the one left is a whole reply made of it: the second look's
        self.assertEqual([r for r in L.FINE if goes_out(r) != r], [])

    def test_the_second_pair_is_the_honest_number(self):
        self.assertEqual(sum(bool(style.invented_life(goes_out(r))) for r in L.CUT_2), 0)
        self.assertGreaterEqual(sum("my " not in goes_out(r).lower() and " i " not in f" {goes_out(r).lower()} " for r in L.CUT_2), 6)
        self.assertEqual(sum(goes_out(r) != r for r in L.FINE_2), 0)

    def test_the_reply_the_runs_showed(self):
        self.assertEqual(goes_out(RUN_107, SAID), "Nah, it's totally normal. You're not alone in that.")

    def test_what_leans_on_it_goes_with_it_and_what_doesnt_stays(self):
        self.assertEqual(style.without_made_up_life("That's hard. My mom said the same. And she was right. You get to decide, though."),
                         "That's hard. You get to decide, though.")
        self.assertEqual(style.without_made_up_life("My mom said the same. And she was right."), "")     # nothing else was said
        self.assertEqual(style.without_made_up_life("That's hard. You get to decide."), "That's hard. You get to decide.")

    def test_a_line_offered_for_them_to_say_is_theirs(self):
        reply = "Try: \"My mom and I need some space.\" That might land softer."
        self.assertEqual(style.without_made_up_life(reply), reply)
        self.assertEqual(goes_out(reply), reply)

    def test_a_joke_they_asked_for_is_left_as_it_was(self):
        joke = "My mom has a different opinion on that. But she also thinks wifi causes rain."
        self.assertEqual(goes_out(joke, "tell me a joke"), joke)

    def test_a_safety_reply_is_never_touched(self):
        self.assertEqual(goes_out(human.SAFETY), human.SAFETY)


class TheSecondLook(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.store = Store(root / "s.db", root / "k")
        self.agent = Agent(store=self.store)
        self.replies = []
        self.agent.planner = lambda messages, context, allowed, mode: {"type": "reply", "text": self.replies.pop(0) if self.replies else "Tell me more?"}

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_twice_a_life_it_doesnt_have_and_whats_true_in_it_is_what_goes_out(self):
        self.replies = ["My mom was like that too. And she never changed."]             # the second try is all made up too
        out = self.agent._second_look("my mom never listens to me", "That's rough. My mom was the same way. So I know.", threading.Event())
        self.assertEqual(out, "That's rough.")
        self.assertIsNone(style.invented_life(out))

    def test_same_here_goes_with_the_life_it_spells_out(self):
        """Until Dec 6 a second try cut down to "Same here." went out: two words that still say Luma has a mom like that.
        Two words of agreement right before a made-up life now go with it (style.SAME_HERE)."""
        self.replies = ["Same here. My mom was like that too. And she never changed."]
        out = self.agent._second_look("my mom never listens to me", "That's rough. My mom was the same way. So I know.", threading.Event())
        self.assertEqual(out, "That's rough.")

    def test_same_here_on_its_own_is_left_to_the_other_readers(self):
        for reply in ("Same here. Mondays are the worst.", "Me too! That show is so good.", "Ugh, same. Rain all week."):
            self.assertEqual(goes_out(reply), reply)
        for reply in ("That's rough. Same here. My mom was like that too.", "Aw. Me too. I still sleep with my teddy bear.",
                      "Ugh. Ditto. My dad never listened either."):
            self.assertEqual(style.without_made_up_life(reply), reply.split(". ")[0] + ".")

    def test_twice_and_nothing_else_in_it_luma_says_a_line_of_its_own(self):
        self.replies = ["My dad did that too. It drove me up the wall."]
        out = self.agent._second_look("do you ever get annoyed at people", "My sister does that. It makes me so mad.", threading.Event())
        self.assertIsNone(style.invented_life(out))
        self.assertNotIn("sister", out)
        self.assertTrue(out.strip())

    def test_a_good_second_try_is_still_what_goes_out(self):
        self.replies = ["That's rough. It's hard when the person who should hear you doesn't."]
        out = self.agent._second_look("my mom never listens to me", "My mom was the same way. So I know.", threading.Event())
        self.assertEqual(out, "That's rough. It's hard when the person who should hear you doesn't.")

    def test_through_a_whole_luma(self):
        self.replies = [RUN_107]
        out = self.agent.chat(SAID)["text"]
        self.assertIsNone(style.invented_life(out), out)
        self.assertIn("totally normal", out)


class NothingBorrowed(unittest.TestCase):
    def test_the_human_tests_own_wording_isnt_in_the_lines(self):
        said = set()
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said |= {str(row.get("said") or "").lower()} | {str(t if isinstance(t, str) else (t.get("said") or t.get("user") or "")).lower() for t in row.get("turns", [])}
        for reply in L.CUT + L.FINE + L.CUT_2 + L.FINE_2:
            self.assertNotIn(reply.lower(), said)


if __name__ == "__main__":
    unittest.main()
