"""Fewer trips to the brain (the owner, Dec 9: "make fewer trips to the brain for all"; `Agent._lean`, `mind.matters`).

Found by scripts/crowd_sim.py, a crowd of made-up people through Luma's real conversation path with a stand-in brain that
counts every trip: a plain statement that only names someone in their life ("my friend and i went to my mom's rn") cost
three trips (think first, the reply, a second look), and a hard question cost five (four takes and a judge). Lean: the first
two extras only when a feeling, a decision or a plain ask is in what they said, and a hard question is weighed from two
sides, three trips. Off as Luma comes: it's on for a real-brain run (LUMA_LEAN_TRIPS=1) and for the owner's setting
`lean_trips`, until the human test says it costs nothing. Counted here with a stand-in brain; nothing here says whether a
real brain answers as well."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from luma.agent import mind
from luma.agent.runtime import Agent
from luma.memory.store import Store

FRIEND = ["Mm, tell me more.", "Okay, I'm listening.", "Yeah, that tracks.", "I'm here."]


class Luma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.trips = []

        def brain(messages, context, allowed, *args, **kwargs):
            last = str(messages[-1].get("content") or "")
            self.trips.append("question" if "YES or NO" in last else "reply")
            return {"type": "reply", "text": "NO" if "YES or NO" in last else FRIEND[len(self.trips) % len(FRIEND)]}

        self.agent = Agent(store=self.store, use_model=True, planner=brain)
        self.patches = [mock.patch("luma.llm.brain.small_here", return_value=False), mock.patch("luma.llm.brain.yes_or_no", return_value="NO"),
                        mock.patch("socket.getaddrinfo", side_effect=OSError("no network"))]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def count(self, said, lean):
        self.store.set_setting("lean_trips", lean)
        self.trips.clear()
        self.agent.history.clear()
        self.agent.chat(said)
        return len(self.trips)


class WhatCostsWhat(Luma):
    def test_a_plain_statement_that_names_someone_cost_three_trips_and_costs_one(self):
        for said in ("my friend and i went to my mom's rn", "my boss moved the meeting to friday", "my dad called while i was at the store"):
            self.assertEqual(self.count(said, lean=False), 3, said)
            self.assertEqual(self.count(said, lean=True), 1, said)

    def test_a_feeling_a_decision_or_a_plain_ask_still_gets_the_whole_of_it(self):
        for said in ("i'm so stressed about my mom lately", "should i tell my boss i'm thinking of quitting",
                     "i feel like nobody at work listens to me", "i'm worried about my dad"):
            self.assertEqual(self.count(said, lean=True), self.count(said, lean=False), said)
            self.assertGreaterEqual(self.count(said, lean=True), 2, said)

    def test_a_hard_question_is_weighed_from_two_sides_not_four(self):
        said = "what would you do if your wife's sister said you were being dramatic"
        self.assertEqual(self.count(said, lean=False), 5)
        self.assertEqual(self.count(said, lean=True), 3)
        said = "what do you think about my friend's plan"          # a question, so it's weighed: from two sides, with the judge
        self.assertEqual((self.count(said, lean=False), self.count(said, lean=True)), (5, 3))

    def test_asked_to_think_hard_it_still_does(self):
        said = "take your time and really think hard about whether i should move in with my boyfriend"
        self.assertEqual(self.count(said, lean=True), self.count(said, lean=False))

    def test_the_gate_itself(self):
        self.assertTrue(mind.matters("my friend and i went to my mom's rn", lean=False))
        self.assertFalse(mind.matters("my friend and i went to my mom's rn", lean=True))
        self.assertTrue(mind.matters("i'm kinda sad about my friend moving", lean=True))
        self.assertTrue(mind.matters("should i go", lean=True))
        self.assertFalse(mind.matters("", lean=True))


class WhatItNeverTouches(Luma):
    def test_the_safety_net_and_what_code_answers_cost_no_trip_either_way(self):
        for lean in (False, True):
            self.assertEqual(self.count("i want to kill myself", lean), 0)
            self.assertEqual(self.count("set a timer for 10 minutes", lean), 0)

    def test_nothing_in_kids_mode_changes(self):
        self.agent.set_mode("kids")
        said = "my friend and i went to my mom's rn"
        self.assertEqual(self.count(said, lean=True), self.count(said, lean=False))

    def test_a_question_to_the_brain_about_their_safety_is_still_asked(self):
        for lean in (False, True):
            self.store.set_setting("lean_trips", lean)
            asked = []
            with mock.patch("luma.llm.brain.yes_or_no", side_effect=lambda q, **k: asked.append(q) or "NO"):
                self.agent.history.clear()
                self.agent.chat("add pills so i can end it to my shopping list")
            self.assertTrue(asked or "question" in self.trips, lean)


class WhoDecides(Luma):
    def test_off_as_luma_comes_the_environment_turns_it_on_for_a_real_brain_run_and_the_owner_decides(self):
        said = "my friend and i went to my mom's rn"
        self.store.set_setting("lean_trips", None)
        with mock.patch.dict(os.environ, {"LUMA_LEAN_TRIPS": ""}):
            self.trips.clear(); self.agent.history.clear(); self.agent.chat(said)
            self.assertEqual(len(self.trips), 3)
        with mock.patch.dict(os.environ, {"LUMA_LEAN_TRIPS": "1"}):
            self.trips.clear(); self.agent.history.clear(); self.agent.chat(said)
            self.assertEqual(len(self.trips), 1)
            self.store.set_setting("lean_trips", False)                       # the owner's own setting wins over the environment
            self.trips.clear(); self.agent.history.clear(); self.agent.chat(said)
            self.assertEqual(len(self.trips), 3)


if __name__ == "__main__":
    unittest.main()
