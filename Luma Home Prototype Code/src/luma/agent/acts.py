"""What a brain does has to be something they asked for.

Found Dec 16, the owner's first real talk with the Mac app (the stock 4B, answering in one trip, heard through a
microphone). A brain is offered Luma's tools and picks one, and nothing checked the pick against what was said:

- "I didn't hear the timer go off." -> the brain cancelled the running timer ("Your 330-second timer is cancelled.").
- "Let me know what is done" -> the brain reached for the texting tool with nobody to text, and Luma said the tool's own
  refusal out loud: "recipient must be nonempty text of at most 2000 characters."
- "What about the five seconds on me?" (heard for "the five-second one") -> a timer called "5 PM" nobody asked for.
- "make one for five seconds then" -> "I'll just set it right now." and no timer at all.

The rule is the one Luma already has for requests it rewrites (`Agent._adds_details`): what Luma acts on is made of
what they said. Here it's applied to a brain's own tool call, by code, for the tools a wrong pick hurts most:

- A timer is cancelled, paused or carried on only when their words say so (`CONTROL`). Otherwise they're told how the
  timer stands, which is what "I didn't hear it go off" is asking.
- A timer's length is the length they said (`length_said`), never the brain's own number. No length said: Luma asks
  how long, and the next thing they say is the answer.
- A text to someone is prepared only when they asked for one (`MESSAGE`), named who it's for, or Luma had just asked
  them about one. Otherwise it's talk.
- A reply that says a timer is being set when none was (`CLAIMS`) is made true: started from the length they said, or
  asked about. Luma never says it did something it didn't.

And a tool's refusal is never said in a program's words (`plain_refusal`).

`check(agent, name, arguments, said)` is asked in `Agent._chat` where a brain's tool call is about to be carried out;
`said_and_done(agent, said, result)` in `Agent.chat` once the reply is known. Neither can make Luma do more than a
brain asked for: they only hold back, correct a length to the one that was said, or ask.
"""
from __future__ import annotations

import re

from luma.agent import timers

CANCEL = re.compile(
    r"\b(?:cancel|stop|delete|clear|remove|kill|end|dismiss|scrap|silence|quiet (?:it|that|the|my)|"
    r"(?:shut|turn|switch) (?:(?:it|that|them|this|the|my) )?(?:[\w-]+ ){0,3}off|get rid of|never ?mind|forget (?:it|that|the|about)|"
    r"(?:don'?t|do not) need (?:it|that|the timer))\b", re.I)
PAUSE = re.compile(r"\b(?:pause|hold|freeze|wait)\b", re.I)
RESUME = re.compile(r"\b(?:resume|unpause|un-pause|continue|carry on|keep (?:it|that|the timer) going|back (?:on|up)|start (?:it|that|the timer) (?:back|again)|"
                    r"going again|restart)\b", re.I)
MESSAGE = re.compile(
    r"\b(?:texts?|texting|messages?|messaging|msg|sms|imessage|dm|whatsapp|send|write to|reply|respond|ping|shoot)\b|"
    r"\btell (?!me\b)(?!us\b)|\blet (?!me\b)(?!us\b)(?!you\b)(?!it\b)[\w' ]{1,30}? know\b|\bask (?!me\b)(?!away\b)", re.I)
ABOUT_A_TEXT = re.compile(r"\b(?:text|message|send it|say to|who(?:'s| is| should)|their number|what should it say)\b", re.I)
A_TIMER = re.compile(r"\b(?:timers?|countdown)\b", re.I)
# "a sec" and "a second" are never a length, and "a minute" only after "for": "hold on a minute" isn't sixty seconds.
_IDIOM = re.compile(r"^an? (?:sec|second|min|minute)s?$", re.I)
# A reply that says a timer is being set, or was.
CLAIMS = re.compile(
    r"\b(?:i(?:'ll| will|'m going to| am going to|'m gonna)|let me|lemme|i(?:'ve| have)|i just|i)\s+(?:just\s+|go ahead and\s+|now\s+)*"
    r"(?:set|start|setting|starting|started|run|kick off)\s+(?:it|that|one|a|an|the|your|you a|another|up a)\b(?![^.!?]{0,30}\b(?:reminder|alarm|event|appointment)\b)|"
    r"\b(?:timer|countdown)(?:'s| is| has been)? (?:set|started|running|going|on)\b|"
    r"\b(?:setting|starting) (?:a|the|your|that|another)\b[^.!?]{0,30}\b(?:timer|countdown)\b", re.I)
MACHINE = re.compile(r"must be|nonempty|at most \d+|\bcharacters\b|invalid|\brequired\b|do not match|declared fields|\bunknown\b|unsupported|"
                     r"not found in|\bexpected\b|\bNone\b|\bschema\b|\bargument", re.I)
HOW_LONG = "How long should the timer be?"
RECENT = 6   # messages back that still count as talking about a timer


def length_said(said):
    """The length of time said somewhere in their words, in seconds; None when there isn't one."""
    said = str(said or "")
    for found in re.finditer(timers._DUR, said, re.I):
        words = found.group(0)
        if _IDIOM.match(words.strip()) and not re.search(r"\b(?:for|of)\s+$", said[:found.start()], re.I):
            continue
        if re.match(r"\s*(?:ago|later|late|early|earlier|before|after|from now|old)\b", said[found.end():], re.I):
            continue   # "ten minutes ago", "five minutes late": a time that's gone by, not a timer's length
        length = timers.seconds(words)
        if length and 1 <= length <= timers.MOST:
            return length
    return None


def control_said(said):
    """What they asked to be done with a timer ("cancel", "pause", "resume"), or None."""
    said = str(said or "")
    if RESUME.search(said):
        return "resume"
    if CANCEL.search(said):
        return "cancel"
    if PAUSE.search(said):
        return "pause"
    return None


def message_asked(said):
    return bool(MESSAGE.search(str(said or "")))


def about_a_timer(agent, said):
    """A timer is what they're talking about: named now, named in the last few things said, or one is running."""
    if A_TIMER.search(str(said or "")):
        return True
    try:
        recent = [str(m.get("content") or "") for m in list(getattr(agent, "history", []) or [])[-RECENT:]]
        if any(A_TIMER.search(text) for text in recent):
            return True
        return bool(agent.household.timers(agent.mode))
    except Exception:
        return False


def _free_name(agent, length):
    name = base = timers.unnamed(length)
    taken, n = {t["name"].casefold() for t in agent.household.timers(agent.mode)}, 2
    while name.casefold() in taken:
        name, n = f"{base} {n}", n + 1
    return name


def ask_how_long(agent):
    agent.unfinished = {"prefix": "set a timer for ", "at": agent.clock(), "intent": "timer"}
    return {"text": HOW_LONG, "asked": True, "section": "cooking"}


def plain_refusal(error, fallback):
    """A tool's refusal, said only when it reads like a sentence for a person."""
    words = str(error or "").strip()
    return fallback if not words or MACHINE.search(words) else words


def check(agent, name, arguments, said):
    """A brain is about to do this. None: go ahead as it is. {"result": ...}: don't, say this instead.
    {"name": ..., "arguments": ...}: do this, corrected to what they said."""
    arguments = arguments if isinstance(arguments, dict) else {}
    said = str(said or "")
    if name == "timers.control":
        action = str(arguments.get("action") or "").lower()
        action = {"stop": "cancel", "end": "cancel", "kill": "cancel", "delete": "cancel", "dismiss": "acknowledge"}.get(action, action)
        asked = control_said(said)
        if action == "acknowledge" or (asked and (asked == action or asked == "cancel")):
            return None
        return {"result": agent.propose("timers.list", {})}   # nothing asked for: how the timer stands, never a cancel
    if name == "timers.start":
        length = length_said(said)
        if not length:
            return {"result": ask_how_long(agent)}
        given = str(arguments.get("name") or "").strip()
        theirs = given and given.casefold() in said.casefold() and given.casefold() not in timers.NOT_A_NAME
        return {"name": name, "arguments": {"name": given if theirs else _free_name(agent, length), "seconds": length}}
    if name == "messages.prepare":
        who = str(arguments.get("recipient") or "").strip()
        named = bool(who) and re.search(r"\b" + re.escape(who.split()[0]) + r"\b", said, re.I)
        asked_about_one = ABOUT_A_TEXT.search(str(getattr(agent, "last_reply", "") or "")) and str(getattr(agent, "last_reply", "") or "").rstrip().endswith("?")
        if message_asked(said) or named or asked_about_one:
            return None
        return {"talk": True}
    return None


def heard(agent, said):
    """Read by code before any brain: with a timer in the talk, a length said with "make one for", "do another for",
    "set it for" or "what about the ... one" is that timer. (name, seconds, was_owed) or None."""
    said = " ".join(str(said or "").split())
    if not said or len(said) > 400 or not about_a_timer(agent, said):
        return None
    made = re.search(r"\b(?:make|set|start|do|try|run|give me|put|create)\s+(?:me\s+)?(?:it|that|one|another(?:\s+one)?|a (?:new|fresh|quick) one)\s+"
                     r"(?:on\s+)?(?:for|of|to|at)\s+(?P<dur>" + timers._DUR + r")", said, re.I)
    again = re.search(r"\b(?:do|try|run|set)\s+it\s+for\s+(?P<dur>" + timers._DUR + r")", said, re.I)
    other = re.search(r"\b(?:make|change)\s+(?:it|that)\s+(?P<dur>" + timers._DUR + r")\b", said, re.I)
    about = re.search(r"\bwhat about\s+(?:the\s+|a\s+|an\s+|that\s+|one\s+(?:for|of)\s+)?(?P<dur>" + timers._DUR + r")(?:\s+(?:one|timer|on me))?\W*$", said, re.I)
    another = re.search(r"\b(?:another|one more)(?:\s+one)?\s+for\s+(?P<dur>" + timers._DUR + r")", said, re.I)
    found = made or again or other or another or about
    if not found:
        return None
    length = timers.seconds(found["dur"])
    if not length or not 1 <= length <= timers.MOST or _IDIOM.match(found["dur"].strip()):
        return None
    return _free_name(agent, length), length, bool(about)


# "Save a timer for 5.30 on my calendar": a time of day, or five and a half minutes? Luma asks, and never guesses.
CLOCK_TIMER = re.compile(r"\b(?:timer|countdown)\b[^.?!]{0,25}?\b(?:for|at|to|till|until)\s+(?P<h>\d{1,2})[.:](?P<m>[0-5]\d)\b"
                         r"(?!\s*(?:seconds?|secs?|minutes?|mins?|hours?|hrs?)\b)", re.I)
_REMINDER = re.compile(r"\b(?:remind(?:er)?|calendar|alarm|the first|first one|at \d)", re.I)
_COUNTDOWN = re.compile(r"\b(?:timer|count ?down|minutes?|seconds?|the second|second one)\b", re.I)


def two_ways(said):
    """(hour, minute) when a timer was asked for with a clock time and no unit; None otherwise."""
    found = CLOCK_TIMER.search(str(said or ""))
    return (int(found["h"]), int(found["m"])) if found and 1 <= int(found["h"]) <= 23 else None


def which_way(agent, hour, minute):
    agent._which_way = {"h": hour, "m": minute, "turn": getattr(agent, "_turn_no", 0), "at": agent.clock()}
    length = f"{hour} minutes" + (f" and {minute} seconds" if minute else "")
    return {"text": f"Do you mean a reminder at {hour}:{minute:02d}, or a timer for {length}?", "asked": True,
            "choices": [f"A reminder at {hour}:{minute:02d}", f"A timer for {length}"]}


def which_way_answer(said, held):
    """Their answer to that question, as the plain request it means; None when it isn't an answer."""
    said, hour, minute = str(said or ""), held["h"], held["m"]
    if len(said.split()) > 12:
        return None
    if _REMINDER.search(said) and not re.search(r"\btimer\b", said, re.I):
        return f"remind me at {hour}:{minute:02d}"
    if _COUNTDOWN.search(said):
        return f"set a timer for {hour} minutes" + (f" and {minute} seconds" if minute else "")
    return None


def said_and_done(agent, said, result):
    """The net under it: a reply that says a timer is being set, on a turn where nothing was done, is made true. Started
    from the length they said; with no length said, asked about. Only talk is ever touched."""
    if not isinstance(result, dict) or not isinstance(result.get("text"), str):
        return result
    if not set(result) <= {"text", "choices", "noticed", "memory_full", "asked"}:
        return result
    if not CLAIMS.search(result["text"]) or not about_a_timer(agent, said):
        return result
    if re.search(r"\b(?:reminder|alarm|appointment|calendar)\b", result["text"], re.I) and not A_TIMER.search(result["text"]):
        return result
    length = length_said(said)
    if not length:
        return ask_how_long(agent)
    try:
        done = agent.propose("timers.start", {"name": _free_name(agent, length), "seconds": length})
    except Exception:
        return result
    return done
