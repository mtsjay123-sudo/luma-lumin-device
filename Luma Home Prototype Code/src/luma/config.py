from pathlib import Path
import os
import sys
import ctypes.util

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = REPO_ROOT / "data"
MODELS_DIR = REPO_ROOT / "models"
# The brain a Luma comes with: Qwen3 4B (Apache-2.0), the one every test is run on. Until Dec 9 this pointed at Llama
# 3.2 3B, whose license isn't MIT, Apache-2.0 or BSD (rule 7). The name of the setting is older than the brain: "llama"
# here is the engine that runs it (llama.cpp), not the model. Select another tested GGUF with LUMA_MODEL_PATH.
DEFAULT_LLAMA_MODEL_PATH = MODELS_DIR / "qwen3-4b" / "Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
LLAMA_MODEL_PATH = Path(os.environ.get("LUMA_MODEL_PATH") or DEFAULT_LLAMA_MODEL_PATH).expanduser()


def _model_int(name, default, minimum, maximum):
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError as error:
        raise ValueError(f"{name} must be an integer.") from error
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}.")
    return value


BUDGET_PARTS = ("looks", "rewrite", "notes", "window")


def as_budget(part):
    """Whether this part of a turn goes the $250 device's way: always on a $250 device (LUMA_DEVICE_TIER=budget), and on
    a computer only for the parts LUMA_BUDGET_PARTS names. That list is for measuring which of the computer's extras costs
    a brain (runs 120 and 121, Dec 9: the stock 4B scored lower with all of them than with none): "looks" (think first,
    weigh it out, the deeper second look), "rewrite" (a brain rewrites a message with a time in it into an instruction),
    "notes" (the notes cut to what matters), "window" (4,096 tokens of conversation, not 8,192). Nothing in Luma sets it."""
    if os.environ.get("LUMA_DEVICE_TIER", "").strip().lower() == "budget":
        return True
    return part in {p.strip() for p in os.environ.get("LUMA_BUDGET_PARTS", "").lower().split(",") if p.strip()}


def quick():
    """The first word as soon as it can be said (the owner, Dec 15: "we need almost instant responses"). Measured on a Mac
    Studio with the stock 4B, the same nine things said: 3.6 s to the first word in the middle as a computer used to answer
    (0.5 to 9.1), 0.8 s this way (0.4 to 1.6). Two things did it. One trip to the brain before the first word (no thinking
    it over first, no four takes and a judge, no rewrite of a message for a time alone, no deeper second look), which is
    how a $250 device always answered and how every human-test run but four was made. And a quick side question keeps
    Luma's steady instructions in the engine's memory, so the reply after it doesn't read three thousand tokens again
    (2.5 to 3 s each time). "Think hard" still gets the full pass, and the owner can switch each extra look back on in
    the app. LUMA_EXTRA_LOOKS=1 puts a computer back as it was, for measuring."""
    return os.environ.get("LUMA_EXTRA_LOOKS", "").strip() != "1"


def default_context_size(tier=None, ram_gb=None):
    """Room for the conversation itself. Luma's steady instructions take about 2,900 tokens, so a 4,096 window left room for
    two or three exchanges, and every brain lost the thread a few turns back. A computer with 16 GB or more gets 8,192 (the
    whole recent conversation: about ten exchanges, a few hundred MB of memory); a $250 device keeps 4,096, where every word
    the brain reads costs time (it leans on the who's-who note instead, luma.agent.people)."""
    if tier is None and as_budget("window"):
        return 4096
    tier = os.environ.get("LUMA_DEVICE_TIER", "") if tier is None else tier
    if str(tier).strip().lower() == "budget":
        return 4096
    if ram_gb is None:
        try:
            ram_gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30
        except (ValueError, OSError, AttributeError):
            ram_gb = 0
    return 8192 if ram_gb >= 15 else 4096


LLAMA_CONTEXT_SIZE = _model_int("LUMA_CONTEXT_SIZE", default_context_size(), 2048, 32768)
LLAMA_GPU_LAYERS = _model_int("LUMA_GPU_LAYERS", -1, -1, 999)
LLAMA_THREADS = _model_int("LUMA_THREADS", min(8, os.cpu_count() or 4), 1, 128)
LLAMA_BATCH_SIZE = _model_int("LUMA_BATCH_SIZE", 512, 1, 2048)
LLAMA_CHAT_FORMAT = os.environ.get("LUMA_CHAT_FORMAT") or None
# Vision: a free, open-source model (Qwen2.5-VL 3B) so Luma can look at a photo. Off until the files exist.
VISION_DIR = Path(os.environ.get("LUMA_VISION_DIR") or MODELS_DIR / "qwen2.5-vl-3b").expanduser()
WHISPER_MODEL_SIZE = os.environ.get("LUMA_WHISPER_MODEL", "base.en")
MEMORY_DB_PATH = Path("~/.luma/memory.db").expanduser()
SAMPLE_RATE = 16000

# New state does not silently migrate or overwrite any earlier memory database.
STATE_DIR = Path(os.environ.get("LUMA_STATE_DIR", "~/.luma/agent")).expanduser()
STATE_DB_PATH = STATE_DIR / "state.db"
STATE_KEY_PATH = STATE_DIR / "state.key"
KOKORO_MODEL_PATH = Path(os.environ.get("LUMA_TTS_MODEL_PATH") or MODELS_DIR / "kokoro-82m" / "kokoro-v1.0.int8.onnx").expanduser()
KOKORO_VOICES_PATH = Path(os.environ.get("LUMA_TTS_VOICES_PATH") or MODELS_DIR / "kokoro-82m" / "voices-v1.0.bin").expanduser()
VOICE_ID = os.environ.get("LUMA_VOICE", "luma")
VOICE_SPEED = float(os.environ.get("LUMA_VOICE_SPEED", "1.03"))
ESPEAK_LIB = os.environ.get("LUMA_ESPEAK_LIB") or ("/opt/homebrew/lib/libespeak-ng.dylib" if sys.platform == "darwin" else ctypes.util.find_library("espeak-ng") or "libespeak-ng.so.1")
ESPEAK_DATA = os.environ.get("LUMA_ESPEAK_DATA") or next(
    (p for p in ("/opt/homebrew/share/espeak-ng-data", "/usr/local/share/espeak-ng-data", "/usr/lib/aarch64-linux-gnu/espeak-ng-data",
                 "/usr/lib/x86_64-linux-gnu/espeak-ng-data", "/usr/share/espeak-ng-data") if os.path.isdir(p)),
    "/opt/homebrew/share/espeak-ng-data" if sys.platform == "darwin" else "/usr/lib/aarch64-linux-gnu/espeak-ng-data")

CLOUD_INTEGRATIONS = {
    "weather": False,
    "news": False,
    "calendar": False,
    "music": False,
    "web_search": False,
    "vision": False,
}
