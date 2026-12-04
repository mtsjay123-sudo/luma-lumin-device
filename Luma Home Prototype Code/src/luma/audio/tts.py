"""Local conversational speech with coherent phrasing and bounded prefetch."""
import os
import queue
import math
import re
import tempfile
import threading
import wave
from pathlib import Path
import numpy as np
from luma.config import KOKORO_MODEL_PATH, KOKORO_VOICES_PATH, VOICE_ID, VOICE_SPEED, ESPEAK_LIB, ESPEAK_DATA

_kokoro = None
_lock = threading.RLock()
DEFAULT_VOICE = VOICE_ID
VOICE_PROFILES = {
    "luma": {"label":"Luma · Conversational", "voice":"af_heart"},
    "soft": {"label":"Luma · Warm", "voice":"af_bella"},
    "grounded": {"label":"Luma · Grounded", "voice":"am_fenrir"},
    # A male version (the owner, Dec 4: "make a male version of this same voice"). Where the newer voice runs it's
    # taught this voice (luma.audio.natural.TAUGHT); everywhere else the classic voice says it. Luma's own voice is
    # "luma" as before: this is a choice a home can make.
    "male": {"label":"Luma · Male", "voice":"am_michael"},
}


# A voice made in code (the owner, Dec 4: "create your own voice ... just off code"). The classic voice's model holds a
# few dozen voices as rows of numbers, and a weighted mix of rows is a voice that belongs to none of them and to no
# person. These are candidates for the owner's ear, nothing more: Luma speaks as it did unless LUMA_VOICE_MIX names one
# (or spells a recipe, "af_heart=0.6,af_bella=0.4"). Only the classic voice can be mixed; the new voice (Chatterbox)
# learns from a recording instead (luma.audio.donor).
MIXES = {
    "ember": {"af_heart": 0.6, "af_bella": 0.4},
    "tide": {"af_heart": 0.5, "af_nicole": 0.3, "af_aoede": 0.2},
    "hearth": {"af_heart": 0.55, "af_sarah": 0.25, "bf_emma": 0.2},
    "dusk": {"af_heart": 0.6, "am_fenrir": 0.4},
}
# The owner's ear, Dec 4: the classic voice and the four mixes, heard blind as A to E on the same lines. They chose D,
# which was dusk. It's what Luma's own voice ("luma") is said in from here on, wherever the classic voice speaks.
CHOSEN_MIX = "dusk"
PLAIN = {"none", "off", "plain", "classic", "0"}
_mixed = {}


def chosen_mix():
    """The mix Luma's own voice is said in: the owner's pick, unless LUMA_VOICE_MIX names another, spells one, or says
    "none" (the classic voice as it was)."""
    named = os.environ.get("LUMA_VOICE_MIX", "").strip()
    if named.lower() in PLAIN:
        return None
    return named or CHOSEN_MIX


def recipe(named):
    """A mix by its name, or spelled out ("af_heart=0.6,af_bella=0.4"). None for nothing; ValueError for nonsense."""
    named = str(named or "").strip()
    if not named:
        return None
    if named in MIXES:
        return dict(MIXES[named])
    parts = {}
    for piece in named.split(","):
        name, _, weight = piece.partition("=")
        try:
            parts[name.strip()] = float(weight)
        except ValueError:
            raise ValueError("A voice mix is one of " + ", ".join(sorted(MIXES)) + ", or voices and weights like af_heart=0.6,af_bella=0.4.")
    if not parts or any(not n or not math.isfinite(w) or w <= 0 for n, w in parts.items()) or len(parts) > 6:
        raise ValueError("A voice mix needs one to six voices, each with a weight above zero.")
    return parts


def blended(engine, parts):
    """The mixed voice as the engine takes it: each voice's row times its share, added up. The shares are made to sum to
    one, so a mix is never louder or stranger than the voices in it."""
    key = tuple(sorted(parts.items()))
    if key not in _mixed:
        total = sum(parts.values())
        try:
            known = set(engine.get_voices())
        except Exception:
            known = None
        missing = sorted(n for n in parts if known is not None and n not in known)
        if missing:
            raise ValueError("This voice file has no voice called " + ", ".join(missing) + ".")
        _mixed[key] = sum(np.asarray(engine.get_voice_style(name), dtype=np.float32) * (weight / total) for name, weight in parts.items())
    return _mixed[key]


def validate_preferences(value):
    if not isinstance(value, dict) or set(value) != {"voice", "speed"}:
        raise ValueError("Choose a voice and speaking pace.")
    if value["voice"] not in VOICE_PROFILES:
        raise ValueError("Choose one of Luma's available voices.")
    speed = value["speed"]
    if type(speed) not in (int, float) or not math.isfinite(speed) or not .85 <= speed <= 1.2:
        raise ValueError("Speaking pace must be between 0.85 and 1.20.")
    return {"voice":value["voice"], "speed":round(speed,2)}


def _spoken_dollars(match):
    """Read an explicit two-decimal dollar amount without rounding its value."""
    dollars = int(match["whole"].replace(",", ""))
    cents = int(match["cents"])
    parts = []
    if dollars or not cents:
        parts.append(f"{dollars} dollar" + ("" if dollars == 1 else "s"))
    if cents:
        parts.append(f"{cents} cent" + ("" if cents == 1 else "s"))
    return ("minus " if match["sign"] else "") + " and ".join(parts)


def spoken_text(text):
    """Prepare speech; retain displayed text and exact monetary values elsewhere."""
    if not isinstance(text,str) or not text.strip(): raise ValueError("Speech text cannot be empty.")
    text = re.sub(r"\*\*(.+?)\*\*",r"\1",text)
    text = re.sub(r"`([^`]+)`",r"\1",text)
    text = re.sub(r"(?m)^\s*#{1,6}\s+", "", text)
    # Give explicit list items their own phrasing, including wrapped item text.
    # Collapsing all newlines first makes "Get eggs / Call Mom" run together.
    blocks, current = [], ""
    for line in text.splitlines():
        item = re.match(r"^[ \t]*[-*•][ \t]+(.*)", line)
        if item or not line.strip():
            if current: blocks.append(current)
            current = item[1].strip() if item else ""
        else:
            current = (current + " " + line.strip()).strip()
    if current: blocks.append(current)
    text = " ".join(block if index == len(blocks)-1 or re.search(r'[.!?;:,][\"\u201d\u2019\')\]]*$', block)
                    else block + "." for index, block in enumerate(blocks))
    text = re.sub(r"(?<=[A-Za-z])[—–](?=[A-Za-z])", ", ", text)
    # Kokoro's installed tokenizer reads "$12.50" as "dollar twelve, fifty".
    # Only normalize explicit decimal amounts: leave shorthand, other currencies,
    # dates, phone numbers, IDs and unsupported number formats unchanged.
    text = re.sub(r"(?<![\w$])(?P<sign>-)?\$(?P<whole>\d{1,3}(?:,\d{3}){1,3}|\d{1,12})"
                  r"\.(?P<cents>\d{2})(?!\w|[.,]\d)", _spoken_dollars, text)
    return re.sub(r"\s+", " ", text).strip()


class SpeechCancelled(Exception):
    """Speech was interrupted before a complete output file was published."""


def _check_stop(should_stop):
    if should_stop is not None and should_stop():
        raise SpeechCancelled("Speech interrupted.")


def speech_chunks(text, max_chars=240):
    """Keep short connected sentences together so their intonation has context."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Speech text cannot be empty.")
    if not isinstance(max_chars, int) or max_chars < 40:
        raise ValueError("Speech chunks must allow at least 40 characters.")
    text = re.sub(r"\s+", " ", text).strip()
    pieces = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        while len(sentence) > max_chars:
            boundary = max(sentence.rfind(mark, 0, max_chars + 1) for mark in (", ", "; ", ": "))
            if boundary < max_chars // 3: boundary = sentence.rfind(" ", 0, max_chars + 1)
            if boundary <= 0: boundary = max_chars
            elif sentence[boundary] in ",;:": boundary += 1
            pieces.append(sentence[:boundary].strip())
            sentence = sentence[boundary:].strip()
        if sentence: pieces.append(sentence)
    chunks, current = [], ""
    for piece in pieces:
        if current and len(current)+len(piece)+1 > max_chars:
            chunks.append(current); current = ""
        current = (current + " " + piece).strip()
    if current: chunks.append(current)
    return chunks


CUES = ("[laugh]", "[sigh]")
_ENDS = re.compile(r"[.!?…][\"')\]]*$")
_HANGS = re.compile(r"[,;:][\"')\]]*$")
_THINKING = re.compile(r"(?i)^(?:h+m+|u+m+|u+h+|m+h*m+|oh|ah)\W*$")
_DASH = re.compile(r"\s*[-–—]+[\"')\]]*$")
# How the newer voice is handed a reply. The owner heard the three ways blind on Dec 4 (as it was, each piece told how
# it ends, each sentence said whole) and picked "told" on 7 of 8 lines and overall. LUMA_VOICE_ENDS=cut is as it was,
# "whole" is the third way.
CHOSEN_ENDS = "told"
AS_IT_WAS = {"cut", "off", "none", "plain", "0"}


def told_how_it_ends(plan, whole=False, goes_on=False):
    """For a voice that makes its own melody (an expressive one). Luma hands it a reply a piece at a time, and a piece
    cut out of the middle of a sentence came with nothing to say the sentence goes on: "It's more than most people
    manage on a Sunday" (then, after a breath, "because you care how it lands.") was said as if it were over, and a
    last piece that had lost its full stop ("That one's actually really good", before a laugh) as if it weren't (the
    owner, Dec 4: "the ends need better tones so they know how to end pitch wise"). A piece that goes on is given a
    comma and a piece that ends a sentence a full stop. whole: the pieces of one sentence are said as one, so the
    voice hears the sentence it's ending; it takes longer to start. A laugh, a sigh and a thinking sound stay as
    they are. goes_on: what was handed over is itself only the start of a sentence (the first clause, spoken while the
    brain is still writing the rest), so its last piece keeps its comma and is never given a full stop."""
    out = []
    for words, pause in plan:
        aside = words in CUES or bool(_THINKING.match(words))
        before = out[-1][0] if out else None
        carries_on = before is not None and before not in CUES and not _THINKING.match(before) and not _ENDS.search(before)
        if carries_on and not aside:
            if not _HANGS.search(before):
                before += "..." if whole and out[-1][1] >= 450 else ","   # a real breath was taken there: said whole, it's a trailing-off
            if whole:
                out[-1] = (before + " " + words, pause)
                continue
            out[-1] = (before, out[-1][1])
        out.append((words, pause))
    done = []
    for i, (words, pause) in enumerate(out):
        aside = words in CUES or bool(_THINKING.match(words))
        ended = i == len(out) - 1 or out[i + 1][0] in CUES
        if not aside and goes_on and i == len(out) - 1:
            if not _HANGS.search(words) and not _ENDS.search(words):
                words = _DASH.sub("", words).rstrip() + ","
        elif not aside and ended and not _ENDS.search(words):
            words = re.sub(r"[,;:]+$", "", words) + "."
        done.append((words, pause))
    return done


def speech_plan(text, expressive=False, natural=True, ends=None):
    """A whole reply as [(words to say, pause after it in ms)]: shorthand said in full, laughs and sighs
    (real ones in an expressive voice, a beat in the plain one), a person's pauses between phrases, and now and
    then a thinking sound ("hmm...", "um") where a person would weigh something (natural=False leaves those out).
    ends: for an expressive voice, "told" or "whole" (told_how_it_ends), or "" for as it was. Left out, it's the
    owner's pick (CHOSEN_ENDS) unless LUMA_VOICE_ENDS says another."""
    from luma.audio import speakable
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Speech text cannot be empty.")
    paragraphs = [p for p in re.split(r"\n[ \t]*\n", text) if p.strip()]
    plan = []
    for index, para in enumerate(paragraphs):
        try:
            spoken = spoken_text(para)
        except ValueError:
            continue
        from luma.agent import slang
        said_out = speakable.say_it(slang.clean(spoken))
        from luma.audio import feel
        if natural and index == 0 and feel.mood() not in ("grief", "upset"):  # with someone hurting, a friend pauses; no "um"
            said_out = speakable.think_aloud(said_out)
        beats = speakable.beats(said_out)
        for b, (words, after) in enumerate(beats):
            last_beat = b == len(beats) - 1
            kind = ("break" if index < len(paragraphs) - 1 else None) if last_beat else after
            if words in (speakable.LAUGH, speakable.SIGH):
                cue = speakable.for_voice(words, expressive)
                if cue:
                    plan.append((cue, speakable.pause_ms(cue, kind or "laugh")))
                elif plan:  # the plain voice can't laugh: it takes a beat instead
                    said, pause = plan[-1]
                    plan[-1] = (said, pause + speakable.pause_ms(words, "laugh"))
                continue
            said = speakable.for_voice(words, expressive)
            if not said or not re.search(r"\w", said):
                continue
            chunks = speech_chunks(said)
            for c, chunk in enumerate(chunks):
                plan.append((chunk, speakable.pause_ms(chunk, kind if c == len(chunks) - 1 else None)))
    if not plan:
        raise ValueError("Speech text cannot be empty.")
    if ends is None:
        ends = os.environ.get("LUMA_VOICE_ENDS", "").strip().lower()
        ends = "" if ends in AS_IT_WAS else ends if ends in ("told", "whole") else CHOSEN_ENDS
    if expressive and ends in ("told", "whole"):
        handed = text.strip()
        plan = told_how_it_ends(plan, whole=ends == "whole", goes_on=bool(_HANGS.search(handed) or _DASH.search(handed)))
    from luma.audio import feel
    return [(words, feel.pause(ms)) for words, ms in plan]  # gentler pauses when they're hurting, quicker when it's all jokes


def _breathe(words, pcm, rate, pause_before, since_breath, first=False):
    """A soft inhale before a long sentence after a real pause (never the very first words, so nothing waits for it).
    The expressive voices breathe on their own, so only the classic voice gets one. Returns (pcm, phrases since a breath)."""
    from luma.audio import breath
    if not first and not expressive_now() and breath.wanted(words, pause_before, since_breath):
        return breath.before(pcm, rate, words), 0
    return pcm, since_breath + 1


def _with_pause(pcm_rate, ms):
    """Append a pause (silence) to a phrase, so the next one starts when a person would."""
    pcm, rate = pcm_rate
    if not ms or ms <= 0:
        return pcm, rate
    return np.concatenate([pcm, np.zeros(int(rate * min(ms, 1500) / 1000), dtype=np.int16)]), rate


def _resample(pcm, rate, target):
    """Match one phrase's sample rate to the rest (if the voice changed mid-reply)."""
    if rate == target or not len(pcm):
        return pcm
    n = max(1, int(round(len(pcm) * target / rate)))
    return np.interp(np.linspace(0, len(pcm) - 1, n), np.arange(len(pcm)), pcm.astype(np.float32)).astype(np.int16)


def _samples(text, voice, should_stop, speed=None):
    _check_stop(should_stop)
    # The new expressive voice talks when it's ready; if it can't, the classic voice says the same words.
    from luma.agent import language
    code = language.of_reply(text)  # what this sentence is in: Luma's own lines are English even in a Spanish talk
    try:
        from luma.audio import natural
        if natural.speaking() and natural.speaks(code):  # Luma's own voice, in every language that voice can speak
            pcm, rate = natural.voice().say(text, lang=code)
            _check_stop(should_stop)
            return pcm, rate
    except SpeechCancelled:
        raise
    except Exception:
        pass
    text = re.sub(r"\[(?:laugh|chuckle|sigh|cough)\]", "", text).strip()
    if not text:  # a laugh the classic voice can't do: a beat instead
        from luma.audio.speakable import PAUSES
        return np.zeros(int(24000 * PAUSES["laugh"] / 1000), dtype=np.int16), 24000
    speed = VOICE_SPEED if speed is None else speed
    if type(speed) not in (int,float) or not math.isfinite(speed) or not 0.5 <= speed <= 1.5:
        raise ValueError("LUMA_VOICE_SPEED must be 0.5–1.5.")
    from luma.audio import feel
    speed = feel.pace(speed)  # a touch slower when they're hurting, a touch quicker when they're laughing
    while not _lock.acquire(timeout=0.05):
        _check_stop(should_stop)
    try:
        _check_stop(should_stop)
        engine = _get_kokoro()
        style, lang = VOICE_PROFILES.get(voice, {}).get("voice", voice), "en-us"
        if code != "en":
            style, lang = language.voice(code)  # Kokoro's own voice for that language
        elif voice == DEFAULT_VOICE and chosen_mix():
            try:
                style = blended(engine, recipe(chosen_mix()))  # the voice made in code that the owner picked by ear
            except Exception:
                pass  # a voice file without one of its voices, or a recipe spelled wrong: Luma still speaks, as it did before
        samples, rate = engine.create(text, voice=style, speed=speed, lang=lang)
    finally:
        _lock.release()
    _check_stop(should_stop)
    samples = np.asarray(samples)
    if not samples.size or not np.isfinite(samples).all() or np.max(np.abs(samples)) < 0.00001:
        raise RuntimeError("Speech synthesis produced empty or silent audio.")
    if not isinstance(rate, (int, np.integer)) or not 8000 <= rate <= 192000:
        raise RuntimeError("Speech synthesis produced an invalid sample rate.")
    return (np.clip(samples, -1.0, 1.0) * 32767).astype(np.int16), int(rate)


def _get_kokoro():
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        from kokoro_onnx.config import EspeakConfig
        if not KOKORO_MODEL_PATH.is_file() or not KOKORO_VOICES_PATH.is_file():
            raise FileNotFoundError("Install the documented Kokoro model and voices before enabling speech.")
        import onnxruntime as ort
        options = ort.SessionOptions()
        threads = int(os.environ.get("LUMA_TTS_THREADS", "2"))
        if not 1 <= threads <= 8: raise ValueError("LUMA_TTS_THREADS must be 1–8.")
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        session = ort.InferenceSession(str(KOKORO_MODEL_PATH), sess_options=options, providers=["CPUExecutionProvider"])
        # A system espeak-ng if there is one; otherwise the one kokoro-onnx brings with it (no Homebrew needed).
        espeak = EspeakConfig(lib_path=ESPEAK_LIB, data_path=ESPEAK_DATA) if ESPEAK_LIB and os.path.exists(str(ESPEAK_LIB)) else None
        _kokoro = Kokoro.from_session(session, str(KOKORO_VOICES_PATH), espeak_config=espeak)
    return _kokoro


def expressive_now():
    """Is the expressive voice (it can laugh and sigh) the one speaking right now?"""
    try:
        from luma.audio import natural
        return natural.active()
    except Exception:
        return False


def ready():
    """Is Luma's natural voice installed here?"""
    try:
        import kokoro_onnx  # noqa: F401
    except ImportError:
        return False
    return KOKORO_MODEL_PATH.is_file() and KOKORO_VOICES_PATH.is_file()


def warm_up(voice: str = DEFAULT_VOICE):
    """Load the voice once at startup, so the first thing Luma says isn't slow."""
    if not ready():
        return False
    try:
        _samples("Hi.", voice, None)
        return True
    except Exception:
        return False


def synthesize(text: str, out_path: str, voice: str = DEFAULT_VOICE, should_stop=None, speed=None) -> None:
    """Create a complete local WAV atomically; interrupted audio stays private.
    Each phrase is followed by a natural pause, including the last (the gap before the next piece plays)."""
    plan = speech_plan(text, expressive=expressive_now())
    _check_stop(should_stop)
    destination = Path(out_path)
    with tempfile.NamedTemporaryFile(prefix=".luma-speech-", suffix=".wav", dir=destination.parent, delete=False) as temporary:
        path = temporary.name
    try:
        first_pcm, sample_rate = _with_pause(_samples(plan[0][0], voice, should_stop, speed), plan[0][1])
        with wave.open(path, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(first_pcm.tobytes())
            for chunk, pause in plan[1:]:
                pcm, rate = _with_pause(_samples(chunk, voice, should_stop, speed), pause)
                wf.writeframes(_resample(pcm, rate, sample_rate).tobytes())
        _check_stop(should_stop)
        os.replace(path, destination)
    finally:
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass


def silence(out_path: str, ms: int = 180, rate: int = 24000) -> None:
    """A moment of quiet, for a piece that has nothing to say out loud (only an emoji, say)."""
    with wave.open(out_path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(np.zeros(int(rate * ms / 1000), dtype=np.int16).tobytes())


def speak(text: str, should_stop=None, voice: str = DEFAULT_VOICE, speed=None) -> bool:
    """Prefetch at most two phrases while one continuous output stream plays."""
    return _play_phrases(iter(speech_plan(text, expressive=expressive_now())), should_stop, voice, speed)


def speak_stream(phrases, should_stop=None, voice: str = DEFAULT_VOICE, speed=None) -> bool:
    """Speak phrases as they arrive (e.g. while the model is still writing).

    `phrases` is a blocking iterator of text pieces, already grouped into
    sentences by the caller (see luma.llm.streaming.SentenceBuffer).
    """
    def chunks():
        for phrase in phrases:
            if isinstance(phrase, str) and phrase.strip():
                try:
                    yield from speech_plan(phrase, expressive=expressive_now())
                except ValueError:
                    continue  # only an emoji or a mark: nothing to say
    return _play_phrases(chunks(), should_stop, voice, speed)


def _play_phrases(chunks, should_stop, voice, speed):
    from luma.audio.io import play_chunks
    stopped = threading.Event()
    pending = queue.Queue(maxsize=2)
    should_cancel = lambda: stopped.is_set() or (should_stop is not None and should_stop())

    def publish(value):
        while not should_cancel():
            try: pending.put(value, timeout=.05); return
            except queue.Full: continue

    def produce():
        try:
            last_pause, since_breath, first = 0, 99, True
            for item in chunks:
                _check_stop(should_cancel)
                chunk, pause = item if isinstance(item, tuple) else (item, 0)
                pcm, rate = _samples(chunk, voice, should_cancel, speed)
                pcm, since_breath = _breathe(chunk, pcm, rate, last_pause, since_breath, first)
                publish(_with_pause((pcm, rate), pause))
                last_pause, first = pause, False
            publish(None)
        except Exception as error:
            publish(error)

    def consume():
        while not should_cancel():
            try: value = pending.get(timeout=.05)
            except queue.Empty: continue
            if value is None: return
            if isinstance(value, Exception): raise value
            yield value
        raise SpeechCancelled("Speech interrupted.")

    worker = threading.Thread(target=produce, daemon=True)
    worker.start()
    try:
        return play_chunks(consume(), should_stop=should_cancel)
    except SpeechCancelled:
        return False
    finally:
        # A native synthesis already in progress may finish, but never enqueue/play
        # stale speech after an interruption. Audio stays in a bounded RAM queue.
        stopped.set()
