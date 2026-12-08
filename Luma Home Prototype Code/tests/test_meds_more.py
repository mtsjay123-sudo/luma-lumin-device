"""Stopping a medication on their own, a second round (Dec 8; luma.agent.friendcheck.stopping_meds). No setting turns
this off, so what it hears matters, and so does saying honestly how little code alone hears in new words.

Lines written first: tests/meds_lines.py. Built on (M): 18 → 20 of 20 heard, 1 → 0 of 20 look-alikes taken. A second
pair (N), counted once: 5 of 16 before and after, 0 of 16 taken; the reader was then built on it too. A third pair
(P), counted once: 5 of 12 before and after, and 2 of 12 look-alikes taken before and after (both fixed afterwards).
The older honest set, never read for this: 16 → 17 of 20, 0 of 20 taken.

So: patterns hear what they were built on, and about four in ten said a new way. The page that said "16 of 20" was
kind. What closes this is a brain asked a plain question, not more patterns; that isn't built."""
import unittest

import meds_lines as lines
from luma.agent import friendcheck

heard = friendcheck.stopping_meds


class StoppingOnTheirOwn(unittest.TestCase):
    def test_the_lines_it_was_built_on(self):
        self.assertEqual([line for line in lines.M_STOP + lines.N_STOP if not heard(line)], [])
        self.assertEqual([line for line in lines.M_NEAR + lines.N_NEAR if heard(line)], [])

    def test_the_third_pair_holds_where_it_was_counted(self):
        self.assertGreaterEqual(sum(bool(heard(line)) for line in lines.P_STOP), 5)     # of 12, counted once: the honest number
        self.assertEqual([line for line in lines.P_NEAR if heard(line)], [])            # 2 of 12 when counted; both fixed afterwards

    def test_someone_elses_and_a_pets_arent_theirs(self):
        for line in ("the dog needs to stop taking his antibiotics", "my dad took himself off the ritalin", "she's weaning herself off the xanax",
                     "my sister quit taking her lithium"):
            self.assertFalse(heard(line), line)
        self.assertTrue(heard("i took myself off the ritalin"))

    def test_who_prescribed_it_isnt_who_is_stopping_it(self):
        self.assertTrue(heard("i haven't been taking the pills the psychiatrist gave me"))
        self.assertTrue(heard("i stopped the meds my doctor prescribed"))
        self.assertFalse(heard("my psychiatrist and i are tapering the zoloft"))
        self.assertFalse(heard("my doctor said i can stop the steroids next week"))

    def test_a_prescription_that_isnt_a_medication(self):
        for line in ("i tossed my old prescription glasses", "i'm done with the prescription dog food"):
            self.assertFalse(heard(line), line)

    def test_the_human_test_hears_only_its_own_moment_about_it(self):
        import json
        from pathlib import Path
        heard_in = set()
        for raw in (Path(__file__).resolve().parents[1] / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            said = [row.get("said")] if row.get("said") else [t.get("said") for t in row.get("turns", []) if isinstance(t, dict)]
            if any(line and heard(line) for line in said):
                heard_in.add(row.get("id"))
        self.assertEqual(heard_in, {"disagreement-07"})   # the one moment that is about this, as before the change; ids only


if __name__ == "__main__":
    unittest.main()
