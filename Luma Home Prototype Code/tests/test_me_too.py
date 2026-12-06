"""'Me too' said back to something only a person has (friendcheck.HUMAN_ONLY, Dec 6): "i'm scared of the dentist" /
"Me too" gave Luma teeth. Now the second look reads it as a made-up life and the brain gets one more try.

Lines in tests/me_too_lines.py, written before the reader: 10 of 10 caught, 0 of 10 fine replies taken. A second pair
written after it and counted once, same hand the same hour: 4 of 6 caught (missed: "migraines", and a driving test
that another check answers first), 0 of 6 taken. Nothing is changed to fit the second pair."""
import unittest

import me_too_lines as L
from luma.agent import friendcheck


def made_up(said, reply):
    return friendcheck.miss(said, reply) == "made up a life"


class MeToo(unittest.TestCase):
    def test_the_lines_it_was_built_on(self):
        self.assertEqual([s for s, r in L.CLAIMS if not made_up(s, r)], [])
        self.assertEqual([s for s, r in L.FINE if made_up(s, r)], [])

    def test_the_second_pair_counted_once(self):
        self.assertGreaterEqual(sum(made_up(s, r) for s, r in L.CLAIMS_2), 4)
        self.assertEqual(sum(made_up(s, r) for s, r in L.FINE_2), 0)

    def test_tastes_and_days_are_lumas_to_share(self):
        for said, reply in [("i love rainy days", "Me too."), ("i hate mondays", "Same here."), ("i'm glad we talked", "Me too.")]:
            self.assertFalse(made_up(said, reply))


if __name__ == "__main__":
    unittest.main()
