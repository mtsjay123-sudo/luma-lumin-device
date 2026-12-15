"""How loud Luma's own voice is right now, for its light to move with (luma.hardware.ring).

The speaker's path hands over each small block of sound as it's played; this keeps one number from it, 0 to 1, eased so
the light doesn't flicker, and lets it fall back to 0 a moment after the sound stops. It's Luma's own voice only: the
microphone is never read here, and nothing is kept but that one number.
"""
from __future__ import annotations

import math
import threading
import time

_lock = threading.Lock()
_state = {"level": 0.0, "at": 0.0}
STALE = 0.25       # seconds after the last block before the level is 0 again
FULL = 0.25        # the loudness (RMS, of 1.0) that counts as the top of the light


def heard(block, now=None):
    """A block of the sound being played (floats, -1 to 1). Never raises: the voice matters more than the light."""
    try:
        n = len(block)
        if not n:
            return
        step = max(1, n // 256)                       # a few hundred samples say how loud a block is
        total, count = 0.0, 0
        for i in range(0, n, step):
            v = float(block[i])
            total += v * v
            count += 1
        loud = min(1.0, math.sqrt(total / count) / FULL)
        with _lock:
            was = _state["level"]
            _state["level"] = loud if loud > was else was * 0.6 + loud * 0.4      # up at once, down gently
            _state["at"] = time.monotonic() if now is None else now
    except Exception:
        return


def level(now=None):
    now = time.monotonic() if now is None else now
    with _lock:
        return _state["level"] if now - _state["at"] <= STALE else 0.0


def reset():
    with _lock:
        _state.update(level=0.0, at=0.0)
