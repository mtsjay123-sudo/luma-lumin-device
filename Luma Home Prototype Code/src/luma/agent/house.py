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

What leaves the home: nothing. Every call goes to a device on their own network (a private address or a `.local`
name), or to their own Home Assistant over https. Looking for devices happens only when the owner presses Find in the
app (a question on their own Wi-Fi). Nothing here runs as Luma comes: the Home switch (`home_assistant`) is off until
they turn it on, and `scripts/egress_check.py` stays at 0 hosts.

Opening the garage and unlocking a door are the owner's yes (rule 5): asked out loud, Luma asks for Confirm on their
paired phone and does it on the tap; tapped in the app, the tap is the yes. Closing and locking are done when said.
Never in kids mode. A pass or a pairing key is sealed in the store and never handed back to an app, a brain or a log.
"""
from __future__ import annotations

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
    if body is not None:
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


# -- the house -------------------------------------------------------------------------------------------------------
class House:
    """`store` keeps what's connected (a setting) and each pass (sealed). `net` reaches a device; `look` asks the Wi-Fi.
    `home` is Luma's own address as their browser sees it, for Home Assistant's sign-in page to come back to."""

    def __init__(self, store, net=net, look=ssdp, clock=time.time):
        self.store = store
        self.net = net
        self.look = look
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
        hubs = [{"hub": k, "name": v.get("name") or k, "at": v.get("at"), "where": v.get("where") or "", "ok": v.get("ok", True)}
                for k, v in sorted(st["hubs"].items())]
        devices = [{"id": d["id"], "name": d["name"], "kind": d["kind"], "say": SAY.get(d["kind"], d["kind"]), "via": d["via"],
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
            if not isinstance(hub, dict) or not re.fullmatch(r"(ha|hue|roku(:[a-z0-9_]{1,40})?)", str(key)):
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
            if not re.fullmatch(r"[a-z_]+\.[a-z0-9_]{1,80}", str(d.get("id") or "")) or d["id"] in {x["id"] for x in devices}:
                continue
            via, ref = d["via"], str(d.get("ref") or "")
            if via == "ha":
                ref = d["id"]                                       # Home Assistant's devices are called by their own id
            elif via == "hue" and not re.fullmatch(r"(lights|groups)/\d{1,4}/(state|action)", ref):
                continue
            elif via.startswith("roku"):
                ref = st["hubs"][via]["where"]                      # a TV is reached only where its hub is
            devices.append({"id": d["id"], "name": str(d.get("name") or d["id"])[:60], "kind": d["kind"], "via": via, "ref": ref,
                            "use": d.get("use") is not False, **({"roku": True} if via.startswith("roku") else {}),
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
        """What's on their Wi-Fi that Luma can connect to. Asked only when the owner presses Find."""
        out = []
        for ip, head in self.look("roku:ecp").items():
            where = head.get("location") or f"http://{ip}:8060/"
            out.append({"hub": "roku", "where": _address(where, False), "name": "Roku"})
        for ip, head in self.look("urn:schemas-upnp-org:device:basic:1").items():
            if "hue-bridgeid" in head or "ipbridge" in (head.get("server") or "").lower():
                out.append({"hub": "hue", "where": f"http://{ip}", "name": "Philips Hue"})
        for guess in ("http://homeassistant.local:8123", "http://homeassistant:8123"):
            try:
                self.net("GET", guess + "/manifest.json", timeout=2)
                out.append({"hub": "ha", "where": guess, "name": "Home Assistant"})
                break
            except Exception:
                continue
        seen, unique = set(), []
        for f in out:
            if (f["hub"], f["where"]) not in seen:
                seen.add((f["hub"], f["where"])); unique.append(f)
        return unique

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
