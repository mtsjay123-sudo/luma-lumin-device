"""Five or ten things in one message (the owner, Dec 7: "Hey Luma, I want you to do this, and this ... it needs to
break it all down, put that into the memory, and get it done").

`split` reads a message for the separate asks in it and hands back each one as it would be said alone, or None when
it's one ask, one story or one question. Agent._several then runs each through Luma's own path, one after another, in
the order said: each is done the way it always is (an alarm by code, a fact kept as a card, a question answered), and
the replies come back together as one numbered reply.

A message is split only where a person plainly starts a new ask:
- a new line, a numbered or bulleted item, a semicolon, a new sentence;
- "and then", "then", "also", "plus";
- a comma or a plain "and" when what follows starts with a request ("..., add eggs to the list", "and set an alarm").
A plain "and" inside a reminder or a message to someone is part of it ("remind me to call sam and feed the cat",
"text priya that i'll be late and to start without me"), and so is "and" before a pronoun ("tell me a joke and make
it a good one") or before something that isn't a request ("call mom and dad", "the lights and the tv").
Each part must be a request, a quick question or a fact about their life ("my sister's birthday is june 3"); a piece
that's none of those (a story, a feeling) stays with the ask before it, and with fewer than two parts nothing is split.
Never anything the safety readers read: that's checked on the whole message before this is asked (Agent._chat).
"""
from __future__ import annotations

import re

MOST = 12           # more than this in one message is answered as the first twelve, and Luma says so

LEAD_IN = re.compile(r"^(?:(?:hey|hi|ok(?:ay)?|yo)\s+)?(?:luma[,!]?\s+)?(?:(?:so|ok(?:ay)?|alright|please|pls)[,]?\s+)*"
                     r"(?:i (?:want|need) you to|i'?d like you to|can you|could you|would you|will you|please|pls)?\s*", re.I)
NUMBERED = re.compile(r"^\s*(?:\d{1,2}[.)]|[-•*])\s+")
VERB = (r"(?:set|start|add|put|remind|text|message|email|e-mail|send|call|ring|play|turn|switch|dim|brighten|open|close|lock|unlock|shut|raise|"
        r"lower|make|book|schedule|order|buy|find|look|search|check|tell|read|show|give|write|draft|plan|note|remember|save|keep|"
        r"cancel|delete|stop|pause|mute|unmute|wake|get|take|move|clear|mark|create|translate|spell|convert|flip|roll|lights?|"
        r"bring|crank|launch|pull up|go to|forget|click|double click|type|scroll|paste|press|zoom|reload|refresh)")
QUICK_Q = r"(?:what(?:'?s| is) (?:the )?(?:time|weather|date|day)|what(?:'?s| is) \d+|what time|what day|how many|how much|how long|how far|is it going to|will it)"
QUOTED = re.compile(r"\b(?:is what|that's what|like) (?:my |his |her |their |our )?\w+(?: \w+)? (?:always |used to |would )?(?:say|said|says|tell|told)|"
                    r",? (?:my |his |her |their |our )?(?:mom|dad|mother|father|grandma|grandpa|teacher|boss|coach|friend|wife|husband)s? (?:always |used to |would )?(?:say|said|says)\b", re.I)
# Only a request or a quick question is an ask of its own: "did i win her back? no. did i try? yes" is a story told
# in questions, and an open question is one thing for the brain to answer whole (found by the full suite, Dec 7).
ASK = re.compile(r"^(?:" + VERB + r"\b|" + QUICK_Q + r"\b)", re.I)
LIGHTS = re.compile(r"^(?:the )?(?:\w+ )?(?:lights?|tv|fan|heat|ac) (?:on|off|out)$", re.I)
FACT = re.compile(r"^(?:my|our) [\w' -]{1,40}?(?:'s)? (?:\w+ )?(?:is|are|was|were|lives|works|turns|moved|has|likes|loves|hates|can't eat|is allergic)\b", re.I)
PRONOUN = re.compile(r"^[\w-]+(?: [\w-]+)? (?:it|them|that|this|those|these|him|her|me one)\b", re.I)   # "and text her", "and order them": the same ask
GO_TO = re.compile(r"^(?:go (?:in)?to|open|pull up|check|look at|get into|log ?in(?:to)?|sign in to)\s+(?:my|the)\s+[\w' -]{1,24}$", re.I)   # "go to my email and send ..."
ONTO_LIST = re.compile(r"\b(?:to|on|onto|in) (?:my|the) [\w' -]{0,20}list[.!]?$", re.I)
HOLDS_AND = re.compile(r"^(?:remind me|text|message|tell|email|e-mail|send (?:a )?(?:text|message|note|email))\b", re.I)
SENT = re.compile(r"(?<=[.!?])\s+(?=\S)")
STRONG = re.compile(r"\s*(?:;|,?\s+and then\s+|,?\s+then\s+|,?\s+(?:and )?also\s+|,?\s+plus\s+)\s*", re.I)
SOFT = re.compile(r"\s*(?:,\s*(?:and\s+)?|\s+and\s+)", re.I)


def _bare(part):
    part = NUMBERED.sub("", part.strip())
    part = re.sub(r"^(?:and|also|then|and then|and also|plus|oh and|oh,? and)[, ]+", "", part, flags=re.I)   # "... . also what's the weather"
    part = LEAD_IN.sub("", part, count=1).strip()
    return part.strip(" ,;")


def _kind(part):
    """'ask', 'fact' or None."""
    low = part.lower().rstrip(".! ")
    if not low:
        return None
    if ASK.search(low) or LIGHTS.match(low) or _theirs(low):
        return "ask"
    if FACT.match(low):
        return "fact"
    return None


def _theirs(text):
    """Asking Luma to be theirs is an ask of its own (Dec 16): "will you be my girlfriend and set a timer for five minutes"
    is two things, and each gets its answer."""
    from luma.agent import romance
    return bool(romance.asks_to_be_theirs(text))


def _soft(piece):
    """A piece split at commas and plain "and"s, only where what follows is a request of its own."""
    out = []
    pos = 0
    for m in SOFT.finditer(piece):
        right = piece[m.end():].strip()
        if not right or not (ASK.search(right.lower().split(",")[0].split(" and ")[0] + ("?" if right.endswith("?") else "")) or LIGHTS.match(right.lower().split(",")[0].strip(" .!"))
                             or _theirs(right.lower())):
            continue
        rlow = right.lower()
        if _theirs(rlow):
            pass   # "... and will you be my girlfriend": an ask of its own, though it starts like a question about the first
        elif PRONOUN.match(rlow) or re.match(r"^(?:what|how|when|where|who|is|are|do|does|did|can|could|will)\b", rlow) and not re.match(QUICK_Q, rlow):
            continue
        left = piece[pos:m.start()].strip()
        if not left:
            continue
        if GO_TO.match(_bare(left)):
            continue   # where to do it, then what to do: one ask
        if re.match(r"^(?:add|put)\b", _bare(left), re.I) and "list" not in left.lower() and ONTO_LIST.search(right):
            continue   # "add stretch and call the dentist to my to-do list": two items, one list
        if " and" in m.group(0).lower() and "," not in m.group(0) and HOLDS_AND.match(_bare(piece[:m.start()]).lower() if not out else _bare(left).lower()):
            continue   # "remind me to call sam and feed the cat": one reminder
        out.append(left)
        pos = m.end()
    out.append(piece[pos:].strip())
    return [p for p in out if p]


# What starts a request of its own after "and then": another reminder, a timer, a list, music, the lights, a question.
OWN_HEAD = re.compile(r"^(?:remind me|set (?:a|an|the|another)\b|start (?:a|an|the)\b|add\b.*\blist\b|put\b.*\blist\b|play\b|turn\b|wake me\b|tell me\b|"
                      r"(?:what|how|when|where|who|why|is|are|do|does|can|could|will)\b)", re.I)


def _strong(sentence):
    """A sentence split at "and then", "also", "plus" and ";". Not inside a reminder or a message that goes on with
    "then": "remind me to pick up the kids and then go to the store at 3" is one reminder. (It used to be split, and
    only came out as one because the half-made reminder then swallowed the second half as its answer, without "and
    then" in it. Found Dec 8 when that swallowing was fixed.)"""
    out, pos = [], 0
    for m in STRONG.finditer(sentence):
        left, right = sentence[pos:m.start()].strip(), sentence[m.end():].strip()
        if "then" in m.group(0).lower() and HOLDS_AND.match(_bare(left).lower()) and not OWN_HEAD.match(right.lower()):
            continue
        if left:
            out.append(left)
        pos = m.end()
    out.append(sentence[pos:].strip())
    return [p for p in out if p]


def split(text):
    """The separate asks in a message, each as it would be said alone; None when there's one or none."""
    text = str(text or "").strip()
    if not text or len(text) > 4000 or QUOTED.search(text):   # a saying someone said is one thing ("... is what my mom always said")
        return None
    first = _bare(text)
    pieces = []
    for line in re.split(r"\s*\n+\s*", first):
        line = NUMBERED.sub("", line.strip())     # "2. add oat milk": the number isn't a sentence of its own
        for sentence in SENT.split(line):
            for strong in _strong(sentence):
                if strong and strong.strip():
                    pieces.extend(_soft(strong.strip()))
    parts = []
    for piece in pieces:
        bare = _bare(piece)
        if not bare:
            continue
        kind = _kind(bare)
        if kind or not parts:
            parts.append([bare, kind])
        else:   # a story or a feeling stays with the ask before it ("set a timer for 10 minutes. i'm making pasta")
            parts[-1][0] = parts[-1][0].rstrip(" .") + ". " + bare
    asks = [p for p in parts if p[1] == "ask"]
    if len(parts) < 2 or not asks or any(k is None for _, k in parts):
        return None
    return [p for p, _ in parts]
