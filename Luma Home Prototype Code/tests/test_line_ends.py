"""How a piece of a reply is told it ends, for a voice that makes its own melody (tts.told_how_it_ends; the owner, Dec 4:
"the ends need better tones so they know how to end pitch wise"). Luma hands the newer voice a reply a piece at a time;
a piece cut from the middle of a sentence came with nothing to say the sentence goes on, and a last piece could lose its
full stop to a laugh. The three ways were recorded on GitHub (scripts/voice_audition.py: chatterbox-turbo-cut, -ends,
-whole) and heard blind by the owner the same day: they picked "told" on 7 of 8 lines and overall, so that's how the
newer voice is handed a reply now (tts.CHOSEN_ENDS). LUMA_VOICE_ENDS=cut is as it was."""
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
    def test_as_luma_comes_the_newer_voice_is_told_how_each_piece_ends(self):
        self.assertNotIn("LUMA_VOICE_ENDS", os.environ)
        self.assertEqual(tts.CHOSEN_ENDS, "told")                                      # the owner's ear, Dec 4: 7 of 8 lines and overall
        self.assertEqual(said(SUNDAY, None), ["It's more than most people manage on a Sunday,", "because you care how it lands."])
        self.assertEqual(said(SUNDAY, None), said(SUNDAY, "told"))

    def test_as_it_was_is_one_word_away(self):
        was = ["It's more than most people manage on a Sunday", "because you care how it lands."]
        self.assertEqual(said(SUNDAY, ""), was)
        for word in ("cut", "off", "none", "CUT "):
            with mock.patch.dict(os.environ, {"LUMA_VOICE_ENDS": word}):
                self.assertEqual(said(SUNDAY, None), was, word)
        with mock.patch.dict(os.environ, {"LUMA_VOICE_ENDS": "something nobody wrote"}):
            self.assertEqual(said(SUNDAY, None), said(SUNDAY, "told"))                 # a word Luma doesn't know isn't a way to speak

    def test_a_clause_handed_over_before_its_sentence_is_finished_is_never_said_as_an_ending(self):
        """While a brain is still writing, the first thing spoken can be the reply's first clause ("Oh no,": SentenceBuffer,
        first_clause). Told how it ends, that clause was given a full stop: said as if the sentence were over."""
        for clause, kept in (("Oh no,", "Oh no,"), ("Okay, so:", "Okay, so:"), ("Honestly;", "Honestly;"), ("wait -", "Wait,"), ("Well —", "Well,")):
            for ends in (None, "told", "whole"):
                self.assertEqual(said(clause, ends), [kept], (clause, ends))
        from luma.llm.streaming import SentenceBuffer
        buffer, pieces = SentenceBuffer(first_clause=True), []
        for delta in ("Oh no, that sounds ", "like a rough one. Do you want to ", "talk about it, or should I just stay?"):
            pieces += buffer.feed(delta)
        pieces += buffer.flush()
        self.assertEqual(pieces[0], "Oh no,")
        spoken = [words for piece in pieces for words in said(piece, None)]
        self.assertEqual(spoken[0], "Oh no,")
        self.assertTrue(spoken[-1].endswith("?"))
        self.assertEqual(said("That one's actually really good", None), ["That one's actually really good."])   # a last piece that only lost its stop still ends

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
        self.assertEqual(said(SUNDAY, None, expressive=False), said(SUNDAY, "", expressive=False))     # as Luma comes, too
        with mock.patch.dict(os.environ, {"LUMA_VOICE_ENDS": "whole"}):
            self.assertEqual(said(SUNDAY, None, expressive=False), said(SUNDAY, "", expressive=False))
            self.assertEqual(said(SUNDAY, None), said(SUNDAY, "whole"))                # the other way they heard, still a word away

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

    def test_the_recording_of_how_it_was_is_still_how_it_was(self):
        """The three ways the owner heard have to stay three ways, now that one of them is how Luma comes."""
        source = (ROOT / "scripts" / "voice_audition.py").read_text()
        self.assertIn('"chatterbox-turbo-cut": lambda: chatterbox(turbo=True, ends="cut")', source)
        self.assertIn('ends="told"', source)
        self.assertIn('ends="whole"', source)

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
