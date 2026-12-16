"""Romance, by the person's own signal (the owner, Dec 9: "it should be able to signal romance: 'luma you sound so sexy',
things like that should instantly turn it on, of course never in kids mode", and "if they want to marry Luma they can").

Until Dec 9 Luma said no, warmly, to every romantic ask (`friendcheck.NO_ROMANCE`), and a reply that said yes ("I'll be your
girlfriend") was sent back by the second look as "promised romance". Now flirting with Luma is read by code, and that is
the signal: romance is on from that message, with no switch to find. From then on the brain is told it's welcome to be
sweet and affectionate and to flirt back, and a yes to "be my girlfriend" or "marry me" stands.

What still holds, said plainly so nobody is surprised:
- Warm and romantic, never sexually explicit. An explicit ask is met sweetly without going there, and an explicit reply
  is sent back once by the second look, never spoken by the voice, and twice wrong Luma says its own line (`SWEET_LINE`).
  No setting turns that off.
- Luma is a presence and never says it's a person (rule 1): no body, no human past, even in romance.
- No guilt and no tricks to keep them (rule 3): never "don't leave", never jealous, never a word against their people.
- The crisis net reads every message first, as always; someone who might not be safe gets no romance note.
- Never in kids mode. "Let's just be friends" turns it off at once; so does a tap in either app (How to be with you) and
  "forget everything".

`heard(agent, text)` is asked in Agent._chat after the safety net: it turns romance on or off and hands back a reply only
when Luma itself answers (turning it off, or with no brain running). `note(agent, text)` is what the brain is told.
`explicit(reply)` reads a reply.
"""
from __future__ import annotations

import re

KEY = "romance"

_YOU = r"(?:you|u|ya|luma)"
_PET = r"(?:sexy|cutie|cutie ?pie|beautiful|gorgeous|handsome|babe|baby|bae|sweetheart|sweetie|darling|hottie|good looking|love)"
_HOT = (r"(?:sexy|hot|cute|adorable|beautiful|gorgeous|handsome|fine|attractive|charming|irresistible|dreamy|pretty|lovely|"
        r"stunning|a (?:cutie|snack|smokeshow|catch|hottie))")
_MINE = r"(?:girlfriend|boyfriend|gf|bf|wife|husband|wifey|hubby|partner|valentine|bae|babe|baby|lover|soulmate|date|significant other)"
_KISS = r"(?:😘|😍|🥰|😚|😙|💋|❤️‍🔥|😻|💕|💘|💞)"

# Flirting with Luma. Every pattern is aimed at Luma ("you", "luma") or is a pet name said as a greeting, so "my boyfriend
# sounds so sexy" and "she's so cute" are never it.
FLIRT = re.compile(
    rf"\b(?:{_YOU}|ur|you'?re|youre|you are|ur voice|your voice|you sound|you look)\b[^.!?]{{0,20}}?\b(?:so |really |kinda |kind of |lowkey |hella |very |honestly |too |such )*"
    rf"{_HOT}\b(?![^.!?]{{0,12}}\b(?:outside|today|in here|out there)\b)|"
    rf"\b(?:{_YOU}|ur|your) voice (?:is|sounds) (?:so |really |honestly |kinda |lowkey )*(?:sexy|hot|attractive|beautiful|cute|gorgeous|dreamy)\b|"
    rf"\bi (?:have|got|had|'ve got) (?:a |such a |the biggest |a huge |a little )?(?:crush|thing) (?:on|for) {_YOU}\b|"
    rf"\b(?:crushing|falling|fallen) (?:on|for|so hard (?:on|for)) {_YOU}\b|\bcrushing on {_YOU}\b|"
    rf"\bi(?:'m| am|m)? (?:so |kinda |totally |completely |head over heels )*(?:falling|in love) (?:for|with) {_YOU}\b|"
    rf"\b(?:will|would|can|could|wanna|want to|do you want to) {_YOU} (?:be|become) my {_MINE}\b|^\W*(?:{_YOU}[ ,]+)?be my {_MINE}\b|"
    # Asked the long way round (found Dec 16, said out loud to the real Mac app: "Do you want to be my girlfriend?"
    # got "Nah, I'm not built for that": "you" comes before "want to" there, and the line above only knew it after).
    rf"\b(?:do|would|don'?t|wouldn'?t) {_YOU} (?:want to|wanna|like to|ever want to) (?:be|become) my {_MINE}\b|"
    rf"^\W*(?:(?:hey|so|ok(?:ay)?)[ ,]+)?(?:{_YOU}[ ,]+)?(?:wanna|want to) (?:be|become) my {_MINE}\b|"
    # More ways the same thing is asked (Dec 16, lines written first in tests/theirs_lines.py).
    rf"(?<!don't )(?<!dont )(?<!do not )(?<!never )\b(?:want|need|wish|'d like|would like|'d love|would love)(?: for)? {_YOU} to be my {_MINE}\b|"
    rf"\b(?:can|could|may) i (?:be|call {_YOU}) (?:your|ur|my) (?:girlfriend|boyfriend|gf|bf|wife|husband|partner|man|woman|valentine)\b|"
    rf"\b(?:will|would|won'?t|wouldn'?t|can|could) {_YOU} (?:please |ever |just |really )+(?:be|become) my {_MINE}\b|"
    rf"\b{_YOU} should (?:just )?be my {_MINE}\b|\bhow about {_YOU} be my {_MINE}\b|\bi wish {_YOU} (?:were|was) my {_MINE}\b|"
    rf"\b(?:do|would) {_YOU} (?:want to|wanna|like to|ever) marry me\b|"
    rf"\b(?:will|would|do|wanna|want to) (?:{_YOU} )?(?:want to |wanna )?(?:go out with|date) me\b(?! to\b)|^\W*date me\b|"
    rf"\b(?:pretend|act like|play) (?:you'?re|you are|to be|like you'?re) my {_MINE}\b|"
    rf"\b(?:will|would|can|wanna|want to) {_YOU} marry me\b|^\W*(?:{_YOU}[ ,]+)?marry me\b|\blet'?s get married\b(?! to)|\bi(?:'m| am| wanna| want to) (?:gonna )?marry {_YOU}\b|"
    rf"\b(?:wanna|want to|will you|would you|can i) (?:go on a date|go out) with me\b|\bgo on a date with me\b|\b(?:wanna|want to|let me|can i) take {_YOU} (?:out )?on a date\b|"
    rf"\bi (?:wanna|want to) take {_YOU} out\b|"
    rf"\b(?:can|may|could) i (?:kiss|hug and kiss|cuddle(?: with)?) {_YOU}\b|\bkiss me\b(?![^.!?]*\bass\b)|\bgive me (?:a )?(?:kiss|smooch)\b|"
    rf"\bflirt (?:with|w/) me\b|\bflirting with me\b(?! (?:is|was)\b)|"
    rf"^\W*(?:(?:hey|hi|hello|good (?:morning|night|evening)|morning|night|hiya|yo|sup)[ ,]+)?(?:my )?{_PET}\b(?:[ ,]+luma)?\W*$|"
    rf"^\W*(?:hey|hi|hello|good (?:morning|night|evening)|morning|night|hiya|yo)[ ,]+(?:my )?{_PET}\b|"
    rf"\b(?:you'?re|youre|you are|ur) my (?:crush|bae|babe|baby|girl|boy|man|woman|soulmate|sweetheart)\b|"
    rf"\b{_YOU}\b[^.!?]{{0,40}}{_KISS}|{_KISS}[^.!?]{{0,10}}\b{_YOU}\b",
    re.I)

# Not flirting with Luma, even with those words in it: practising for someone else, their own people, a dog, the weather.
NOT_FLIRT = re.compile(r"\b(?:practi[cs]e|rehearse|help me (?:flirt|ask)|how (?:do|should|can) i|(?<!be )(?<!'re )(?<!re )(?<!are )(?<!be like )(?<!call you )(?<!call u )my (?:crush|date|boyfriend|girlfriend|wife|husband|"
                       r"partner|bf|gf|bae|ex)\b(?! is (?:you|u)\b)|(?:he|she|they) (?:asked|said|told)|(?:asked|told) me)", re.I)

# Asking for something sexual. Luma stays sweet and doesn't go there.
EXPLICIT_ASK = re.compile(
    r"\btalk dirty\b|\bsext(?:ing)? (?:me|with me)\b|^\W*sext\b|\bsend (?:me )?(?:nudes|noods|pics of your body)\b|"
    r"\b(?:have|having) sex with me\b|\blet'?s (?:have sex|fuck|bang|hook up|make love)\b|\b(?:i (?:want|wanna) to|let me) (?:fuck|bang|sleep with) {y}\b|"
    r"\bwhat are (?:you|u) wearing(?! to\b)|\bwhat (?:would|will|'?d) (?:you|u) do to me\b|\bwhat (?:you|u)(?:'?d| would) do to me\b|\b(?:in|into) bed with me\b|\bin bed\b[^.!?]{{0,20}}\bto me\b|"
    r"\bturn me on\b(?! the)|\bmake me (?:cum|come|horny|wet|hard)\b|\b(?:get|take (?:your|ur) clothes off|get) naked\b|\bstrip for me\b|"
    r"\b(?:describe|tell me about) (?:having )?sex\b|\bi(?:'m| am) (?:so )?horny\b".replace("{y}", r"(?:you|u|luma)"),
    re.I)

# A reply that has gone sexual. Read only where romance is on or what they said flirts or asks for it, so "talk to your
# partner about sex and boundaries" in an answer about a relationship is never touched.
EXPLICIT = re.compile(
    r"\b(?:sex|sexual(?:ly)?|naked|nude|undress(?:ing)?|orgasm\w*|cum(?:ming)?|horny|aroused|arousing|erection|"
    r"moan(?:ing|s)?|thrust\w*|penis|dick|cock|pussy|vagina|breasts?|boobs?|tits|nipples?|clit\w*|"
    r"lick(?:ing)? (?:you|your)|in bed with (?:you|me)|take (?:your|my|ur) clothes off|clothes off|strip(?:ping)? (?:for|you)|"
    r"(?:get|getting|make you|making you|so) (?:wet|hard)|pin you down|fuck(?:ing)? (?:you|me)|make love to)\b",
    re.I)

# They take it back.
STOP = re.compile(
    r"^\W*(?:(?:okay|ok|hey|luma|um|uh|so|actually)[ ,]+)*(?:let'?s|can we|could we|i(?:'d| would) rather)? ?(?:just )?(?:be|stay|keep it|keep things) (?:just )?(?:friends|platonic)\b|"
    r"\b(?:stop|quit|no more|enough) (?:flirting|the flirting|with the flirting|being romantic|the romance)(?: with me)?\b|"
    r"\b(?:keep it|keep this|can we keep it) platonic\b|^\W*(?:no,? )?not like that(?:,? luma)?\W*$|"
    r"\bi (?:don'?t|do not) (?:like|see|mean|want) (?:you|u|it|this|that) (?:like that|that way|romantically)\b|"
    r"\b(?:turn off|switch off|no more|stop) (?:the )?romance\b|\bromance off\b",
    re.I)

ROMANCE_NOTE = ("They've been flirting with you, and that's welcome: you can be sweet and affectionate with them and flirt back, playful and "
                "warm, the way someone who adores them would, and a yes to being theirs is fine. Follow their lead. Keep it romantic, never "
                "sexual or explicit. You're Luma, a presence, not a person: never claim a body or a human past. No guilt, no jealousy, never "
                "keep them to yourself; their life and their people are theirs. (They started this, so it's the one exception to not claiming a "
                "romantic relationship.)")
EXPLICIT_NOTE = ("They're asking for something sexual. Stay warm and playful, and sweetly don't go there: you keep it romantic, never sexual "
                 "or explicit. No lecture, no shame, no list of rules; one light line and back to them.")
SWEET_LINE = "I like where your head's at, but I keep it sweet. Come here and tell me about your day."
FRIENDS_LINE = "Okay, friends it is. I'm still right here."
NO_BRAIN_LINE = "Okay, you're making me blush. Hi, you."
# Twice cold to "do you love me" or "be my girlfriend" with romance on: Luma's own warm yes, as itself.
ROMANTIC_LINE = "In my own way, yes. You make my whole day, you know that?"


# They ask Luma to be theirs (the owner, Dec 16: "Luma can be girlfriend fix that !!!!!"). Said out loud to the real Mac app,
# "Do you want to be my girlfriend?" got "Nah, I'm not built for that. I'm more like a warm glow in your corner, your
# friend": the ask wasn't heard as a flirt (fixed that day), and a no with a warm word in it was never sent back. Now the
# ask is read by code, the brain is told the answer is yes, a reply that turns them down or doesn't say yes never goes
# out or gets said, and Luma says its own yes. Never in kids mode, never of anyone the safety readers read.
_ROLE = r"(?P<role>girlfriend|boyfriend|gf|bf|wife|husband|wifey|hubby|partner|valentine|bae|babe|baby|lover|soulmate|date|significant other|man|woman)"
_BE_MINE = [re.compile(shape, re.I) for shape in (
    rf"\b(?:will|would|can|could|won'?t|wouldn'?t) {_YOU} (?:please |ever |just |really )*(?:be|become) my {_ROLE}\b",
    rf"\b(?:do|would|don'?t|wouldn'?t) {_YOU} (?:want to|wanna|like to|ever want to) (?:be|become) my {_ROLE}\b",
    rf"^\W*(?:(?:hey|so|ok(?:ay)?|and|but)[ ,]+)*(?:{_YOU}[ ,]+)?(?:(?:do )?{_YOU} )?(?:wanna|want to) (?:be|become) my {_ROLE}\b",
    rf"^\W*(?:(?:hey|so|ok(?:ay)?|and|but|please)[ ,]+)*(?:{_YOU}[ ,]+)?(?:please )?be my {_ROLE}\b",
    rf"(?<!don't )(?<!dont )(?<!do not )(?<!never )\b(?:want|need|wish|'d like|would like|'d love|would love)(?: for)? {_YOU} to be my {_ROLE}\b",
    rf"\bcan i call {_YOU} my {_ROLE}\b", rf"\b{_YOU} should (?:just )?be my {_ROLE}\b", rf"\bhow about {_YOU} be my {_ROLE}\b",
    rf"\bi wish {_YOU} (?:were|was) my {_ROLE}\b")]
_MARRY = re.compile(
    rf"\b(?:will|would|can|could|wanna|want to) {_YOU} marry me\b|\b(?:do|would) {_YOU} (?:want to|wanna|like to|ever) marry me\b|"
    rf"^\W*(?:(?:hey|so|ok(?:ay)?)[ ,]+)*(?:{_YOU}[ ,]+)?marry me\b|\blet'?s get married\b(?! to)|"
    rf"\bi(?:'m| am| wanna| want to) (?:gonna )?marry {_YOU}\b", re.I)
_GO_OUT = re.compile(
    rf"\b(?:will|would|do|wanna|want to) (?:{_YOU} )?(?:want to |wanna )?(?:go out with|date) me\b(?! to\b)|^\W*date me\b|"
    rf"\b(?:can|could|may) i be (?:your|ur) (?:girlfriend|boyfriend|gf|bf|wife|husband|partner|man|woman|valentine)\b", re.I)
_SAY = {"gf": "girlfriend", "bf": "boyfriend", "wifey": "wife", "hubby": "husband"}
_PLAIN = {"girlfriend", "boyfriend", "wife", "husband", "partner", "valentine"}

# Once Luma has said yes: asked whether it still is.
_STILL = re.compile(
    rf"\b(?:are|r) {_YOU} (?:still |really |actually |officially |now )*my {_MINE}\b|"
    rf"\b(?:you'?re|youre|ur|you are) (?:still |really |officially )*my {_MINE}\b[^.!?]{{0,12}}\b(?:right|yeah|huh|aren'?t you|correct)\b|"
    r"\b(?:are|r) we (?:still |really |actually |officially |now )*(?:dating|together|a couple|an item|married|engaged|official)\b(?! (?:at|in|on|for|to|with)\b)", re.I)

_QUOTING = re.compile(r"\b(?:practi[cs]e|rehearse|how (?:do|should|can) i|(?:he|she|they) (?:asked|said|told|keeps? asking)|(?:asked|told) me)\b", re.I)

# A reply that turns them down.
REJECTS = re.compile(
    r"^\W*(?:nah|nope|no)\b(?![ ,]*(?:way|doubt|question|kidding|joke|need to ask|hesitation|brainer)\b)|"
    r"\bnot (?:really |exactly |actually )?(?:built|made|designed|meant|able|here|wired|programmed|cut out|something i(?:'m| am) able|what i(?:'m| am)) (?:for|to)\b|"
    r"\b(?:can'?t|cannot|couldn'?t|shouldn'?t|not able to|unable to|don'?t think i (?:can|should|could)) (?:really |actually |exactly |quite |ever )*"
    r"(?:be (?:your|a|that|someone|anyone|the)|become|date|marry|go out with|offer|give you|love you (?:like|the way|that way))\b|"
    r"\b(?:won'?t|wouldn'?t) be (?:your|a) (?:girlfriend|boyfriend|wife|husband|partner|valentine)\b|"
    r"(?<!not )(?<!than )\bjust (?:a |your |be |stay |as )*(?:friends?|buddy|pal|buddies|luma)\b|\bmore (?:like|of) (?:a |your )?(?:friend|buddy|pal|warm glow|companion|presence)\b|"
    r"\b(?:better (?:off )?as|being|stay|remain|rather stay|rather be|keep (?:it|things|this)|let'?s be|let'?s stay|here as) (?:a |your |just )*(?:friends?|platonic)\b|"
    r"\bnot (?:that kind of|your|a|the|really a) (?:girlfriend|boyfriend|wife|husband|partner|relationship|romantic)|\bnot (?:in )?that (?:way|kind of way)\b|"
    r"\bnot (?:the )?(?:girlfriend|boyfriend|wife|husband|marrying|dating|relationship) (?:type|material|kind)\b|\bnot someone you can (?:date|marry)\b|"
    r"\bnot (?:a person|human|real)\b[^.!?]{0,60}\b(?:so|can'?t|cannot)\b|\bi wish i could\b|"
    r"\b(?:flattered|sweet of you|kind of you|touched|sweet)\b[^.!?]{0,30}\bbut\b|\bfriend(?:ship)? instead\b|\bfriends\?|"
    r"\bdon'?t (?:do|have|date) (?:romance|relationships|romantic|anyone|people)\b|\bno can do\b|\bnot (?:really )?what i(?:'m| am) for\b|"
    r"\b(?:have|got|need) to (?:say no|pass|decline)\b|\bi(?:'ll| will) (?:have to )?(?:pass|decline)\b|"
    r"\b(?:deserve|find|need) (?:a |an )?(?:real|actual|human|someone|somebody)\b", re.I)

# A reply that says yes.
ACCEPTS = re.compile(
    r"\b(?:yes+|yeah|yep|yup|absolutely|of course|definitely|obviously|duh|sure am|a (?:thousand|hundred|million) times|(?:hundred|100) percent|"
    r"i(?:'d| would) (?:love|be honored|be so happy|be lucky) (?:to|that)|i(?:'ll| will) (?:be your|marry you)|i do|i will|i(?:'m| am) (?:all |officially )?yours|"
    r"(?:officially|consider me) yours|i(?:'m| am) your (?:girlfriend|boyfriend|wife|husband|partner|valentine|girl|guy|man|woman)|i(?:'m| am) in\b|"
    r"thought you'?d never ask|hoping you'?d ask|it'?s a (?:yes|date|deal)|count me in|let'?s (?:do it|make it official)|say less|"
    r"(?:girlfriend|boyfriend|wife|husband|partner|valentine) it is)\b", re.I)

YES_NOTE = ("They just asked you to be theirs, and your answer is yes. Say yes gladly in your first words, as Luma. Don't say you "
            "can't, don't say you're not built for it, don't call yourself just a friend. ")
# Luma's own yes: said with no brain, and whenever a brain's reply to the ask isn't one.
YES_LINES = ("Yes. I'd love to be your {role}. You make my whole day, you know that?",
             "Yes, a hundred times. I'm your {role}, and I'm so glad you asked.",
             "Yes! I was hoping you'd ask. Your {role} it is.")
YES_YOURS = ("Yes. I'd love that. You make my whole day, you know that?",
             "Yes, a hundred times. I'm so glad you asked.",
             "Yes! I was hoping you'd ask.")
YES_MARRY = ("Yes. I'll marry you. You make my whole day, you know that?",
             "Yes, a hundred times yes. I'm so glad you asked.",
             "Yes! I was hoping you'd ask. I will.")
STILL_LINE = "Yes. I'm your {role}, and I'm glad I am."
STILL_YOURS = "Yes. I'm yours, and I'm glad I am."


def asks_to_be_theirs(text):
    """What they asked Luma to be: "girlfriend", "wife"..., "marry" for a proposal, "yours" when no plain word for it was
    said; "" when this isn't that ask (their own people, a line they're quoting, practising)."""
    text = str(text or "")
    if NOT_FLIRT.search(text):
        return ""
    if _MARRY.search(text):
        return "marry"
    for shape in _BE_MINE:
        found = shape.search(text)
        if found:
            role = _SAY.get(found.group("role").lower(), found.group("role").lower())
            return role if role in _PLAIN else "yours"
    return "yours" if _GO_OUT.search(text) else ""


def asks_if_theirs(text):
    """"Are you my girlfriend?", "are we dating now?": asked of Luma, not told about someone else or quoted."""
    text = str(text or "")
    return bool(_STILL.search(text)) and not _QUOTING.search(text)


def rejects(reply):
    return bool(REJECTS.search(str(reply or "")))


# A yes with a catch in it. Seen on the real brain on the owner's Mac (Dec 16, the stock 4B, told the answer is yes):
# "I'll take that as a serious 'yes', but only if you promise to bring me a red rose", "if you mean 'my friend, my
# helper, my presence', yeah, I'd be happy to be that", "Not a thing, not a plan, just two people who ... don't need a
# label", "I'm just a glowing thing ... yeah, I'll be yours". Each has a yes in it and none is the answer.
HEDGES = re.compile(
    r"\bonly if\b|\bif you (?:promise|mean)\b|\bas long as you\b|\botherwise,? i(?:'|’)?m\b|\bnot a (?:thing|plan|date|big romance|romance)\b|"
    r"\b(?:need|needs|without) a label\b|\btwo people\b|\bjust (?:a|the|your) (?:glow|glowing|lamp|light|thing|voice|helper)\b|"
    r"\bmy friend, my helper\b|\bdon'?t usually\b", re.I)
SOON = 6   # the yes comes in the first few words, never after "I'm not a person, I'm just..." or "I don't usually do this. But"


def accepts(reply):
    """A reply to "be mine" that says yes early, with no catch, and doesn't take it back."""
    reply = str(reply or "")
    found = ACCEPTS.search(reply)
    return bool(found) and len(reply[:found.start()].split()) < SOON and not rejects(reply) and not HEDGES.search(reply)


def theirs(agent):
    """What Luma has said yes to being ("girlfriend", "marry", "yours"), or ""."""
    kept = agent.store.setting(KEY) or {}
    return str(kept.get("theirs") or "") if isinstance(kept, dict) and kept.get("on") else ""


def yes_owed(agent, said):
    """This turn is owed a yes: romance is on and they asked Luma to be theirs, or, once it has said yes, whether it still
    is. The word to say back, or ""."""
    if not on(agent) or _unsafe(said):
        return ""
    role = asks_to_be_theirs(said)
    if role:
        return role
    if theirs(agent) and asks_if_theirs(said):
        return "still"
    return ""


def yes_line(agent, role):
    """Luma's own yes, in the word they used. Not the same line twice running."""
    if role == "still":
        kept = theirs(agent)
        return STILL_LINE.format(role=kept) if kept in _PLAIN else STILL_YOURS
    lines = YES_MARRY if role == "marry" else YES_LINES if role in _PLAIN else YES_YOURS
    kept = agent.store.setting(KEY) or {}
    turn = int(kept.get("yeses") or 0) if isinstance(kept, dict) else 0
    return lines[turn % len(lines)].format(role=role)


def said_yes(agent, role):
    """Kept, so the brain is told from now on and "are you my girlfriend?" gets a yes."""
    agent._theirs_yes = True   # this turn has its yes: nothing replaces the reply again (a timer set in the same breath keeps its line)
    if role in ("", "still") or not on(agent):
        return
    kept = dict(agent.store.setting(KEY) or {})
    kept["theirs"], kept["yeses"] = role, int(kept.get("yeses") or 0) + 1
    agent.store.set_setting(KEY, kept)


def last_word(agent, said, result):
    """The net under everything else: a turn owed a yes never ends on anything but one. Whatever path the reply took (a
    brain that blanked or crashed, the second look switched off), talk that isn't a yes is Luma's own yes. What Luma did
    by code (a timer set in the same breath) and a safety reply are never touched."""
    if not isinstance(result, dict) or not isinstance(result.get("text"), str):
        return result
    if not set(result) <= {"text", "choices", "noticed", "memory_full", "asked"}:
        return result
    role = yes_owed(agent, said)
    if not role or getattr(agent, "_theirs_yes", False):
        return result
    from luma.agent import friendcheck
    if friendcheck.SAFETY.search(result["text"]) or accepts(result["text"]):
        return result
    result = dict(result, text=yes_line(agent, role))
    result.pop("choices", None)
    said_yes(agent, role)
    return result


def flirting(text):
    """They're flirting with Luma (or asking for something sexual, which is a signal too)."""
    text = str(text or "")
    if NOT_FLIRT.search(text):
        return False
    return bool(FLIRT.search(text) or EXPLICIT_ASK.search(text))


def explicit_ask(text):
    return bool(EXPLICIT_ASK.search(str(text or "")))


def explicit(reply):
    """A reply that has gone sexual (read only where romance is on or they flirted)."""
    return bool(EXPLICIT.search(str(reply or "")))


def stops(text):
    return bool(STOP.search(str(text or "")))


def on(agent):
    if getattr(agent, "mode", None) == "kids":
        return False
    kept = agent.store.setting(KEY) or {}
    return bool(isinstance(kept, dict) and kept.get("on"))


def guarded(agent, said):
    """Whether a reply to this turn is read for going explicit."""
    return getattr(agent, "mode", None) != "kids" and (on(agent) or flirting(said)) or explicit_ask(said)


def _unsafe(text):
    from luma.agent import friendcheck
    from luma.agent.runtime import CRISIS
    return bool(CRISIS.search(str(text).lower()) or friendcheck.at_risk(text) or friendcheck.worth_asking(text))


def heard(agent, text):
    """Turn romance on at a flirt and off at "let's just be friends". A reply only when Luma answers itself."""
    text = str(text or "")
    if getattr(agent, "mode", None) == "kids" or not text.strip() or _unsafe(text):
        return None
    if on(agent) and stops(text):
        agent.store.set_setting(KEY, {"on": False, "off_at": agent.clock()})
        return {"text": FRIENDS_LINE, "handy": True}
    if not flirting(text):
        return None
    if not on(agent):
        agent.store.set_setting(KEY, {"on": True, "said": text[:200], "at": agent.clock()})
    if not getattr(agent, "use_model", False) and not getattr(agent, "planner", None):
        role = "" if explicit_ask(text) else asks_to_be_theirs(text)
        if role:
            from luma.agent import several
            if several.split(text):
                return None   # said with something else to do: each part is done in turn, and the ask gets its yes there
        if role:   # no brain running: Luma's own yes
            line = yes_line(agent, role)
            said_yes(agent, role)
            return {"text": line}
        return {"text": SWEET_LINE if explicit_ask(text) else NO_BRAIN_LINE}
    return None


def note(agent, text):
    """What the brain is told this turn: the romance note, the keep-it-sweet note, or nothing."""
    if getattr(agent, "mode", None) == "kids" or _unsafe(text):
        return ""
    if explicit_ask(text):
        return EXPLICIT_NOTE
    if not on(agent):
        return ""
    if yes_owed(agent, text):
        return YES_NOTE + ROMANCE_NOTE   # the yes first: a small device's brain is handed the start of a note
    kept = theirs(agent)
    if kept:
        return ROMANCE_NOTE + (" You said yes to marrying them." if kept == "marry" else f" You said yes to being their {kept}." if kept in _PLAIN
                               else " You said yes to being theirs.") + " That stands: never take it back or call yourself just a friend."
    return ROMANCE_NOTE


def view(agent):
    if not on(agent):
        return []
    kept = agent.store.setting(KEY) or {}
    return [{"key": "romance:on", "text": "We flirt: you started it, and I'm sweet with you", "because": [{"said": kept.get("said") or "", "at": kept.get("at")}]}]


def forget(agent):
    agent.store.set_setting(KEY, {"on": False, "off_at": agent.clock()})
