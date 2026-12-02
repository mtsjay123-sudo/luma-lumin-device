"""The listening page for the fifty blind voice pairs (scripts/pairs_page.py, game plan B6): it counts the way
`voice_audition.py tally` counts, and nothing on it says which one is toned before all fifty are answered."""
import base64
import json
import random
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import pairs_page  # noqa: E402
import voice_audition  # noqa: E402

PAIRS = ROOT.parent / "demo" / "voices" / "pairs"
HEARD = """Input #0, mp3, from 'pair-01.mp3':
  Duration: 00:00:07.49, start: 0.025057, bitrate: 48 kb/s
[silencedetect @ 0x1] silence_start: 2.70
[silencedetect @ 0x1] silence_end: 4.60 | silence_duration: 1.90
[silencedetect @ 0x1] silence_start: 6.31
[silencedetect @ 0x1] silence_end: 7.49 | silence_duration: 1.18
"""


class WhereAEndsAndBStarts(unittest.TestCase):
    def test_the_gap_in_the_middle_is_the_one_and_never_the_quiet_at_the_end(self):
        self.assertEqual(pairs_page.halves(HEARD), (2.7, 4.6))

    def test_a_recording_with_no_gap_is_refused(self):
        with self.assertRaises(ValueError):
            pairs_page.halves("Duration: 00:00:05.00\n[silencedetect] silence_start: 4.2\n[silencedetect] silence_end: 5.0\n")

    @unittest.skipUnless(shutil.which("ffmpeg") and (PAIRS / "pair-01.mp3").exists(), "needs ffmpeg and the recordings")
    def test_on_a_real_recording(self):
        a_end, b_start = pairs_page.listen(PAIRS / "pair-01.mp3")
        self.assertTrue(1.0 < a_end < b_start < 7.0)
        self.assertGreater(b_start - a_end, 1.0)


@unittest.skipUnless((PAIRS / "KEY.json").exists(), "needs the key the pairs were made with")
class ThePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = json.loads((PAIRS / "KEY.json").read_text())["toned"]
        cls.data = pairs_page.data(PAIRS, gaps=lambda path: (2.5, 4.5))
        cls.page = pairs_page.page(cls.data)

    def test_every_pair_is_there_with_its_line_and_its_mood(self):
        self.assertEqual(len(self.data["pairs"]), 50)
        self.assertEqual([(p["mood"], p["text"]) for p in self.data["pairs"]], voice_audition.PAIRS)
        self.assertEqual(self.data["bar"], voice_audition.BAR)

    def test_nothing_on_the_page_says_which_is_which_at_a_glance(self):
        letters = "".join(self.key[name] for name in sorted(self.key))
        self.assertNotIn(letters, self.page)
        self.assertNotIn('"toned"', self.page)
        self.assertEqual(base64.b64decode(self.data["k"]).decode()[::-1], letters)
        for p in self.data["pairs"]:
            self.assertEqual(set(p), {"n", "mood", "text", "src", "a_end", "b_start"}, "no row carries its own answer")

    def test_it_is_a_page_the_way_a_published_page_has_to_be(self):
        self.assertTrue(self.page.lstrip().startswith("<title>"))
        self.assertIsNone(re.search(r"<!doctype|<(?:html|head|body)[\s>]", self.page, re.I))
        outside = set(re.findall(r"""(?:src|href)=["'](https?://[^"'/]+)""", self.page))
        self.assertEqual(outside, {"https://fonts.googleapis.com"}, "its two fonts and nothing else from outside")
        body = self.page.split("const DATA = ", 1)[1].split(";\n", 1)[0]
        self.assertNotIn("<", body)
        self.assertEqual(json.loads(body), self.data)

    def test_no_word_on_it_calls_luma_a_machine(self):
        words = re.sub(r"<script>.*?</script>|<style>.*?</style>", " ", self.page, flags=re.S)
        self.assertIsNone(re.search(r"\b(?:AI|assistant|chatbot|robot|program)\b", words))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_it_counts_the_way_the_tally_command_counts(self):
        counts = self.page.split("/*TALLY*/", 1)[1].split("/*END*/", 1)[0]
        rng = random.Random(6)
        tries = [[rng.choice(["a", "b", "-", "A", "B", ""]) for _ in range(50)] for _ in range(40)]
        tries += [[self.key[name] for name in sorted(self.key)], ["-"] * 50, ["a"] * 50, ["a"] * 30]
        script = counts + f"\nconst key = {json.dumps(self.key)};\nconsole.log(JSON.stringify({json.dumps(tries)}.map((p) => tally(key, p, {voice_audition.BAR}))));"
        theirs = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
        for picks, got in zip(tries, theirs):
            if len(picks) != 50:
                continue  # the command refuses a short list; the page never has one to count
            want = voice_audition.tally({"toned": self.key}, picks)
            self.assertEqual({k: got[k] for k in ("won", "of", "no_difference", "share", "passed")},
                             {k: want[k] for k in ("won", "of", "no_difference", "share", "passed")}, picks)


if __name__ == "__main__":
    unittest.main()
