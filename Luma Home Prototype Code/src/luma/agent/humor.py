"""Being funny like a friend: reading the room first, then joking back in their style.

  read_tone(text)     are they joking, laughing, venting, grieving, or just getting something done?
  level(tone, dial)   how much humor this turn: "full" (joke back, build on their bit), "light" (a touch, answer first) or "none"
  turn_note(...)      that read, the comedy technique they like best, and two or three of Luma's own bits on the topic, for the brain
  joke(...)           a bit on the topic they asked about, one they haven't heard, in their register
  sensitive(text)     what's never a joke (deaths, violence, disasters, illness, hate, hardship, politics)
  news_bit(items)     the lightest real headline from the feeds, for "what's funny in the news?"

What makes them laugh is remembered (which techniques and topics landed), and so is "that's corny" or "be serious":
the dial goes down as easily as it goes up. Kids mode never gets roasts or grown bits.
"""
from __future__ import annotations

import random
import re

from luma.agent import humor_bank as bank

LAUGH = re.compile(r"\b(?:l+o+l+|l+m+f*a+o+|rofl|ha(?:ha)+h*|he(?:he)+|i'?m (?:dead|weak|screaming|wheezing)|ded|bro what|ain'?t no way|"
                   r"stopp+|stop (?:it|lol|😭)|(?:omg|ok|okay|no|no bc|nah|bro|girl|bestie|pls|please|oh my god) stop\b(?=\W*$|\s*[,.!?]|\s+(?:that'?s|it\b|lol|i'?m|im\b|you|u\b|pls|please|😭))|"
                   r"^\W*stop\W*$|can'?t stop laughing|(?:i'?m|im|we'?re|we were|i was|been) (?:laughing|cracking up|howling)|(?:too|so) funny|nah+ (?:you|that'?s) (?:wild|crazy|funny|tweakin)|you'?re (?:wild|funny|hilarious|crazy|tweakin)|jk|just kidding|"
                   # "crying" is a laugh only with a laugh beside it. Said bare it used to be one, so "my mom called me this morning
                   # crying" was told to the brain as "They're laughing: be funny back" (Dec 8).
                   r"that'?s (?:funny|hilarious|wild|crazy)|hilarious|crying laughing|laughing crying|(?:has|had|got) (?:me|us|everyone) crying|"
                   r"crying (?:at|over) (?:this|that|how|(?:a|an|the|that|this) (?:meme|tiktok|video|joke|pun|tweet|post|clip|reel|gif)))\b|[😂🤣💀😹🙃😜😝🤪]|"
                   # "i'm crying 😭😭" with nothing else is the slang (an older test says so; the full suite caught it going to "upset")
                   r"^\W*(?:(?:lol|lmao+|bro|omg|nah|stop+|help|pls)\W+)*i'?m (?:literally |actually |fr |so )?crying\s*😭+\W*$", re.I)
PLAYFUL = re.compile(r"\b(?:lowkey|highkey|bruh|bro|sis|deadass|on god|no cap|fr fr|be so for real|the way|not the|why (?:is|are) (?:you|u) like this|"
                     r"roast me|talk your (?:shit|stuff)|say less|bet|ayo|you'?re a mess|i can'?t with you|clown(?:ing)?|petty|chaos|unhinged|"
                     r"guess what|you won'?t believe|plot twist|story time)\b|!{2,}|\?{2,}", re.I)
GRIEF = re.compile(r"\b(?:passed away|passed on|died|(?:is|was|are|were|found) dead|death of|funeral|miss (?:her|him|them) so much|lost my (?:mom|dad|mother|father|grandma|grandmother|"
                   r"grandpa|grandfather|brother|sister|son|daughter|wife|husband|friend|baby|dog|cat|pet)|rest in peace|\brip\b|"
                   r"(?:my|our|his|her|their)\s+(?:\w+\s+)?(?:mom|mama|dad|daddy|mother|father|grandma|granny|nana|grandmother|grandpa|granddad|papa|grandfather|"
                   r"brother|sister|son|daughter|wife|husband|uncle|aunt|auntie|cousin|friend|bestie|baby|dog|cat|pet)\s+(?:just\s+)?passed(?:\s+away)?"
                   r"(?!\s+(?:the|my|his|her|their|a|an|it|me|us|them|that|this (?:test|exam|class)|out)\b)|"
                   r"\b(?:she|he|they) (?:just )?passed (?:away|this (?:morning|afternoon|evening|week)|last (?:night|week)|yesterday|today|in (?:her|his|their) sleep)|"
                   r"(?:had to )?put (?:my|our) (?:dog|cat|pet|baby) (?:down|to sleep)|we lost (?:my |our )?(?:mom|dad|grandma|grandpa|nana|papa|baby|\w+) (?:today|yesterday|last night|this (?:morning|week)))\b", re.I)
UPSET = re.compile(r"\b(?:i'?m|im|i am|feeling|feel|been)\s+(?:so\s+|really\s+|super\s+|lowkey\s+)?(?:sad|depressed|anxious|scared|stressed|overwhelmed|lonely|"
                   r"hurt|heartbroken|exhausted|drained|hopeless|worthless|not okay|not ok|struggling|panicking)\b|"
                   r"\b(?:i can'?t do this|i need help|i'?m not okay|having a panic attack|my heart hurts|broke up with me|got fired(?! up)|lost my job|got laid off|"
                   r"in the hospital|diagnos\w+|bad news|worst day|everything is falling apart|i hate my life)\b", re.I)
VENT = re.compile(r"\b(?:(?:i'?m|im|i am)\s+(?:so\s+|really\s+|just\s+|lowkey\s+)?(?:tired of|sick of|fed up|over (?:it|this|them|him|her)|done with|annoyed|frustrated|irritated|pissed|mad|furious)|"
                  r"ugh+|can'?t stand|this (?:job|place|day|week) is (?:killing|draining)|i hate (?:this|my|when|that)|so annoying|what a day|long day|rough day|"
                  r"(?:my|the) (?:boss|manager|landlord|coworker|ex) (?:keeps|is (?:always|being)|won'?t|never))\b", re.I)
LANDED = re.compile(r"\b(?:good one|that (?:one )?(?:was|is) (?:good|funny|hilarious|fire|crazy)|ok(?:ay)? that'?s (?:funny|good)|you got me|ok you'?re funny)\b", re.I)
SERIOUS = re.compile(r"\b(?:seriously|for real though|not joking|i'?m serious|be serious|this is serious|no jokes?|real talk|honestly i need)\b", re.I)
TASK = re.compile(r"^\W*(?:(?:hey|yo|ok|okay|luma)\W+)*(?:remind|text|send|email|call|schedule|book|order|buy|find|search|look up|open|set|turn|play|add|"
                  r"cancel|make me|write|draft|check|what'?s on my|when is|how much)\b", re.I)
CRYING_SAD = re.compile(r"😢|💔|\b(?:been|keep|can'?t stop|started|was) crying\b|\bcrying (?:all day|myself to sleep|so much|again)\b", re.I)
LAUGH_MARKS = re.compile(r"\b(?:l+o+l+|l+m+f*a+o+|ha(?:ha)+h*)\b|[😂🤣💀]", re.I)

MORE_JOKES = re.compile(r"\b(?:be funnier|more jokes|joke (?:around )?more|you can (?:joke|be funny|roast me)|be more funny|make me laugh more|"
                        r"turn (?:up|on) the (?:jokes|humor|comedy)|i like when you joke)\b", re.I)
FEWER_JOKES = re.compile(r"\b(?:less jokes|fewer jokes|stop (?:joking|with the jokes|being funny|trying to be funny)|(?:be|get) serious|no more jokes|"
                         r"tone (?:down )?(?:it|the jokes) down|turn (?:down|off) the (?:jokes|humor|comedy)|not (?:the time|funny)|that'?s (?:corny|cringe|not funny)|"
                         r"you'?re (?:corny|cringe|not funny))\b", re.I)

JOKE_ASK = re.compile(r"\b(?:(?:tell|give|hit|say)\s+(?:me|us)\s+(?:a|another|one more|some|something)\s+(?:good\s+|funny\s+|quick\s+|new\s+)?(?:jokes?|bit|one|funny)"
                      r"|make me laugh|say something funny|got any jokes|know any jokes|joke time|roast (?:my|the|this) \w+|"
                      r"(?:joke|something funny|roast) about (?P<about>[\w '-]{2,40}))", re.I)
# "make me laugh" asked of Luma opens a clause ("bad day. make me laugh", "can you make me laugh"). Said about someone, it's
# their story: "the only person who could make me laugh is gone" and "my dad used to change the lyrics to make me laugh" each
# got a canned joke (10 of 10 fresh lines, and 10 of 10 on a second set).
LAUGH_ASKED = re.compile(r"(?:^|[.,!?;:]\s*)\W*(?:(?:hey|hi|yo|ok(?:ay)?|luma|please|pls|just|now|so|come on|c'?mon|go on|can you|could you|would you|will you|"
                         r"try to|try and|i need you to|i want you to|you gotta|you have to|you need to)[\s,]+)*make me laugh\b", re.I)


def asks_for_a_joke(text):
    """JOKE_ASK, with "make me laugh" counted only where it's asked of Luma."""
    said = str(text or "")
    found = JOKE_ASK.search(said)
    if not found:
        return False
    if found.group(0).lower() != "make me laugh":
        return True
    return bool(LAUGH_ASKED.search(said)) or bool(JOKE_ASK.search(said.replace(found.group(0), " ", 1)))


NEWS_JOKE = re.compile(r"\b(?:(?:what'?s|anything|something) (?:funny|hilarious|wild|crazy) (?:in|on) the (?:news|internet|timeline)|"
                       r"(?:joke|jokes|roast) about (?:the |today'?s )?(?:news|headlines)|make (?:fun of|a joke about) (?:the |today'?s )?(?:news|headlines)|"
                       r"funniest (?:news|headline)|news but make it funny)\b", re.I)

REACTIONS = ["Somebody in a meeting really said yes to that, and I respect the confidence.",
             "That's the most this-year sentence I've read all week.",
             "Somewhere a group chat is going absolutely crazy over this.",
             "I need a follow-up episode on this immediately.",
             "Not the headline I expected to read today, but here we are.",
             "Somebody got paid for that idea and honestly, good for them.",
             "This is the kind of news that ends up as a meme by lunch."]


def sensitive(text):
    """The kind of sensitive this is ("death", "violence", ...), or None when it's fair game."""
    for kind, pattern in bank.SENSITIVE.items():
        if re.search(pattern, str(text or ""), re.I):
            return kind
    return None


def read_tone(text, recent=None):
    """{'mood': laughing|venting|playful|grief|upset|serious|task|neutral, 'register': casual|plain, 'why': ...}."""
    said = str(text or "")
    lowered = said.lower()
    from luma.agent import feelings
    felt = feelings.read(said)  # the one place Luma reads feeling: a death said softly, heartbreak, fear, shame, a let-down
    if (felt and felt["family"] == "grief") or (GRIEF.search(lowered) and not feelings.not_a_loss(said)):
        return {"mood": "grief", "register": _register(said), "why": "they're talking about a loss"}
    if (felt and felt["heavy"]) or UPSET.search(lowered) or (CRYING_SAD.search(said) and not LAUGH_MARKS.search(said)):
        return {"mood": "upset", "register": _register(said), "why": "they're going through something"}
    if SERIOUS.search(lowered):
        return {"mood": "serious", "register": _register(said), "why": "they said they're being serious"}
    if felt and felt.get("dry"):
        # "oh great, my car broke down again lol": good words and a laugh about something that went wrong. A gripe, not a bit.
        from luma.agent import friendcheck
        risky = friendcheck.at_risk(said) or friendcheck.worth_asking(said)  # nobody who might not be safe is read as being dry
        return {"mood": "venting", "register": _register(said), "why": "they're venting", "dry": not risky}
    if LAUGH.search(lowered) or (said.strip() and "😭" in said and not TASK.match(lowered)):
        return {"mood": "laughing", "register": _register(said), "why": "they're laughing"}
    if VENT.search(lowered) or (felt and felt["family"] == "fed up"):
        return {"mood": "venting", "register": _register(said), "why": "they're venting"}
    if PLAYFUL.search(lowered):
        return {"mood": "playful", "register": _register(said), "why": "they're joking around"}
    if TASK.match(lowered):
        return {"mood": "task", "register": _register(said), "why": "they want something done"}
    return {"mood": "neutral", "register": _register(said), "why": ""}


def _register(text):
    casual = text == text.lower() or bool(re.search(r"\b(?:lol|lmao|bro|sis|ngl|fr|tbh|lowkey|bruh|deadass|gonna|wanna|ain'?t|y'?all|u|ur)\b", text, re.I))
    return "casual" if casual else "plain"


def level(tone, dial=2, mode="friend"):
    """How funny to be this turn. dial: 0 none, 1 light, 2 normal, 3 more. Kids still get light, clean fun."""
    mood = tone.get("mood")
    if mood in ("grief", "upset", "serious") or dial <= 0:
        return "none"
    if mood in ("laughing", "playful"):
        return "full" if dial >= 2 else "light"
    if mood in ("task", "venting"):
        return "light" if dial >= 3 else "none"  # venting: on their side first; a joke at the situation only when they want lots
    return "light" if dial >= 1 else "none"


def topics_in(text):
    words = set(re.findall(r"[a-z][a-z'-]+", str(text or "").lower()))
    scored = []
    for topic, keys in bank.KEYWORDS.items():
        hits = len(words & set(keys.split()))
        if hits:
            scored.append((hits, topic))
    return [t for _, t in sorted(scored, reverse=True)]


def _bits(topics=None, grown=False, techniques=None):
    out = []
    for topic, style, text, is_grown in bank.all_bits():
        if is_grown and not grown:
            continue
        if topics and topic not in topics:
            continue
        if techniques and style not in techniques:
            continue
        out.append({"topic": topic, "style": style, "text": text, "grown": is_grown})
    return out


def favorite_styles(taste):
    likes = (taste or {}).get("likes") or {}
    return [s for s, n in sorted(likes.items(), key=lambda kv: -kv[1]) if n > 0][:3]


def examples(text, taste=None, grown=False, k=3, rng=random):
    """A few of Luma's own bits on what they're talking about, leaning toward the techniques that made them laugh before."""
    topics = topics_in(text)[:2] or None
    pool = _bits(topics, grown) or _bits(None, grown)
    liked = favorite_styles(taste)
    preferred = [b for b in pool if b["style"] in liked]
    picked = rng.sample(preferred, min(len(preferred), max(1, k - 1))) if preferred else []
    rest = [b for b in pool if b not in picked]
    picked += rng.sample(rest, min(len(rest), k - len(picked)))
    return picked[:k]


# Said dry ("oh great, my car broke down again"). Short enough that a $250 device's brain is given all of it. No line to say is
# given: with one in it ("ugh, of course it did"), brains opened every reply with those exact words (Human Test v2, run 34).
# The example stays: without it (run 36) the stock 4B fell from 28 of 30 to 12, the 1.7B from 22 to 12. A brain needs to hear the groan.
DRY = ("That's sarcasm: something went wrong and they're annoyed. Never cheer or congratulate. Groan with them first "
       "(\"ugh, of course it did\"), dry like them if you want, then ask what happened.")


VENTING = ("They're venting: be on their side first, like a friend would (\"ugh, that's a lot\"), then ask what happened or help. "
           "No jokes at them; if they start joking about it, you can join in.")
# A plainer line for a small brain ("Groan with them first… No jokes, no advice.") was tried and measured: the stock 1.7B took
# their side 18 times in 50 with the line above and 21 with the plainer one, our small add-on 33 and 33 (run 71). No
# difference, so there's one line for every brain.


# Told as what happened, with no feeling word ("the pharmacy lost my prescription and made me come back three times"), and the
# brain said something went wrong for them (Agent._told_plainly). The venting line's own words, which every run was measured with.
WENT_WRONG = ("Something went wrong for them: be on their side first, like a friend would (\"ugh, that's a lot\"), then ask what happened "
              "or help. No jokes at them; if they start joking about it, you can join in.")


# Bad news said with a laugh ("lol my dog has cancer apparently", "haha the doctor says it might be MS"). People laugh things
# off; of twenty fresh lines like these, eighteen were handed to the brain with "They're laughing: be funny back" (Nov 21,
# 2026). When the brain says something went wrong for them (Agent._told_plainly), it's told this. Under 200 characters.
LAUGHED_OFF = ("They said it with a laugh, but it's bad news for them. Don't joke back and don't laugh. Be on their side first, "
               "gently, then ask how they're doing with it.")


# Things nobody laughs about unless they're laughing it off: an illness, a hospital, losing a home, a job, a marriage, the law,
# a crash. With a laugh beside one of these Luma doesn't need to ask anyone: it's bad news. A small brain is never asked, so
# without this "lol so i have cancer" was "be funny back" there. Built on twenty new lines and twenty funny ones (16 of the
# twenty were "be funny back"); the forty in the side check were kept unseen and measured once afterwards.
GRAVE = re.compile(
    r"\b(?:cancer|tumou?rs?|biops\w+|chemo|malignant|a stroke|heart attack|seizures?|dementia|alzheimer'?s|parkinson'?s|diabet\w+|"
    r"(?:have|has|got|be|it'?s|with) ms\b|icu|intensive care|life support|hospice|in the hospital|hospitali[sz]ed|surgery|miscarr\w+|"
    r"overdos\w+|od'?d|relapsed?|evict\w+|foreclos\w+|repossess\w+|repo'?d|homeless|bankrupt\w*|in debt|overdrawn|"
    r"(?:account|balance) (?:is |was )?(?:at )?negative|shut(?:ting)? off (?:our|my|the) (?:power|water|gas|electric\w*|heat|lights)|"
    r"(?:got|was|been|getting) (?:fired|laid off|expelled|suspended|arrested|evicted|robbed|mugged|served|dumped)\b(?! up\b)|(?:got|was|been) let go\b(?! of)|"
    r"fired me|lost my job|a dui|in jail|in prison|divorce papers|divorc\w+|wants a separation|separated|"
    r"(?:he|she|they|wife|husband|boyfriend|girlfriend|partner|fianc[eé]e?) (?:just |finally )?left me\b(?! (?:on|a|an|the|some|alone with|hanging|with the))|"
    r"dumped me|broke up with me|cheat(?:ed|ing) on me|totaled|crashed (?:my|the|our) (?:car|truck|van|bike|motorcycle|moped|scooter)|crashed into|"
    r"car accident|wrecked my|broken into|"
    r"doesn'?t (?:remember|recogni[sz]e|know) (?:who i am|me\b)|failed (?:my|the) (?:\w+ )?(?:boards|bar|exam|finals|class|course|test)\b)", re.I)
TURNED_OUT_FINE = re.compile(r"\b(?:never been happier|so happy|thank god|thank goodness|finally free|free at last|best thing|good news|great news|"
                             r"went (?:great|well|fine|perfectly|smoothly)|survived|all clear|no cancer|not cancer|cancer[- ]free|benign|in remission|"
                             r"came back (?:clean|clear|negative|normal|fine)|is (?:okay|ok|fine|home) now|got (?:it|him|her|them) back|dropped the charges|"
                             r"case (?:was )?dismissed|won the (?:case|appeal)|paid (?:it )?off|out of debt|debt[- ]free)\b", re.I)
NOT_REALLY = re.compile(r"\b(?:in (?:the|my|this|that|a) (?:game|show|movie|book|episode|dream|sims|simulation)|characters?|npc|fantasy (?:league|football|team)|"
                        r"my (?:phone|laptop|computer|console|save file|wifi|sims?|plant|tamagotchi)|minecraft|fortnite|gta|monopoly|\buno\b|chess|practice (?:test|exam))\b", re.I)


def laughed_off(text):
    """Bad news with a laugh on it, by the words alone."""
    said = str(text or "")
    from luma.agent import feelings
    return bool(GRAVE.search(said) and not NOT_REALLY.search(said) and not TURNED_OUT_FINE.search(said) and not feelings.not_a_loss(said))


def turn_note(text, taste=None, mode="friend", grown=False, rng=random, recent=()):
    """The humor read for this turn, for the brain. Empty when there's nothing to say. recent: their last few messages
    (a loss a minute ago still counts)."""
    tone = read_tone(text)
    dial = int((taste or {}).get("dial", 2))
    how = level(tone, dial, mode)
    from luma.agent import feelings, friendcheck
    felt = feelings.read(text)
    if how != "none" and any(read_tone(r)["mood"] == "grief" for r in recent or ()):
        if tone["mood"] != "laughing":
            return ("They told you about a loss a few messages ago: stay gentle and warm. No jokes unless they start laughing about a memory, "
                    "then laugh with them softly.")
        how = "light"
    elif how != "none" and not felt and any((feelings.read(r) or {}).get("heavy") for r in recent or ()):
        # Something hard a minute ago (a breakup, a fear, a let-down) and nothing of its own in this message: a friend is still gentle.
        if tone["mood"] != "laughing":
            return ("They told you something hard a few messages ago: stay gentle and warm, and on their side. "
                    "No jokes unless they start joking about it; then go easy with them.")
        how = "light"
    asked = bool(feelings.ASKS_FOR.search(str(text or ""))) and not feelings.worry_is_the_question(text)   # "what if they hate me?" asks for nothing else
    line = feelings.note(felt, asked=asked)  # what this feeling needs first
    if line and not line.startswith("Read the room") and (friendcheck.at_risk(text) or friendcheck.worth_asking(text)):
        line = ""  # nobody who might not be safe is ever read as having good news
    if how == "none":
        if tone["mood"] in ("grief", "upset"):
            return line if line.startswith("Read the room") else ("Read the room: " + tone["why"] + ". No jokes, no teasing, no emoji laughs this turn. "
                                                                 "Be warm, plain and present, like a good friend.")
    if line and tone["mood"] not in ("laughing", "serious", "grief", "upset"):
        return line  # good news, pride, relief, missing someone: a friend is glad or gentle first; it isn't a cue for a joke
    if tone["mood"] == "laughing" and how != "none" and not (felt and felt["family"] in feelings.GOOD) and laughed_off(text):
        return LAUGHED_OFF
    if line and tone["mood"] == "laughing" and felt and felt["family"] in feelings.A_LITTLE and not felt["heavy"]:
        return line  # "slightly terrified of this presentation lol": the laugh is nerves
    if line and tone["mood"] == "laughing" and felt and felt["family"] in feelings.GOOD:
        # "BRO I GOT THE JOB 😭😭", "lol i actually passed": the laugh is how glad they are. Ten fresh lines of good news said
        # with a laugh or happy tears were all handed to the brain as "be funny back" (Nov 21, 2026); a friend is glad first,
        # and laughs with them.
        return line + " They're laughing as they tell it: laugh with them."
    if tone.get("dry"):
        return DRY  # however many jokes they like: it went wrong, and a cheer would be the one wrong answer
    if how == "none":
        if tone["mood"] == "serious":
            return "They're being serious: answer straight, no jokes this turn."
        if tone["mood"] == "venting":
            return VENTING
        return ""
    liked = favorite_styles(taste)
    technique = bank.TECHNIQUES.get({"act": "act", "story": "story", "self": "self", "roast": "punch_up", "obs": "observe", "dead": "dry",
                                     "esc": "rhythm", "three": "rhythm"}.get(liked[0] if liked else "", "specific"))
    bits = examples(text, taste, grown and mode != "kids", 3 if how == "full" else 2, rng)
    if mode == "kids":
        bits = [b for b in bits if b["style"] != "roast"]
    lines = ("\n".join(f"- {b['text']}" for b in bits))
    if how == "full":
        lead = (f"They're {'laughing' if tone['mood'] == 'laughing' else 'joking around'}: be funny back. Build on their bit instead of starting a new one, "
                "match their energy and their words" + (" (they're typing casual, so you can too)" if tone["register"] == "casual" else "")
                + ", keep it to a line or two, and don't explain the joke.")
    else:
        lead = "A little humor is welcome if it fits naturally, but the answer comes first. One light touch at most."
    return (lead + " " + (technique or "") + "\nThe flavor of your own sense of humor (yours, original; use the feel, don't recite these unless one fits "
            "perfectly, and never pass off a joke as something a real comedian said):\n" + lines)


def joke(text, told=None, taste=None, grown=False, mode="friend", rng=random):
    """A bit on what they asked about (or anything, in a style they like), one they haven't heard yet. None if nothing fits."""
    m = JOKE_ASK.search(str(text or ""))
    about = (m.group("about") if m and m.group("about") else "") or text
    topics = topics_in(about)[:2]
    pool = _bits(topics or None, grown and mode != "kids")
    if mode == "kids":
        pool = [b for b in pool if b["style"] != "roast" and b["topic"] not in ("dating", "money")]
    fresh = [b for b in pool if b["text"] not in set(told or [])] or pool
    asked_words = {w for w in re.findall(r"[a-z]+", str(about).lower()) if len(w) > 2} - {"joke", "jokes", "about", "tell", "the", "and", "funny", "something", "make"}
    kin = {"mom": "mom|mama|mother|moms", "mama": "mom|mama|mother", "mother": "mom|mama|mother", "dad": "dad|father|dads", "father": "dad|father",
           "grandma": "grandma|grandmother", "boss": "boss|manager", "phone": "phone|text|screen"}
    wanted = "|".join(kin.get(w, re.escape(w)) for w in asked_words)
    if wanted:
        close = [b for b in fresh if re.search(rf"\b(?:{wanted})\b", b["text"], re.I)]
        if close:
            fresh = close  # "a joke about my mom" is about mom, not just family
    liked = favorite_styles(taste)
    favored = [b for b in fresh if b["style"] in liked]
    if favored and rng.random() < 0.6:
        return rng.choice(favored)
    return rng.choice(fresh) if fresh else None


def news_bit(items, used=None, rng=random):
    """The lightest real headline to have fun with: never deaths, violence, disasters, illness, hate, hardship or politics."""
    fair = [i for i in items or [] if i.get("title") and not sensitive(i["title"] + " " + (i.get("snippet") or ""))
            and i.get("topic") in ("culture", "youtube", "viral", "entertainment", "tech", "sports", "music", "top", None)
            and i["title"] not in set(used or [])]
    if not fair:
        return None
    light = [i for i in fair if i.get("topic") in ("culture", "viral", "entertainment", "tech", "sports", "music", "youtube")]
    pick = rng.choice(light or fair)
    return {"item": pick, "reaction": rng.choice(REACTIONS)}


def feedback(text, last_bit=None):
    """'+' when what Luma said landed (they laughed), '-' when it didn't ("that's corny", "be serious"), else None."""
    lowered = str(text or "").lower()
    if FEWER_JOKES.search(lowered):
        return "-"
    if last_bit and (LAUGH.search(lowered) or LANDED.search(lowered)) and len(lowered) <= 80:
        return "+"
    return None


def learn(taste, sign, bit=None):
    """Remember what landed and what didn't: the dial, and which techniques and topics they laugh at."""
    taste = {"dial": 2, "likes": {}, "topics": {}, **(taste or {})}
    if sign == "+":
        if bit:
            taste["likes"][bit.get("style")] = taste["likes"].get(bit.get("style"), 0) + 1
            taste["topics"][bit.get("topic")] = taste["topics"].get(bit.get("topic"), 0) + 1
    elif sign == "-":
        taste["dial"] = max(0, int(taste.get("dial", 2)) - 1)
        if bit:
            taste["likes"][bit.get("style")] = taste["likes"].get(bit.get("style"), 0) - 1
    return taste


def dial_request(text):
    """'be funnier' -> +1, 'less jokes' -> -1, else None."""
    from luma.agent import practice
    if practice.asks(text):
        return None   # "help me be funnier" is about their jokes, not Luma's: it got "Bet, I'll bring the jokes more."
    lowered = str(text or "").lower()
    if MORE_JOKES.search(lowered):
        return 1
    if re.search(r"\b(?:less jokes|fewer jokes|stop (?:joking|with the jokes|being funny|trying to be funny)|no more jokes|tone (?:down )?(?:it|the jokes) down|"
                 r"turn (?:down|off) the (?:jokes|humor|comedy)|be serious)\b", lowered):
        return -1
    return None


ROAST_ASK = re.compile(r"\broast (?:my|me)\b(?: (?P<thing>outfit|fit|clothes|shoes|look|drip|car|room|apartment|place|kitchen|haircut|playlist|cooking|setup|desk))?", re.I)
ROAST_DETAIL = re.compile(r"\b(?:i'?m wearing|i am wearing|wearing|i(?:'ve| have) (?:got )?on|i got on|i'?m rocking|i'?m in|it'?s|i drive|i have)\s+"
                          r"(?P<detail>[^.!?\n;]{3,60})", re.I)
NOT_ROASTED = re.compile(r"\b(?:fat|skinny|weight|body|face|skin|nose|teeth|height|short|tall|bald|acne|ugly|scar\w*|disab\w*|wheelchair|race|religion|"
                         r"accent|pregnan\w*)\b", re.I)
ROASTS_WORN = ["{D}. Bold. Confident. Wrong. I respect it.",
               "{D}? You didn't get dressed, you lost a bet.",
               "{D}. The fashion police are on the way, and they're bringing backup.",
               "I'm looking at {d} and I'm choosing peace. Barely."]
ROASTS = ["{D}. Bold. Confident. Wrong. I respect it.",
          "{D}? That's not a choice, that's a plot twist.",
          "I'm looking at {d} and I'm choosing peace. Barely.",
          "{D}. Somebody had a vision and nobody stopped them."]


def roast(text, told=()):
    """"roast my outfit, i'm wearing crocs with socks": a roast built on the detail they gave, aimed at the choice, never at who
    they are. Asks for the detail when there isn't one; None when it isn't a roast of their stuff."""
    ask = ROAST_ASK.search(str(text or ""))
    if not ask:
        return None
    m = ROAST_DETAIL.search(text[ask.end():]) or ROAST_DETAIL.search(text)
    if not m:
        return f"Describe the {ask['thing']} first. I don't roast without evidence." if ask["thing"] else None
    detail = " ".join(m["detail"].split()).strip(" ,'\"")
    if NOT_ROASTED.search(detail):
        return "I'll roast your choices all day. Not you, though. Give me the outfit, the car, the playlist."
    flip = {"my": "your", "i'm": "you're", "im": "you're", "me": "you", "mine": "yours", "i": "you"}
    detail = re.sub(r"\b(?:my|i'?m|im|me|mine|i)\b", lambda w: flip.get(w.group(0).lower(), w.group(0)), detail, flags=re.I)
    worn = bool(re.search(r"\b(?:wearing|got on|have on|rocking)\b", m.group(0), re.I)) or ask["thing"] in ("outfit", "fit", "clothes", "shoes", "look", "drip")
    pool = ROASTS_WORN if worn else ROASTS
    line = next((t for t in pool if t.format(D=detail[0].upper() + detail[1:], d=detail) not in told), pool[0])
    return line.format(D=detail[0].upper() + detail[1:], d=detail)
