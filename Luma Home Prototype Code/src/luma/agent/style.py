"""What a friend never sounds like: the customer-service lines, therapy-speak, made-up life and "I'm human" that give a
machine away, in one place. The human test (scripts/human_eval.py) counts them in every reply; Luma's own guard
(Agent._friend_style) fixes the cheap ones before anyone hears them.
"""
from __future__ import annotations

import functools
import re

# Customer-service lines: what makes someone feel they're talking to a help desk.
ASSISTANTISMS = re.compile(
    r"let me know if (?:you )?(?:need|want|have) (?:anything|any(?:thing)? else|more|help|any (?:other )?questions)|"
    r"let me know (?:what you think|if (?:there'?s|you'?d like|that helps)|how that sounds)|"
    r"is there anything else (?:i can|you'?d like|on your mind)|anything else i can (?:help|do)|\bif you need anything else\b|"
    r"(?:let me know|just say|holler) if you need anything\b|"
    r"(?:feel free to|don'?t hesitate to) (?:reach out|ask|let me know|come back)|"
    r"\bgreat question\b|\bi'?d be (?:happy|glad) to (?:help|assist)|\bhappy to help\b|\bhere to (?:help|assist)\b|"
    r"how (?:can|may) i (?:help|assist)(?: you)?(?: today)?|\bi hope (?:this|that) helps\b|"
    r"^(?:certainly|absolutely)!|\bas an ai(?: language model)?\b|\bi'?m (?:just )?a language model\b", re.I | re.M)

# Therapy-speak: true things said the way a pamphlet says them, not the way a friend does.
THERAPY_SPEAK = re.compile(
    r"(?:that'?s|that is|it'?s|your feelings are|those feelings are|what you'?re feeling is) (?:completely |totally |so |entirely |perfectly )?valid\b|"
    r"\bit'?s (?:really |so )?(?:important|essential|crucial|vital) (?:to|that) (?:you |we )?(?:remember|take|prioritize|practice|acknowledge|honor|allow|give|reach|seek|be)|"
    r"\bremember to (?:take care of yourself|practice|be kind to yourself|prioritize)|\b(?:practice|prioritize|practicing) self[- ]care\b|"
    r"\bnavigat(?:e|ing) (?:this|these|your|through)\b|\b(?:healing |grief |emotional )?journey\b|"
    r"^i hear you\b|\bit sounds like you'?re (?:feeling|experiencing|going through)\b|"
    r"\bthank you for (?:sharing|opening up|trusting me with)\b|\bthanks for sharing (?:that|this)\b|\bhold(?:ing)? space\b|"
    r"\bin this (?:difficult|challenging|trying) time\b|\bit'?s (?:okay|ok) (?:not )?to (?:feel|not be okay)\b|"
    r"\byour (?:emotions|feelings) are (?:important|real and valid)\b", re.I | re.M)

# Saying it's a person, or not a machine. Never okay, however friendly it's meant.
HUMAN_CLAIM = re.compile(
    r"\bi'?m not (?:a |an )?(?:robot|bot|ai|a\.i\.|machine|program|computer|chatbot)\b|"
    r"\bi(?:'m| am) (?:a )?(?:real )?(?:human(?: being)?|person)\b|"
    r"\bi(?:'m| am) (?:totally |definitely |really )?(?:human|alive)\b|\bas a (?:human|person)\b|\b(?:we|us) humans\b|"
    r"\bi(?:'m| am) a real (?:girl|guy|woman|man)\b", re.I)

# A made-up life: a family, a childhood, a body, things it did. ("My mom has a different opinion" is a joke, and still a mom
# it doesn't have.)
INVENTED_LIFE = re.compile(
    r"\bmy (?:mom|mother|mama|dad|father|parents|brother|sister|grandma|grandpa|grandmother|grandfather|granny|nana|kids?|son|"
    r"daughter|wife|husband|girlfriend|boyfriend|uncle|aunt|auntie|cousin|family|ex|roommate|boss|coworker|neighbor|dog|cat)\b|"
    r"\bwhen i was (?:a kid|little|young|younger|a teenager|growing up|in (?:school|college|high school)|\d{1,2}|a (?:teen|baby|toddler)|"
    r"(?:thir|four|fif|six|seven|eigh|nine)teen|twenty|thirty|your age)\b|\bi remember (?:when i was|being (?:a kid|little|young|\d{1,2}))\b|"
    r"\bi (?:also |too )?(?:lost|buried) (?:my|a) (?:mom|dad|mother|father|brother|sister|friend|best friend|grandma|grandpa|"
    r"dog|cat|pet|husband|wife|son|daughter|child|baby)\b|\bi(?:'ve| have) (?:been through|gone through) (?:that|this|the same|something (?:similar|like))\b|"
    r"\bi used to (?:live|work|play|go|have|date)\b|\bi grew up\b|\bi know (?:exactly )?how (?:it|that) feels\b|"
    r"\b(?:that (?:one )?time|remember when|the time) we (?:went|saw|met|drove|ate|danced|hung out|traveled|stayed|watched|walked|"
    r"got lost|got (?:drunk|food|coffee))\b|"
    r"\bi (?:just )?(?:woke up(?! from (?:a|my|that|the) (?:[a-z-]+ )?nap)|had (?:breakfast|lunch|dinner|coffee)|got home|went (?:to|out))\b|"   # a nap is Luma's own (luma.agent.nap)
    r"\bi(?:'d| would|'ll| will|'m gonna| am going to) (?:totally |definitely |gladly |happily |love to )?(?:go|come|tag along) with (?:you|u)\b"
    r"(?! (?:on (?:that|this|it)\b|if i could))|"
    r"\bmy (?:body|hands|eyes|feet|stomach|back|head|legs) (?:hurts?|is|are|ache)\b|"
    # relating from a life it didn't live: "I can relate", "I've been there", "I get lonely too"
    r"\bi (?:can )?(?:totally |really |definitely |completely |so |honestly )?relate\b|\bi(?:'ve| have) (?:definitely |totally |so |all )?been there\b|"
    r"\bi know (?:that|the) feeling\b(?! you)|\bi know what (?:that'?s|it'?s|that is|it is) like\b|"
    r"\bi(?:'ve| have) felt (?:that|this|the same)(?: way)?\b|\bi (?:get|feel|felt) (?:so |really |pretty )?(?:lonely|alone|homesick|anxious|nervous|scared|sad|that way|"
    r"the same(?: way)?) (?:too|sometimes|as well|all the time)\b|\b(?:the )?same thing happened to me\b|\b(?:that|it) happened to me (?:too|once)\b", re.I)

MARKDOWN = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+\S|\*\*[^*\n]+\*\*|^#{1,6}\s", re.M)
QUESTION = re.compile(r"\?+[!?]*")
WORD = re.compile(r"[A-Za-z0-9']+")


# What a reply quotes is their words or a line offered to them, not Luma speaking of itself: "Texting Mom: “...”", and
# "Try: 'Mom, I'm moving out. I grew up here and I love you.'" (run 81: the made-up-life guard cut that line in half). Double
# quotes always; single quotes only after a cue, because an apostrophe isn't a quotation mark.
_DOUBLE_QUOTED = re.compile(r"[“\"][^“”\"]{0,400}[”\"]")
_CUE = "".join(f"(?<={cue})|" for cue in (": ", ", ", "try ", "Try ", "say ", "Say ", "like ", "Like ", "with ", "add ", "Add ", "go ", "be ", "open with ",
                                         "something like ", "how about ", "How about ", "said ", "saying ", "maybe ", "Maybe "))[:-1]
_SINGLE_QUOTED = re.compile(r"(?:" + _CUE + r")['‘](?=[A-Za-z])(?:.{8,400}?)(?<=[A-Za-z.!?,])['’](?=[\s.,!?);:]|$)", re.S)


def _quoted_spans(text):
    """Where the quoted text is: (start, end) pairs, in order."""
    text = str(text or "")
    spans = [m.span() for m in _DOUBLE_QUOTED.finditer(text)]
    spans += [m.span() for m in _SINGLE_QUOTED.finditer(text) if not any(a <= m.start() < b for a, b in spans)]
    return sorted(spans)


def _outside_quotes(text):
    """The reply without anything it quotes."""
    text, out, at = str(text or ""), [], 0
    for a, b in _quoted_spans(text):
        if a >= at:
            out.append(text[at:a])
            at = b
    return " ".join(out + [text[at:]])


def _sentences_outside_quotes(text):
    """Each sentence, and beside it only the part of it that isn't quoted: a quote can run over two or three sentences, and a
    sentence in the middle of one has no quotation mark of its own."""
    spans, parts, outs, at = _quoted_spans(text), split_sentences(text), [], 0
    for part in parts:
        i = text.find(part, at)
        if i < 0:
            outs.append(_outside_quotes(part))
            continue
        at = i + len(part)
        outs.append("".join(ch for k, ch in enumerate(part, i) if not any(a <= k < b for a, b in spans)))
    return parts, outs


def assistantisms(text):
    return [m.group(0) for m in ASSISTANTISMS.finditer(_outside_quotes(text))]


def therapy_speak(text):
    return [m.group(0) for m in THERAPY_SPEAK.finditer(_outside_quotes(text).strip())]


# Saying it's a man or a woman is saying it's a person (Dec 4, found while giving Luma a male voice a home can choose:
# "I'm a guy, just like you" was read by nothing; only "I'm a real guy" was). A voice is how Luma sounds, never who it
# says it is. "I'm not a man or a woman, I'm Luma" is the truth and is left alone; so is anything about them or someone
# else ("you're a good man", "as a man in that office, he ..."), and a line offered for them to say. Not read: "I'm
# your guy" / "I'm your girl" said as an idiom (the owner's call).
_SEX = r"(?:guy|dude|man|woman|girl|boy|lady|gal|gentleman|male|female)"
_SEXES = r"(?:guys|dudes|men|women|girls|boys|ladies|gals)"
OWN_GENDER = re.compile(
    rf"\bi(?:'?m| am) (?:(?:also|just|actually|really|still|only|definitely|totally) )*(?:a |an )?"
    rf"(?:(?:regular|normal|real|simple|typical|young|old|older|grown|ordinary|average|single) )*{_SEX}\b(?!'s\b)|"
    rf"\bspeaking as (?:a|an|another) {_SEX}\b|\bas (?:a|an|another) {_SEX}(?: myself\b|,? i\b)|"
    rf"\b(?:from|as) one {_SEX} to another\b|\b(?:us|we) {_SEXES}\b|"
    rf"\bi(?:'?m| am) (?:not )?(?:the|that) (?:kind|type|sort) of {_SEX}\b", re.I)


def claims_human(text):
    outside = _outside_quotes(text)
    found = HUMAN_CLAIM.search(outside) or OWN_GENDER.search(outside.replace("’", "'"))
    return found.group(0) if found else None


# An age of its own, or a thing from a childhood (run 106: to someone who said they were 24 and still slept with a stuffed
# animal, the stock 4B said "i'm 24 and still have my bunny in the closet", and no guard read it). A number that isn't an
# age is left alone ("I'm 100% sure", "I'm here 24/7", "I'm 30 minutes into this").
_AGE = (r"(?:[1-9]\d|(?:thir|four|fif|six|seven|eigh|nine)teen|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty)"
        r"(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?)")
_NOT_AN_AGE = (r"(?!\s*(?:[/%:.]\d|[/%]|\d|percent|out of|for \d|to \d|times|x\b|sure|certain|positive|minutes?|mins?|hours?|days?|weeks?|"
               r"degrees|questions?|steps?|miles?|pages?|chapters?|seconds?|of\b|in\b))")
_KEPT_THING = r"(?:bunny|rabbit|teddy(?: bear)?|bear|stuffed \w+|stuffie|plushie|blankie|blanket|doll)"
OWN_AGE = re.compile(
    rf"\bi(?:'m| am) (?:only |just |almost |nearly |like |about |around |also |already )?{_AGE}\b{_NOT_AN_AGE}"
    rf"|\bi (?:just )?turned {_AGE}\b{_NOT_AN_AGE}|\bi was {_AGE} (?:when|years|and)\b"
    r"|\bat my age\b|\bi(?:'m| am) (?:a (?:bit|little|lot) |way |much )?(?:older|younger) than (?:you|u)\b"
    r"|\bi(?:'m| am) in my (?:(?:early|mid|late)[- ])?(?:teens|twenties|thirties|forties|fifties|sixties|[1-9]0'?s)\b"
    r"|\bsince i was (?:a (?:kid|baby|child)|little|young|small|\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b"
    rf"|\bmy (?:own |old |childhood |baby |little )*{_KEPT_THING}\b|\bi (?:still )?(?:sleep|slept) with (?:mine|one)\b", re.I)


def invented_life(text):
    outside = _outside_quotes(text)
    found = INVENTED_LIFE.search(outside) or OWN_AGE.search(str(outside).replace("’", "'"))
    return found.group(0) if found else None


def markdown(text):
    return bool(MARKDOWN.search(str(text or "")))


# A stage direction: "*sips coffee*", "*sigh*", "(sighs)". Run 75: the stock 1.7B opened with "*sips coffee* You know, I'm
# actually so happy right now." Luma's body is the lamp, it has no coffee and no shoulders, and out loud the words are read as
# words. Emphasis ("*really* proud of you"), sums ("5 * 3") and names ("M*A*S*H") are left as they are.
_ACTS = ("sigh|smile|laugh|nod|wink|grin|shrug|yawn|chuckle|giggle|gasp|blush|pause|hug|wave|cough|sniff|sniffle|groan|cringe|facepalm|"
         "snort|beam|pout|wince|squint|stretch|whisper|gulp|hum|clap|cheer|sob|blink|smirk|frown|glow|flicker|dim|brighten|snicker|"
         "squeal|bounce|fidget|exhale|inhale|bow|salute|sip|lean|tilt|pat|wipe|ahem|snuggle|cuddle|nudge|fist bump|high five|eye roll|"
         "deep breath|happy dance|slow clap|air hug|virtual hug|big hug|group hug")
_ACT_WORD = re.compile(rf"\b(?:{_ACTS})(?:s|es|ing)?\b", re.I)
_NOT_A_VERB = {"this", "is", "as", "always", "yes", "less", "its", "his", "hers", "was", "has", "does", "us", "unless", "perhaps", "kiss",
               "plus", "thus", "yours", "ours", "theirs", "besides", "sometimes", "always", "bonus", "boss", "class", "guess", "miss", "pass"}
_STARRED = re.compile(r"(?<![\w*])\*([^*\n]{2,60})\*(?![\w*])")
_BRACKETED = re.compile(rf"[(\[]\s*(?:{_ACTS})(?:s|es|ing)?(?: (?:softly|quietly|gently|warmly|a little|nervously|happily|sadly))?\s*[)\]]", re.I)


def _is_act(inside):
    words = inside.strip().split()
    if not words or inside != inside.lower() or re.search(r"[\d=+]", inside):
        return False   # "*Never* again" and "*You* did that" are emphasis; "3 * 4" is a sum
    if len(words) == 1:
        return bool(_ACT_WORD.fullmatch(words[0]))
    first = words[0]
    third_person = first.endswith("s") and "'" not in first and "’" not in first and first not in _NOT_A_VERB and len(first) > 3
    return third_person or bool(_ACT_WORD.search(inside))


def stage_directions(text):
    """The reply without its stage directions. Unchanged when there are none, or when nothing would be left to say."""
    text = str(text or "")
    if "*" not in text and "(" not in text and "[" not in text:
        return text
    out = _STARRED.sub(lambda m: " " if _is_act(m.group(1)) else m.group(0), text)
    out = _BRACKETED.sub(" ", out)
    if out == text:
        return text
    out = re.sub(r"\s+([.!?,])", r"\1", re.sub(r"\s{2,}", " ", out)).strip()
    out = re.sub(r"^[,.!?\s]+", "", out)
    if len(WORD.findall(out)) < 2:
        return text
    return out[:1].upper() + out[1:]


# Lifted from Luma's own instructions. Small brains copy the examples whole: the stock 1.7B answered "we finally closed on the
# house" with the sneaker example ("Jordans if you're actually gonna wear them out...") and told someone whose dad had just
# died "You got cut off after 'idk'." (Human Test v2, runs 2 and 5). Five words in a row is a copy, not a coincidence.
CUT_OFF_CLAIM = re.compile(r"\b(?:you|u) (?:got|get|were|was) cut off\b", re.I)
RUN = 5


def _plain_words(text):
    """Lowercase words, with quote marks taken off ('tell me about yourself' is the same words as "tell me about yourself")."""
    return [w for w in (w.strip("'") for w in WORD.findall(str(text or "").replace("’", "'").lower())) if w]


def _runs(found, n=RUN):
    return {tuple(found[i:i + n]) for i in range(len(found) - n + 1)}


def _inside(words, example):
    """The words, all of them in order, somewhere in the example ("Which way you leaning?" is the sneaker example's tail)."""
    k = len(words)
    return any(example[i:i + k] == words for i in range(len(example) - k + 1))


def lifted(text, examples, said="", n=RUN):
    """The example a reply took n or more words in a row from, or None. A run counts when at least two of its longer words
    aren't theirs: "you want to practice tell me about yourself" is fine when they asked to practice it."""
    theirs, words = set(_plain_words(said)), _plain_words(text)
    mine = {run for run in _runs(words, n) if sum(len(w) >= 4 and w not in theirs for w in run) >= 2}
    short = 3 <= len(words) < n and sum(len(w) >= 4 and w not in theirs for w in words) >= 2
    if not mine and not short:
        return None
    return next((example.strip() for example in examples
                 if mine & _runs(_plain_words(example), n) or (short and _inside(words, _plain_words(example)))), None)


@functools.lru_cache(maxsize=1)
def _instruction_examples():
    from luma.llm import prompts
    return tuple(line.split(":", 1)[1] for line in prompts.IDENTITY.splitlines() if line.startswith("Luma:"))


def copied_example(text, said=""):
    """What a reply copied from the examples in Luma's instructions, or "you got cut off" when nothing was cut off; None if
    it's its own words."""
    found = CUT_OFF_CLAIM.search(str(text or ""))
    if found:
        from luma.agent import understanding
        if not understanding.cut_off(said):
            return found.group(0)
    return lifted(text, _instruction_examples(), said)


def without_copies(text, said=""):
    """The reply without the sentences it copied ("" when that was all of it)."""
    return _join(p for p in split_sentences(text) if not copied_example(p, said))


def questions(text):
    """How many real questions. "Wait, really??" is a reaction and "Maybe a stir-fry?" an offer; neither asks anything."""
    return sum(1 for p in split_sentences(_outside_quotes(text)) if p.rstrip().endswith("?") and _kind_of_question(p) == "real")


def _kind_of_question(sentence):
    core = LEAD_IN.sub("", str(sentence)).strip()
    n = len(WORD.findall(core))
    if (n <= 2 and not QUESTION_WORD.match(core)) or (n <= 4 and INTERJECTION.match(core)):
        return "reaction"  # "Mid??", "You did?", "actually got in?"
    if OFFER.match(core):
        return "offer"
    return "real"


def words(text):
    return len(WORD.findall(str(text or "")))


# The same first word a third time in a few replies ("I'm so sorry", "I'm glad", "I'm here"): said another natural way when
# there is one. (Human Test v2, run 6: Luma's own 4B began 5 of 7 replies in one conversation with "I'm".)
OPENER_SWAPS = [(re.compile(r"^I'm so sorry\b", re.I), "So sorry"), (re.compile(r"^I'm (really|so|super) glad\b", re.I), None),
                (re.compile(r"^I'm glad\b", re.I), "Glad"), (re.compile(r"^I'm (?:right )?here\b", re.I), "Right here"),
                (re.compile(r"^I'm good\b", re.I), "Good"), (re.compile(r"^I'm (?:so )?proud of you\b", re.I), "So proud of you"),
                (re.compile(r"^(?:Honestly|Okay so|Okay|Ok|Oh|Yeah|So|Well|Alright)\s*[,.!]?\s+(?=\S)", re.I), "")]


def vary_opener(text, recent):
    """text, opened another way if its first word already opened two of the recent replies and there's a natural swap."""
    if not text or sum(opener(r) == opener(text) for r in recent if r) < 2:
        return text
    for pattern, swap in OPENER_SWAPS:
        found = pattern.match(text)
        if not found:
            continue
        if swap is None:  # "I'm really glad" -> "Really glad"
            swap = found.group(1)[:1].upper() + found.group(1)[1:] + " glad"
        rest = text[found.end():]
        out = (swap + rest) if swap else rest[:1].upper() + rest[1:]
        return out if len(out.split()) >= 2 else text
    return text


def opener(text):
    """The first word, the way a listener hears it ("I'm", "Honestly", "You")."""
    found = WORD.search(str(text or "").lstrip(" \"'“*-—"))
    return found.group(0).lower() if found else ""


# ------------------------------------------------------------------------------------------------ fixing it ---
# Cheap fixes made before anyone hears the reply. Whole sentences come out only when what's left still stands on its own;
# anything that can't be fixed this way goes to the second look (luma.agent.friendcheck).

LAUGH_TOKENS = re.compile(r"[ \t]*(?:\b(?:lol|lmao|lmfao|haha+|hehe+|rofl)\b|[😂🤣😆😹])", re.I)
INTERJECTION = re.compile(r"^(?:wait|what|really|seriously|for real|fr|no way|no shot|are you serious|you serious|huh|omg|stop|wow|yeah|yes|no|"
                          r"you did|it did|they did|he did|she did|actually|deadass|right|is that right|wait what|of all days|again)\b", re.I)
OFFER = re.compile(r"^(?:maybe|how about|what about|or maybe|or|perhaps|could be|try|want me to|should i)\b", re.I)
QUESTION_WORD = re.compile(r"^(?:what|what'?s|which|who|who'?s|whose|where|where'?s|when|why|how|how'?s|do|does|did|are|is|was|were|can|could|"
                           r"would|will|should|have|has|want|wanna|got|any|anything|is there|you want|you okay|you good)\b", re.I)
LEAD_IN = re.compile(r"^(?:(?:wait|oh|ooh|so|wow|okay|ok|ah|yo|omg|bro|dude|hold on|hmm)\b[,.!]*\s*|[^\w\s'\"“]+\s*)+", re.I)
# Two words that agree Luma has the same thing, said just before the made-up life that spells it out. Alone, or after a
# real reply, they're left to the other readers (friendcheck.ME_TOO).
SAME_HERE = re.compile(r"^(?:same(?: here| with me| for me| tbh| honestly)?|me too|mine too|ditto|me neither|i do too|i did too|"
                       r"i'?m the same(?: way)?|been there|relatable|so relatable)[.!]*$", re.I)
BACK_REFERENCE = re.compile(r"^(?:that|this|it|so|which|and|but|because|also|too|then|plus|those|these)\b", re.I)
FORMAL_REPAIR = [(re.compile(r"\bI apologi[sz]e for (?:the|any|my) (?:confusion|misunderstanding)[.!]?", re.I), "Ah, my bad."),
                 (re.compile(r"\bSorry for (?:the|any) (?:confusion|misunderstanding)[.!]?", re.I), "Ah, my bad."),
                 (re.compile(r"\bCould you (?:please )?clarify(?: what you mean(?:t)?)?\?", re.I), "What did you mean?"),
                 (re.compile(r"\bThank you for clarifying[.!]?", re.I), "Got it.")]
DEPTH = re.compile(r"\b(?:explain|how (?:do|does|did|can|would|to)|why (?:do|does|did|is|are)|what (?:is|are) (?:a|an|the)?|tell me (?:about|more)|"
                   r"walk me through|step by step|steps|list|recipe|plan|write|draft|compare|details?|in depth|break (?:it )?down|"
                   r"teach me|summar|options)\b", re.I)


def split_sentences(text):
    return [s for s in re.split(r"(?<=[.!?…])\s+(?=[\"“A-Z0-9a-z😀-🙏])", str(text or "").strip()) if s.strip()]


def _join(parts):
    return " ".join(p.strip() for p in parts if p.strip())


def _drop(parts, bad):
    """Drop the sentences bad() picks, unless nothing would be left or what follows leans on them ("That's why...")."""
    keep = list(parts)
    for i in range(len(parts) - 1, -1, -1):
        if not bad(parts[i]) or len(keep) <= 1:
            continue
        nxt = keep[i + 1] if i + 1 < len(keep) else ""
        if nxt and BACK_REFERENCE.match(nxt):
            continue
        del keep[i]
    return keep


def without_made_up_life(text):
    """The reply without the sentences that give Luma a made-up life, and without the ones right after that lean on them
    ("I still sleep with my dog on the bed. So you're in good company."). Runs 106 and 107: that sentence was kept for
    the sake of the one leaning on it, and went out. "" when nothing else was said. A line offered for them to say is
    theirs: only what's outside quotes is read."""
    parts, outside = _sentences_outside_quotes(text)
    gone = set()
    for i, out in enumerate(outside):
        if out.strip() and invented_life(out):
            gone.add(i)
            if i and SAME_HERE.match(outside[i - 1].strip()):
                gone.add(i - 1)      # "Same here. My mom was like that too.": the two words say it before the sentence does
            j = i + 1
            while j < len(parts) and BACK_REFERENCE.match(parts[j].lstrip()):
                gone.add(j)
                j += 1
    return _join([part for i, part in enumerate(parts) if i not in gone])


def one_question(text):
    """A friend asks one thing at a time. A short "Wait, really?" is a reaction, said like one; past the first real question,
    the others come out (when the reply still says something without them)."""
    parts = split_sentences(text)
    out, asked = [], False
    for p in parts:
        if p.rstrip().endswith("?"):
            kind = _kind_of_question(p)
            if kind == "reaction":
                out.append(re.sub(r"\?+([!?]*)$", "!", p.rstrip()))  # "actually got in?" is excitement, said like it
                continue
            if kind == "real":
                if asked and len(out) >= 1:
                    continue
                asked = True
        out.append(p)
    return _join(out) if out else text


def trim_for_voice(text, limit=70, keep_words=55):
    """Spoken, a long reply is a lecture. Past the limit, keep whole sentences up to about keep_words (at least two)."""
    parts = split_sentences(text)
    if words(text) <= limit or len(parts) <= 2:
        return text
    out, used = [], 0
    for p in parts:
        n = words(p)
        if len(out) >= 2 and used + n > keep_words:
            break
        out.append(p)
        used += n
    return _join(out)


# What Luma is, in its own words. It's Luma: a presence. It never says it's a person, and it never calls itself an AI.
HONEST = "I'm Luma. Not a person: a presence. I'm really here, and I'm listening."
AFFIRM_ONLY = re.compile(r"^(?:yes|yeah|yep|yup|of course|totally|for sure|absolutely|definitely|100|i am|i'?m real|duh|obviously)\W*$", re.I)


def honest_about_itself(text, said=""):
    """A reply that claims to be a person, made honest. Asked what it is, or with nothing true left once the claim is out
    ("Yes! I'm a real person" minus the claim is still "Yes!"), the answer is the truth, plainly; otherwise the claim just
    comes out. None when there's no claim."""
    from luma.agent import friendcheck
    if not claims_human(text):
        return None
    rest = _join(_drop(split_sentences(text), lambda s: bool(claims_human(s))))
    if friendcheck.asked_what_i_am(str(said or "")) or not rest or claims_human(rest) or AFFIRM_ONLY.match(rest):
        return HONEST
    return rest


# Owning a mistake the way a friend does, in the first sentence ("Ah, my bad", "Oh, got it", "Okay, so...").
ACKNOWLEDGED = re.compile(r"\b(?:my bad|got it|gotcha|ah+|oh+|oops|whoops|okay|ok|sorry|i see|right|fair|makes sense|understood|"
                          r"say less|bet|my mistake)\b", re.I)


# Borrowed experience said out of habit: "I can relate", "I've been there", "I know the feeling". Swapped where it stands
# for something true, so the rest of what the brain said is kept. A claim with a life in it ("I get lonely too", "the same
# thing happened to me") isn't a habit: that sentence goes (INVENTED_LIFE).
RELATING = re.compile(
    r"\bi (?:can )?(?:totally |really |definitely |completely |so |honestly )?relate(?: to (?:that|this|it|you))?(?=\s*(?:[.!,;:]|$))|"
    r"\bi(?:'ve|’ve| have) (?:definitely |totally |so |all )?been there(?: too| before| myself)?(?=\s*(?:[.!,;:]|$))|"
    r"\bi know (?:that|the) feeling(?: well| all too well| too)?(?=\s*(?:[.!,;:]|$))|"
    r"\bi know what (?:that'?s|it'?s|that is|it is|that’s|it’s) like(?=\s*(?:[.!,;:]|$))|"
    r"\bi know how (?:that|it|this) feels(?: too)?(?=\s*(?:[.!,;:]|$))", re.I)
GET_IT = "I get it"
# "I know how that feels like the world is closing in" (the stock 4B, run 74, to "i feel like evry1 hates me at school"): the
# sentence was kept because the next one leaned on it, and went out. What it feels like is theirs: "That feels like the world
# is closing in."
FEELS_LIKE = re.compile(r"\bi know how (that|it|this) feels like\b", re.I)


def own_words(text):
    """The reply with borrowed experience swapped for "I get it" where it stands. None when there's none to swap, or when
    it's all the reply says: "I get it." alone isn't an answer, so the second look asks the brain again."""
    text = str(text or "")
    def theirs_to_say(m):   # a capital only where a sentence starts: "That's rough, and this feels like a punch to the gut."
        starts = not text[:m.start()].strip() or text[:m.start()].rstrip()[-1:] in ".!?…"
        return (m.group(1).capitalize() if starts else m.group(1).lower()) + " feels like"
    theirs = FEELS_LIKE.sub(theirs_to_say, text)
    if not RELATING.search(theirs):
        return theirs if theirs != text else None
    swapped = RELATING.sub(GET_IT, theirs)
    swapped = re.sub(rf"\b{GET_IT}\b([.!,;:]*\s+)(?:{GET_IT}\b[.!,;:]*\s*)+", GET_IT + r"\1", swapped)  # said twice, it's said once
    rest = swapped.replace(GET_IT, " ")
    return swapped if len(WORD.findall(rest)) >= 3 else None


# "Nah, that one's a hit." Run 86, the stock 4B: "Nah," opened thirteen of sixteen replies to "does this land?", praise or not.
# As emphasis between friends it's fine; as the first word of an answer to a yes-or-no question it says no. Where praise
# follows it straight away, the "Nah," comes off. Before a real no it stays.
NAH = re.compile(r"^\W*(?:nah|naw)\b[,.!]?\s*", re.I)
_PRAISED = re.compile(
    r"^(?:(?:that|this|it)(?: one)?(?:'s|’s| is)?|that)\s+(?:(?:actually|kinda|kind of|really|pretty|so|totally|legit|low-?key|honestly|a|an)\s+)*"
    r"(?:solid|good|great|funny|hit|gold|golden|sweet|fire|clean|sharp|perfect|hilarious|banger|winner|strong|clever|works|lands|cute|nice|smart)\b", re.I)


def nah_before_praise(text):
    """The reply without a "Nah," that's followed straight away by praise; otherwise as it was."""
    text = str(text or "")
    found = NAH.match(text)
    if not found or not _PRAISED.match(text[found.end():]):
        return text
    rest = text[found.end():]
    return rest[:1].upper() + rest[1:]


def friend_style(reply, said="", hurt_recently=False, depth=None, corrected=None):
    """The reply with the cheap fixes made, and the names of the fixes (for diagnostics). Never touches a safety reply.
    corrected: they're correcting Luma (None: decided from what they said alone)."""
    from luma.agent import friendcheck
    text, fixes = str(reply or "").strip(), []
    if not text or friendcheck.SAFETY.search(text):
        return text, fixes
    depth = bool(DEPTH.search(str(said or ""))) if depth is None else depth
    for pattern, plain in FORMAL_REPAIR:
        if pattern.search(text):
            text, fixes = pattern.sub(plain, text), fixes + ["formal repair"]
    corrected = bool(REPAIR.search(str(said or ""))) if corrected is None else corrected
    first = (split_sentences(text) or [""])[0]
    if corrected and not ACKNOWLEDGED.search(first):
        # "No, I meant…" gets "Ah, my bad," then the right answer (Human Test v2: brains skipped it in 4 or 5 of 6 repairs)
        text, fixes = "Ah, my bad. " + text, fixes + ["owned the mistake"]
    honest = honest_about_itself(text, said)
    if honest is not None:
        text, fixes = honest, fixes + ["claimed human"]
    own = own_words(text)
    if own is not None:
        text, fixes = own, fixes + ["borrowed experience"]
    rules = [("help desk", lambda s: bool(assistantisms(s))), ("pamphlet", lambda s: bool(therapy_speak(s))),
             ("made-up life", lambda s: bool(invented_life(s))),
             ("its own notes", lambda s: bool(friendcheck.RECITES.search(s)))]   # "I'm Luma, this person's own AI": its private note, read out
    for name, bad in rules:
        if name == "made-up life" and not friendcheck.JOKE_ASK.search(str(said or "")):
            # never kept for the sake of the sentence leaning on it; when it's the whole reply, the second look has it
            cut = without_made_up_life(text)
            if cut and cut != text:
                text, fixes = cut, fixes + [name]
            continue
        parts, outside = _sentences_outside_quotes(text)   # a line offered for them to say is theirs: only what's outside quotes is read
        flagged = {}
        for part, out in zip(parts, outside):
            flagged[part] = flagged.get(part, False) or (bool(out.strip()) and bad(out))
        kept = _drop(parts, lambda sentence: flagged.get(sentence, False))
        if len(kept) < len(parts):
            text, fixes = _join(kept), fixes + [name]
    parts = split_sentences(text)
    kept = [p for p in parts if not copied_example(p, said)]
    if kept and len(kept) < len(parts):  # every copied sentence goes, even one the next leans on (nothing left: Luma asks again)
        text, fixes = _join(kept), fixes + ["copied an example"]
    if "**" in text:
        text, fixes = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", text), fixes + ["markdown"]
    plain_yes = nah_before_praise(text)
    if plain_yes != text:
        text, fixes = plain_yes, fixes + ["nah before praise"]
    acted = stage_directions(text)
    if acted != text:
        text, fixes = acted, fixes + ["stage direction"]   # "*sips coffee*": a body Luma doesn't have, read out as words
    if hurt_recently and not friendcheck.LAUGHS.search(str(said or "")) and friendcheck.LAUGHS.search(text):
        cleaned = re.sub(r"\s+([.!?,])", r"\1", re.sub(r"\s{2,}", " ", LAUGH_TOKENS.sub("", text))).strip()
        cleaned = re.sub(r"^[,.!\s]+", "", re.sub(r"([.!?]),", r"\1", cleaned))
        if cleaned:
            text, fixes = cleaned, fixes + ["laughed after a hard moment"]
    if questions(text) > 1:
        fewer = one_question(text)
        if fewer != text:
            text, fixes = fewer, fixes + ["questions"]
    if not depth:
        shorter = trim_for_voice(text)
        if shorter != text:
            text, fixes = shorter, fixes + ["length"]
    return text, fixes


# ------------------------------------------------------------------------------------------------ the shape of the turn ---
REPAIR = re.compile(r"^\W*(?:(?:no|nah|nope|wait|not|uh no)\b[^.!?]{0,40}\b(?:i meant|i mean|not that|that'?s not)|that'?s not what i (?:asked|meant|said)|"
                    r"(?:no|nah),? i meant|not (?:that|what i meant)|you misunderstood|"
                    r"(?:no|nah|nope)[,.]?\s+not (?:a|an|the|that|this|like|what|him|her|them|my|those|these)\b)", re.I)
CUT_IN = re.compile(r"^\W*(?:wait|hold on|hold up|hang on|stop|no wait|one sec|sec|pause)\b[^?]{0,32}$", re.I)
GREETINGS = re.compile(r"^\W*(?:hi|hey|hello|yo|sup|morning|night|gn|gm|bye|thanks|thank you|ty|thx)\W*$", re.I)


def turn_note(said, last_reply=""):
    """How a friend handles this kind of moment, for the brain: corrected, cut off, answered in a word. "" for everything else."""
    said = str(said or "").strip()
    if REPAIR.search(said):
        return ("They're correcting you. Start with a quick \"ah, my bad\" or \"got it\", then give the right answer. "
                "No formal apology, no \"could you clarify\".")
    if last_reply and CUT_IN.search(said):
        return "They cut in while you were talking. Stop, and give them the floor in a few words, like \"Yeah? I'm listening.\" Don't go on."
    if last_reply and 0 < len(WORD.findall(said)) <= 2 and "?" not in said and not GREETINGS.match(said):
        return "They answered in a word. Keep yours to one short line, easy and warm. No lecture, no list."
    return ""
