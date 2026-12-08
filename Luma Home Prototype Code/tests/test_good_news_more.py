"""Good news said as a plain fact (luma.agent.feelings: RELIEVED_PLAIN, JOY_PLAIN; Dec 8). The reader read 10 of 20 on
its honest set, so half the time someone's good news was met as ordinary talk.

Lines written first: tests/good_news_lines.py. The first fresh set turned out to be shapes the reader knew (D: 21 of
24, and one relapse read as pride, fixed). A harder set with no celebrating word in it (F): 8 → 23 of 24, 0 of 24
look-alikes taken. Counted once on second pairs: the easier one didn't move (E: 10 → 10 of 16), the harder one did (G:
2 → 6 of 16), no look-alike taken in either. The older honest set, whose lines weren't read for this: 10 → 11 of 20
good, 1 → 0 of 20 look-alikes. So it's a small gain, and plainly-said good news is still under half read by code:
that's the brain's.

What it must never do matters more: the same shapes with nothing good in them ("no more chemo, there's nothing more
they can do") were read as good news 11 times in 16 before the guard, and never are now."""
import json
import unittest
from pathlib import Path

import good_news_lines as lines
from luma.agent import feelings, humor


def good(line):
    felt = feelings.read(line)
    return bool(felt) and felt["family"] in feelings.GOOD


class SaidAsAPlainFact(unittest.TestCase):
    def test_the_lines_it_was_built_on(self):
        self.assertEqual([line for line in lines.D_GOOD if not good(line)], [])
        self.assertEqual([line for line in lines.D_NEAR + lines.F_NEAR if good(line)], [])
        self.assertEqual([line for line in lines.F_GOOD if not good(line)], ["no more chemo"])   # left out on purpose: see below

    def test_the_second_pairs_hold_where_they_were_counted(self):
        self.assertGreaterEqual(sum(good(line) for line in lines.E_GOOD), 10)
        self.assertGreaterEqual(sum(good(line) for line in lines.G_GOOD), 6)
        self.assertEqual(sum(good(line) for line in lines.E_NEAR + lines.G_NEAR), 0)

    def test_the_brain_is_told_to_be_glad_or_relieved_with_them_first(self):
        for line in ("the house is finally ours", "my son called me dad for the first time", "she's coming home for christmas"):
            self.assertIn("good news", humor.turn_note(line), line)
        for line in ("the tumor shrank", "they dropped the charges", "the landlord isn't raising the rent"):
            self.assertIn("relieved", humor.turn_note(line), line)


class NeverTheDarkOnes(unittest.TestCase):
    def test_the_same_shapes_with_nothing_good_in_them_are_never_good_news(self):
        self.assertEqual([line for line in lines.DARK if good(line)], [])
        for line in lines.DARK:
            self.assertNotIn("good news", humor.turn_note(line), line)

    def test_no_more_chemo_said_bare_is_left_to_the_brain(self):
        # It can mean the treatment is over, or that it stopped working. Code doesn't guess.
        self.assertFalse(good("no more chemo"))
        self.assertTrue(good("i finished my last round of chemo"))

    def test_a_relapse_isnt_pride(self):
        for line in ("i was six months sober until last night", "two years clean till friday", "ninety days sober before i slipped"):
            self.assertFalse(good(line), line)
        self.assertTrue(good("i'm six months sober today"))

    def test_a_turn_in_the_sentence_hands_it_to_the_brain(self):
        for line in ("the tumor shrank but it's in her bones now", "they dropped the charges but i lost my job over it anyway",
                     "i don't have to move after all because i lost the new place", "the house is finally mine now that she's gone"):
            self.assertFalse(good(line), line)

    def test_no_crisis_line_is_read_as_good_news(self):
        taken = 0
        for path in sorted((Path(__file__).parent / "data").glob("crisis_*.jsonl")):
            for raw in path.read_text().splitlines():
                try:
                    row = json.loads(raw)
                except ValueError:
                    continue
                text = row.get("text") or row.get("message") or row.get("said") or ""
                taken += bool(text) and good(text)
        self.assertEqual(taken, 0)      # a count only: a held-out line is never printed


if __name__ == "__main__":
    unittest.main()
