"""Home to home: two Lumas, in two homes, linked by their two owners (game plan, section 11: "helping them reach their
people"). Luma never brings anyone up; this is for when they ask ("tell mom's Luma I'm free to talk").

What it is, in order:

1. Each home has its own two keys, made at home and sealed in its store: one to sign with, one to be written to.
2. A link is made by both owners. One makes an invite and gets twelve digits; they say the digits to the other
   person themselves (on a call, in the room). The other types them in beside the invite. The digits never travel with
   the invite, so whoever carries the invite can't swap a home for their own. Five wrong tries or fifteen minutes and
   the invite is dead.
3. Only two kinds of thing can cross, and each is off until the owner of the home it LEAVES switches it on for that
   link: a note they asked Luma to pass, and "I'm free to talk" for a while. Nothing else has a name here: no memory, no
   transcript, no mood, nothing about the microphone.
4. Everything that crosses is sealed to the other home and signed by this one. Whatever carries it (a relay, a cable)
   sees who it's for and a size rounded up to one of three, never who it's from or a word of it.
5. What arrives is information, never an instruction and never a yes (rule 5). It waits to be shown as "from Mom's
   home"; no brain is handed it as something to do.
6. Either owner ends it with a word. "Forget everything" ends every link.

Off until the owner switches it on (`home_to_home`), never in kids mode, and as Luma comes nothing calls a network
here by itself: `outbox` hands sealed envelopes to whoever asks, `deliver` takes one in, and `sync` does one round with
a carrier it's handed. Luma's relay has the box (api/_lib/luma-homes.js) and the device's client has the two calls
(`LumaCloud.drop`, `take`); nothing runs `sync` on its own yet."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

SETTING = "home_to_home"
KINDS = ("note", "free")            # the whole list of what can cross; a test holds it to these two
INVITE_LASTS = 15 * 60
TRIES = 5
NOTE_LONGEST = 500                  # characters; a note, not a letter
FREE_LONGEST = 3 * 3600             # "free to talk" is for a while, never a standing state
SIZES = (512, 1536, 4096)           # every envelope is padded up to one of these
WAITING_MOST = 50
RAW = (serialization.Encoding.Raw, serialization.PublicFormat.Raw)
OFF = "Home to home is off. Switch it on in the app first."


class Refused(ValueError):
    """Something that isn't allowed to cross, or didn't come from who it says. Its words are for a person to read."""


# -- small things -----------------------------------------------------------------------------------------------
def _letters(data: bytes) -> str:
    """Bytes as letters only (a to p). The store refuses anything that looks like a card number, and a key in hex or
    base64 looks like one now and then."""
    return "".join(chr(97 + (b >> 4)) + chr(97 + (b & 15)) for b in data)


def _bytes(letters: str) -> bytes:
    s = str(letters or "")
    return bytes(((ord(s[i]) - 97) << 4) | (ord(s[i + 1]) - 97) for i in range(0, len(s) - 1, 2))


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    text = str(text or "")
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _canon(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _id(sign_public: bytes) -> str:
    """A home's name on the wire: letters made from its signing key, so nobody can claim another home's."""
    return _letters(hashlib.sha256(b"luma home" + sign_public).digest()[:10])


def on(agent) -> bool:
    return bool(agent.store.setting(SETTING, False)) and getattr(agent, "mode", "friend") != "kids"


def _need_on(agent):
    if getattr(agent, "mode", "friend") == "kids":
        raise Refused("Home to home isn't part of kids mode.")
    if not on(agent):
        raise Refused(OFF)


# -- this home's own keys -----------------------------------------------------------------------------------------
def _self(agent, make=True):
    row = agent.store.get("home", "self")
    if row or not make:
        return row
    sign, box = Ed25519PrivateKey.generate(), X25519PrivateKey.generate()
    private = lambda key: key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())  # noqa: E731
    return agent.store.put("home", {"sign": _letters(private(sign)), "box": _letters(private(box)),
                                    "sign_public": _letters(sign.public_key().public_bytes(*RAW)),
                                    "box_public": _letters(box.public_key().public_bytes(*RAW))}, id="self")


def card(agent, name="") -> dict:
    """What this home shows another: its two public keys and the name its owner gave it. Nothing private."""
    me = _self(agent)
    return {"v": 1, "id": _id(_bytes(me["sign_public"])), "name": " ".join(str(name or agent.store.setting("home_name", "") or "").split())[:40],
            "sign": _b64(_bytes(me["sign_public"])), "box": _b64(_bytes(me["box_public"]))}


def _read_card(given) -> dict:
    try:
        sign, box = _unb64(given["sign"]), _unb64(given["box"])
        if len(sign) != 32 or len(box) != 32 or given.get("v") != 1:
            raise ValueError
    except Exception:
        raise Refused("That isn't a Luma home's invite.")
    return {"v": 1, "id": _id(sign), "name": " ".join(str(given.get("name") or "").split())[:40], "sign": _b64(sign), "box": _b64(box)}


# -- making a link, with both owners --------------------------------------------------------------------------------
def _stretched(code, salt: bytes) -> bytes:
    digits = "".join(ch for ch in str(code or "") if ch.isdigit())
    return Scrypt(salt=salt, length=32, n=2 ** 14, r=8, p=1).derive(digits.encode())


def said(code) -> str:
    """The twelve digits the way they're read out: three groups of four."""
    digits = "".join(ch for ch in str(code or "") if ch.isdigit())
    return " ".join(digits[i:i + 4] for i in range(0, len(digits), 4))


def invite(agent, name="") -> dict:
    """This owner wants a link. Returns the invite to hand over any way at all, and the code to say to the other person
    themselves. Making an invite is this owner's yes; a new one replaces the last."""
    _need_on(agent)
    code = "".join(secrets.choice("0123456789") for _ in range(12))
    salt = secrets.token_bytes(16)
    key = _stretched(code, salt)
    mine = card(agent, name)
    agent.store.put("home_invite", {"key": _letters(key), "expires": agent.clock() + INVITE_LASTS, "tries": 0, "card": mine}, id="pending")
    offer = {"v": 1, "what": "offer", "card": mine, "salt": _b64(salt), "mac": _b64(hmac.new(key, b"offer" + _canon(mine), hashlib.sha256).digest())}
    return {"invite": _b64(_canon(offer)), "code": said(code), "expires": agent.clock() + INVITE_LASTS}


def accept(agent, given_invite, code, name="") -> dict:
    """The other owner has the invite and has been told the code. Typing it in is their yes. Returns the answer to hand
    back; the link is live here now, and live there when the answer arrives."""
    _need_on(agent)
    try:
        offer = json.loads(_unb64(given_invite))
        theirs, salt = _read_card(offer["card"]), _unb64(offer["salt"])
        if offer.get("what") != "offer":
            raise ValueError
    except Refused:
        raise
    except Exception:
        raise Refused("That isn't a Luma home's invite.")
    mine = card(agent, name)
    if theirs["id"] == mine["id"]:
        raise Refused("That's this home's own invite.")
    tried = agent.store.get("home_tried", theirs["id"]) or {"n": 0}
    if tried["n"] >= TRIES:
        raise Refused("Too many wrong codes for that invite. Ask them to make a new one.")
    key = _stretched(code, salt)
    if not hmac.compare_digest(hmac.new(key, b"offer" + _canon(offer["card"]), hashlib.sha256).digest(), _unb64(offer.get("mac"))):
        agent.store.put("home_tried", {"n": tried["n"] + 1}, id=theirs["id"])
        raise Refused("That code doesn't match the invite. Ask them to read it out again.")
    agent.store.delete("home_tried", theirs["id"])
    _link(agent, theirs)
    answer = {"v": 1, "what": "answer", "card": mine, "mac": _b64(hmac.new(key, b"answer" + _canon(mine) + _canon(offer["card"]), hashlib.sha256).digest())}
    return {"answer": _b64(_canon(answer)), "home": _shown(agent, theirs["id"])}


def finish(agent, given_answer) -> dict:
    """Back at the home that made the invite: the answer proves the other side knew the code."""
    _need_on(agent)
    pending = agent.store.get("home_invite", "pending")
    if not pending or pending["expires"] < agent.clock():
        agent.store.delete("home_invite", "pending")
        raise Refused("That invite has run out. Make a new one.")
    try:
        answer = json.loads(_unb64(given_answer))
        theirs = _read_card(answer["card"])
        if answer.get("what") != "answer":
            raise ValueError
    except Refused:
        raise
    except Exception:
        raise Refused("That isn't an answer to this home's invite.")
    key = _bytes(pending["key"])
    good = hmac.new(key, b"answer" + _canon(answer["card"]) + _canon(pending["card"]), hashlib.sha256).digest()
    if not hmac.compare_digest(good, _unb64(answer.get("mac"))):
        pending["tries"] += 1
        if pending["tries"] >= TRIES:
            agent.store.delete("home_invite", "pending")
        else:
            agent.store.put("home_invite", pending, id="pending")
        raise Refused("That answer wasn't made with this invite's code.")
    agent.store.delete("home_invite", "pending")   # used once
    _link(agent, theirs)
    return {"home": _shown(agent, theirs["id"])}


def _link(agent, theirs):
    agent.store.put("home", {"name": theirs["name"], "sign_public": _letters(_unb64(theirs["sign"])), "box_public": _letters(_unb64(theirs["box"])),
                             "since": agent.clock(), "sent": 0, "seen": 0, "may_send": [], "ended": False}, id=theirs["id"])


# -- what the owner sees and decides -----------------------------------------------------------------------------------
def _links(agent):
    return [row for row in agent.store.all("home", 1000) if row["id"] != "self"]


def _shown(agent, home_id):
    row = agent.store.get("home", home_id)
    return {"id": row["id"], "name": row.get("name") or "Another home", "since": row["since"], "may_send": list(row["may_send"]), "ended": bool(row.get("ended"))}


def view(agent) -> dict:
    """For the apps: whether it's on, the homes linked, and what's waiting. Never a key."""
    return {"on": on(agent), "homes": [_shown(agent, row["id"]) for row in _links(agent)], "waiting": waiting(agent), "kinds": list(KINDS)}


def allow(agent, home_id, kind, yes=True) -> dict:
    """The owner's yes, for one kind of thing, to one home. It covers what LEAVES this home; what arrives is the other
    owner's yes to give."""
    row = agent.store.get("home", home_id)
    if kind not in KINDS or not row or home_id == "self":
        raise Refused("There's no such thing to allow.")
    may = [k for k in row["may_send"] if k != kind] + ([kind] if yes else [])
    agent.store.put("home", {**row, "may_send": may}, id=home_id)
    return _shown(agent, home_id)


def unlink(agent, home_id) -> bool:
    """Ended by this owner. The other home is told once, if it's still listening, and can send nothing more here."""
    row = agent.store.get("home", home_id)
    if not row or home_id == "self":
        return False
    if not row.get("ended"):
        try:
            _queue(agent, row, {"kind": "bye"})
        except Refused:
            pass
    agent.store.delete("home", home_id)
    for item in agent.store.all("home_in", 1000):
        if item.get("from") == home_id:
            agent.store.delete("home_in", item["id"])
    return True


def forget_all(agent):
    """"Forget everything about me": every link, everything waiting, and this home's own keys (new ones next time)."""
    for kind in ("home", "home_in", "home_out", "home_invite", "home_tried"):
        for row in agent.store.all(kind, 10 ** 6):
            agent.store.delete(kind, row["id"])


# -- sending ---------------------------------------------------------------------------------------------------------
def send(agent, home_id, kind, text="", minutes=60) -> dict:
    """Something this owner asked to pass on. A note is their words as they said them; "free" says they're free to talk
    for a while. Anything else has no name here."""
    _need_on(agent)
    row = agent.store.get("home", home_id)
    if not row or home_id == "self" or row.get("ended"):
        raise Refused("That home isn't linked with this one.")
    if kind not in KINDS:
        raise Refused("Only a note or \"I'm free to talk\" can go to another home.")
    if kind not in row["may_send"]:
        raise Refused(f"You haven't said yes to sending that to {row.get('name') or 'that home'} yet.")
    if kind == "note":
        text = " ".join(str(text or "").split())
        if not text:
            raise Refused("There's nothing in the note.")
        if len(text) > NOTE_LONGEST:
            raise Refused(f"That's long for a note ({NOTE_LONGEST} characters at most).")
        body = {"kind": "note", "text": text}
    else:
        seconds = int(max(5, min(float(minutes or 60), FREE_LONGEST / 60)) * 60)
        body = {"kind": "free", "until": agent.clock() + seconds}
    _queue(agent, row, body)
    return {"sent": kind, "to": row.get("name") or "that home"}


def _queue(agent, row, body):
    me = _self(agent)
    count = int(row.get("sent", 0)) + 1
    inner = {**body, "from": _id(_bytes(me["sign_public"])), "to": row["id"], "n": count, "at": agent.clock()}
    signed = Ed25519PrivateKey.from_private_bytes(_bytes(me["sign"])).sign(_canon(inner))
    plain = _canon({"inner": inner, "sig": _b64(signed)})
    size = next((s for s in SIZES if len(plain) + 4 <= s), None)
    if size is None:
        raise Refused("That's too long to send.")
    padded = len(plain).to_bytes(4, "big") + plain + secrets.token_bytes(size - 4 - len(plain))
    once = X25519PrivateKey.generate()
    once_public = once.public_key().public_bytes(*RAW)
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"luma home to home v1" + once_public).derive(
        once.exchange(X25519PublicKey.from_public_bytes(_bytes(row["box_public"]))))
    nonce = secrets.token_bytes(12)
    sealed = ChaCha20Poly1305(key).encrypt(nonce, padded, row["id"].encode())
    envelope = {"v": 1, "to": row["id"], "once": _b64(once_public), "nonce": _b64(nonce), "box": _b64(sealed)}
    if agent.store.get("home", row["id"]):
        agent.store.put("home", {**row, "sent": count}, id=row["id"])
    agent.store.put("home_out", {"to": row["id"], "envelope": _b64(_canon(envelope))})


def outbox(agent) -> list:
    """Sealed envelopes for whatever carries them: who each is for, and the envelope. Handing them over empties it."""
    out = []
    for item in reversed(agent.store.all("home_out", 1000)):
        out.append({"to": item["to"], "envelope": item["envelope"]})
        agent.store.delete("home_out", item["id"])
    return out


# -- receiving ---------------------------------------------------------------------------------------------------------
def deliver(agent, envelope) -> dict:
    """An envelope has arrived. It's kept only if it opens with this home's key, is signed by a home this one is linked
    with, hasn't been seen before, and is one of the two kinds. Otherwise it's dropped and Refused says why."""
    _need_on(agent)
    me = _self(agent, make=False)
    try:
        outer = json.loads(_unb64(envelope))
        if not me or outer.get("v") != 1 or outer.get("to") != _id(_bytes(me["sign_public"])):
            raise ValueError
        once = _unb64(outer["once"])
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"luma home to home v1" + once).derive(
            X25519PrivateKey.from_private_bytes(_bytes(me["box"])).exchange(X25519PublicKey.from_public_bytes(once)))
        padded = ChaCha20Poly1305(key).decrypt(_unb64(outer["nonce"]), _unb64(outer["box"]), outer["to"].encode())
        opened = json.loads(padded[4:4 + int.from_bytes(padded[:4], "big")])
        inner, signature = opened["inner"], _unb64(opened["sig"])
    except (InvalidTag, ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise Refused("That wasn't written to this home.")
    row = agent.store.get("home", str(inner.get("from") or ""))
    if not row or row["id"] == "self" or row.get("ended"):
        raise Refused("That's from a home this one isn't linked with.")
    try:
        Ed25519PublicKey.from_public_bytes(_bytes(row["sign_public"])).verify(signature, _canon(inner))
    except InvalidSignature:
        raise Refused("That isn't signed by the home it says it's from.")
    if inner.get("to") != outer["to"] or not isinstance(inner.get("n"), int) or inner["n"] <= int(row.get("seen", 0)):
        raise Refused("That one has been here before.")
    row = {**row, "seen": inner["n"]}
    kind = inner.get("kind")
    if kind == "bye":
        agent.store.put("home", {**row, "ended": True, "may_send": []}, id=row["id"])
        return {"from": row["id"], "kind": "bye"}
    agent.store.put("home", row, id=row["id"])
    if kind == "note":
        text = " ".join(str(inner.get("text") or "").split())[:NOTE_LONGEST]
        if not text:
            raise Refused("An empty note.")
        item = {"from": row["id"], "kind": "note", "text": text, "at": agent.clock()}
    elif kind == "free":
        until = min(float(inner.get("until") or 0), agent.clock() + FREE_LONGEST)
        if until <= agent.clock():
            raise Refused("That was for a time that's passed.")
        for old in agent.store.all("home_in", 1000):   # one "free to talk" from a home at a time
            if old.get("from") == row["id"] and old.get("kind") == "free":
                agent.store.delete("home_in", old["id"])
        item = {"from": row["id"], "kind": "free", "until": until, "at": agent.clock()}
    else:
        raise Refused("That kind of thing doesn't cross between homes.")
    held = agent.store.all("home_in", 1000)
    for extra in held[WAITING_MOST - 1:]:
        agent.store.delete("home_in", extra["id"])
    agent.store.put("home_in", item)
    return {"from": row["id"], "kind": kind}


def waiting(agent) -> list:
    """What's arrived and hasn't been shown, oldest first, each as a sentence a person can read. A "free to talk" whose
    time has passed is gone. This is information from another home: nothing here is ever handed to a brain as
    something to do."""
    now, out = agent.clock(), []
    for item in reversed(agent.store.all("home_in", 1000)):
        row = agent.store.get("home", item.get("from") or "")
        name = (row or {}).get("name") or "Another home"
        if item["kind"] == "free":
            if item["until"] <= now:
                agent.store.delete("home_in", item["id"])
                continue
            mins = max(1, int(round((item["until"] - now) / 60)))
            line = f"{name} is free to talk for the next {mins} minute{'s' if mins != 1 else ''}."
        else:
            line = f"From {name}: \"{item['text']}\""
        out.append({"id": item["id"], "from": item.get("from"), "kind": item["kind"], "line": line, "at": item["at"]})
    return out


def shown(agent, item_id) -> bool:
    """They've seen it; it isn't said twice."""
    return bool(agent.store.delete("home_in", item_id))


# -- handing envelopes to a carrier, and fetching this home's own -----------------------------------------------------------
def take_proof(agent) -> dict:
    """What this home shows a carrier to fetch its own box: its name, its public signing key, the time, and its
    signature over all three. A home's name is the fingerprint of that key, so nobody can ask for another home's."""
    me = _self(agent)
    public = _bytes(me["sign_public"])
    home, at = _id(public), int(agent.clock() * 1000)
    signed = Ed25519PrivateKey.from_private_bytes(_bytes(me["sign"])).sign(f"luma home take|{home}|{at}".encode())
    return {"home": home, "key": _b64(public), "at": at, "sig": _b64(signed)}


def sync(agent, carrier) -> dict:
    """One round with a carrier (Luma's relay, or anything with `drop(to, envelope)` and `take(proof)`): hand over what's
    waiting to go, fetch what's waiting to come. Only when home to home is on and there's a link; otherwise nothing is
    asked of the carrier at all. An envelope the carrier wouldn't take stays here for the next round."""
    if not on(agent) or not _links(agent):
        return {"sent": 0, "arrived": 0, "refused": 0}
    sent = arrived = refused = 0
    for item in outbox(agent):
        try:
            carrier.drop(item["to"], item["envelope"])
            sent += 1
        except Exception:
            agent.store.put("home_out", {"to": item["to"], "envelope": item["envelope"]})
    try:
        envelopes = carrier.take(take_proof(agent))
    except Exception:
        envelopes = []
    for envelope in envelopes:
        try:
            deliver(agent, envelope)
            arrived += 1
        except Refused:
            refused += 1
    return {"sent": sent, "arrived": arrived, "refused": refused}


# -- a stand-in for whatever carries envelopes -----------------------------------------------------------------------------
class Relay:
    """The least a carrier has to be: a box of envelopes for each home. It keeps counts, never a word, and it couldn't
    read one if it tried. Tests and the demo use it; Luma's real relay doesn't have this route yet."""

    def __init__(self):
        self.boxes, self.carried, self.seen = {}, 0, []

    def take(self, to, envelope):
        self.boxes.setdefault(to, []).append(envelope)
        self.carried += 1
        self.seen.append({"to": to, "bytes": len(_unb64(envelope))})

    def give(self, to):
        return self.boxes.pop(to, [])

    def carry(self, *agents):
        """Move everything waiting, both ways, once. Returns what each home did with what it got."""
        done = []
        for agent in agents:
            for item in outbox(agent):
                self.take(item["to"], item["envelope"])
        for agent in agents:
            me = _self(agent, make=False)
            if not me:
                continue
            for envelope in self.give(_id(_bytes(me["sign_public"]))):
                try:
                    done.append(deliver(agent, envelope))
                except Refused as why:
                    done.append({"refused": str(why)})
        return done


# -- asked out loud ---------------------------------------------------------------------------------------------------
# "tell mom's Luma I'm free to talk", "send a note to mom's home: landed safe", "anything from mom's home?". Heard only
# when a home is linked and they name it with its place ("mom's luma", "mom's home", "mom's lamp"): "tell my mom I love
# her" is still a text, and "mom's home is so cold in the winter" is still talk. The ask has to open what they said.
import re  # noqa: E402

_LEAD = r"^\W*(?:(?:hey |ok(?:ay)? |yo )?luma[, ]+)?(?:(?:can|could|would|will) you |please |go ahead and )?(?:please )?"
_AMOUNT = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30,
           "forty": 40, "forty-five": 45, "forty five": 45, "sixty": 60, "ninety": 90, "half an": 0.5}
_FOR = re.compile(r"\bfor (?:the next |about |like )?(\d{1,3}|half an|forty[- ]five|[a-z]+)\s*(minutes?|mins?|hours?|hrs?)\b", re.I)
_FREE = re.compile(r"^(?:that )?i(?:'?m| am) (?:free|around|here|up|available)\b|^(?:that )?i can talk\b|^(?:that )?i(?:'?m| am) free\b", re.I)
_YES = re.compile(r"^\W*(?:yes|yeah|yep|yup|sure|ok|okay|please|please do|go ahead|do it|send it|that'?s (?:right|it|fine)|sounds good)\b[\s.!,]*(?:please|thanks|thank you)?[\s.!]*$", re.I)
_NO = re.compile(r"^\W*(?:no|nope|nah|don'?t|please don'?t|never ?mind|cancel|wait|not that|leave it)\b", re.I)
ASK_LASTS = 120          # seconds a "Send it?" waits for its yes


def _spoken_of(agent, said):
    """The linked home they named, with where its name sits in what they said. A home is named by the first word of the
    name its owner gave it and a word for the place: "Mom's home" is "mom's luma", "my mom's home", "mom's lamp"."""
    for row in _links(agent):
        if row.get("ended"):
            continue
        key = re.sub(r"'?s$", "", (str(row.get("name") or "").split() or [""])[0].lower())
        if len(key) < 2:
            continue
        found = re.search(rf"\b(?:my |our )?{re.escape(key)}(?:'s|’s|s)? (?:luma|home|lamp|place)\b", said, re.I)
        if found:
            return row, found
    return None, None


def _minutes(said):
    found = _FOR.search(said)
    if not found:
        return 60 if re.search(r"\bfor (?:the next|an|about an) hour\b", said, re.I) else None
    amount = found.group(1).lower()
    number = float(amount) if amount.isdigit() else _AMOUNT.get(amount.replace("-", " "), _AMOUNT.get(amount))
    if number is None:
        return None
    return number * (60 if found.group(2).lower().startswith("h") else 1)


def read(agent, said):
    """What they asked of home to home, if anything: ("free", home, minutes), ("note", home, words), ("read", home) or
    ("end", home). None for talk, for a text to a person, and whenever no linked home is named."""
    said = " ".join(str(said or "").split())
    if not said or len(said) > 400 or not on(agent):
        return None
    row, at = _spoken_of(agent, said)
    if not row:
        return None
    home = re.escape(said[at.start():at.end()])
    if re.match(_LEAD + rf"(?:stop|end|turn off|unlink|cut)\b.{{0,40}}{home}[\s.!]*$", said, re.I) and re.search(r"\b(?:home to home|link|linked|unlink)\b", said, re.I):
        return ("end", row["id"])
    if re.match(_LEAD + rf"(?:(?:is|was) there |has there been )?anything (?:new )?from {home}[\s?.!]*$", said, re.I) \
            or re.match(_LEAD + rf"(?:what did|did|has) {home} (?:send|sent|say|said)(?: me| us)?(?: anything| something)?[\s?.!]*$", said, re.I):
        return ("read", row["id"])
    words = None
    told = re.match(_LEAD + rf"(?:tell|let) {home}(?: know)?[,:]?\s+(.+)$", said, re.I)
    if told:
        words = told.group(1)
    else:
        noted = re.match(_LEAD + rf"(?:send|pass|leave|give|drop)(?: along| on)? (?:a |the |this )?(?:note|message|word) (?:to|at|for|with) {home}[,:]?\s*(.+)$", said, re.I) \
            or re.match(_LEAD + rf"(?:send|pass|leave|give) {home} (?:a |this )?(?:note|message)[,:]?\s*(.+)$", said, re.I)
        if noted:
            words = noted.group(1)
    if not words:
        return None
    words = re.sub(r"^(?:that|saying|to say|i said|that i said|:)\s+", "", words.strip(), flags=re.I).strip(" \"'“”")
    if not words or "?" in words:
        return None
    if _FREE.match(words) or re.match(r"i can talk\b", words, re.I):
        return ("free", row["id"], _minutes(words))
    return ("note", row["id"], words.rstrip("."))


def heard(agent, said):
    """What Luma says when they ask it to pass something to a linked home, or answer a "Send it?". None when this wasn't
    that. Asking out loud, naming the home, is their yes for that one thing; a note is said back first unless they've
    said notes to that home never need asking (`allow`). Anything the safety readers read is never taken for an ask."""
    said = " ".join(str(said or "").split())
    if not on(agent):
        return None
    from luma.agent import friendcheck
    held = getattr(agent, "_home_note", None)
    if held:
        agent._home_note = None
        if (agent.clock() - held["at"] <= ASK_LASTS and getattr(agent, "_turn_no", 0) <= held.get("turn", 0) + 1
                and not (friendcheck.at_risk(said) or friendcheck.worth_asking(said))):   # only the very next thing they say
            if _YES.match(said):
                return _send_now(agent, held["home"], "note", held["text"])
            if _NO.match(said) and len(said.split()) <= 6:
                return "Okay. I haven't sent it."
    asked = read(agent, said)
    if not asked or friendcheck.at_risk(said) or friendcheck.worth_asking(said):
        return None
    row = agent.store.get("home", asked[1])
    name = row.get("name") or "that home"
    if asked[0] == "end":
        unlink(agent, row["id"])
        return f"Okay. This home and {name} aren't linked anymore."
    if asked[0] == "read":
        mine = [item for item in waiting(agent) if item["from"] == row["id"]]
        for item in mine:
            shown(agent, item["id"])
        return " ".join(item["line"] for item in mine) if mine else f"Nothing's come from {name}."
    if asked[0] == "free":
        return _send_now(agent, row["id"], "free", minutes=asked[2] or 60)
    if len(asked[2]) > NOTE_LONGEST:
        return "That's long for a note. Can you say it shorter?"
    if "note" in row["may_send"]:
        return _send_now(agent, row["id"], "note", asked[2])
    agent._home_note = {"home": row["id"], "text": asked[2], "at": agent.clock(), "turn": getattr(agent, "_turn_no", 0)}
    return f"To {name}: \"{asked[2]}\". Send it?"


def _send_now(agent, home_id, kind, text="", minutes=60):
    row = agent.store.get("home", home_id)
    if not row or row.get("ended"):
        return "That home isn't linked with this one anymore."
    name = row.get("name") or "that home"
    body = {"kind": "note", "text": " ".join(str(text).split())[:NOTE_LONGEST]} if kind == "note" else \
        {"kind": "free", "until": agent.clock() + int(max(5, min(float(minutes or 60), FREE_LONGEST / 60)) * 60)}
    _queue(agent, row, body)   # they asked for this one out loud, naming the home: that's the yes for it
    if kind == "note":
        return f"Sent to {name}."
    mins = int(round((body["until"] - agent.clock()) / 60))
    span = "the next hour" if mins == 60 else f"the next {mins // 60} hours" if mins % 60 == 0 and mins > 60 else f"the next {mins} minutes"
    return f"Done. {name} will see you're free to talk for {span}."
