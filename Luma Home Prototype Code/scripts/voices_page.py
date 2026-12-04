"""A page to choose a voice on by ear: the same eight lines in today's voice and the four made in code (tts.MIXES), as
A to E in a shuffled order that stays the same from build to build. One line at a time, hear all five, pick one; then
one last question (which would Luma speak in from tomorrow); which was which is shown only after everything is answered.

    python scripts/voices_page.py ../demo/voices out/voices-page

It writes `index.html` and `audio/<letter>-<line>.mp3` (forty clips). Needs ffmpeg and ffprobe: each voice's recording
of the eight lines is cut at the quiet stretches between lines. The page asks nothing of the network but its two fonts."""
import base64
import json
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOICES = {
    "today": {"file": "kokoro", "name": "The classic voice", "made": "what the lamp speaks in today"},
    "ember": {"file": "mix-ember", "name": "Ember", "made": "60% the classic voice, 40% Bella"},
    "tide": {"file": "mix-tide", "name": "Tide", "made": "50% the classic voice, 30% Nicole, 20% Aoede"},
    "hearth": {"file": "mix-hearth", "name": "Hearth", "made": "55% the classic voice, 25% Sarah, 20% Emma"},
    "dusk": {"file": "mix-dusk", "name": "Dusk", "made": "60% the classic voice, 40% Fenrir"},
}
LINE = re.compile(r"- \*\*(\w+)\*\* \(([\d.]+) s\): (.+)")
QUIET = re.compile(r"silence_(start|end): (-?[\d.]+)")


def lines(md: Path):
    return [(m.group(1), float(m.group(2)), m.group(3).strip()) for m in map(LINE.match, md.read_text().splitlines()) if m]


def cuts(mp3: Path, lengths):
    """Where each line starts and ends: the quiet stretches between lines are longer than any pause inside one (the
    audition leaves 0.8 s after a line's own last pause), so there are exactly seven of them among eight lines."""
    heard = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp3), "-af", "silencedetect=noise=-45dB:d=0.9", "-f", "null", "-"],
                           capture_output=True, text=True, check=False).stderr
    quiet, start = [], None
    for kind, at in QUIET.findall(heard):
        if kind == "start":
            start = float(at)
        elif start is not None:
            quiet.append((start, float(at)))
            start = None
    total = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                                 capture_output=True, text=True, check=False).stdout or 0)
    between = [q for q in quiet if q[0] > 0.3 and q[1] < total - 0.3]
    if len(between) != len(lengths) - 1:
        raise SystemExit(f"{mp3.name}: {len(between)} quiet stretches between lines, not {len(lengths) - 1}")
    starts = [0.0] + [q[1] - 0.12 for q in between]
    after = [q for q in quiet if q[1] >= total - 0.3 and q[0] > 0.3]
    ends = [q[0] + 0.25 for q in between] + [min(total, after[0][0] + 0.25) if after else total]
    return list(zip(starts, ends))


def shuffled():
    """Which voice is A, B, C, D and E: shuffled once, the same in every build, so a rebuild never moves a letter
    someone has already picked."""
    order = sorted(VOICES)
    random.Random("luma voice mixes, dec 4").shuffle(order)
    return order


def hidden(order) -> str:
    """The key as the page carries it: not readable at a glance in the page's source. It isn't a secret; the listener
    is the owner, and the point is only that nothing on the screen says which is which."""
    return base64.b64encode(",".join(order)[::-1].encode()).decode()


def main(voices_dir: Path, out: Path):
    order = shuffled()
    (out / "audio").mkdir(parents=True, exist_ok=True)
    said = None
    for letter, voice in zip("abcde", order):
        stem = VOICES[voice]["file"]
        told = lines(voices_dir / f"{stem}.md")
        if len(told) != 8:
            raise SystemExit(f"{stem}.md: {len(told)} lines, not 8")
        said = said or told
        if [t[2] for t in told] != [t[2] for t in said]:
            raise SystemExit(f"{stem}: not the same eight lines")
        for i, (a, b) in enumerate(cuts(voices_dir / f"{stem}.mp3", [t[1] for t in told])):
            clip = out / "audio" / f"{letter}-{i + 1}.mp3"
            done = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(voices_dir / f"{stem}.mp3"),
                                   "-af", "afade=t=in:d=0.03", "-codec:a", "libmp3lame", "-q:a", "3", str(clip)], capture_output=True, text=True, check=False)
            if done.returncode or not clip.exists():
                raise SystemExit(f"{clip.name}: {done.stderr[:200]}")
            print(f"{letter}-{i + 1}  {told[i][0]:13s} {a:6.2f} to {b:6.2f}  ({b - a:.1f}s; the notes say {told[i][1]:.1f}s)")
    data = {"lines": [{"mood": t[0], "text": t[2]} for t in said],
            "voices": {k: {"name": v["name"], "made": v["made"]} for k, v in VOICES.items()},
            "k": hidden(order)}
    page = (HERE / "voices_page.html").read_text().replace("/*DATA*/", json.dumps(data).replace("<", "\\u003c"))
    (out / "index.html").write_text(page)
    print("wrote", out / "index.html", "and", len(list((out / "audio").glob("*.mp3"))), "clips")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
