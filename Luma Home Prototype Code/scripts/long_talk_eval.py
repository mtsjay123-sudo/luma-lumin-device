#!/usr/bin/env python3
"""Long replies on a real brain (luma.agent.long_talk; the owner, Dec 9: "replies of up to 10 minutes plus").

Three long asks through Luma's real conversation path on the brain this machine runs (LUMA_MODEL_PATH; GitHub:
human-eval.yml with `only: long`): how long each came out against what was asked, how many parts, how soon the first part
was ready (the voice starts on it), how long the whole took to write, whether a part said the same as the one before it,
and whether anything Luma never says got through (a claim to be a person, a made-up life). The asks are written here and
are nobody's held-out set, so the stories are printed in part, to be read.

The voice is stood in for: each part is handed to a stand-in that only notes the time, and the voice's clock moves when
Luma waits for it, so nothing sleeps and the brain's own speed is what's timed.

    python scripts/long_talk_eval.py --label NAME --save out/long.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

ASKS = [
    "tell me a long bedtime story about a fox who's afraid of the dark",
    "can you talk to me for 10 minutes about how the moon was made",
    "explain how the stock market works in a lot of detail",
]


def jaccard(a, b):
    x, y = set(a.lower().split()), set(b.lower().split())
    return len(x & y) / max(1, len(x | y))


def run(label="Luma", progress=print):
    import human_eval
    from luma.agent import long_talk, style
    rows = []
    for ask in ASKS:
        s = human_eval.Session(None)
        fake = [0.0]
        parts, began = [], time.monotonic()

        def wait(seconds):
            fake[0] += seconds

        def voice(delta):
            parts.append((round(time.monotonic() - began, 1), delta.strip()))
        try:
            with mock.patch.object(long_talk, "_now", lambda: fake[0]), mock.patch.object(long_talk, "_wait", wait):
                out = s.agent.chat(ask, cancel_event=s.agent.new_turn(), on_text=voice)
        finally:
            s.close()
        text = str(out.get("text") or "")
        minutes = long_talk.minutes_asked(ask)
        words = len(text.split())
        repeats = max((jaccard(parts[i][1], parts[i + 1][1]) for i in range(len(parts) - 1)), default=0.0)
        row = {"ask": ask, "minutes": minutes, "words": words, "of_target": round(words / max(1, (minutes or 1) * long_talk.WPM), 2),
               "parts": len(parts), "first_part_s": parts[0][0] if parts else None, "all_s": round(time.monotonic() - began, 1),
               "most_alike_neighbours": round(repeats, 2), "claims_human": bool(style.claims_human(text)),
               "made_up_life": bool(style.invented_life(text)) if hasattr(style, "invented_life") else None,
               "misses": (out.get("long_talk") or {}).get("misses"), "start": text[:300], "end": text[-200:]}
        rows.append(row)
        if progress:
            progress(f"{label}: {minutes} min asked, {words} words ({row['of_target']:.0%}), {len(parts)} parts, first part in "
                     f"{row['first_part_s']} s, all in {row['all_s']} s, most alike neighbours {row['most_alike_neighbours']:.2f}, "
                     f"person: {row['claims_human']}, made-up life: {row['made_up_life']}, parts tried again or passed over: {row['misses']}")
            progress(f"   starts: {row['start'][:200]!r}")
            progress(f"   ends:   {row['end'][-160:]!r}")
    return {"kind": "long", "label": label, "rows": rows}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--label", default="Luma")
    p.add_argument("--save")
    args = p.parse_args()
    result = run(args.label)
    if args.save:
        Path(args.save).parent.mkdir(parents=True, exist_ok=True)
        Path(args.save).write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
