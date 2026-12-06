"""The memory vault through the relay's real code: a Luma in Python, the relay in node (api/_lib/luma-vault.js), speaking
through the same client a device uses (LumaCloud), from getting its credential to getting its days back on a new
device. Skipped where there's no node. One machine, no network: what a device would send over HTTPS is handed to the
relay's routes directly. The table in the real database isn't made yet, so this is as far as a round has gone."""
import datetime
import json
import shutil
import subprocess
import tempfile
import unittest
import zoneinfo
from pathlib import Path

from luma.agent.runtime import FOREVER, Agent
from luma.integrations.luma_cloud import LumaCloud
from luma.memory import timeline, vault
from luma.memory.store import Store

HERE = Path(__file__).resolve().parent
Z = zoneinfo.ZoneInfo("America/New_York")
T0 = datetime.datetime(2026, 12, 4, 10, 0, tzinfo=Z).timestamp()


@unittest.skipUnless(shutil.which("node"), "needs node, for the relay's own code")
class ThroughTheRelay(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = [T0]
        self.relay = subprocess.Popen(["node", str(HERE / "homes_relay.mjs"), str(int(T0 * 1000))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.sent = []
        self.luma = self.home("a")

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

    def home(self, name, key_from=None):
        root = Path(self.temp.name) / name
        root.mkdir()
        if key_from:
            shutil.copy(Path(self.temp.name) / key_from / "k", root / "k")           # what the owner's backup carries
        store = Store(root / "s.db", root / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        agent.clock, agent.zone = (lambda: self.now[0]), Z
        agent.cloud = LumaCloud(store, env={"LUMA_CLOUD_URL": "https://relay.example"}, request=self.request, clock=lambda: self.now[0])
        return agent

    def pass_time(self, seconds):
        """The device's clock and the relay's move together: a home's proof is good for two minutes of the relay's time,
        so a device whose clock is further off than that can't reach its box (a real limit, as with home to home)."""
        self.now[0] += seconds
        self.ask(tick=int(seconds * 1000))

    def say(self, *lines):
        for line in lines:
            self.luma.chat(line)
            self.pass_time(300)

    def held(self):
        return self.ask(vault=True)["body"]

    def test_from_the_yes_to_a_locked_copy_and_back_onto_a_new_device(self):
        self.luma.set_presence("diary_days", FOREVER)
        self.say("i left the spare key under the blue flowerpot by the back door", "my flight to denver is on the 19th")
        self.luma._vault_round(wait=True)
        self.assertEqual((self.sent, self.held()["devices"]), ([], 0))                 # no yes: the relay has never heard of this Luma
        vault.say_yes(self.luma, vault.WORDS["version"])
        self.luma._vault_round(wait=True)
        self.assertEqual(self.sent[0][0], "device-register")                           # its credential, on the strength of the yes
        self.assertFalse(vault.view(self.luma)["trouble"])
        rows = self.held()["rows"]
        self.assertEqual(len(rows), 2)                                                 # the day, and its month's index
        for row in rows:                                                               # everything the relay holds, all of it
            self.assertEqual(sorted(row), ["blob", "box", "bytes", "name", "updated_at"])
            self.assertEqual(row["box"], vault.box(self.luma.store))
            self.assertEqual(row["bytes"], len(row["blob"]))
        # What the device sent, and what the relay keeps of it: not a word, and no name that says which day. (The relay
        # does know when a record was saved, by its own clock: that's said on the yes screen.)
        everything = json.dumps([[row["box"], row["name"], row["blob"]] for row in rows]) + json.dumps(self.sent)
        for word in ("flowerpot", "denver", "spare", "2026-12-04", "tl:"):
            self.assertNotIn(word, everything)

        # forgotten at home: forgotten there
        self.luma.forget_about("the spare key")
        self.pass_time(3601)
        self.luma._vault_round(wait=True)
        names = {row["name"] for row in self.held()["rows"]}
        self.assertEqual(names, {vault.name_of(self.luma.store, ident) for ident, _ in self.luma.store.names(vault.KINDS)})

        # a new device, restored from the owner's backup (the same key), gets its days back
        new = self.home("b", key_from="a")
        new.cloud.register("Luma")
        self.assertEqual(vault.pull(new, new.cloud.vault())["back"], 2)
        self.assertEqual([m["you"] for m in timeline.on(new.store, "2026-12-04")], ["my flight to denver is on the 19th"])

        # taking the yes back empties the box
        self.luma.cloud.connected()
        self.assertEqual(vault.take_back(self.luma, self.luma.cloud.vault()), {"emptied": 2, "owed": False})
        self.assertEqual(self.held()["rows"], [])

    def test_another_home_cant_reach_this_ones_box(self):
        self.luma.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        vault.say_yes(self.luma, vault.WORDS["version"])
        self.luma._vault_round(wait=True)
        other = self.home("other")
        other.cloud.register("Luma")
        self.assertEqual(other.cloud.vault().names(vault.proof(other.store, self.now[0])), [])       # its own box: empty
        forged = {**vault.proof(other.store, self.now[0]), "box": vault.box(self.luma.store)}        # asking for this home's box
        got = self.ask(route="vault-names", headers=other.cloud._auth(), body=forged)
        self.assertEqual((got["status"], got["body"]["error"]), (403, "not_this_home"))
        stale = vault.proof(self.luma.store, self.now[0] - 3600)                                     # a proof from an hour ago
        self.assertEqual(self.ask(route="vault-names", headers=self.luma.cloud._auth(), body=stale)["status"], 403)
        self.assertEqual(self.ask(route="vault-names", headers={}, body=vault.proof(self.luma.store, self.now[0]))["status"], 401)

    def test_a_device_whose_clock_is_far_off_is_told_plainly_and_nothing_is_lost(self):
        self.luma.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        vault.say_yes(self.luma, vault.WORDS["version"])
        self.now[0] += 900                                                             # the device's clock runs a quarter of an hour fast
        self.luma._vault_round(wait=True)
        self.assertTrue(vault.view(self.luma)["trouble"])
        self.assertEqual(self.held()["rows"], [])
        self.assertEqual(timeline.stats(self.luma.store)["moments"], 1)
        self.now[0] -= 900
        self.luma._vault_at = 0.0
        self.luma._vault_round(wait=True)                                              # set right, and the copy goes
        self.assertEqual(len(self.held()["rows"]), 2)
        self.assertFalse(vault.view(self.luma)["trouble"])


if __name__ == "__main__":
    unittest.main()
