"""A timer asked for the way people ask (Dec 4).

The code that starts a timer read a whole number and a unit, in two word orders, and nothing else: with no brain,
"set a timer for half an hour", "set a timer for an hour and a half", "can you set a timer for 45 minutes" and "set a
20 minute timer for the pasta" all got "How long should the timer be?". A timer is the first thing anyone asks a
speaker for, and it's one of the things Luma promises still work when its brain is down.

asked() reads the whole message as an ask for a timer and returns (its name or None, seconds), or None when it isn't
one. Only an ask: a story with a timer in it ("i set a timer and still burned the rice") starts nothing, and "set a
timer" with no length is still asked "How long?"."""
from __future__ import annotations

import re

NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
           "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "twenty five": 25, "twenty-five": 25, "thirty": 30, "forty": 40,
           "forty five": 45, "forty-five": 45, "fifty": 50, "sixty": 60, "ninety": 90}
_NUM = r"(?:\d{1,5}(?:\.5)?|" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r")"
_UNIT = r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?)"
_PIECE = rf"(?:half an? (?:hour|minute)|{_NUM}(?:\s+and\s+a\s+half)?[\s-]*{_UNIT}(?:\s+and\s+a\s+half)?)"
_DUR = rf"{_PIECE}(?:,?\s+(?:and\s+)?{_PIECE})?"
PIECE = re.compile(rf"half an? (?P<half>hour|minute)|(?P<n>{_NUM})(?P<h1>\s+and\s+a\s+half)?[\s-]*(?P<unit>{_UNIT})(?P<h2>\s+and\s+a\s+half)?", re.I)
_LEAD = (r"^\W*(?:(?:hey |ok(?:ay)? |yo )?luma[, ]+)?(?:(?:can|could|would|will) (?:you|u) (?:please )?|please |pls |go ahead and |"
         r"i need you to |i'?d like you to |let'?s )*")
_VERB = r"(?:set|start|put|give me|make|run|do|begin|create|get me)"
_NAME = r"[a-z][\w'-]*(?: [a-z][\w'-]*){0,2}"
_END = r"\W*(?:please|pls|thanks|thank you)?\W*$"
SHAPES = [
    # "set a timer for half an hour", "put a timer on for 20 minutes", "set a pasta timer for 12 minutes"
    re.compile(_LEAD + rf"{_VERB}\s+(?:me\s+)?(?:(?:a|an|another|the|my)\s+)?(?:(?P<name>{_NAME})\s+)?(?:timer|countdown)(?:\s+on)?(?:\s+(?:for|of|to))?\s+"
               rf"(?P<dur>{_DUR})(?:\s+for\s+(?:the\s+|my\s+)?(?P<name2>{_NAME}))?" + _END, re.I),
    # "set a 20 minute timer for the pasta", "give me a 3 minute timer", "20 minute timer", "start a 10 minute egg timer"
    re.compile(_LEAD + rf"(?:{_VERB}\s+(?:me\s+)?)?(?:(?:a|an|another)\s+)?(?P<dur>{_DUR})\s+(?:(?P<name>{_NAME})\s+)?(?:timer|countdown)"
               rf"(?:\s+for\s+(?:the\s+|my\s+)?(?P<name2>{_NAME}))?" + _END, re.I),
    # "timer 15 minutes", "timer for two and a half minutes"
    re.compile(_LEAD + rf"(?:(?P<name>{_NAME})\s+)?(?:timer|countdown)(?:\s+(?:for|of))?\s+(?P<dur>{_DUR})(?P<name2>(?!x)x)?" + _END, re.I),
]
NOT_A_NAME = {"the", "my", "another", "a", "an", "new", "second", "quick", "short", "little", "kitchen", "cooking", "one", "more", "other", "that", "this"}
MOST = 86400


def seconds(words):
    """How long they said, in seconds; None when the words aren't just a length of time."""
    total, at = 0.0, 0
    for piece in PIECE.finditer(words):
        if re.sub(r"\band\b|[,\s]", "", words[at:piece.start()]):
            return None
        at = piece.end()
        if piece["half"]:
            total += 1800 if piece["half"].lower() == "hour" else 30
            continue
        n = piece["n"].lower()
        amount = float(n) if n[0].isdigit() else NUMBERS[n]
        amount += 0.5 if (piece["h1"] or piece["h2"]) else 0
        unit = piece["unit"].lower()
        total += amount * (3600 if unit.startswith("h") else 60 if unit.startswith("m") else 1)
    if not at or words[at:].strip():
        return None
    return int(total) if total == int(total) else None


def asked(said):
    """(name or None, seconds) when the whole message asks for a timer of some length; None when it doesn't."""
    said = " ".join(str(said or "").split())
    if not said or len(said) > 120 or "?" in said.rstrip("?! "):
        return None
    for shape in SHAPES:
        found = shape.match(said)
        if not found:
            continue
        length = seconds(found["dur"])
        if not length or not 1 <= length <= MOST:
            return None
        name = (found["name2"] or found["name"] or "").strip().lower()
        return (name if name and name not in NOT_A_NAME else None), length
    return None


def unnamed(length):
    """What a timer nobody named is called: "12-minute", "90-second", "2-hour" (household.UNNAMED knows these)."""
    if length % 3600 == 0:
        return f"{length // 3600}-hour"
    if length % 60 == 0:
        return f"{length // 60}-minute"
    return f"{length}-second"
