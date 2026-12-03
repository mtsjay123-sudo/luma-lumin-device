"""A person's voice for Luma, with that person's yes (the owner, Dec 3: "I will have somebody speak and we will use them").

The new voice (Chatterbox-Turbo, MIT) can learn a voice from a short clean recording. This is the door a real person's
recording comes in by, and the three things that have to be true before Luma speaks with it:

1. The recording is good enough to learn from (`check`): long enough, not clipped, not too quiet, a quiet room.
2. The person has agreed, in writing, to exactly this use (`CONSENT`), and the agreement is kept beside the recording
   with the recording's own fingerprint. No agreement, a different recording, or a changed agreement: no voice.
3. They can take it back. `remove` deletes the recording, the agreement and everything learned from it.

Luma with a person's voice is still Luma. It never says it's that person, and rule 1 doesn't move: a presence, not a
person. Nothing here leaves the home."""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import time
import wave
from array import array
from pathlib import Path

CONSENT_VERSION = 1
# What the person agrees to. Read it to them; they keep a copy. Change a word and the version goes up, and everyone is
# asked again.
CONSENT = ("I agree that this recording of my voice may be used to make the voice Luma speaks with, in Luma's products and "
           "in showing them. Luma will never say it is me, and my voice will not be used to make it seem I said something "
           "as myself. I can take this back at any time, and my recording and anything made from it will be deleted from "
           "then on.")
# What to read: about a minute, the way they'd talk to a friend. Written for this; none of it is from a test.
SCRIPT = [
    "Hey, it's me. I'm really glad you're here.",
    "So tell me everything. How was your day? Take your time, I've got all evening.",
    "Oh no. That sounds like a lot. I'm sorry it went that way.",
    "Wait, you got it? You actually got it! I knew you would.",
    "Okay. Timer's set for twelve minutes, and I've added milk and eggs to the list.",
    "Hmm. I'm not sure about that one. Can I think out loud for a second?",
    "It's raining a little, about fifty degrees, so maybe bring the blue jacket.",
    "I'm right here. You don't have to say anything yet.",
    "Goodnight. Sleep well, and I'll be here in the morning.",
]
LEAST_SECONDS = 20.0
BEST_SECONDS = 60.0
LEAST_RATE = 16000
CLIPPED_MOST = 0.001        # share of samples at full scale
QUIET, LOUD = -35.0, -10.0  # how loud the speech is, in dB below full scale
ROOM_MOST = -45.0           # the quietest tenth of the recording: the room itself


def folder() -> Path:
    from luma.audio.natural import _home
    return _home() / "donor"


def _wav(path: Path, work: Path) -> Path:
    """The recording as a WAV file. A phone's .m4a or .mp3 goes through ffmpeg when it's there."""
    path = Path(path)
    if path.suffix.lower() == ".wav":
        return path
    if not shutil.which("ffmpeg"):
        raise ValueError("That isn't a WAV file, and ffmpeg isn't here to turn it into one.")
    out = work / "recording.wav"
    work.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(path), "-ac", "1", str(out)], capture_output=True, text=True, check=False)
    if done.returncode or not out.exists():
        raise ValueError("That recording couldn't be read.")
    return out


def _db(value: float) -> float:
    return -120.0 if value <= 0 else 20 * math.log10(value)


def check(path) -> dict:
    """Is this recording good enough to learn a voice from? Returns what was measured and, in plain words, anything to
    fix. It reads the sound and nothing else: not who it is, not what was said."""
    path = Path(path)
    try:
        with wave.open(str(path)) as clip:
            rate, channels, width, frames = clip.getframerate(), clip.getnchannels(), clip.getsampwidth(), clip.getnframes()
            raw = clip.readframes(frames)
    except (OSError, EOFError, wave.Error):
        raise ValueError("That recording couldn't be read as a WAV file.")
    if width != 2:
        raise ValueError("Save the recording as 16-bit WAV (most recorders' default).")
    samples = array("h")
    samples.frombytes(raw[:len(raw) - len(raw) % 2])
    if channels > 1:
        samples = array("h", (int(sum(samples[i:i + channels]) / channels) for i in range(0, len(samples) - channels + 1, channels)))
    seconds = len(samples) / float(rate or 1)
    window = max(1, int(rate * 0.05))
    levels = []
    for i in range(0, len(samples) - window + 1, window):
        chunk = samples[i:i + window]
        levels.append(math.sqrt(sum(s * s for s in chunk) / len(chunk)) / 32768.0)
    levels.sort()
    room = _db(sum(levels[:max(1, len(levels) // 10)]) / max(1, len(levels) // 10)) if levels else -120.0
    voiced = levels[len(levels) // 2:] or [0.0]
    speech = _db(math.sqrt(sum(v * v for v in voiced) / len(voiced)))
    clipped = sum(1 for s in samples if abs(s) >= 32700) / float(len(samples) or 1)
    fix = []
    if seconds < LEAST_SECONDS:
        fix.append(f"It's {seconds:.0f} seconds. Read the whole script: at least {LEAST_SECONDS:.0f} seconds, about a minute is best.")
    if rate < LEAST_RATE:
        fix.append("It was recorded at too low a quality. Use the phone's voice recorder on its best setting.")
    if clipped > CLIPPED_MOST:
        fix.append("It's too loud in places and the sound breaks up. Hold the phone a little further away.")
    if speech < QUIET:
        fix.append("It's very quiet. Hold the phone closer, about a hand's width from the mouth.")
    elif speech > LOUD and clipped <= CLIPPED_MOST:
        fix.append("It's very loud. Hold the phone a little further away.")
    if room > ROOM_MOST:
        fix.append("There's sound in the room (a fan, a road, music). Record somewhere quiet, with soft things around.")
    return {"seconds": round(seconds, 1), "rate": rate, "channels": channels, "speech_db": round(speech, 1), "room_db": round(room, 1),
            "clipped": round(clipped, 5), "good": not fix, "fix": fix, "best": seconds >= BEST_SECONDS}


def fingerprint(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def agreement(name, agreed_on, how="in writing") -> dict:
    """The record of a person's yes, to fill in with them. `agreed` is theirs to set to true, not ours."""
    return {"version": CONSENT_VERSION, "words": CONSENT, "name": " ".join(str(name or "").split()), "agreed": False,
            "agreed_on": str(agreed_on or ""), "how": how}


def _agreed(record) -> bool:
    return bool(isinstance(record, dict) and record.get("agreed") is True and record.get("version") == CONSENT_VERSION
                and record.get("words") == CONSENT and str(record.get("name") or "").strip() and str(record.get("agreed_on") or "").strip())


def install(recording, consent_file, where=None) -> dict:
    """Bring a person's voice in. Refused unless the recording is good enough and their agreement is whole."""
    where = Path(where) if where else folder()
    try:
        record = json.loads(Path(consent_file).read_text())
    except (OSError, ValueError):
        raise ValueError("The agreement file couldn't be read.")
    if not _agreed(record):
        raise ValueError("Their agreement isn't complete: their name, the day, these exact words, and \"agreed\": true, set with them.")
    source = _wav(Path(recording), where / "work")
    measured = check(source)
    if not measured["good"]:
        raise ValueError("The recording needs another take. " + " ".join(measured["fix"]))
    where.mkdir(parents=True, exist_ok=True)
    kept = where / "voice.wav"
    if source.resolve() != kept.resolve():
        shutil.copyfile(source, kept)
    shutil.rmtree(where / "work", ignore_errors=True)
    (where / "consent.json").write_text(json.dumps({**record, "recording": fingerprint(kept), "installed": time.strftime("%Y-%m-%d")}, indent=2))
    return {"voice": str(kept), **measured}


def reference(where=None):
    """The recording Luma's voice learns from, only while the agreement beside it is whole and is about this very
    recording. Otherwise None, and Luma speaks in the voice it had."""
    where = Path(where) if where else folder()
    kept, consent = where / "voice.wav", where / "consent.json"
    try:
        record = json.loads(consent.read_text())
        if _agreed(record) and record.get("recording") == fingerprint(kept):
            return kept
    except (OSError, ValueError):
        pass
    return None


def status(where=None) -> dict:
    where = Path(where) if where else folder()
    kept = reference(where)
    try:
        record = json.loads((where / "consent.json").read_text())
    except (OSError, ValueError):
        record = {}
    return {"in_use": bool(kept), "name": record.get("name") if kept else None, "agreed_on": record.get("agreed_on") if kept else None,
            "recording_here": (where / "voice.wav").exists(), "agreement_here": (where / "consent.json").exists()}


def remove(where=None) -> bool:
    """They've taken it back, or the owner has. The recording, the agreement and everything in the folder: gone."""
    where = Path(where) if where else folder()
    had = where.exists()
    shutil.rmtree(where, ignore_errors=True)
    return had
