"""The memory vault: a home's timeline, kept a second time in Luma's database, sealed so the database can't read it.

The owner asked for memory with no end and for devices to send it to the database (Dec 4). A device's own storage is
the limit of what it keeps (docs/STORAGE.md), and a lamp that's lost or broken takes its memory with it. The vault is
the answer to both, on the terms the storage plan already set for the cloud's one job:

- **Off until the person in the home says yes**, on a screen with its own words (WORDS). Paying isn't the yes.
- **Sealed before it leaves.** Each record of the timeline (a day's moments, a month's index) is compressed, padded and
  sealed with a key made from the home's own key, which never leaves the home. Its name in the database is a keyed
  fingerprint of its name at home, so the database can't tell which day a record is, or that two homes hold the same
  day. What the database can see: how many records a home has, roughly how big each is, and when each was written.
- **Only this home can reach its box.** The box's name is the fingerprint of a signing key made from the home's key, and
  every request is signed with it. A Luma restored from the owner's backup makes the same keys and finds the same box.
- **Forget means forget.** Each round, anything in the box that the home no longer holds is deleted from the box.
  Taking the yes back empties the box.

What a carrier has to do is four calls (names, put, get, delete); Luma's relay does them in api/_lib/luma-vault.js,
and Vault below is the stand-in the tests use. Nothing here runs unless the yes is on record, the timeline is being
kept, and this Luma is signed in to the relay."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import zlib

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

from luma.memory import timeline

KEY = "memory_vault"          # the setting that holds the yes
EMPTY = KEY + ":empty"        # the yes was taken back and the box hasn't been emptied yet
KINDS = (timeline.SEGMENT, timeline.INDEX)
PAD = 2048                    # a sealed record's size is a multiple of this, so its size says less about the day
# What the yes screen says. Change a word and raise the number, so everyone is asked again (rule 6).
WORDS = {"version": 1, "title": "Keep my days in Luma's vault too?",
         "lines": ["What leaves: the days Luma keeps for you (what was said, and when), and nothing else.",
                   "How: each day is locked on this device with a key that never leaves it. Luma's database holds the locked days and can't open them. Nobody at Luma can read them.",
                   "What the database can see: how many days you have, about how big each is, and when it was saved.",
                   "Why: so your memory isn't lost with this device, and so it can keep growing past what the device holds.",
                   "Taking it back: switch this off and every locked day is deleted from the database. Forget something here and it's deleted there too."]}


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _letters(raw):
    return "".join(chr(97 + (b >> 4)) + chr(97 + (b & 15)) for b in raw)


def _keys(store):
    seal = store.derive(b"luma memory vault v1")
    signer = Ed25519PrivateKey.from_private_bytes(store.derive(b"luma memory vault sign v1"))
    public = signer.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return seal, signer, public


def box(store):
    """This home's box in the database: the fingerprint of its vault signing key."""
    return _letters(hashlib.sha256(b"luma vault" + _keys(store)[2]).digest()[:10])


def proof(store, now):
    """What this home shows a carrier: its box, its public key, the time, and its signature over all three."""
    _, signer, public = _keys(store)
    name, at = box(store), int(now * 1000)
    return {"box": name, "key": _b64(public), "at": at, "sig": _b64(signer.sign(f"luma vault|{name}|{at}".encode()))}


def name_of(store, ident):
    """A record's name in the database: says nothing about which record it is at home."""
    return hmac.new(_keys(store)[0], ident.encode(), hashlib.sha256).hexdigest()[:32]


def seal(store, kind, value):
    """A record of the timeline, locked for the database: (its name there, the locked bytes as text)."""
    key = _keys(store)[0]
    name = name_of(store, value["id"])
    plain = zlib.compress(json.dumps({"kind": kind, "value": value}, ensure_ascii=False, separators=(",", ":")).encode(), 6)
    plain = len(plain).to_bytes(4, "big") + plain
    plain += b"\0" * (-(len(plain) + 28) % PAD)                      # 12 of nonce and 16 of tag make up the rest
    nonce = os.urandom(12)
    return name, _b64(nonce + ChaCha20Poly1305(key).encrypt(nonce, plain, name.encode()))


def open_sealed(store, name, blob):
    """(kind, value) of a locked record. Raises when it isn't this home's, or was changed, or was given another name."""
    raw = _unb64(blob)
    plain = ChaCha20Poly1305(_keys(store)[0]).decrypt(raw[:12], raw[12:], name.encode())
    size = int.from_bytes(plain[:4], "big")
    record = json.loads(zlib.decompress(plain[4:4 + size]))
    if record.get("kind") not in KINDS or name_of(store, record["value"]["id"]) != name:
        raise ValueError("That record isn't what its name says.")
    return record["kind"], record["value"]


def on(agent):
    yes = agent.store.setting(KEY) or {}
    return yes.get("version") == WORDS["version"] and agent.mode != "kids"


def say_yes(agent, version=None):
    """The person's yes to the words on the screen, as they stand today. A screen that showed older words can't say
    yes to these: it hands back the version it showed, and a yes to another version is no yes."""
    if agent.mode == "kids":
        raise ValueError("Change this in adult mode.")
    if version is not None and version != WORDS["version"]:
        raise ValueError("Those words have changed. Read them again first.")
    agent.store.set_setting(KEY, {"version": WORDS["version"], "at": agent.clock()})
    agent.store.set_setting(EMPTY, None)   # a round with the yes on makes the box match the home anyway
    return view(agent)


def take_back(agent, carrier=None):
    """The yes taken back: nothing is sent again from this moment, and the box is emptied. When the database can't be
    reached right now (no carrier, or it fails), the emptying is owed and `finish` does it on the next round that can.
    What's at home stays."""
    was_on = bool(agent.store.setting(KEY))
    agent.store.set_setting(KEY, None)
    agent.store.set_setting(KEY + ":pushed", None)
    if was_on or agent.store.setting(EMPTY):
        agent.store.set_setting(EMPTY, {"at": agent.clock()})
    emptied = finish(agent, carrier) if carrier is not None else 0
    return {"emptied": emptied, "owed": bool(agent.store.setting(EMPTY))}


def finish(agent, carrier):
    """An emptying that's owed, done: every record in this home's box is deleted. Nothing is asked of the carrier when
    nothing is owed. Still owed if the carrier fails; the next round tries again."""
    if not agent.store.setting(EMPTY) or on(agent):
        return 0
    try:
        names = carrier.names(proof(agent.store, agent.clock()))
        if names:
            carrier.delete(proof(agent.store, agent.clock()), sorted(names))
        if carrier.names(proof(agent.store, agent.clock())):
            return 0
    except Exception:
        return 0
    agent.store.set_setting(EMPTY, None)
    return len(names)


def owed(agent):
    return bool(agent.store.setting(EMPTY))


def view(agent):
    """For the apps: the words, whether the yes is on record, and counts. Never a key, a name or a day."""
    from luma.agent import runtime
    return {"on": on(agent), "words": WORDS, "pushed_at": agent.store.setting(KEY + ":pushed"),
            "records": len(agent.store.names(KINDS)), "keeping": timeline.stats(agent.store)["moments"],
            "keeping_all": agent.store.setting("diary_days", 0) == runtime.FOREVER, "emptying": owed(agent),
            "trouble": bool(getattr(agent, "_vault_trouble", False)) and (on(agent) or owed(agent))}


def push(agent, carrier, most=200):
    """One round with a carrier: what the home no longer holds is deleted from the box, and what's new or changed since
    the last round is locked and put there. Nothing is asked of the carrier unless the yes is on record."""
    if not on(agent):
        return {"sent": 0, "deleted": 0, "left": 0}
    store, now = agent.store, agent.clock()
    here = {name_of(store, ident): (ident, updated) for ident, updated in store.names(KINDS)}
    there = set(carrier.names(proof(store, now)))
    gone = sorted(there - set(here))
    if gone:
        carrier.delete(proof(store, now), gone)                     # forgotten at home: forgotten there
    since = store.setting(KEY + ":pushed") or 0
    due = sorted((updated, name, ident) for name, (ident, updated) in here.items() if name not in there or updated > since)
    sent, newest = 0, since
    for updated, name, ident in due[:most]:
        kind = timeline.INDEX if ident.count(":") == 1 else timeline.SEGMENT
        value = store.get(kind, ident)
        if value is None:
            continue
        carrier.put(proof(store, now), *seal(store, kind, value))
        sent, newest = sent + 1, max(newest, updated)
    if newest > since:
        # the mark is the store's own time of writing, never the clock on the wall: what was sent, up to the newest of
        # it, isn't sent again until it's written again. With more to go, the next round carries on, oldest first.
        store.set_setting(KEY + ":pushed", newest)
    return {"sent": sent, "deleted": len(gone), "left": max(0, len(due) - most)}


def pull(agent, carrier):
    """A home getting its days back (a new device restored from the owner's backup, so it has the home's key): every
    record in the box is opened and kept, when this Luma's timeline is empty. A record that won't open is left alone."""
    store = agent.store
    if store.names(KINDS):
        raise ValueError("This Luma already holds days. Its own are never written over.")
    back = bad = 0
    for name in sorted(carrier.names(proof(store, agent.clock()))):
        try:
            kind, value = open_sealed(store, name, carrier.get(proof(store, agent.clock()), name))
        except Exception:
            bad += 1
            continue
        store.put(kind, value, id=value["id"])
        back += 1
    timeline._held.pop(store, None)                                 # read the index again from what came back
    return {"back": back, "wouldnt_open": bad}


class Vault:
    """The least a carrier has to be, for tests and the demo: boxes of locked records. It checks the signature the way
    the relay does and never sees a word."""

    def __init__(self, clock=None):
        self.boxes, self.clock = {}, clock

    def _mine(self, shown):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        public = _unb64(shown["key"])
        if _letters(hashlib.sha256(b"luma vault" + public).digest()[:10]) != shown["box"]:
            raise PermissionError("That box belongs to another home.")
        Ed25519PublicKey.from_public_bytes(public).verify(_unb64(shown["sig"]), f"luma vault|{shown['box']}|{shown['at']}".encode())
        return self.boxes.setdefault(shown["box"], {})

    def names(self, shown):
        return sorted(self._mine(shown))

    def put(self, shown, name, blob):
        self._mine(shown)[name] = blob

    def get(self, shown, name):
        return self._mine(shown)[name]

    def delete(self, shown, names):
        mine = self._mine(shown)
        for name in names:
            mine.pop(name, None)
