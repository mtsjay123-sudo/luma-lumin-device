"""How the timeline holds up as it grows (src/luma/memory/timeline.py): a made-up person talks to Luma every day for
years, through the real sealed store, and then questions are asked whose answers are one moment each.

    PYTHONPATH=src python3 scripts/timeline_eval.py --years 1,10 --a-day 60

For each size it prints: how long it took to write, how big the database is, how long a fresh Luma takes to be ready
(reading the index), what the index holds in memory, how long a question takes (the middle one and the slow one of
200), how many answers came back first and in the first five, and how long keeping one more moment takes. The
sentences are made from a fixed list of ordinary words with a seed, so a run can be made again. Nothing is sent
anywhere."""
from __future__ import annotations

import argparse
import random
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from luma.memory import timeline  # noqa: E402
from luma.memory.store import Store  # noqa: E402

WORDS = ("coffee work lunch meeting bus rain sister brother mom dad dinner movie book walk park dog cat doctor dentist boss friend "
         "weekend trip flight hotel beach mountain garden kitchen recipe pasta soup bread cake birthday party music song guitar piano "
         "class exam project deadline email phone laptop car train bike gym run swim sleep dream morning evening night window door "
         "street store market price money rent bill bank letter package gift flowers tree river lake snow summer winter spring fall "
         "tired happy nervous proud quiet loud funny strange early late busy calm warm cold new old small big long short").split()
THINGS = ("umbrella passport charger notebook wallet keys glasses jacket scarf thermos backpack helmet camera ticket receipt "
          "ladder blender kettle lantern suitcase").split()
PLACES = ("garage attic hallway closet basement porch drawer trunk shelf cabinet locker office balcony pantry shed").split()


def sentence(rng, n=9):
    return " ".join(rng.choice(WORDS) for _ in range(n))


def build(store, days, a_day, seed):
    """days of talk, with one moment to find again in every tenth day: a thing, a place and a number said once."""
    rng, needles = random.Random(seed), []
    start = datetime(2026, 1, 1, tzinfo=timezone.utc) - timedelta(days=days)
    for d in range(days):
        day = start + timedelta(days=d)
        rows = [[(day + timedelta(seconds=30000 + i * 400)).timestamp(), sentence(rng), sentence(rng, 7), "room"] for i in range(a_day)]
        if d % 10 == 0:
            thing, place, tag = rng.choice(THINGS), rng.choice(PLACES), f"{rng.randrange(100, 100000)}"
            at = rng.randrange(a_day)
            rows[at][1] = f"i left the {thing} in the {place} behind box {tag}"
            needles.append((f"where did i say i left the {thing} behind box {tag}", rows[at][0]))
        timeline.add_day(store, day.strftime("%Y-%m-%d"), rows)
    return needles


def measure(years, a_day, seed=7, asks=200):
    days = int(years * 365)
    with tempfile.TemporaryDirectory() as temp:
        store = Store(Path(temp) / "l.db", Path(temp) / "k.key")
        began = time.perf_counter()
        needles = build(store, days, a_day, seed)
        wrote = time.perf_counter() - began
        store.close()
        size = (Path(temp) / "l.db").stat().st_size
        store = Store(Path(temp) / "l.db", Path(temp) / "k.key")
        began = time.perf_counter()
        held = timeline._index(store)
        ready = time.perf_counter() - began
        in_memory = sum(sys.getsizeof(sig) + 80 for _, sig in held["days"].values())
        rng = random.Random(seed + 1)
        asked = rng.sample(needles, min(asks, len(needles)))
        took, first, five = [], 0, 0
        for question, at in asked:
            began = time.perf_counter()
            got = timeline.find(store, question, limit=5)
            took.append(time.perf_counter() - began)
            first += bool(got) and got[0]["at"] == round(at, 3)
            five += any(m["at"] == round(at, 3) for m in got)
        took.sort()
        now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc).timestamp()
        began = time.perf_counter()
        for i in range(50):
            timeline.add(store, now + i * 60, "one more thing about the garden today", "that sounds lovely", "room")
        one_more = (time.perf_counter() - began) / 50
        stats = timeline.stats(store)
        store.close()
    return {"years": years, "days": stats["days"], "moments": stats["moments"], "wrote_s": round(wrote, 1), "db_mb": round(size / 1e6, 1),
            "ready_ms": round(ready * 1000, 1), "index_kb": round(in_memory / 1024), "ask_ms_mid": round(took[len(took) // 2] * 1000, 1),
            "ask_ms_slow": round(took[int(len(took) * 0.95)] * 1000, 1), "first": first, "in_five": five, "asked": len(asked),
            "one_more_ms": round(one_more * 1000, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", default="1,10")
    ap.add_argument("--a-day", type=int, default=60)
    args = ap.parse_args()
    for years in (float(y) for y in args.years.split(",")):
        r = measure(years, args.a_day)
        print(f"{r['years']:g} years, {r['days']} days, {r['moments']:,} moments: written in {r['wrote_s']} s, {r['db_mb']} MB on disk; "
              f"ready in {r['ready_ms']} ms with {r['index_kb']} KB of index in memory; a question takes {r['ask_ms_mid']} ms "
              f"(slow one: {r['ask_ms_slow']} ms); the answer came first {r['first']} of {r['asked']} times and in the first five "
              f"{r['in_five']}; one more moment is kept in {r['one_more_ms']} ms.", flush=True)


if __name__ == "__main__":
    main()
