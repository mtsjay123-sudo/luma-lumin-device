"""'Hey Luma' in two stages (docs/WAKE_WORD_PLAN.md, "Two stages, so the small model doesn't have to be perfect").

1. A small model listens all the time. Only the last two seconds of sound are kept, in memory, written over as they
   go; nothing else is kept or sent anywhere.
2. When it fires, those two seconds go through the quick speech-to-text pass Luma already has, and the words have to
   end on the wake phrase (presence.WAKE: "hey luma", "yo luma", ...). Only then does Luma wake.

A false wake needs both stages wrong about the same two seconds. The small model isn't here: none has been trained
(Plan A's data is made by scripts/wake_data.py; the trainer is microWakeWord's, Apache-2.0). Until one is, `Gate`
takes any scorer, so this can be tested and the lamp can run the second stage on whatever the voice detector passes.
Nothing here changes the microphone switch, which cuts the microphones' power."""
from __future__ import annotations

import re
import time

import numpy as np

from luma.agent import presence

RATE = 16000
KEEP = 2.0          # seconds of sound held in memory, and no more
AFTER = 4           # words the quick pass may hear after the phrase (the model fires just after it's said)


class Ring:
    """The last `keep` seconds of sound, written over as it goes. Never written anywhere."""

    def __init__(self, rate=RATE, keep=KEEP):
        self.size = int(rate * keep)
        self.buf = np.zeros(self.size, dtype=np.float32)
        self.at = 0
        self.filled = 0

    def add(self, frame):
        frame = np.asarray(frame, dtype=np.float32).reshape(-1)[-self.size:]
        n = len(frame)
        end = self.at + n
        if end <= self.size:
            self.buf[self.at:end] = frame
        else:
            cut = self.size - self.at
            self.buf[self.at:] = frame[:cut]
            self.buf[:n - cut] = frame[cut:]
        self.at = end % self.size
        self.filled = min(self.size, self.filled + n)

    def sound(self):
        """What's held, oldest first."""
        if self.filled < self.size:
            return self.buf[:self.filled].copy()
        return np.concatenate([self.buf[self.at:], self.buf[:self.at]])

    def clear(self):
        self.buf[:] = 0
        self.at = self.filled = 0


def woke(heard):
    """Does what the quick pass heard end on the wake phrase? "and then hey luma" does; "the luma lamp is on sale at
    the store today" doesn't (too much said after it for a model that fires on the phrase); nothing at all doesn't."""
    words = re.findall(r"[\w']+", str(heard or "").lower())
    for i in range(len(words)):
        rest = words[i:]
        if len(rest) - 2 > AFTER:
            continue
        m = presence.WAKE.match(" ".join(rest))
        if m and len(re.findall(r"[\w']+", " ".join(rest)[m.end():])) <= AFTER:
            return True
    return False


class Gate:
    """Frames in, a wake out. `score(frame)` is the small model (0 to 1, streaming); `transcribe(sound)` is the quick
    pass. After a wake, or a fire the quick pass refused, the model isn't heard again for `rest` seconds."""

    def __init__(self, score, transcribe, threshold=0.5, rate=RATE, keep=KEEP, rest=1.5, clock=time.monotonic):
        self.score, self.transcribe, self.threshold, self.rest, self.clock = score, transcribe, threshold, rest, clock
        self.ring = Ring(rate, keep)
        self.quiet_until = 0.0
        self.counts = {"fired": 0, "woke": 0, "refused": 0}

    def hear(self, frame):
        """True when Luma should wake. The two seconds are cleared either way once they've been looked at."""
        self.ring.add(frame)
        if self.clock() < self.quiet_until:
            return False
        try:
            fired = float(self.score(frame)) >= self.threshold
        except Exception:
            return False                       # a model that fails never wakes Luma
        if not fired:
            return False
        self.counts["fired"] += 1
        self.quiet_until = self.clock() + self.rest
        try:
            heard = self.transcribe(self.ring.sound())
        except Exception:
            heard = ""
        self.ring.clear()
        if woke(heard):
            self.counts["woke"] += 1
            return True
        self.counts["refused"] += 1
        return False
