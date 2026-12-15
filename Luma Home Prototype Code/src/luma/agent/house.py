"""The house, connected once (the owner, Dec 7: "connect to it one time, and then forever it's always connected ...
turn on the TV ... the thermostat, play music in the house ... optimize for simplicity").

Three ways in. Each is set up once from the app and then kept: nothing to type again, nothing that runs out.

- **Home Assistant**, the owner's own hub at home (open source, Apache-2.0). They sign in once on Home Assistant's own
  page. Luma keeps the refresh pass it's given, sealed, and asks for a fresh short pass whenever it needs one, forever,
  until the owner forgets it here or takes it back in Home Assistant. Everything Home Assistant knows becomes Luma's to
  use: lights, switches, fans, TVs and speakers (and an infrared remote for an older TV), the thermostat, blinds,
  scenes, locks and the garage. A pasted long-lived token still works for anyone who prefers it.
- **A Roku TV or stick**, found on the Wi-Fi. Nothing to sign in to: Luma is its remote (power, volume, play, the
  apps).
- **Philips Hue**, found on the Wi-Fi. They press the button on the bridge once.

And everything else on the Wi-Fi that answers without an account (the owner, Dec 15: "all things connected to the WiFi
can be connected ... make it simple one step"). One press of Find asks the network two ways (SSDP, and by name:
`luma.agent.mdns`) and connects, in that same press, every device that needs nothing: a Roku, a TV or a speaker that
speaks UPnP (Sonos, and most smart TVs: volume, mute, play and pause; not power or its apps), a WLED light, a Shelly
plug or switch. Hue still wants its button and Home Assistant its sign-in. What's found but has no way in of Luma's own
(Chromecast and Google TV, Apple TV and AirPlay, HomeKit, Matter, ESPHome, Fire TV) is named with the way in it does
have: Home Assistant, which Luma then uses it through. A device that only works through its maker's cloud isn't on the
Wi-Fi to be found; that goes through Home Assistant too.

What leaves the home: nothing. Every call goes to a device on their own network (a private address or a `.local`
name), or to their own Home Assistant over https. Looking for devices happens only when the owner presses Find in the
app (a question on their own Wi-Fi). Nothing here runs as Luma comes: the Home switch (`home_assistant`) is off until
they turn it on, and `scripts/egress_check.py` stays at 0 hosts.

Opening the garage and unlocking a door are the owner's yes (rule 5): asked out loud, Luma asks for Confirm on their
paired phone and does it on the tap; tapped in the app, the tap is the yes. Closing and locking are done when said.
Never in kids mode. A pass or a pairing key is sealed in the store and never handed back to an app, a brain or a log.
"""
from __future__ import annotations

import concurrent.futures
import ipaddress
import json
import re
import secrets
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from luma.agent import mdns

KEY = "house"               # the setting: which hubs are connected and the devices found (never a pass)
KINDS = {"light", "switch", "fan", "media_player", "climate", "cover", "lock", "scene", "remote", "sensor"}
SAY = {"light": "light", "switch": "switch", "fan": "fan", "media_player": "TV or speaker", "climate": "thermostat",
       "cover": "blind or door", "lock": "lock", "scene": "scene", "remote": "remote", "sensor": "sensor"}
OPENS = {"cover/open_cover", "lock/unlock", "lock/open"}       # the owner's yes, every time
WAIT = 120                                                     # seconds a Confirm on the phone stays open
ROKU_APPS = {"netflix": "12", "youtube": "837", "hulu": "2285", "disney": "291097", "disney plus": "291097", "disney+": "291097",
             "prime video": "13", "prime": "13", "amazon prime": "13", "max": "61322", "hbo max": "61322", "peacock": "593099",
             "paramount": "31440", "paramount plus": "31440", "apple tv": "551012", "spotify": "22297", "plex": "13535",
             "pluto": "74519", "pluto tv": "74519", "tubi": "41468", "the roku channel": "151908", "espn": "34376"}


RENDERER = "urn:schemas-upnp-org:device:MediaRenderer:1"      # a TV or a speaker that speaks UPnP
SONOS = "urn:schemas-upnp-org:device:ZonePlayer:1"
# What the Wi-Fi is asked for by name, and what each answer is.
NAMED = {"_wled._tcp.local": "wled", "_shelly._tcp.local": "shelly", "_hue._tcp.local": "hue", "_home-assistant._tcp.local": "ha",
         "_googlecast._tcp.local": "cast", "_airplay._tcp.local": "airplay", "_hap._tcp.local": "homekit",
         "_matter._tcp.local": "matter", "_matterc._udp.local": "matter", "_esphomelib._tcp.local": "esphome",
         "_androidtvremote2._tcp.local": "androidtv", "_amzn-wplay._tcp.local": "firetv", "_nanoleafapi._tcp.local": "nanoleaf"}
# The step each kind of thing needs: none (connected on the press of Find), the bridge's button, or a sign-in.
STEPS = {"roku": "none", "upnp": "none", "wled": "none", "shelly": "none", "hue": "button", "ha": "signin"}
# Found on the Wi-Fi, with no way in of Luma's own: used through Home Assistant once that's signed in to.
THROUGH = {"cast": "Chromecast or Google TV", "airplay": "Apple TV or AirPlay speaker", "homekit": "HomeKit device",
           "matter": "Matter device", "esphome": "ESPHome device", "androidtv": "Android TV", "firetv": "Fire TV", "nanoleaf": "Nanoleaf lights"}
HOW = {"none": "Nothing to do.", "button": "Press the button on the bridge once.", "signin": "Sign in once.",
       "ha": "Works through Home Assistant."}
# The shelf each thing sits on in the app: what it is to the person, not how it's reached.
SHELF = {"roku": "tv", "cast": "tv", "androidtv": "tv", "firetv": "tv", "airplay": "speaker", "wled": "light", "hue": "light",
         "nanoleaf": "light", "shelly": "plug", "ha": "hub", "homekit": "other", "matter": "other", "esphome": "other"}
OWN = ("upnp", "wled", "shelly")                                # connected with nothing: no pass, no button
PATH = re.compile(r"/(?!/)[A-Za-z0-9_\-./:%~+]{0,200}")         # a control path on a TV or a speaker


class HouseError(Exception):
    """Said to the owner as it is."""


# -- the network, on their own Wi-Fi only ---------------------------------------------------------------------------
def local(host):
    """A device on their own network: a private or loopback address, or a name that only resolves at home."""
    host = (host or "").strip("[]").lower()
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return host == "localhost" or host.endswith((".local", ".lan", ".home.arpa", ".home", ".internal"))


def _only_here(host):
    """An address that means this very machine, or nothing off it: loopback, link-local, unspecified. It can't be handed
    to another Luma: there it would point at that Luma itself."""
    host = str(host or "").strip("[]").lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast


def _address(url, https_or_local=True):
    u = urllib.parse.urlsplit(str(url or "").strip())
    if u.scheme not in {"http", "https"} or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise HouseError("That address doesn't look right. It looks like http://homeassistant.local:8123.")
    if https_or_local and u.scheme == "http" and not local(u.hostname):
        raise HouseError("Away from home, Home Assistant needs an https address.")
    return f"{u.scheme}://{u.netloc}".rstrip("/")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def net(method, url, body=None, headers=None, form=False, raw=False, timeout=8):
    """One call to a device at home. JSON back unless `raw` (Roku answers in XML or nothing)."""
    data = None
    headers = dict(headers or {})
    if isinstance(body, (str, bytes)):          # already written out (a TV or a speaker is asked in XML)
        data = body.encode() if isinstance(body, str) else body
        headers.setdefault("Content-Type", 'text/xml; charset="utf-8"')
    elif body is not None:
        data = (urllib.parse.urlencode(body) if form else json.dumps(body)).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=timeout) as answer:
            content = answer.read(2_000_001)
    except urllib.error.HTTPError as e:
        raise HouseError(f"It said no (HTTP {e.code}).") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise HouseError("It didn't answer.") from None
    if len(content) > 2_000_000:
        raise HouseError("It answered with too much.")
    if raw:
        return content.decode("utf-8", "replace")
    return json.loads(content) if content.strip() else {}


def ssdp(search, wait=2.0):
    """Ask the Wi-Fi who's there (SSDP, the way a TV app finds a Roku). Only when the owner presses Find."""
    msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\n"
           f"MX: 1\r\nST: {search}\r\n\r\n").encode()
    found = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        sock.settimeout(0.3)
        sock.sendto(msg, ("239.255.255.250", 1900))
        end = time.monotonic() + wait
        while time.monotonic() < end:
            try:
                data, (ip, _) = sock.recvfrom(4096)
            except socket.timeout:
                continue
            if not local(ip):
                continue
            head = {k.strip().lower(): v.strip() for k, _, v in (line.partition(":") for line in data.decode("latin-1").split("\r\n")[1:]) if k}
            found[ip] = head
    except OSError:
        pass
    finally:
        sock.close()
    return found


def _slug(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")[:40] or "device"


def shelf(d):
    """Which shelf a connected device sits on in the app."""
    kind, name = d.get("kind"), str(d.get("name") or "").lower()
    if kind == "media_player":
        return "tv" if d.get("roku") or d.get("tv") or re.search(r"\b(?:tv|television|roku)\b", name + " " + str(d.get("id") or "")) else "speaker"
    return {"light": "light", "switch": "plug", "fan": "plug", "climate": "climate", "cover": "door", "lock": "door"}.get(kind, "other")


def _xml(text):
    """What a device says about itself, read as XML. It's a stranger's text: nothing in it is fetched or expanded."""
    text = str(text or "")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", text, re.I):
        raise HouseError("That didn't look right.")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise HouseError("That didn't look right.") from None
    for el in root.iter():
        el.tag = str(el.tag).rsplit("}", 1)[-1]
    return root


def _at_home(where):
    """The address of a device that has to be on the home's own network: http, a private address, nothing else."""
    base = _address(where, False)
    host = urllib.parse.urlsplit(base).hostname or ""
    if not local(host) or _only_here(host):
        raise HouseError("That one isn't on your home network.")
    return base


# -- the house -------------------------------------------------------------------------------------------------------
class House:
    """`store` keeps what's connected (a setting) and each pass (sealed). `net` reaches a device; `look` asks the Wi-Fi.
    `home` is Luma's own address as their browser sees it, for Home Assistant's sign-in page to come back to."""

    def __init__(self, store, net=net, look=ssdp, clock=time.time, names=None):
        self.store = store
        self.net = net
        self.look = look
        # Asking by name (mDNS). A House given a stand-in for the Wi-Fi asks nothing real by name either.
        self.names = names if names is not None else (mdns.ask if look is ssdp else (lambda kinds, wait=2.0: []))
        self.clock = clock
        self._pass = {}          # a short-lived Home Assistant pass, in memory only
        self._starting = {}      # a sign-in under way: state -> (address, client id)

    # -- what's kept ------------------------------------------------------------------------------------------------
    def state(self):
        st = self.store.setting(KEY) or {}
        return {"hubs": dict(st.get("hubs") or {}), "devices": list(st.get("devices") or [])}

    def _save(self, st):
        self.store.set_setting(KEY, {"hubs": st["hubs"], "devices": st["devices"]})

    def _secret(self, hub):
        st = self.state()["hubs"].get(hub) or {}
        row = self.store.get("house", st.get("secret") or "") if st.get("secret") else None
        return (row or {}).get("value")

    def _keep_secret(self, hub, value):
        st = self.state()
        old = (st["hubs"].get(hub) or {}).get("secret")
        row = self.store.put_secret("house", {"hub": hub, "value": value, "kept": self.clock()}, old)
        return row["id"]

    def connected(self):
        return bool(self.state()["hubs"])

    def view(self):
        """For the apps: the hubs and the devices, names and kinds only. Never a pass, a key or an address's secret."""
        st = self.state()
        hubs = [{"hub": k, "kind": k.split(":")[0], "name": v.get("name") or k, "at": v.get("at"), "where": v.get("where") or "",
                 "ok": v.get("ok", True), "count": sum(1 for d in st["devices"] if d["via"] == k)}
                for k, v in sorted(st["hubs"].items())]
        devices = [{"id": d["id"], "name": d["name"], "kind": d["kind"], "say": SAY.get(d["kind"], d["kind"]), "via": d["via"], "shelf": shelf(d),
                    "use": d.get("use", True), "opens": d["kind"] in {"lock"} or (d["kind"] == "cover" and d.get("garage"))}
                   for d in st["devices"]]
        return {"hubs": hubs, "devices": devices, "connected": bool(hubs)}

    def usable(self):
        """Entity ids Luma may use: every device found, unless the owner switched one off in the app."""
        return sorted(d["id"] for d in self.state()["devices"] if d.get("use", True) and d["kind"] in KINDS)

    def device(self, entity):
        return next((d for d in self.state()["devices"] if d["id"] == entity), None)

    def use(self, entity, on):
        st = self.state()
        for d in st["devices"]:
            if d["id"] == entity:
                d["use"] = bool(on)
        self._save(st)
        return self.view()

    def forget(self, hub):
        st = self.state()
        kept = (st["hubs"].pop(hub, None) or {}).get("secret")
        if kept:
            self.store.delete("house", kept)
        st["devices"] = [d for d in st["devices"] if d["via"] != hub]
        self._pass.pop(hub, None)
        self._save(st)
        return self.view()

    def forget_all(self):
        for hub in list(self.state()["hubs"]):
            self.forget(hub)
        self.store.set_setting(KEY, {"hubs": {}, "devices": []})

    # -- moving the home to the lamp (the owner, Dec 7: "for now the MacBook, later the device") ------------------------
    def bundle(self):
        """Everything this Luma knows about the home, passes included, to hand to the owner's Luma lamp over the paired
        Link (luma.control.link: HTTPS pinned to that one lamp). Only for that; never shown, logged or sent anywhere else."""
        st = self.state()
        hubs = {}
        for key, hub in st["hubs"].items():
            hubs[key] = {k: v for k, v in hub.items() if k != "secret"}
            value = self._secret(key)
            if value:
                hubs[key]["pass"] = value
        return {"version": 1, "hubs": hubs, "devices": st["devices"]}

    def take(self, bundle):
        """The home, handed over from the owner's computer: each hub checked, each pass sealed in this Luma's own store,
        the devices kept as they were (a device the owner switched off stays off). What this Luma already had of the same
        hub is replaced; the rest stays."""
        if not isinstance(bundle, dict) or bundle.get("version") != 1 or not isinstance(bundle.get("hubs"), dict):
            raise HouseError("That isn't a home I can take.")
        st = self.state()
        taken = set()
        for key, hub in list(bundle["hubs"].items())[:20]:
            if not isinstance(hub, dict) or not re.fullmatch(r"(ha|hue|roku(:[a-z0-9_]{1,40})?|(upnp|wled|shelly):[a-z0-9_]{1,40})", str(key)):
                continue
            where = str(hub.get("where") or "")
            try:
                base = _address(where, key == "ha")
            except HouseError:
                continue
            host = urllib.parse.urlsplit(base).hostname or ""
            if key != "ha" and not local(host):
                continue                     # a Roku or a Hue bridge is on the home's own network, or it isn't taken
            if _only_here(host):
                continue                     # "localhost" on the computer isn't the same place on the lamp: it stays where it was
            secret = hub.get("pass")
            if key == "ha":
                if not isinstance(secret, dict) or not (secret.get("long") or (secret.get("refresh") and secret.get("client"))):
                    continue                 # Home Assistant without its pass is no use, and what the lamp had stays
                secret = {k: str(secret[k])[:4096] for k in ("long", "refresh", "client") if secret.get(k)}
            elif key == "hue":
                if not isinstance(secret, dict) or not secret.get("user"):
                    continue
                secret = {"user": str(secret["user"])[:200]}
            else:
                secret = None                # a Roku needs no pass
            kept = {k: hub[k] for k in ("name", "at", "ok", "tv") if k in hub}
            if key.startswith("upnp"):       # a TV or a speaker is asked only on the paths it gave, on its own address
                if not PATH.fullmatch(str(hub.get("rc") or "")) or (hub.get("av") and not PATH.fullmatch(str(hub["av"]))):
                    continue
                kept.update(rc=str(hub["rc"]), av=str(hub.get("av") or ""), tv=bool(hub.get("tv")), sonos=bool(hub.get("sonos")))
            elif key.startswith("shelly"):
                kept["gen"] = 2 if hub.get("gen") == 2 else 1
            old = (st["hubs"].get(key) or {}).get("secret")
            st["hubs"][key] = {**kept, "name": str(hub.get("name") or "Home")[:60], "where": base}
            if secret:
                st["hubs"][key]["secret"] = self.store.put_secret("house", {"hub": key, "value": secret, "kept": self.clock()}, old)["id"]
            taken.add(key)
        devices = [d for d in st["devices"] if d.get("via") not in taken]
        for d in (bundle.get("devices") or [])[:500]:
            if not isinstance(d, dict) or d.get("via") not in taken or d.get("kind") not in KINDS:
                continue
            if (str(d["via"]).startswith("roku") and d["kind"] not in ("media_player", "remote")) or (d["via"] == "hue" and d["kind"] != "light"):
                continue                     # a TV isn't a lock: each hub brings only the kinds of thing it has
            if (str(d["via"]).startswith("upnp") and d["kind"] != "media_player") or (str(d["via"]).startswith("wled") and d["kind"] != "light") \
                    or (str(d["via"]).startswith("shelly") and d["kind"] not in ("switch", "light")):
                continue
            if not re.fullmatch(r"[a-z_]+\.[a-z0-9_]{1,80}", str(d.get("id") or "")) or d["id"] in {x["id"] for x in devices}:
                continue
            via, ref = d["via"], str(d.get("ref") or "")
            if via == "ha":
                ref = d["id"]                                       # Home Assistant's devices are called by their own id
            elif via == "hue" and not re.fullmatch(r"(lights|groups)/\d{1,4}/(state|action)", ref):
                continue
            elif via.startswith(("roku", "upnp", "wled")):
                ref = st["hubs"][via]["where"]                      # a TV is reached only where its hub is
            elif via.startswith("shelly") and not (re.fullmatch(r"(switch|light):\d", ref) and ref.split(":")[0] == d["kind"]):
                continue
            devices.append({"id": d["id"], "name": str(d.get("name") or d["id"])[:60], "kind": d["kind"], "via": via, "ref": ref,
                            "use": d.get("use") is not False, **({"roku": True} if via.startswith("roku") else {}),
                            **({"tv": True} if via.startswith("upnp") and st["hubs"][via].get("tv") else {}),
                            **({"garage": bool(d.get("garage"))} if via == "ha" else {})})
        st["devices"] = devices
        self._save(st)
        self._pass.clear()
        return {**self.view(), "taken": sorted(taken)}

    def forget_taken(self, taken):
        """After a move: forget here only what the lamp really took."""
        for hub in list(taken or []):
            if hub in self.state()["hubs"]:
                self.forget(hub)
        return self.view()

    def _merge(self, via, found):
        """The devices a hub has now, in place of the ones it had. A device the owner switched off stays off."""
        st = self.state()
        off = {d["id"] for d in st["devices"] if d.get("use") is False}
        others = [d for d in st["devices"] if d["via"] != via]
        taken = {d["id"] for d in others}
        for d in found:
            base, n = d["id"], 2
            while d["id"] in taken:
                d["id"] = f"{base}_{n}"; n += 1
            taken.add(d["id"])
            d["use"] = d["id"] not in off
        st["devices"] = others + found
        self._save(st)
        return found

    # -- finding what's on the Wi-Fi --------------------------------------------------------------------------------
    def find(self):
        """Everything on their Wi-Fi that Luma can use, each with the step it needs. Asked only when the owner presses
        Find: four questions by SSDP and one by name, all at once, then each TV or speaker that answered is asked what
        it is. A row: `hub` (what kind), `where`, `name`, `step` (none, button, signin, or ha: through Home Assistant),
        `how` (that step in words) and whether it's `connected` already."""
        asks = ["roku:ecp", "urn:schemas-upnp-org:device:basic:1", RENDERER, SONOS]
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            heard = [pool.submit(self._heard, ask) for ask in asks]
            named = pool.submit(self._named)
            heard = [h.result() for h in heard]
            named = named.result()
        out, tvs = [], {}
        for ip, head in heard[0].items():
            where = head.get("location") or f"http://{ip}:8060/"
            try:
                out.append({"hub": "roku", "where": _address(where, False), "name": "Roku"})
            except HouseError:
                continue
        for ip, head in heard[1].items():
            if "hue-bridgeid" in head or "ipbridge" in (head.get("server") or "").lower():
                out.append({"hub": "hue", "where": f"http://{ip}", "name": "Philips Hue"})
        for answers in heard[2:]:
            for ip, head in answers.items():
                if head.get("location"):
                    tvs.setdefault(ip, head["location"])
        for row in named:
            kind = NAMED.get(str(row.get("kind") or "").lower())
            ip, port, txt = row.get("ip") or "", int(row.get("port") or 0), row.get("txt") or {}
            if not kind or not local(ip) or _only_here(ip):
                continue
            name = str(txt.get("fn") or row.get("name") or "")[:60]
            if kind == "hue":
                out.append({"hub": "hue", "where": f"http://{ip}", "name": "Philips Hue"})
            elif kind == "ha":
                where = f"http://{ip}:{port or 8123}"
                for said in (txt.get("internal_url"), txt.get("base_url")):
                    try:
                        if said and local(urllib.parse.urlsplit(said).hostname or ""):
                            where = _address(said); break
                    except HouseError:
                        continue
                out.append({"hub": "ha", "where": where, "name": "Home Assistant"})
            elif kind in ("wled", "shelly"):
                out.append({"hub": kind, "where": f"http://{ip}" + (f":{port}" if port not in (0, 80) else ""),
                            "name": name or ("WLED light" if kind == "wled" else "Shelly")})
            else:
                out.append({"hub": kind, "where": "", "name": name or THROUGH[kind], "what": THROUGH[kind], "at": ip})
        if not any(f["hub"] == "ha" for f in out):
            for guess in ("http://homeassistant.local:8123", "http://homeassistant:8123"):
                try:
                    self.net("GET", guess + "/manifest.json", timeout=2)
                    out.append({"hub": "ha", "where": guess, "name": "Home Assistant"})
                    break
                except Exception:
                    continue
        rokus = {urllib.parse.urlsplit(f["where"]).hostname for f in out if f["hub"] == "roku"}
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            told = list(pool.map(self._upnp_quietly, [loc for ip, loc in sorted(tvs.items()) if ip not in rokus][:24]))
        for info in told:
            if info:
                out.append({"hub": "upnp", "where": info["desc"], "name": info["name"], "tv": info["tv"]})
        have = {(k.split(":")[0], h.get("where")) for k, h in self.state()["hubs"].items()}
        seen, unique = set(), []
        for f in out:
            mark = (f["hub"], f["where"] or f.get("at"), "" if f["where"] else f["name"])
            if mark in seen:
                continue
            seen.add(mark)
            f.pop("at", None)
            f["step"] = STEPS.get(f["hub"], "ha")
            f["shelf"] = ("tv" if f.pop("tv", False) else "speaker") if f["hub"] == "upnp" else SHELF.get(f["hub"], "other")
            f["how"] = HOW[f["step"]]
            base = f["where"]
            if f["hub"] == "upnp":
                u = urllib.parse.urlsplit(base)
                base = f"{u.scheme}://{u.netloc}"
            f["connected"] = (f["hub"], base) in have
            unique.append(f)
        order = {"none": 0, "button": 1, "signin": 2, "ha": 3}
        return sorted(unique, key=lambda f: order[f["step"]])

    def _heard(self, ask):
        try:
            return dict(self.look(ask) or {})
        except Exception:
            return {}

    def _named(self):
        try:
            return list(self.names(list(NAMED)) or [])
        except Exception:
            return []

    def connect(self, hub, where):
        """Connect one thing that Find found and that needs nothing: no account, no button."""
        if hub == "roku": return self.roku_add(where)
        if hub == "upnp": return self.upnp_add(where)
        if hub == "wled": return self.wled_add(where)
        if hub == "shelly": return self.shelly_add(where)
        raise HouseError("That one needs a step of its own.")

    def connect_all(self):
        """The one press: look, and connect everything that needs nothing. What needs a button or a sign-in comes back
        in `found` with its step; what couldn't be connected is in `failed`, each with why."""
        found, added, failed = self.find(), [], []
        for f in found:
            if f["step"] != "none" or f["connected"]:
                continue
            had = {d["id"] for d in self.state()["devices"]}
            try:
                self.connect(f["hub"], f["where"])
                f["connected"] = True
                added += [d["name"] for d in self.state()["devices"] if d["id"] not in had]     # by the names they'll say
            except HouseError as why:
                failed.append({"name": f["name"], "why": str(why)})
        return {"found": found, "added": added, "failed": failed}

    def _key(self, st, kind, name, base):
        """The name a hub is kept under: the one it already has when it's the same device, else a new one."""
        for key, hub in st["hubs"].items():
            if key.split(":")[0] == kind and hub.get("where") == base:
                return key
        key, n = f"{kind}:{_slug(name)}", 2
        while key in st["hubs"]:
            key = f"{kind}:{_slug(name)[:36]}_{n}"; n += 1
        return key

    # -- Home Assistant: sign in once --------------------------------------------------------------------------------
    def ha_start(self, where, home):
        """The page they sign in on: Home Assistant's own. `home` is Luma's address as their browser reaches it; Home
        Assistant sends them back there with a one-time code."""
        base = _address(where)
        client = _address(home, False) + "/"
        state = secrets.token_urlsafe(16)
        self._starting[state] = (base, client, self.clock())
        query = urllib.parse.urlencode({"response_type": "code", "client_id": client, "redirect_uri": client + "house/back", "state": state})
        return base + "/auth/authorize?" + query

    def ha_finish(self, state, code):
        """Home Assistant sent them back with a code: trade it for the pass Luma keeps, then learn the devices."""
        started = self._starting.pop(str(state or ""), None)
        if not started or self.clock() - started[2] > 15 * 60:
            raise HouseError("That sign-in ran out of time. Start it again from the app.")
        base, client, _ = started
        got = self.net("POST", base + "/auth/token", {"grant_type": "authorization_code", "code": str(code or ""), "client_id": client}, form=True)
        if not got.get("refresh_token") or not got.get("access_token"):
            raise HouseError("Home Assistant didn't give me a pass. Try signing in again.")
        return self._ha_keep(base, {"refresh": got["refresh_token"], "client": client}, got["access_token"], got.get("expires_in"))

    def ha_token(self, where, token):
        """For anyone who'd rather paste a long-lived token from their Home Assistant profile page."""
        base = _address(where)
        token = str(token or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9._\-]{20,600}", token):
            raise HouseError("That token doesn't look right. Copy it again from your Home Assistant profile.")
        return self._ha_keep(base, {"long": token}, token, 10 ** 9)

    def _ha_keep(self, base, secret, access, expires):
        st = self.state()
        st["hubs"]["ha"] = {**(st["hubs"].get("ha") or {}), "name": "Home Assistant", "where": base, "at": self.clock(), "ok": True}
        self._save(st)
        st = self.state()
        st["hubs"]["ha"]["secret"] = self._keep_secret("ha", secret)
        self._save(st)
        self._pass["ha"] = (access, self.clock() + float(expires or 1800) - 60)
        self.ha_refresh_devices()
        return self.view()

    def _ha_pass(self):
        held = self._pass.get("ha")
        if held and held[1] > self.clock():
            return held[0]
        hub = self.state()["hubs"].get("ha")
        secret = self._secret("ha") or {}
        if not hub or not secret:
            raise HouseError("Home Assistant isn't connected. Connect it in the app.")
        if secret.get("long"):
            self._pass["ha"] = (secret["long"], self.clock() + 10 ** 9)
            return secret["long"]
        try:   # a fresh short pass from the kept refresh pass: this is what makes "once" mean forever
            got = self.net("POST", hub["where"] + "/auth/token", {"grant_type": "refresh_token", "refresh_token": secret["refresh"],
                                                                   "client_id": secret["client"]}, form=True)
        except HouseError:
            self._mark("ha", False)
            raise HouseError("Home Assistant didn't answer just now.")
        if not got.get("access_token"):
            self._mark("ha", False)
            raise HouseError("Home Assistant stopped accepting me. Connect it again in the app.")
        self._mark("ha", True)
        self._pass["ha"] = (got["access_token"], self.clock() + float(got.get("expires_in") or 1800) - 60)
        return got["access_token"]

    def _mark(self, hub, ok):
        st = self.state()
        if hub in st["hubs"] and st["hubs"][hub].get("ok", True) != ok:
            st["hubs"][hub]["ok"] = ok
            self._save(st)

    def ha_refresh_devices(self):
        hub = self.state()["hubs"]["ha"]
        states = self.net("GET", hub["where"] + "/api/states", headers={"Authorization": "Bearer " + self._ha_pass()})
        found = []
        for s in states if isinstance(states, list) else []:
            entity = str(s.get("entity_id") or "")
            domain = entity.split(".")[0]
            if domain not in KINDS or not re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", entity):
                continue
            attrs = s.get("attributes") or {}
            name = str(attrs.get("friendly_name") or entity.split(".", 1)[1].replace("_", " "))[:60]
            found.append({"id": entity, "name": name, "kind": domain, "via": "ha", "ref": entity,
                          "garage": domain == "cover" and (attrs.get("device_class") == "garage" or "garage" in entity or "garage" in name.lower())})
        return self._merge("ha", found)

    # -- Roku: nothing to sign in to --------------------------------------------------------------------------------
    def roku_add(self, where):
        base = _address(where, False)
        if not local(urllib.parse.urlsplit(base).hostname):
            raise HouseError("That Roku isn't on your home network.")
        info = self.net("GET", base + "/query/device-info", raw=True)
        try:
            root = ET.fromstring(info)
            name = (root.findtext("user-device-name") or root.findtext("friendly-device-name") or root.findtext("model-name") or "TV").strip()
            is_tv = (root.findtext("is-tv") or "").strip() == "true"
        except ET.ParseError:
            raise HouseError("That doesn't look like a Roku.")
        st = self.state()
        hubs = st["hubs"]
        key = "roku" if "roku" not in hubs or hubs["roku"].get("where") == base else "roku:" + _slug(name)
        hubs[key] = {"name": name, "where": base, "at": self.clock(), "ok": True, "tv": is_tv}
        self._save(st)
        pretty = name if re.search(r"\btv\b", name, re.I) else f"{name} TV" if is_tv else name
        self._merge(key, [{"id": "media_player." + _slug(pretty), "name": pretty, "kind": "media_player", "via": key, "ref": base, "roku": True}])
        return self.view()

    # -- Hue: press the button once ---------------------------------------------------------------------------------
    def hue_pair(self, where):
        """Ask the bridge for a key. Until its button is pressed it says so; the app asks again every few seconds."""
        base = _address(where, False)
        if not local(urllib.parse.urlsplit(base).hostname):
            raise HouseError("That Hue bridge isn't on your home network.")
        got = self.net("POST", base + "/api", {"devicetype": "luma#home"})
        first = got[0] if isinstance(got, list) and got else {}
        if (first.get("error") or {}).get("type") == 101:
            return {"waiting": True, "text": "Press the round button on your Hue bridge. I'll pick it up."}
        user = (first.get("success") or {}).get("username")
        if not user:
            raise HouseError("The Hue bridge didn't give me a key.")
        st = self.state()
        st["hubs"]["hue"] = {"name": "Philips Hue", "where": base, "at": self.clock(), "ok": True}
        self._save(st)
        st = self.state()
        st["hubs"]["hue"]["secret"] = self._keep_secret("hue", {"user": user})
        self._save(st)
        self.hue_refresh_devices()
        return {**self.view(), "waiting": False}

    def hue_refresh_devices(self):
        hub = self.state()["hubs"]["hue"]
        user = (self._secret("hue") or {}).get("user")
        lights = self.net("GET", f"{hub['where']}/api/{user}/lights")
        groups = self.net("GET", f"{hub['where']}/api/{user}/groups")
        found = []
        for n, light in (lights or {}).items() if isinstance(lights, dict) else []:
            name = str((light or {}).get("name") or f"Hue light {n}")[:60]
            found.append({"id": "light." + _slug(name), "name": name, "kind": "light", "via": "hue", "ref": f"lights/{n}/state"})
        for n, group in (groups or {}).items() if isinstance(groups, dict) else []:
            if (group or {}).get("type") in {"Room", "Zone"}:
                name = str(group.get("name") or f"Room {n}")[:60]
                found.append({"id": "light." + _slug(name + " lights"), "name": name + " lights", "kind": "light", "via": "hue", "ref": f"groups/{n}/action"})
        return self._merge("hue", found)

    # -- a TV or a speaker that speaks UPnP (Sonos, most smart TVs): nothing to sign in to --------------------------------
    def _upnp_read(self, location):
        """What a TV or a speaker says it is, from the page its answer pointed at. None when it has no volume to turn."""
        u = urllib.parse.urlsplit(str(location or "").strip())
        if u.scheme != "http" or not u.hostname or u.username or u.password or not local(u.hostname) or _only_here(u.hostname):
            raise HouseError("That one isn't on your home network.")
        base = f"http://{u.netloc}"
        root = _xml(self.net("GET", f"{base}{u.path or '/'}" + (f"?{u.query}" if u.query else ""), raw=True, timeout=3))

        def path(said):
            joined = urllib.parse.urlsplit(urllib.parse.urljoin(base + (u.path or "/"), str(said or "").strip()))
            return joined.path if joined.netloc == u.netloc and PATH.fullmatch(joined.path or "") else ""

        ways = {}
        for service in root.iter("service"):
            kind = service.findtext("serviceType") or ""
            for want, short in (("RenderingControl", "rc"), ("AVTransport", "av")):
                if f":service:{want}:" in kind and short not in ways and path(service.findtext("controlURL")):
                    ways[short] = path(service.findtext("controlURL"))
        top = root.find("device")
        if top is None or "rc" not in ways:
            return None
        said = " ".join(str(top.findtext(k) or "") for k in ("friendlyName", "modelName", "modelDescription", "deviceType"))
        maker = str(top.findtext("manufacturer") or "")
        sonos = "sonos" in maker.lower() or "ZonePlayer" in said
        tv = bool(re.search(r"\btv\b|television|bravia|webos|tizen", said, re.I)) and not sonos
        room = next((str(el.text or "").strip() for el in root.iter("roomName") if (el.text or "").strip()), "")
        name = re.sub(r"^\[[^\]]{1,12}\]\s*", "", str(top.findtext("friendlyName") or "").strip()) or maker or "Speaker"
        if sonos:
            name = (room or "Sonos") + " speaker"
        elif tv and not re.search(r"\b(?:tv|television)\b", name, re.I):
            name += " TV"
        return {"name": re.sub(r"\s+", " ", name)[:60], "where": base, "desc": base + (u.path or "/"), "tv": tv, "sonos": sonos,
                "rc": ways["rc"], "av": ways.get("av", "")}

    def _upnp_quietly(self, location):
        try:
            return self._upnp_read(location)
        except Exception:
            return None

    def upnp_add(self, where):
        info = self._upnp_read(where)
        if not info:
            raise HouseError("That one doesn't let anything on the Wi-Fi turn it up or down.")
        st = self.state()
        key = self._key(st, "upnp", info["name"], info["where"])
        st["hubs"][key] = {"name": info["name"], "where": info["where"], "at": self.clock(), "ok": True, "tv": info["tv"],
                           "sonos": info["sonos"], "rc": info["rc"], "av": info["av"]}
        self._save(st)
        self._merge(key, [{"id": "media_player." + _slug(info["name"]), "name": info["name"], "kind": "media_player", "via": key,
                           "ref": info["where"], **({"tv": True} if info["tv"] else {})}])
        return self.view()

    def _soap(self, hub, service, action, args):
        path = hub.get("rc" if service == "RenderingControl" else "av")
        if not path or not PATH.fullmatch(path):
            raise HouseError("It can't do that one.")
        kind = f"urn:schemas-upnp-org:service:{service}:1"
        inner = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in args.items())
        body = ('<?xml version="1.0" encoding="utf-8"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
                's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
                f'<u:{action} xmlns:u="{kind}">{inner}</u:{action}></s:Body></s:Envelope>')
        return self.net("POST", hub["where"] + path, body, headers={"Content-Type": 'text/xml; charset="utf-8"', "SOAPACTION": f'"{kind}#{action}"'}, raw=True)

    def _upnp(self, hub, service, extra):
        """A TV or a speaker asked the way its own app asks it. Volume, mute, play and pause; on a speaker, a stream to
        play. Not power, and not a TV's apps: UPnP has no word for either."""
        act = service.split("/", 1)[-1]
        if act in ("volume_up", "volume_down", "volume_set"):
            if act == "volume_set":
                level = round(float(extra.get("volume_level", 0.3)) * 100)
            else:
                got = self._soap(hub, "RenderingControl", "GetVolume", {"InstanceID": 0, "Channel": "Master"})
                now = re.search(r"<CurrentVolume>\s*(\d{1,3})\s*</CurrentVolume>", got or "")
                level = (int(now.group(1)) if now else 20) + (5 if act == "volume_up" else -5)
            self._soap(hub, "RenderingControl", "SetVolume", {"InstanceID": 0, "Channel": "Master", "DesiredVolume": max(0, min(100, level))})
        elif act == "volume_mute":
            mute = extra.get("is_volume_muted")
            if mute is None:
                got = self._soap(hub, "RenderingControl", "GetMute", {"InstanceID": 0, "Channel": "Master"})
                mute = not re.search(r"<CurrentMute>\s*(?:1|true)\s*</CurrentMute>", got or "", re.I)
            self._soap(hub, "RenderingControl", "SetMute", {"InstanceID": 0, "Channel": "Master", "DesiredMute": 1 if mute else 0})
        elif act == "media_play":
            self._soap(hub, "AVTransport", "Play", {"InstanceID": 0, "Speed": 1})
        elif act in ("media_pause", "media_stop") or (act == "turn_off" and not hub.get("tv")):
            self._soap(hub, "AVTransport", "Stop" if act == "media_stop" else "Pause", {"InstanceID": 0})
        elif act == "media_play_pause":
            got = self._soap(hub, "AVTransport", "GetTransportInfo", {"InstanceID": 0})
            playing = "PLAYING" in (got or "")
            self._soap(hub, "AVTransport", "Pause" if playing else "Play", {"InstanceID": 0, **({} if playing else {"Speed": 1})})
        elif act in ("media_next_track", "media_previous_track"):
            self._soap(hub, "AVTransport", "Next" if act == "media_next_track" else "Previous", {"InstanceID": 0})
        elif act == "play_media":
            uri = str(extra.get("media_content_id") or "")
            if not re.fullmatch(r"https?://[^\s<>\"']{4,1000}", uri):
                raise HouseError("I don't have anything to play there.")
            if hub.get("sonos"):
                uri = "x-rincon-mp3radio" + uri[uri.index(":"):]     # how a Sonos is handed a radio stream
            self._soap(hub, "AVTransport", "SetAVTransportURI", {"InstanceID": 0, "CurrentURI": uri, "CurrentURIMetaData": ""})
            self._soap(hub, "AVTransport", "Play", {"InstanceID": 0, "Speed": 1})
        else:
            raise HouseError("I can turn that one up, down, mute it, play and pause. Switching it on or off, or opening an app on it, goes through Home Assistant.")

    # -- a WLED light: nothing to sign in to ------------------------------------------------------------------------------
    def wled_add(self, where):
        base = _at_home(where)
        info = self.net("GET", base + "/json/info", timeout=4)
        if not isinstance(info, dict) or not (isinstance(info.get("leds"), dict) or str(info.get("brand") or "").upper() == "WLED"):
            raise HouseError("That doesn't look like a WLED light.")
        name = str(info.get("name") or "WLED light").strip()[:60]
        if not re.search(r"\b(?:light|lights|lamp|strip|led|leds)\b", name, re.I):
            name += " light"
        st = self.state()
        key = self._key(st, "wled", name, base)
        st["hubs"][key] = {"name": name, "where": base, "at": self.clock(), "ok": True}
        self._save(st)
        self._merge(key, [{"id": "light." + _slug(name), "name": name, "kind": "light", "via": key, "ref": base}])
        return self.view()

    # -- a Shelly plug, switch or dimmer: nothing to sign in to --------------------------------------------------------------
    def shelly_add(self, where):
        base = _at_home(where)
        about = self.net("GET", base + "/shelly", timeout=4)
        if not isinstance(about, dict) or not (about.get("mac") or about.get("type") or about.get("app")):
            raise HouseError("That doesn't look like a Shelly.")
        if about.get("auth") or about.get("auth_en"):
            raise HouseError("That Shelly has a password on it. Add it to Home Assistant and I'll use it through there.")
        gen = 2 if int(about.get("gen") or 1) >= 2 else 1
        status = self.net("GET", base + ("/rpc/Shelly.GetStatus" if gen == 2 else "/status"), timeout=4)
        status = status if isinstance(status, dict) else {}
        if gen == 2:
            parts = sorted(k for k in status if re.fullmatch(r"(?:switch|light):\d", k))
        else:
            parts = [f"switch:{n}" for n in range(min(8, len(status.get("relays") or [])))] + [f"light:{n}" for n in range(min(8, len(status.get("lights") or [])))]
        if not parts:
            raise HouseError("That Shelly has nothing I can switch.")
        name = str(about.get("name") or ("Shelly " + str(about.get("app") or about.get("type") or "")).strip()).strip()[:50]
        st = self.state()
        key = self._key(st, "shelly", name, base)
        st["hubs"][key] = {"name": name, "where": base, "at": self.clock(), "ok": True, "gen": gen}
        self._save(st)
        found = []
        for n, part in enumerate(parts):
            kind = part.split(":")[0]
            said = name if len(parts) == 1 else f"{name} {n + 1}"
            found.append({"id": f"{kind}." + _slug(said), "name": said, "kind": kind, "via": key, "ref": part})
        self._merge(key, found)
        return self.view()

    def _shelly(self, hub, d, service, extra):
        kind, n = d["ref"].split(":")
        on = not service.endswith("turn_off")
        dim = max(1, min(100, int(extra["brightness_pct"]))) if kind == "light" and on and "brightness_pct" in extra else None
        if hub.get("gen") == 2:
            ask = f"/rpc/{kind.capitalize()}.Set?id={n}&on={'true' if on else 'false'}" + (f"&brightness={dim}" if dim else "")
        else:
            ask = f"/{'relay' if kind == 'switch' else 'light'}/{n}?turn={'on' if on else 'off'}" + (f"&brightness={dim}" if dim else "")
        self.net("GET", hub["where"] + ask)

    # -- doing it -----------------------------------------------------------------------------------------------------
    def owns(self, entity):
        """Whether a device came from a hub connected here (and not from the older settings in the environment)."""
        return bool(self.device(entity))

    def call(self, service, ids, extra=None):
        """Do one thing on one or more devices, each through the hub it came from. Raises HouseError when it can't."""
        extra = dict(extra or {})
        by = {}
        for entity in ids:
            d = self.device(entity)
            if not d or d.get("use") is False:
                raise HouseError("I'm not set up to use that one.")
            by.setdefault(d["via"], []).append(d)
        for via, devices in by.items():
            if via == "ha":
                hub = self.state()["hubs"]["ha"]
                refs = [d["ref"] for d in devices]
                self.net("POST", hub["where"] + "/api/services/" + service, {"entity_id": refs if len(refs) > 1 else refs[0], **extra},
                         headers={"Authorization": "Bearer " + self._ha_pass()})
            elif via == "hue":
                hub = self.state()["hubs"]["hue"]
                user = (self._secret("hue") or {}).get("user")
                body = {"on": not service.endswith("turn_off")}
                if "brightness_pct" in extra:
                    body["bri"] = max(1, min(254, round(int(extra["brightness_pct"]) * 254 / 100)))
                for d in devices:
                    self.net("PUT", f"{hub['where']}/api/{user}/{d['ref']}", body)
            elif via.startswith("roku"):
                for d in devices:
                    self._roku(d["ref"], service, extra)
            elif via.split(":")[0] in OWN:
                hub = self.state()["hubs"].get(via)
                if not hub:
                    raise HouseError("I'm not set up to use that one.")
                for d in devices:
                    if via.startswith("upnp"):
                        self._upnp(hub, service, extra)
                    elif via.startswith("wled"):
                        body = {"on": not service.endswith("turn_off")}
                        if body["on"] and "brightness_pct" in extra:
                            body["bri"] = max(1, min(255, round(int(extra["brightness_pct"]) * 255 / 100)))
                        self.net("POST", hub["where"] + "/json/state", body)
                    else:
                        self._shelly(hub, d, service, extra)
        return True

    def _roku(self, base, service, extra):
        keys = {"media_player/turn_on": ["PowerOn"], "media_player/turn_off": ["PowerOff"], "media_player/volume_up": ["VolumeUp"] * 3,
                "media_player/volume_down": ["VolumeDown"] * 3, "media_player/volume_mute": ["VolumeMute"],
                "media_player/media_play_pause": ["Play"], "media_player/media_play": ["Play"], "media_player/media_pause": ["Play"],
                "media_player/media_next_track": ["Fwd"], "media_player/media_previous_track": ["Rev"], "media_player/home": ["Home"]}
        if service == "media_player/select_source":
            app = ROKU_APPS.get(str(extra.get("source", "")).lower())
            if not app:
                raise HouseError("I don't know that app on the TV.")
            self.net("POST", f"{base}/launch/{app}", raw=True)
            return
        for key in keys.get(service, []):
            self.net("POST", f"{base}/keypress/{key}", raw=True)
        if service not in keys:
            raise HouseError("The TV can't do that one.")

    def status(self, entity):
        d = self.device(entity)
        if not d:
            raise HouseError("I'm not set up to use that one.")
        if d["via"] == "ha":
            hub = self.state()["hubs"]["ha"]
            return self.net("GET", hub["where"] + "/api/states/" + d["ref"], headers={"Authorization": "Bearer " + self._ha_pass()})
        if d["via"] == "hue":
            hub = self.state()["hubs"]["hue"]
            user = (self._secret("hue") or {}).get("user")
            light = self.net("GET", f"{hub['where']}/api/{user}/{d['ref'].rsplit('/', 1)[0]}")
            on = ((light or {}).get("state") or (light or {}).get("action") or {}).get("on")
            return {"state": "on" if on else "off", "attributes": {}}
        if d["via"].startswith("roku"):
            info = self.net("GET", d["ref"] + "/query/device-info", raw=True)
            power = re.search(r"<power-mode>([^<]+)</power-mode>", info or "")
            return {"state": "on" if power and power.group(1) == "PowerOn" else "off", "attributes": {}}
        hub = self.state()["hubs"].get(d["via"]) or {}
        if d["via"].startswith("wled"):
            got = self.net("GET", hub["where"] + "/json/state")
            return {"state": "on" if (got or {}).get("on") else "off", "attributes": {}}
        if d["via"].startswith("shelly"):
            kind, n = d["ref"].split(":")
            if hub.get("gen") == 2:
                got = self.net("GET", f"{hub['where']}/rpc/{kind.capitalize()}.GetStatus?id={n}")
                return {"state": "on" if (got or {}).get("output") else "off", "attributes": {}}
            got = self.net("GET", f"{hub['where']}/{'relay' if kind == 'switch' else 'light'}/{n}")
            return {"state": "on" if (got or {}).get("ison") else "off", "attributes": {}}
        if d["via"].startswith("upnp"):
            got = self._soap(hub, "AVTransport", "GetTransportInfo", {"InstanceID": 0}) if hub.get("av") else ""
            return {"state": "playing" if "PLAYING" in (got or "") else "idle", "attributes": {}}
        return {"state": "unknown", "attributes": {}}


# -- the owner's yes for opening ---------------------------------------------------------------------------------------
def opens(service, ids, house=None):
    """Opening the garage or unlocking a door: never done from a sentence alone."""
    if service in {"lock/unlock", "lock/open"}:
        return True
    if service == "cover/open_cover":
        for entity in ids:
            d = house.device(entity) if house else None
            if (d and d.get("garage")) or re.search(r"garage|gate|door", entity):
                return True
    return False
