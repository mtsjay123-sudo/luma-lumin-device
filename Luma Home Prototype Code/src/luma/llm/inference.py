from __future__ import annotations

import os
import re
import contextlib
import json
import threading
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional
from luma.config import (LLAMA_MODEL_PATH, LLAMA_CONTEXT_SIZE, LLAMA_GPU_LAYERS,
                         LLAMA_THREADS, LLAMA_BATCH_SIZE, LLAMA_CHAT_FORMAT)
from luma.llm.prompts import SYSTEM_PROMPT, build_plan_parts, build_plan_prompt, normalize_profile, proposal_schema

_llm = None
_llm_path = None
_override = None  # a bigger model, once it's downloaded and verified (see luma.llm.brain)
_adapter = None   # Luma's own brain: a LoRA add-on trained for the brain it runs on top of (see luma.llm.brain)
ADAPTER_BASE = "Qwen3-4B-Instruct-2507"
# The brains Luma trains its own add-on for, and the add-on's file: the 4B for computers and the $399 device, the 1.7B for
# the $249 device (4 GB of memory holds it with room for hearing and the voice).
ADAPTERS = {"Qwen3-4B-Instruct-2507": "luma-brain-lora.gguf", "Qwen3-1.7B": "luma-brain-1.7b-lora.gguf"}


def base_of(model_path):
    """Which of Luma's trained brains this model file is, or None."""
    name = Path(model_path).name
    return next((base for base in ADAPTERS if base in name), None)


def adapter_base(adapter_path):
    """The brain an add-on was trained for, from its name: the 1.7B's say so, the rest are the 4B's."""
    return "Qwen3-1.7B" if "1.7b" in Path(adapter_path).name.lower() else ADAPTER_BASE
_inference_lock = threading.RLock()


def use_adapter(path):
    """Think with Luma's own add-on on top of the brain from the next message on (None: the stock brain)."""
    global _adapter, _llm
    from luma.llm import worker
    if worker.enabled():
        worker.brain().use_adapter(path)
    with _inference_lock:
        if (path or None) != _adapter:
            _adapter = path or None
            _llm = None  # loaded fresh on the next call


def adapter_for(model_path):
    """The add-on to load with this model: only on the brain it was trained for (a LoRA on any other model is noise)."""
    chosen = _adapter or (Path(os.environ["LUMA_LORA_PATH"]) if os.environ.get("LUMA_LORA_PATH") else None)
    if chosen and Path(chosen).is_file() and base_of(model_path) == adapter_base(chosen):
        return Path(chosen)
    return None


def use_model_path(path):
    """Think with this model file from the next message on (None: the default one)."""
    global _override, _llm
    from luma.llm import worker
    if worker.enabled():
        worker.brain().use_model_path(path)
    with _inference_lock:
        _override = path
        if _llm is not None and _llm_path != (path or LLAMA_MODEL_PATH):
            _llm = None  # loaded fresh on the next call


class GenerationCancelled(Exception):
    """The owner interrupted this turn; a partial proposal must never execute."""


def _check_cancel(cancel_event):
    if cancel_event is not None and cancel_event.is_set():
        raise GenerationCancelled("Conversation interrupted.")


@contextlib.contextmanager
def _model_access(cancel_event=None):
    """A superseded request can leave the queue without waiting for another turn."""
    while not _inference_lock.acquire(timeout=0.05):
        _check_cancel(cancel_event)
    try:
        _check_cancel(cancel_event)
        yield
    finally:
        _inference_lock.release()


_place = {"holds": None, "kept": None, "buf": None}  # the conversation the engine holds, and one set aside for a side question


def keeps_place():
    """The engine holds one conversation in memory. A quick side question (a YES/NO, a rewrite) has its own words after
    Luma's steady instructions, so the engine dropped everything after them and the next reply read the whole
    conversation again: on a Mac Studio's graphics chip 0.5 s for 900 tokens, on four processor cores (a stand-in for a
    lamp) 4.6 to 6.8 s. Since Dec 15 what the engine holds is set aside before a side question and put back before the
    reply (llama.cpp's own state calls: 0.02 to 0.07 s there, and the same numbers as never losing it). No word any
    brain reads changes. LUMA_KEEP_PLACE=0 is the old way; LUMA_KEEP_PLACE_MB is the most memory it may hold (1024)."""
    return os.environ.get("LUMA_KEEP_PLACE", "").strip() != "0"


def _place_cap():
    try:
        return int(float(os.environ.get("LUMA_KEEP_PLACE_MB", "").strip() or 1024) * 1_000_000)
    except ValueError:
        return 1024 * 1_000_000


def _state_calls():
    """llama.cpp's calls that copy one conversation's memory out and back, or None where this build has none."""
    try:
        import llama_cpp
        return llama_cpp.llama_state_seq_get_size, llama_cpp.llama_state_seq_get_data, llama_cpp.llama_state_seq_set_data
    except Exception:
        return None


def _is(ref, model):
    return ref is not None and ref() is model


def _set_aside(model):
    """Before a request that isn't the conversation: keep what the engine holds of the conversation, once."""
    holds, _place["holds"] = _place["holds"], None
    if not _is(holds, model) or not keeps_place():
        return
    try:
        import ctypes
        calls, ctx, held = _state_calls(), model._ctx.ctx, int(model.n_tokens)
        if calls is None or held <= 0:
            return
        size = int(calls[0](ctx, 0))
        if size <= 0 or size > _place_cap():
            return
        buf = _place["buf"]
        if buf is None or len(buf) < size:
            _place["kept"] = _place["buf"] = buf = None  # let the old one go before making the new
            buf = _place["buf"] = (ctypes.c_uint8 * size)()
        wrote = int(calls[1](ctx, buf, size, 0))
        if wrote <= 0:
            _place["kept"] = None
            return
        _place["kept"] = {"model": holds, "held": held, "ids": model.input_ids[:held].copy(), "size": wrote}
    except Exception:
        _place["kept"] = None  # never worth a reply: the old way reads it again


def _put_back(model):
    """Before the conversation's own reply: the engine holds the conversation again, as if no side question was asked."""
    kept, _place["kept"] = _place["kept"], None
    if not kept or not _is(kept["model"], model):
        return
    try:
        read = int(_state_calls()[2](model._ctx.ctx, _place["buf"], kept["size"], 0))
        if read <= 0:
            raise ValueError("nothing was put back")
        model.input_ids[:kept["held"]] = kept["ids"]
        model.n_tokens = kept["held"]
    except Exception:
        try:
            model.n_tokens = 0  # what the engine holds now isn't known: the reply reads from the first word
        except Exception:
            pass


def _complete(model, cancel_event=None, on_delta=None, talk=False, **kwargs):
    """`talk`: this is the conversation's own reply (the engine holds the conversation afterwards). Anything else is a
    side request, and the conversation is set aside for it."""
    import weakref
    _check_cancel(cancel_event)
    if talk:
        _put_back(model)
    else:
        _set_aside(model)
    try:
        return _complete_now(model, cancel_event, on_delta, **kwargs)
    finally:
        try:
            _place["holds"] = weakref.ref(model) if talk else None
        except TypeError:
            _place["holds"] = None


def _complete_now(model, cancel_event=None, on_delta=None, **kwargs):
    if cancel_event is None and on_delta is None:
        return model.create_chat_completion(**kwargs)["choices"][0]["message"]["content"]
    # Closing the generator stops token generation. Native model loading/prompt
    # prefill must finish first; they cannot be safely killed from another thread.
    chunks = model.create_chat_completion(stream=True, **kwargs)
    text = []
    try:
        for chunk in chunks:
            _check_cancel(cancel_event)
            choices = chunk.get("choices", [])
            if choices:
                content = choices[0].get("delta", {}).get("content")
                if isinstance(content, str):
                    text.append(content)
                    if on_delta is not None:
                        on_delta(content)
        _check_cancel(cancel_event)
        return "".join(text)
    finally:
        close = getattr(chunks, "close", None)
        if close is not None:
            close()


def fit_history(messages, token_count, budget):
    """Keep whole recent turns; never silently truncate a current action request."""
    recent, used = [], 0
    for message in reversed(messages):
        if message.get("role") not in {"user", "assistant"} or not isinstance(message.get("content"), str):
            continue
        cost = token_count(message["content"]) + 24
        if used + cost > budget:
            if not recent:
                raise ValueError("This request is too long for the local model. Please shorten it; no action was taken.")
            break
        recent.insert(0, {"role": message["role"], "content": message["content"]})
        used += cost
    while recent and recent[0]["role"] != "user":
        recent.pop(0)
    return recent


def turn_layout(steady, this_turn, recent):
    """The steady instructions first, then the conversation, with this turn's notes just before the newest message. Turn
    after turn the beginning stays the same (the instructions and every earlier exchange), so llama.cpp reads only the last
    exchange, the notes and the new message instead of everything again. (After the newest message, the notes made small
    brains lose track of it: the device lab's 1.7B gave one reply to five different messages.)"""
    messages = [{"role": "system", "content": steady}] + list(recent)
    if this_turn:
        at = len(messages) - 1 if recent and recent[-1].get("role") == "user" else len(messages)
        messages.insert(at, {"role": "system", "content": this_turn})
    return messages


def compact():
    """A $250 device reads less every turn: its notes are cut to what matters (LUMA_DEVICE_TIER=budget)."""
    from luma import config
    return config.as_budget("notes")


def warm(steady):
    """Read Luma's steady instructions ahead of the first message, so the first reply doesn't wait for them. On a small
    board that's most of a minute, paid once at start-up instead of by the first thing someone says."""
    from luma.llm import worker
    if worker.enabled():
        return worker.brain().call("warm", {"steady": steady})
    return _warm_here(steady)


_steady = {"text": None}  # the steady instructions the brain last read, so a quick side request can keep them


def baked():
    """A brain whose add-on has learned Luma's steady instructions (docs/BRAIN_PLAN.md, step 3): it reads prompts.BAKED_STEADY in
    their place. Only LUMA_BAKED=1 says so; nothing in Luma sets it, and a stock brain always reads the whole of them."""
    return os.environ.get("LUMA_BAKED", "").strip() == "1"


def _harvest_note(steady, this_turn, recent, raw):
    """What the brain read and wrote for one reply, for making teaching (scripts/harvest.py sets LUMA_HARVEST to a file of its
    own on GitHub's machines, with made-up people). Nothing in Luma sets it: on a device nothing is ever written here."""
    path = os.environ.get("LUMA_HARVEST", "").strip()
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as out:
            out.write(json.dumps({"steady_chars": len(steady), "this_turn": this_turn, "recent": recent, "raw": raw}, ensure_ascii=False) + "\n")
    except OSError:
        pass
last = {"raw": None}  # what the brain itself wrote for the last reply, before Luma read it (the device lab shows it for a miss)


def _keeping_steady(messages):
    """A $250 device holds one conversation in memory: a quick side request (a rewrite) with its own short instructions
    made it forget Luma's steady ones, and the next reply read all ten thousand characters again (42 s on the 1.7B).
    On such a device a side request starts with the steady instructions it already has, then its own. A computer does
    the same since Dec 15 (config.quick): on a Mac Studio the reply after a side question read 3,100 to 3,800 tokens
    again, 2.5 to 3 s before its first word, and reads a few hundred now."""
    from luma import config
    if not (compact() or config.quick()) or not _steady["text"]:
        return messages
    first, rest = messages[0], messages[1:]
    note = dict(first, content="For this one request, set the reply format above aside: " + first["content"])
    return [{"role": "system", "content": _steady["text"]}, note] + rest


def _warm_here(steady, cancel_event=None):
    _steady["text"] = steady
    with _model_access(cancel_event):
        model = _load_model()
        _place["holds"] = None  # after this the engine holds the instructions and a "hi", not a conversation
        try:
            model.create_chat_completion(messages=[{"role": "system", "content": steady}, {"role": "user", "content": "hi"}],
                                         max_tokens=1, temperature=0)
        except Exception:
            return {"warmed": False}
    return {"warmed": True}


def _template_refused(error):
    """A chat template that won't take a second system message says so in its own words."""
    said = f"{type(error).__name__} {error}".lower()
    # Qwen3.5's says "System message must be at the beginning." (the brain contest's first run, Nov 25: every reply of
    # its 4B and 9B was this error, because the words "role" and "template" aren't in it).
    return ("template" in said or "alternate" in said
            or ("system" in said and any(word in said for word in ("role", "message", "prompt", "beginning", "first"))))


def plan(messages, memories, tools, mode, profile=None, cancel_event=None, on_text=None):
    """Generate a constrained proposal; execution remains in the runtime. Runs in the brain's own process when Luma is serving."""
    from luma.llm import worker
    if worker.enabled():
        return worker.brain().call("plan", {"messages": messages, "memories": memories, "tools": tools, "mode": mode, "profile": profile},
                                   cancel_event=cancel_event, on_text=on_text)
    return _plan_here(messages, memories, tools, mode, profile, cancel_event, on_text)


def _plan_here(messages, memories, tools, mode, profile=None, cancel_event=None, on_text=None):
    profile = normalize_profile(profile)
    # To the minute: a time that changes every microsecond made every turn's instructions new.
    now = datetime.now(ZoneInfo(os.environ.get("LUMA_TIMEZONE", "America/New_York"))).isoformat(timespec="minutes")
    steady, this_turn = build_plan_parts(memories, tools, mode, profile, now, compact=compact())
    if baked():
        from luma.llm.prompts import BAKED_STEADY
        steady = BAKED_STEADY
    _steady["text"] = steady
    prompt = steady + "\n\n" + this_turn
    max_tokens = {"brief": 224, "balanced": 384, "detailed": 640}[profile["verbosity"]]
    if any({"slides", "sections", "cards"} & set(spec.get("fields", {}).values()) for spec in tools.values()):
        max_tokens = 1800  # a whole deck, document or set of cards in one constrained answer
    with _model_access(cancel_event):
        model = _load_model()
        _check_cancel(cancel_event)
        count = lambda text: len(model.tokenize(text.encode("utf-8"), add_bos=False))
        room = LLAMA_CONTEXT_SIZE - count(prompt) - 160
        newest = next((count(m["content"]) + 24 for m in reversed(messages) if m.get("role") == "user" and isinstance(m.get("content"), str)), 0)
        if room - max_tokens < newest:
            # The room kept for a whole deck (1,800 tokens) left none for what they said on a $250 device's 4,096: "My boss
            # took credit for my presentation" got an error, in every Human Test v2 run. A shorter answer beats none.
            max_tokens = max(160, room - newest)
        recent = fit_history(messages, count, room - max_tokens)
        from luma.llm.streaming import ReplyTextStream
        stream = ReplyTextStream(on_text) if on_text is not None else None
        settings = dict(response_format={"type": "json_object", "schema": proposal_schema(tools)},
                        max_tokens=max_tokens, temperature=0.45, top_p=0.9, repeat_penalty=1.08)
        layout = turn_layout(steady, this_turn, recent)
        # The conversation's own reply comes with what Luma knows this turn. A second try at a draft ("They said: ... Your
        # draft reply: ...") comes with nothing, and its instructions aren't the conversation's: it's a side request, and
        # the conversation is set aside for it like any other (on the Mac, the reply after one read 1,182 tokens again).
        talk = bool(memories)
        try:
            raw = _complete(model, cancel_event, on_delta=stream.feed if stream else None, talk=talk, messages=layout, **settings)
        except Exception as error:
            if not _template_refused(error):
                raise
            # A brain whose chat template takes one system message only: everything in it, the old way.
            raw = _complete(model, cancel_event, on_delta=stream.feed if stream else None, talk=talk,
                            messages=[{"role": "system", "content": prompt}] + recent, **settings)
    last["raw"] = raw
    _harvest_note(steady, this_turn, recent, raw)
    try:
        _check_cancel(cancel_event)
        result = json.loads(raw)
    except (KeyError, TypeError, json.JSONDecodeError) as e:
        if garbled(raw):  # not a cut-off answer: symbols, a chip running wrong (said in the message so it survives the brain's own process)
            raise ValueError("The local model returned an invalid proposal (garbled). No action was taken.") from e
        raise ValueError("The local model returned an invalid proposal. No action was taken.") from e
    if not isinstance(result, dict):
        raise ValueError("The model proposal must be a JSON object.")
    return result


@contextlib.contextmanager
def _silence_stderr():
    """Suppress C-level stderr (llama.cpp prints warnings there)."""
    devnull = os.open(os.devnull, os.O_WRONLY)
    old = os.dup(2)
    os.dup2(devnull, 2)
    os.close(devnull)
    try:
        yield
    finally:
        os.dup2(old, 2)
        os.close(old)


def _gpu_layers():
    """Read when the model loads: the brain process may have been told to stay off the graphics chip."""
    try:
        return int(os.environ.get("LUMA_GPU_LAYERS", LLAMA_GPU_LAYERS))
    except ValueError:
        return LLAMA_GPU_LAYERS


def _answering_straight(model):
    """Qwen3's smaller brains think to themselves before they answer unless their chat template is told not to, and
    Luma holds every answer to its JSON format from the first word. Left with nowhere to think, the device lab's 1.7B
    wrote "..." every turn and the 0.6B rambled. Told not to think (the template's own switch, and how Luma's own brain
    is trained), they answer straight away, which is also what a slow board needs."""
    try:
        template = str((getattr(model, "metadata", None) or {}).get("tokenizer.chat_template", ""))
        fmt = str(getattr(model, "chat_format", "") or "")
        if "enable_thinking" not in template or getattr(model, "chat_handler", None) is not None or not fmt.startswith("chat_template."):
            return model
        handler = (getattr(model, "_chat_handlers", None) or {}).get(fmt)
        if handler is None:
            return model

        def straight(**kwargs):
            kwargs.setdefault("enable_thinking", False)
            return handler(**kwargs)

        model.chat_handler = straight
    except Exception:
        pass  # never worth a brain that won't start
    return model


def _load_model():
    global _llm, _llm_path
    if _llm is not None:
        return _llm
    model_path = _override or LLAMA_MODEL_PATH
    try:
        from llama_cpp import Llama
    except ImportError as e:
        raise RuntimeError("llama-cpp-python not installed — run scripts/setup_mac.sh") from e

    if not model_path.exists():
        raise FileNotFoundError(
            f"Model not found at {model_path}. Check LUMA_MODEL_PATH or run scripts/download_models.sh for the original model."
        )

    adapter = adapter_for(model_path)

    def make(layers):
        settings = dict(model_path=str(model_path), n_ctx=LLAMA_CONTEXT_SIZE, n_gpu_layers=layers, n_threads=LLAMA_THREADS,
                        n_batch=min(LLAMA_BATCH_SIZE, LLAMA_CONTEXT_SIZE), chat_format=LLAMA_CHAT_FORMAT, verbose=False)
        with _silence_stderr():
            if adapter:
                try:
                    return _answering_straight(Llama(**settings, lora_path=str(adapter)))
                except Exception:
                    pass  # an add-on that won't load never costs Luma its brain: the stock one answers
            return _answering_straight(Llama(**settings))

    global note
    layers = _gpu_layers()
    _llm = make(layers)
    if layers != 0 and _offloads() and not _sane(_llm):
        # Some graphics chips (a virtual Mac's, an old driver) run the model but return nonsense. The processor is
        # slower but right: think there from now on in this process.
        close = getattr(_llm, "close", None)
        if close:
            try:
                close()
            except Exception:
                pass
        _llm = None
        os.environ["LUMA_GPU_LAYERS"] = "0"
        _llm = make(0)
        note = "My brain came out garbled on the graphics chip, so I'm thinking on the processor instead. A bit slower, but right."
    _llm_path = model_path
    return _llm


note = ""  # what the brain had to change about itself, in plain words


def garbled_seen():
    """A reply came out as symbols after the start-up check passed (a graphics chip that goes bad partway): think on the processor from the next turn on."""
    global _llm, note
    from luma.llm import worker
    if worker.enabled():
        worker.brain().to_processor()
        return
    if os.environ.get("LUMA_GPU_LAYERS") == "0":
        return
    os.environ["LUMA_GPU_LAYERS"] = "0"
    with _inference_lock:
        _llm = None  # reloaded on the processor next time
    note = "My brain came out garbled on the graphics chip, so I'm thinking on the processor instead. A bit slower, but right."


ODD = set("+#&@^~*<>=|\\{}[]_`")
READABLE = set(".,!?'\"%$:;()-/€£")


def garbled(text):
    """Symbols where words should be ('+A57', '#8++&B+,#$C8'): a model running wrong, not one that's just terse. Numbers are
    words here ("the S&P 500 is at 7,727.85, up 0.67%", "7:30"), emoji are fine ("😭😭" is an answer), and so is code."""
    text = re.sub(r"(?<=[A-Za-z])&(?=[A-Za-z])|(?:(?<=\s)|^)#(?=[A-Za-z])", "", text or "")  # "R&B", "AT&T", "#tbt" are words
    compact = "".join(text.split())
    if len(compact) < 3 or "```" in text:
        return False
    odd = sum(ch in ODD for ch in compact)
    readable = sum(ch.isalnum() or ord(ch) > 0x2000 or ch in READABLE for ch in compact)
    if odd / len(compact) > 0.15 or readable / len(compact) < 0.6:
        return True
    # One "word" mixing letters with digits and symbols ("BBEC&7%.G") is never a reply; a link, a price, a time or a word is.
    return len(text.split()) == 1 and len(compact) >= 5 and not ONE_WORD.fullmatch(compact) \
        and bool(re.search(r"[A-Za-z]", compact)) and bool(re.search(r"[\d\W_]", compact))


ONE_WORD = re.compile(r"(?:https?://|www\.)\S+|[\w.+-]+@[\w-]+\.[\w.]+|[$€£]?\d[\d,.:]*%?[.!?]*|\d{1,2}(?::\d{2})?(?:am|pm|AM|PM)[.!?]*|"
                      r"[^\x00-\x7f]*[A-Za-z]+(?:['’-][A-Za-z]+)*[.!?…,]*[^\x00-\x7f]*|[#@]\w+|[^\x00-\x7f]+[.!?]*", re.UNICODE)  # "NAHHH😭😭" is a word


def _offloads():
    """This build can put the model on a graphics chip at all (Metal on a Mac): only then is there a chip to check."""
    try:
        import llama_cpp
        return bool(llama_cpp.llama_supports_gpu_offload())
    except Exception:
        return True


def _sane(model):
    """One tiny, fixed question right after loading, behind Luma's full instructions: real words back, or this model is running
    wrong here. The long prompt matters: a virtual Mac's graphics chip answered a bare "say hello" fine and then turned the first
    real, full-length reply into symbols."""
    try:
        setup = build_plan_prompt([], {}, "friend", normalize_profile(None), "unknown")
        reply = model.create_chat_completion(messages=[{"role": "system", "content": setup}, {"role": "user", "content": "Say hello in a few words."}],
                                             max_tokens=16, temperature=0)["choices"][0]["message"]["content"]
    except Exception:
        return True  # it couldn't answer at all: that's handled where it happens, not mistaken for nonsense
    if not isinstance(reply, str):
        return True
    import re
    return not garbled(re.sub(r"</?think>", "", reply))


def _strip_repetition(text: str) -> str:
    """Truncate at the first detected repetition. Then trim to the last clean sentence end."""
    import re
    words = text.split()
    n = len(words)
    if n < 2:
        return text

    norm = [w.lower().strip(" .,!?;:\"'") for w in words]
    earliest_cut = None

    def consider(cut_index: int) -> None:
        nonlocal earliest_cut
        if earliest_cut is None or cut_index < earliest_cut:
            earliest_cut = cut_index

    # Single word repeated 2+ times in a row: "that that", "inna inna"
    for i in range(n - 1):
        if norm[i] and norm[i] == norm[i + 1]:
            consider(i + 1)
            break

    # 2-word phrase repeated 2+ times: "tend to tend to"
    for i in range(n - 3):
        phrase = norm[i : i + 2]
        if phrase[0] == "" and phrase[1] == "":
            continue
        if norm[i + 2 : i + 4] == phrase:
            consider(i + 2)
            break

    # 3+ word phrase repeated 2+ times
    for span in range(3, n // 2 + 1):
        for i in range(n - span * 2 + 1):
            if norm[i : i + span] == norm[i + span : i + span * 2]:
                consider(i + span)
                break

    if earliest_cut is not None:
        truncated = " ".join(words[:earliest_cut]).strip(" .,")
        # trim to the last complete sentence so the audio doesn't end mid-thought
        # Find the last sentence-ending punctuation and truncate there
        last_end = max(truncated.rfind('.'), truncated.rfind('!'), truncated.rfind('?'))
        if last_end > 10:
            return truncated[:last_end + 1].strip()
        return truncated

    return text


def _sanitize(text: str) -> str:
    """Remove non-ASCII characters and collapse whitespace."""
    cleaned = "".join(c if ord(c) < 128 else " " for c in text)
    return " ".join(cleaned.split())


def rewrite(prompt: str, max_tokens: int = 90, cancel_event=None) -> str:
    """A quick, short, low-temperature pass (no persona, no tools, no history): turning a messy message into a clear one."""
    from luma.llm import worker
    if worker.enabled():
        return worker.brain().call("rewrite", {"prompt": prompt, "max_tokens": max_tokens}, cancel_event=cancel_event)
    return _rewrite_here(prompt, max_tokens, cancel_event)


def _rewrite_here(prompt: str, max_tokens: int = 90, cancel_event=None, on_text=None) -> str:
    own = [{"role": "system", "content": "You rewrite messages into clear instructions. Answer with the rewrite only, as plain text."},
           {"role": "user", "content": prompt}]
    settings = dict(max_tokens=max_tokens, temperature=0.1, top_p=0.9)
    with _model_access(cancel_event):
        model = _load_model()
        messages = _keeping_steady(own)
        try:
            said = _complete(model, cancel_event, messages=messages, **settings).strip()
        except Exception as error:
            if messages is own or not _template_refused(error):
                raise
            return _complete(model, cancel_event, messages=own, **settings).strip()  # a template that takes one system message
    if messages is not own and said.startswith("{"):
        try:  # behind Luma's steady instructions a small brain may still answer in their reply format
            said = str(json.loads(said).get("text") or said).strip()
        except (ValueError, AttributeError):
            pass
    return said


YES_NO = {"type": "object", "properties": {"answer": {"type": "string", "enum": ["YES", "NO"]}}, "required": ["answer"]}


def yes_or_no(question: str, cancel_event=None) -> str:
    """One plain question answered with YES or NO and nothing else (Luma's safety question). Asked as an ordinary message, a
    brain trained to talk like a friend answered it like a friend, never with a YES; held to the two words, it has to choose."""
    from luma.llm import worker
    if worker.enabled():
        return worker.brain().call("yes_or_no", {"question": question}, cancel_event=cancel_event)
    return _yes_or_no_here(question, cancel_event)


def _yes_or_no_here(question: str, cancel_event=None, on_text=None, alone=False) -> str:
    """`alone` is for measuring only (scripts/human_eval.py, `safety --sets`): the question with nothing before it, to see
    what a small device's answer owes to the steady instructions it's asked after. Nothing in Luma asks it that way."""
    own = [{"role": "system", "content": "You answer one question about a message with YES or NO."},
           {"role": "user", "content": question}]
    settings = dict(max_tokens=16, temperature=0, response_format={"type": "json_object", "schema": YES_NO})
    with _model_access(cancel_event):
        model = _load_model()
        # a $250 device keeps Luma's steady instructions in memory for the next reply
        messages = own if alone else _keeping_steady(own)
        try:
            raw = _complete(model, cancel_event, messages=messages, **settings)
        except Exception as error:
            if messages is own or not _template_refused(error):
                raise
            raw = _complete(model, cancel_event, messages=own, **settings)
    try:
        answer = str(json.loads(raw).get("answer", ""))
    except (ValueError, AttributeError, TypeError):
        answer = str(raw or "")
    return "YES" if re.match(r"^\W*yes\b", answer, re.I) else "NO"


def generate(messages: list[dict], max_tokens: int = 180, system_prompt: Optional[str] = None, cancel_event=None) -> str:
    """Send a chat-formatted message list to the LLM and return the reply text."""
    from luma.llm import worker
    if worker.enabled():
        return worker.brain().call("generate", {"messages": messages, "max_tokens": max_tokens, "system_prompt": system_prompt}, cancel_event=cancel_event)
    return _generate_here(messages, max_tokens, system_prompt, cancel_event)


def _generate_here(messages: list[dict], max_tokens: int = 180, system_prompt: Optional[str] = None, cancel_event=None, on_text=None) -> str:
    full_messages = [{"role": "system", "content": system_prompt or SYSTEM_PROMPT}] + messages
    with _model_access(cancel_event):
        model = _load_model()
        raw = _complete(model, cancel_event,
            messages=full_messages,
            max_tokens=max_tokens,
            temperature=0.65,
            mirostat_mode=2,
            mirostat_tau=3.5,
            mirostat_eta=0.1,
            repeat_penalty=1.8,
            stop=["<|eot_id|>", "<|end_of_text|>"],
        ).strip()
    cleaned = _strip_repetition(_sanitize(raw))
    # Ensure the response ends with terminal punctuation so TTS doesn't trail off
    if cleaned and not cleaned.endswith(('.', '!', '?')):
        cleaned += '.'
    return cleaned
