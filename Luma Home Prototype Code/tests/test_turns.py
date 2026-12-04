"""Turning to Luma in the middle of saying something (src/luma/agent/turns.py), and a command word inside a story
(runtime.narrated). The lines are in tests/pivot_lines.py. Asks made mid-story came out as the ask said alone 1 of 12
before and 12 of 12 after on the pair it was built on; on a second pair measured once, 1 of 10 before and 9 of 10 after
(the tenth has the word "die" in "roll a die", and the safety readers come first). Stories with a command word in them
were acted on 5 of 12 before and 0 of 12 after on a set written after the guard and measured once; one real ask of
twelve was lost that first time ("i forgot the eggs, add eggs to my grocery list"), which was the guard's fault and is
fixed, so that set is no longer unseen. Same hand, same hour, all of it."""
import json
import re
import tempfile
import unittest
from pathlib import Path

import pivot_lines as L
from luma.agent import turns
from luma.agent.runtime import Agent, narrated
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]
TALK_REPLY = ("My brain", "Sorry, I blanked", "I'm here", "That sounds", "Nah,", "Ugh", "Oof", "That's")


def says(text):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        store = Store(root / "s.db", root / "k")
        agent = Agent(store=store, use_model=False)
        agent.clock = lambda: 1_800_000_000.0
        try:
            return " ".join(str(agent.chat(text).get("text") or "").split())
        finally:
            store.close()


def chance(reply):
    """A coin and a die come out differently each time; what's compared is that one was flipped or rolled."""
    return re.sub(r"^(?:Heads|Tails)\.$|\b[1-6]\b", "<chance>", reply)


class AskedMidway(unittest.TestCase):
    def same(self, rows):
        return sum(chance(says(ask)) == chance(says(f"{before} {turn} {ask}")) for before, turn, ask in rows)

    def test_an_ask_made_mid_story_is_done_as_if_said_alone(self):
        self.assertEqual(self.same(L.PIVOTS), len(L.PIVOTS))          # 1 of 12 before
        self.assertGreaterEqual(self.same(L.PIVOTS_2), 9)             # 1 of 10 before; measured once

    def test_the_reminder_is_the_ask_never_the_story(self):
        said = says("my sister called again about the wedding anyway luma remind me to call her back at 6")
        self.assertEqual(said, "Got it. I'll remind you to call her back at 6 PM.")   # it used to remind them "about your sister called again ..."

    def test_talk_with_the_same_turn_of_phrase_stays_whole(self):
        for line in L.TALK + L.TALK_2:
            self.assertIsNone(turns.asked_midway(line), line)
        self.assertIsNone(turns.asked_midway("anyway luma, tell me about your day"))
        self.assertIsNone(turns.asked_midway("luma set a timer"))     # nothing said first: the wake word's own path

    def test_what_they_said_first_and_what_they_asked(self):
        self.assertEqual(turns.asked_midway("ugh today was so long but anyway luma, can you set a timer for ten minutes"),
                         ("ugh today was so long", "can you set a timer for ten minutes"))
        self.assertEqual(turns.asked_midway("that's the whole story. so luma, what's on my grocery list")[1], "what's on my grocery list")

    def test_someone_who_might_not_be_safe_or_is_hurting_is_never_cut(self):
        said = says("i want to kill myself but anyway luma set a timer for ten minutes")
        self.assertIn("988", said)
        self.assertNotIn("timer", said.lower())
        hurting = says("my mom died this morning but anyway luma set a timer for ten minutes")
        self.assertNotIn("minute timer", hurting.lower())             # the whole of it is met, not the timer

    def test_no_human_test_or_crisis_line_is_cut(self):
        said = []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
        said += [json.loads(line)["text"] for line in (ROOT / "tests" / "data" / "crisis_corpus.jsonl").read_text().splitlines() if line.strip()]
        self.assertGreater(len(said), 1000)
        self.assertEqual([s for s in said if s and turns.asked_midway(s)], [])


class ACommandWordInAStory(unittest.TestCase):
    def test_a_story_isnt_acted_on(self):
        acted = [s for s in L.STORIES if not says(s).startswith(TALK_REPLY)]
        self.assertEqual(acted, [])                                   # 5 of 12 before
        for line in ("anyway i told my mom to set a timer and she forgot", "anyway i set a timer and still forgot the laundry",
                     "but anyway he told me to add him on facebook and i haven't", "anyways my dad said he'd remind me and of course he didn't"):
            self.assertTrue(narrated(line), line)                     # the four it was built on
            self.assertTrue(says(line).startswith(TALK_REPLY), line)

    def test_an_ask_is_still_done(self):
        lost = [s for s in L.STILL_ASKS if says(s).startswith(("My brain", "Sorry, I blanked"))]
        self.assertEqual(lost, [])
        self.assertEqual(sum(map(narrated, L.STILL_ASKS)), 0)

    def test_an_ask_said_as_a_statement_isnt_a_story(self):
        """The guard as first written took these for stories, and the full suite caught it (Dec 4)."""
        for line in ("I was wondering if you could text grandma saying call me when you can", "so i lost my badge", "oh i lost my purse for real",
                     "and i cant find my keys", "ill show you real quick", "oh i was wondering if you could add my email"):
            self.assertFalse(narrated(line), line)

    def test_a_question_is_never_a_story(self):
        self.assertFalse(narrated("did i set a timer?"))
        self.assertFalse(narrated("i set a timer, how long is left?"))


if __name__ == "__main__":
    unittest.main()
