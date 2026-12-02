"""A page to do the blind listen on: the fifty pairs (the same line said flat and said the way the moment asks), one at
a time, A then B, pick the one that sounds more like someone who's with you. Which one was toned isn't shown until all
fifty are answered; then the page counts the same way `voice_audition.py tally` does.

    python scripts/pairs_page.py --pairs ../demo/voices/pairs --out out/pairs-page

It writes `index.html` and copies the recordings beside it as `audio/pair-NN.mp3`. The page asks nothing of the
network but its two fonts. Needs ffmpeg, to find where A ends and B starts in each recording."""
from __future__ import annotations

import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import voice_audition  # noqa: E402

PAGE = HERE / "pairs_page.html"
QUIET = re.compile(r"silence_(start|end): (-?[\d.]+)")
LENGTH = re.compile(r"Duration: (\d+):(\d+):([\d.]+)")


def halves(heard: str) -> tuple[float, float]:
    """Where A ends and B starts, from what ffmpeg's silencedetect printed: the longest quiet stretch that isn't the
    start or the end of the recording."""
    m = LENGTH.search(heard)
    total = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else None
    quiet, start = [], None
    for kind, at in QUIET.findall(heard):
        if kind == "start":
            start = float(at)
        elif start is not None:
            quiet.append((start, float(at)))
            start = None
    inside = [(a, b) for a, b in quiet if a > 0.3 and (total is None or b < total - 0.3)]
    if not inside:
        raise ValueError("no gap between A and B was found")
    a, b = max(inside, key=lambda q: q[1] - q[0])
    return round(a, 2), round(b, 2)


def listen(path: Path) -> tuple[float, float]:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "silencedetect=noise=-45dB:d=1.0",
                          "-f", "null", "-"], capture_output=True, text=True, check=False)
    return halves(out.stderr)


def hidden(toned: dict) -> str:
    """The key as the page carries it: not readable at a glance in the page's source. It isn't a secret; the listener
    is the owner, and the point is only that nothing on the screen says which is which."""
    letters = "".join(toned[name] for name in sorted(toned))
    return base64.b64encode(letters[::-1].encode()).decode()


def data(pairs_dir: Path, gaps=listen) -> dict:
    key = json.loads((pairs_dir / "KEY.json").read_text())["toned"]
    lines = voice_audition.PAIRS
    if sorted(key) != [f"{i:02d}" for i in range(1, len(lines) + 1)]:
        raise ValueError("the key doesn't name the same pairs as the lines")
    rows = []
    for i, (mood, text) in enumerate(lines, 1):
        name = f"{i:02d}"
        a_end, b_start = gaps(pairs_dir / f"pair-{name}.mp3")
        rows.append({"n": name, "mood": mood, "text": text, "src": f"audio/pair-{name}.mp3", "a_end": a_end, "b_start": b_start})
    return {"pairs": rows, "k": hidden(key), "bar": voice_audition.BAR}


def page(d: dict) -> str:
    return PAGE.read_text().replace("__DATA__", json.dumps(d, ensure_ascii=False).replace("<", "\\u003c"))


def build(pairs_dir: Path, out: Path) -> Path:
    d = data(pairs_dir)
    (out / "audio").mkdir(parents=True, exist_ok=True)
    for row in d["pairs"]:
        shutil.copyfile(pairs_dir / f"pair-{row['n']}.mp3", out / row["src"])
    (out / "index.html").write_text(page(d))
    return out / "index.html"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pairs", default=str(HERE.parent.parent / "demo" / "voices" / "pairs"))
    ap.add_argument("--out", default="out/pairs-page")
    args = ap.parse_args()
    print(build(Path(args.pairs), Path(args.out)))


if __name__ == "__main__":
    main()
