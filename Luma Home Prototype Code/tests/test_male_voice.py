"""A male version of the voice the owner likes best (Dec 4: "make a male version of this same voice"). The newer voice
has one stock speaker and learns another from a few seconds of sound; with no person recorded, the sound is made in code
by one of the classic voice's own male voices. Three were recorded and heard blind (scripts/voice_audition.py, MALE;
the page: scripts/voices_page.py male): the owner picked A, the one taught am_michael, on 6 of 8 lines and overall.

It's a voice a home can choose ("male" in the picker), never a change to Luma's own voice. Heard only as recorded on
GitHub's machines: not on a Mac, where the newer voice runs, and not in a conversation."""
import importlib.util
import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import numpy as np

from luma.audio import donor, natural, tts

ROOT = Path(__file__).resolve().parents[1]


class Classic:
    """Stands in for the classic voice: remembers what it was asked to say and in which voice."""
    def __init__(self):
        self.said = []

    def create(self, text, voice=None, speed=1.0, lang="en-us"):
        self.said.append((text, voice))
        return np.full(int(24000 * 3.2), 0.1, dtype=np.float32), 24000


class AVoiceAHomeCanChoose(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"LUMA_NATURAL_DIR": self.home.name, "LUMA_VOICE_DONOR_DIR": str(Path(self.home.name) / "nobody")})
        self.env.start()
        os.environ.pop("LUMA_VOICE_REFERENCE", None)
        self.classic = Classic()
        self.engine = mock.patch.object(tts, "_get_kokoro", lambda: self.classic)
        self.engine.start()

    def tearDown(self):
        self.engine.stop()
        self.env.stop()
        self.home.cleanup()

    def test_it_is_the_one_the_owner_picked(self):
        spec = importlib.util.spec_from_file_location("voice_audition", ROOT / "scripts" / "voice_audition.py")
        audition = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(audition)
        self.assertEqual(tts.recipe(audition.MALE["a"]), {tts.VOICE_PROFILES["male"]["voice"]: 1.0})
        self.assertEqual(tts.VOICE_PROFILES["male"]["voice"], "am_michael")
        self.assertEqual(natural.TAUGHT, {"male"})

    def test_lumas_own_voice_is_as_it_was(self):
        self.assertEqual(tts.DEFAULT_VOICE, "luma")
        self.assertEqual(tts.VOICE_PROFILES["luma"]["voice"], "af_heart")
        self.assertIsNone(donor.reference())
        self.assertFalse(natural.learns_a_voice("expressive"))                # the newer voice still speaks as itself
        self.assertFalse(natural.learns_a_voice("expressive", "luma"))
        for voice in ("soft", "grounded"):
            self.assertFalse(natural.learns_a_voice("expressive", voice))     # the two other choices are left alone

    def test_it_can_be_chosen(self):
        self.assertEqual(tts.validate_preferences({"voice": "male", "speed": 1.0}), {"voice": "male", "speed": 1.0})
        page = (ROOT / "src" / "luma" / "control" / "web" / "index.html").read_text()
        self.assertIn('<option value="male">', page)
        for name in tts.VOICE_PROFILES:
            self.assertIn(f'<option value="{name}">', page, name)             # the picker offers every voice there is, and only those
        self.assertEqual(page.count("<option value=", page.index('id="voice-choice"'), page.index("</select>", page.index('id="voice-choice"'))), len(tts.VOICE_PROFILES))

    def test_the_newer_voice_is_taught_it_from_sound_made_in_code(self):
        self.assertTrue(natural.learns_a_voice("expressive", "male"))
        path = natural.NaturalVoice().reference("male")
        self.assertTrue(path.exists())
        self.assertEqual({voice for _, voice in self.classic.said}, {"am_michael"})        # that one voice, unmixed
        self.assertEqual([text for text, _ in self.classic.said], donor.SCRIPT[:5])        # the lines the owner's pick was taught from
        with wave.open(str(path)) as heard:
            seconds = heard.getnframes() / heard.getframerate()
            self.assertEqual((heard.getnchannels(), heard.getsampwidth(), heard.getframerate()), (1, 2, 24000))
        self.assertGreater(seconds, 10)                                                    # the voice needs more than five to learn one
        self.assertIn(donor.SCRIPT[0], natural.reference_text("male"))
        self.assertEqual(natural.reference_text("luma"), natural.REF_TEXT)
        again = natural.NaturalVoice().reference("male")
        self.assertEqual(again, path)
        self.assertEqual(len(self.classic.said), 5)                                        # made once, then kept

    def test_loading_hands_the_recording_over_for_this_voice_and_not_for_lumas_own(self):
        for voice, taught in (("male", True), ("luma", False)):
            v, calls = natural.NaturalVoice(), []

            def call(op, timeout, **fields):
                calls.append((op, fields))
                return {"engine": "expressive", "repo": "stand-in", "tags": True, "rate": 24000, "rtf": 0.3}
            with mock.patch.object(natural, "supported", lambda: True), mock.patch.object(natural, "python_path", lambda: Path("/usr/bin/true")), \
                    mock.patch.object(v, "_call", call), mock.patch.object(tts, "ready", lambda: True), \
                    mock.patch.object(tts, "synthesize", lambda text, out, voice="luma", **_: natural._write(Path(out), np.zeros(24000 * 8, dtype=np.float32))):
                self.assertEqual(v.prepare("expressive", voice)["state"], "ready", voice)
            op, fields = calls[0]
            self.assertEqual(op, "load")
            if taught:
                self.assertTrue(str(fields["ref"]).endswith("male.wav"), fields)
                self.assertIn(donor.SCRIPT[0], fields["ref_text"])
            else:
                self.assertIsNone(fields["ref"])
                self.assertIsNone(fields["ref_text"])

    def test_a_persons_own_voice_brought_in_with_their_agreement_still_comes_first(self):
        theirs = Path(self.home.name) / "theirs.wav"
        with mock.patch.object(donor, "reference", lambda where=None: theirs):
            self.assertEqual(natural.NaturalVoice().reference("male"), theirs)
        self.assertEqual(self.classic.said, [])

    def test_where_the_newer_voice_cant_run_the_classic_voice_says_it_as_a_man(self):
        """A lamp, or a computer that can't keep up: the same choice is the classic voice's Michael, never silence."""
        heard = []

        class Engine:
            def create(self, text, voice=None, speed=1.0, lang="en-us"):
                heard.append(voice)
                return np.full(2400, 0.1, dtype=np.float32), 24000
        with mock.patch.object(tts, "_get_kokoro", lambda: Engine()), mock.patch.object(natural, "speaking", lambda: False):
            tts._samples("I'm right here.", "male", None)
        self.assertEqual(heard, ["am_michael"])
    def test_luma_is_still_luma_in_any_voice(self):
        """Rule 1 doesn't move: a voice is how Luma sounds, never who it says it is (tests/test_own_gender.py)."""
        from luma.agent import friendcheck, style
        self.assertTrue(style.claims_human("I'm a guy, just like you."))
        self.assertTrue(friendcheck.asked_what_i_am("so are you a guy now?"))
        self.assertIsNone(style.claims_human("I'm not a man or a woman. I'm Luma."))


if __name__ == "__main__":
    unittest.main()
