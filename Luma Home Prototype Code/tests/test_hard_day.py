"""Hard moments said plainly that the rules read as nothing until Dec 6 ("today wrecked me. my manager tore my report
apart in front of everyone", "my landlord is raising the rent again and i can't afford it"): feelings.FED_UP, HURT and
OVERWHELMED. Lines in tests/hard_day_lines.py, written before: 0 -> 8 of 8 read, 0 of 8 look-alikes taken. A second
pair written after and counted once, same hand the same hour and close in shape (an easy number): 6 of 6, 0 of 6."""
import unittest

import hard_day_lines as L
from luma.agent import feelings


def read(text):
    return bool(feelings.read(text))


class HardDaySaidPlainly(unittest.TestCase):
    def test_built_on(self):
        self.assertEqual([t for t in L.HARD if not read(t)], [])
        self.assertEqual([t for t in L.NOT_HARD if read(t)], [])

    def test_second_pair_counted_once(self):
        self.assertGreaterEqual(sum(map(read, L.HARD_2)), 6)
        self.assertEqual(sum(map(read, L.NOT_HARD_2)), 0)


if __name__ == "__main__":
    unittest.main()
