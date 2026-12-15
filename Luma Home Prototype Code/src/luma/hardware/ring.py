"""Luma's light is part of how it speaks: the ring under the dome (the owner: "its light is part of how it speaks").

A ring of small lights (a NeoPixel ring, WS2812 or SK6812) driven from the computer's SPI data pin. What it shows:

- **at rest**: a low, steady warm glow
- **listening**: a slow breath
- **thinking**: one soft swell going round
- **speaking**: its brightness moves with its own voice, as it's said (`luma.audio.meter`)
- **napping**: very low, a very slow breath
- **a safety reply, or someone hurting**: steady and gentle, nothing moving

Always warm white, never colours that mean something, and never brighter than `LIMIT` (the ring shares a USB port's
power). The ring says nothing about the microphone: the amber light wired to the microphones' own power is the only
thing that does (hardware/README.md), so this light is the same with the microphone on or off.

Off unless the ring is wired and named: `LUMA_RING=/dev/spidev0.0` (and `LUMA_RING_PIXELS`, 24 unless said;
`LUMA_RING_ORDER`, `GRB` or `GRBW`). With no ring named nothing here runs. A ring that can't be opened or written to
is given up on quietly: the light never stops Luma talking. Tested with a stand-in for the wire; no real ring has been
lit by it.
"""
from __future__ import annotations

import math
import os
import threading
import time

WARM = (255, 150, 60)          # the lamp's amber-white, before brightness
LIMIT = 0.5                    # the most of full power the ring is ever given
GLOW = {"idle": 0.35, "listening": 0.75, "waiting": 0.55, "thinking": 0.6, "speaking": 0.9, "napping": 0.12}   # luma.body.posture's, by the orb's moods
FPS = 30
SPEED = 2_400_000              # three SPI bits a data bit at 2.4 MHz is the timing these lights read
RESET = bytes(40)              # quiet on the wire, so the lights latch


def frame(mood, level=0.0, t=0.0, n=24, still=False):
    """How bright each of the n lights is at this moment, 0 to 1, before the limit. `still`: a safety reply or someone
    hurting, when nothing moves."""
    base = GLOW.get(mood, GLOW["idle"])
    if still:
        return [0.5] * n
    if mood == "speaking":
        loud = max(0.0, min(1.0, float(level)))
        return [0.4 + 0.6 * loud] * n                                   # with its voice: never dark between words
    if mood == "listening":
        return [base * (0.8 + 0.2 * math.sin(t * 2 * math.pi / 4.0))] * n          # a breath every four seconds
    if mood == "napping":
        return [base * (0.7 + 0.3 * math.sin(t * 2 * math.pi / 8.0))] * n
    if mood == "thinking":
        at = (t * 0.6) % 1.0 * n                                         # a swell that goes round in under two seconds
        out = []
        for i in range(n):
            d = min(abs(i - at), n - abs(i - at)) / (n / 4.0)
            out.append(base * (0.55 + 0.45 * max(0.0, 1.0 - d)))
        return out
    return [base] * n


def colours(levels, order="GRB"):
    """The lights' bytes, in the order this kind of ring wants them. An RGBW ring makes its warm white mostly with its
    white light."""
    out = bytearray()
    for b in levels:
        b = max(0.0, min(1.0, float(b))) * LIMIT
        r, g, bl = (int(round(c * b)) for c in WARM)
        if order == "GRBW":
            w = int(round(255 * b * 0.8))
            out += bytes((g // 3, r // 3, 0, w))
        else:
            out += bytes((g, r, bl))
    return bytes(out)


def wire(data):
    """Those bytes as the SPI pin has to send them: each bit as three (1 is 110, 0 is 100), then quiet."""
    bits = 0
    count = 0
    out = bytearray()
    for byte in data:
        for i in range(7, -1, -1):
            bits = (bits << 3) | (0b110 if (byte >> i) & 1 else 0b100)
            count += 3
            while count >= 8:
                count -= 8
                out.append((bits >> count) & 0xFF)
                bits &= (1 << count) - 1
    if count:
        out.append((bits << (8 - count)) & 0xFF)
    return bytes(out) + RESET


class Ring:
    def __init__(self, write, n=24, order="GRB"):
        self.write, self.n, self.order = write, max(1, min(144, int(n))), order if order in ("GRB", "GRBW") else "GRB"
        self.dead = False
        self.last = None

    def show(self, mood, level=0.0, t=0.0, still=False):
        if self.dead:
            return False
        data = colours(frame(mood, level, t, self.n, still), self.order)
        if data == self.last:
            return True                       # nothing changed: nothing sent
        try:
            self.write(wire(data))
        except Exception:
            self.dead = True                  # a ring that can't be written to is left alone from here on
            return False
        self.last = data
        return True

    def dark(self):
        self.last = None
        try:
            self.write(wire(bytes(self.n * (4 if self.order == "GRBW" else 3))))
        except Exception:
            self.dead = True


def open_wire(path):
    """The SPI device as something to write to, at the speed the lights read. Linux only (the lamp's computer)."""
    import fcntl
    import struct
    fd = os.open(path, os.O_WRONLY)
    try:
        fcntl.ioctl(fd, 0x40016B01, struct.pack("B", 0))            # SPI mode 0
        fcntl.ioctl(fd, 0x40046B04, struct.pack("I", SPEED))        # the speed
    except OSError:
        os.close(fd)
        raise
    return lambda data: os.write(fd, data)


def from_settings(env=None, opener=open_wire):
    """The ring this lamp was told it has, or None. Named only by a path under /dev: nothing else is opened."""
    env = os.environ if env is None else env
    path = str(env.get("LUMA_RING") or "").strip()
    if not path:
        return None
    if not path.startswith("/dev/spidev") or ".." in path or len(path) > 40:
        return None
    try:
        n = int(env.get("LUMA_RING_PIXELS") or 24)
    except ValueError:
        n = 24
    try:
        return Ring(opener(path), n, str(env.get("LUMA_RING_ORDER") or "GRB").upper())
    except Exception:
        return None


def mood_of(agent, now=None):
    """The orb's mood for this moment, the same way the phone works it out (phone.js, setState)."""
    now = time.time() if now is None else now
    if getattr(agent, "busy", False):
        return "thinking"
    if getattr(agent, "speaking", False):
        return "speaking"
    try:
        from luma.agent import nap
        if nap.napping(agent):
            return "napping"
    except Exception:
        pass
    return "idle" if getattr(agent, "muted", False) else "listening"


def still_for(agent):
    """A safety reply is being said, or they're having a hard time: the light holds still."""
    return bool(getattr(agent, "_still_light", False))


def follow(agent, ring, stop, level=None, clock=time.monotonic, wait=None):
    """Keep the ring with Luma until `stop` is set, then let it go dark. One small thread; nothing else waits on it."""
    if level is None:
        from luma.audio import meter
        level = meter.level
    wait = wait or stop.wait
    start = clock()
    while not stop.is_set() and not ring.dead:
        try:
            ring.show(mood_of(agent), level(), clock() - start, still_for(agent))
        except Exception:
            pass
        if wait(1.0 / FPS):
            break
    ring.dark()


def start(agent, stop, env=None):
    """Called once when Luma starts on a lamp. Does nothing unless a ring is named in the lamp's settings."""
    ring = from_settings(env)
    if ring is None:
        return None
    thread = threading.Thread(target=follow, args=(agent, ring, stop), name="luma-ring", daemon=True)
    thread.start()
    return ring
