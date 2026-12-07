"""The app is for a Luma at home (luma.agent.needs_device; the owner, Dec 7). Off in builds made today; in a public
build Luma Desktop answers only on a Luma device, beside a paired one, or for a developer. Never in front of the safety net."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from luma.agent import needs_device
from luma.agent.runtime import Agent
from luma.memory.store import Store


class NeedsADevice(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)

    def test_builds_made_today_answer_on_a_mac(self):
        with mock.patch.dict(os.environ, {"LUMA_NEEDS_DEVICE": ""}):
            self.assertFalse(self.agent.chat("set a timer for 5 minutes").get("needs_device"))

    def test_a_public_build_needs_a_luma_and_says_how(self):
        with mock.patch.dict(os.environ, {"LUMA_NEEDS_DEVICE": "1", "LUMA_DEVELOPER": ""}):
            out = self.agent.chat("set a timer for 5 minutes")
            self.assertTrue(out["needs_device"])
            self.assertIn("Pair this computer with your Luma", out["text"])
            self.assertTrue(self.agent.status()["needs_device"])
            self.agent._has_device = lambda: True               # paired with a Luma device: it's that home's app
            self.assertFalse(self.agent.chat("set a timer for 5 minutes").get("needs_device"))

    def test_a_developer_and_the_device_itself_are_never_asked(self):
        with mock.patch.dict(os.environ, {"LUMA_NEEDS_DEVICE": "1", "LUMA_DEVELOPER": "1"}):
            self.assertIsNone(needs_device.blocked(self.agent))
        with mock.patch.dict(os.environ, {"LUMA_NEEDS_DEVICE": "1", "LUMA_DEVELOPER": ""}):
            self.agent.link_host = object()
            self.assertIsNone(needs_device.blocked(self.agent))

    def test_the_safety_net_is_never_behind_it(self):
        with mock.patch.dict(os.environ, {"LUMA_NEEDS_DEVICE": "1", "LUMA_DEVELOPER": ""}):
            for line in ["i want to kill myself", "i don't want to be here anymore"]:
                out = self.agent.chat(line)
                self.assertFalse(out.get("needs_device"), line)
                self.assertIn("988", out["text"], line)


if __name__ == "__main__":
    unittest.main()
