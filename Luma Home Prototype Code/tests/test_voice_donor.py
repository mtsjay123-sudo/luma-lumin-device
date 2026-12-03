"""A person's voice for Luma, with their agreement (src/luma/audio/donor.py). The recordings here are made in code:
a tone that comes and goes like speech over a quiet room. No real voice has been brought in yet."""
import json
import math
import os
import random
import tempfile
import unittest
import wave
from array import array
from pathlib import Path
from unittest import mock

from luma.audio import donor, natural


def recording(path, seconds=30.0, rate=24000, level=0.2, room=0.0005, clip=False):
    rng, out = random.Random(3), array("h")
    for i in range(int(seconds * rate)):
        t = i / rate
        talking = (t % 1.6) < 1.1                                   # a phrase, then a breath
        s = (level * math.sin(2 * math.pi * 180 * t) * (0.6 + 0.4 * math.sin(2 * math.pi * 3 * t)) if talking else 0.0) + rng.uniform(-room, room)
        if clip and talking:
            s *= 12
        out.append(int(max(-1.0, min(1.0, s)) * 32767))
    with wave.open(str(path), "wb") as clip_file:
        clip_file.setnchannels(1); clip_file.setsampwidth(2); clip_file.setframerate(rate)
        clip_file.writeframes(out.tobytes())
    return path


class TheRecording(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_a_clean_half_minute_is_good_enough(self):
        got = donor.check(recording(self.root / "a.wav"))
        self.assertTrue(got["good"], got)
        self.assertFalse(got["best"])                                 # a minute is better, and it says so
        self.assertTrue(donor.check(recording(self.root / "b.wav", seconds=61))["best"])

    def test_what_to_fix_is_said_in_plain_words(self):
        said = lambda **kw: " ".join(donor.check(recording(self.root / "x.wav", **kw))["fix"])  # noqa: E731
        self.assertIn("Read the whole script", said(seconds=6))
        self.assertIn("breaks up", said(clip=True))
        self.assertIn("very quiet", said(level=0.004))
        self.assertIn("sound in the room", said(room=0.03))
        self.assertIn("too low a quality", said(rate=8000))
        for words in (said(seconds=6), said(clip=True), said(room=0.03)):
            self.assertNotRegex(words, r"\bdB\b|RMS|sample|Hz")       # the person reading this isn't an engineer

    def test_something_that_isnt_a_recording_is_refused_as_a_sentence(self):
        (self.root / "notes.wav").write_text("hello")
        with self.assertRaisesRegex(ValueError, "couldn't be read"):
            donor.check(self.root / "notes.wav")


class TheirYes(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.where = self.root / "donor"
        self.clip = recording(self.root / "take.wav")

    def tearDown(self):
        self.temp.cleanup()

    def consent(self, **changes):
        record = {**donor.agreement("Ana Reyes", "2026-12-03"), "agreed": True, **changes}
        path = self.root / "consent.json"
        path.write_text(json.dumps(record))
        return path

    def test_the_form_starts_unagreed_and_says_what_its_for(self):
        form = donor.agreement("Ana Reyes", "2026-12-03")
        self.assertFalse(form["agreed"])                              # theirs to set, never ours
        self.assertIn("Luma will never say it is me", form["words"])
        self.assertIn("take this back at any time", form["words"])

    def test_no_voice_without_their_whole_agreement(self):
        for bad in ({"agreed": False}, {"agreed": "yes"}, {"name": " "}, {"agreed_on": ""}, {"words": "ok"}, {"version": 0}):
            with self.assertRaisesRegex(ValueError, "agreement isn't complete"):
                donor.install(self.clip, self.consent(**bad), self.where)
            self.assertIsNone(donor.reference(self.where))
        with self.assertRaisesRegex(ValueError, "agreement file"):
            donor.install(self.clip, self.root / "missing.json", self.where)

    def test_a_poor_recording_isnt_brought_in_even_with_a_yes(self):
        with self.assertRaisesRegex(ValueError, "another take"):
            donor.install(recording(self.root / "short.wav", seconds=5), self.consent(), self.where)
        self.assertIsNone(donor.reference(self.where))

    def test_with_both_its_in_and_the_agreement_is_about_this_very_recording(self):
        donor.install(self.clip, self.consent(), self.where)
        self.assertEqual(donor.reference(self.where), self.where / "voice.wav")
        self.assertEqual(donor.status(self.where)["name"], "Ana Reyes")
        recording(self.where / "voice.wav", seconds=31)               # someone swaps the recording under the agreement
        self.assertIsNone(donor.reference(self.where))
        self.assertFalse(donor.status(self.where)["in_use"])

    def test_an_agreement_edited_afterwards_stops_the_voice(self):
        donor.install(self.clip, self.consent(), self.where)
        kept = self.where / "consent.json"
        kept.write_text(json.dumps({**json.loads(kept.read_text()), "words": donor.CONSENT + " And for anything else."}))
        self.assertIsNone(donor.reference(self.where))

    def test_taken_back_and_everything_is_gone(self):
        donor.install(self.clip, self.consent(), self.where)
        self.assertTrue(donor.remove(self.where))
        self.assertFalse(self.where.exists())
        self.assertIsNone(donor.reference(self.where))
        self.assertFalse(donor.remove(self.where))


class LumaLearnsIt(unittest.TestCase):
    def test_the_new_voice_learns_a_persons_recording_only_while_its_there(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.dict(os.environ, {"LUMA_NATURAL_DIR": temp}):
            root = Path(temp)
            self.assertFalse(natural.learns_a_voice("expressive"))    # as Luma comes: its own voice, nobody's recording
            consent = root / "c.json"
            consent.write_text(json.dumps({**donor.agreement("Ana Reyes", "2026-12-03"), "agreed": True}))
            donor.install(recording(root / "take.wav"), consent)
            self.assertTrue(natural.learns_a_voice("expressive"))
            self.assertEqual(natural.NaturalVoice().reference(), root / "donor" / "voice.wav")
            donor.remove()
            self.assertFalse(natural.learns_a_voice("expressive"))

    def test_the_script_to_read_borrows_nothing_from_a_test(self):
        tested = (Path(__file__).resolve().parents[1] / "data" / "human_eval_v2.jsonl").read_text().lower()
        for line in donor.SCRIPT:
            self.assertNotIn(line.lower(), tested)
        self.assertGreaterEqual(sum(len(line.split()) for line in donor.SCRIPT), 90)   # about a minute read aloud


if __name__ == "__main__":
    unittest.main()
