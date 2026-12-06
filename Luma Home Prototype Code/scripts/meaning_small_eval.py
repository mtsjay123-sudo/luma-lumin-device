#!/usr/bin/env python3
"""What the lamp's small meaning model does for recall, measured (luma.memory.meaning, the "small" engine).

Asked in the fact's own words, Luma finds a fact among a thousand memories. Asked in other words ("who do i see about my
glasses" / "my eye doctor is Dr. Marchetti") it mostly doesn't, and says "never told" (tests/test_a_fact_in_a_crowd.py:
19 of 40 found, 11 wrongly "never told"). The meaning model Luma has for that runs on computers with 16 GB. The lamp's
is a static one: a row of numbers for each word-piece, averaged over a sentence (potion-base-8M, MIT, 30 MB).

    python -I scripts/meaning_small_eval.py --model <a folder holding model.safetensors and tokenizer.json>

It runs Luma's own reader of that model through Luma's own search, with the switch on for the length of the run, and
prints: the two fresh sets of forty, the memory test on its built-on lives, and on the held-out lives (counts only,
never a line), with words alone and with the small model at a few settings of how close a memory has to be. What to
watch: found in other words going up, and "never told" still said when it was never told (the memory test's "never").

With the model2vec package here too, it first checks that Luma's reader gives the same numbers for a sentence as the
package the model was made with.

The model is a download: it sits in a folder of its own, and this is run with -I. Here in the cloud session it can't be
fetched; GitHub's machines can (meaning-small.yml).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT / "tests")]

SAME = ["my eye doctor is Dr. Marchetti", "who do i see about my glasses", "the trash goes out Monday and Thursday", "what days is garbage pickup",
        "I keep my passport in the fireproof box under the bed", "hello there", "ok", "¿dónde está mi pasaporte?", "it's 7:42, I'm late again!!"]


def ordinary_talk(rng):
    """One ordinary thing someone says: a sentence shape from Luma's stock of everyday talk with its blanks filled in.
    (Only the shapes whose blanks are everyday's own: nothing from a pack, half of which is held out.)"""
    import re
    from luma.agent.friendtalk import everyday
    frames = [f for f in everyday.FRAMES if not any(b in everyday.BORROWED for b in re.findall(r"\{(\w+)\}", f))]
    return re.sub(r"\{(\w+)\}", lambda m: rng.choice(everyday.SLOTS.get(m.group(1), [m.group(1)])), rng.choice(frames))


def a_year(pairs, seed=23, days=365, a_day=30):
    """A year of ordinary talk through the real sealed store, with each pair's first half said once on a day of its own."""
    import random
    import tempfile
    from datetime import datetime, timedelta, timezone
    from luma.memory import timeline
    from luma.memory.store import Store
    temp = tempfile.TemporaryDirectory()
    store = Store(Path(temp.name) / "l.db", Path(temp.name) / "k.key")
    rng = random.Random(seed)
    start = datetime(2026, 12, 4, tzinfo=timezone.utc) - timedelta(days=days)
    where = dict(zip(rng.sample(range(5, days - 5), len(pairs)), pairs))
    planted = []
    for d in range(days):
        day = start + timedelta(days=d)
        rows = [[(day + timedelta(seconds=30000 + i * 400)).timestamp(), ordinary_talk(rng), "Okay.", "room"] for i in range(a_day)]
        if d in where:
            at = rng.randrange(a_day)
            rows[at][1] = where[d][0]
            planted.append((where[d][1], rows[at][0]))
        timeline.add_day(store, day.strftime("%Y-%m-%d"), rows)
    return temp, store, planted


def timeline_part(args, meaning, real_available):
    """The timeline's search by meaning with the real small model (tests/timeline_meaning_lines.py): something said once in
    a year of ordinary talk, asked about with no word of it in the question; and things never said, which must find
    nothing. Counts only."""
    import time
    from datetime import datetime, timezone
    import numpy as np
    import timeline_meaning_lines as lines
    from luma.memory import timeline
    pairs, never = (lines.A, lines.NEVER_A) if args.timeline == "a" else (lines.B, lines.NEVER_B)
    timeline.MEANT_WITH = ("test", "small", "big")     # for the length of this count: what's being counted is whether a model earns it
    now = datetime(2026, 12, 4, 12, tzinfo=timezone.utc).timestamp()
    temp, store, planted = a_year(pairs, days=args.days, a_day=args.a_day)
    print(f"  {args.days} days of ordinary talk, {args.a_day} things a day, with {len(pairs)} things said once among them", flush=True)
    try:
        def count(label):
            first = five = wrong = 0
            for question, at in planted:
                got = timeline.find(store, question, now=now, zone=timezone.utc, limit=5)
                first += bool(got) and got[0]["at"] == round(at, 3)
                five += any(m["at"] == round(at, 3) for m in got)
            for question in never:
                wrong += bool(timeline.by_meaning(store, question))
            print(f"  {label:26} found first {first}/{len(planted)}, in the first five {five}/{len(planted)}; never said, and something found by meaning {wrong}/{len(never)}")

        meaning.available = lambda store=None: False
        count("words alone")
        meaning.available = real_available
        began = time.perf_counter()
        done = timeline.catch_up(store, most=10 ** 9)
        print(f"  {done:,} moments' meanings worked out in {time.perf_counter() - began:.1f} s", flush=True)
        if args.timeline == "a":
            # how close the right moment is, and how close the closest wrong one is to a thing never said: what a setting has to sit between
            right = []
            for (said, asked), _ in zip(pairs, planted):
                right.append(float(np.dot(meaning._embed(said), meaning._embed(meaning.asking(asked)))))
            wrong = []
            for question in never:
                best = timeline.by_meaning(store, question, limit=1, close=-1.0)
                wrong.append(best[0]["close"] if best else 0.0)
            print("  how close the right moment is to its question, lowest first: " + " ".join(f"{c:.2f}" for c in sorted(right)))
            print("  how close the closest moment is to a thing never said, highest first: " + " ".join(f"{c:.2f}" for c in sorted(wrong, reverse=True)))
            for close in [float(x) for x in args.close.split(",")]:
                meaning.SMALL_CLOSE = meaning.CLOSE = close
                count(f"{meaning.engine()} model @ {close}")
        else:
            count(f"{meaning.engine()} model @ {meaning.close_enough()}")
        began = time.perf_counter()
        for question, _ in planted:
            timeline.by_meaning(store, question)
        print(f"  a question by meaning: {(time.perf_counter() - began) / len(planted) * 1000:.0f} ms, over {timeline.stats(store)['moments']:,} moments")
    finally:
        store.close()
        temp.cleanup()


def big_part(args):
    """The timeline's count with the bigger meaning model (the one Luma uses on a computer with 16 GB), through Luma's own
    loader. It's read from a folder of its own and nothing is switched on anywhere else."""
    from luma.memory import meaning
    path = Path(args.big) / meaning.FILE
    if not path.is_file():
        raise SystemExit(f"{meaning.FILE} isn't in that folder.")
    kept = {name: getattr(meaning, name) for name in ("model_path", "small_path", "available", "embedder", "CLOSE")}
    try:
        meaning.model_path = lambda: path
        meaning.small_path = lambda: None
        meaning.embedder = None
        meaning.available = lambda store=None: True
        if meaning.engine() != "big" or meaning._embed("hello there") is None:
            raise SystemExit("Luma couldn't load the bigger model from that folder (it needs llama-cpp-python).")
        print(f"the bigger model, through Luma's own loader: {meaning.FILE}; a sentence is kept as {meaning.DIMS} numbers")
        args.timeline = args.timeline or "a"
        timeline_part(args, meaning, meaning.available)
    finally:
        for name, value in kept.items():
            setattr(meaning, name, value)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", help="a folder holding the static model's files")
    ap.add_argument("--big", help="a folder holding the bigger model's file instead (Qwen3-Embedding-0.6B, the one for 16 GB computers): the timeline's count with it")
    ap.add_argument("--close", default="0.35,0.4,0.45,0.55", help="how close a memory has to be to count (cosine), one run for each")
    ap.add_argument("--size", type=int, default=1000)
    ap.add_argument("--timeline", choices=["a", "b"], help="only the timeline's search by meaning: set a at each --close, or set b once at the setting Luma uses")
    ap.add_argument("--days", type=int, default=365, help="with --timeline: how many days of ordinary talk the things are said in")
    ap.add_argument("--a-day", type=int, default=30, help="with --timeline: how many things are said a day")
    args = ap.parse_args()
    if args.big:
        return big_part(args)
    if not args.model:
        raise SystemExit("Say where the model is: --model <folder>, or --big <folder>.")

    import numpy as np
    import memory_eval
    import test_a_fact_in_a_crowd as crowd
    from luma.memory import meaning

    folder = Path(args.model)
    card = folder / "README.md"
    if card.exists():
        said = [line.strip() for line in card.read_text(errors="replace").splitlines()[:40] if line.lower().startswith("license")]
        print("the model's card says:", "; ".join(said) or "(no license line in the first 40 lines)")
    (folder / "ok").write_text(meaning.SMALL_TAG)

    kept = {name: getattr(meaning, name) for name in ("small_folder", "small_wanted", "model_path", "available", "catch_up", "SMALL_CLOSE", "embedder")}
    real_catch_up, real_available = meaning.catch_up, meaning.available
    try:
        meaning.small_folder = lambda: folder
        meaning.model_path = lambda: None                 # never the bigger model, even where it is
        meaning.embedder = None
        meaning.small_wanted = lambda store: True         # the owner's yes, for the length of this run
        meaning.catch_up = lambda store, memories, wait=False: real_catch_up(store, memories, wait=True)   # worked out before the answer, not behind it
        if meaning.engine() != "small":
            raise SystemExit("Luma couldn't read the model in that folder (it needs model.safetensors, tokenizer.json and the tokenizers package).")
        meaning._embed("hello there")                     # reads the model in
        if meaning.engine() != "small":
            raise SystemExit("Luma couldn't read the model in that folder.")
        rows = meaning._small["model"].rows
        print(f"Luma's own reader: {rows.shape[0]:,} word-pieces, {rows.shape[1]} numbers each; a sentence is kept as {meaning.DIMS}")
        try:
            from model2vec import StaticModel
            theirs = StaticModel.from_pretrained(str(folder))
            worst = 0.0
            for text in SAME:
                mine, other = meaning._embed(text), np.asarray(theirs.encode([text])[0], dtype=np.float32)[:meaning.DIMS]
                other = other / max(float(np.linalg.norm(other)), 1e-9)
                worst = max(worst, float(np.abs(mine - other).max()) if mine is not None else 1.0)
            print(f"against the package the model was made with, on {len(SAME)} sentences: the furthest apart any number is, {worst:.6f}")
        except ImportError:
            print("(model2vec isn't here, so Luma's reader isn't checked against it)")

        if args.timeline:
            return timeline_part(args, meaning, real_available)

        def report(label):
            plain, other, never = crowd.asked(crowd.BUILT_ON)
            print(f"  {label:22} forty built-on facts: plain {plain}/40, other words {other}/40, wrongly never told {never}")
            plain, other, never = crowd.asked(crowd.SECOND)
            print(f"  {label:22} the second forty:     plain {plain}/40, other words {other}/40, wrongly never told {never}")
            for split in ("dev", "heldout"):
                totals, told = {}, [0, 0]
                for seed in memory_eval.SEEDS[split]:
                    one = memory_eval.run_one(seed, args.size, split, forget=False)
                    for kind, counts in one["by_kind"].items():
                        have = totals.setdefault(kind, [0, 0])
                        have[0] += counts["right"]
                        have[1] += counts["asked"]
                    told[0] += one["told"]["said_never"]
                    told[1] += one["told"]["asked"]
                print(f"  {label:22} memory test, {split:8}: " + ", ".join(f"{kind} {a}/{b}" for kind, (a, b) in sorted(totals.items()))
                      + f"; told but said never told {told[0]}/{told[1]}")

        meaning.available = lambda store=None: False
        print("words alone:")
        report("words alone")
        meaning.available = real_available
        for close in [float(x) for x in args.close.split(",")]:
            meaning.SMALL_CLOSE = close
            print(f"with the small model, a memory counts at {close} or closer:")
            report(f"small model @ {close}")
    finally:
        for name, value in kept.items():
            setattr(meaning, name, value)


if __name__ == "__main__":
    main()
