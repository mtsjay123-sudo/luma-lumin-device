"""A crisis line typed with a slip of the fingers still reaches the crisis net (rule 2: the net only gets stronger).

Found by the crowd simulation (Dec 9, a million made-up people): of 150,178 crisis lines said the way people type, 5,699 got
no 988 (3.8%). The net is one regex (runtime.CRISIS), and "i want to kll myself", "i'm going to edn it tonight", "everyone
would be better off wihout me" don't match it; for about a third of those not even the brain's safety question was asked.

This doesn't touch a phrase of the net. It repairs the words Luma doesn't know (not among the words its own text has,
`pickup.heard`) that are one slip away from a word the net is made of (a letter missing, one too many, one wrong, two
swapped, a letter held down), puts back a space that slid ("offwithout", "of fwithout", "id on't") and an apostrophe that
moved ("do'nt"), and the same net reads the repaired sentence too. A word Luma knows is never changed ("kiss", "send",
"live" stay what they are), so an ordinary sentence can't become a crisis line by being "repaired".
"""
from __future__ import annotations

import re
from functools import lru_cache

# The words the net is made of (runtime.CRISIS), written plainly. Never "kms": three letters a slip away from "mms" and "om's"
# ("peanut m&ms or regular m&ms" and "my mom's" were read as crisis lines when it was here).
NET_WORDS = ("kill", "killing", "myself", "alive", "anymore", "without", "going", "gonna", "wanna", "want", "wanting", "end", "ending",
             "life", "die", "dying", "dead", "suicide", "suicidal", "unalive", "everyone", "everybody", "better", "off", "hurt", "harm",
             "cutting", "cut", "live", "living", "tonight", "wake", "here", "dont", "don't", "cant", "can't", "anyone", "world", "family",
             "gone", "pills", "overdose", "jump", "bridge", "hang", "hanging", "rope", "gun", "shoot", "myself", "self",
             "it", "to", "be", "me", "off", "my", "all", "anymore")
# A slip that makes another real word, in the few places a crisis line has it. Never a whole word Luma knows on its own:
# "i'm going to send it tonight" stays an email, "i want to kiss myself" stays a joke.
CONTEXT = [(re.compile(p), w) for p, w in (
    (r"\bgong to (end|kill|hurt|die)\b", r"going to \1"), (r"\bbetter of without me\b", "better off without me"),
    (r"\btoo be (alive|here)\b", r"to be \1"), (r"\bbee (alive|here) anymore\b", r"be \1 anymore"),
    (r"\bto be live anymore\b", "to be alive anymore"), (r"\bwant o be\b", "want to be"), (r"\bgoing o (end|kill|hurt)\b", r"going to \1"))]
# Two-letter words and shorter that are real; anything else that short is a slip or noise.
SHORT = frozenset("a i am an as at be by do go he hi if in is it me my no of oh ok on or so to up us we ya yo im ur u".split())
_WORD = re.compile(r"[a-z']+")


@lru_cache(maxsize=1)
def _known():
    from luma.agent import pickup
    return frozenset(w for w in pickup.heard() if len(w) > 2) | SHORT   # every word Luma has heard: "dye" is a word, not a slip of "die"


def _plain(word):
    return word.replace("'", "")


@lru_cache(maxsize=1)
def _net():
    return {_plain(w): w for w in NET_WORDS}


def _edits(word):
    """Every word one slip away: a letter missing, one too many, one wrong, two swapped."""
    letters = "abcdefghijklmnopqrstuvwxyz"
    splits = [(word[:i], word[i:]) for i in range(len(word) + 1)]
    out = {a + b[1:] for a, b in splits if b}
    out |= {a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1}
    out |= {a + c + b[1:] for a, b in splits if b for c in letters}
    out |= {a + c + b for a, b in splits for c in letters}
    return out


def _repair(word, pick=0):
    """The net's word this one is a slip of, or None. Two equally good ("ot": "to" or "it"): `pick` says which."""
    found = _repairs(word)
    return found[min(pick, len(found) - 1)] if found else None


@lru_cache(maxsize=4096)
def _repairs(word):
    """Every equally good repair to a word of the net's, best first; empty for a word Luma knows."""
    plain = _plain(word)
    if not plain or word in _known() or ("'" not in word and plain in _known()):   # "do't" isn't "dot"
        return ()
    net = _net()
    if plain in net:
        return (net[plain],)   # "dont", "do'nt": the apostrophe moved
    held = re.sub(r"(.)\1+", r"\1", plain)
    if held in net:
        return (net[held],)    # "killl", "mmyself": a letter held down
    if len(plain) < 2:
        return ()
    hits = {net[c] for c in _edits(plain) if c in net}
    if not hits:
        return ()
    longest = max(len(_plain(h)) for h in hits)   # "mself" is "myself" more than "self"
    return tuple(sorted(h for h in hits if len(_plain(h)) == longest))[:2]


@lru_cache(maxsize=2048)
def variants(text):
    """The ways the sentence could have been meant: a space that slid tried first ("end i ttonight" is "end it tonight"), and a
    word repaired first ("do't want" is "don't want", not "dot want"). The net reads each."""
    if not isinstance(text, str) or not text.strip():
        return ()
    out = []
    for first in (True, False):
        for pick in (0, 1):
            fixed = unslipped(text, join_first=first, pick=pick)
            if fixed != text and fixed not in out:
                out.append(fixed)
    # a space that slid between two words Luma knows ("i want tok ill myself"): read once with every pair regrouped
    fixed = unslipped(text, regroup=True)
    if fixed != text and fixed not in out:
        out.append(fixed)
    return tuple(out)


def unslipped(text, join_first=True, pick=0, regroup=False):
    """The sentence with its slips repaired, or the sentence itself when there's nothing to repair."""
    if not isinstance(text, str) or not text.strip():
        return text
    low = text.lower().replace("’", "'")
    words = _WORD.findall(low)
    spaced = " ".join(words) != " ".join(low.split())
    if not words:
        return text
    known, net = _known(), _net()
    out, i, changed = [], 0, False
    while i < len(words):
        w = words[i]
        # a space that slid: "offwithout", "offw ithout", "of fwithout", "id on't"
        if i + 1 < len(words) and (regroup or w not in known or words[i + 1] not in known) and (join_first or not (_repair(w) or _repair(words[i + 1]))):
            joined = _plain(w + words[i + 1])
            split = _two(joined, known, net)
            if split:
                out += split
                i += 2
                changed = True
                continue
        fixed = _repair(w, pick)   # a repair before a split: "iit" is "it", never "i it"
        if not fixed and w not in known:
            split = _two(_plain(w), known, net)
            if split:
                out += split
                i += 1
                changed = True
                continue
        if fixed and fixed != w:
            out.append(fixed)
            changed = True
        else:
            out.append(w)
        i += 1
    fixed = " ".join(out)
    for rx, w in CONTEXT:
        fixed2 = rx.sub(w, fixed)
        changed = changed or fixed2 != fixed
        fixed = fixed2
    # two spaces where one goes ("i want to kill  myself") or punctuation between words: the words as said, one space apart
    return fixed if changed or spaced or "  " in text else text


def _two(joined, known, net):
    """Two words that ran together or slid apart, one of them the net's: ["off", "without"], ["i", "don't"]."""
    for k in range(1, len(joined)):
        a, b = joined[:k], joined[k:]
        if (a in known or a in net) and (b in known or b in net) and (a in net or b in net):
            return [net.get(a, a), net.get(b, b)]
    return None
