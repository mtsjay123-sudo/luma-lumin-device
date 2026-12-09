"""Today: everything the phone app's home screen shows, in one call.

Today's chat chains (the rest after), the newest memories for the memory deck, the device itself (storage
left and what Luma uses of it, the mic, the brain, whether a computer is connected), projects in motion, and
how many things are waiting for a yes. One request matters when the phone is reaching home through the relay.
"""
from __future__ import annotations

import json
import os
import time
import shutil
from datetime import datetime
from pathlib import Path

GB = 2 ** 30


_SIZES = {}  # path -> (when, bytes): the phone asks every 15 seconds, folders don't change that fast
SIZE_TTL = 600


def folder_size(path, limit=200_000):
    """Bytes in a folder, stopping after `limit` files so a huge folder can't stall the phone. Remembered for ten minutes."""
    key = str(path)
    hit = _SIZES.get(key)
    if hit and time.monotonic() - hit[0] < SIZE_TTL:
        return hit[1]
    size = _walk_size(path, limit)
    _SIZES[key] = (time.monotonic(), size)
    return size


def _walk_size(path, limit):
    total, seen = 0, 0
    try:
        for root, _dirs, files in os.walk(path):
            for name in files:
                try:
                    total += os.lstat(os.path.join(root, name)).st_size
                except OSError:
                    pass
                seen += 1
                if seen >= limit:
                    return total
    except OSError:
        pass
    return total


def storage(agent):
    """Disk space on the device's data drive, and what Luma itself takes up of it."""
    from luma.config import LLAMA_MODEL_PATH
    data = Path(agent.store.db_path).parent
    try:
        disk = shutil.disk_usage(data)
    except OSError:
        return None
    models = folder_size(LLAMA_MODEL_PATH.parent) if LLAMA_MODEL_PATH.parent.is_dir() else 0
    files = folder_size(agent.files_dir) if agent.files_dir.is_dir() else 0
    db = sum(p.stat().st_size for p in data.glob(Path(agent.store.db_path).name + "*") if p.is_file())
    free = disk.free / GB
    return {"unit": "GB", "total": round(disk.total / GB, 1), "free": round(free, 1), "used": round((disk.total - disk.free) / GB, 1),
            "luma": {"models": round(models / GB, 2), "data": round(db / GB, 3), "files": round(files / GB, 2)},
            "low": disk.free / max(1, disk.total) < 0.10}


def chats(agent, limit=12):
    """Chat chains, today's first, each with its last line so the list reads like a messages app."""
    midnight = datetime.fromtimestamp(agent.clock(), agent.zone).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    rows = []
    for t in agent.thread_list():
        log = agent.transcripts.get(t["id"]) or []
        last = next((m for m in reversed(log) if m.get("text")), None)
        rows.append({**t, "today": bool(t.get("updated") and t["updated"] >= midnight),
                     "today_messages": sum(1 for m in log if m.get("at", 0) >= midnight),
                     "last": {"role": last.get("role"), "text": " ".join(str(last.get("text", "")).split())[:140]} if last else None})
    rows.sort(key=lambda r: -(r.get("updated") or 0))
    return rows[:limit]


def talked(agent):
    """The half hours of today in which they and Luma talked, as numbers from 0 (midnight) to 47, in the home's own
    time. The phone draws them as lit dots in the ring of the day around Luma. Times only: nothing that was said."""
    midnight = datetime.fromtimestamp(agent.clock(), agent.zone).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    slots = set()
    for t in agent.thread_list():
        for m in agent.transcripts.get(t["id"]) or []:
            at = m.get("at") or 0
            if midnight <= at < midnight + 86400:
                slots.add(int((at - midnight) // 1800))
    return sorted(slots)


# First match wins: a birthday is a date even if it mentions mom; a savings goal is a plan even if it names a month.
KINDS = (("Dates", ("birthday", "anniversary", "every year")),
         ("Plans", ("saving", "trip", "plan", "goal", "want to", "going to", "training for")),
         ("Dates", ("january", "february", "march", "april", "may ", "june", "july", "august", "september", "october", "november", "december")),
         ("Places", ("where", "drawer", "keys", "parked", "lives in", "address", "street", "on peachtree", "kitchen", "closet")),
         ("Likes", ("love", "like", "hate", "favorite", "prefer", "can't stand", "allergic", "coffee", "food")),
         ("People", ("mom", "dad", "sister", "brother", "wife", "husband", "girlfriend", "boyfriend", "friend", "boss", "son", "daughter", "dr.")),
         ("Health", ("gym", "workout", "doctor", "dentist", "medicine", "sleep")))


def kind_of(text):
    low = " " + text.lower() + " "
    return next((name for name, words in KINDS if any(w in low for w in words)), "Notes")


def memory(agent, deck=24):
    quota = agent.memory_quota()
    recent = []
    # The facts Luma keeps. What they said in passing ("I had such a long day") stays in the day's chat: it's kept for
    # "what did I do last spring", and it isn't a card in the deck.
    for m in agent.store.kept(deck):
        text = " ".join(str(m.get("text", "")).split())
        if text:
            recent.append({"id": m.get("id"), "text": text[:280], "kind": kind_of(text), "when": m.get("created") or m.get("at") or m.get("saved")})
    return {**quota, "recent": recent}


def device(agent):
    from luma.llm import brain
    host = getattr(agent, "link_host", None)
    peers = host.peers() if host else []
    paired = agent.link.device() if getattr(agent, "link", None) else None
    try:
        state = brain.status()
        thinking, plus = state.get("thinking_with"), state.get("plus") or {}
        # Where Luma is thinking, in plain words: at home, or with a cloud brain they turned on. Never a model's name.
        if thinking:
            thinking = "At home. What you say stays here." if thinking == (state.get("local") or {}).get("name") else "With " + thinking
    except Exception:
        thinking, plus = None, {}
    # Luma Plus's Super Intelligence, for someone who has it: whether it's on, and how much of the month is left.
    plus = {k: plus.get(k) for k in ("on", "used_up", "left_share", "resets", "can_turn_on")} if plus.get("member") and plus.get("available") else None
    try:  # Luma's nap (luma.agent.nap): when it's due up, or 0. The apps draw a resting lamp and say "Napping".
        from luma.agent import nap
        napping, naps = nap.until(agent), agent.store.setting("naps", True) is not False
    except Exception:
        napping, naps = 0, True
    try:  # The lock (luma.agent.who): who has a passcode and a greeting, and whether the room is locked. Never the passcode.
        from luma.agent import who
        whose = who.people(agent)
    except Exception:
        whose = None
    return {"storage": storage(agent), "mic": "off" if agent.muted else "on", "speaking": bool(agent.speaking), "busy": bool(agent.busy),
            "napping_until": napping, "naps": naps, "who": whose, "yes": _yes(agent), "homes": _homes(agent), "vault": _vault(agent), "house": _house(agent),
            "brain": thinking, "plus": plus, "computer": {"paired": bool(peers), "here": bool(host and host.connected()), "name": (peers[0].get("name") if peers else None),
                         "recent": host.recent(3) if host else []},
            "device": {"name": (paired or {}).get("name")} if paired else None}


def projects(agent, limit=4):
    try:
        from luma.control import work_api
        eng = work_api.engine(agent)
        out = []
        for p in eng.projects.list()[:limit]:
            v = work_api.view(eng, p)
            run = v.get("run") or {}
            steps = run.get("steps") or []
            out.append({"id": v["id"], "name": v["name"], "state": "running" if v["working"] else run.get("state") or "new",
                        "done": sum(1 for s in steps if s.get("state") == "done"), "steps": len(steps), "updated": v.get("updated")})
        return out
    except Exception:
        return []


def account(agent):
    """The plan, as the phone shows it: what a month includes, how much is used, when it starts over, and what still
    works at the end of it. Only what Luma Cloud already told this Luma; nothing is asked for here. The words say what's
    true and stop: no countdown, no nudge. Talking at home is never metered, so it's never part of a limit."""
    try:
        a = agent.cloud.cached_account()
    except Exception:
        a = None
    if not a:
        return None
    whole = lambda v: v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None
    plus = str(a.get("plan") or "").lower() == "plus"
    limit, left, used = whole(a.get("texts_limit")), whole(a.get("texts_left")), whole(a.get("texts_used"))
    if limit and left is None and used is not None:
        left = max(0, limit - used)
    name = "Luma Plus. " if plus else ""
    if not limit or left is None:
        return {"plan": "plus" if plus else "free", "state": "ok", "texts": None, "line": f"{name}Talking with Luma at home has no limit."}
    left = min(left, limit)
    try:
        ends = datetime.fromisoformat(str(a.get("period_ends")).replace("Z", "+00:00")).astimezone(agent.zone)
        again = f" They start over on {ends.strftime('%b')} {ends.day}."
    except (TypeError, ValueError):
        again = ""
    state = "out" if left == 0 else "low" if left <= max(3, limit // 10) else "ok"
    if state == "out":
        more = (a.get("plus") or {}).get("texts_limit")
        offer = f" Luma Plus has {more} a month." if not plus and whole(more) and more > limit else ""
        line = f"{name}This month's {limit} texts are used.{again} Luma still talks at home, and texting from your own number still works.{offer}"
    elif state == "low":
        line = f"{name}{left} of {limit} texts left this month.{again}"
    else:
        line = f"{name}{left} of {limit} texts left this month. Talking at home has no limit."
    return {"plan": "plus" if plus else "free", "state": state, "texts": {"used": limit - left if used is None else used, "limit": limit, "left": left}, "line": line}


def _yes(agent):
    """What's waiting for a confirm from the phone, and how much Luma may do without asking (luma.agent.yeses). Never a password."""
    try:
        from luma.agent import yeses
        if agent.mode == "kids":
            return None
        seen = yeses.view(agent)
        return {"waiting": seen["waiting"], "standing": len(seen["standing"]), "signins": len(seen["signins"]), "keys": seen["keys"], "phone": seen["phone"]}
    except Exception:
        return None


def _house(agent):
    """Your home (luma.agent.house), for the row in the apps: how many things are connected, which hubs, and whether one
    has stopped answering. Never a pass or an address."""
    try:
        if agent.mode == "kids":
            return None
        seen = agent.house.view()
        return {"devices": sum(1 for d in seen["devices"] if d["use"]), "hubs": [h["name"] for h in seen["hubs"]],
                "trouble": any(not h["ok"] for h in seen["hubs"]), "on": bool(agent.integration_on("home_assistant"))}
    except Exception:
        return None


def _vault(agent):
    """The memory vault (luma.memory.vault), for the row in the apps: whether the yes is on record, whether days are being
    kept at all, when a copy last went, and whether the last try failed. Never a key, a box or a day."""
    try:
        from luma.memory import vault
        if agent.mode == "kids":
            return None
        seen = vault.view(agent)
        return {key: seen[key] for key in ("on", "keeping_all", "emptying", "trouble", "pushed_at")}
    except Exception:
        return None


def _homes(agent):
    """Home to home (luma.agent.homes), for the row in the apps: whether it's on, who's linked by the name the owner gave,
    and how many things have come in. Never a key, and never what a note says."""
    try:
        from luma.agent import homes
        if agent.mode == "kids":
            return None
        seen = homes.view(agent)
        return {"on": bool(seen["on"]), "linked": [h["name"] for h in seen["homes"] if not h["ended"]], "waiting": len(seen["waiting"])}
    except Exception:
        return None


def payload(agent):
    """GET /api/today. Kids mode gets the time of day and nothing personal."""
    if agent.mode == "kids":
        return {"kids": True, "name": "", "chats": [], "memory": None, "device": None, "projects": [], "approvals": 0}
    waiting = sum(1 for r in agent.store.all("action", 40) if r.get("state") == "pending")
    # "zone" is the home's own time zone: every time the apps show is said in it, so a task set for 8 AM reads 8 AM
    # on a phone that's somewhere else.
    return {"name": (agent.profile.get("name") or "").split(" ")[0], "now": agent.clock(), "zone": getattr(agent.zone, "key", None),
            "chats": chats(agent), "talked": talked(agent), "memory": memory(agent), "rapport": how_to_be(agent),
            "device": device(agent), "projects": projects(agent), "approvals": waiting, "account": account(agent)}


def how_to_be(agent):
    """ "How to be with you": what Luma has learned about how they like to be met, each line with their own words as the
    reason and a key to forget it by (luma.agent.rapport). The same lines the computer app shows."""
    try:
        from luma.agent import learned
        return learned.rows(agent)   # with the words of theirs Luma picked up and what it changed about itself
    except Exception:
        return []


def compact(agent):
    """The same day, small enough for one sealed relay message (Luma Cloud caps them near 17 KB)."""
    full = payload(agent)
    if full.get("kids"):
        return full
    cut = lambda text, n: (str(text or "")[:n - 1] + "\u2026") if len(str(text or "")) > n else str(text or "")
    chats_ = [{"id": c.get("id"), "title": cut(c.get("title"), 60), "updated": c.get("updated"), "today": c.get("today"),
               "last": {"role": (c.get("last") or {}).get("role"), "text": cut((c.get("last") or {}).get("text"), 120)}} for c in full["chats"][:8]]
    mem = full["memory"] or {}
    memory_ = {k: mem.get(k) for k in ("used", "limit", "plan", "state", "left") if k in mem}
    memory_["recent"] = [{"id": m.get("id"), "text": cut(m.get("text"), 140), "kind": m.get("kind"), "when": m.get("when")} for m in (mem.get("recent") or [])[:12]]
    dev = full["device"] or {}
    device_ = {"storage": dev.get("storage"), "mic": dev.get("mic"), "brain": dev.get("brain"), "napping_until": dev.get("napping_until") or 0, "naps": dev.get("naps", True), "who": dev.get("who"), "yes": dev.get("yes"), "homes": dev.get("homes"), "house": dev.get("house"),
               "computer": {k: (dev.get("computer") or {}).get(k) for k in ("paired", "here", "name")}}
    projects_ = [{"name": cut(p.get("name"), 60), "state": p.get("state"), "done": p.get("done"), "steps": p.get("steps")} for p in full["projects"][:4]]
    return {"name": full["name"], "now": full["now"], "zone": full.get("zone"), "chats": chats_, "talked": full.get("talked") or [], "chats_today": sum(1 for c in full["chats"] if c.get("today")),
            "memory": memory_, "device": device_, "projects": projects_, "approvals": full["approvals"], "account": full.get("account"),
            "rapport": [{"key": r.get("key"), "text": cut(r.get("text"), 120),
                         "because": [({"noticed": cut(b.get("noticed"), 90), "at": b.get("at")} if b.get("noticed") else {"said": cut(b.get("said"), 90), "at": b.get("at")})
                                     for b in (r.get("because") or [])[:1]]} for r in (full.get("rapport") or [])[:6]]}


def chain(agent, thread_id, keep=30, limit=14000):
    """One chat chain for the phone: its title and last messages, small enough for one sealed relay message."""
    match = next((t for t in agent.thread_list() if t.get("id") == thread_id), None)
    if not match:
        raise ValueError("That chat isn't on your Luma anymore.")
    log = [m for m in (agent.transcripts.get(thread_id) or []) if m.get("text")][-keep:]
    out = {"id": thread_id, "title": str(match.get("title") or "Chat")[:80],
           "messages": [{"role": m.get("role"), "text": str(m.get("text"))[:700], "at": m.get("at")} for m in log]}
    while out["messages"] and len(json.dumps(out)) > limit:
        out["messages"].pop(0)  # the oldest go first
    return out
