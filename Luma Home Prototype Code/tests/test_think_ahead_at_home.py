"""Thinking ahead at a pause, with the brain at home (the owner, Dec 15: "think ahead at a pause ... we need the fastest
replies").

Until that day only the cloud brain could start on the words so far, and the cloud brain is parked, so nothing ever
started early. Now a brain at home does: it answers in one trip, so the start is the reply itself. And without the
Smart Turn model the plain 0.9 s silence timer gives a head start at 0.3 s, so the waiting is used.
What these hold is the logic. How long a spoken turn really takes was measured apart, on the owner's Mac."""
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from luma.agent.runtime import Agent
from luma.audio import turn
from luma.llm import brain, inference
from luma.memory.store import Store


class ABrainAtHomeStartsEarly(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.agent = Agent(store=self.store, use_model=True)
        self.asked, self.said = [], []
        self.gate = threading.Event()
        self.gate.set()

        def plan(messages, memories, tools, mode, profile=None, cancel_event=None, on_text=None, tier=None, effort=None, **more):
            self.asked.append(messages[-1]["content"])
            words = ["That sounds ", "like a long one. ", "Did you get a break?"]
            for word in words:
                self.gate.wait(5)
                if cancel_event is not None and cancel_event.is_set():
                    raise inference.GenerationCancelled("stopped")
                if on_text:
                    on_text(word)
            return {"type": "reply", "text": "".join(words)}
        env = {k: v for k, v in os.environ.items() if k not in ("LUMA_EXTRA_LOOKS", "LUMA_DEVICE_TIER", "LUMA_BUDGET_PARTS")}
        self.patches = [mock.patch.dict(os.environ, env, clear=True), mock.patch.object(brain, "use_cloud", return_value=False),
                        mock.patch.object(brain, "plan", side_effect=plan), mock.patch.object(brain, "rewrite", return_value="CHAT"),
                        mock.patch.object(brain, "yes_or_no", return_value="NO"), mock.patch.object(brain, "slow_here", return_value=False)]
        for patch in self.patches:
            patch.start()

    def tearDown(self):
        for patch in reversed(self.patches):
            patch.stop()
        self.store.close()
        self.temp.cleanup()

    def settle(self):
        ahead = self.agent._ahead
        if ahead is not None:
            ahead["done"].wait(5)

    def test_it_starts_on_the_words_so_far_and_the_turn_uses_that_start(self):
        self.assertIsNone(self.store.setting("early_start", None), "nobody switched anything on")
        self.assertTrue(self.agent.think_ahead("it was a long shift, we were short two people"))
        self.settle()
        out = self.agent.chat("it was a long shift, we were short two people", on_text=self.said.append)
        self.assertIn("long one", out["text"])
        self.assertEqual(self.asked, ["it was a long shift, we were short two people"], "the brain was asked once: the start was the reply")
        self.assertEqual(self.store.setting("early_starts"), {"started": 1, "used": 1})
        self.assertTrue("".join(self.said).startswith("That sounds"), "and what it had written was said at once")

    def test_they_carried_on_and_the_start_is_thrown_away(self):
        self.gate.clear()
        self.assertTrue(self.agent.think_ahead("it was a long shift"))
        self.assertTrue(self.agent.forget_ahead())
        self.gate.set()
        out = self.agent.chat("it was a long shift and then my car wouldn't start")
        self.assertIn("long one", out["text"])
        self.assertEqual(self.asked[-1], "it was a long shift and then my car wouldn't start")
        self.assertEqual(self.store.setting("early_starts")["wasted"], 1)

    def test_half_a_sentence_starts_nothing(self):
        for half in ("i went to the store because", "so then my", "and"):
            self.assertFalse(self.agent.think_ahead(half), half)
        self.assertEqual(self.asked, [])

    def test_the_safety_net_is_never_started_early(self):
        self.assertFalse(self.agent.think_ahead("i want to kill myself"))
        out = self.agent.chat("i want to kill myself")
        self.assertIn("988", out["text"])
        self.assertEqual(self.asked, [], "the fixed reply, before any brain")

    def test_the_owner_can_switch_it_off_and_kids_mode_never_starts_early(self):
        self.store.set_setting("early_start", False)
        self.assertFalse(self.agent.think_ahead("it was a long shift"))
        self.store.set_setting("early_start", True)
        self.store.set_setting("mode", "kids")
        self.assertFalse(self.agent.think_ahead("it was a long shift"))
        self.assertEqual(self.asked, [])

    def test_a_computer_as_it_was_took_several_trips_and_never_started_early(self):
        with mock.patch.dict(os.environ, {"LUMA_EXTRA_LOOKS": "1"}):
            self.assertFalse(self.agent.think_ahead("it was a long shift"))


class TheSilenceIsUsed(unittest.TestCase):
    """With no Smart Turn model the turn ended after 0.9 s of silence and nothing was heard until then."""

    def test_the_plain_timer_alone_ends_the_turn_at_its_one_pause(self):
        ending, silence = turn.ending_for(False)
        self.assertEqual(silence, turn.PLAIN_MS)
        self.assertTrue(ending.paused(b"sound"), "the detector already waited the whole 0.9 s")

    def test_with_a_head_start_the_pause_is_heard_at_300_ms_and_the_turn_ends_when_it_always_did(self):
        now = {"t": 100.0}
        ending, silence = turn.ending_for(False, head_start=True)
        ending.clock = lambda: now["t"]
        self.assertEqual(silence, turn.PAUSE_MS)
        self.assertFalse(ending.paused(b"sound"), "held open: they may be done, and Luma can start on the words so far")
        now["t"] += 0.5
        self.assertFalse(ending.timed_out(), "0.3 s heard and 0.5 s held is 0.8 s: not yet")
        now["t"] += 0.15
        self.assertTrue(ending.timed_out(), "0.9 s of silence in all, as before")
        self.assertAlmostEqual(turn.PAUSE_MS / 1000 + ending.hold, turn.PLAIN_MS / 1000)

    def test_they_kept_talking_and_the_same_turn_goes_on(self):
        now = {"t": 5.0}
        ending, _ = turn.ending_for(False, head_start=True)
        ending.clock = lambda: now["t"]
        ending.paused(b"sound")
        ending.resumed()
        now["t"] += 5
        self.assertFalse(ending.timed_out())

    def test_with_the_model_nothing_changes(self):
        ending, silence = turn.ending_for(True, head_start=True)
        self.assertEqual(silence, turn.PAUSE_MS)
        self.assertEqual(ending.hold, turn.HOLD_S)
        self.assertIs(ending.decide, turn.finished)


class TheFirstClauseIsSaidEarly(unittest.TestCase):
    def test_on_as_luma_comes_and_the_owner_or_the_environment_can_say_no(self):
        from luma import orchestrator

        class Settings:
            def __init__(self, value): self.value = value
            def setting(self, key, default=None): return default if self.value is None else self.value
        clean = {k: v for k, v in os.environ.items() if k != "LUMA_FIRST_CLAUSE"}
        with mock.patch.dict(os.environ, clean, clear=True):
            self.assertTrue(orchestrator.first_clause_on(Settings(None)))
            self.assertTrue(orchestrator.first_clause_on(None))
            self.assertFalse(orchestrator.first_clause_on(Settings(False)))
        with mock.patch.dict(os.environ, dict(clean, LUMA_FIRST_CLAUSE="0"), clear=True):
            self.assertFalse(orchestrator.first_clause_on(Settings(None)))
        with mock.patch.dict(os.environ, dict(clean, LUMA_FIRST_CLAUSE="1"), clear=True):
            self.assertTrue(orchestrator.first_clause_on(Settings(False)))


if __name__ == "__main__":
    unittest.main()
