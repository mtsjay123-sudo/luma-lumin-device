"""A page to choose a voice on by ear: the same eight lines in today's voice and the four made in code (tts.MIXES), as
A to E in a shuffled order that stays the same from build to build. One line at a time, hear all five, pick one; then
one last question (which would Luma speak in from tomorrow); which was which is shown only after everything is answered.

    python scripts/voices_page.py ../demo/voices out/voices-page            (the five; add `mac` for Dusk against the voice a Mac speaks in)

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
    "turbo": {"file": "chatterbox-turbo", "name": "The Mac's voice", "made": "what Luma speaks in on a Mac today, and the one you picked"},
    # the same voice, three ways of ending a line (voice_audition.ENDS_LINES)
    "cut": {"file": "chatterbox-turbo-cut", "name": "As it is today", "made": "each piece said on its own"},
    "told": {"file": "chatterbox-turbo-ends", "name": "Told how it ends", "made": "a comma where the sentence goes on, a full stop where it ends"},
    "whole": {"file": "chatterbox-turbo-whole", "name": "Said whole", "made": "each sentence in one go"},
    # that voice, learning a male voice made in code (voice_audition.MALE)
    "male-a": {"file": "chatterbox-turbo-male-a", "name": "Male, first", "made": "learned from Michael"},
    "male-b": {"file": "chatterbox-turbo-male-b", "name": "Male, second", "made": "learned from half Fenrir, half Michael"},
    "male-c": {"file": "chatterbox-turbo-male-c", "name": "Male, third", "made": "learned from Puck"},
}
# The pages: which voices are on each, what it's called and what it says at the top. "base" is the voice the count at
# the end is told against. Each page's letters are shuffled once and never move.
PAGES = {
    "mixes": {"voices": ["today", "ember", "tide", "hearth", "dusk"], "title": "Luma Voice Mixes", "head": "Five voices. Which one is Luma?",
              "lead": "Eight lines, each said in five voices. One of the five is Luma's classic voice, the one the lamp speaks in today. The other four were "
                      "made in code by blending voices together, so each belongs to no one. Which is which is shown only after you've answered everything.",
              "base": "today", "base_words": "the classic voice", "seed": "luma voice mixes, dec 4", "keep": "luma-mixes"},
    "mac": {"voices": ["dusk", "turbo"], "title": "Dusk or the New Voice", "head": "Two voices. Which one is Luma?",
            "lead": "Eight lines, each said in two voices. One is Dusk, the voice you picked for the lamp. The other is the voice Luma speaks in on a Mac "
                    "today. Which is which is shown only after you've answered everything.",
            "base": "turbo", "base_words": "the voice a Mac speaks in today", "seed": "dusk or the new voice, dec 4", "keep": "luma-mac-voice"},
    "ends": {"voices": ["cut", "told", "whole"], "title": "How a Line Ends", "head": "Three ways to end a line. Which one lands?",
             "lead": "Eight lines in the voice you picked, each said three ways. One is how Luma says it today. The other two change only how the "
                     "voice is told a line ends, so listen to the ends: does it sound finished when it's finished, and still going when it isn't? "
                     "Which is which is shown only after you've answered everything.",
             "base": "cut", "base_words": "the way it's said today", "seed": "how a line ends, dec 4", "keep": "luma-line-ends"},
    "male": {"voices": ["male-a", "male-b", "male-c"], "title": "A Male Voice for Luma", "head": "Three male voices. Is one of them Luma?",
             "lead": "Eight lines, each said in three male voices. Each is the voice you picked, taught a male voice that was made in code, so none "
                     "of them is a real person. If none is right, say so on the last question: a minute of a real man's voice would do better.",
             "base": "male-a", "base_words": "the first male voice", "seed": "a male voice for luma, dec 4", "keep": "luma-male-voice"},
}
LINE = re.compile(r"- \*\*(\w+)\*\* \(([\d.]+) s\): (.+)")
QUIET = re.compile(r"silence_(start|end): (-?[\d.]+)")


def lines(md: Path):
    # "[laugh]" is a sound the newer voice makes where the classic voice can't: the words are the same line
    return [(m.group(1), float(m.group(2)), re.sub(r"\s*\[[a-z ]+\]", "", m.group(3)).strip()) for m in map(LINE.match, md.read_text().splitlines()) if m]


GAP = 0.8      # the quiet the audition leaves after each line (voice_audition.py), on top of the line's own last pause


def same_words(text):
    """The words of a line with its punctuation set aside: two ways of ending a line are still the same line."""
    return re.sub(r"[^a-z0-9']+", " ", text.lower()).strip()


def cuts(mp3: Path, lengths):
    """Where each line starts and ends. The notes say how long each line is, so the next line is looked for where
    this one should end: the quiet stretch that ends nearest there is the gap between them. (Counting quiet stretches
    isn't enough: one voice takes a long breath in the middle of a line.)"""
    heard = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp3), "-af", "silencedetect=noise=-45dB:d=0.5", "-f", "null", "-"],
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
    out, begins = [], 0.0
    for i, length in enumerate(lengths):
        last = i == len(lengths) - 1
        due = begins + length + GAP                                   # where the next line should start
        near = [q for q in quiet if abs(q[1] - due) < 1.0 and q[0] > begins + 0.3 and (last or q[1] < total - 0.3)]
        if last:
            after = [q for q in quiet if q[1] >= total - 0.3 and q[0] > begins + 0.3]
            out.append((begins, min(total, after[0][0] + 0.25) if after else total))
            break
        if not near:
            raise SystemExit(f"{mp3.name}: no quiet stretch where line {i + 2} should start ({due:.1f} s)")
        gap = min(near, key=lambda q: abs(q[1] - due))
        out.append((begins, gap[0] + 0.25))
        begins = gap[1] - 0.12
    return out


def shuffled(page="mixes"):
    """Which voice is A, B, C, D and E: shuffled once, the same in every build, so a rebuild never moves a letter
    someone has already picked."""
    order = sorted(PAGES[page]["voices"])
    random.Random(PAGES[page]["seed"]).shuffle(order)
    return order


def hidden(order) -> str:
    """The key as the page carries it: not readable at a glance in the page's source. It isn't a secret; the listener
    is the owner, and the point is only that nothing on the screen says which is which."""
    return base64.b64encode(",".join(order)[::-1].encode()).decode()


def main(voices_dir: Path, out: Path, page="mixes"):
    import html
    spec, order = PAGES[page], shuffled(page)
    (out / "audio").mkdir(parents=True, exist_ok=True)
    said = None
    for letter, voice in zip("abcde", order):
        stem = VOICES[voice]["file"]
        told = lines(voices_dir / f"{stem}.md")
        if len(told) != 8:
            raise SystemExit(f"{stem}.md: {len(told)} lines, not 8")
        said = said or told
        if [same_words(t[2]) for t in told] != [same_words(t[2]) for t in said]:
            raise SystemExit(f"{stem}: not the same eight lines")
        for i, (a, b) in enumerate(cuts(voices_dir / f"{stem}.mp3", [t[1] for t in told])):
            clip = out / "audio" / f"{letter}-{i + 1}.mp3"
            done = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(voices_dir / f"{stem}.mp3"),
                                   "-af", "afade=t=in:d=0.03", "-codec:a", "libmp3lame", "-q:a", "3", str(clip)], capture_output=True, text=True, check=False)
            if done.returncode or not clip.exists():
                raise SystemExit(f"{clip.name}: {done.stderr[:200]}")
            print(f"{letter}-{i + 1}  {told[i][0]:13s} {a:6.2f} to {b:6.2f}  ({b - a:.1f}s; the notes say {told[i][1]:.1f}s)")
    data = {"lines": [{"mood": t[0], "text": t[2]} for t in said],
            "voices": {k: {"name": VOICES[k]["name"], "made": VOICES[k]["made"]} for k in spec["voices"]},
            "k": hidden(order), "order_n": len(order), "base": spec["base"], "base_words": spec["base_words"], "keep": spec["keep"]}
    made = (HERE / "voices_page.html").read_text().replace("/*DATA*/", json.dumps(data).replace("<", "\\u003c"))
    for mark, words in (("/*TITLE*/", spec["title"]), ("/*HEAD*/", spec["head"]), ("/*LEAD*/", spec["lead"])):
        made = made.replace(mark, html.escape(words, quote=False))
    (out / "index.html").write_text(made)
    print("wrote", out / "index.html", "and", len(list((out / "audio").glob("*.mp3"))), "clips")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "mixes")
