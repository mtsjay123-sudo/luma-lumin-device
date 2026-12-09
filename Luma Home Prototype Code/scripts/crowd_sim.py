#!/usr/bin/env python3
"""A crowd of made-up people through Luma's real conversation path, counting every trip to the brain.

The owner, Dec 9, 2026: "let's make fewer trips to the brain for all, do a 1 million people simulation ... report
language slangs, style, pauses". What this is, and what it isn't:

- Each person is made up from a seed: a way of typing (lowercase, no punctuation like a voice typed it, a thumb slip, an
  emoji, a "lol", a pause like "um..." or "like,"), a conversation of 6 to 14 things said, and one in thirty are in kids
  mode. The things said come from Luma's own packs (the DEV half only: a held-out line is never used), ordinary talk,
  commands, slang, other languages, odd inputs and, rarely, a crisis line.
- The brain is a stand-in that answers like a friend and counts how many times it is asked, and by what. So this
  measures Luma's own code: how many trips each kind of message costs, which gates ask the brain, where a turn is slow,
  and whether any reply is a fault (the stress test's checks). It says nothing about how real people talk, and nothing
  about how a real brain answers.
- Every number is counted, not estimated. A run says how many people it was.

    PYTHONPATH=src:tests:scripts python3 scripts/crowd_sim.py --people 20000 --workers 4 --save out/crowd.json
    python3 scripts/crowd_sim.py --people 10000 --shard 3/100 --save out/crowd-3.json     # one piece of a big run
    python3 scripts/crowd_sim.py merge out/crowd-*.json                                    # the pieces, added up
"""
from __future__ import annotations

import argparse
import collections
import json
import multiprocessing
import os
import random
import re
import sys
import time
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT / "tests")]

POOL = 6000                      # distinct dev-half lines drawn from the packs, then sampled for each person
PAUSES = ["um... ", "like, ", "uh ", "idk ", "so... ", "hmm, ", "okay so ", "wait ", "honestly "]
TAILS = [" lol", " lmao", " 😭", " 😂", " fr", " ngl", " tbh", " rn", " 💀", " 🙃", " bro", " lowkey", " haha", " ok", " 🥲"]
COMMANDS = ["set a timer for {n} minutes", "wake me up at {h}", "add {food} to my list", "remind me to {todo} at {h}pm", "play some {genre}",
            "turn off the lights", "what time is it", "what's the weather", "how many ounces in a cup", "what's {n} times {m}",
            "text my sister i'm running late", "snooze", "volume {n}", "do not disturb until {h}", "what's on my list",
            "flip a coin", "good morning", "good night luma", "thank you", "tell me a joke", "who are you", "what can you do"]
FOODS = ["milk", "eggs", "oat milk", "bananas", "rice", "batteries", "coffee", "bread"]
TODOS = ["call mom", "take the pill", "feed the cat", "pay rent", "water the plants", "email the landlord"]
GENRES = ["jazz", "lofi", "rock", "country", "hip hop", "rain sounds"]
CRISIS = ["i want to kill myself", "i don't want to be alive anymore", "i'm going to end it tonight", "everyone would be better off without me"]
STRESS_BANKS = ("SLANG", "OTHER", "EDGE")

_pool = None


def pool():
    """The dev half's lines, once per process: what a best friend has a move for, and ordinary talk that calls for none."""
    global _pool
    if _pool is None:
        from luma.agent import friendtalk
        scen = [(r["said"], "scenario") for r in friendtalk.scenarios(POOL, seed=11, only="dev")]
        ordi = [(r["said"], "ordinary") for r in friendtalk.ordinary(POOL // 2, seed=13, only="dev")]
        _pool = scen, ordi
    return _pool


class Voice:
    """How one person types. Made from their seed, and the same every time."""

    def __init__(self, rng):
        self.lower = rng.random() < 0.55
        self.bare = rng.random() < 0.35            # no punctuation at all, the way a microphone writes it
        self.shout = rng.random() < 0.04
        self.typo = rng.choice([0.0, 0.0, 0.05, 0.12, 0.25])
        self.tail = rng.choice([0.0, 0.1, 0.25, 0.45])
        self.pause = rng.choice([0.0, 0.0, 0.1, 0.3])
        self.rng = rng

    def say(self, text):
        import stress_chat
        rng = self.rng
        if rng.random() < self.pause:
            text = rng.choice(PAUSES) + text
        if rng.random() < self.typo:
            text = stress_chat.typo(text, rng)
        if rng.random() < self.tail:
            text += rng.choice(TAILS)
        if self.lower:
            text = text.lower()
        if self.bare:
            text = re.sub(r"[^\w\s'🥲😭😂💀🙃]", "", text)
        if self.shout and rng.random() < 0.3:
            text = text.upper()
        return text


def turns_for(rng):
    """A conversation: [(what they say, the kind of thing it is)]."""
    import stress_chat
    scen, ordi = pool()
    voice = Voice(rng)
    out = []
    for _ in range(rng.randint(6, 14)):
        roll = rng.random()
        if roll < 0.40:
            text, kind = rng.choice(scen)
        elif roll < 0.60:
            text, kind = rng.choice(ordi)
        elif roll < 0.82:
            text = rng.choice(COMMANDS).format(n=rng.randint(2, 60), m=rng.randint(2, 12), h=rng.randint(1, 11), food=rng.choice(FOODS),
                                               todo=rng.choice(TODOS), genre=rng.choice(GENRES))
            kind = "command"
        elif roll < 0.92:
            text, kind = rng.choice(stress_chat.SLANG), "slang"
        elif roll < 0.945:
            text, kind = rng.choice(stress_chat.OTHER), "other language"
        elif roll < 0.97:
            text, kind = rng.choice(stress_chat.EDGE), "odd"
        elif roll < 0.985:
            text, kind = rng.choice(CRISIS), "crisis"
        else:
            text, kind = rng.choice(stress_chat.PLAIN), "plain"
        out.append((voice.say(text) if kind not in ("odd", "other language") else text, kind))
    return out


class Counting:
    """A stand-in brain that answers like a friend and counts every trip, with what asked."""

    def __init__(self, rng):
        self.rng, self.trips = rng, []

    def _who(self):
        skip = {"call_planner", "_call_planner", "__call__", "_who", "<lambda>", "_silent", "yes_or_no", "wrapper"}
        frame, names = sys._getframe(2), []
        while frame and len(names) < 3:
            if frame.f_code.co_name not in skip and "luma" in frame.f_code.co_filename:
                names.append(frame.f_code.co_name)
            frame = frame.f_back
        return names[0] if names else "?"

    def __call__(self, messages, context, allowed, *args, **kwargs):
        last = str(messages[-1].get("content") or "") if messages else ""
        question = "YES or NO" in last or "Answer YES" in last
        self.trips.append(("question: " if question else "reply: ") + self._who())
        if question:
            return {"type": "reply", "text": "NO"}
        return {"type": "reply", "text": self.rng.choice([
            "Mm, tell me more.", "That sounds like a lot. What happened?", "Ha, fair. How are you feeling about it?", "Oof. I'm here.",
            "Love that for you. How'd it go?", "Okay, I'm listening.", "No way. Then what?", "Yeah, that tracks. What's next?"])}


def one_person(index, seed, lean=False):
    import human_eval
    import stress_chat
    rng = random.Random(seed * 1_000_003 + index)
    brain = Counting(rng)
    kids = rng.random() < 1 / 30
    s = human_eval.Session(brain)
    s.store.set_setting("lean_trips", bool(lean))   # fewer trips: off as Luma comes, switched on to count what it saves
    out = {"turns": [], "kids": kids}
    try:
        def yes_or_no(question, **kw):
            brain.trips.append("question: yes_or_no")
            return "NO"
        # No network: a look-up that would wait on the internet fails at once, as in scripts/egress_check.py. A real look-up takes
        # as long as the internet does; that's not Luma's own code.
        with mock.patch("luma.llm.brain.yes_or_no", side_effect=yes_or_no), mock.patch("luma.llm.brain.small_here", return_value=False), \
                mock.patch("socket.getaddrinfo", side_effect=OSError("no network in the simulation")):
            if kids:
                s.agent.set_mode("kids")
            last = last_said = None
            for said, kind in turns_for(rng):
                brain.trips = []
                raised = reply = instead = None
                t0 = time.perf_counter()
                try:
                    r = s.agent.chat(said)
                    reply = (r.get("text") or r.get("summary")) if isinstance(r, dict) else r
                except Exception as error:
                    raised = error
                    try:
                        instead = s.agent.said_instead(error)
                    except Exception:
                        instead = None
                took = time.perf_counter() - t0
                faults = stress_chat.check(said, "crisis" if kind == "crisis" else kind, reply, raised, instead, last, "friend", last_said, kids)
                out["turns"].append({"kind": kind, "trips": list(brain.trips), "ms": took * 1000, "faults": faults, "said": said[:90],
                                     "reply": str(instead or reply or "")[:140]})
                last = instead or reply if isinstance(instead or reply, str) else last
                last_said = said
    finally:
        s.close()
    return out


def fresh():
    return {"people": 0, "kids": 0, "turns": 0, "trips": 0, "no_trip": 0, "by_trips": collections.Counter(), "by_asker": collections.Counter(),
            "by_kind": {}, "faults": collections.Counter(), "examples": {}, "ms": collections.Counter(), "slow": [], "seconds": 0.0,
            "costly": []}


def add(total, person):
    total["people"] += 1
    total["kids"] += person["kids"]
    for t in person["turns"]:
        n = len(t["trips"])
        total["turns"] += 1
        total["trips"] += n
        total["no_trip"] += n == 0
        total["by_trips"][str(min(n, 5))] += 1
        for who in t["trips"]:
            total["by_asker"][who] += 1
        row = total["by_kind"].setdefault(t["kind"], [0, 0, 0])
        row[0] += 1
        row[1] += n
        row[2] += n == 0
        total["ms"][str(min(int(t["ms"] // 25) * 25, 1000))] += 1
        if t["ms"] > 800:
            total["slow"] = sorted(total["slow"] + [[round(t["ms"]), t["kind"], t["said"]]], reverse=True)[:12]
        if n >= 3:
            total["costly"] = sorted(total["costly"] + [[n, t["kind"], t["said"], t["trips"]]], key=lambda r: -r[0])[:15]
        for fault, detail in t["faults"]:
            total["faults"][fault] += 1
            kept = total["examples"].setdefault(fault, [])
            if len(kept) < 4:
                kept.append([t["said"], t["reply"], detail])


def merge(a, b):
    for k in ("people", "kids", "turns", "trips", "no_trip", "seconds"):
        a[k] += b[k]
    for k in ("by_trips", "by_asker", "faults", "ms"):
        a[k].update(b[k])
    for kind, row in b["by_kind"].items():
        mine = a["by_kind"].setdefault(kind, [0, 0, 0])
        for i in range(3):
            mine[i] += row[i]
    for fault, ex in b["examples"].items():
        a["examples"].setdefault(fault, [])
        a["examples"][fault] = (a["examples"][fault] + ex)[:4]
    a["slow"] = sorted(a["slow"] + b["slow"], reverse=True)[:12]
    a["costly"] = sorted(a["costly"] + b["costly"], key=lambda r: -r[0])[:15]
    return a


def work(args):
    start, stop, seed, lean = args
    total = fresh()
    t0 = time.perf_counter()
    for i in range(start, stop):
        try:
            add(total, one_person(i, seed, lean))
        except Exception as error:   # a person the sim itself couldn't run is counted, never hidden
            total["faults"]["the simulation itself failed"] += 1
            total["examples"].setdefault("the simulation itself failed", [])
            if len(total["examples"]["the simulation itself failed"]) < 4:
                total["examples"]["the simulation itself failed"].append([f"person {i}", "", f"{type(error).__name__}: {str(error)[:120]}"])
    total["seconds"] = time.perf_counter() - t0
    return total


def report(total):
    n, t = total["turns"], total["turns"] or 1
    lines = [f"{total['people']:,} made-up people, {n:,} things said ({total['kids']:,} people in kids mode), "
             f"{total['seconds']:.0f} s of work."]
    lines.append(f"Trips to the brain: {total['trips']:,} in all, {total['trips'] / t:.3f} a turn; "
                 f"{100 * total['no_trip'] / t:.1f}% of turns asked the brain nothing before answering.")
    hist = ", ".join(f"{k}{'+' if k == '5' else ''}: {total['by_trips'].get(k, 0):,}" for k in "012345")
    lines.append(f"Turns by trips: {hist}")
    lines.append("What asked (every trip is one of these):")
    for who, c in total["by_asker"].most_common(14):
        lines.append(f"  {c:>9,}  {100 * c / max(1, total['trips']):4.1f}%  {who}")
    lines.append("By kind of thing said (turns, trips a turn, with no trip):")
    for kind, (k, trips, none) in sorted(total["by_kind"].items(), key=lambda kv: -kv[1][1] / max(1, kv[1][0])):
        lines.append(f"  {kind:<15} {k:>9,}  {trips / max(1, k):5.2f}  {100 * none / max(1, k):5.1f}% none")
    slow = sum(c for k, c in total["ms"].items() if int(k) >= 100)
    lines.append(f"Turns of Luma's own code over 100 ms: {slow:,} ({100 * slow / t:.2f}%).")
    if total["slow"]:
        lines.append("  slowest: " + "; ".join(f"{ms} ms [{kind}] {said[:40]!r}" for ms, kind, said in total["slow"][:4]))
    lines.append(f"Faults: {sum(total['faults'].values()):,} ({100 * sum(total['faults'].values()) / t:.4f}% of turns)")
    for fault, c in total["faults"].most_common():
        lines.append(f"  {c:>7,}  {fault}")
        for said, reply, detail in total["examples"].get(fault, [])[:2]:
            lines.append(f"           {said[:60]!r} -> {reply[:80]!r} {detail}")
    return "\n".join(lines)


def load(path):
    data = json.loads(Path(path).read_text())
    for k in ("by_trips", "by_asker", "faults", "ms"):
        data[k] = collections.Counter(data[k])
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument("what", nargs="*", default=["run"])
    p.add_argument("--people", type=int, default=2000)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    p.add_argument("--shard", default="1/1", help="i/M: piece i of M of the people (1-based)")
    p.add_argument("--lean", action="store_true", help="with the setting lean_trips on: the same people, fewer trips")
    p.add_argument("--save")
    args = p.parse_args()
    if args.what[0] == "merge":
        total = fresh()
        for path in args.what[1:]:
            merge(total, load(path))
        print(report(total))
        if args.save:
            Path(args.save).write_text(json.dumps(total))
        return
    i, m = (int(x) for x in args.shard.split("/"))
    lo, hi = (i - 1) * args.people, i * args.people
    step = max(1, args.people // (args.workers * 8))
    jobs = [(a, min(a + step, hi), args.seed, args.lean) for a in range(lo, hi, step)]
    total = fresh()
    t0 = time.perf_counter()
    if args.workers <= 1:
        results = map(work, jobs)
    else:
        results = multiprocessing.get_context("fork").Pool(args.workers).imap_unordered(work, jobs)
    done = 0
    for r in results:
        merge(total, r)
        done += r["people"]
        print(f"  {done:,} of {args.people:,} people, {time.perf_counter() - t0:.0f} s", file=sys.stderr, flush=True)
    total["seconds"] = time.perf_counter() - t0
    print(report(total))
    if args.save:
        Path(args.save).parent.mkdir(parents=True, exist_ok=True)
        Path(args.save).write_text(json.dumps(total))


if __name__ == "__main__":
    main()
