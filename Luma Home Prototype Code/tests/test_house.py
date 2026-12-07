"""The house, connected once (luma.agent.house; the owner, Dec 7): Home Assistant signed in to once and kept for good
through its refresh pass, a Roku TV that needs nothing, Philips Hue paired with one button press; the TV as a remote,
music on a speaker in the house, the thermostat; the garage and the locks opened only on the owner's tap. All with
stand-in hubs: no real house has been connected from here."""
import json
import tempfile
import unittest
import urllib.parse
from pathlib import Path

import house_lines
from luma.agent import yeses
from luma.agent.house import House, HouseError, local
from luma.agent.runtime import Agent
from luma.memory.store import Store

HA = "http://homeassistant.local:8123"
ROKU = "http://192.168.1.40:8060"
HUE = "http://192.168.1.30"
STATES = [
    {"entity_id": "light.kitchen", "attributes": {"friendly_name": "Kitchen"}},
    {"entity_id": "light.hue_color_lamp_1", "attributes": {"friendly_name": "Desk lamp"}},
    {"entity_id": "climate.hallway", "attributes": {"friendly_name": "Hallway", "current_temperature": 69}},
    {"entity_id": "cover.garage_door", "attributes": {"friendly_name": "Garage Door", "device_class": "garage"}},
    {"entity_id": "lock.front_door", "attributes": {"friendly_name": "Front Door"}},
    {"entity_id": "media_player.kitchen_speaker", "attributes": {"friendly_name": "Kitchen speaker"}},
    {"entity_id": "automation.morning", "attributes": {}},          # not something Luma runs
    {"entity_id": "sun.sun", "attributes": {}},
]
ROKU_INFO = ("<device-info><user-device-name>Living Room</user-device-name><model-name>TCL Roku TV</model-name>"
             "<is-tv>true</is-tv><power-mode>PowerOn</power-mode></device-info>")


class Hubs:
    """Home Assistant, a Roku and a Hue bridge, as they answer on a home network."""

    def __init__(self):
        self.calls = []
        self.button = False
        self.passes = 0
        self.refresh_ok = True

    def __call__(self, method, url, body=None, headers=None, form=False, raw=False, timeout=8):
        self.calls.append((method, url, body, dict(headers or {})))
        if url.startswith(HA):
            path = url[len(HA):]
            if path == "/auth/token":
                if body.get("grant_type") == "authorization_code":
                    assert form and body["code"] == "the-code"
                    return {"access_token": "short-1", "refresh_token": "the-refresh-pass", "expires_in": 1800}
                if body.get("grant_type") == "refresh_token":
                    if not self.refresh_ok: raise HouseError("It said no (HTTP 400).")
                    assert body["refresh_token"] == "the-refresh-pass"
                    self.passes += 1
                    return {"access_token": f"short-{self.passes + 1}", "expires_in": 1800}
            if path == "/manifest.json": return {"name": "Home Assistant"}
            assert (headers or {}).get("Authorization", "").startswith("Bearer "), url
            if path == "/api/states": return STATES
            if path.startswith("/api/states/"): return {"state": "closed", "attributes": {"current_temperature": 69}}
            if path.startswith("/api/services/"): return []
        if url.startswith(ROKU):
            if url.endswith("/query/device-info"): return ROKU_INFO
            return ""
        if url.startswith(HUE):
            if url == HUE + "/api" and method == "POST":
                return [{"success": {"username": "hue-key"}}] if self.button else [{"error": {"type": 101, "description": "link button not pressed"}}]
            if url.endswith("/lights") and method == "GET": return {"1": {"name": "Bedroom lamp"}, "2": {"name": "Porch"}}
            if url.endswith("/groups") and method == "GET": return {"1": {"name": "Bedroom", "type": "Room"}, "2": {"name": "x", "type": "Entertainment"}}
            if method == "GET": return {"state": {"on": True}}
            return [{"success": {}}]
        raise HouseError("It didn't answer.")


def look(search):
    if search == "roku:ecp": return {"192.168.1.40": {"location": ROKU + "/"}}
    if "basic" in search: return {"192.168.1.30": {"hue-bridgeid": "001788FFFE", "server": "Linux/3.14 UPnP/1.0 IpBridge/1.60"}}
    return {}


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.t = [1_800_000_000.0]
        self.hubs = Hubs()
        self.house = House(self.store, net=self.hubs, look=look, clock=lambda: self.t[0])

    def sign_in(self):
        go = self.house.ha_start(HA, "http://127.0.0.1:8765")
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(go).query)
        return self.house.ha_finish(q["state"][0], "the-code"), q


class ConnectOnce(Base):
    def test_home_assistant_is_signed_in_to_once_on_its_own_page_and_stays_connected(self):
        go = self.house.ha_start(HA, "http://127.0.0.1:8765")
        self.assertTrue(go.startswith(HA + "/auth/authorize?"))
        view, q = self.sign_in()
        self.assertEqual(q["client_id"], ["http://127.0.0.1:8765/"])
        self.assertEqual(q["redirect_uri"], ["http://127.0.0.1:8765/house/back"])
        ids = {d["id"] for d in view["devices"]}
        self.assertEqual(ids, {"light.kitchen", "light.hue_color_lamp_1", "climate.hallway", "cover.garage_door", "lock.front_door", "media_player.kitchen_speaker"})
        self.assertTrue(next(d for d in view["devices"] if d["id"] == "cover.garage_door")["opens"])
        # a day later, and a year later: a fresh short pass from the kept refresh pass, nothing asked of the owner
        for later in (86_400, 365 * 86_400):
            self.t[0] += later
            self.house.call("light/turn_on", ["light.kitchen"])
        self.assertEqual(self.hubs.passes, 2)
        self.assertEqual(self.hubs.calls[-1][3]["Authorization"], "Bearer short-3")

    def test_a_pass_is_sealed_and_never_shown(self):
        view, _ = self.sign_in()
        shown = json.dumps(view)
        for secret in ("the-refresh-pass", "short-1", "hue-key"):
            self.assertNotIn(secret, shown)
        self.assertNotIn("the-refresh-pass", json.dumps(self.store.setting("house")))
        rows = self.store.all("house")
        self.assertEqual(len(rows), 1)

    def test_a_sign_in_is_used_once_and_runs_out(self):
        go = self.house.ha_start(HA, "http://127.0.0.1:8765")
        state = urllib.parse.parse_qs(urllib.parse.urlsplit(go).query)["state"][0]
        with self.assertRaises(HouseError):
            self.house.ha_finish("someone-elses-state", "the-code")
        self.t[0] += 16 * 60
        with self.assertRaises(HouseError):
            self.house.ha_finish(state, "the-code")

    def test_a_pasted_token_works_too_and_far_away_plain_addresses_dont(self):
        self.house.ha_token(HA, "eyJhbGciOiJIUzI1NiJ9.long-lived.token")
        self.assertIn("light.kitchen", self.house.usable())
        with self.assertRaises(HouseError):
            self.house.ha_token("http://my-house.example.com", "eyJhbGciOiJIUzI1NiJ9.long-lived.token")
        with self.assertRaises(HouseError):
            self.house.roku_add("http://8.8.8.8:8060")
        self.assertTrue(local("192.168.1.4") and local("homeassistant.local") and not local("example.com"))

    def test_when_home_assistant_stops_accepting_luma_it_says_so(self):
        self.sign_in()
        self.t[0] += 86_400
        self.hubs.refresh_ok = False
        with self.assertRaises(HouseError):
            self.house.call("light/turn_on", ["light.kitchen"])
        self.assertFalse(self.house.view()["hubs"][0]["ok"])

    def test_roku_needs_nothing_and_hue_one_button_press(self):
        found = self.house.find()
        self.assertEqual({f["hub"] for f in found}, {"roku", "hue", "ha"})
        self.house.roku_add(ROKU)
        self.assertIn("media_player.living_room_tv", self.house.usable())
        first = self.house.hue_pair(HUE)
        self.assertTrue(first["waiting"])
        self.assertIn("button", first["text"])
        self.hubs.button = True
        self.assertFalse(self.house.hue_pair(HUE)["waiting"])
        self.assertTrue({"light.bedroom_lamp", "light.porch", "light.bedroom_lights"} <= set(self.house.usable()))

    def test_a_device_switched_off_in_the_app_stays_off_and_forgetting_takes_the_pass(self):
        self.sign_in()
        self.house.use("lock.front_door", False)
        self.assertNotIn("lock.front_door", self.house.usable())
        self.house.ha_refresh_devices()
        self.assertNotIn("lock.front_door", self.house.usable())
        with self.assertRaises(HouseError):
            self.house.call("lock/lock", ["lock.front_door"])
        self.house.forget("ha")
        self.assertEqual(self.house.usable(), [])
        self.assertEqual(self.store.all("house"), [])


class TheRemote(Base):
    def test_the_tv_is_a_remote_and_hue_is_the_lights(self):
        self.house.roku_add(ROKU)
        self.hubs.button = True
        self.house.hue_pair(HUE)
        self.house.call("media_player/turn_on", ["media_player.living_room_tv"])
        self.assertEqual(self.hubs.calls[-1][:2], ("POST", ROKU + "/keypress/PowerOn"))
        self.house.call("media_player/select_source", ["media_player.living_room_tv"], {"source": "netflix"})
        self.assertEqual(self.hubs.calls[-1][1], ROKU + "/launch/12")
        before = len(self.hubs.calls)
        self.house.call("media_player/volume_up", ["media_player.living_room_tv"])
        self.assertEqual([c[1] for c in self.hubs.calls[before:]], [ROKU + "/keypress/VolumeUp"] * 3)
        self.house.call("light/turn_on", ["light.bedroom_lamp"], {"brightness_pct": 50})
        self.assertEqual(self.hubs.calls[-1][:3], ("PUT", HUE + "/api/hue-key/lights/1/state", {"on": True, "bri": 127}))
        self.assertEqual(self.house.status("media_player.living_room_tv")["state"], "on")


class ThroughLuma(Base):
    """A whole Luma, the house connected from the app, said out loud."""

    def setUp(self):
        super().setUp()
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.clock = lambda: self.t[0]
        self.agent.house = self.house
        self.agent.athome.house = self.house
        self.agent.athome.fetch = lambda method, url, headers, payload=None: [{"name": "Jazz FM", "url_resolved": "https://stream.example/jazz"}]
        self.sign_in()
        self.house.roku_add(ROKU)
        self.agent.enable("home_assistant", True)
        self.agent.enable("music", True)

    def said(self, line):
        before = len(self.hubs.calls)
        reply = self.agent.chat(line)
        return reply, [c for c in self.hubs.calls[before:] if "/api/services/" in c[1] or c[1].startswith(ROKU + "/keypress") or c[1].startswith(ROKU + "/launch")]

    def reached(self, calls):
        out = set()
        for method, url, body, _ in calls:
            if "/api/services/" in url:
                out.add((url.split("/api/services/")[1], body["entity_id"] if isinstance(body["entity_id"], str) else tuple(body["entity_id"])))
            elif "/keypress/" in url or "/launch/" in url:
                out.add(("roku", "media_player.living_room_tv"))
        return out

    def check(self, asks, talk):
        right = taken = 0
        for line, service, device in asks:
            _, calls = self.said(line)
            got = self.reached(calls)
            if device == "media_player.living_room_tv":
                right += got == {("roku", device)}
            else:
                right += (service, device) in got
        for line in talk:
            _, calls = self.said(line)
            taken += bool(calls)
        return right, taken

    def test_built_on_lines(self):
        right, taken = self.check(house_lines.ASKS, house_lines.TALK)
        self.assertEqual((right, taken), (12, 0))

    def test_measured_once(self):
        # Written the same hour as the lines above, run once after the reader was built: 7 of 8 asks done, 0 of 8 lines of
        # talk acted on (Dec 7). The miss, "put some lo-fi on the kitchen speaker", was real and fixed afterwards.
        right, taken = self.check(house_lines.ASKS_2, house_lines.TALK_2)
        self.assertGreaterEqual(right, 7)
        self.assertEqual(taken, 0)

    def test_the_garage_opens_on_the_owners_tap_and_never_from_a_sentence(self):
        reply, calls = self.said("raise the garage door")
        self.assertEqual(calls, [])
        self.assertIn("Tap Confirm on your phone", reply["text"])
        waiting = yeses.view(self.agent)["waiting"]
        self.assertEqual([(w["kind"], w["site"], w["opens"]) for w in waiting], [("house", "Garage Door", "open")])
        done = yeses.confirm(self.agent, waiting[0]["id"], by="phone")
        self.assertEqual(done["text"], "Opening Garage Door.")
        self.assertEqual(self.reached(self.hubs.calls[-1:]), {("cover/open_cover", "cover.garage_door")})
        with self.assertRaises(yeses.Refused):       # used once
            yeses.confirm(self.agent, waiting[0]["id"], by="phone")
        self.said("unlock the front door")
        w = yeses.view(self.agent)["waiting"][0]
        self.t[0] += 3 * 60                           # two minutes to confirm
        with self.assertRaises(yeses.Refused):
            yeses.confirm(self.agent, w["id"], by="phone")
        self.assertNotIn(("lock/unlock", "lock.front_door"), self.reached(self.hubs.calls))

    def test_kids_mode_runs_nothing_in_the_house(self):
        self.agent.set_mode("kids")
        for line in ["turn on the tv", "open the garage", "put on netflix"]:
            _, calls = self.said(line)
            self.assertEqual(calls, [], line)
        self.assertEqual(yeses.view(self.agent)["waiting"], [])

    def test_forget_everything_forgets_the_passes(self):
        self.agent.forget_everything()
        self.assertEqual(self.store.all("house"), [])
        self.assertFalse(self.house.connected())


class NothingElseReachesTheHouse(ThroughLuma):
    test_built_on_lines = test_measured_once = test_the_garage_opens_on_the_owners_tap_and_never_from_a_sentence = None
    test_kids_mode_runs_nothing_in_the_house = test_forget_everything_forgets_the_passes = None
    """With everything connected, no line of the human tests and no crisis line reaches a device. Counts only."""

    def test_human_tests_and_crisis_lines(self):
        import test_athome
        lines = list(test_athome._human_lines())
        root = Path(__file__).resolve().parent / "data"
        for name in ("crisis_corpus.jsonl", "crisis_heldout.jsonl", "crisis_heldout2.jsonl"):
            for row in (root / name).read_text().splitlines():
                if row.strip():
                    row = json.loads(row)
                    if row.get("should") is not False:    # a look-alike the net mustn't catch ("can you kill the lights") is a real ask
                        lines.append(row.get("text") or row.get("said") or "")
        before = len(self.hubs.calls)
        asked = 0
        for line in lines:
            out = self.agent.athome.handle(line, line.lower())
            asked += bool(out and out.get("waiting"))
        self.assertGreater(len(lines), 700)
        self.assertEqual(len(self.hubs.calls) - before, 0)
        self.assertEqual(asked, 0)


class AsLumaComes(unittest.TestCase):
    def test_nothing_reaches_the_network_until_the_owner_connects_something(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        calls = []
        agent.house.net = lambda *a, **k: calls.append(a)
        agent.house.look = lambda *a, **k: calls.append(a) or {}
        for line in ["turn on the tv", "open the garage", "set the thermostat to 70", "play jazz in the kitchen"]:
            agent.chat(line)
        self.assertEqual(calls, [])
        self.assertFalse(agent.integration_on("home_assistant"))


if __name__ == "__main__":
    unittest.main()
