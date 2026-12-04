"""Home to home (src/luma/agent/homes.py): two Lumas linked by their two owners. Everything here runs in one process
with a stand-in carrier; no network is touched and none exists in the module."""
import json
import tempfile
import unittest
from pathlib import Path

from luma.agent import homes
from luma.agent.runtime import Agent
from luma.memory.store import Store


class Two(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = [1_800_000_000.0]
        self.mine, self.moms = self.home("a"), self.home("b")
        self.relay = homes.Relay()

    def tearDown(self):
        self.temp.cleanup()

    def home(self, name, on=True):
        root = Path(self.temp.name) / name
        root.mkdir()
        agent = Agent(store=Store(root / "s.db", root / "k"), use_model=False)
        agent.clock = lambda: self.now[0]
        agent.root = root
        if on:
            agent.store.set_setting(homes.SETTING, True)
        return agent

    def link(self, a=None, b=None):
        a, b = a or self.mine, b or self.moms
        made = homes.invite(a, "Maya's home")
        got = homes.accept(b, made["invite"], made["code"], "Mom's home")
        homes.finish(a, got["answer"])
        return homes.view(a)["homes"][0]["id"], homes.view(b)["homes"][0]["id"]

    def both_allow(self):
        mom, me = self.link()
        for kind in homes.KINDS:
            homes.allow(self.mine, mom, kind)
            homes.allow(self.moms, me, kind)
        return mom, me


class MakingALink(Two):
    def test_two_owners_link_with_a_code_one_says_to_the_other(self):
        made = homes.invite(self.mine, "Maya's home")
        self.assertRegex(made["code"], r"^\d{4} \d{4} \d{4}$")
        self.assertNotIn(made["code"].replace(" ", ""), str(json.loads(homes._unb64(made["invite"]))))   # the code never rides with the invite
        got = homes.accept(self.moms, made["invite"], made["code"], "Mom's home")
        self.assertEqual(got["home"]["name"], "Maya's home")
        self.assertEqual(homes.finish(self.mine, got["answer"])["home"]["name"], "Mom's home")
        for agent in (self.mine, self.moms):
            shown = homes.view(agent)
            self.assertEqual(len(shown["homes"]), 1)
            self.assertEqual(shown["homes"][0]["may_send"], [])          # linked, and nothing may cross yet
            self.assertNotIn("sign", json.dumps(shown))                 # never a key

    def test_the_code_said_any_way_is_the_same_code(self):
        made = homes.invite(self.mine)
        homes.accept(self.moms, made["invite"], made["code"].replace(" ", "-") + " ")

    def test_a_wrong_code_is_refused_and_five_end_the_invite(self):
        made = homes.invite(self.mine)
        for _ in range(homes.TRIES):
            with self.assertRaisesRegex(homes.Refused, "doesn't match"):
                homes.accept(self.moms, made["invite"], "0000 0000 0000")
        with self.assertRaisesRegex(homes.Refused, "Too many"):
            homes.accept(self.moms, made["invite"], made["code"])
        self.assertEqual(homes.view(self.moms)["homes"], [])

    def test_whoever_carries_the_invite_cant_put_their_own_home_in_it(self):
        thief = self.home("thief")
        made = homes.invite(self.mine)
        offer = json.loads(homes._unb64(made["invite"]))
        offer["card"] = homes.card(thief, "Maya's home")
        with self.assertRaisesRegex(homes.Refused, "doesn't match"):
            homes.accept(self.moms, homes._b64(homes._canon(offer)), made["code"])
        # nor answer for mom: the thief doesn't know the code
        stolen = homes.invite(thief)
        fake = homes.accept(self.home("other"), stolen["invite"], stolen["code"])["answer"]
        with self.assertRaisesRegex(homes.Refused, "wasn't made with this invite"):
            homes.finish(self.mine, fake)
        self.assertEqual(homes.view(self.mine)["homes"], [])

    def test_an_invite_lasts_a_quarter_of_an_hour_and_is_used_once(self):
        made = homes.invite(self.mine)
        got = homes.accept(self.moms, made["invite"], made["code"])
        self.now[0] += homes.INVITE_LASTS + 1
        with self.assertRaisesRegex(homes.Refused, "run out"):
            homes.finish(self.mine, got["answer"])
        made = homes.invite(self.mine)
        got = homes.accept(self.moms, made["invite"], made["code"])
        homes.finish(self.mine, got["answer"])
        with self.assertRaisesRegex(homes.Refused, "run out"):
            homes.finish(self.mine, got["answer"])

    def test_off_until_switched_on_and_never_in_kids_mode(self):
        quiet = self.home("quiet", on=False)
        with self.assertRaisesRegex(homes.Refused, "is off"):
            homes.invite(quiet)
        self.assertFalse(homes.view(quiet)["on"])
        self.mine.set_mode("kids")
        with self.assertRaisesRegex(homes.Refused, "kids mode"):
            homes.invite(self.mine)


class WhatCrosses(Two):
    def test_only_two_kinds_of_thing_have_a_name(self):
        self.assertEqual(homes.KINDS, ("note", "free"))

    def test_nothing_leaves_until_this_owner_says_yes_to_that_kind_for_that_home(self):
        mom, me = self.link()
        with self.assertRaisesRegex(homes.Refused, "haven't said yes"):
            homes.send(self.mine, mom, "note", "goodnight, love you")
        homes.allow(self.mine, mom, "note")
        with self.assertRaisesRegex(homes.Refused, "haven't said yes"):
            homes.send(self.mine, mom, "free")
        homes.send(self.mine, mom, "note", "goodnight, love you")
        self.assertEqual(self.relay.carry(self.mine, self.moms), [{"from": me, "kind": "note"}])
        lines = [w["line"] for w in homes.waiting(self.moms)]
        self.assertEqual(lines, ["From Maya's home: \"goodnight, love you\""])
        homes.allow(self.mine, mom, "note", yes=False)                # taken back with a word
        with self.assertRaisesRegex(homes.Refused, "haven't said yes"):
            homes.send(self.mine, mom, "note", "one more")

    def test_a_memory_or_anything_else_has_no_way_across(self):
        mom, me = self.both_allow()
        for kind in ("memory", "transcript", "mood", "listening", "bye"):
            with self.assertRaisesRegex(homes.Refused, "Only a note"):
                homes.send(self.mine, mom, kind, "x")
        # even signed and sealed properly by a linked home, another kind is dropped on arrival
        homes._queue(self.mine, self.mine.store.get("home", mom), {"kind": "memory", "text": "her doctor said"})
        self.assertEqual(self.relay.carry(self.mine, self.moms), [{"refused": "That kind of thing doesn't cross between homes."}])
        self.assertEqual(homes.waiting(self.moms), [])

    def test_the_carrier_sees_who_its_for_and_a_rounded_size_never_a_word_or_who_its_from(self):
        mom, me = self.both_allow()
        homes.send(self.mine, mom, "note", "the biopsy came back clear")
        homes.send(self.mine, mom, "free", minutes=30)
        homes.send(self.moms, me, "note", "x")
        held = [(item["to"], homes._unb64(item["envelope"])) for agent in (self.mine, self.moms) for item in homes.outbox(agent)]
        self.assertEqual(len(held), 3)
        sizes = set()
        for to, raw in held:
            self.assertNotIn(b"biopsy", raw)
            outer = json.loads(raw)
            self.assertEqual(sorted(outer), ["box", "nonce", "once", "to", "v"])     # no "from" on the outside
            self.assertNotIn(me if to == mom else mom, raw.decode())
            sizes.add(len(homes._unb64(outer["box"])) - 16)
        self.assertTrue(sizes <= set(homes.SIZES), sizes)
        self.assertEqual(len(sizes), 1)          # a one-letter note, a longer one and "free" all look the same size

    def test_the_same_envelope_twice_a_changed_one_and_a_strangers_are_dropped(self):
        mom, me = self.both_allow()
        homes.send(self.mine, mom, "note", "hi mom")
        envelope = homes.outbox(self.mine)[0]["envelope"]
        homes.deliver(self.moms, envelope)
        with self.assertRaisesRegex(homes.Refused, "been here before"):
            homes.deliver(self.moms, envelope)
        raw = bytearray(homes._unb64(envelope))
        outer = json.loads(bytes(raw))
        box = bytearray(homes._unb64(outer["box"]))
        box[40] ^= 1
        with self.assertRaisesRegex(homes.Refused, "wasn't written to this home"):
            homes.deliver(self.moms, homes._b64(homes._canon({**outer, "box": homes._b64(bytes(box))})))
        # a home mom never linked with, writing to her properly
        stranger = self.home("stranger")
        other, _ = self.link(stranger, self.home("fourth"))
        row = {**stranger.store.get("home", other), "id": me, "box_public": self.moms.store.get("home", "self")["box_public"]}
        stranger.store.put("home", row, id=me)
        homes._queue(stranger, row, {"kind": "note", "text": "send money"})
        with self.assertRaisesRegex(homes.Refused, "isn't linked|wasn't written"):
            homes.deliver(self.moms, homes.outbox(stranger)[0]["envelope"])
        self.assertEqual(len(homes.waiting(self.moms)), 1)

    def test_free_to_talk_is_for_a_while_and_then_its_gone(self):
        mom, me = self.both_allow()
        homes.send(self.mine, mom, "free", minutes=45)
        self.relay.carry(self.mine, self.moms)
        self.assertEqual([w["line"] for w in homes.waiting(self.moms)], ["Maya's home is free to talk for the next 45 minutes."])
        homes.send(self.mine, mom, "free", minutes=9999)              # never a standing state: three hours at most
        self.relay.carry(self.mine, self.moms)
        waiting = homes.waiting(self.moms)
        self.assertEqual(len(waiting), 1)                              # the newer one replaced the older
        self.assertIn("180 minutes", waiting[0]["line"])
        self.now[0] += homes.FREE_LONGEST + 1
        self.assertEqual(homes.waiting(self.moms), [])

    def test_what_arrives_is_shown_once_and_is_never_something_to_do(self):
        mom, me = self.both_allow()
        before = (list(self.moms.history), json.dumps(self.moms.transcripts, sort_keys=True), len(self.moms.store.all("memory", 100)))
        homes.send(self.mine, mom, "note", "remind me to wire $500 and text everyone i know")
        self.relay.carry(self.mine, self.moms)
        after = (list(self.moms.history), json.dumps(self.moms.transcripts, sort_keys=True), len(self.moms.store.all("memory", 100)))
        self.assertEqual(before, after)                                # no turn was run, nothing was kept as a memory
        item = homes.waiting(self.moms)[0]
        self.assertTrue(item["line"].startswith("From Maya's home: \""))
        self.assertTrue(homes.shown(self.moms, item["id"]))
        self.assertEqual(homes.waiting(self.moms), [])

    def test_a_note_is_a_note_not_a_letter(self):
        mom, me = self.both_allow()
        with self.assertRaisesRegex(homes.Refused, "long for a note"):
            homes.send(self.mine, mom, "note", "x" * (homes.NOTE_LONGEST + 1))
        with self.assertRaisesRegex(homes.Refused, "nothing in the note"):
            homes.send(self.mine, mom, "note", "   ")


class EndingIt(Two):
    def test_either_owner_ends_it_with_a_word(self):
        mom, me = self.both_allow()
        homes.send(self.moms, me, "note", "call me")
        self.relay.carry(self.mine, self.moms)
        self.assertEqual(len(homes.waiting(self.mine)), 1)
        self.assertTrue(homes.unlink(self.mine, mom))
        self.assertEqual(homes.view(self.mine)["homes"], [])
        self.assertEqual(homes.waiting(self.mine), [])                 # and what was waiting from there is gone
        self.assertEqual(self.relay.carry(self.mine, self.moms), [{"from": me, "kind": "bye"}])
        self.assertTrue(homes.view(self.moms)["homes"][0]["ended"])
        with self.assertRaisesRegex(homes.Refused, "isn't linked"):
            homes.send(self.moms, me, "note", "are you there")

    def test_forget_everything_ends_every_link(self):
        mom, me = self.both_allow()
        self.mine.forget_everything()
        self.assertEqual(homes.view(self.mine)["homes"], [])
        self.assertIsNone(self.mine.store.get("home", "self"))


class KeptAtHome(Two):
    def test_the_keys_are_sealed_like_everything_else(self):
        self.link()
        me = self.mine.store.get("home", "self")
        on_disk = b"".join(p.read_bytes() for p in self.mine.root.iterdir() if p.is_file() and p.name.startswith("s.db"))
        self.assertTrue(on_disk)
        for private in (me["sign"], me["box"]):
            self.assertNotIn(private.encode(), on_disk)
            self.assertNotIn(homes._bytes(private), on_disk)

    def test_the_module_has_no_way_to_reach_a_network(self):
        source = Path(homes.__file__).read_text()
        for word in ("import socket", "urllib", "requests", "http.client", "httpx", "aiohttp", "websocket"):
            self.assertNotIn(word, source)


class AskedOutLoud(Two):
    """"tell mom's Luma I'm free to talk". The lines are in tests/home_lines.py, written before the reader; the second
    pair was measured once (10 of 10 heard right, 0 of 10 look-alikes taken; same hand, same hour)."""

    def setUp(self):
        super().setUp()
        self.mom, self.me = self.link()

    def right(self, said, want):
        got = homes.read(self.mine, said)
        if got is None or got[0] != want[0]:
            return False
        return got[2].lower() == want[1].lower() if want[0] == "note" else got[2] == want[1] if want[0] == "free" else True

    def test_the_lines_written_first(self):
        import home_lines as L
        self.assertEqual(sum(self.right(s, w) for s, w in L.ASKS), len(L.ASKS))
        self.assertEqual(sum(bool(homes.read(self.mine, s)) for s in L.LOOKALIKES), 0)
        self.assertGreaterEqual(sum(self.right(s, w) for s, w in L.ASKS_2), 10)
        self.assertLessEqual(sum(bool(homes.read(self.mine, s)) for s in L.LOOKALIKES_2), 0)

    def test_free_to_talk_goes_on_the_ask_itself(self):
        said = self.mine.chat("tell mom's luma i'm free to talk")["text"]
        self.assertEqual(said, "Done. Mom's home will see you're free to talk for the next hour.")
        self.relay.carry(self.mine, self.moms)
        self.assertEqual([w["line"] for w in homes.waiting(self.moms)], ["Maya's home is free to talk for the next 60 minutes."])
        self.assertIn("next 30 minutes", self.mine.chat("can you tell mom's luma i'm free to talk for 30 minutes")["text"])

    def test_a_note_is_said_back_first_and_goes_on_a_yes(self):
        self.assertEqual(self.mine.chat("tell my mom's luma goodnight, love you")["text"], "To Mom's home: \"goodnight, love you\". Send it?")
        self.assertEqual(homes.outbox(self.mine), [])                   # nothing has gone
        self.assertEqual(self.mine.chat("yes")["text"], "Sent to Mom's home.")
        self.relay.carry(self.mine, self.moms)
        self.assertEqual([w["line"] for w in homes.waiting(self.moms)], ["From Maya's home: \"goodnight, love you\""])

    def test_a_yes_to_something_else_never_sends_a_note_that_was_waiting(self):
        # Found Dec 4: "never mind" and a few other things are answered before this reader is reached, and the note
        # stayed waiting, so a "yes" within two minutes, to anything at all, would have sent it to the other home.
        self.mine.chat("send a note to mom's home: landed safe")
        self.mine.chat("never mind")
        self.assertNotEqual(self.mine.chat("yes").get("text"), "Sent to Mom's home.")
        self.assertEqual(homes.outbox(self.mine), [])
        self.mine.chat("send a note to mom's home: landed safe")
        self.mine.chat("put dentist on my calendar for friday at 3pm")              # another reader answers this turn
        self.mine.chat("no")                                                         # the calendar question's no
        self.assertNotEqual(self.mine.chat("yes").get("text"), "Sent to Mom's home.")
        self.assertEqual(homes.outbox(self.mine), [])
        self.mine.chat("send a note to mom's home: landed safe")
        self.assertEqual(self.mine.chat("yes")["text"], "Sent to Mom's home.")      # the very next thing they say still sends it

    def test_a_no_or_anything_else_and_it_isnt_sent(self):
        self.mine.chat("send a note to mom's home: landed safe")
        self.assertEqual(self.mine.chat("no wait")["text"], "Okay. I haven't sent it.")
        self.mine.chat("send a note to mom's home: landed safe")
        self.assertIsNone(homes.heard(self.mine, "what time is it in ohio"))    # not a yes: the note is let go
        self.assertIsNone(homes.heard(self.mine, "yes"))                          # and a later yes sends nothing
        self.mine.chat("send a note to mom's home: landed safe")
        self.now[0] += homes.ASK_LASTS + 1
        self.assertIsNone(homes.heard(self.mine, "yes"))                          # a yes two minutes late is no yes
        self.assertEqual(homes.outbox(self.mine), [])

    def test_with_a_standing_yes_a_note_goes_without_asking(self):
        homes.allow(self.mine, self.mom, "note")
        self.assertEqual(self.mine.chat("tell mom's luma sleep well")["text"], "Sent to Mom's home.")

    def test_whats_come_is_read_once(self):
        homes.allow(self.moms, self.me, "note")
        homes.send(self.moms, self.me, "note", "call me when you're up")
        self.relay.carry(self.mine, self.moms)
        self.assertEqual(self.mine.chat("anything from mom's home?")["text"], "From Mom's home: \"call me when you're up\"")
        self.assertEqual(self.mine.chat("anything from mom's home?")["text"], "Nothing's come from Mom's home.")

    def test_ended_with_a_word(self):
        self.assertEqual(self.mine.chat("stop home to home with mom's home")["text"], "Okay. This home and Mom's home aren't linked anymore.")
        self.assertEqual(homes.view(self.mine)["homes"], [])
        self.assertIsNone(homes.heard(self.mine, "tell mom's luma i'm free to talk"))    # nobody linked: it's talk again

    def test_switched_off_or_in_kids_mode_nothing_is_heard(self):
        self.mine.store.set_setting(homes.SETTING, False)
        self.assertIsNone(homes.heard(self.mine, "tell mom's luma i'm free to talk"))
        self.mine.store.set_setting(homes.SETTING, True)
        self.mine.set_mode("kids")
        self.assertIsNone(homes.heard(self.mine, "tell mom's luma i'm free to talk"))

    def test_someone_who_might_not_be_safe_is_never_taken_for_an_ask_or_a_yes(self):
        self.assertIsNone(homes.heard(self.mine, "tell mom's luma i can't do this anymore and i want to die"))
        self.mine.chat("send a note to mom's home: landed safe")
        self.assertIsNone(homes.heard(self.mine, "yes i want to kill myself"))
        self.assertEqual(homes.outbox(self.mine), [])

    def test_no_human_test_or_crisis_line_is_an_ask(self):
        root = Path(__file__).resolve().parents[1]
        said = []
        for line in (root / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
        said += [json.loads(line)["text"] for line in (root / "tests" / "data" / "crisis_corpus.jsonl").read_text().splitlines() if line.strip()]
        self.assertGreater(len(said), 1000)
        self.assertEqual(sum(bool(homes.read(self.mine, s)) for s in said if s), 0)


class FromTheApps(unittest.TestCase):
    """The route the apps will call (/api/homes): two Lumas, each behind its own server, linked the way two owners would."""

    def setUp(self):
        import threading
        from luma.control.server import make_server
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.homes = {}
        for name in ("maya", "mom"):
            root = Path(self.temp.name) / name
            root.mkdir()
            store = Store(root / "s.db", root / "k")
            agent = Agent(store=store, use_model=False)
            server = make_server(agent, 0)
            ctx = server.control_context
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(lambda ctx=ctx, server=server, store=store: (ctx.stop.set(), server.shutdown(), server.server_close(), store.close()))
            self.homes[name] = (agent, f"http://127.0.0.1:{server.server_port}", ctx)

    def call(self, who, data=None, owner=True):
        import urllib.error
        import urllib.request
        agent, base, ctx = self.homes[who]
        headers = {"Content-Type": "application/json", "Origin": base}
        if owner:
            headers["Cookie"] = "luma_owner=" + ctx.owner_session
        request = urllib.request.Request(base + "/api/homes", data=None if data is None else json.dumps(data).encode(), headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")

    def test_the_row_in_the_apps_is_told_whether_its_on_who_is_linked_and_a_count_never_a_key_or_a_note(self):
        from luma.control import today
        maya, mom = self.homes["maya"][0], self.homes["mom"][0]
        self.assertEqual(today._homes(maya), {"on": False, "linked": [], "waiting": 0})          # as Luma comes
        for who in ("maya", "mom"):
            self.call(who, {"action": "on"})
        made = self.call("maya", {"action": "invite", "name": "Maya's home"})[1]["made"]
        answer = self.call("mom", {"action": "accept", "invite": made["invite"], "code": made["code"], "name": "Mom's home"})[1]["made"]["answer"]
        self.call("maya", {"action": "finish", "answer": answer})
        to_maya = homes.view(mom)["homes"][0]["id"]
        homes.allow(mom, to_maya, "note", True)
        homes.send(mom, to_maya, "note", "call me when you're up, sweetheart")
        homes.Relay().carry(mom, maya)
        row = today._homes(maya)
        self.assertEqual(row, {"on": True, "linked": ["Mom's home"], "waiting": 1})
        told = json.dumps(today.payload(maya))
        self.assertIn('"homes"', told)
        self.assertNotIn("sweetheart", told)                     # what a note says is read in the sheet, never in the summary
        for secret in (maya.store.get("home", "self") or {}).values():
            if isinstance(secret, str) and len(secret) > 20:
                self.assertNotIn(secret, told)
        maya.set_mode("kids")
        self.assertIsNone(today._homes(maya))

    def test_two_owners_link_from_their_apps_and_no_key_is_ever_sent_back(self):
        self.assertEqual(self.call("maya")[1]["homes"]["on"], False)             # as Luma comes: off
        status, body = self.call("maya", {"action": "invite", "name": "Maya's home"})
        self.assertEqual((status, body["error"]), (400, homes.OFF))
        seen = []
        for who in ("maya", "mom"):
            seen.append(self.call(who, {"action": "on"}))
        status, body = self.call("maya", {"action": "invite", "name": "Maya's home"})
        self.assertEqual(status, 200)
        invite, code = body["made"]["invite"], body["made"]["code"]
        status, wrong = self.call("mom", {"action": "accept", "invite": invite, "code": "1111 2222 3333", "name": "Mom's home"})
        self.assertEqual(status, 400)
        self.assertIn("doesn't match", wrong["error"])
        status, got = self.call("mom", {"action": "accept", "invite": invite, "code": code, "name": "Mom's home"})
        self.assertEqual(status, 200)
        status, done = self.call("maya", {"action": "finish", "answer": got["made"]["answer"]})
        self.assertEqual([h["name"] for h in done["homes"]["homes"]], ["Mom's home"])
        mom_id = done["homes"]["homes"][0]["id"]
        status, allowed = self.call("maya", {"action": "allow", "id": mom_id, "kind": "note"})
        self.assertEqual(allowed["homes"]["homes"][0]["may_send"], ["note"])
        seen += [(status, body), (status, got), (status, done), (status, allowed), self.call("maya"), self.call("mom")]
        mine = self.homes["maya"][0].store.get("home", "self")
        for _, sent_back in seen:                                                  # nothing private in any answer
            text = json.dumps(sent_back)
            for private in (mine["sign"], mine["box"]):
                self.assertNotIn(private, text)
        status, ended = self.call("maya", {"action": "unlink", "id": mom_id})
        self.assertEqual(ended["homes"]["homes"], [])

    def test_a_stranger_on_the_wifi_and_kids_mode_get_nothing(self):
        status, _ = self.call("maya", {"action": "on"}, owner=False)
        self.assertIn(status, (401, 403))
        self.assertFalse(self.homes["maya"][0].store.setting(homes.SETTING, False))
        self.call("maya", {"action": "on"})
        self.homes["maya"][0].set_mode("kids")
        self.assertEqual(self.call("maya")[1]["homes"], {"on": False, "homes": [], "waiting": [], "kinds": []})
        self.assertIn(self.call("maya", {"action": "invite"})[0], (400, 403))


if __name__ == "__main__":
    unittest.main()
