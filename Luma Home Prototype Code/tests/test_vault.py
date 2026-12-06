"""The memory vault (src/luma/memory/vault.py): a home's timeline kept a second time in Luma's database, locked so the
database can't read it. The owner, Dec 4: "setup our database so all devices always send data to the database".

What's built is what docs/STORAGE.md already required of the cloud's one job: off until the person in the home says
yes on a screen with its own words; locked on the device with a key that never leaves it; forget means forget. What
isn't built, and is the owner's decision (docs/MEMORY.md): devices that send without that yes, or send what Luma's
servers can read. The relay's half is api/_lib/luma-vault.js (tests/luma-vault.test.mjs, at the top of the repo)."""
import datetime
import json
import tempfile
import unittest
import zoneinfo
from pathlib import Path

from luma.agent.runtime import FOREVER, Agent
from luma.memory import timeline, vault
from luma.memory.store import Store

Z = zoneinfo.ZoneInfo("America/New_York")
T0 = datetime.datetime(2026, 12, 4, 10, 0, tzinfo=Z).timestamp()


class Home(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.now = [T0]
        self.store, self.agent = self.luma(self.root / "a")
        self.box = vault.Vault()

    def luma(self, folder):
        store = Store(folder / "s.db", folder / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        agent.clock, agent.zone = (lambda: self.now[0]), Z
        return store, agent

    def tearDown(self):
        self.temp.cleanup()

    def say(self, *lines):
        for line in lines:
            self.agent.chat(line)
            self.now[0] += 300

    def everything_there(self):
        return json.dumps(self.box.boxes)

    def test_as_luma_comes_nothing_leaves(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("i left the spare key under the blue flowerpot by the back door")
        self.assertFalse(vault.on(self.agent))
        self.assertEqual(vault.push(self.agent, self.box), {"sent": 0, "deleted": 0, "left": 0})
        self.assertEqual(self.box.boxes, {})                               # the carrier wasn't even asked

    def test_with_the_yes_the_days_go_locked_and_say_nothing(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("i left the spare key under the blue flowerpot by the back door", "my flight to denver is on the 19th")
        vault.say_yes(self.agent)
        self.assertEqual(vault.push(self.agent, self.box)["sent"], 2)      # the day, and its month's index
        there = self.everything_there()
        for word in ("flowerpot", "denver", "spare", "2026-12", "tl:", "moments"):
            self.assertNotIn(word, there, word)
        names = list(self.box.boxes[vault.box(self.store)])
        self.assertTrue(all(len(n) == 32 and set(n) <= set("0123456789abcdef") for n in names))
        sizes = {len(vault._unb64(blob)) for blob in self.box.boxes[vault.box(self.store)].values()}
        self.assertTrue(all(size % vault.PAD == 0 for size in sizes), sizes)   # padded: a size says little about a day
        self.assertEqual(vault.push(self.agent, self.box)["sent"], 0)      # nothing changed, nothing sent again
        self.say("one more thing about the garden")
        self.assertEqual(vault.push(self.agent, self.box)["sent"], 2)      # the day changed, and so did its month

    def test_forgetting_at_home_deletes_it_there(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("the surprise party is at the lake house")
        vault.say_yes(self.agent)
        vault.push(self.agent, self.box)
        self.assertEqual(len(self.box.boxes[vault.box(self.store)]), 2)
        self.agent.forget_about("the lake house")
        self.assertEqual(vault.push(self.agent, self.box)["deleted"], 2)
        self.assertEqual(self.box.boxes[vault.box(self.store)], {})
        self.say("something for tomorrow")
        vault.push(self.agent, self.box)
        self.agent.forget_everything()
        vault.push(self.agent, self.box)
        self.assertEqual(self.box.boxes[vault.box(self.store)], {})        # "forget everything" reaches the box too

    def test_taking_the_yes_back_empties_the_box_and_nothing_goes_again(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        vault.say_yes(self.agent)
        vault.push(self.agent, self.box)
        self.assertEqual(vault.take_back(self.agent, self.box), {"emptied": 2, "owed": False})
        self.assertEqual(self.box.boxes[vault.box(self.store)], {})
        self.say("and another")
        self.assertEqual(vault.push(self.agent, self.box)["sent"], 0)
        self.assertEqual(timeline.stats(self.store)["moments"], 2)         # what's at home stays at home

    def test_new_words_on_the_screen_and_everyone_is_asked_again(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        self.store.set_setting(vault.KEY, {"version": vault.WORDS["version"] - 1, "at": T0})   # a yes to older words
        self.assertFalse(vault.on(self.agent))
        self.assertEqual(vault.push(self.agent, self.box)["sent"], 0)

    def test_never_in_kids_mode(self):
        vault.say_yes(self.agent)
        self.agent.set_mode("kids")
        self.assertFalse(vault.on(self.agent))
        with self.assertRaises(ValueError):
            vault.say_yes(self.agent)

    def test_another_home_cant_reach_this_box_or_open_what_it_holds(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("i left the spare key under the blue flowerpot")
        vault.say_yes(self.agent)
        vault.push(self.agent, self.box)
        other_store, other = self.luma(self.root / "b")
        mine = vault.proof(self.store, self.now[0])
        theirs = vault.proof(other_store, self.now[0])
        self.assertEqual(self.box.names(theirs), [])                       # their own box, which is empty
        with self.assertRaises(Exception):
            self.box.names({**theirs, "box": mine["box"]})                 # asking for ours with their key
        name, blob = next(iter(self.box.boxes[mine["box"]].items()))
        with self.assertRaises(Exception):
            vault.open_sealed(other_store, name, blob)                     # and with the bytes in hand, they still can't
        with self.assertRaises(Exception):
            vault.open_sealed(self.store, "0" * 32, blob)                  # a record handed back under another name isn't taken

    def test_a_luma_restored_from_the_owners_backup_gets_its_days_back(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("i left the spare key under the blue flowerpot by the back door")
        self.now[0] += 86400
        self.say("the plumber is coming on thursday")
        vault.say_yes(self.agent)
        vault.push(self.agent, self.box)
        (self.root / "c").mkdir()
        (self.root / "c" / "k").write_bytes((self.root / "a" / "k").read_bytes())       # the same home's key, as a backup restores it
        new_store, new = self.luma(self.root / "c")
        self.assertEqual(vault.box(new_store), vault.box(self.store))
        self.assertEqual(vault.pull(new, self.box), {"back": 3, "wouldnt_open": 0})
        self.assertEqual(timeline.stats(new_store)["moments"], 2)
        self.assertEqual(timeline.find(new_store, "what did i say about the flowerpot", self.now[0], Z)[0]["you"],
                         "i left the spare key under the blue flowerpot by the back door")
        with self.assertRaises(ValueError):
            vault.pull(new, self.box)                                      # a Luma that holds days is never written over

    def test_the_round_runs_only_with_the_yes_and_only_signed_in(self):
        asked = []

        class Cloud:
            def connected(self_inner):
                return True

            def vault(self_inner):
                asked.append("vault")
                return self.box
        self.agent.cloud = Cloud()
        self.agent.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        self.agent._vault_round(wait=True)
        self.assertEqual(asked, [])                                        # no yes: the relay isn't asked for anything
        vault.say_yes(self.agent)
        self.agent._vault_round(wait=True)
        self.assertEqual(asked, ["vault"])
        self.agent._vault_round(wait=True)
        self.assertEqual(asked, ["vault"])                                 # once an hour
        self.now[0] += 3601
        self.agent._vault_round(wait=True)
        self.assertEqual(len(asked), 2)

    def test_what_the_apps_are_told(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        shown = vault.view(self.agent)
        self.assertEqual((shown["on"], shown["keeping"], shown["records"]), (False, 1, 2))
        self.assertEqual(shown["words"]["version"], 1)
        told = json.dumps(shown)
        self.assertNotIn(vault.box(self.store), told)                      # never a key, a box or a name
        self.assertIn("can't open them", told)

    def test_taken_back_while_the_database_cant_be_reached_the_emptying_is_owed_and_then_done(self):
        """Found while building the route: with nobody to ask, taking the yes back switched sending off and left every
        locked day in the box for good. "Taking it back: every locked day is deleted" has to hold on a bad night too."""
        asked = []

        class Cloud:
            up = False

            def connected(self_inner):
                return self_inner.up

            def vault(self_inner):
                asked.append("vault")
                return self.box
        self.agent.cloud = Cloud()
        self.agent.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        vault.say_yes(self.agent)
        vault.push(self.agent, self.box)
        self.assertEqual(len(self.box.boxes[vault.box(self.store)]), 2)
        self.assertEqual(vault.take_back(self.agent), {"emptied": 0, "owed": True})     # the relay is away
        self.assertTrue(vault.view(self.agent)["emptying"])
        self.assertFalse(vault.on(self.agent))
        self.say("and another")
        self.assertEqual(vault.push(self.agent, self.box)["sent"], 0)                   # nothing goes from that moment
        self.agent._vault_round(wait=True)
        self.assertEqual(len(self.box.boxes[vault.box(self.store)]), 2)                 # still away: still owed
        self.agent.cloud.up = True
        self.now[0] += 3601
        self.agent._vault_round(wait=True)
        self.assertEqual(self.box.boxes[vault.box(self.store)], {})                     # back: emptied
        self.assertFalse(vault.view(self.agent)["emptying"])
        self.now[0] += 3601
        before = len(asked)
        self.agent._vault_round(wait=True)
        self.assertEqual(len(asked), before)                                            # and then nobody is asked again

    def test_a_luma_that_never_spoke_to_luma_cloud_gets_its_credential_on_the_yes_and_not_before(self):
        asked = []

        class Cloud:
            signed = False

            def connected(self_inner):
                return self_inner.signed

            def register(self_inner, name):
                asked.append("register")
                self_inner.signed = True

            def vault(self_inner):
                asked.append("vault")
                return self.box
        self.agent.cloud = Cloud()
        self.agent.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        self.agent._vault_round(wait=True)
        self.assertEqual(asked, [])                                        # no yes: not even a credential is asked for
        vault.say_yes(self.agent)
        self.agent._vault_round(wait=True)
        self.assertEqual(asked, ["register", "vault"])
        self.assertEqual(len(self.box.boxes[vault.box(self.store)]), 2)
        self.assertFalse(vault.view(self.agent)["trouble"])

    def test_a_first_copy_goes_a_part_at_a_time_and_the_rest_soon_not_in_an_hour(self):
        class Cloud:
            def connected(self_inner):
                return True

            def vault(self_inner):
                return self.box
        self.agent.cloud = Cloud()
        self.agent.set_presence("diary_days", FOREVER)
        for back in range(1, 261):                                         # 260 days: with their months, more than one round holds
            timeline.add(self.store, T0 - back * 86400, f"day {back} and what happened in it", "Okay.", "room", Z)
        vault.say_yes(self.agent)
        self.agent._vault_round(wait=True)
        first = len(self.box.boxes[vault.box(self.store)])
        self.assertEqual(first, 200)
        self.now[0] += 301
        self.agent._vault_round(wait=True)                                 # five minutes on, not an hour
        self.assertEqual(len(self.box.boxes[vault.box(self.store)]), len(self.store.names(vault.KINDS)))

    def test_the_vault_out_of_reach_is_said_plainly_and_nothing_is_lost(self):
        class Cloud:
            def connected(self_inner):
                return True

            def vault(self_inner):
                raise OSError("no route")
        self.agent.cloud = Cloud()
        self.agent.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        self.assertFalse(vault.view(self.agent)["trouble"])
        vault.say_yes(self.agent)
        self.agent._vault_round(wait=True)
        self.assertTrue(vault.view(self.agent)["trouble"])
        self.assertEqual(timeline.stats(self.store)["moments"], 1)

    def test_a_carrier_that_fails_leaves_the_emptying_owed(self):
        class Broken(vault.Vault):
            def delete(self, shown, names):
                raise OSError("away")
        box = Broken()
        self.agent.set_presence("diary_days", FOREVER)
        self.say("a day worth keeping")
        vault.say_yes(self.agent)
        vault.push(self.agent, box)
        self.assertEqual(vault.take_back(self.agent, box), {"emptied": 0, "owed": True})
        self.assertEqual(len(box.boxes[vault.box(self.store)]), 2)
        self.assertEqual(vault.finish(self.agent, self.box), 0)                         # another box: nothing of theirs there
        self.assertFalse(vault.owed(self.agent))

    def test_taking_back_a_yes_that_was_never_said_owes_nothing(self):
        self.assertEqual(vault.take_back(self.agent), {"emptied": 0, "owed": False})
        self.assertEqual(self.box.boxes, {})

    def test_a_yes_to_older_words_is_no_yes(self):
        with self.assertRaises(ValueError):
            vault.say_yes(self.agent, vault.WORDS["version"] - 1)
        self.assertFalse(vault.on(self.agent))
        vault.say_yes(self.agent, vault.WORDS["version"])
        self.assertTrue(vault.on(self.agent))


class FromTheApps(unittest.TestCase):
    """The route the apps call (/api/vault): the yes screen's words, the yes, and the yes taken back."""

    def setUp(self):
        import threading
        from luma.control.server import make_server
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.store = Store(root / "s.db", root / "k")
        self.agent = Agent(store=self.store, use_model=False)
        outer = self
        self.reached = []

        def register(name="Luma"):   # a yes starts a round on the server's own clock: it must never reach the real relay from a test
            outer.reached.append("register")
            raise OSError("not from a test")
        self.agent.cloud.connected = lambda: False
        self.agent.cloud.register = register
        server = make_server(self.agent, 0)
        self.ctx = server.control_context
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (self.ctx.stop.set(), server.shutdown(), server.server_close(), self.store.close()))
        self.base = f"http://127.0.0.1:{server.server_port}"

    def call(self, data=None, owner=True):
        import urllib.error
        import urllib.request
        headers = {"Content-Type": "application/json", "Origin": self.base}
        if owner:
            headers["Cookie"] = "luma_owner=" + self.ctx.owner_session
        request = urllib.request.Request(self.base + "/api/vault", data=None if data is None else json.dumps(data).encode(), headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")

    def test_the_screen_is_shown_its_words_and_a_yes_carries_the_version_it_showed(self):
        status, shown = self.call()
        self.assertEqual(status, 200)
        self.assertEqual((shown["vault"]["on"], shown["vault"]["emptying"]), (False, False))     # as Luma comes
        self.assertEqual(shown["vault"]["words"], vault.WORDS)
        self.assertNotIn(vault.box(self.store), json.dumps(shown))
        self.assertNotEqual(self.call({"action": "yes"})[0], 200)                                # a yes that read nothing
        self.assertNotEqual(self.call({"action": "yes", "version": 0})[0], 200)                  # a yes to older words
        self.assertFalse(vault.on(self.agent))
        status, shown = self.call({"action": "yes", "version": shown["vault"]["words"]["version"]})
        self.assertEqual((status, shown["vault"]["on"]), (200, True))
        status, shown = self.call({"action": "no"})
        self.assertEqual((status, shown["vault"]["on"]), (200, False))
        self.assertTrue(shown["vault"]["emptying"])            # not signed in to the relay here: the emptying is owed
        self.assertNotEqual(self.call({"action": "anything else"})[0], 200)

    def test_keeping_their_days_can_be_switched_on_from_the_sheet_and_the_row_is_told_no_more_than_it_needs(self):
        from luma.control import today
        self.assertEqual(today._vault(self.agent), {"on": False, "keeping_all": False, "emptying": False, "trouble": False, "pushed_at": None})
        status, shown = self.call({"action": "keep"})
        self.assertEqual((status, shown["vault"]["keeping_all"]), (200, True))
        self.assertEqual(self.store.setting("diary_days", 0), FOREVER)
        self.assertFalse(shown["vault"]["on"])                               # keeping at home is not a yes to the vault
        self.assertEqual(self.reached, [])
        self.agent.set_mode("kids")
        self.assertIsNone(today._vault(self.agent))

    def test_a_stranger_and_kids_mode_get_nothing(self):
        self.assertNotEqual(self.call(owner=False)[0], 200)
        self.assertNotEqual(self.call({"action": "yes", "version": vault.WORDS["version"]}, owner=False)[0], 200)
        self.assertFalse(vault.on(self.agent))
        self.agent.set_mode("kids")
        self.assertIn(self.call({"action": "yes", "version": vault.WORDS["version"]})[0], (400, 403))
        status, shown = self.call()
        self.assertEqual((shown["vault"]["on"], shown["vault"]["keeping"]), (False, 0))
        self.agent.set_mode("friend")
        self.assertFalse(vault.on(self.agent))                 # and no yes was left behind for later


if __name__ == "__main__":
    unittest.main()
