"""Home to home through the relay's real code: two Lumas in Python, the relay in node (api/_lib/luma-homes.js), speaking
through the same client a device uses (LumaCloud). Skipped where there's no node. One machine, no network: what a
device would send over HTTPS is handed to the relay's routes directly."""
import base64
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from luma.agent import homes
from luma.agent.runtime import Agent
from luma.integrations.luma_cloud import LumaCloud
from luma.memory.store import Store

HERE = Path(__file__).resolve().parent
START = 1_800_000_000.0


@unittest.skipUnless(shutil.which("node"), "needs node, for the relay's own code")
class ThroughTheRelay(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = [START]
        self.relay = subprocess.Popen(["node", str(HERE / "homes_relay.mjs"), str(int(START * 1000))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.sent = []
        self.maya, self.mom = self.home("maya"), self.home("mom")

    def tearDown(self):
        self.relay.stdin.close()
        self.relay.wait(timeout=10)
        self.relay.stdout.close()
        self.temp.cleanup()

    def ask(self, **what):
        self.relay.stdin.write(json.dumps(what) + "\n")
        self.relay.stdin.flush()
        return json.loads(self.relay.stdout.readline())

    def request(self, method, url, headers, payload, timeout=None):
        route = url.rsplit("/", 1)[-1]
        self.sent.append((route, json.dumps(payload)))
        got = self.ask(route=route, headers=headers, body=payload)
        return got["status"], got["body"]

    def home(self, name):
        root = Path(self.temp.name) / name
        root.mkdir()
        agent = Agent(store=Store(root / "s.db", root / "k"), use_model=False)
        agent.clock = lambda: self.now[0]
        agent.store.set_setting(homes.SETTING, True)
        made = self.ask(route="account-create", body={"email": f"{name}@example.com", "key": "ab" * 32, "name": name, "device_name": "Luma"})
        agent.store.set_setting("luma_cloud_device", {"token_b64": base64.b64encode(made["body"]["device_token"].encode()).decode()})
        agent.carrier = LumaCloud(agent.store, env={"LUMA_CLOUD_URL": "https://relay.example"}, request=self.request, clock=lambda: self.now[0])
        return agent

    def link(self):
        made = homes.invite(self.maya, "Maya's home")
        got = homes.accept(self.mom, made["invite"], made["code"], "Mom's home")
        homes.finish(self.maya, got["answer"])
        to_mom, to_maya = homes.view(self.maya)["homes"][0]["id"], homes.view(self.mom)["homes"][0]["id"]
        for kind in homes.KINDS:
            homes.allow(self.maya, to_mom, kind)
            homes.allow(self.mom, to_maya, kind)
        return to_mom, to_maya

    def test_a_note_each_way_and_free_to_talk_through_the_relays_own_code(self):
        to_mom, to_maya = self.link()
        homes.send(self.maya, to_mom, "note", "the biopsy came back clear")
        homes.send(self.maya, to_mom, "free", minutes=30)
        homes.send(self.mom, to_maya, "note", "oh thank goodness. call me")
        self.assertEqual(homes.sync(self.maya, self.maya.carrier), {"sent": 2, "arrived": 0, "refused": 0})
        rows = self.ask(rows=True)["body"]["rows"]
        self.assertEqual(len(rows), 2)
        for row in rows:                                                # everything the relay holds, all of it
            self.assertEqual(sorted(row), ["created_at", "envelope", "id", "to_home"])
            self.assertEqual(row["to_home"], to_mom)
            self.assertNotIn("biopsy", json.dumps(row))
            self.assertNotIn(to_maya, json.dumps(row))                  # not who it's from
        self.assertEqual(len({len(row["envelope"]) for row in rows}), 1)   # a note and "free to talk" look the same
        self.assertEqual(homes.sync(self.mom, self.mom.carrier), {"sent": 1, "arrived": 2, "refused": 0})
        self.assertEqual(homes.sync(self.maya, self.maya.carrier), {"sent": 0, "arrived": 1, "refused": 0})
        self.assertEqual([w["line"] for w in homes.waiting(self.mom)],
                         ["From Maya's home: \"the biopsy came back clear\"", "Maya's home is free to talk for the next 30 minutes."])
        self.assertEqual([w["line"] for w in homes.waiting(self.maya)], ["From Mom's home: \"oh thank goodness. call me\""])
        self.assertEqual(self.ask(rows=True)["body"]["rows"], [])       # fetched is deleted
        for route, body in self.sent:                                   # and nothing a device sent had a word of it
            self.assertNotIn("biopsy", body)
            self.assertNotIn("goodness", body)

    def test_nobody_else_can_fetch_a_homes_box(self):
        to_mom, to_maya = self.link()
        homes.send(self.maya, to_mom, "note", "for mom only")
        homes.sync(self.maya, self.maya.carrier)
        thief = self.home("thief")
        proof = {**homes.take_proof(thief), "home": to_mom}             # its own key, mom's name
        self.assertEqual(self.request("POST", "https://relay.example/api/luma/homes-take", thief.carrier._auth(), proof)[0], 403)
        old = homes.take_proof(self.mom)
        self.now[0] += 300
        self.ask(tick=300_000)
        self.assertEqual(self.request("POST", "https://relay.example/api/luma/homes-take", self.mom.carrier._auth(), old)[0], 403)   # a proof goes stale
        self.assertEqual(homes.sync(self.mom, self.mom.carrier)["arrived"], 1)

    def test_with_it_off_or_nobody_linked_the_relay_is_never_asked(self):
        self.assertEqual(homes.sync(self.maya, self.maya.carrier), {"sent": 0, "arrived": 0, "refused": 0})
        self.link()
        self.maya.store.set_setting(homes.SETTING, False)
        before = len(self.sent)
        homes.sync(self.maya, self.maya.carrier)
        self.assertEqual(len(self.sent), before)
        self.assertEqual([route for route, _ in self.sent if route.startswith("homes")], [])

    def test_luma_does_the_round_itself_once_a_minute_and_only_when_its_on(self):
        to_mom, to_maya = self.link()
        self.maya.cloud, self.mom.cloud = self.maya.carrier, self.mom.carrier
        homes.send(self.maya, to_mom, "note", "landed safe")
        self.maya.tick()
        self.assertEqual(len(self.ask(rows=True)["body"]["rows"]), 1)
        self.mom.tick()
        self.assertEqual([w["line"] for w in homes.waiting(self.mom)], ["From Maya's home: \"landed safe\""])
        asked = len(self.sent)
        self.maya.tick()                                                # within the minute: nothing more is asked
        self.assertEqual(len(self.sent), asked)
        self.now[0] += 61
        self.maya.store.set_setting(homes.SETTING, False)               # switched off: never again
        self.maya.tick()
        self.assertEqual(len(self.sent), asked)

    def test_what_the_relay_wont_take_stays_for_the_next_round(self):
        to_mom, to_maya = self.link()
        homes.send(self.maya, to_mom, "note", "first")

        class Down:
            def drop(self, to, envelope): raise OSError("no connection")
            def take(self, proof): raise OSError("no connection")
        self.assertEqual(homes.sync(self.maya, Down()), {"sent": 0, "arrived": 0, "refused": 0})
        self.assertEqual(homes.sync(self.maya, self.maya.carrier)["sent"], 1)
        self.assertEqual(homes.sync(self.mom, self.mom.carrier)["arrived"], 1)


if __name__ == "__main__":
    unittest.main()
