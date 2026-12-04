"""A voice made in code (luma.audio.tts.MIXES): a weighted mix of the classic voice's own voices. Tested with a stand-in
engine. The candidates are rendered on GitHub (voice-audition.yml); the owner heard them blind on Dec 4 and chose dusk,
which is what Luma's own voice is said in now (tts.CHOSEN_MIX)."""
import importlib.util
import os
import tempfile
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

    def spoken_in(self, voice="luma", mix=None, rows=None):
        """What the engine is handed when Luma says a line: a voice's name, or the mixed rows themselves."""
        class Engine(Stand):
            used = []

            def create(self, words, voice, speed, lang):
                self.used.append(voice)
                return np.zeros(2400, dtype=np.float32) + 0.01, 24000
        engine = Engine()
        engine.rows = rows or {**Stand.rows, **{n: np.full((4, 1, 8), 2.0, dtype=np.float32) for parts in tts.MIXES.values() for n in parts if n not in Stand.rows}}
        env = {k: v for k, v in os.environ.items() if k != "LUMA_VOICE_MIX"}
        if mix is not None:
            env["LUMA_VOICE_MIX"] = mix
        with mock.patch.object(tts, "_get_kokoro", lambda: engine), mock.patch.dict(os.environ, env, clear=True), tempfile.TemporaryDirectory() as temp:
            tts.synthesize("Hey. It's good to hear you.", str(Path(temp) / "said.wav"), voice=voice)
        return engine, engine.used[0]

    def test_luma_speaks_in_the_voice_the_owner_picked_by_ear(self):
        # Dec 4: the classic voice and the four mixes, heard blind as A to E. They chose D, which was dusk.
        self.assertEqual(tts.CHOSEN_MIX, "dusk")
        engine, used = self.spoken_in()
        self.assertIsInstance(used, np.ndarray)
        self.assertTrue(np.allclose(used, tts.blended(engine, tts.MIXES["dusk"])))
        self.assertEqual(tts.VOICE_PROFILES["luma"]["voice"], "af_heart")   # what dusk is mostly made of, and what "none" goes back to

    def test_the_classic_voice_as_it_was_is_one_word_away(self):
        for word in ("none", "off", "classic"):
            self.assertEqual(self.spoken_in(mix=word)[1], "af_heart", word)

    def test_another_mix_can_still_be_named_or_spelled(self):
        engine, used = self.spoken_in(mix="ember")
        self.assertTrue(np.allclose(used, tts.blended(engine, tts.MIXES["ember"])))
        engine, used = self.spoken_in(mix="af_heart=0.5,af_bella=0.5")
        self.assertTrue(np.allclose(used, tts.blended(engine, {"af_heart": 0.5, "af_bella": 0.5})))

    def test_the_other_voices_they_can_choose_in_the_app_are_left_alone(self):
        self.assertEqual(self.spoken_in(voice="soft")[1], "af_bella")
        self.assertEqual(self.spoken_in(voice="grounded")[1], "am_fenrir")

    def test_a_voice_file_without_one_of_its_voices_and_luma_still_speaks(self):
        without = {"af_heart": Stand.rows["af_heart"]}                   # no Fenrir in this file
        self.assertEqual(self.spoken_in(rows=without)[1], "af_heart")
        self.assertEqual(self.spoken_in(mix="nonsense", rows=without)[1], "af_heart")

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

    def test_the_fifty_pairs_are_said_in_the_voice_the_owner_picked(self):
        spec = importlib.util.spec_from_file_location("voice_audition", ROOT / "scripts" / "voice_audition.py")
        audition = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(audition)

        class Engine(Stand):
            rows = {**Stand.rows, **{n: np.zeros((4, 1, 8), dtype=np.float32) for parts in tts.MIXES.values() for n in parts}}
            used = []

            def create(self, words, voice, speed, lang):
                self.used.append(voice)
                return np.zeros(2400, dtype=np.float32), 24000
        engine = Engine()
        env = {k: v for k, v in os.environ.items() if k != "LUMA_VOICE_MIX"}
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(tts, "_get_kokoro", lambda: engine), mock.patch.dict(os.environ, env, clear=True), \
                mock.patch("sys.argv", ["voice_audition.py", "--engine", "kokoro", "--pairs", "--out", temp]), mock.patch("builtins.print"):
            audition.main()
            self.assertEqual(len(list((Path(temp) / "pairs").glob("pair-*.wav"))), 50)
        self.assertTrue(engine.used)
        for voice in engine.used:                                        # every line of every pair, flat and toned
            self.assertIsInstance(voice, np.ndarray)
            self.assertTrue(np.allclose(voice, tts.blended(engine, tts.MIXES[tts.CHOSEN_MIX])))

if __name__ == "__main__":
    unittest.main()
