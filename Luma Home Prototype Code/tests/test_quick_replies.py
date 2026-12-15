"""The first word as soon as it can be said (the owner, Dec 15: "we need almost instant responses").

Measured first, on a Mac Studio with the stock 4B and the same nine things said: the first word came 3.6 s in, in the
middle (0.5 to 9.1 s), because an ordinary question took five trips through the brain and the reply after a quick side
question read Luma's three thousand tokens of instructions again. One trip and instructions kept: 0.8 s (0.4 to 1.6).
These tests hold the two switches; the seconds were measured on the Mac, not here."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from luma import config
from luma.llm import inference


def env(**values):
    clean = {k: v for k, v in os.environ.items() if k not in ("LUMA_DEVICE_TIER", "LUMA_BUDGET_PARTS", "LUMA_EXTRA_LOOKS")}
    clean.update(values)
    return mock.patch.dict(os.environ, clean, clear=True)


class ARealBrainOnAComputer(unittest.TestCase):
    def setUp(self):
        from luma.agent.runtime import Agent
        from luma.memory.store import Store
        self.dir = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.dir.name) / "s.db", Path(self.dir.name) / "k")
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.use_model, self.agent.planner = True, None   # as a real brain is reached: no stand-in planner
        fast = mock.patch("luma.llm.brain.slow_here", return_value=False)
        here = mock.patch.object(self.agent, "_one_trip", return_value=False)
        fast.start(); here.start()
        self.addCleanup(fast.stop); self.addCleanup(here.stop)
        self.addCleanup(self.dir.cleanup); self.addCleanup(self.store.close)

    def test_the_first_word_comes_after_one_trip(self):
        with env(LUMA_DEVICE_TIER="computer"):
            self.assertTrue(config.quick())
            for look in ("think_first", "deliberate", "deep_mind"):
                self.assertFalse(self.agent._extra_look(look), look)

    def test_a_time_alone_is_not_rewritten_first_and_a_job_still_is(self):
        with env(LUMA_DEVICE_TIER="computer"):
            self.assertFalse(self.agent._worth_understanding("what should i cook tonight"))
            self.assertFalse(self.agent._worth_understanding("dinner with sam at 6"))
            self.assertTrue(self.agent._worth_understanding("text sam at 6"))

    def test_the_owner_can_switch_each_extra_look_back_on(self):
        with env(LUMA_DEVICE_TIER="computer"):
            self.store.set_setting("think_first", True)
            self.assertTrue(self.agent._extra_look("think_first"))
            self.assertFalse(self.agent._extra_look("deliberate"), "only the one they chose")
            self.store.set_setting("deliberate", True)
            self.store.set_setting("deep_mind", True)
            self.assertTrue(self.agent._extra_look("deliberate") and self.agent._extra_look("deep_mind"))

    def test_as_a_computer_used_to_answer_for_measuring(self):
        with env(LUMA_DEVICE_TIER="computer", LUMA_EXTRA_LOOKS="1"):
            self.assertFalse(config.quick())
            for look in ("think_first", "deliberate", "deep_mind"):
                self.assertTrue(self.agent._extra_look(look), look)
            self.assertTrue(self.agent._worth_understanding("dinner with sam at 6"))

    def test_a_stand_in_brain_is_as_it_was(self):
        self.agent.planner = lambda *a, **k: {"text": "ok"}
        with env(LUMA_DEVICE_TIER="computer"):
            self.assertTrue(self.agent._extra_look("think_first"), "tests with a stand-in brain still take every look")


class ASideQuestionKeepsTheInstructions(unittest.TestCase):
    """A quick YES/NO question or a rewrite has its own short instructions. Sent alone, the engine forgets Luma's steady
    ones and the next reply reads them all again; sent after them, it reads only what's new."""
    OWN = [{"role": "system", "content": "You answer one question about a message with YES or NO."},
           {"role": "user", "content": "Did something go wrong for them?"}]

    def setUp(self):
        was = inference._steady["text"]
        inference._steady["text"] = "LUMA'S STEADY INSTRUCTIONS"
        self.addCleanup(lambda: inference._steady.__setitem__("text", was))

    def test_on_a_computer_it_starts_with_what_the_engine_already_read(self):
        with env(LUMA_DEVICE_TIER="computer"):
            sent = inference._keeping_steady(self.OWN)
        self.assertEqual(sent[0], {"role": "system", "content": "LUMA'S STEADY INSTRUCTIONS"})
        self.assertIn("You answer one question about a message with YES or NO.", sent[1]["content"])
        self.assertEqual(sent[-1], self.OWN[-1], "the question itself is untouched")

    def test_on_a_small_device_as_before(self):
        with env(LUMA_DEVICE_TIER="budget"):
            self.assertEqual(inference._keeping_steady(self.OWN)[0]["content"], "LUMA'S STEADY INSTRUCTIONS")

    def test_as_a_computer_used_to_ask_for_measuring(self):
        with env(LUMA_DEVICE_TIER="computer", LUMA_EXTRA_LOOKS="1"):
            self.assertIs(inference._keeping_steady(self.OWN), self.OWN)

    def test_before_anything_was_read_there_is_nothing_to_keep(self):
        inference._steady["text"] = None
        with env(LUMA_DEVICE_TIER="computer"):
            self.assertIs(inference._keeping_steady(self.OWN), self.OWN)


class ReadyBeforeTheFirstThingSaid(unittest.TestCase):
    """On a Mac Studio the first reply waited four seconds: the brain loaded and read Luma's instructions when somebody
    first spoke. The app has it do that when it starts, with the same instructions a turn will send."""

    def test_the_warm_up_reads_the_instructions_a_turn_on_this_machine_will_send(self):
        from luma.agent.runtime import Agent
        from luma.memory.store import Store
        with tempfile.TemporaryDirectory() as d:
            store = Store(Path(d) / "s.db", Path(d) / "k")
            agent = Agent(store=store, use_model=False)
            read = []
            for tier, compact in (("computer", False), ("budget", True)):
                with env(LUMA_DEVICE_TIER=tier), mock.patch.object(inference, "warm", side_effect=lambda steady: read.append(steady) or {"warmed": True}):
                    self.assertEqual(agent._warm_brain(), {"warmed": True})
                    from luma.llm import prompts
                    from luma.agent import mind
                    memories = [{"mind": True, "self": True, "text": mind.self_line(store.setting("self_model"))}]
                    steady, _ = prompts.build_plan_parts(memories, {}, agent.mode, prompts.normalize_profile(agent.profile), "", compact=compact)
                    self.assertEqual(read[-1], steady, tier)
            self.assertNotEqual(read[0], read[1], "a computer's instructions aren't a small device's cut-down ones")
            store.close()

    def test_the_app_warms_a_real_brain_when_it_starts(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "luma" / "control" / "server.py").read_text(encoding="utf-8")
        self.assertIn("agent._warm_brain()", source)
        self.assertIn("name='luma-brain-warm'", source)


if __name__ == "__main__":
    unittest.main()
