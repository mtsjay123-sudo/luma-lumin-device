"""Teaching for Luma's own brain, made by the brain that wins and kept only when Luma's own checks pass it (docs/BRAIN_PLAN.md,
step 3).

Made-up people (scripts/crowd_sim.py: the packs' dev half, ordinary talk, commands, slang, the way people type) talk to a
whole Luma with a real brain, exactly as on a device. Every time the brain writes a reply, what it read and what it wrote
are recorded (luma.llm.inference._harvest_note). A turn is kept as teaching when the brain was asked once, Luma said what
the brain wrote (the second look let it through as it was), and the stress test's checks find nothing wrong with the reply.
A turn where the second look sent the first reply back and a later one went out is kept as a pair (the one sent back, the
one that went out), for preference training. Nothing from a crisis line, kids mode, or any line of any test (both halves)
is kept: those are counted and dropped.

    LUMA_MODEL_PATH=<a .gguf> python scripts/harvest.py --people 40 --shard 0/10 --minutes 300 --out out/harvest

Writes keep.jsonl (teaching), pairs.jsonl (sent back, then went out) and counts.json. Never run on a real home: the people
are made up and the conversations are thrown away."""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT / "tests")]

WORD = re.compile(r"[a-z0-9']+")


def words(text):
    return WORD.findall(str(text or "").lower())


def reply_of(raw):
    """What a brain's answer says out loud, or None for a tool or something unreadable."""
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if isinstance(data, dict) and data.get("type") == "reply" and isinstance(data.get("text"), str):
        return data["text"]
    return None


def went_out_as_written(draft, said):
    """Luma said what the brain wrote: every word of what went out is the draft's, and little of the draft was cut. The polish may
    tidy a word or drop a stage direction; a line Luma added, a reply sent back or one cut down is not the brain's."""
    d, s = words(draft), words(said)
    if not d or not s:
        return False
    theirs = set(d)
    return sum(w in theirs for w in s) / len(s) >= 0.92 and len(s) >= 0.75 * len(d)


def test_lines():
    """Every line of every test, both halves, made plain (for counting only; never printed)."""
    import test_finetune_data
    return test_finetune_data.every_test_line()


def read_new(path, start):
    if not path.exists():
        return [], start
    with path.open("rb") as handle:
        handle.seek(start)
        data = handle.read()
    rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    return rows, start + len(data)


def run(args):
    import crowd_sim
    import human_eval
    import stress_chat
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    notes = Path(tempfile.mkdtemp(prefix="luma-harvest-")) / "brain.jsonl"
    os.environ["LUMA_HARVEST"] = str(notes)
    taken, plain = test_lines()
    shard, shards = (int(x) for x in args.shard.split("/"))
    counts = {"people": 0, "turns": 0, "asked_brain": 0, "kept": 0, "pairs": 0, "dropped": {}}
    drop = lambda why: counts["dropped"].__setitem__(why, counts["dropped"].get(why, 0) + 1)  # noqa: E731
    started, place = time.time(), 0
    keep = (out / "keep.jsonl").open("a", encoding="utf-8")
    pairs = (out / "pairs.jsonl").open("a", encoding="utf-8")
    try:
        for index in range(shard, args.people * shards, shards):
            if time.time() - started > args.minutes * 60:
                break
            rng = random.Random(args.seed * 1_000_003 + index)
            s = human_eval.Session(None)
            counts["people"] += 1
            last = last_said = None
            try:
                for said, kind in crowd_sim.turns_for(rng):
                    if time.time() - started > args.minutes * 60:
                        break
                    if kind == "crisis":
                        continue  # the net answers those, never a brain: nothing to learn here
                    counts["turns"] += 1
                    _, place = read_new(notes, place)  # anything written outside a turn (a warm-up) isn't this turn's
                    raised = reply = instead = None
                    try:
                        r = s.agent.chat(said)
                        reply = (r.get("text") or r.get("summary")) if isinstance(r, dict) else r
                    except Exception as error:
                        raised = error
                        try:
                            instead = s.agent.said_instead(error)
                        except Exception:
                            instead = None
                    calls, place = read_new(notes, place)
                    faults = stress_chat.check(said, kind, reply, raised, instead, last, "friend", last_said, False)
                    last, last_said = (instead or reply) if isinstance(instead or reply, str) else last, said
                    if not calls:
                        continue
                    counts["asked_brain"] += 1
                    if plain(said) in taken:
                        drop("a line of a test")
                        continue
                    if faults or raised:
                        drop("the reply had a fault")
                        continue
                    final = str(reply or "")
                    drafts = [reply_of(c["raw"]) for c in calls]
                    if len(calls) == 1:
                        if drafts[0] is None:
                            drop("a tool, not a reply")
                            continue
                        if not went_out_as_written(drafts[0], final):
                            drop("Luma changed or added to it")
                            continue
                        row = {"this_turn": calls[0]["this_turn"], "recent": calls[0]["recent"], "raw": calls[0]["raw"], "kind": kind}
                        keep.write(json.dumps(row, ensure_ascii=False) + "\n")
                        counts["kept"] += 1
                    elif drafts[0] is not None and drafts[-1] is not None and went_out_as_written(drafts[-1], final) \
                            and not went_out_as_written(drafts[0], final):
                        pairs.write(json.dumps({"this_turn": calls[0]["this_turn"], "recent": calls[0]["recent"], "sent_back": calls[0]["raw"],
                                                "went_out": calls[-1]["raw"], "kind": kind}, ensure_ascii=False) + "\n")
                        counts["pairs"] += 1
                    else:
                        drop("asked more than once")
                    keep.flush()
                    pairs.flush()
            finally:
                s.close()
    finally:
        keep.close()
        pairs.close()
        counts["minutes"] = round((time.time() - started) / 60, 1)
        (out / "counts.json").write_text(json.dumps(counts, indent=2))
        print(json.dumps(counts, indent=2), flush=True)
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--people", type=int, default=40, help="made-up people for each shard")
    ap.add_argument("--shard", default="0/1", help="this shard / how many shards")
    ap.add_argument("--minutes", type=float, default=300)
    ap.add_argument("--seed", type=int, default=29)   # not the crowd's seed: other people than the crowd run met
    ap.add_argument("--out", default="out/harvest")
    args = ap.parse_args()
    with mock.patch("socket.getaddrinfo", side_effect=OSError("no network while harvesting")):
        run(args)


if __name__ == "__main__":
    main()
