"""How a piece of a reply is told it ends, for a voice that makes its own melody (tts.told_how_it_ends; the owner, Dec 4:
"the ends need better tones so they know how to end pitch wise"). Luma hands the newer voice a reply a piece at a time;
a piece cut from the middle of a sentence came with nothing to say the sentence goes on, and a last piece could lose its
full stop to a laugh. Nothing has been heard: as Luma comes it speaks as it did, and the three ways are recorded on
GitHub for the owner's ear (scripts/voice_audition.py: chatterbox-turbo-cut, -ends, -whole)."""
import importlib.util
import os
import unittest
from pathlib import Path
from unittest import mock

from luma.audio import feel, tts

ROOT = Path(__file__).resolve().parents[1]
SUNDAY = "It's more than most people manage on a Sunday, because you care how it lands."
ALBUM = "ngl that album is kinda mid, but the second track? That one's actually really good lol."


def said(text, ends, expressive=True, mood="neutral"):
    feel.set_mood(mood)
    try:
        return [words for words, _ in tts.speech_plan(text, expressive=expressive, ends=ends)]
    finally:
        feel.set_mood("neutral")


class HowItEnds(unittest.TestCase):
    def test_as_luma_comes_nothing_changes(self):
        self.assertNotIn("LUMA_VOICE_ENDS", os.environ)
        self.assertEqual(said(SUNDAY, None), ["It's more than most people manage on a Sunday", "because you care how it lands."])
        self.assertEqual(said(SUNDAY, None), said(SUNDAY, ""))

    def test_a_piece_that_goes_on_gets_a_comma_and_one_that_ends_a_full_stop(self):
        self.assertEqual(said(SUNDAY, "told"), ["It's more than most people manage on a Sunday,", "because you care how it lands."])
        self.assertEqual(said(ALBUM, "told", mood="playful"),
                         ["Not gonna lie,", "that album is kinda mid, but the second track? That one's actually really good.", "[laugh]"])

    def test_said_whole_a_sentence_is_one_piece_and_a_breath_is_a_trailing_off(self):
        self.assertEqual(said(SUNDAY, "whole"), ["It's more than most people manage on a Sunday... because you care how it lands."])
        self.assertEqual(said(ALBUM, "whole", mood="playful"),
                         ["Not gonna lie, that album is kinda mid, but the second track? That one's actually really good.", "[laugh]"])
        self.assertEqual(said("That was a lot to sit through — and you stayed anyway.", "whole"), ["That was a lot to sit through, and you stayed anyway."])

    def test_a_question_keeps_its_question_mark_and_whole_sentences_stay_apart(self):
        self.assertEqual(said("wait, you actually finished the whole thing in one night?", "whole", mood="playful"),
                         ["Wait, you actually finished the whole thing in one night?"])
        for ends in ("told", "whole"):
            self.assertEqual(said("Oof. In front of everyone? That would sting for anybody.", ends), said("Oof. In front of everyone? That would sting for anybody.", ""))

    def test_a_laugh_and_a_thinking_sound_stay_as_they_are(self):
        plan = [("Hmm", 556), ("I'd go with the blue one", 300), ("[laugh]", 200), ("it suits you", 250)]
        self.assertEqual([w for w, _ in tts.told_how_it_ends(plan)], ["Hmm", "I'd go with the blue one.", "[laugh]", "it suits you."])
        self.assertEqual([w for w, _ in tts.told_how_it_ends(plan, whole=True)], ["Hmm", "I'd go with the blue one.", "[laugh]", "it suits you."])

    def test_the_classic_voice_is_never_touched(self):
        for ends in ("told", "whole"):
            self.assertEqual(said(SUNDAY, ends, expressive=False), said(SUNDAY, "", expressive=False))
        with mock.patch.dict(os.environ, {"LUMA_VOICE_ENDS": "whole"}):
            self.assertEqual(said(SUNDAY, None, expressive=False), said(SUNDAY, "", expressive=False))
            self.assertEqual(said(SUNDAY, None), said(SUNDAY, "whole"))                # the switch, for when the owner has picked

    def test_the_pause_after_a_sentence_said_whole_is_the_one_that_ended_it(self):
        feel.set_mood("neutral")
        cut, whole = tts.speech_plan(SUNDAY, expressive=True, ends=""), tts.speech_plan(SUNDAY, expressive=True, ends="whole")
        self.assertEqual(whole[-1][1], cut[-1][1])


class TheAudition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("voice_audition", ROOT / "scripts" / "voice_audition.py")
        cls.audition = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.audition)
        cls.workflow = (ROOT.parent / ".github" / "workflows" / "voice-audition.yml").read_text()

    def test_every_line_for_the_listen_is_one_luma_cuts(self):
        self.assertEqual(len(self.audition.ENDS_LINES), 8)
        for name, mood, text in self.audition.ENDS_LINES:
            self.assertNotEqual(said(text, "", mood=mood), said(text, "whole", mood=mood), name)

    def test_the_three_ways_and_the_three_male_versions_are_recorded(self):
        for name in ("chatterbox-turbo-cut", "chatterbox-turbo-ends", "chatterbox-turbo-whole", *(f"chatterbox-turbo-male-{w}" for w in self.audition.MALE)):
            self.assertIn(name, self.audition.ENGINES)
            self.assertIn(name, self.workflow)
        self.assertEqual(sorted(self.audition.MALE), ["a", "b", "c"])
        for which, spelled in self.audition.MALE.items():
            parts = tts.recipe(spelled)
            self.assertTrue(all(voice.startswith(("am_", "bm_")) for voice in parts), which)   # made of the classic voice's male voices
        self.assertIn("contains(matrix.engine, '-male-')", self.workflow)                # those jobs need the classic voice too

    def test_a_human_test_line_isnt_in_the_listen(self):
        import json
        said_there = set()
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said_there |= {str(row.get("said") or "").lower()} | {str(t if isinstance(t, str) else (t.get("said") or t.get("user") or "")).lower() for t in row.get("turns", [])}
        for _, _, text in self.audition.ENDS_LINES:
            self.assertNotIn(text.lower(), said_there)


if __name__ == "__main__":
    unittest.main()
