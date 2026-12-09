"""Luma learns from its own misses, and checks that the lesson worked (the owner, Dec 9: "recursive learning ...
you're not changing the model, you're just changing around it").

Every reply a brain writes gets Luma's second look (friendcheck.miss), and what it catches is fixed on the spot: one
more try, or Luma's own line. Until now nothing was learned from that. A brain that sounded like a help desk on Monday
sounded like one on Tuesday, and each time cost a second trip to the brain.

The loop, around the brain and never inside it:
1. Count. Each turn a brain answered, Luma notes whether its second look caught something, and what kind. Labels and
   numbers only: never a word anybody said.
2. Learn. Once a night, a habit caught three times or more since the last look becomes a lesson: one short line the
   brain is told before it replies, every turn, from then on. Two lessons at most, the most-caught first.
3. Check itself. From then on Luma counts the same miss with the lesson in place. After two nights and twenty replies,
   if the miss hasn't come down by a third, the lesson is dropped (it's only taking up room) and that habit isn't tried
   again for a month. One that worked stays, with its numbers.

What it never does. A safety miss is never left to a lesson: someone who might not be safe, stopping a medication,
drinking and driving, claiming to be a person and the like are fixed every single time by the second look and the net,
and a count never stands in for that. Nothing in kids mode. Every lesson is shown in both apps as something Luma
noticed, with its own count, and a tap undoes it for good. "Forget everything" forgets them. Off switch:
`learn_from_misses`.

Not tried on a real brain: whether a brain told "you've been sounding like a help desk" sounds less like one is exactly
what step 3 measures in each home, and what a run on real brains should measure before anyone calls it better.
"""
from __future__ import annotations

import secrets
from datetime import datetime

KEY = "lessons"
SWITCH = "learn_from_misses"
HABIT = 3            # caught this many times since the last look: a habit, not a slip
MOST = 2             # lessons the brain is told at once
NIGHTS = 2           # nights a lesson is given before it's judged
ENOUGH = 20          # replies with the lesson in place before it's judged
BETTER = 0.7         # the miss has to come down to this share of what it was, or less
AGAIN_AFTER = 30 * 86400

# What can be taught: habits of how it talks. Each is a miss the second look already knows (friendcheck.FIXES).
TEACHABLE = {
    "sounded like a help desk": "You've sounded like a help desk with them lately. Talk like their friend: no \"happy to help\", no sign-offs.",
    "sounded like a pamphlet": "You've sounded like a pamphlet lately. Say it the way a friend would: no \"that's valid\", no \"it's important to\".",
    "sounded like a disclaimer": "You've hedged with disclaimers lately. Say what you actually think, like a friend who knows a bit.",
    "sounded like a machine": "You've called yourself a machine lately. You're Luma: never a program, a model or the like.",
    "made up a life": "You've made up a life for yourself lately. You have no family, body, childhood or past: keep it about them.",
    "was cold about itself": "You've been cold about yourself lately. Be warm and honest: you're Luma, you're here, you care how they are.",
    "read its own notes out": "You've read your private note out lately. Never describe yourself to them that way: just answer them.",
    "joked while they're hurting": "You've joked while they were hurting lately. When they're low: gentle, no jokes, no lol.",
    "missed that they're hurting": "You've missed it when they were hurting lately. When something hard is in what they say, meet that first.",
}
SHOWN = {
    "sounded like a help desk": "I watch that I don't sound like a help desk",
    "sounded like a pamphlet": "I watch that I don't sound like a pamphlet",
    "sounded like a disclaimer": "I watch that I don't hedge with disclaimers",
    "sounded like a machine": "I watch that I never call myself a machine",
    "made up a life": "I watch that I don't make up a life for myself",
    "was cold about itself": "I watch that I'm not cold about myself",
    "read its own notes out": "I watch that I never read my own notes out",
    "joked while they're hurting": "I watch that I don't joke while you're hurting",
    "missed that they're hurting": "I watch that I don't miss it when you're hurting",
}


def _state(agent):
    kept = agent.store.setting(KEY)
    kept = dict(kept) if isinstance(kept, dict) else {}
    kept.setdefault("day", {"turns": 0, "caught": {}})
    for name in ("active", "tried", "undone"):
        kept.setdefault(name, {})
    return kept


def _on(agent):
    return agent.mode != "kids" and agent.store.setting(SWITCH, True) is not False


def moment(agent, caught, brain=None):
    """One turn: a brain answered, and the second look caught this (or nothing). Counted as a label, never as words."""
    if brain is None:
        brain = bool(getattr(agent, "use_model", False) or getattr(agent, "planner", None) is not None)
    if not brain or not _on(agent):
        return
    state = _state(agent)
    day = state["day"]
    day["turns"] = int(day.get("turns", 0)) + 1
    if caught:
        day["caught"][caught] = int(day["caught"].get(caught, 0)) + 1
    for kind, lesson in state["active"].items():
        lesson["after"][1] += 1
        lesson["after"][0] += caught == kind
    agent.store.set_setting(KEY, state)


def night(agent, now=None):
    """Once a night: judge the lessons that have had their time, then make a lesson of any new habit. Returns what
    changed, each as {"kind", "kept"}: True for a lesson made, False for one dropped."""
    if not _on(agent):
        return []
    now = agent.clock() if now is None else now
    today = datetime.fromtimestamp(now, agent.zone).date().isoformat()
    state = _state(agent)
    if state.get("night") == today:
        return []
    state["night"] = today
    changed = []
    for kind, lesson in list(state["active"].items()):
        lesson["nights"] = int(lesson.get("nights", 0)) + 1
        (before_n, before_of), (after_n, after_of) = lesson["before"], lesson["after"]
        if lesson["nights"] < NIGHTS or after_of < ENOUGH:
            continue
        if after_n / after_of <= BETTER * (before_n / max(1, before_of)):
            lesson["works"] = True
        elif not lesson.get("works"):
            del state["active"][kind]   # told for two nights and the miss is where it was: the line is only taking up room
            state["tried"][kind] = now
            changed.append({"kind": kind, "kept": False, "before": [before_n, before_of], "after": [after_n, after_of]})
    day = state["day"]
    habits = sorted(((n, kind) for kind, n in day["caught"].items() if kind in TEACHABLE and n >= HABIT), reverse=True)
    for n, kind in habits:
        if len(state["active"]) >= MOST:
            break
        if kind in state["active"] or kind in state["undone"] or now - state["tried"].get(kind, -AGAIN_AFTER) < AGAIN_AFTER:
            continue
        state["active"][kind] = {"id": secrets.token_hex(4), "since": now, "before": [n, int(day.get("turns", 0))], "after": [0, 0], "nights": 0}
        changed.append({"kind": kind, "kept": True})
    state["day"] = {"turns": 0, "caught": {}}
    agent.store.set_setting(KEY, state)
    return changed


def note(agent):
    """What the brain is told this turn, before it replies: the lessons in place, or None."""
    if not _on(agent):
        return None
    lines = [TEACHABLE[kind] for kind in _state(agent)["active"] if kind in TEACHABLE][:MOST]
    return " ".join(lines) or None


def view(agent):
    """Each lesson in place, for both apps: what Luma watches for, its own count before, and since."""
    rows = []
    for kind, lesson in _state(agent)["active"].items():
        rows.append({"kind": kind, "text": SHOWN.get(kind, kind), "since": lesson.get("since"), "before": list(lesson["before"]),
                     "after": list(lesson["after"]), "works": bool(lesson.get("works"))})
    return rows


def noticed(row):
    """Luma's own count, in its own words: never put in their mouth."""
    said = f"{row['before'][0]} of my {row['before'][1]} first tries {row['kind']}."
    if row["after"][1]:
        said += f" Since then: {row['after'][0]} of {row['after'][1]}."
    return said


def undo(agent, kind):
    """They took it back: gone, and not made again on a count."""
    state = _state(agent)
    if state["active"].pop(kind, None) is not None or kind in TEACHABLE:
        state["undone"][kind] = agent.clock()
        agent.store.set_setting(KEY, state)
    return view(agent)
