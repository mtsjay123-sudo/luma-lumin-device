"""Which of a computer's extras goes the $250 way, one at a time (Dec 9).

Runs 120 and 121 put the same code through Human Test v2 on both settings: the stock 4B scored 229 of 255 on the $250
setting and 214 on the computer setting, where four things change together. LUMA_BUDGET_PARTS lets a run take one of them
the $250 way and leave the rest, so a run can say which one costs the brain. Nothing in Luma sets it."""
import os
import unittest
from unittest import mock

from luma import config
from luma.llm import inference


def env(**values):
    """LUMA_EXTRA_LOOKS=1 is a computer as it answered until Dec 15, which is what these parts were measured against: since
    then a computer takes the looks, the rewrite and the kept instructions the $250 way by itself (tests/test_quick_replies.py)."""
    clean = {k: v for k, v in os.environ.items() if k not in ("LUMA_DEVICE_TIER", "LUMA_BUDGET_PARTS", "LUMA_EXTRA_LOOKS")}
    clean.update({"LUMA_EXTRA_LOOKS": "1"}, **values)
    return mock.patch.dict(os.environ, clean, clear=True)


class AsBudget(unittest.TestCase):
    def test_a_budget_device_takes_every_part_the_budget_way(self):
        with env(LUMA_DEVICE_TIER="budget"):
            self.assertTrue(all(config.as_budget(p) for p in config.BUDGET_PARTS))
            self.assertTrue(inference.compact())
            self.assertEqual(config.default_context_size(), 4096)

    def test_a_computer_takes_none_unless_named(self):
        with env(LUMA_DEVICE_TIER="computer"):
            self.assertFalse(any(config.as_budget(p) for p in config.BUDGET_PARTS))
            self.assertFalse(inference.compact())
            self.assertEqual(config.default_context_size(ram_gb=32), 8192)

    def test_one_part_named_changes_that_part_only(self):
        with env(LUMA_DEVICE_TIER="computer", LUMA_BUDGET_PARTS="notes"):
            self.assertTrue(inference.compact())
            self.assertFalse(config.as_budget("looks"))
            self.assertEqual(config.default_context_size(ram_gb=32), 8192)
        with env(LUMA_DEVICE_TIER="computer", LUMA_BUDGET_PARTS=" Window , looks"):
            self.assertEqual(config.default_context_size(ram_gb=32), 4096)
            self.assertTrue(config.as_budget("looks"))
            self.assertFalse(inference.compact())

    def test_a_tier_asked_for_by_name_is_answered_for_that_tier(self):
        with env(LUMA_DEVICE_TIER="computer", LUMA_BUDGET_PARTS="window"):
            self.assertEqual(config.default_context_size(tier="computer", ram_gb=32), 8192)


class TheLooks(unittest.TestCase):
    def test_looks_named_means_no_extra_look_from_a_real_brain(self):
        import tempfile
        from pathlib import Path
        from luma.agent.runtime import Agent
        from luma.memory.store import Store
        with tempfile.TemporaryDirectory() as d:
            store = Store(Path(d) / "s.db", Path(d) / "k")
            agent = Agent(store=store, use_model=False)
            agent.use_model, agent.planner = True, None   # as a real brain is reached: no stand-in planner
            with mock.patch("luma.llm.brain.slow_here", return_value=False), mock.patch.object(agent, "_one_trip", return_value=False):
                with env(LUMA_DEVICE_TIER="computer"):
                    self.assertTrue(agent._extra_look("think_first"))
                    self.assertTrue(agent._worth_understanding("dinner with sam at 6"))
                with env(LUMA_DEVICE_TIER="computer", LUMA_BUDGET_PARTS="looks"):
                    self.assertFalse(agent._extra_look("think_first"))
                    self.assertFalse(agent._extra_look("deep_mind"))
                    self.assertTrue(agent._worth_understanding("dinner with sam at 6"))
                with env(LUMA_DEVICE_TIER="computer", LUMA_BUDGET_PARTS="rewrite"):
                    self.assertTrue(agent._extra_look("think_first"))
                    self.assertFalse(agent._worth_understanding("dinner with sam at 6"))   # a time alone isn't enough
                    self.assertTrue(agent._worth_understanding("text sam at 6"))           # something to do still is
                store.set_setting("think_first", True)
                with env(LUMA_DEVICE_TIER="computer", LUMA_BUDGET_PARTS="looks"):
                    self.assertTrue(agent._extra_look("think_first"))   # the owner's own choice comes first
            store.close()


if __name__ == "__main__":
    unittest.main()
