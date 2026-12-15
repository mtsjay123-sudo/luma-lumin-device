"""Everything on the Wi-Fi, found and connected in one press (the owner, Dec 15: "all things connected to the WiFi can
be connected ... make it simple one step"): a TV and a speaker that speak UPnP, a WLED light, Shelly plugs, beside the
Roku, Hue and Home Assistant that were there. All with stand-ins that answer the way those devices' own published
interfaces do: no real TV, speaker, light or plug has been reached from here."""
import struct
import tempfile
import unittest
from pathlib import Path

from luma.agent import mdns
from luma.agent.house import House, HouseError, NAMED
from luma.agent.runtime import Agent
from luma.memory.store import Store

ROKU = "http://192.168.1.40:8060"
HUE = "http://192.168.1.30"
SONOS = "http://192.168.1.50:1400"
TV = "http://192.168.1.60:9197"
WLED = "http://192.168.1.52"
PLUG = "http://192.168.1.53"            # a newer Shelly (it answers /rpc)
DOUBLE = "http://192.168.1.54"          # an older Shelly with two relays
LOCKED = "http://192.168.1.55"          # a Shelly with a password on it
ODD = "http://192.168.1.70"             # says its volume is turned at somebody else's address
SLY = "http://192.168.1.72"             # answers with a document that tries to pull something in
AWAY = "http://8.8.8.8"             # not on the home network at all

SONOS_SAYS = """<?xml version="1.0"?><root xmlns="urn:schemas-upnp-org:device-1-0"><device>
<deviceType>urn:schemas-upnp-org:device:ZonePlayer:1</deviceType><friendlyName>192.168.1.50 - Sonos One</friendlyName>
<manufacturer>Sonos, Inc.</manufacturer><modelName>Sonos One</modelName><roomName>Kitchen</roomName>
<deviceList><device><deviceType>urn:schemas-upnp-org:device:MediaRenderer:1</deviceType><serviceList>
<service><serviceType>urn:schemas-upnp-org:service:RenderingControl:1</serviceType><controlURL>/MediaRenderer/RenderingControl/Control</controlURL></service>
<service><serviceType>urn:schemas-upnp-org:service:AVTransport:1</serviceType><controlURL>/MediaRenderer/AVTransport/Control</controlURL></service>
</serviceList></device></deviceList></device></root>"""
TV_SAYS = """<?xml version="1.0"?><root xmlns="urn:schemas-upnp-org:device-1-0"><device>
<deviceType>urn:schemas-upnp-org:device:MediaRenderer:1</deviceType><friendlyName>[TV] Den</friendlyName>
<manufacturer>Samsung Electronics</manufacturer><modelName>UN55TU7000</modelName><modelDescription>Samsung TV DMR</modelDescription>
<serviceList>
<service><serviceType>urn:schemas-upnp-org:service:RenderingControl:1</serviceType><controlURL>upnp/control/RenderingControl1</controlURL></service>
<service><serviceType>urn:schemas-upnp-org:service:AVTransport:1</serviceType><controlURL>/upnp/control/AVTransport1</controlURL></service>
</serviceList></device></root>"""
ODD_SAYS = TV_SAYS.replace("upnp/control/RenderingControl1", "http://8.8.8.8/turn").replace("[TV] Den", "Odd one")
SLY_SAYS = '<?xml version="1.0"?><!DOCTYPE root [<!ENTITY x SYSTEM "http://8.8.8.8/x">]>' + TV_SAYS.split("?>", 1)[1]


class Wifi:
    """What's on a home network, each answering the way its maker's own interface does."""

    def __init__(self):
        self.calls = []
        self.volume = 20
        self.muted = False
        self.playing = False

    def __call__(self, method, url, body=None, headers=None, form=False, raw=False, timeout=8):
        self.calls.append((method, url, body, dict(headers or {})))
        if url.startswith(AWAY):
            raise AssertionError("asked something off the home network: " + url)
        if url == SONOS + "/xml/device_description.xml": return SONOS_SAYS
        if url == TV + "/dmr": return TV_SAYS
        if url == ODD + "/desc.xml": return ODD_SAYS
        if url == SLY + "/desc.xml": return SLY_SAYS
        if url.startswith((SONOS, TV)) and method == "POST":
            action = (headers or {}).get("SOAPACTION", "").strip('"').split("#")[-1]
            assert isinstance(body, str) and f"<u:{action} " in body, body
            if action == "GetVolume": return f"<s:Envelope><CurrentVolume>{self.volume}</CurrentVolume></s:Envelope>"
            if action == "SetVolume": self.volume = int(body.split("<DesiredVolume>")[1].split("<")[0])
            if action == "GetMute": return f"<CurrentMute>{int(self.muted)}</CurrentMute>"
            if action == "SetMute": self.muted = "<DesiredMute>1<" in body
            if action == "Play": self.playing = True
            if action in ("Pause", "Stop"): self.playing = False
            if action == "GetTransportInfo": return f"<CurrentTransportState>{'PLAYING' if self.playing else 'PAUSED_PLAYBACK'}</CurrentTransportState>"
            return ""
        if url == WLED + "/json/info": return {"name": "Desk strip", "brand": "WLED", "leds": {"count": 60}}
        if url == WLED + "/json/state": return {"on": True, "bri": 128}
        if url == PLUG + "/shelly": return {"id": "shellyplus1-aa", "mac": "AA", "gen": 2, "app": "Plus1", "auth_en": False, "name": "Coffee maker"}
        if url == PLUG + "/rpc/Shelly.GetStatus": return {"switch:0": {"output": False}, "sys": {}, "wifi": {}}
        if url.startswith(PLUG + "/rpc/Switch.GetStatus"): return {"output": True}
        if url.startswith(PLUG + "/rpc/Switch.Set"): return {"was_on": False}
        if url == DOUBLE + "/shelly": return {"type": "SHSW-25", "mac": "BB", "auth": False}
        if url == DOUBLE + "/status": return {"relays": [{"ison": False}, {"ison": True}]}
        if url.startswith(DOUBLE + "/relay/"): return {"ison": False}
        if url == LOCKED + "/shelly": return {"type": "SHPLG-S", "mac": "CC", "auth": True}
        if url.startswith(ROKU):
            return "<device-info><user-device-name>Living Room</user-device-name><is-tv>true</is-tv><power-mode>PowerOn</power-mode></device-info>" if url.endswith("/query/device-info") else ""
        raise HouseError("It didn't answer.")


def look(search):
    if search == "roku:ecp": return {"192.168.1.40": {"location": ROKU + "/"}}
    if "basic" in search: return {"192.168.1.30": {"hue-bridgeid": "001788FFFE"}}
    if "ZonePlayer" in search: return {"192.168.1.50": {"location": SONOS + "/xml/device_description.xml"}}
    if "MediaRenderer" in search:
        return {"192.168.1.50": {"location": SONOS + "/xml/device_description.xml"}, "192.168.1.60": {"location": TV + "/dmr"},
                "192.168.1.70": {"location": ODD + "/desc.xml"}, "192.168.1.72": {"location": SLY + "/desc.xml"},
                "192.168.1.71": {"location": AWAY + "/desc.xml"},          # a device that points somewhere else
                "192.168.1.40": {"location": ROKU + "/dial/dd.xml"}}        # the Roku again: it's a Roku, once
    return {}


def names(kinds, wait=2.0):
    assert set(kinds) == set(NAMED)
    return [
        {"kind": "_wled._tcp.local", "name": "wled-desk", "host": "wled-desk.local", "ip": "192.168.1.52", "port": 80, "txt": {}},
        {"kind": "_shelly._tcp.local", "name": "shellyplus1-aa", "host": "", "ip": "192.168.1.53", "port": 80, "txt": {"gen": "2"}},
        {"kind": "_shelly._tcp.local", "name": "shellyswitch25-bb", "host": "", "ip": "192.168.1.54", "port": 80, "txt": {}},
        {"kind": "_shelly._tcp.local", "name": "shellyplug-cc", "host": "", "ip": "192.168.1.55", "port": 80, "txt": {}},
        {"kind": "_hue._tcp.local", "name": "Hue Bridge", "host": "", "ip": "192.168.1.30", "port": 443, "txt": {}},
        {"kind": "_home-assistant._tcp.local", "name": "Home", "host": "", "ip": "192.168.1.10", "port": 8123, "txt": {"internal_url": "http://192.168.1.10:8123"}},
        {"kind": "_googlecast._tcp.local", "name": "Chromecast-abc", "host": "", "ip": "192.168.1.61", "port": 8009, "txt": {"fn": "Bedroom TV"}},
        {"kind": "_airplay._tcp.local", "name": "Office", "host": "", "ip": "192.168.1.62", "port": 7000, "txt": {}},
        {"kind": "_hap._tcp.local", "name": "Front Door Lock", "host": "", "ip": "192.168.1.63", "port": 80, "txt": {}},
        {"kind": "_wled._tcp.local", "name": "far", "host": "", "ip": "8.8.8.8", "port": 80, "txt": {}},      # not at home: never listed
        {"kind": "_printer._tcp.local", "name": "a printer", "host": "", "ip": "192.168.1.90", "port": 631, "txt": {}},
    ]


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.t = [1_800_000_000.0]
        self.wifi = Wifi()
        self.house = House(self.store, net=self.wifi, look=look, names=names, clock=lambda: self.t[0])

    def since(self, n):
        return [(c[0], c[1]) for c in self.wifi.calls[n:]]

    def soap(self, n):
        return [(c[1], c[3]["SOAPACTION"].strip('"').split("#")[-1], c[2]) for c in self.wifi.calls[n:] if "SOAPACTION" in c[3]]


class Found(Base):
    def test_one_look_names_everything_with_the_step_it_needs(self):
        found = self.house.find()
        by = {(f["hub"], f["name"]): f for f in found}
        self.assertEqual({k for k, f in by.items() if f["step"] == "none"},
                         {("roku", "Roku"), ("upnp", "Kitchen speaker"), ("upnp", "Den TV"), ("wled", "wled-desk"),
                          ("shelly", "shellyplus1-aa"), ("shelly", "shellyswitch25-bb"), ("shelly", "shellyplug-cc")})
        self.assertEqual(by[("hue", "Philips Hue")]["step"], "button")
        self.assertEqual(len([f for f in found if f["hub"] == "hue"]), 1)             # heard two ways, listed once
        self.assertEqual((by[("ha", "Home Assistant")]["step"], by[("ha", "Home Assistant")]["where"]), ("signin", "http://192.168.1.10:8123"))
        through = {(f["hub"], f["name"]) for f in found if f["step"] == "ha"}
        self.assertEqual(through, {("cast", "Bedroom TV"), ("airplay", "Office"), ("homekit", "Front Door Lock")})
        self.assertTrue(all(f["how"] and f["connected"] is False for f in found))
        self.assertEqual([f["step"] for f in found], sorted((f["step"] for f in found), key=["none", "button", "signin", "ha"].index))

    def test_nothing_off_the_home_network_is_asked_or_listed_and_a_sly_answer_is_dropped(self):
        found = self.house.find()            # the stand-in raises if anything off the network is asked
        self.assertFalse([f for f in found if "8.8.8.8" in f["where"] or f["name"] in ("far", "Odd one", "a printer")])
        self.assertFalse([c for c in self.wifi.calls if "8.8.8.8" in c[1]])
        with self.assertRaises(HouseError): self.house.upnp_add(AWAY + "/desc.xml")
        with self.assertRaises(HouseError): self.house.upnp_add(SLY + "/desc.xml")
        with self.assertRaises(HouseError): self.house.upnp_add(ODD + "/desc.xml")      # its volume is at someone else's address
        with self.assertRaises(HouseError): self.house.wled_add(AWAY)
        with self.assertRaises(HouseError): self.house.shelly_add("http://127.0.0.1")
        self.assertFalse(self.house.connected())

    def test_a_house_given_a_stand_in_for_the_wifi_asks_nothing_real_by_name(self):
        quiet = House(self.store, net=self.wifi, look=look, clock=lambda: self.t[0])
        self.assertEqual(quiet.names(list(NAMED)), [])


class OnePress(Base):
    def test_one_press_connects_everything_that_needs_nothing(self):
        made = self.house.connect_all()
        self.assertEqual(set(made["added"]), {"Living Room TV", "Kitchen speaker", "Den TV", "Desk strip", "Coffee maker", "Shelly SHSW-25 1", "Shelly SHSW-25 2"})
        self.assertEqual([f["name"] for f in made["failed"]], ["shellyplug-cc"])
        self.assertIn("password", made["failed"][0]["why"])                  # and why is said
        self.assertEqual(set(self.house.usable()), {"media_player.living_room_tv", "media_player.kitchen_speaker", "media_player.den_tv",
                                                    "light.desk_strip", "switch.coffee_maker", "switch.shelly_shsw_25_1", "switch.shelly_shsw_25_2"})
        waiting = {(f["hub"], f["step"]) for f in made["found"] if not f["connected"] and f["step"] in ("button", "signin")}
        self.assertEqual(waiting, {("hue", "button"), ("ha", "signin")})     # each still wants its one step
        self.assertFalse(self.store.all("house"))                           # nothing needed a pass, so none is kept

    def test_pressing_again_adds_nothing_twice(self):
        self.house.connect_all()
        hubs = sorted(self.house.state()["hubs"])
        again = self.house.connect_all()
        self.assertEqual((again["added"], sorted(self.house.state()["hubs"])), ([], hubs))
        self.assertEqual({f["name"] for f in again["found"] if f["connected"]},
                         {"Roku", "Kitchen speaker", "Den TV", "wled-desk", "shellyplus1-aa", "shellyswitch25-bb"})

    def test_the_app_is_told_names_and_kinds_and_never_more(self):
        self.house.connect_all()
        view = self.house.view()
        self.assertEqual({h["kind"] for h in view["hubs"]}, {"roku", "upnp", "wled", "shelly"})
        self.assertEqual({h["name"]: h["count"] for h in view["hubs"]}["Shelly SHSW-25"], 2)


class Used(Base):
    def setUp(self):
        super().setUp()
        self.house.connect_all()

    def test_a_tv_is_turned_up_muted_and_paused_the_way_its_own_app_does_it(self):
        n = len(self.wifi.calls)
        self.house.call("media_player/volume_up", ["media_player.den_tv"])
        self.assertEqual([(u, a) for u, a, _ in self.soap(n)], [(TV + "/upnp/control/RenderingControl1", "GetVolume"), (TV + "/upnp/control/RenderingControl1", "SetVolume")])
        self.assertEqual(self.wifi.volume, 25)
        self.house.call("media_player/volume_down", ["media_player.den_tv"]); self.house.call("media_player/volume_down", ["media_player.den_tv"])
        self.assertEqual(self.wifi.volume, 15)
        self.house.call("media_player/volume_mute", ["media_player.den_tv"], {"is_volume_muted": True})
        self.assertTrue(self.wifi.muted)
        self.house.call("media_player/volume_mute", ["media_player.den_tv"])            # no word either way: the other one
        self.assertFalse(self.wifi.muted)
        self.house.call("media_player/media_play", ["media_player.den_tv"]); self.assertTrue(self.wifi.playing)
        self.assertEqual(self.house.status("media_player.den_tv")["state"], "playing")
        self.house.call("media_player/media_pause", ["media_player.den_tv"]); self.assertFalse(self.wifi.playing)
        self.assertEqual(self.soap(-1)[0][:2], (TV + "/upnp/control/AVTransport1", "Pause"))

    def test_what_that_kind_of_tv_cant_do_is_said_plainly_and_nothing_is_sent(self):
        n = len(self.wifi.calls)
        for service, extra in (("media_player/turn_on", {}), ("media_player/turn_off", {}), ("media_player/select_source", {"source": "netflix"})):
            with self.assertRaises(HouseError) as said:
                self.house.call(service, ["media_player.den_tv"], extra)
            self.assertIn("Home Assistant", str(said.exception))
        self.assertEqual(self.since(n), [])

    def test_a_speaker_plays_a_stream_and_stops(self):
        n = len(self.wifi.calls)
        self.house.call("media_player/play_media", ["media_player.kitchen_speaker"], {"media_content_id": "https://stream.example/jazz"})
        sent = self.soap(n)
        self.assertEqual([a for _, a, _ in sent], ["SetAVTransportURI", "Play"])
        self.assertIn("<CurrentURI>x-rincon-mp3radio://stream.example/jazz</CurrentURI>", sent[0][2])
        self.assertTrue(sent[0][0].startswith(SONOS + "/MediaRenderer/AVTransport/Control"))
        self.house.call("media_player/turn_off", ["media_player.kitchen_speaker"]); self.assertFalse(self.wifi.playing)
        with self.assertRaises(HouseError):
            self.house.call("media_player/play_media", ["media_player.kitchen_speaker"], {"media_content_id": "file:///etc/passwd"})
        with self.assertRaises(HouseError):
            self.house.call("media_player/play_media", ["media_player.kitchen_speaker"], {"media_content_id": "https://a.example/x</CurrentURI><y>"})

    def test_a_light_dims_and_plugs_switch(self):
        self.house.call("light/turn_on", ["light.desk_strip"], {"brightness_pct": 50})
        self.assertEqual(self.wifi.calls[-1][:3], ("POST", WLED + "/json/state", {"on": True, "bri": 128}))
        self.house.call("light/turn_off", ["light.desk_strip"])
        self.assertEqual(self.wifi.calls[-1][2], {"on": False})
        self.assertEqual(self.house.status("light.desk_strip")["state"], "on")
        self.house.call("switch/turn_on", ["switch.coffee_maker"])
        self.assertEqual(self.wifi.calls[-1][:2], ("GET", PLUG + "/rpc/Switch.Set?id=0&on=true"))
        self.assertEqual(self.house.status("switch.coffee_maker")["state"], "on")
        self.house.call("switch/turn_off", ["switch.shelly_shsw_25_2"])
        self.assertEqual(self.wifi.calls[-1][:2], ("GET", DOUBLE + "/relay/1?turn=off"))
        self.assertEqual(self.house.status("switch.shelly_shsw_25_2")["state"], "off")

    def test_one_switched_off_in_the_app_isnt_used_and_forgetting_takes_it_away(self):
        self.house.use("light.desk_strip", False)
        with self.assertRaises(HouseError): self.house.call("light/turn_on", ["light.desk_strip"])
        key = next(k for k in self.house.state()["hubs"] if k.startswith("upnp") and "den" in k)
        self.house.forget(key)
        self.assertNotIn("media_player.den_tv", self.house.usable())


class SaidOutLoud(Base):
    """A whole Luma, everything connected with the one press, asked the way people ask."""

    def setUp(self):
        super().setUp()
        self.wifi_only = Wifi()
        self.house.net = self.wifi
        # a home with the UPnP TV as its only TV: no Roku in this one
        self.house.look = lambda search: {k: v for k, v in look(search).items() if k != "192.168.1.40"}
        self.house.connect_all()
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.clock = lambda: self.t[0]
        self.agent.house = self.house
        self.agent.athome.house = self.house
        self.agent.athome.fetch = lambda method, url, headers, payload=None: [{"name": "Jazz FM", "url_resolved": "https://stream.example/jazz"}]
        self.agent.enable("home_assistant", True)
        self.agent.enable("music", True)

    def said(self, line):
        n = len(self.wifi.calls)
        reply = self.agent.chat(line)
        return reply.get("text", "") if isinstance(reply, dict) else str(reply), self.wifi.calls[n:]

    def test_the_tv_the_light_the_plug_and_the_speaker(self):
        _, calls = self.said("turn the tv up")
        self.assertEqual(self.wifi.volume, 25, calls)
        self.said("mute the tv"); self.assertTrue(self.wifi.muted)
        self.said("unmute the tv"); self.assertFalse(self.wifi.muted)
        self.wifi.playing = True
        self.said("pause the tv"); self.assertFalse(self.wifi.playing)
        _, calls = self.said("dim the desk strip to 30%")
        self.assertEqual(calls[-1][:3], ("POST", WLED + "/json/state", {"on": True, "bri": 76}), calls)
        _, calls = self.said("turn on the coffee maker")
        self.assertEqual(calls[-1][1], PLUG + "/rpc/Switch.Set?id=0&on=true", calls)
        text, calls = self.said("play jazz in the kitchen")
        self.assertIn("SetAVTransportURI", [c[3].get("SOAPACTION", "").strip('"').split("#")[-1] for c in calls], text)

    def test_asked_for_what_that_tv_cant_do_luma_says_so_and_never_says_done(self):
        text, calls = self.said("turn off the tv")
        self.assertEqual([c for c in calls if c[0] == "POST"], [])
        self.assertIn("Home Assistant", text)

    def test_talk_about_the_house_reaches_nothing(self):
        for line in ("the tv at the bar was so loud last night", "my coffee maker broke again lol", "we used to play jazz in the kitchen growing up"):
            _, calls = self.said(line)
            self.assertEqual(calls, [], line)


class MovedToTheLamp(Base):
    def setUp(self):
        super().setUp()
        self.house.connect_all()
        lamp_dir = Path(self.temp.name) / "lamp"
        lamp_dir.mkdir()
        self.lamp_store = Store(lamp_dir / "s.db", lamp_dir / "k")
        self.addCleanup(self.lamp_store.close)
        self.lamp_wifi = Wifi()
        self.lamp = House(self.lamp_store, net=self.lamp_wifi, look=look, names=names, clock=lambda: self.t[0])

    def test_what_was_found_moves_and_works_on_the_lamp(self):
        took = self.lamp.take(self.house.bundle())
        self.assertEqual(set(took["taken"]), set(self.house.state()["hubs"]))
        self.assertEqual(self.lamp.usable(), self.house.usable())
        self.lamp.call("media_player/volume_up", ["media_player.den_tv"]); self.assertEqual(self.lamp_wifi.volume, 25)
        self.lamp.call("switch/turn_off", ["switch.shelly_shsw_25_2"])
        self.assertEqual(self.lamp_wifi.calls[-1][1], DOUBLE + "/relay/1?turn=off")
        self.lamp.call("light/turn_on", ["light.desk_strip"])
        self.assertEqual(self.lamp_wifi.calls[-1][1], WLED + "/json/state")

    def test_a_lamp_refuses_a_bundle_made_to_send_it_somewhere_else(self):
        bundle = self.house.bundle()
        tv = next(k for k in bundle["hubs"] if k.startswith("upnp") and "den" in k)
        plug = next(k for k in bundle["hubs"] if k.startswith("shelly") and "coffee" in k)
        light = next(k for k in bundle["hubs"] if k.startswith("wled"))
        hostile = {"version": 1, "hubs": {
            tv: {**bundle["hubs"][tv], "rc": "//8.8.8.8/turn"},                     # a path that's really another host
            "upnp:two": {**bundle["hubs"][tv], "rc": "/ok", "av": "/a b\r\nHost: x"},    # a path with a line break in it
            light: {**bundle["hubs"][light], "where": "http://8.8.8.8"},            # a light that isn't at home
            "wled:self": {**bundle["hubs"][light], "where": "http://127.0.0.1"},         # the lamp itself
            plug: bundle["hubs"][plug],
            "upnp:lock": {**bundle["hubs"][tv]},
        }, "devices": [
            {"id": "switch.coffee_maker", "name": "Coffee maker", "kind": "switch", "via": plug, "ref": "switch:0/../../rpc/Sys.Reboot"},
            {"id": "light.coffee_maker", "name": "Coffee maker", "kind": "light", "via": plug, "ref": "switch:0"},     # a kind that isn't its part
            {"id": "lock.front_door", "name": "Front door", "kind": "lock", "via": "upnp:lock", "ref": ""},              # a TV isn't a lock
            {"id": "media_player.den_tv", "name": "Den TV", "kind": "media_player", "via": "upnp:lock", "ref": "http://8.8.8.8"},
        ]}
        took = self.lamp.take(hostile)
        self.assertEqual(set(took["taken"]), {plug, "upnp:lock"})
        self.assertEqual(self.lamp.usable(), ["media_player.den_tv"])
        self.assertEqual(self.lamp.device("media_player.den_tv")["ref"], TV)             # reached only where its hub is
        self.lamp.call("media_player/volume_up", ["media_player.den_tv"])
        self.assertFalse([c for c in self.lamp_wifi.calls if not c[1].startswith(TV)])


class FromTheApps(Base):
    """The route both apps call (/api/house), and the one screen both draw (connect.js)."""

    def setUp(self):
        super().setUp()
        import threading
        from luma.control.server import make_server
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.house = self.house
        self.agent.athome.house = self.house
        server = make_server(self.agent, 0)
        self.ctx = server.control_context
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (self.ctx.stop.set(), server.shutdown(), server.server_close()))
        self.base = f"http://127.0.0.1:{server.server_port}"

    def call(self, data=None, owner=True, path="/api/house"):
        import json
        import urllib.error
        import urllib.request
        headers = {"Content-Type": "application/json", "Origin": self.base}
        if owner:
            headers["Cookie"] = "luma_owner=" + self.ctx.owner_session
        request = urllib.request.Request(self.base + path, data=None if data is None else json.dumps(data).encode(), headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read()
                return response.status, (json.loads(body) if path.startswith("/api/") else body.decode())
        except urllib.error.HTTPError as error:
            return error.code, {}

    def test_one_press_from_the_app_connects_what_needs_nothing_and_turns_home_on(self):
        self.assertFalse(self.agent.integration_on("home_assistant"))
        status, got = self.call({"action": "connect_all"})
        self.assertEqual(status, 200)
        self.assertEqual(len(got["added"]), 7)
        self.assertEqual({(d["name"], d["shelf"]) for d in got["house"]["devices"]},
                         {("Living Room TV", "tv"), ("Den TV", "tv"), ("Kitchen speaker", "speaker"), ("Desk strip", "light"),
                          ("Coffee maker", "plug"), ("Shelly SHSW-25 1", "plug"), ("Shelly SHSW-25 2", "plug")})
        self.assertTrue(got["house"]["on"])
        self.assertEqual({f["shelf"] for f in got["found"] if f["step"] == "ha"}, {"tv", "speaker", "other"})
        status, got = self.call({"action": "forget", "hub": next(h["hub"] for h in got["house"]["hubs"] if h["name"] == "Den TV")})
        self.assertNotIn("Den TV", [d["name"] for d in got["house"]["devices"]])
        status, got = self.call({"action": "connect", "hub": "upnp", "where": TV + "/dmr"})          # one row, one press
        self.assertIn("Den TV", [d["name"] for d in got["house"]["devices"]])
        self.assertEqual(self.call({"action": "connect", "hub": "hue", "where": HUE})[0], 400)        # Hue still wants its button

    def test_nobody_but_the_owner_and_never_kids_mode(self):
        self.assertNotEqual(self.call({"action": "connect_all"}, owner=False)[0], 200)
        self.assertFalse(self.house.connected())
        self.agent.set_mode("kids")
        self.assertIn(self.call({"action": "connect_all"})[0], (400, 403))      # refused, by the house or before it
        self.assertFalse(self.house.connected())

    def test_both_apps_are_given_the_one_screen(self):
        status, js = self.call(path="/connect.js")
        self.assertEqual(status, 200)
        self.assertIn("window.LumaConnect", js)
        self.assertIn("Connect once and it stays connected", js)
        self.assertNotIn("innerHTML = f.", js); self.assertNotIn("innerHTML = d.", js)      # a device's own words are only ever text
        self.assertEqual(self.call(path="/connect.css")[0], 200)
        for page, app in (("/desktop/", "/desktop/desktop.js"), ("/phone/", "/phone/phone.js")):
            html = self.call(path=page)[1]
            self.assertIn('<script src="/connect.js"></script>', html, page)
            self.assertIn('href="/connect.css"', html, page)
            self.assertLess(html.index('src="/connect.js"'), html.index(f'src="{app}"'), page)


def packet(records, questions=0):
    """An mDNS answer, written out by hand: [(name, type, body bytes)]."""
    def name(n):
        return b"".join(bytes([len(p)]) + p.encode() for p in n.strip(".").split(".")) + b"\x00"
    out = struct.pack("!HHHHHH", 0, 0x8400, questions, len(records), 0, 0)
    for n, kind, body in records:
        out += name(n) + struct.pack("!HHIH", kind, 1, 120, len(body)) + body
    return out, name


class ByName(unittest.TestCase):
    def answer(self):
        _, name = packet([])
        kind, inst, host = "_wled._tcp.local", "wled-desk._wled._tcp.local", "wled-desk.local"
        srv = struct.pack("!HHH", 0, 0, 80) + name(host)
        txt = b"\x08mac=aabb" + b"\x09Gen=two=2"
        return packet([(kind, mdns.PTR, name(inst)), (inst, mdns.SRV, srv), (inst, mdns.TXT, txt), (host, mdns.A, bytes([192, 168, 1, 52]))])[0]

    def test_an_answer_is_read_into_a_plain_row(self):
        got = mdns.rows([("192.168.1.52", self.answer())], ["_wled._tcp.local"])
        self.assertEqual(got, [{"kind": "_wled._tcp.local", "name": "wled-desk", "host": "wled-desk.local", "ip": "192.168.1.52", "port": 80,
                                "txt": {"mac": "aabb", "gen": "two=2"}}])

    def test_names_written_short_with_pointers_are_followed(self):
        head = struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0)
        kind = b"\x05_wled\x04_tcp\x05local\x00"                      # at offset 12
        body = b"\x04desk" + b"\xc0\x0c"                              # "desk" + a pointer back to the kind
        data = head + kind + struct.pack("!HHIH", mdns.PTR, 1, 120, len(body)) + body
        self.assertEqual(mdns.rows([("10.0.0.7", data)], ["_wled._tcp.local"])[0]["name"], "desk")

    def test_an_answer_from_off_the_home_network_or_for_something_unasked_is_dropped(self):
        self.assertEqual(mdns.rows([("8.8.8.8", self.answer())], ["_wled._tcp.local"]), [])
        self.assertEqual(mdns.rows([("192.168.1.52", self.answer())], ["_shelly._tcp.local"]), [])

    def test_an_address_in_the_answer_that_isnt_at_home_isnt_believed(self):
        data = self.answer().replace(bytes([192, 168, 1, 52]), bytes([8, 8, 8, 8]))
        self.assertEqual(mdns.rows([("192.168.1.52", data)], ["_wled._tcp.local"])[0]["ip"], "192.168.1.52")     # who really sent it

    def test_nonsense_never_raises(self):
        good = self.answer()
        loop = struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0) + b"\xc0\x0c" + struct.pack("!HHIH", mdns.PTR, 1, 1, 2) + b"\xc0\x0c"
        junk = [b"", b"\x00" * 5, b"\xff" * 64, good[:20], good[:-3], loop, bytes(range(256))]
        for cut in range(0, len(good), 7):
            junk.append(good[:cut])
        self.assertEqual(mdns.rows([("192.168.1.52", j) for j in junk], ["_wled._tcp.local"]), [])

    def test_the_question_asks_for_each_kind_and_carries_nothing_else(self):
        q = mdns._question(["_wled._tcp.local", "_shelly._tcp.local"])
        self.assertEqual(struct.unpack("!HHHHHH", q[:12]), (0, 0, 2, 0, 0, 0))
        self.assertEqual(q[12:], b"\x05_wled\x04_tcp\x05local\x00\x00\x0c\x80\x01" + b"\x07_shelly\x04_tcp\x05local\x00\x00\x0c\x80\x01")


if __name__ == "__main__":
    unittest.main()
