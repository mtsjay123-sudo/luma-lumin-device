"""Plan A's sound for a real "Hey Luma" (docs/WAKE_WORD_PLAN.md, step 3): nothing borrowed.

    python scripts/wake_data.py --out out/wake --positives 2000 --lookalikes 1000 --talk 4000
    python scripts/wake_data.py check out/wake        # the set measured: counts, lengths, silence, clipping

Every clip is said by Luma's own voices (the classic voice's set, Apache-2.0), at several speeds and loudnesses, then
put in a room and in noise that are both made here in code: no recording, impulse response or noise file from anywhere
else, so a model trained on it inherits no one's license. Three kinds of clip:

- the phrase: "hey luma", "yo luma";
- look-alikes, said on purpose ("hey lumen", "illuminate", "a llama", ...), which the model must stay asleep for;
- ordinary talk, from Luma's own text (the dev half of the best-friend packs and its everyday talk; never a held-out
  line, never a line with the name in it).

Writes 16 kHz WAVs and `manifest.jsonl` (file, label, text, voice, speed, room, noise, snr). The same seed makes the
same set. What this can't make is real television, real music and real strangers: Plan A's known weak spot, which is
why the wake is two stages (luma.audio.wake). Nothing has been trained from it."""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

RATE = 16000
PHRASES = ["hey luma", "yo luma"]
# Said on purpose so the model learns to stay asleep. "Hey Luna" isn't here: it differs by one sound, and it's
# reported by the test, not trained against (the plan).
LOOKALIKES = ["hey lumen", "illuminate", "aluminum", "a room", "volume up", "hey mama", "a llama", "hey lou", "hello ma",
              "the looming", "hey lucas", "hey louisa", "hey you", "hello there", "hey human", "a rumor", "hey laura",
              "blooming", "hey lima", "the lunar", "hey momma", "halloumi", "yo llama", "yo mama", "you know what"]
VOICES = ["af_heart", "af_bella", "af_nicole", "af_sarah", "af_sky", "am_adam", "am_michael", "am_fenrir", "am_puck",
          "bf_emma", "bf_isabella", "bm_george", "bm_lewis"]
SPEEDS = [0.8, 0.9, 1.0, 1.1, 1.2]
NAME = re.compile(r"\b(?:luma|luna|lumo|looma|lumen|loomer)\b", re.I)


def talk(n, seed):
    """Ordinary things people say, from Luma's own text: the dev half only (the held-out half is never learned from)."""
    from luma.agent import friendtalk
    half = n // 2
    lines = [row["said"] for row in friendtalk.scenarios(n=half * 2, seed=seed, only="dev")][:half]
    lines += [row["said"] for row in friendtalk.ordinary(n=(n - len(lines)) * 2, seed=seed, only="dev")][:n - len(lines)]
    return [line for line in lines if not NAME.search(line) and 2 <= len(line) <= 160]


def resample(samples, rate, target=RATE):
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    if rate == target or not len(samples):
        return samples
    n = int(round(len(samples) * target / rate))
    return np.interp(np.linspace(0, len(samples) - 1, n), np.arange(len(samples)), samples).astype(np.float32)


def room(rng, rate=RATE):
    """A room made in code: a direct sound, then a tail of noise that dies away (RT60 between 0.15 and 0.9 s)."""
    rt60 = rng.uniform(0.15, 0.9)
    n = int(rate * rt60)
    tail = rng.standard_normal(n).astype(np.float32) * np.exp(-6.9 * np.arange(n) / n).astype(np.float32)
    tail[0] = 1.0
    tail[1:] *= rng.uniform(0.05, 0.35)
    return tail / np.sqrt(np.sum(tail ** 2)), round(float(rt60), 2)


def noise(kind, n, rng, rate=RATE):
    """Noise made in code: white, pink (a fan), brown (rain, a dishwasher), a mains hum, or a babble of tones."""
    if kind == "white":
        out = rng.standard_normal(n)
    elif kind in ("pink", "brown"):
        spectrum = np.fft.rfft(rng.standard_normal(n))
        f = np.maximum(np.fft.rfftfreq(n, 1 / rate), 1.0)
        out = np.fft.irfft(spectrum / (np.sqrt(f) if kind == "pink" else f), n)
    elif kind == "hum":
        t = np.arange(n) / rate
        base = rng.choice([50.0, 60.0])
        out = sum(np.sin(2 * np.pi * base * k * t + rng.uniform(0, 6.28)) / k for k in (1, 2, 3, 5)) + 0.05 * rng.standard_normal(n)
    else:  # "babble": many wandering tones in the range of voices, no words in it
        t = np.arange(n) / rate
        out = np.zeros(n)
        for _ in range(12):
            f0 = rng.uniform(110, 320)
            wobble = 1 + 0.04 * np.sin(2 * np.pi * rng.uniform(0.5, 4) * t + rng.uniform(0, 6.28))
            env = np.clip(np.sin(2 * np.pi * rng.uniform(1.5, 5) * t + rng.uniform(0, 6.28)), 0, None)
            out += env * np.sin(2 * np.pi * f0 * wobble * t)
    out = np.asarray(out, dtype=np.float32)
    return out / (np.sqrt(np.mean(out ** 2)) + 1e-9)


NOISES = ["none", "white", "pink", "brown", "hum", "babble"]


def place(clean, rng):
    """One clean clip put in a made-up room, at a loudness, in made-up noise. Returns the sound and what was done."""
    clean = np.asarray(clean, dtype=np.float32)
    what = {"room": 0.0, "noise": "none", "snr": None}
    if rng.random() < 0.7:
        ir, rt60 = room(rng)
        clean = np.convolve(clean, ir)[:len(clean) + len(ir) // 2].astype(np.float32)
        what["room"] = rt60
    lead, trail = int(RATE * rng.uniform(0.1, 0.6)), int(RATE * rng.uniform(0.1, 0.4))
    clean = np.concatenate([np.zeros(lead, np.float32), clean, np.zeros(trail, np.float32)])
    level = np.sqrt(np.mean(clean[clean != 0] ** 2)) if np.any(clean) else 1.0
    clean = clean / (level + 1e-9) * (10 ** (rng.uniform(-32, -14) / 20))       # near and far
    kind = NOISES[int(rng.integers(len(NOISES)))]
    if kind != "none":
        snr = float(rng.uniform(0, 25))
        speech = np.sqrt(np.mean(clean ** 2)) + 1e-9
        clean = clean + noise(kind, len(clean), rng) * speech / (10 ** (snr / 20))
        what.update(noise=kind, snr=round(snr, 1))
    # Speech peaks far above its average level, so a near, loud clip would hit the ceiling and be flattened (the first
    # set made with the real voices: 170 of 1,247 clips). A clip that would is turned down whole instead, noise and all.
    peak = float(np.max(np.abs(clean))) if len(clean) else 0.0
    if peak > 0.98:
        clean = clean * (0.98 / peak)
    return clean.astype(np.float32), what


def write(path, samples):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(RATE)
        f.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def classic():
    """Luma's classic voice set: say(text, voice, speed) -> (samples, rate)."""
    from luma.audio import tts
    engine = tts._get_kokoro()

    def say(text, voice, speed):
        return engine.create(text, voice=voice, speed=speed, lang="en-us")
    return say


def make(out, say, positives, lookalikes, talk_lines, seed=20261208, voices=VOICES):
    """Write the set. `say` is the voice; in tests a stand-in."""
    out = Path(out)
    rnd = random.Random(seed)
    rng = np.random.default_rng(seed)
    jobs = [("wake", rnd.choice(PHRASES)) for _ in range(positives)]
    jobs += [("lookalike", rnd.choice(LOOKALIKES)) for _ in range(lookalikes)]
    jobs += [("talk", line) for line in talk(talk_lines, seed)] if talk_lines else []
    counts = {}
    rows = []
    for label, text in jobs:
        folder = out / label
        folder.mkdir(parents=True, exist_ok=True)
        voice, speed = rnd.choice(voices), rnd.choice(SPEEDS)
        try:
            samples, rate = say(text, voice, speed)
        except Exception as error:                     # one line a voice can't say doesn't stop the set
            rows.append({"label": label, "text": text, "voice": voice, "failed": type(error).__name__})
            continue
        sound, what = place(resample(samples, rate), rng)
        counts[label] = counts.get(label, 0) + 1
        name = f"{label}/{counts[label]:06d}.wav"
        write(out / name, sound)
        rows.append({"file": name, "label": label, "text": text, "voice": voice, "speed": speed, "seconds": round(len(sound) / RATE, 2), **what})
    with open(out / "manifest.jsonl", "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    return {"written": counts, "failed": sum(1 for r in rows if "failed" in r),
            "hours": round(sum(r.get("seconds", 0) for r in rows) / 3600, 2)}


def check(out):
    """A set, measured: for each kind how many clips, how long, how loud, and how many are silence or clipped. A set
    with a silent or a clipped clip in it, or no phrase at all, isn't one to train on."""
    out = Path(out)
    rows = [json.loads(line) for line in open(out / "manifest.jsonl")]
    made = [r for r in rows if "file" in r]
    kinds = {}
    for label in sorted({r["label"] for r in made}):
        rs = [r for r in made if r["label"] == label]
        peaks, levels = [], []
        for r in rs:
            with wave.open(str(out / r["file"])) as f:
                sound = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32) / 32768
            peaks.append(float(np.abs(sound).max()) if len(sound) else 0.0)
            levels.append(float(np.sqrt(np.mean(sound ** 2))) if len(sound) else 0.0)
        seconds = sorted(r["seconds"] for r in rs)
        kinds[label] = {"clips": len(rs), "minutes": round(sum(seconds) / 60, 1), "shortest": seconds[0], "middle": seconds[len(seconds) // 2],
                        "longest": seconds[-1], "silent": sum(1 for level in levels if level < 0.001),
                        "clipped": sum(1 for peak in peaks if peak >= 0.999), "voices": len({r["voice"] for r in rs})}
    return {"kinds": kinds, "failed": len(rows) - len(made), "in_a_room": sum(1 for r in made if r["room"]),
            "in_noise": sum(1 for r in made if r["noise"] != "none"),
            "ok": bool(kinds.get("wake", {}).get("clips")) and not any(k["silent"] or k["clipped"] for k in kinds.values())}


def table(got):
    lines = ["| kind | clips | minutes | shortest s | middle s | longest s | voices | silent | clipped |", "|---|---|---|---|---|---|---|---|---|"]
    for label, k in got["kinds"].items():
        lines.append(f"| {label} | {k['clips']} | {k['minutes']} | {k['shortest']} | {k['middle']} | {k['longest']} | {k['voices']} | {k['silent']} | {k['clipped']} |")
    total = sum(k["clips"] for k in got["kinds"].values())
    lines += ["", f"in a room: {got['in_a_room']} of {total} · in noise: {got['in_noise']} of {total} · lines a voice couldn't say: {got['failed']}"]
    return "\n".join(lines)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "check":
        got = check(sys.argv[2])
        print(table(got))
        sys.exit(0 if got["ok"] else 1)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--positives", type=int, default=2000)
    ap.add_argument("--lookalikes", type=int, default=1000)
    ap.add_argument("--talk", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=20261208)
    args = ap.parse_args()
    print(json.dumps(make(args.out, classic(), args.positives, args.lookalikes, args.talk, args.seed)))


if __name__ == "__main__":
    main()
