"""The page a voice is chosen on by ear (scripts/voices_page.py): today's voice and the four made in code, as A to E."""
import base64
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import voices_page  # noqa: E402

from luma.audio import tts  # noqa: E402

SAID = [("hello", 1.0, "Hey. It's good to hear you."), ("memory", 1.4, "Your mom's birthday is June 3."), ("friend", 1.2, "That one's actually really good"),
        ("thinking", 1.1, "Hmm I'd go with the blue one."), ("stumble", 1.3, "It's, it's a lot to carry."), ("breath", 1.0, "You care how it lands."),
        ("rough_day", 1.5, "Oof. In front of everyone?"), ("what_are_you", 1.2, "I'm Luma. A presence, not a person.")]
NAMES = {"af_bella": "Bella", "af_nicole": "Nicole", "af_aoede": "Aoede", "af_sarah": "Sarah", "bf_emma": "Emma", "am_fenrir": "Fenrir"}


def recording(folder: Path, stem: str, pitch: float):
    """Eight tones with 1.2 s of quiet between them and a short pause inside the third, as an mp3 with its notes."""
    rate, samples = 16000, []
    for i, (_, seconds, _) in enumerate(SAID):
        for n in range(int(seconds * rate)):
            inside = (i == 2 and 0.5 * rate < n < 0.9 * rate) or (i == 6 and 0.3 * rate < n < 1.3 * rate and pitch > 300)
            # a pause inside a line isn't a gap between lines, even a long breath of a second (one voice takes one)
            samples.append(0 if inside else int(9000 * math.sin(2 * math.pi * pitch * n / rate)))
        samples += [0] * int(1.2 * rate)
    with wave.open(str(folder / f"{stem}.wav"), "wb") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(rate)
        out.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(folder / f"{stem}.wav"), "-codec:a", "libmp3lame", "-q:a", "5", str(folder / f"{stem}.mp3")], check=True)
    (folder / f"{stem}.wav").unlink()
    (folder / f"{stem}.md").write_text(f"# {stem}: the same eight lines\n\n" + "".join(f"- **{k}** ({s:.1f} s): {t}\n" for k, s, t in SAID))


class ThePage(unittest.TestCase):
    def test_what_each_voice_is_made_of_is_what_the_code_mixes(self):
        self.assertEqual(sorted(voices_page.PAGES["mixes"]["voices"]), sorted(["today", *tts.MIXES]))
        for name, parts in tts.MIXES.items():
            total = sum(parts.values())
            want = []
            for voice, share in sorted(parts.items(), key=lambda kv: -kv[1]):
                want.append(f"{round(100 * share / total)}% " + ("the classic voice" if voice == tts.VOICE_PROFILES[tts.DEFAULT_VOICE]["voice"] else NAMES[voice]))
            self.assertEqual(voices_page.VOICES[name]["made"], ", ".join(want), name)
            self.assertEqual(voices_page.VOICES[name]["file"], f"mix-{name}")

    def test_a_sound_one_voice_makes_isnt_a_different_line(self):
        with tempfile.TemporaryDirectory() as temp:
            notes = Path(temp) / "v.md"
            notes.write_text("- **friend** (7.3 s): That one's actually really good [laugh]\n- **hello** (2.7 s): Hey. It's good to hear you.\n")
            self.assertEqual(voices_page.lines(notes), [("friend", 7.3, "That one's actually really good"), ("hello", 2.7, "Hey. It's good to hear you.")])

    def test_every_page_names_voices_the_audition_records_and_keeps_its_own_letters(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("voice_audition", ROOT / "scripts" / "voice_audition.py")
        audition = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(audition)
        for name, page in voices_page.PAGES.items():
            self.assertLessEqual(len(page["voices"]), 5, name)
            self.assertIn(page["base"], page["voices"], name)
            for voice in page["voices"]:
                self.assertIn(voices_page.VOICES[voice]["file"], audition.ENGINES, voice)
            self.assertEqual(sorted(voices_page.shuffled(name)), sorted(page["voices"]))
        self.assertEqual(len({page["keep"] for page in voices_page.PAGES.values()}), len(voices_page.PAGES))
        self.assertEqual(voices_page.same_words("on a Sunday... because you care."), voices_page.same_words("on a Sunday, because you care"))

    def test_the_letters_never_move_and_the_key_isnt_readable_at_a_glance(self):
        order = voices_page.shuffled()
        self.assertEqual(order, voices_page.shuffled())
        self.assertEqual(sorted(order), sorted(voices_page.PAGES["mixes"]["voices"]))
        key = voices_page.hidden(order)
        for name in voices_page.VOICES:
            self.assertNotIn(name, key)
        self.assertEqual(base64.b64decode(key).decode()[::-1].split(","), order)

    def test_the_page_says_nothing_about_which_is_which_outside_its_key(self):
        page = (ROOT / "scripts" / "voices_page.html").read_text()
        self.assertEqual(page.count("/*DATA*/"), 1)
        for name in ("Ember", "Tide", "Hearth", "Dusk", "mix-", "kokoro"):
            self.assertNotIn(name, page)
        self.assertNotRegex(page, r"\bAI\b|assistant")                  # rule 1 holds on a page about its voice too

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg isn't here")
    def test_five_recordings_become_forty_clips_and_a_page(self):
        with tempfile.TemporaryDirectory() as temp:
            voices, out = Path(temp) / "voices", Path(temp) / "out"
            voices.mkdir()
            for i, spec in enumerate(voices_page.VOICES.values()):
                recording(voices, spec["file"], 220.0 + 40 * i)
            voices_page.main(voices, out)
            clips = sorted(p.name for p in (out / "audio").glob("*.mp3"))
            self.assertEqual(clips, sorted(f"{letter}-{n}.mp3" for letter in "abcde" for n in range(1, 9)))
            for n, (_, seconds, _) in enumerate(SAID, 1):               # each clip is its line, not its neighbour's
                got = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out / "audio" / f"a-{n}.mp3")],
                                           capture_output=True, text=True, check=True).stdout)
                self.assertAlmostEqual(got, seconds, delta=0.5, msg=n)
            page = (out / "index.html").read_text()
            data = json.loads(re.search(r"const DATA = (\{.*?\});\n", page, re.S).group(1))
            self.assertEqual([line["text"] for line in data["lines"]], [t for _, _, t in SAID])
            self.assertEqual(sorted(data["voices"]), sorted(voices_page.PAGES["mixes"]["voices"]))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg isn't here")
    def test_the_page_for_a_mac_has_two_voices_and_its_own_letters(self):
        self.assertEqual(sorted(voices_page.shuffled("mac")), ["dusk", "turbo"])
        self.assertEqual(voices_page.shuffled("mac"), voices_page.shuffled("mac"))
        with tempfile.TemporaryDirectory() as temp:
            voices, out = Path(temp) / "voices", Path(temp) / "out"
            voices.mkdir()
            for i, name in enumerate(voices_page.PAGES["mac"]["voices"]):
                recording(voices, voices_page.VOICES[name]["file"], 220.0 + 120 * i)      # the second takes a long breath mid-line
            voices_page.main(voices, out, "mac")
            self.assertEqual(sorted(p.name for p in (out / "audio").glob("*.mp3")), sorted(f"{letter}-{n}.mp3" for letter in "ab" for n in range(1, 9)))
            page = (out / "index.html").read_text()
            self.assertIn("<title>Dusk or the New Voice</title>", page)
            self.assertNotIn("/*", page.split("<script>")[0].split("</style>")[1])       # every mark was filled in
            data = json.loads(re.search(r"const DATA = (\{.*?\});\n", page, re.S).group(1))
            self.assertEqual((data["order_n"], data["base"], sorted(data["voices"])), (2, "turbo", ["dusk", "turbo"]))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg isn't here")
    def test_a_voice_that_isnt_the_same_eight_lines_stops_the_build(self):
        with tempfile.TemporaryDirectory() as temp:
            voices = Path(temp) / "voices"
            voices.mkdir()
            for i, spec in enumerate(voices_page.VOICES.values()):
                recording(voices, spec["file"], 220.0 + 40 * i)
            notes = voices / "mix-tide.md"
            notes.write_text(notes.read_text().replace("June 3", "June 4"))
            with self.assertRaises(SystemExit):
                voices_page.main(voices, Path(temp) / "out")


if __name__ == "__main__":
    unittest.main()
