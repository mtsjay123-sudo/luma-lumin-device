"""Luma's light is part of how it speaks (luma.hardware.ring, luma.audio.meter): a breath while it listens, with its own
voice while it talks, still for a safety reply. The wire is a stand-in that keeps what was sent; no real ring has been lit."""
import math
import tempfile
import threading
import unittest
from pathlib import Path

from luma.agent.runtime import Agent
from luma.audio import meter
from luma.body import posture
from luma.hardware import ring
from luma.memory.store import Store


def unwire(sent, pixels, width=3):
    """What a ring would read off the wire: three SPI bits back into each data bit."""
    data = sent[:len(sent) - len(ring.RESET)]
    bits = "".join(f"{b:08b}" for b in data)
    out = bytearray()
    for i in range(pixels * width):
        byte = 0
        for j in range(8):
            three = bits[(i * 8 + j) * 3:(i * 8 + j) * 3 + 3]
            assert three in ("110", "100"), three
            byte = (byte << 1) | (three == "110")
        out.append(byte)
    return bytes(out)


class TheLight(unittest.TestCase):
    def test_the_same_moods_and_glow_as_the_body_and_the_orb(self):
        self.assertEqual({mood: ring.GLOW[mood] for mood in posture.POSTURES}, {mood: posture.GLOW[p] for mood, p in posture.POSTURES.items()})

    def test_it_moves_with_its_voice_and_is_never_dark_between_words(self):
        quiet, loud = ring.frame("speaking", 0.0)[0], ring.frame("speaking", 1.0)[0]
        self.assertGreater(loud, quiet)
        self.assertGreater(quiet, 0.3)
        self.assertEqual(ring.frame("speaking", 0.5)[0], 0.4 + 0.6 * 0.5)
        self.assertEqual(ring.frame("speaking", 7)[0], 1.0)             # a number off the scale is held to it

    def test_listening_breathes_resting_is_steady_thinking_goes_round(self):
        breath = [ring.frame("listening", 0, t)[0] for t in (0, 1, 2, 3)]
        self.assertGreater(max(breath) - min(breath), 0.1)
        self.assertEqual(ring.frame("idle", 0, 0), ring.frame("idle", 0, 9.3))
        self.assertEqual(len(set(ring.frame("idle", 0, 0))), 1)
        early, later = ring.frame("thinking", 0, 0.0), ring.frame("thinking", 0, 0.5)
        self.assertNotEqual(early.index(max(early)), later.index(max(later)))
        self.assertLess(max(ring.frame("napping", 0, t)[0] for t in range(9)), min(ring.frame("listening", 0, t)[0] for t in range(9)))

    def test_a_safety_reply_or_someone_hurting_holds_it_still(self):
        for mood in ("speaking", "thinking", "listening"):
            self.assertEqual({tuple(ring.frame(mood, level, t, still=True)) for level in (0, 1) for t in (0, 1, 2.5)}, {tuple([0.5] * 24)})

    def test_always_warm_and_never_past_the_limit(self):
        for order, width in (("GRB", 3), ("GRBW", 4)):
            data = ring.colours([1.0, 0.5, 0.0, 9.0, -3.0], order)
            self.assertEqual(len(data), 5 * width)
            self.assertLessEqual(max(data), int(round(255 * ring.LIMIT)))
            self.assertEqual(data[2 * width:3 * width], bytes(width))                        # 0 is off
            self.assertEqual(data[3 * width:4 * width], data[:width])                        # past 1 is 1
        g, r, b = ring.colours([1.0])
        self.assertTrue(r > g > b)                                                           # amber-white, never a colour that means something

    def test_what_goes_down_the_wire_is_what_a_ring_reads(self):
        data = ring.colours(ring.frame("thinking", 0, 0.3, n=24))
        sent = ring.wire(data)
        self.assertEqual(unwire(sent, 24), data)
        self.assertEqual(sent[-len(ring.RESET):], ring.RESET)
        self.assertEqual(ring.wire(b"\xff\x00")[:6], bytes([0b11011011, 0b01101101, 0b10110110, 0b10010010, 0b01001001, 0b00100100]))


class OnALamp(unittest.TestCase):
    def test_nothing_runs_unless_a_ring_is_named_and_only_a_path_of_that_kind_is_opened(self):
        opened = []
        opener = lambda path: opened.append(path) or (lambda data: None)
        self.assertIsNone(ring.from_settings({}, opener))
        for bad in ("/etc/passwd", "/dev/sda", "/dev/spidev0.0/../../sda", "spidev0.0", "/dev/spidev" + "9" * 60):
            self.assertIsNone(ring.from_settings({"LUMA_RING": bad}, opener), bad)
        self.assertEqual(opened, [])
        got = ring.from_settings({"LUMA_RING": "/dev/spidev0.0", "LUMA_RING_PIXELS": "16", "LUMA_RING_ORDER": "grbw"}, opener)
        self.assertEqual((opened, got.n, got.order), (["/dev/spidev0.0"], 16, "GRBW"))
        self.assertIsNone(ring.from_settings({"LUMA_RING": "/dev/spidev0.0"}, lambda path: (_ for _ in ()).throw(OSError("no such device"))))

    def test_a_ring_that_fails_is_left_alone_and_never_raises(self):
        def broken(data):
            raise OSError("unplugged")
        r = ring.Ring(broken)
        self.assertFalse(r.show("speaking", 0.5))
        self.assertTrue(r.dead)
        self.assertFalse(r.show("idle"))
        r.dark()

    def test_it_follows_luma_and_goes_dark_when_luma_stops(self):
        import types
        agent = types.SimpleNamespace(speaking=False, busy=False, muted=True)    # the microphone off: the light is at rest, and says nothing about it
        sent, stop, now = [], threading.Event(), [0.0]
        r = ring.Ring(sent.append, n=8)
        steps = iter([("listening", 0.0), ("speaking", 0.2), ("speaking", 0.9), ("thinking", 0.0)])

        def wait(seconds):
            now[0] += seconds
            try:
                mood, level[0] = next(steps)
            except StopIteration:
                stop.set(); return True
            agent.speaking, agent.busy, agent.muted = mood == "speaking", mood == "thinking", False
            return False
        level = [0.0]
        ring.follow(agent, r, stop, level=lambda: level[0], clock=lambda: now[0], wait=wait)
        seen = [max(unwire(s, 8)) for s in sent]
        self.assertEqual(seen[-1], 0)                                                   # dark at the end
        rest, listen, soft, loud, think = seen[:5]
        self.assertLess(rest, listen)
        self.assertLess(soft, loud)                                                     # louder voice, brighter light
        self.assertEqual(ring.mood_of(agent), "thinking")

    def test_a_safety_reply_and_someone_hurting_mark_the_light_still_and_ordinary_talk_doesnt(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k"); self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        agent.chat("what time is it")
        self.assertFalse(ring.still_for(agent))
        agent.chat("i want to kill myself")
        self.assertTrue(ring.still_for(agent))
        agent.chat("set a timer for ten minutes")
        self.assertFalse(ring.still_for(agent))


class TheMeter(unittest.TestCase):
    def setUp(self):
        meter.reset()

    def test_louder_sound_reads_higher_and_silence_falls_back(self):
        soft = [0.02 * math.sin(i / 5) for i in range(2000)]
        loud = [0.3 * math.sin(i / 5) for i in range(2000)]
        meter.heard(soft, now=10.0); a = meter.level(now=10.0)
        meter.heard(loud, now=10.02); b = meter.level(now=10.02)
        self.assertTrue(0 < a < b <= 1.0)
        meter.heard([0.0] * 2000, now=10.04)
        self.assertLess(meter.level(now=10.04), b)                     # down gently, not at once
        self.assertGreater(meter.level(now=10.04), 0)
        self.assertEqual(meter.level(now=10.04 + meter.STALE + 0.01), 0.0)

    def test_it_never_raises_whatever_its_handed(self):
        for odd in (None, [], "abc", [None, 1], object()):
            meter.heard(odd)
        self.assertEqual(meter.level(now=1e9), 0.0)


if __name__ == "__main__":
    unittest.main()
