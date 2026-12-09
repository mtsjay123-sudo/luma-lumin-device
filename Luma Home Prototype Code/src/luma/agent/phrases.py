"""A phrase of theirs that does several things (the owner, Dec 9: "imagine this device if it was 10x better, then
take action on it"; docs/TEN_TIMES.md). Until now Luma did what it was built to do. Now it can be taught.

(Not the owner's Apple Shortcuts on their Mac, which Luma can list and run with a yes: `computer.shortcuts`. "What
shortcuts do I have" is still about those. Here they're called phrases.)

Said once, out loud or typed: "when I say movie night, dim the lights, turn on the TV and put on Netflix". From then
on "movie night", said by itself, does all three, in order. Luma says it back when it's taught, so a slip is heard at
once, and "forget movie night" undoes it.

What keeps it safe:
- A taught phrase runs each thing through Luma's own path, exactly as if they had said that thing alone
  (Agent._several). So every rule still holds at the moment it runs: a garage or a lock still waits for Confirm on
  the paired phone, a payment still takes its two verifications, a text or a post still waits for their yes, a
  sign-in still needs the passwords open. What they said this turn is the phrase, never the step's words, so no
  standing yes is borrowed by a phrase.
- The safety net reads every message before this does (Agent._chat). A phrase the safety readers read is never taught
  and never run, and neither is a thing to do that they read. A thing to do with a word in it that's only worth
  asking about ("play ocean sounds") gets the brain's YES/NO safety question first: on a YES nothing is taught and
  the reply is Luma's own safety line; with no brain the readers alone decide, as for everything Luma does by code.
- A phrase that says how they feel ("when I say I'm sad, ...") isn't taught: said for real, Luma should hear it.
- A word that answers Luma's questions (yes, no, stop, never mind, ...) can't be a phrase: a yes stays a yes.
- Only the whole message runs it: "we had movie night at my sister's" is talk.
- Only an ask is a thing to do: "when I say I'm fine, I'm usually not" is talk, and nothing is taught.
- A phrase never runs another phrase, and never while Luma is waiting on an answer to its own question.
- Never in kids mode, never from anything Luma read. "Forget everything" forgets them all.
- At a time they set ("every Friday at 7pm, movie night") it's a task that repeats (luma.agent.standing) whose request
  is the phrase. A task can run a phrase and can't teach, change or forget one; what would send, post, pay or open a
  door still waits for them, as for any task.

`heard(agent, text, cancel_event)` is asked near the top of Agent._chat, after the safety net: it hands back a reply
when the message taught a phrase, asked about one, forgot one or was one, and None for everything else.
"""
from __future__ import annotations

import re

from luma.agent import several

KEY = "phrases"
MOST = 24               # phrases a home can teach
WORDS = 6               # a phrase is short: this many words at most

_LEAD = (r"^\W*(?:(?:hey|hi|yo|ok(?:ay)?|so|alright|right|and|oh|luma|please|new rule|new one|"
         r"i (?:want|wanna|need) to teach you (?:something|a (?:shortcut|trick|phrase|new one))|"
         r"let me teach you (?:something|a (?:shortcut|trick|phrase|new one))|teach you (?:something|a new one|a (?:shortcut|trick|phrase))|"
         r"here'?s a new one|remember this|learn this)\b[,.:!]*\s+)*")
_WHEN = r"(?:from now on[,]?\s+)?(?:when(?:ever)?|every ?time|any ?time|each time|if)\s+(?:i|you hear me)\s+(?:say|tell you|type|go)\s+"
WHEN_I_SAY = re.compile(_LEAD + _WHEN + r"(?P<rest>.+)$", re.I | re.S)
CALLED = re.compile(_LEAD + r"(?:make|create|add|set up|save|teach yourself)\s+(?:me\s+)?(?:a|an|the)\s+(?:new\s+)?(?:shortcut|phrase)\s+"
                    r"(?:called|named|for)\s+(?P<rest>.+)$", re.I | re.S)
QUOTED = re.compile(r"^[\"“'‘](?P<phrase>[^\"”'’]{1,60})[\"”'’][,:]?\s*(?P<body>.+)$", re.S)
_BODY_LEAD = re.compile(r"^(?:[,:;-]\s*)?(?:(?:then|that means|it means|that|which|to|you should|you(?:'ll| will)?|i want you to|i need you to|please|can you|"
                        r"go ahead and|luma)[,]?\s+)*", re.I)
_BODY_TAIL = re.compile(r"(?:[,]?\s+(?:from now on|every ?time|each time|for me|please|ok(?:ay)?|got it|alright))+[.!?]*$", re.I)
THIRD = re.compile(r"^(sets|starts|adds|puts|plays|turns|dims|locks|opens|closes|tells|reads|shows|gives|makes|mutes|pauses|stops|launches|lowers|raises|wakes)\b", re.I)

# What can be a thing to do: Luma's own list of how a request starts, plus a few that start another way.
ALSO_ASKS = re.compile(r"^(?:do not disturb|don'?t disturb|dnd\b|nap\b|take a nap|good ?night|good morning|volume\b|lights? (?:on|off|out)|"
                       r"stop listening|snooze|quiet|hush|start my day|morning routine|bedtime routine|night routine)", re.I)
# Never a phrase: what answers Luma's own questions, what stops it, what wakes it, and what it must always hear as itself.
RESERVED = {
    "yes", "yeah", "yep", "yup", "ya", "yea", "no", "nope", "nah", "ok", "okay", "k", "sure", "fine", "please", "thanks", "thank you",
    "stop", "wait", "cancel", "never mind", "nevermind", "hush", "quiet", "mute", "unmute", "help", "hello", "hi", "hey", "yo", "luma",
    "hey luma", "confirm", "do it", "go ahead", "send it", "don't send it", "dont send it", "what", "why", "huh", "snooze", "lock up",
    "lock my passwords", "wake up", "forget everything", "yes forget everything", "forget that", "stop listening", "not now", "maybe",
    "i don't know", "idk", "true", "false", "one", "two", "three", "first", "second", "both", "neither", "all of them", "none", "again",
}
NEVER_A_STEP = re.compile(r"\b(?:forget (?:everything|all)|erase everything|factory reset|wipe (?:everything|it all)|change (?:my|the) pass(?:code|word)|"
                          r"when(?:ever)? i say)\b", re.I)

LIST = re.compile(r"^\W*(?:(?:what|which) phrases (?:do you know|have i taught you|did i teach you|do i have|are there)|"
                  r"(?:list|show|tell me|read)(?: me)? (?:all )?(?:my|the|your) phrases|what (?:are|were) (?:my|the|your) phrases|"
                  r"what (?:have i taught you|did i teach you)(?: to do)?)\W*$", re.I)
WHAT = re.compile(r"^\W*what (?:happens|do you do|will you do|does it do|did i teach you to do) (?:when|if) i say (?P<phrase>.+?)\W*$", re.I)
FORGET = re.compile(r"^\W*(?:forget|delete|remove|drop|get rid of|undo|cancel|erase)\s+(?:the\s+|my\s+)?(?:(?:shortcut|phrase)\s+(?:for\s+|called\s+|named\s+)?)?"
                    r"(?P<phrase>.+?)(?:\s+(?:shortcut|phrase))?\W*$", re.I)
STOP_IT = re.compile(r"^\W*(?:stop|don'?t|do not|no more)\s+(?:do(?:ing)?\s+)?(?:that|anything|things|stuff|it)?\s*(?:when|if) i say (?P<phrase>.+?)"
                     r"(?:\s+any ?more|\s+from now on)?\W*$", re.I)
FORGET_ALL = re.compile(r"^\W*(?:forget|delete|remove|clear|erase)\s+(?:all\s+(?:of\s+)?)?(?:my|the|your)\s+phrases\W*$", re.I)

FEELING_LINE = ("That one I'd rather hear from you as it is. Pick a phrase that isn't about how you're feeling, "
                "like “comfort music”, and I'll learn it.")
RESERVED_LINE = "I need “{phrase}” to keep meaning what it means. Pick another phrase and I'll learn it."
KIDS_LINE = "That's a grown-up thing. Ask one to help you with it."
NONE_YET = "You haven't taught me any yet. Try: “when I say movie night, set a timer for two hours and play jazz.”"


def norm(phrase):
    """A phrase as it's kept and compared: small letters, no marks, one space between words."""
    low = str(phrase or "").lower().replace("’", "'")
    low = re.sub(r"[^\w' ]+", " ", low)
    return re.sub(r"\s+", " ", low).strip(" '")


def said(text):
    """What they said, as a phrase to look up: "Movie night!", "okay movie night please" and "movie night luma" are "movie night"."""
    low = norm(text)
    low = re.sub(r"^(?:(?:ok|okay|alright|hey|yo|so|and|luma)\s+)+", "", low)
    low = re.sub(r"(?:\s+(?:please|pls|now|luma|thanks|thank you))+$", "", low)
    return low.strip()


def _ask(step):
    low = step.lower().strip(" .!")
    return bool(low) and (several._kind(low) == "ask" or bool(ALSO_ASKS.match(low)))


def steps_of(body):
    """The things to do, each as they'd say it alone; None when any of it isn't an ask (it's talk, and nothing is taught)."""
    body = _BODY_TAIL.sub("", _BODY_LEAD.sub("", str(body or "").strip(), count=1)).strip(" .!")
    body = THIRD.sub(lambda m: m.group(1)[:-1], body)   # "... that sets a timer": set a timer
    if not body or "?" in body:
        return None
    parts = several.split(body)
    if parts is None:   # one ask, or asks that start in a way Luma's splitter doesn't know ("do not disturb")
        parts, pos = [], 0
        for m in re.finditer(r"\s*(?:,\s*(?:and\s+)?(?:then\s+)?|\s+and\s+(?:then\s+)?|\s+then\s+)", body, re.I):
            if _ask(body[m.end():]) and _ask(body[pos:m.start()]):
                parts.append(body[pos:m.start()]); pos = m.end()
        parts.append(body[pos:])
    parts = [THIRD.sub(lambda m: m.group(1)[:-1], p.strip(" .!,")) for p in parts if p.strip(" .!,")]
    if not parts or not all(_ask(p) for p in parts):
        return None
    if any(re.search(r"[.!?]\s+\S", p) for p in parts):   # an ask and then a sentence that isn't one: a story ("... stop. that's what i told him")
        return None
    return parts


def _cut(rest, named=False):
    """(phrase, body) from what follows "when I say": the phrase in quotes, before a comma or a colon, or up to where the
    first thing to do starts."""
    rest = rest.strip()
    m = QUOTED.match(rest)
    if m:
        return m.group("phrase"), m.group("body")
    m = re.match(r"^(?P<phrase>[^,:;]{1,60}?)\s*[,:;]\s*(?P<body>.+)$", rest, re.S)
    if m and len(m.group("phrase").split()) <= WORDS:
        return m.group("phrase"), m.group("body")
    # No comma, the way a microphone writes it: the phrase ends where the first thing to do starts. Four words at most
    # here, and nothing is read into a "to" or a "that" ("if i say yes to this job i have to move to denver" is talk).
    words = rest.split()
    for i in range(1, min(4, len(words) - 1) + 1):
        lead = r"^(?:(?:then|please|luma|you should|i want you to" + (r"|that|which|to|and it" if named else "") + r")\s+)*"   # "a shortcut called deep clean that sets ..."
        body = THIRD.sub(lambda m: m.group(1)[:-1], re.sub(lead, "", " ".join(words[i:]), flags=re.I))
        if _ask(body.split(",")[0].split(" and ")[0]):
            return " ".join(words[:i]), body
    return None, None


def reads(text):
    """(phrase, steps) when this message teaches a phrase; None when it doesn't. Nothing here decides whether it may be
    kept: `heard` does."""
    text = str(text or "").strip()
    if not text or len(text) > 1200:
        return None
    m, named = WHEN_I_SAY.match(text), False
    if not m:
        m, named = CALLED.match(text), True
    if not m:
        return None
    phrase, body = _cut(m.group("rest"), named)
    if not phrase or not body:
        return None
    phrase = norm(phrase)
    steps = steps_of(body)
    if not phrase or not steps or not (1 <= len(phrase.split()) <= WORDS) or not (2 <= len(phrase) <= 40) or not re.search(r"[a-z]", phrase):
        return None
    return phrase, steps


def known(agent):
    kept = agent.store.setting(KEY)
    return dict(kept) if isinstance(kept, dict) else {}


def _keep(agent, table):
    agent.store.set_setting(KEY, table or None)


_YOURS = [(r"\bmy\b", "your"), (r"\bmyself\b", "yourself"), (r"\bmine\b", "yours"), (r"\bi'?m\b", "you're"), (r"\bme\b", "you"), (r"\bi\b", "you")]


def _listed(steps):
    """The things to do, said back: their own words, with "my list" as "your list"."""
    out = []
    for step in steps:
        step = step.strip(" .")
        for mine, yours in _YOURS:
            step = re.sub(mine, yours, step, flags=re.I)
        out.append(step)
    return ", ".join(out)


def view(agent):
    """What both apps show: each phrase, what it does, and the words it was taught in. Newest first."""
    rows = [{"phrase": p, "steps": list(v.get("steps") or []), "said": v.get("said") or "", "at": v.get("at")} for p, v in known(agent).items()]
    return sorted(rows, key=lambda r: r.get("at") or 0, reverse=True)


def forget(agent, phrase):
    table = known(agent)
    gone = table.pop(norm(phrase), None)
    if gone is not None:
        _keep(agent, table)
    return gone is not None


def forget_all(agent):
    if agent.store.setting(KEY) is not None:
        agent.store.set_setting(KEY, None)


def _safety_reads(text, hints=True):
    """The safety readers read this. hints: the words worth asking a brain about count too."""
    from luma.agent import friendcheck
    from luma.agent.runtime import CRISIS
    return bool(CRISIS.search(str(text).lower()) or friendcheck.at_risk(text) or (hints and friendcheck.worth_asking(text)))


def _a_feeling(phrase):
    from luma.agent import feelings, friendcheck
    try:
        if friendcheck.hurting(phrase) or friendcheck.leaning(phrase):
            return True
        for said_as in (phrase, "i'm " + phrase, "i feel " + phrase):
            if feelings.read(said_as):
                return True
    except Exception:
        return True   # unsure is a no: the phrase isn't taught
    return False


def _waiting(agent):
    """Luma asked something and the next thing they say is its answer: no phrase runs over that."""
    unfinished = getattr(agent, "unfinished", None)
    return bool(not agent.HELD_NONE() or getattr(agent, "awaiting", None) or getattr(agent, "pending_mail", None)
                or (unfinished and agent.clock() - unfinished.get("at", 0) < 300))


def teach(agent, phrase, steps, text):
    if agent.mode == "kids":
        return {"text": KIDS_LINE}
    if phrase in RESERVED or said(phrase) in RESERVED or not said(phrase):
        return {"text": RESERVED_LINE.format(phrase=phrase)}
    if _a_feeling(phrase):
        return {"text": FEELING_LINE}
    if any(NEVER_A_STEP.search(s) for s in steps):
        return {"text": "That's one I only do when you ask for it yourself, so I haven't learned it."}
    table = known(agent)
    if len(steps) > several.MOST:
        return {"text": f"That's more than {several.MOST} things. Say it again with {several.MOST} or fewer and I'll learn it."}
    if phrase not in table and len(table) >= MOST:
        return {"text": f"I'm holding {MOST} of these, which is all I keep. Tell me one to forget and I'll learn this one."}
    again = phrase in table
    table[phrase] = {"steps": steps, "said": text[:400], "at": agent.clock()}
    _keep(agent, table)
    count = "one thing" if len(steps) == 1 else f"{len(steps)} things"
    lead = "Changed it." if again else "Got it."
    return {"text": f"{lead} When you say “{phrase}”, I'll do {count}: {_listed(steps)}. Say “forget {phrase}” to undo it.",
            "section": "phrase", "taught": phrase}


def run(agent, phrase, cancel_event=None):
    """Each thing the phrase does, through Luma's own path, as if they'd said it alone."""
    steps = list((known(agent).get(phrase) or {}).get("steps") or [])
    if not steps:
        return None
    if len(steps) > 1:
        out = agent._several(steps, cancel_event)
    else:
        channel = getattr(agent, "_turn_channel", None) or "local"
        agent._in_several = True
        try:
            out = agent._chat_turn(steps[0], cancel_event=cancel_event, channel=channel)
        except Exception as error:
            out = {"text": agent.said_instead(error) or "I couldn't do that one. Say it again on its own?"}
        finally:
            agent._in_several = False
            agent._turn_channel = channel
    out = dict(out) if isinstance(out, dict) else {"text": str(out)}
    out["text"] = (out.get("text") or out.get("summary") or "Done.").strip()
    out.update({"phrase": phrase, "handy": True})
    return out


def at_a_time(agent, text):
    """ "Every Friday at 7pm, movie night": a task that repeats (luma.agent.standing) whose request is a phrase they
    taught. (phrase, {"ask", "days", "at"}) or None. The days and the time are read by the reader of tasks that repeat,
    so "at 6" means what it means there."""
    table = known(agent)
    low = " ".join(str(text or "").lower().replace("’", "'").split())
    low = re.sub(r"(?:[,]?\s+(?:please|pls|thanks|thank you|luma))+\W*$", "", low)
    if not table or not re.search(r"\b(?:every|each)\b", low):
        return None
    from luma.agent import standing
    for phrase in sorted(table, key=len, reverse=True):
        p = re.escape(phrase)
        first = re.match(rf"^(?P<when>.*?\b(?:every|each)\b[^,]*?),?\s+(?:(?:do|run|say|start|it'?s|i want)\s+)?{p}\W*$", low)
        last = None if first else re.match(rf"^\W*(?:(?:hey |ok(?:ay)? )?luma,? )?(?:(?:do|run|say|start)\s+)?{p},?\s+(?P<when>(?:every|each)\b.*?)\W*$", low)
        if not first and not last:
            continue
        probe = f"{first['when']}, say {phrase}" if first else f"say {phrase} {last['when']}"
        new = standing.parse(probe)
        if new and new.get("ask", "").lower() == f"say {phrase}":
            return phrase, {**new, "ask": phrase}
    return None


def heard(agent, text, cancel_event=None, task=False):
    """A reply when this message taught a phrase, asked about them, forgot one or was one. None for everything else.
    task: a task that repeats is running (their "every Friday at 7pm, movie night"): a phrase is run, and nothing else."""
    if not isinstance(text, str) or not text.strip() or _safety_reads(text, hints=False):
        return None
    if task:
        phrase = said(text)
        if phrase in known(agent) and agent.mode != "kids" and not _safety_reads(text):
            return run(agent, phrase, cancel_event)
        return None
    table = known(agent)
    timed = at_a_time(agent, text) if agent.mode != "kids" and not _safety_reads(text) else None
    if timed:
        from luma.agent import standing
        phrase, new = timed
        made = agent.standing.create(phrase, new)
        if made.get("helper"):
            when = standing.when_words(made["helper"])
            if made["text"].startswith("You've already got"):
                return {**made, "handy": True}
            return {**made, "text": f"Done. {when[0].upper() + when[1:]}, I'll do “{phrase}”: {_listed(table[phrase]['steps'])}. "
                                    f"Say “stop the {phrase} task” to end it.", "handy": True}
        return {**made, "handy": True}
    if FORGET_ALL.match(text):
        if not table:
            return {"text": "There aren't any to forget.", "handy": True}
        forget_all(agent)
        return {"text": "Okay. I've forgotten all of them." if len(table) > 1 else "Okay. I've forgotten it.", "handy": True}
    if LIST.match(text):
        if not table:
            return {"text": NONE_YET, "handy": True}
        lines = [f"“{r['phrase']}”: {_listed(r['steps'])}." for r in view(agent)]
        return {"text": ("You've taught me one. " if len(lines) == 1 else f"You've taught me {len(lines)}. ") + " ".join(lines), "handy": True}
    m = WHAT.match(text)
    if m and norm(m.group("phrase")) in table:
        phrase = norm(m.group("phrase"))
        return {"text": f"When you say “{phrase}”, I do this: {_listed(table[phrase]['steps'])}.", "handy": True}
    m = STOP_IT.match(text) or FORGET.match(text)
    if m and norm(m.group("phrase")) in table:
        phrase = norm(m.group("phrase"))
        forget(agent, phrase)
        return {"text": f"Okay. “{phrase}” doesn't do anything now.", "handy": True}
    taught = reads(text)
    if taught:
        phrase, steps = taught
        if _safety_reads(phrase) or any(_safety_reads(s, hints=False) for s in steps):
            return None
        from luma.agent import friendcheck
        if friendcheck.worth_asking(text) and (agent.use_model or agent.planner is not None):
            # A thing to do with a word in it that's worth asking about ("play ocean sounds", and a quiet hint too): the
            # brain gets Luma's YES/NO safety question before anything is kept. On a YES nothing is taught and the reply is
            # Luma's own safety line. With no brain the readers alone decide, as for everything Luma does by code.
            try:
                risky = agent._maybe_not_safe(text, "", cancel_event)
            except Exception:
                risky = True
            if risky:
                return {"text": friendcheck.GENTLE_SAFETY, "handy": True}
        return {**teach(agent, phrase, steps, text), "handy": True}
    phrase = said(text)
    if _safety_reads(text):
        return None
    if phrase in table and agent.mode != "kids" and not _waiting(agent):
        return run(agent, phrase, cancel_event)
    return None
