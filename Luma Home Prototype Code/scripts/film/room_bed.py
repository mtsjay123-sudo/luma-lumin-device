"""Room tone and a soft music bed for a film, made in code: NAME.tone.wav, NAME.air.wav and NAME.music.wav, 48 kHz
stereo (scripts/film/room.sh sets their levels and mixes them).

    python3 room_bed.py NAME SEED SECONDS [NOTES]

The music is a slow pad over F, D minor, B flat and F, and single soft notes from F pentatonic at NOTES loud (0 leaves
the pad alone: for a film that already has music in it). Nothing here is borrowed: every sound is a sine or noise.
"""
import sys
import wave

import numpy as np

name, seed, dur = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
notes_loud = float(sys.argv[4]) if len(sys.argv) > 4 else 0.33
sr = 48000
n = int(sr * dur)
t = np.arange(n) / sr
rng = np.random.default_rng(seed)


def save(path, x):
    x = np.clip(x, -1, 1)
    w = wave.open(path, "wb")
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes((x.T * 32767).astype("<i2").tobytes())
    w.close()


def wander(depth_db, every):
    k = int(dur / every) + 3
    return 10 ** (np.interp(t, np.arange(k) * every, rng.normal(0, depth_db, k)) / 20)


def brown():
    b = np.cumsum(rng.normal(0, 1, n))
    b -= np.convolve(b, np.ones(4800) / 4800, "same")
    return b / np.abs(b).max()


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


# Room tone: brown noise, the two sides sharing most of it, its level drifting a little. Air: hiss.
common = brown()
tone = np.stack([0.7 * common + 0.3 * brown(), 0.7 * common + 0.3 * brown()]) * wander(1.2, 4.0)
air = np.diff(rng.normal(0, 1, (2, n)), prepend=0, axis=1)
save(name + ".tone.wav", 0.5 * tone)
save(name + ".air.wav", 0.12 * air / np.abs(air).max())

chords = [[41, 48, 53, 57, 60], [38, 50, 53, 57, 60], [34, 46, 50, 53, 57], [41, 48, 53, 55, 60]]
span = dur / len(chords)
pad = np.zeros((2, n))
for i, chord in enumerate(chords):
    a, b = i * span, (i + 1) * span
    env = np.sin(np.clip((t - (a - 2.5)) / 5, 0, 1) * np.clip(((b + 2.5) - t) / 5, 0, 1) * np.pi / 2) ** 2
    for j, m in enumerate(chord):
        v = np.zeros(n)
        for cents in (-4, 0, 5):
            f = hz(m) * 2 ** (cents / 1200)
            ph = rng.uniform(0, 6.28)
            v += np.sin(2 * np.pi * f * t + ph) + 0.18 * np.sin(2 * np.pi * 2 * f * t + ph)
        breathe = 0.75 + 0.25 * np.sin(2 * np.pi * t / (7 + 2 * j) + rng.uniform(0, 6.28))
        pan = 0.5 + 0.35 * np.sin(j * 1.7 + i)
        g = (0.5 if m < 48 else 0.32) * env * breathe
        pad[0] += v * g * (1 - pan)
        pad[1] += v * g * pan
pad /= np.abs(pad).max()

notes = np.zeros((2, n))
scale = [65, 67, 69, 72, 74, 77, 79, 81]
at, last = 4.0, 3
while at < dur - 6:
    last = int(np.clip(last + rng.choice([-2, -1, -1, 1, 1, 2]), 0, len(scale) - 1))
    f = hz(scale[last])
    s = int(at * sr)
    k = min(int(sr * 5), n - s)
    tt = np.arange(k) / sr
    one = (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * 2 * f * tt) * np.exp(-tt * 3)) * np.exp(-tt * 1.1) * np.clip(tt / 0.02, 0, 1)
    pan, vel = rng.uniform(0.3, 0.7), rng.uniform(0.5, 1.0)
    notes[0, s:s + k] += one * vel * (1 - pan)
    notes[1, s:s + k] += one * vel * pan
    at += rng.choice([2.4, 3.2, 3.2, 4.8])
notes /= np.abs(notes).max()

fade = np.clip(t / 3, 0, 1) * np.clip((dur - t) / 4, 0, 1)
save(name + ".music.wav", (0.6 * pad + notes_loud * notes) * fade)
