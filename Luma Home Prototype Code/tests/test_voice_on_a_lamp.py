"""The voice the owner likes best, off a Mac (Dec 4: heard blind, picked 8 of 8, "the best of all voices"). It ran only
on Apple Silicon, through mlx-audio. A lamp has an NVIDIA chip, so the voice's own process can now load the same model
(Chatterbox-Turbo, MIT) in PyTorch when mlx-audio isn't there: on the graphics chip when there is one, else on the
processor. Nothing else changes: it's asked for the same way, it has to make speech faster than it's spoken or the
classic voice keeps talking, and a crash is still only that process.

Tested with stand-ins for the model. Not proven: a real lamp. On GitHub's machines (a processor, no graphics chip) the
real model is loaded through this path and timed: scripts/voice_audition.py, chatterbox-turbo-luma."""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from luma.audio import natural, tts

FAKE_TORCH = textwrap.dedent('''
    import contextlib, os

    class cuda:
        @staticmethod
        def is_available():
            return bool(os.environ.get("FAKE_CUDA"))

    @contextlib.contextmanager
    def inference_mode():
        yield
''')

FAKE_CHATTERBOX = textwrap.dedent('''
    import os, time
    import numpy as np

    class Wave:
        def __init__(self, samples):
            self.samples = samples
        def squeeze(self): return self
        def detach(self): return self
        def cpu(self): return self
        def numpy(self): return self.samples

    class ChatterboxTurboTTS:
        sr = 24000
        def __init__(self, device):
            self.device, self.taught = device, None
        @classmethod
        def from_pretrained(cls, device="cpu"):
            if os.environ.get("FAKE_NO_MODEL"):
                raise OSError("couldn't fetch the model")
            return cls(device)
        def prepare_conditionals(self, path):
            self.taught = path
        def generate(self, text, audio_prompt_path=None):
            if os.environ.get("FAKE_LOG"):
                with open(os.environ["FAKE_LOG"], "a") as log:
                    log.write(repr((self.device, self.taught, audio_prompt_path, text)) + chr(10))
            seconds = 0.25 + 0.06 * len(text)
            if os.environ.get("FAKE_SLOW"):
                time.sleep(seconds * 1.5)
            t = np.arange(int(self.sr * seconds)) / self.sr
            return Wave((0.2 * np.sin(2 * np.pi * 220 * t)).astype("float32")[None, :])
''')


def make_lamp_python(root, chatterbox=True):
    """A Python with no mlx-audio in it: with the model's PyTorch build (stand-ins), or with nothing at all."""
    env = root / ("lamp-env" if chatterbox else "bare-env")
    subprocess.run([sys.executable, "-m", "venv", "--system-site-packages", str(env)], check=True, capture_output=True)
    python = env / "bin" / "python"
    site = Path(subprocess.run([str(python), "-c", "import site; print(site.getsitepackages()[0])"], check=True, capture_output=True, text=True).stdout.strip())
    (site / "mlx_audio.py").write_text("raise ImportError('no mlx on this computer')\n")      # whatever the machine the tests run on has
    if chatterbox:
        (site / "torch").mkdir()
        (site / "torch" / "__init__.py").write_text(FAKE_TORCH)
        (site / "chatterbox").mkdir()
        (site / "chatterbox" / "__init__.py").write_text("")
        (site / "chatterbox" / "tts_turbo.py").write_text(FAKE_CHATTERBOX)
    else:
        (site / "chatterbox.py").write_text("raise ImportError('not installed')\n")
    return python


@unittest.skipUnless(sys.platform != "win32", "posix venv layout")
class OnALamp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        try:
            cls.python = make_lamp_python(cls.root)
            cls.bare = make_lamp_python(cls.root, chatterbox=False)
        except Exception as error:
            raise unittest.SkipTest(f"can't make a venv: {error}")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.log = Path(self.home.name) / "said.log"
        self.env = mock.patch.dict(os.environ, {"LUMA_VOICE_PYTHON": str(self.python), "LUMA_NATURAL_DIR": self.home.name, "FAKE_LOG": str(self.log)})
        self.env.start()
        for name in ("FAKE_CUDA", "FAKE_SLOW", "FAKE_NO_MODEL", "LUMA_VOICE_REFERENCE"):
            os.environ.pop(name, None)
        natural._voice = None
        self.ref = Path(self.home.name) / "ref.wav"
        tts.silence(str(self.ref), ms=1200)

    def tearDown(self):
        if natural._voice:
            natural._voice.stop()
        natural._voice = None
        self.env.stop()
        self.home.cleanup()

    def prepared(self, engine="expressive", voice="luma"):
        v = natural.voice()
        with mock.patch.object(v, "reference", return_value=self.ref):
            return v, v.prepare(engine, voice)

    def test_with_no_mlx_it_loads_the_same_model_in_pytorch_and_talks(self):
        v, status = self.prepared()
        self.assertEqual(status["state"], "ready", status)
        self.assertEqual(status["engine"], "expressive")
        self.assertIn("chatterbox-turbo", status["model"].lower())
        self.assertIn("pytorch", status["model"].lower())
        self.assertTrue(status["laughs"])
        self.assertEqual(status["device"], "cpu")                           # no graphics chip here: the processor
        pcm, rate = v.say("Not gonna lie, that's crazy [laugh]")
        self.assertEqual(rate, 24000)
        self.assertGreater(len(pcm), 2400)
        self.assertIn("[laugh]", self.log.read_text())                      # the laugh is handed over as it is on a Mac

    def test_on_a_graphics_chip_when_there_is_one(self):
        with mock.patch.dict(os.environ, {"FAKE_CUDA": "1"}):
            v, status = self.prepared()
        self.assertEqual((status["state"], status["device"]), ("ready", "cuda"), status)
        self.assertIn("'cuda'", self.log.read_text())

    def test_it_speaks_as_itself_and_is_taught_the_male_voice_when_thats_the_choice(self):
        v, status = self.prepared()
        self.assertEqual(status["state"], "ready")
        self.assertIn("None, None", self.log.read_text().splitlines()[-1])  # nothing taught, nothing handed over: its own voice
        v.stop()
        natural._voice = None
        self.log.unlink()
        v, status = self.prepared(voice="male")
        self.assertEqual(status["state"], "ready", status)
        self.assertIn(repr(str(self.ref)), self.log.read_text().splitlines()[-1])   # taught once, up front

    def test_too_slow_and_the_classic_voice_keeps_talking(self):
        with mock.patch.dict(os.environ, {"FAKE_SLOW": "1"}):
            v, status = self.prepared()
        self.assertEqual(status["state"], "slow", status)
        self.assertFalse(natural.speaking())
        self.assertTrue(status["tried"] and all(t["speed"] > natural.MAX_RTF for t in status["tried"]), status)

    def test_a_model_that_cant_be_fetched_or_isnt_installed_fails_quietly(self):
        with mock.patch.dict(os.environ, {"FAKE_NO_MODEL": "1"}):
            v, status = self.prepared()
        self.assertEqual(status["state"], "failed", status)
        self.assertFalse(natural.speaking())
        v.stop()
        natural._voice = None
        with mock.patch.dict(os.environ, {"LUMA_VOICE_PYTHON": str(self.bare)}):
            v, status = self.prepared()
            self.assertEqual(status["state"], "failed", status)
            self.assertIn("mlx-audio", status["note"])                      # says what's missing, in words
            self.assertFalse(natural.speaking())

    def test_only_this_voice_has_a_pytorch_build(self):
        v = natural.voice()
        with mock.patch.object(v, "reference", return_value=self.ref):
            status = v.prepare("studio")
        self.assertEqual((status["state"], status["engine"]), ("ready", "expressive"), status)   # asked for another, it's still this one that loads

    def test_as_luma_comes_a_lamp_isnt_asked_to(self):
        """Nothing is fetched unless someone set the voice's own Python up and pointed Luma at it."""
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("LUMA_VOICE_PYTHON", None)
            os.environ.pop("LUMA_VOICE_ENV", None)
            with mock.patch.object(natural.sys, "platform", "linux"):
                self.assertFalse(natural.supported())
                self.assertEqual(natural.NaturalVoice().prepare("expressive")["state"], "off")


class TheRecordingOnGitHub(unittest.TestCase):
    """One job loads the real model through this path and times it. A commit can ask for only some of the voices, so
    the recordings the owner already picked from aren't made again (these models sample: no two takes are the same)."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        root = Path(__file__).resolve().parents[1]
        cls.workflow = (root.parent / ".github" / "workflows" / "voice-audition.yml").read_text()
        cls.source = (root / "scripts" / "voice_audition.py").read_text()
        spec = importlib.util.spec_from_file_location("which_voices", root / "scripts" / "which_voices.py")
        cls.which = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.which)

    def test_the_voice_is_recorded_through_lumas_own_process_and_timed(self):
        self.assertIn('"chatterbox-turbo-luma"', self.source)
        self.assertIn("chatterbox-turbo-luma", self.workflow)
        self.assertIn("LUMA_VOICE_PYTHON", self.source)                    # the voice's own process, not the model called directly
        self.assertIn("for each second said", self.source)                 # every voice's notes say how long it took

    def test_a_commit_can_ask_for_only_some_voices(self):
        every = ["kokoro", "chatterbox-turbo", "chatterbox-turbo-luma", "mix-dusk"]
        self.assertEqual(self.which.asked("Time the voice on a lamp's path [only: chatterbox-turbo-luma]", every), ["chatterbox-turbo-luma"])
        self.assertEqual(self.which.asked("two of them [only: mix-dusk, kokoro]", every), ["kokoro", "mix-dusk"])   # in the workflow's own order
        self.assertEqual(self.which.asked("An ordinary commit", every), every)
        self.assertEqual(self.which.asked("", every), every)
        self.assertEqual(self.which.asked(None, every), every)

    def test_a_name_that_isnt_a_voice_is_never_run(self):
        every = ["kokoro", "mix-dusk"]
        self.assertEqual(self.which.asked("[only: $(rm -rf /), kokoro]", every), ["kokoro"])
        self.assertEqual(self.which.asked("[only: nothing-like-this]", every), every)       # nothing it knows: all of them, as before
        self.assertEqual(self.which.asked('[only: "]; echo', every), every)

    def test_the_workflow_asks_it_and_every_voice_is_still_named_there(self):
        self.assertIn("scripts/which_voices.py", self.workflow)
        self.assertIn("fromJSON(needs.which.outputs.engines)", self.workflow)
        self.assertIn("MESSAGE: ${{ github.event.head_commit.message }}", self.workflow)   # handed over as a value, never pasted into a command
        import importlib.util
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location("voice_audition", root / "scripts" / "voice_audition.py")
        audition = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(audition)
        for name in audition.ENGINES:
            self.assertIn(name, self.workflow, name)


if __name__ == "__main__":
    unittest.main()
