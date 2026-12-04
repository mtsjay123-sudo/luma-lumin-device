"""Luma's expressive voice, in a process of its own.

Runs with the voice's own Python (it has mlx-audio, the open-source speech library for Apple
Silicon; off a Mac, the same Chatterbox-Turbo model in PyTorch, for a lamp's NVIDIA chip) and talks
to Luma over stdin/stdout, one JSON request per line:

  {"id": 1, "op": "load", "engine": "expressive", "ref": "/path/luma-ref.wav", "ref_text": "..."}
  {"id": 2, "op": "say", "text": "Not gonna lie, that's crazy [laugh]"}

and answers {"id": 1, "ok": true, ...} with the audio as base64 16-bit PCM. Only the standard
library, numpy and mlx-audio are used here, so nothing else from Luma has to load in this process.
If the native code underneath crashes, only this process goes; Luma notices and keeps talking in
its classic voice.
"""
import base64
import json
import os
import sys
import time

# Each engine: the open models to try, in order (the first one that loads wins), and what it can do.
ENGINES = {
    # Chatterbox-Turbo (Resemble AI, MIT): small and fast, clones a voice from a few seconds, and can really laugh.
    "expressive": {"repos": ["mlx-community/chatterbox-turbo-fp16", "mlx-community/chatterbox-turbo-bf16", "mlx-community/chatterbox-turbo-8bit",
                             "mlx-community/chatterbox-turbo-4bit", "mlx-community/Chatterbox-Turbo-fp16", "mlx-community/Chatterbox-Turbo-TTS-fp16"],
                   "tags": True},
    # Qwen3-TTS 0.6B (Alibaba Qwen, Apache-2.0): a bigger model with very natural rhythm, clones a voice from 3 seconds.
    "studio": {"repos": ["mlx-community/Qwen3-TTS-12Hz-0.6B-Base-bf16", "mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit"], "tags": False},
    # Dia 1.6B (Nari Labs, Apache-2.0): made for conversation, says "(laughs)" and "(sighs)" for real, continues a voice from a clip.
    "dia": {"repos": ["mlx-community/Dia-1.6B-fp16", "mlx-community/Dia-1.6B", "mlx-community/Dia-1.6B-8bit", "mlx-community/Dia-1.6B-4bit"],
            "tags": True, "script": True},
    # Sesame CSM 1B (Apache-2.0): a conversational speech model that keeps a voice going from earlier audio.
    "csm": {"repos": ["mlx-community/csm-1b", "mlx-community/csm-1b-fp16", "mlx-community/csm-1b-8bit"], "tags": False},
    # VoxCPM2 (OpenBMB, Apache-2.0): no audio tokenizer in the way, trained on over 2 million hours of speech, true-to-life
    # cloning from a short clip, 48 kHz out. The newest contender for the most human voice.
    "lifelike": {"repos": ["mlx-community/VoxCPM2-bf16", "mlx-community/VoxCPM2-8bit", "mlx-community/VoxCPM2-4bit"], "tags": False},
}


def _script(engine, text):
    """Dia reads a script: who's talking ([S1]) and sounds in brackets as it writes them ("(laughs)")."""
    if not ENGINES.get(engine, {}).get("script"):
        return text
    import re
    text = re.sub(r"\[(?:laugh|chuckle)\]", "(laughs)", text)
    text = text.replace("[sigh]", "(sighs)").replace("[cough]", "(coughs)")
    return text if text.lstrip().startswith("[S1]") else "[S1] " + text

state = {"model": None, "engine": None, "repo": None, "ref": None, "ref_text": None, "rate": 24000, "conds": False, "device": None}

# Off a Mac there is no mlx. The voice the owner likes best (Chatterbox-Turbo, Resemble AI, MIT) also comes in PyTorch,
# which runs on an NVIDIA graphics chip (a lamp's) or on the processor. Only that voice; the others stay the Mac's.
PYTORCH = {"expressive": "ResembleAI/chatterbox-turbo (PyTorch)"}

# How many audio steps each model makes per second of speech, to cap how long it can go on.
STEPS_PER_SECOND = {"expressive": 25, "studio": 12.5, "dia": 86}


def _limit(engine, model, text, kwargs):
    """Never more audio than this text could take to say. A model that misses its own stop would otherwise go on
    for up to a minute and a half (CSM's default), which is just babble, and on a slower Mac takes minutes to make."""
    import inspect
    import re
    tags = len(re.findall(r"\[(?:laugh|chuckle|sigh|cough)\]|\((?:laughs|sighs|coughs)\)", text))
    n = len(re.sub(r"\[[^\]]*\]|\([^)]*\)", "", text).strip())
    seconds = 4.0 + n / 5 + 1.5 * tags  # a little more than the longest real speech of it (see natural.sounds_right)
    try:
        params = inspect.signature(model.generate).parameters
    except (TypeError, ValueError):
        return kwargs
    if engine == "csm" and "max_audio_length_ms" in params:
        kwargs["max_audio_length_ms"] = int(seconds * 1000)
    elif engine in STEPS_PER_SECOND and "max_tokens" in params:
        kwargs["max_tokens"] = int(seconds * STEPS_PER_SECOND[engine]) + 16
    return kwargs


# Replies go to the real stdout; anything a library prints goes to stderr instead, so it can't garble a reply.
_replies = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)
sys.stdout = sys.stderr


def reply(message):
    _replies.write(json.dumps(message) + "\n")
    _replies.flush()


def _device():
    """Where it's running: the Mac's GPU or its CPU (mlx), a lamp's graphics chip or its processor (PyTorch)."""
    if state.get("device"):
        return state["device"]
    try:
        import mlx.core as mx
        return str(mx.default_device())
    except Exception:
        return None


def _processor_if_no_graphics():
    """A Mac with no usable graphics chip (a virtual one, a headless session) can still speak, on the processor: slower, same voice."""
    try:
        import mlx.core as mx
    except Exception:
        return
    try:
        missing = not mx.metal.is_available()
    except Exception:
        missing = True
    if missing:
        try:
            mx.set_default_device(mx.cpu)
        except Exception:
            pass


class _Said:
    def __init__(self, audio, rate):
        self.audio, self.sample_rate = audio, rate


class _InPyTorch:
    """Chatterbox-Turbo's PyTorch build, answering the two calls mlx-audio's models answer here."""

    def __init__(self, model, torch):
        self.model, self.torch = model, torch
        self.sample_rate = int(getattr(model, "sr", 24000) or 24000)

    def prepare_conditionals(self, ref):
        self.model.prepare_conditionals(ref)

    def generate(self, text, ref_audio=None, **_):
        with self.torch.inference_mode():
            wave = self.model.generate(text, audio_prompt_path=ref_audio) if ref_audio else self.model.generate(text)
        yield _Said(wave.squeeze().detach().cpu().numpy(), self.sample_rate)


def _load_in_pytorch(engine, ref, ref_text, repos):
    if engine not in PYTORCH:
        raise RuntimeError("That voice only runs through mlx-audio, on a Mac.")
    if repos:
        raise RuntimeError("There's no smaller build of this voice off a Mac.")
    try:
        import torch
        from chatterbox.tts_turbo import ChatterboxTurboTTS
    except ImportError:
        raise RuntimeError("The voice's tools aren't here: mlx-audio on a Mac, or chatterbox-tts with PyTorch anywhere else.")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = _InPyTorch(ChatterboxTurboTTS.from_pretrained(device=device), torch)
    state.update(model=model, engine=engine, repo=PYTORCH[engine], ref=ref, ref_text=ref_text, conds=False, rate=model.sample_rate, device=device)
    if ref and os.path.exists(ref):  # it learns the voice once up front, as on a Mac
        try:
            model.prepare_conditionals(ref)
            state["conds"] = True
        except Exception:
            state["conds"] = False
    return {"engine": engine, "repo": PYTORCH[engine], "tags": ENGINES[engine]["tags"], "rate": state["rate"], "device": device}


def load(engine, ref=None, ref_text=None, repos=None):
    spec = ENGINES.get(engine)
    if not spec:
        raise ValueError("Unknown voice engine.")
    try:
        from mlx_audio.tts.utils import load_model
    except ImportError:
        return _load_in_pytorch(engine, ref, ref_text, repos)
    _processor_if_no_graphics()
    errors = []
    for repo in repos or spec["repos"]:
        try:
            model = load_model(repo)
        except Exception as error:  # this one isn't on the hub (or won't load here): try the next
            errors.append(f"{repo}: {str(error).splitlines()[0][:160] if str(error) else type(error).__name__}")
            continue
        state.update(model=model, engine=engine, repo=repo, ref=ref, ref_text=ref_text, conds=False, device=None,
                     rate=int(getattr(model, "sample_rate", 24000) or 24000))
        # Chatterbox learns the voice once up front, instead of on every sentence.
        if ref and os.path.exists(ref) and hasattr(model, "prepare_conditionals"):
            try:
                model.prepare_conditionals(ref)
                state["conds"] = True
            except Exception:
                state["conds"] = False
        return {"engine": engine, "repo": repo, "tags": spec["tags"], "rate": state["rate"], "device": _device()}
    raise RuntimeError("None of the voice models would load: " + " | ".join(errors)[:900])


def _accepted(model, kwargs):
    """Only what this model's generate() takes: a newer model with different names for things (or none for a voice
    reference) gets the text and what it understands, instead of failing on a setting it doesn't know."""
    import inspect
    try:
        params = inspect.signature(model.generate).parameters
    except (TypeError, ValueError):
        return kwargs
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return kwargs
    return {k: v for k, v in kwargs.items() if k in params}


def _generate(model, kwargs):
    import numpy as np
    pieces = []
    for result in model.generate(**kwargs):
        audio = np.asarray(result.audio, dtype=np.float32).reshape(-1)
        if audio.size:
            pieces.append(audio)
        rate = getattr(result, "sample_rate", None)
        if rate:
            state["rate"] = int(rate)
    return np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)


def _describe(audio):
    """What came out, for the log: nothing, silence, or numbers that aren't numbers."""
    import numpy as np
    if not audio.size:
        return "no samples"
    finite = np.isfinite(audio)
    peak = float(np.max(np.abs(audio[finite]))) if finite.any() else 0.0
    return f"{audio.size} samples, peak {peak:.2g}, {int((~finite).sum())} not numbers"


# What a model is told when a sentence isn't English: Qwen3-TTS takes the language's name.
LANG_NAMES = {"ja": "japanese", "zh": "chinese", "ko": "korean", "de": "german", "fr": "french", "ru": "russian",
              "pt": "portuguese", "es": "spanish", "it": "italian"}


def say(text, lang=None):
    import numpy as np
    model = state["model"]
    if model is None:
        raise RuntimeError("No voice loaded yet.")
    kwargs = _limit(state["engine"], model, text, {"text": _script(state["engine"], text)})
    if lang in LANG_NAMES:
        kwargs["lang_code"] = LANG_NAMES[lang]
    if state["ref"] and os.path.exists(state["ref"]) and not state.get("conds"):
        kwargs["ref_audio"] = state["ref"]
        if state["engine"] in ("studio", "dia", "csm", "lifelike") and state["ref_text"]:
            kwargs["ref_text"] = _script(state["engine"], state["ref_text"])
    kwargs = _accepted(model, kwargs)
    started = time.time()
    tried = []
    for _ in range(3):  # these models sample, and now and then stop before saying anything: try again
        audio = _generate(model, kwargs)
        if audio.size and np.isfinite(audio).all() and float(np.max(np.abs(audio))) >= 1e-5:
            break
        tried.append(_describe(audio))
    else:
        raise RuntimeError("The voice made empty or broken audio (" + "; ".join(tried) + ").")
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2")
    seconds = len(pcm) / state["rate"]
    return {"pcm": base64.b64encode(pcm.tobytes()).decode(), "rate": state["rate"], "seconds": round(seconds, 2),
            "rtf": round((time.time() - started) / max(seconds, 0.01), 3)}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            continue
        ident, op = request.get("id"), request.get("op")
        try:
            if op == "ping":
                result = {"pid": os.getpid(), "engine": state["engine"], "repo": state["repo"]}
            elif op == "load":
                result = load(request.get("engine") or "expressive", request.get("ref"), request.get("ref_text"), request.get("repos"))
            elif op == "say":
                result = say(str(request.get("text") or "")[:600], request.get("lang"))
            elif op == "quit":
                reply({"id": ident, "ok": True})
                return
            else:
                raise ValueError("Unknown request.")
            reply({"id": ident, "ok": True, **result})
        except Exception as error:
            reply({"id": ident, "ok": False, "error": (str(error) or type(error).__name__)[:1000]})


if __name__ == "__main__":
    main()
