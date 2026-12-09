"""Talking for a long while (the owner, Dec 9: "Luma should be able to do long replies, up to 10 minutes plus; them talking
cuts that audio ... the last thing we really need before human testing and buying a prototype").

Until then a reply was one trip through the brain: at most what a turn's tokens hold, about two minutes said out loud, so
"talk to me for 10 minutes" got two. A long reply is now told in parts:

1. The length. A plain "long story" or "in a lot of detail" is 5 minutes; "really long" or "as long as you want" is 15; a
   time said is that time ("for 20 minutes", "half an hour"), an hour at most. At 150 words a minute.
2. The opening first: a short part (about seventy words) written from the ask alone and streamed to the voice as the
   brain writes it, so the voice starts on its first sentence. (Run 114: with the plan written first, the first word came
   78 to 134 seconds after the ask on the stock 4B.)
3. A plan: one trip for the rest of the beats, told the opening, one short line each, so a long story holds together.
4. The parts, each told what's been said so far, spoken while the next is written (the voice reads from a queue). A part
   that comes back empty, the same as the last, or far shorter than asked gets one more try; still missed, that beat is
   passed over, and two in a row end it. (Run 114: Luma's own 4B and the stock 1.7B stopped after one part every time.)
5. Them talking stops it. Talking over Luma already cuts the voice (orchestrator.talked_over -> Agent.interrupt, which notes
   when); the telling keeps at most two parts ahead of the voice, so little is written that nobody hears, and where they cut
   in is worked out from when each part would have finished being said. It's kept for an hour: "keep going" picks up after
   the part they talked over, with a few words to find the thread again. Finished, "keep going" says so.

Each part has Luma's own polish (style.friend_style: never a made-up life, never "as an AI", no help-desk lines), with the
spoken-length cut off, since a long one was asked for. The safety net reads what they said before any of this; anything the
safety readers read is never a long reply. Kids mode can have one (a bedtime story), with the brain's kids rules. With no
brain there's nothing to tell it with, and the ordinary path answers.
"""
from __future__ import annotations

import re
import time

_now, _wait = time.monotonic, time.sleep   # the voice's clock (a test can stand in for it)
WPM = 150                 # words said a minute, out loud
FIRST = 70                # the first part: short, so the voice starts quickly
EACH = {"brief": 160, "balanced": 260, "detailed": 380}
LONGEST = 60              # minutes
KEPT_FOR = 3600           # a long reply that was stopped can be picked up for an hour
KEY = "_long_talk"

_NUM = r"(\d{1,3}|an?|one|two|three|five|ten|fifteen|twenty|thirty|forty|forty-five|sixty|half an?)"
WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "five": 5, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
         "forty-five": 45, "sixty": 60, "half a": 0.5, "half an": 0.5}
# What makes it a long one. A time on its own isn't ("set a timer for 10 minutes"): it has to be talk, a story or an explanation.
TALK = (r"(?:talk|speak|chat|ramble|narrate|tell|read|explain|teach|walk me through|go (?:on|deep)|story|meditation|podcast|"
        r"lecture|rundown|breakdown|history|keep talking)")
# "for 10 minutes" is how long; "the news from the last 6 hours" is a window of time, never a length (the full suite, Dec 9).
TIMED = re.compile(TALK + r"[^.?!]{0,60}?\bfor\s+(?:like\s+|about\s+|around\s+|a good\s+)?" + _NUM + r"\s*(?:-|\s)?(?P<unit>min(?:ute)?s?|hours?)\b|"
                   r"\b" + _NUM.replace("(", "(?P<n2>", 1) + r"\s*(?:-|\s)?(?P<unit2>min(?:ute)?|hour)\s+(?:long\s+)?" + TALK, re.I)
REALLY = re.compile(r"\b(?:really|super|very|extra|crazy|insanely)\s+long\b|\bas long as you (?:can|want|like)\b|\btake as long as you (?:want|like|need)\b|"
                    r"\bin as much detail as (?:you can|possible)\b|\bdon'?t stop\b", re.I)
LONG = re.compile(r"\b(?:a\s+)?long\s+(?:story|one|bedtime story|explanation|answer|talk)\b|\bstory[^.?!]{0,20}\ba long one\b|"
                  r"\bin (?:a lot of|great|full|lots of|real|crazy|as much) detail\b|\btell me everything (?:you know )?about\b|"
                  r"\bthe (?:full|whole|entire) (?:story|history)\b|\bwalk me through the (?:whole|entire)\b|\bgo deep on\b|"
                  r"\b(?:just\s+)?keep talking\b|\btalk to me for a (?:while|bit|long time)\b|\bfor a while\b[^.?!]{0,20}\bcan'?t sleep\b|"
                  r"\bkeep talking to me for a while\b", re.I)
WANTS_SHORT = re.compile(r"\b(?:one|a) sentence\b|\bshort\b|\bquick(?:ly)?\b|\bbrief(?:ly)?\b|\btl;?dr\b|\bin a nutshell\b", re.I)
NOT_AN_ASK = re.compile(r"^\W*(?:i|we|she|he|they|my|our)\b(?! want\b| wanna\b| need\b| like hearing\b)|\blong story short\b|\bthat took\b|"
                        r"\b(?:timer|alarm|remind|wake me|be back|in \d+ (?:min|hour))", re.I)
RESUME = re.compile(r"^\W*(?:(?:ok(?:ay)?|sorry|yeah|yes|go ahead|please|luma)[, ]+)*(?:keep going|go on|continue|carry on|and then what|"
                    r"what happened next|then what|finish (?:the|your) (?:story|thought)|where were we|you can keep going|go ahead and finish)\W*(?:please)?\W*$", re.I)
ENOUGH = re.compile(r"^\W*(?:that'?s enough|ok(?:ay)? that'?s (?:enough|good)|you can stop(?: there)?|no more(?: story)?|"
                    r"stop the story|i'?m good,? thanks?)\W*$", re.I)


def minutes_asked(text):
    """The minutes Luma aims for when this asks it to talk a long while, or None."""
    said = " ".join(str(text or "").split())
    if not said or len(said) > 400 or WANTS_SHORT.search(said) or NOT_AN_ASK.search(said):
        return None
    m = TIMED.search(said)
    if m:
        raw = (m.group(1) or m.group("n2") or "").lower()
        n = float(raw) if raw.isdigit() else WORDS.get(raw, 1)
        unit = (m.group("unit") or m.group("unit2") or "").lower()
        minutes = n * 60 if unit.startswith("hour") else n
        return max(1, min(LONGEST, round(minutes)))
    if re.search(r"\bfor half an hour\b|\bhalf-hour\b", said, re.I) and re.search(TALK, said, re.I):
        return 30
    if re.search(r"\bfor (?:an|one) hour\b|\bhour-long\b", said, re.I) and re.search(TALK, said, re.I):
        return 60
    if REALLY.search(said) and re.search(TALK, said, re.I):   # "a really long day" is a day, not a story
        return 15
    if LONG.search(said):
        return 5
    return None


OPENING = "the opening, already said"


def _open_prompt(ask, words, kids):
    """The first part, written from the ask alone, so the voice starts before any plan exists (run 114: planning first put the
    first word 78 to 134 seconds away on the stock 4B)."""
    return (f"They asked you: \"{ask}\". You're telling it out loud, a part at a time, for a long while.\nThis is the very start.\n"
            f"Open it now. About {words} words, spoken the way you'd say it: no headings, no lists, no markdown, and don't wrap up yet: "
            "the next part follows straight on." + (" Keep it gentle and right for a child." if kids else ""))


def _plan_prompt(ask, beats, kids, opening=""):
    return (f"They asked you: \"{ask}\". You'll answer out loud, in parts, for a long while. "
            + (f"You've already opened with: \"{' '.join(opening.split()[:120])}\"\n" if opening else "")
            + f"Plan it first: write exactly {beats} beats" + (" that carry on from that opening" if opening else "")
            + ", one short line each, numbered 1 to " + str(beats) + ", that carry it to a natural end. "
            + ("Keep it gentle and right for a child. " if kids else "") + "Only the numbered lines, nothing else.")


def _part_prompt(ask, beats, i, tail, words, last, kids, cut=False):
    plan = "\n".join(f"{n + 1}. {b}" for n, b in enumerate(beats))
    where = f"Say beat {i + 1} of {len(beats)} now: {beats[i]}"
    return (f"They asked you: \"{ask}\". You're telling it out loud, a part at a time.\nThe plan:\n{plan}\n"
            + (f"What you just said ends with: \"...{tail}\"\n" if tail else "This is the very start.\n")
            + ("They talked over you near the end of that bit and asked you to keep going: open with a few words that pick the thread "
               "back up, don't start over.\n" if cut else "")
            + f"{where}\nAbout {words} words, spoken the way you'd say it: no headings, no lists, no markdown, don't repeat what you said, "
            + ("and bring it to a gentle, natural end." if last else "and don't wrap up yet: the next part follows straight on.")
            + (" Keep it gentle and right for a child." if kids else ""))


def _beats(agent, ask, n, cancel_event, opening=""):
    out = _brain(agent, _plan_prompt(ask, n, agent.mode == "kids", opening), cancel_event)
    lines = [re.sub(r"^\W*\d{1,2}[.)]\s*", "", line).strip(" -*") for line in str(out or "").splitlines()]
    lines = [line for line in lines if 3 <= len(line) <= 200][:n]
    while len(lines) < n:   # a plan that came back short: the rest just carries on
        lines.append("carry it on from where you are" if len(lines) < n - 1 else "bring it to a natural end")
    return lines


def _brain(agent, prompt, cancel_event, profile=None, stream=False):
    import contextlib
    import threading
    # A part isn't streamed raw: it's polished first, then handed to the voice. The first part is the exception (stream=True):
    # the voice starts on its first sentence as the brain writes it, through the same sentence filter as any reply
    # (Agent._unspeakable: never a made-up life, never "I'm a person").
    with (contextlib.nullcontext() if stream else agent._silent()):
        out = agent.call_planner([{"role": "user", "content": prompt}], [], {}, cancel_event or threading.Event(), profile=profile)
    text = out.get("text") if isinstance(out, dict) else None
    return text.strip() if isinstance(text, str) else ""


def _polish(said, part):
    from luma.agent import style
    part = re.sub(r"(?m)^\s*(?:#{1,6}\s+|[-*•]\s+|\d{1,2}[.)]\s+)", "", str(part or ""))
    part = re.sub(r"\*\*([^*]+)\*\*|__([^_]+)__", lambda m: m.group(1) or m.group(2), part)
    fixed, _ = style.friend_style(part, said, depth=True)   # depth: the spoken-length cut is off, a long one was asked for
    return " ".join(str(fixed or "").split())


# One more try for a part that came back empty, the same as the last, or far shorter than asked (run 114: Luma's own 4B and the
# stock 1.7B stopped after one part every time, and the telling ended there). Twice missed, that beat is passed over; two beats
# in a row missed, it ends there.
RETRY = {"empty": "Say it now, in your own words.",
         "repeat": "Don't repeat what you just said: move on to this beat, with new things in it.",
         "short": "That's too short: say more, about {words} words."}


def _same(a, b):
    x, y = set(a.lower().split()), set(b.lower().split())
    return bool(x) and len(x & y) >= 0.7 * len(x)


def _seconds(agent, words):
    try:
        speed = float((agent.voice_preferences or {}).get("speed") or 1.0)
    except Exception:
        speed = 1.0
    return words / WPM * 60 / max(0.5, min(2.0, speed))


def _where_cut(state, cut_at):
    """Which beat to pick up from: the one after the part that was being said when they talked over it (worked out from when
    each part would have finished being said). (next beat, the last words said, whether it was cut partway)."""
    log, since = state.get("log") or [], state.get("speaking_from")
    if not log or since is None or cut_at is None or cut_at < since:
        return state.get("next", 0), state.get("tail", ""), False
    elapsed = cut_at - since
    for row in log:
        if row["end"] > elapsed:
            return row["beat"] + 1, row["tail"], True
    return state.get("next", len(state.get("beats") or [])), log[-1]["tail"], False


def _until(agent, due, cancelled):
    """Wait for the voice to catch up, without holding Luma's lock: a timer or an alarm is checked under it once a second
    (Agent.tick), and a ten-minute story mustn't keep one from going off."""
    lock = getattr(agent, "lock", None)
    saved = lock._release_save() if lock is not None and hasattr(lock, "_is_owned") and lock._is_owned() else None
    try:
        while _now() < due and not cancelled():
            _wait(min(0.2, max(0.01, due - _now())))
    finally:
        if saved is not None:
            lock._acquire_restore(saved)


def tell(agent, ask, minutes, cancel_event=None, resume=None):
    """Tell it, a part at a time, handing each part to the voice as it's ready. The whole of what was said comes back.

    With a voice listening (on_text), the telling keeps at most two parts ahead of what's been said: a brain writes far faster
    than a voice speaks, and a ten-minute story written in a minute would leave nothing to pick up from when they talk over
    it at minute three. So each part waits until the part before last has been said, and where they cut in is worked out from
    when each part would have finished being said."""
    kids = agent.mode == "kids"
    per = EACH.get((agent.profile or {}).get("verbosity"), EACH["balanced"])
    target = minutes * WPM
    cut = False
    if resume:
        beats, said_before = resume["beats"], resume.get("said", 0)
        i, tail, cut = _where_cut(resume, getattr(agent, "_cut_at", None))
    else:
        n = max(2, min(40, 1 + -(-(target - FIRST) // per)))
        beats, i, tail, said_before = [OPENING] + [""] * (n - 1), 0, "", 0
    detailed = {**(agent.profile or {}), "verbosity": "detailed"}
    feed = getattr(agent, "_on_text", None)
    told, words, stopped, last_part = [], said_before, False, ""
    log, since, said_for, misses, missed_in_a_row = [], None, 0.0, [], 0
    cancelled = lambda: cancel_event is not None and cancel_event.is_set()   # noqa: E731
    first = i
    if not resume:
        # The opening first, from the ask alone, streamed to the voice as it's written; the plan after, from what was said.
        agent._streamed = None
        raw = _brain(agent, _open_prompt(ask, FIRST, kids), cancel_event, stream=bool(feed))
        spoken = bool((getattr(agent, "_streamed", None) or {}).get("spoken"))
        part = _polish(ask, raw)
        if cancelled():
            stopped = True
        elif part:
            told.append(part)
            words += len(part.split())
            tail, last_part = " ".join(part.split()[-50:]), part
            if feed:
                if not spoken:
                    try:
                        feed(part + " ")
                    except Exception:
                        pass
                since = _now()
                said_for += _seconds(agent, len(part.split()))
                log.append({"beat": 0, "end": said_for, "tail": tail})
        else:
            misses.append({"beat": 0, "why": "empty"})
        i = 1
        if not stopped:
            beats = [OPENING] + _beats(agent, ask, n - 1, cancel_event, opening=part)
            stopped = cancelled()
    while i < len(beats) and not stopped:
        if cancelled():
            stopped = True
            break
        if feed and len(log) >= 2:   # two parts ahead of the voice at most
            _until(agent, since + log[-2]["end"], cancelled)
            if cancelled():
                stopped = True
                break
        size, last = per, i == len(beats) - 1
        prompt = _part_prompt(ask, beats, i, tail, size, last, kids, cut=cut and i == first)
        part = _polish(ask, _brain(agent, prompt, cancel_event, profile=detailed))
        why = "empty" if not part else "repeat" if last_part and _same(part, last_part) else \
              "short" if not last and len(part.split()) < 0.35 * size else None
        if why and not cancelled():
            misses.append({"beat": i, "why": why})
            again = _polish(ask, _brain(agent, prompt + "\n" + RETRY[why].format(words=size), cancel_event, profile=detailed))
            if again and not (last_part and _same(again, last_part)) and (why != "short" or len(again.split()) > len(part.split())):
                part, why = again, None
            elif why == "short":
                why = None   # a short part beats none
        if cancelled():
            stopped = True
            break
        if why:   # nothing, or the brain going round in a loop: never repeat; pass this beat over, and two in a row ends it
            missed_in_a_row += 1
            if missed_in_a_row >= 2:
                break
            i += 1
            continue
        missed_in_a_row = 0
        told.append(part)
        words += len(part.split())
        tail, last_part = " ".join(part.split()[-50:]), part
        if feed:
            try:
                feed(part + " ")
            except Exception:
                pass
            if since is None:
                since = _now()
            said_for += _seconds(agent, len(part.split()))
            log.append({"beat": i, "end": said_for, "tail": tail})
        i += 1
    state = {"ask": ask, "beats": beats, "next": i, "tail": tail, "said": words, "at": agent.clock(), "minutes": minutes,
             "log": log, "speaking_from": since}
    if stopped:
        state["next"], state["tail"], _ = _where_cut(state, _now()) if feed else (i, tail, False)
        setattr(agent, KEY, state)
    elif feed and log:
        setattr(agent, KEY, {**state, "finished": True})   # still being said: talked over later, it can be picked up from there
    else:
        setattr(agent, KEY, None)
    text = " ".join(told).strip()
    out = {"text": text or "I lost my thread there. Want me to start it again?", "long_talk": {"minutes": minutes, "parts": len(told),
           "words": len(text.split()), "stopped": stopped, "misses": misses}, "handy": True}
    if feed and text:
        out["streamed"] = True
    return out


def heard(agent, text, cancel_event=None):
    """A reply when this message asks for a long one, picks one up again, or says that's enough. None otherwise."""
    from luma.agent import friendcheck
    from luma.agent.runtime import CRISIS
    said = str(text or "")
    if not said.strip() or CRISIS.search(said.lower()) or friendcheck.at_risk(said) or friendcheck.worth_asking(said):
        return None
    if not agent.use_model and agent.planner is None:
        return None
    paused = getattr(agent, KEY, None)
    if paused and agent.clock() - paused.get("at", 0) > KEPT_FOR:
        setattr(agent, KEY, None)
        paused = None
    if paused and ENOUGH.match(said):
        setattr(agent, KEY, None)
        return {"text": "Okay. We can pick it up another time.", "handy": True}
    if paused and RESUME.match(said):
        nxt, _, _ = _where_cut(paused, getattr(agent, "_cut_at", None))
        if nxt >= len(paused["beats"]):
            setattr(agent, KEY, None)
            return {"text": "That was the end of that one. Want another?", "handy": True}
        return tell(agent, paused["ask"], paused["minutes"], cancel_event, resume=paused)
    minutes = minutes_asked(said)
    if minutes is None:
        return None
    return tell(agent, said, minutes, cancel_event)
