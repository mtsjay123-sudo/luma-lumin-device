"""A voice made in code (luma.audio.tts.MIXES): a weighted mix of the classic voice's own voices. Tested with a stand-in
engine; nothing has been heard. The candidates are rendered on GitHub (voice-audition.yml) for the owner's ear."""
import importlib.util
import os
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from luma.audio import tts

ROOT = Path(__file__).resolve().parents[1]


class Stand:
    """An engine with three voices: each a row of numbers, as the real one keeps them."""
    rows = {"af_heart": np.full((4, 1, 8), 1.0, dtype=np.float32), "af_bella": np.full((4, 1, 8), 3.0, dtype=np.float32),
            "am_fenrir": np.full((4, 1, 8), -1.0, dtype=np.float32)}

    def get_voices(self):
        return sorted(self.rows)

    def get_voice_style(self, name):
        return self.rows[name]


class AMixedVoice(unittest.TestCase):
    def setUp(self):
        tts._mixed.clear()

    def test_a_mix_is_each_voice_times_its_share(self):
        got = tts.blended(Stand(), {"af_heart": 0.6, "af_bella": 0.4})
        self.assertEqual(got.shape, (4, 1, 8))
        self.assertTrue(np.allclose(got, 0.6 * 1.0 + 0.4 * 3.0))

    def test_shares_are_made_to_sum_to_one(self):
        self.assertTrue(np.allclose(tts.blended(Stand(), {"af_heart": 3, "af_bella": 1}), 0.75 * 1.0 + 0.25 * 3.0))
        self.assertTrue(np.allclose(tts.blended(Stand(), {"af_bella": 5}), 3.0))

    def test_every_candidate_is_a_recipe_that_adds_up(self):
        self.assertEqual(sorted(tts.MIXES), ["dusk", "ember", "hearth", "tide"])
        for name, parts in tts.MIXES.items():
            self.assertAlmostEqual(sum(parts.values()), 1.0, places=6, msg=name)
            self.assertGreaterEqual(len(parts), 2, name)                # a mix, not one voice under a new name
            self.assertEqual(tts.recipe(name), parts)

    def test_a_recipe_can_be_spelled_out(self):
        self.assertEqual(tts.recipe("af_heart=0.6, af_bella=0.4"), {"af_heart": 0.6, "af_bella": 0.4})
        self.assertIsNone(tts.recipe(""))
        for bad in ("warm", "af_heart", "af_heart=lots", "af_heart=0", "af_heart=-1", "=0.5"):
            with self.assertRaises(ValueError, msg=bad):
                tts.recipe(bad)

    def test_a_voice_the_file_doesnt_have_is_said_as_a_sentence(self):
        with self.assertRaisesRegex(ValueError, "no voice called bf_emma"):
            tts.blended(Stand(), {"af_heart": 0.5, "bf_emma": 0.5})

    def test_luma_speaks_as_it_did_unless_a_mix_is_named(self):
        source = (ROOT / "src" / "luma" / "audio" / "tts.py").read_text()
        self.assertIn('os.environ.get("LUMA_VOICE_MIX", "")', source)
        self.assertNotIn("LUMA_VOICE_MIX", os.environ)                   # as Luma comes: not set
        self.assertEqual(tts.VOICE_PROFILES["luma"]["voice"], "af_heart")

    def test_the_audition_renders_every_candidate(self):
        spec = importlib.util.spec_from_file_location("voice_audition", ROOT / "scripts" / "voice_audition.py")
        audition = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(audition)
        self.assertEqual(sorted(audition.MIXED), sorted(tts.MIXES))
        for name in tts.MIXES:
            self.assertIn(f"mix-{name}", audition.ENGINES)
        workflow = (ROOT.parent / ".github" / "workflows" / "voice-audition.yml").read_text()
        for name in tts.MIXES:
            self.assertIn(f"mix-{name}", workflow)

        class Engine(Stand):
            rows = {**Stand.rows, **{n: np.zeros((4, 1, 8), dtype=np.float32) for parts in tts.MIXES.values() for n in parts}}
            used = []

            def create(self, words, voice, speed, lang):
                self.used.append(voice)
                return np.zeros(2400, dtype=np.float32), 24000
        engine = Engine()
        with mock.patch.object(tts, "_get_kokoro", lambda: engine):
            say, expressive = audition.ENGINES["mix-ember"]()
            say("hello")
        self.assertFalse(expressive)
        self.assertIsInstance(engine.used[0], np.ndarray)                # the mix itself is what speaks, not a named voice


if __name__ == "__main__":
    unittest.main()
