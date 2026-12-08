"""The Higgsfield connector (the owner, Dec 8: "install a Higgsfield connector to Luma ... so they can connect their
Higgsfield to use their models"). It's one of Luma's ready-made connectors: Higgsfield's own address, signed in to on
Higgsfield's page, with only the tools for making things brought in out of the hundreds it offers. What's made spends
the owner's own credits there, so a picture, a video or a sound always waits for their yes; looking (the balance, a
cost) runs on its own; nothing that buys is offered at all, and a connected app's tool that pays takes two steps.

Tried against a stand-in of a very big app (tests/fixtures/mcp/studio_server.py): the real Higgsfield needs the owner's
own sign-in, which nobody but them can give. No Claude connector: Anthropic doesn't let another app sign people in with
their Claude account, only with a paid key from its developer console, and Luma thinks at home (CLAUDE.md, rule 6)."""
import sys
import tempfile
import unittest
from pathlib import Path

from test_dots_features import agent_with
from luma.agent import runtime, yeses
from luma.integrations import connectors
from luma.integrations.connectors import HIGGSFIELD_MCP, PRESETS, StdioTransport

STUDIO = Path(__file__).parent / "fixtures" / "mcp" / "studio_server.py"


class TheConnector(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.agent, self.store = agent_with(Path(self.temp.name))
        # Higgsfield's address, answered by the stand-in on this machine: the sign-in itself is Higgsfield's page.
        self.real = connectors.Connectors._transport
        connectors.Connectors._transport = lambda hub, config: StdioTransport(sys.executable, [str(STUDIO)])
        self.app = self.agent.connectors.add("Higgsfield", preset="higgsfield", token="stand-in")
        self.agent.enable("connectors", True)

    def tearDown(self):
        connectors.Connectors._transport = self.real
        self.agent.connectors.close()
        runtime.register_connector_tools({})
        self.store.close()
        self.temp.cleanup()

    def test_it_is_a_ready_made_connector_at_higgsfields_own_address(self):
        spec = next(p for p in PRESETS if p["id"] == "higgsfield")
        self.assertEqual((spec["url"], spec["needs"]), ("https://mcp.higgsfield.ai/mcp", "signin"))
        self.assertEqual(HIGGSFIELD_MCP, spec["url"])
        self.assertIn("Higgsfield", [p["name"] for p in self.agent.connectors.presets()], "it shows in the apps' list of connectors")
        self.assertIn("always ask first", spec["about"])

    def test_only_the_tools_for_making_things_are_brought_in(self):
        names = {t["name"] for t in self.app["tools"]}
        self.assertEqual(names, {"balance", "models_explore", "estimate_video_cost", "generate_image", "generate_video", "generate_audio", "jobs_wait"})
        self.assertFalse(names & {"purchase_credits", "cancel_trial_auto_renewal", "gpu_rent", "tiktok_publish"}, "nothing that buys, rents or posts")

    def test_looking_runs_on_its_own_and_making_waits_for_a_yes(self):
        seen = self.agent.propose("mcp.higgsfield.balance", {"prompt": ""})
        self.assertIn("120 credits", seen["text_from_app"])
        asked = self.agent.propose("mcp.higgsfield.generate_image", {"prompt": "a lamp at dusk"})
        self.assertEqual(asked["state"], "pending", "it spends their credits: their yes first")
        done = self.agent.confirm(asked["action"], asked["confirm_token"])
        self.assertIn("Made picture 1: a lamp at dusk", done["text_from_app"])

    def test_nothing_is_made_in_kids_mode(self):
        self.agent.set_mode("kids")
        with self.assertRaises(ValueError):
            self.agent.propose("mcp.higgsfield.generate_image", {"prompt": "a lamp at dusk"})


class AnAppsToolThatPays(unittest.TestCase):
    def test_its_card_on_the_phone_says_what_and_where(self):
        self.assertEqual(yeses._what("mcp.paypal.create_payment", {}), ("“create payment” in paypal", "do “create payment” in paypal"))

    def test_a_connected_apps_paying_tool_is_a_payment(self):
        for tool in ("mcp.higgsfield.purchase_credits", "mcp.paypal.create_payment", "mcp.stripe.create_refund", "mcp.shop.checkout_cart",
                     "mcp.bank.transfer_funds", "mcp.x.renew_subscription"):
            self.assertTrue(yeses.is_payment(tool, {}), tool)
        for tool in ("mcp.higgsfield.generate_image", "mcp.higgsfield.balance", "mcp.notion.create_page", "mcp.linear.update_issue",
                     "mcp.stripe.list_customers", "mcp.notes.create_note"):
            self.assertFalse(yeses.is_payment(tool, {}), tool)


if __name__ == "__main__":
    unittest.main()
