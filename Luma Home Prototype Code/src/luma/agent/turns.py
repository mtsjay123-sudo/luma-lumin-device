"""Turning to Luma in the middle of saying something (the owner, Dec 4: "but anyway luma go to my email and send a
message", "but anyway luma can you draft me this"). People don't start a new message to ask for something: they're
mid-story and turn. "ugh today was so long but anyway luma, set a timer for ten minutes" is a story and then an ask,
and the ask is what Luma does, the way it would had they said it by itself.

Before this, the whole sentence was read as one thing: of twelve asks said this way one came out right, and two set a
reminder made of the story ("I'll remind you about your sister called again about the wedding anyway luma to ...").

Only when all of these are true, so talk stays talk:
- they turn to Luma by name after a turning word ("anyway luma", "oh and luma", "so luma", "but anyway, luma,");
- something was said before the turn;
- what follows is shaped like an ask of Luma (a command verb, "can you ...", or a plain look-up like "what's on my
  list"), not talk to Luma ("anyway luma, do you think i was too harsh", "oh and luma, i got the job").
Whoever calls this checks the safety readers first: someone who might not be safe, or who's hurting, is never cut."""
from __future__ import annotations

import re

TURN = re.compile(r"(?:^|[\s,.;!?—-])(?:(?:but|so|oh|and|also|ok(?:ay)?|hey|yo|right)[, ]+)*"
                  r"(?:(?:any(?:way|ways|how)|oh|so|and|hey|ok(?:ay)?|also)[, ]+)luma\b[,:.!]?\s+", re.I)
POLITE = re.compile(r"^(?:(?:can|could|would|will) (?:you|u) (?:please |just |go ahead and |quickly )?|please |i need you to |go ahead and |"
                    r"do me a favou?r and |(?:real )?quick(?:ly)?[, ]+)+", re.I)
LOOK_UP = re.compile(r"^(?:what(?:'s| is| are)? (?:on|in) my |what time (?:is it|is my|does)|what(?:'s| is) the (?:weather|time|date|temperature)|how many |"
                     r"how much (?:is|are|does|time)|how long (?:until|till|is left)|when(?:'s| is) my |where(?:'s| is) my |is there anything (?:on|in) my |"
                     r"what(?:'s| is) my (?:volume|next|first)|do i have (?:any|anything))", re.I)
# Command verbs Luma's own list of them doesn't have.
ALSO = re.compile(r"^(?:flip|roll|pause|resume|skip|snooze|cancel|dim|brighten|lower|raise|unmute|repeat|spell|define|convert|translate|schedule|"
                  r"book|pick|choose|log|lock)\b", re.I)
# Said to Luma, not asked of it: these go to the brain whole, with the story they came with.
TO_LUMA = re.compile(r"^(?:tell me (?:about (?:you|your)|something|a (?:story|secret)|how you|what you|honestly|the truth)|talk to me|be (?:honest|real|straight)|"
                     r"let'?s (?:talk|just)|keep me company|stay with me|give me a (?:hug|minute|second|sec)|take a guess|guess |look[, ]|"
                     r"(?:tell|let) me know (?:what you think|if i)|get this|check this out|make it make sense)", re.I)


def asked_midway(said):
    """(what they said first, what they then asked of Luma), or None when it's one thing."""
    from luma.agent.scenarios import IMPERATIVE
    said = " ".join(str(said or "").split())
    if len(said) > 600:
        return None
    for found in TURN.finditer(said):
        before, after = said[:found.start()].strip(" ,.;!?—-"), said[found.end():].strip()
        if len(before.split()) < 2 or len(after.split()) < 2:
            continue
        core = POLITE.sub("", after).strip()
        if not core or TO_LUMA.match(core):
            continue
        if IMPERATIVE.match(core.lower()) or ALSO.match(core) or LOOK_UP.match(core) or (core != after and len(core.split()) >= 2):
            return before, after
    return None
