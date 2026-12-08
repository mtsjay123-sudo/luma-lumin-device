"""'Hey Luma' in two stages (luma.audio.wake) and Plan A's sound for training one (scripts/wake_data.py), with stand-ins:
no wake model has been trained, and nothing here has heard a real room. What's checked is the frame: only two seconds
are ever held, a wake needs the small model AND the words, a failing model never wakes Luma, and the training sound is
made of nothing borrowed, never a held-out line and never a clip of talk with the name in it."""
import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import wake_data
from luma.agent import friendtalk
from luma.audio import wake

FRAME = np.ones(1600, dtype=np.float32)          # a tenth of a second


class TwoSecondsAndNoMore(unittest.TestCase):
    def test_the_ring_holds_the_last_two_seconds_oldest_first(self):
        ring = wake.Ring()
        for i in range(35):                          # three and a half seconds
            ring.add(FRAME * i)
        held = ring.sound()
        self.assertEqual(len(held), 2 * wake.RATE)
        self.assertEqual(held[0], 15.0)
        self.assertEqual(held[-1], 34.0)
        ring.clear()
        self.assertEqual(len(ring.sound()), 0)

    def test_a_frame_longer_than_the_ring_keeps_only_its_end(self):
        ring = wake.Ring()
        ring.add(np.arange(5 * wake.RATE, dtype=np.float32))
        self.assertEqual(len(ring.sound()), 2 * wake.RATE)
        self.assertEqual(ring.sound()[-1], 5 * wake.RATE - 1)


class TheWordsHaveToBeThere(unittest.TestCase):
    def test_what_ends_on_the_phrase_wakes(self):
        for heard in ("hey luma", "Hey, Luma.", "yo luma", "and then hey luma", "okay luma what time is it", "Luma?"):
            self.assertTrue(wake.woke(heard), heard)

    def test_what_doesnt_end_on_it_doesnt(self):
        for heard in ("", None, "volume up", "illuminate the room", "a llama", "hey mama", "aluminum foil",
                      "the luma lamp is on sale at the store for a limited time today",
                      "we were talking about hey luma earlier on the show and nobody could believe it"):
            self.assertFalse(wake.woke(heard), heard)


class BothStages(unittest.TestCase):
    def gate(self, scores, heard, **more):
        self.t = [0.0]
        self.asked = []
        it = iter(scores)

        def transcribe(sound):
            self.asked.append(len(sound))
            return heard
        return wake.Gate(lambda frame: next(it), transcribe, clock=lambda: self.t[0], **more)

    def step(self, gate):
        self.t[0] += 0.1
        return gate.hear(FRAME)

    def test_the_small_model_alone_never_wakes_luma(self):
        gate = self.gate([0.1, 0.9, 0.1], "turn the volume up")
        self.assertEqual([self.step(gate) for _ in range(3)], [False, False, False])
        self.assertEqual(gate.counts, {"fired": 1, "woke": 0, "refused": 1})

    def test_the_model_and_the_words_together_do(self):
        gate = self.gate([0.1, 0.2, 0.95], "hey luma")
        self.assertEqual([self.step(gate) for _ in range(3)], [False, False, True])
        self.assertEqual(len(gate.ring.sound()), 0, "the two seconds are gone once they've been looked at")

    def test_the_quick_pass_runs_only_when_the_model_fires(self):
        gate = self.gate([0.1] * 50, "hey luma")
        self.assertFalse(any(self.step(gate) for _ in range(50)))
        self.assertEqual(self.asked, [])

    def test_after_a_fire_it_rests(self):
        gate = self.gate([0.9] * 30, "hey luma")
        woke = [self.step(gate) for _ in range(30)]
        self.assertEqual(sum(woke), 2, "once, a rest of a second and a half, then once more")
        self.assertTrue(all(n <= 2 * wake.RATE for n in self.asked))

    def test_a_model_or_a_quick_pass_that_fails_never_wakes_luma(self):
        def broken(frame): raise RuntimeError("no model")
        gate = wake.Gate(broken, lambda sound: "hey luma")
        self.assertFalse(gate.hear(FRAME))

        def deaf(sound): raise RuntimeError("no speech-to-text")
        gate = wake.Gate(lambda frame: 1.0, deaf)
        self.assertFalse(gate.hear(FRAME))
        self.assertEqual(gate.counts["refused"], 1)


def tone(text, voice, speed):
    """A stand-in voice: a tone as long as the words, at 24 kHz like the classic voice."""
    n = int(24000 * (0.25 + 0.05 * len(text)) / speed)
    return (0.3 * np.sin(2 * np.pi * 180 * np.arange(n) / 24000)).astype(np.float32), 24000


class NothingBorrowed(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name) / "wake"

    def rows(self):
        return [json.loads(line) for line in (self.out / "manifest.jsonl").read_text().splitlines()]

    def test_the_three_kinds_are_written_as_16k_wavs_with_a_manifest(self):
        got = wake_data.make(self.out, tone, positives=12, lookalikes=8, talk_lines=20)
        self.assertEqual(got["written"]["wake"], 12)
        self.assertEqual(got["written"]["lookalike"], 8)
        self.assertGreater(got["written"]["talk"], 10)
        self.assertEqual(got["failed"], 0)
        for row in self.rows():
            with wave.open(str(self.out / row["file"])) as f:
                self.assertEqual((f.getframerate(), f.getnchannels(), f.getsampwidth()), (16000, 1, 2))
                self.assertAlmostEqual(f.getnframes() / 16000, row["seconds"], places=1)
            self.assertIn(row["voice"], wake_data.VOICES)
            self.assertIn(row["noise"], wake_data.NOISES)

    def test_the_same_seed_makes_the_same_set_and_another_seed_another(self):
        wake_data.make(self.out, tone, 6, 6, 10, seed=7)
        first = self.rows()
        wake_data.make(self.out, tone, 6, 6, 10, seed=7)
        self.assertEqual(first, self.rows())
        wake_data.make(self.out, tone, 6, 6, 10, seed=8)
        self.assertNotEqual(first, self.rows())

    def test_talk_is_never_a_held_out_line_and_never_has_the_name_in_it(self):
        lines = wake_data.talk(300, seed=3)
        self.assertGreater(len(lines), 200)
        held = {row["said"] for row in friendtalk.scenarios(n=20000, seed=3, only="heldout")}
        self.assertFalse(held & set(lines))
        self.assertFalse([line for line in lines if wake_data.NAME.search(line)])

    def test_the_phrase_always_wakes_and_the_words_refuse_every_lookalike_but_one(self):
        for phrase in wake_data.PHRASES:
            self.assertTrue(wake.woke(phrase), phrase)
        # The quick pass often writes "Luma" as "lumen", so presence.WAKE takes it: a "hey lumen" said on purpose gets
        # past the second stage, and only the small model can refuse it. Every other look-alike is refused by the words.
        self.assertEqual([said for said in wake_data.LOOKALIKES if wake.woke(said)], ["hey lumen"])

    def test_rooms_and_noise_are_made_here_and_never_too_loud(self):
        rng = np.random.default_rng(1)
        ir, rt60 = wake_data.room(rng)
        self.assertAlmostEqual(float(np.sum(ir ** 2)), 1.0, places=3)
        self.assertTrue(0.15 <= rt60 <= 0.9)
        for kind in wake_data.NOISES[1:]:
            n = wake_data.noise(kind, 16000, rng)
            self.assertEqual(len(n), 16000)
            self.assertAlmostEqual(float(np.sqrt(np.mean(n ** 2))), 1.0, places=2)
        clean = tone("hey luma", "af_heart", 1.0)[0]
        for _ in range(20):
            sound, what = wake_data.place(wake_data.resample(clean, 24000), rng)
            self.assertLessEqual(float(np.max(np.abs(sound))), 1.0)
            self.assertTrue(np.isfinite(sound).all())

    def test_a_loud_clip_is_turned_down_never_flattened(self):
        # Speech peaks far above its average. A smooth tone never showed it: the first set made with the real voices
        # had 170 clipped clips in 1,247. This sound is as peaky as speech (a few tall bursts in near silence).
        rng = np.random.default_rng(5)
        peaky = np.zeros(16000, dtype=np.float32)
        peaky[::400] = 1.0
        peaky += 0.01 * rng.standard_normal(16000).astype(np.float32)
        tallest = 0.0
        for _ in range(200):
            sound, _ = wake_data.place(peaky, rng)
            tallest = max(tallest, float(np.max(np.abs(sound))))
            self.assertLess(float(np.max(np.abs(sound))), 0.999)
            self.assertLess(int(np.sum(np.abs(sound) >= 0.979)), 8, "turned down whole, never a flat top")
        self.assertGreater(tallest, 0.9, "the test does reach the ceiling: some of these would have clipped")
        wake_data.make(self.out, lambda text, voice, speed: (peaky, 16000), 40, 0, 0)
        self.assertEqual(wake_data.check(self.out)["kinds"]["wake"]["clipped"], 0)
        wake_data.write(self.out / "wake" / "000002.wav", np.ones(16000, dtype=np.float32))    # one clip flattened by hand
        flat = wake_data.check(self.out)
        self.assertEqual(flat["kinds"]["wake"]["clipped"], 1)
        self.assertFalse(flat["ok"])

    def test_a_set_is_measured_and_a_silent_clip_fails_it(self):
        wake_data.make(self.out, tone, 10, 6, 12)
        got = wake_data.check(self.out)
        self.assertTrue(got["ok"])
        self.assertEqual(got["kinds"]["wake"]["clips"], 10)
        self.assertEqual(got["kinds"]["wake"]["silent"], 0)
        self.assertIn("| wake | 10 |", wake_data.table(got))
        wake_data.write(self.out / "wake" / "000003.wav", np.zeros(16000, dtype=np.float32))   # one clip that says nothing
        quiet = wake_data.check(self.out)
        self.assertEqual(quiet["kinds"]["wake"]["silent"], 1)
        self.assertFalse(quiet["ok"])

    def test_a_line_the_voice_cant_say_doesnt_stop_the_set(self):
        def picky(text, voice, speed):
            if "llama" in text: raise ValueError("no")
            return tone(text, voice, speed)
        got = wake_data.make(self.out, picky, 4, 60, 0)
        self.assertGreater(got["failed"], 0)
        self.assertEqual(got["written"]["wake"], 4)


if __name__ == "__main__":
    unittest.main()
