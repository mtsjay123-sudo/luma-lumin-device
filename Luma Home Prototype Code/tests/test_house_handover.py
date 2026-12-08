"""The home, moved from the owner's computer to their Luma lamp (luma.agent.house.House.bundle/take; the owner, Dec 7:
"for now the MacBook, later the device"). Connected once on the computer, then handed over the paired Luma Link with a
tap: the lamp seals every pass in its own store and runs the house from then on. What a lamp takes is checked: only
the home's own hubs, only on the home's network (Home Assistant also over https), a TV reached only where its hub is,
and nothing at all in kids mode. Stand-in hubs: no real house has been moved."""
import json
import tempfile
import unittest
from pathlib import Path

from luma.agent.house import House, HouseError
from luma.memory.store import Store
from test_house import HA, HUE, ROKU, Base, Hubs, look
from test_link import LinkBase


class Handed(Base):
    """The computer's house, connected for real against the stand-in hubs, and a second, empty lamp beside it."""

    def setUp(self):
        super().setUp()
        self.sign_in()
        self.house.roku_add(ROKU)
        self.hubs.button = True
        self.house.hue_pair(HUE)
        self.house.use("light.kitchen", False)            # the owner switched one off
        lamp_dir = Path(self.temp.name) / "lamp"
        lamp_dir.mkdir()
        self.lamp_store = Store(lamp_dir / "s.db", lamp_dir / "k")
        self.addCleanup(self.lamp_store.close)
        self.lamp_hubs = Hubs()
        self.lamp = House(self.lamp_store, net=self.lamp_hubs, look=look, clock=lambda: self.t[0])


class TheHomeMoves(Handed):
    def test_everything_connected_moves_and_works_on_the_lamp(self):
        view = self.lamp.take(json.loads(json.dumps(self.house.bundle())))   # as it crosses the wire
        self.assertEqual(view["taken"], ["ha", "hue", "roku"])
        self.assertEqual({d["id"] for d in view["devices"]}, {d["id"] for d in self.house.view()["devices"]})
        self.assertNotIn("light.kitchen", self.lamp.usable(), "a device the owner switched off stays off")
        # the lamp uses Home Assistant's kept pass, the TV and the lights, with nothing asked of the owner
        self.t[0] += 86_400
        self.lamp.call("climate/set_temperature", ["climate.hallway"], {"temperature": 70})
        self.assertTrue(any(c[1].startswith(HA + "/api/services/climate") for c in self.lamp_hubs.calls))
        self.assertEqual(self.lamp_hubs.passes, 1)

    def test_the_passes_are_sealed_on_the_lamp_and_never_shown(self):
        view = self.lamp.take(self.house.bundle())
        shown = json.dumps(view) + json.dumps(self.lamp_store.setting("house"))
        for secret in ("the-refresh-pass", "hue-key"):
            self.assertNotIn(secret, shown)
        self.assertEqual(len(self.lamp_store.all("house")), 2)

    def test_a_home_assistant_without_its_pass_leaves_the_lamps_own_alone(self):
        self.lamp.ha_token(HA, "eyJhbGciOiJIUzI1NiJ9.the-lamps.own")
        bundle = self.house.bundle()
        bundle["hubs"]["ha"].pop("pass")
        self.lamp.take(bundle)
        self.assertIn("light.kitchen", self.lamp.usable())
        self.assertEqual(self.lamp._secret("ha"), {"long": "eyJhbGciOiJIUzI1NiJ9.the-lamps.own"})


class WhatALampRefuses(Handed):
    def test_a_hub_off_the_home_network_or_a_made_up_one_isnt_taken(self):
        bundle = self.house.bundle()
        bundle["hubs"]["roku"]["where"] = "http://8.8.8.8:8060"
        bundle["hubs"]["hue"]["where"] = "http://evil.example.com"
        bundle["hubs"]["ha"]["where"] = "http://my-house.example.com"   # far away and not https
        bundle["hubs"]["../../etc"] = {"where": HA, "pass": {"long": "x"}}
        view = self.lamp.take(bundle)
        self.assertEqual(view["taken"], [])
        self.assertEqual(view["devices"], [])

    def test_a_tv_is_reached_only_where_its_hub_is_and_a_light_only_by_its_own_path(self):
        bundle = self.house.bundle()
        for d in bundle["devices"]:
            if d["via"] == "roku": d["ref"] = "http://8.8.8.8:8060"
            if d["via"] == "hue": d["ref"] = "../../config"
        view = self.lamp.take(bundle)
        st = self.lamp_store.setting("house")
        self.assertTrue(all(d["ref"] == ROKU for d in st["devices"] if d["via"] == "roku"))
        self.assertFalse([d for d in st["devices"] if d["via"] == "hue"])
        self.assertIn("ha", view["taken"])

    def test_an_address_that_means_this_very_machine_isnt_handed_over(self):
        # "localhost" on the computer would be the lamp itself on the lamp (found by throwing hostile bundles at take)
        for where in ("http://127.0.0.1:8060", "http://localhost:8060", "http://169.254.169.254", "http://0.0.0.0:8060", "http://[::1]:8060"):
            bundle = {"version": 1, "hubs": {"roku": {"where": where, "name": "TV"}}, "devices": []}
            self.assertEqual(self.lamp.take(bundle)["taken"], [], where)
        bundle = {"version": 1, "hubs": {"ha": {"where": "http://localhost:8123", "pass": {"long": "x"}}}, "devices": []}
        self.assertEqual(self.lamp.take(bundle)["taken"], [])

    def test_each_hub_brings_only_the_kinds_of_thing_it_has(self):
        bundle = self.house.bundle()
        bundle["devices"] += [{"id": "lock.front_gate", "kind": "lock", "via": "roku", "name": "Gate"},
                              {"id": "cover.garage_two", "kind": "cover", "via": "hue", "name": "Garage", "ref": "lights/1/state", "garage": True}]
        ids = {d["id"] for d in self.lamp.take(bundle)["devices"]}
        self.assertNotIn("lock.front_gate", ids)
        self.assertNotIn("cover.garage_two", ids)
        self.assertIn("lock.front_door", ids, "Home Assistant's own lock still comes")

    def test_wrong_shapes_never_raise_and_never_take(self):
        for hubs in ({"ha": "x", "hue": 5, "roku": None}, {"ha": {"where": "http://user:pw@192.168.1.5:8123", "pass": {"long": "x"}}},
                     {"hue": {"where": "http://192.168.1.30", "pass": ["u"]}}, {"roku": {"where": "file:///etc/passwd"}},
                     {"roku": {"where": "http://192.168.1.4@8.8.8.8:8060"}}):
            self.assertEqual(self.lamp.take({"version": 1, "hubs": hubs, "devices": ["x", 5, None, {"id": 7}]})["taken"], [], hubs)

    def test_something_that_isnt_a_home_is_refused(self):
        for bad in (None, [], {"version": 2, "hubs": {}}, {"version": 1, "hubs": "x"}):
            with self.assertRaises(HouseError):
                self.lamp.take(bad)


class OverTheLink(LinkBase):
    """The real Link: a computer and a lamp paired over pinned HTTPS, the computer's home handed to the lamp."""

    def setUp(self):
        super().setUp()
        hubs = Hubs()
        for agent in (self.laptop, self.device):
            agent.house = House(agent.store, net=hubs, look=look, clock=agent.clock)
        self.laptop.house.ha_token(HA, "eyJhbGciOiJIUzI1NiJ9.long-lived.token")
        self.laptop.house.roku_add(ROKU)

    def test_the_owners_tap_moves_the_home_to_the_paired_lamp(self):
        self.pair()
        got = self.laptop.link.give_house(forget_here=True)
        self.assertEqual(got["taken"], ["ha", "roku"])
        self.assertIn("climate.hallway", self.device.house.usable())
        self.assertEqual(self.device.house._secret("ha"), {"long": "eyJhbGciOiJIUzI1NiJ9.long-lived.token"})
        self.assertFalse(self.laptop.house.connected(), "the computer forgot its copy, as asked")

    def test_what_the_lamp_couldnt_take_stays_connected_on_the_computer(self):
        st = self.laptop.house.state()
        st["hubs"]["ha"]["where"] = "http://localhost:8123"       # Home Assistant running on this very computer
        self.laptop.house._save(st)
        self.pair()
        got = self.laptop.link.give_house(forget_here=True)
        self.assertEqual(got["taken"], ["roku"])
        self.assertEqual(got["left"], ["Home Assistant"])
        self.assertIn("ha", self.laptop.house.state()["hubs"], "not forgotten: the lamp never took it")
        self.assertNotIn("roku", self.laptop.house.state()["hubs"])

    def test_a_lamp_in_kids_mode_takes_nothing(self):
        self.pair()
        self.device.set_mode("kids")
        with self.assertRaises(Exception):
            self.laptop.link.give_house()
        self.assertFalse(self.device.house.connected())
        self.assertTrue(self.laptop.house.connected(), "nothing is forgotten when the move didn't happen")

    def test_nothing_connected_here_means_nothing_to_move(self):
        self.pair()
        self.laptop.house.forget_all()
        with self.assertRaises(Exception):
            self.laptop.link.give_house()

    def test_a_stranger_cant_hand_a_lamp_a_home(self):
        import ssl, urllib.request
        ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        req = urllib.request.Request(f"https://127.0.0.1:{self.port}/link/house/take", data=json.dumps({"house": self.laptop.house.bundle()}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with self.assertRaises(Exception):
            urllib.request.urlopen(req, context=ctx, timeout=5)
        self.assertFalse(self.device.house.connected())


if __name__ == "__main__":
    unittest.main()
