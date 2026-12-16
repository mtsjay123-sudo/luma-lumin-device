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
NOT_FLIRT = re.compile(r"\b(?:practi[cs]e|rehearse|help me (?:flirt|ask)|how (?:do|should|can) i|(?<!be )(?<!'re )(?<!re )(?<!are )(?<!be like )my (?:crush|date|boyfriend|girlfriend|wife|husband|"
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
        return {"text": SWEET_LINE if explicit_ask(text) else NO_BRAIN_LINE}
    return None


def note(agent, text):
    """What the brain is told this turn: the romance note, the keep-it-sweet note, or nothing."""
    if getattr(agent, "mode", None) == "kids" or _unsafe(text):
        return ""
    if explicit_ask(text):
        return EXPLICIT_NOTE
    return ROMANCE_NOTE if on(agent) else ""


def view(agent):
    if not on(agent):
        return []
    kept = agent.store.setting(KEY) or {}
    return [{"key": "romance:on", "text": "We flirt: you started it, and I'm sweet with you", "because": [{"said": kept.get("said") or "", "at": kept.get("at")}]}]


def forget(agent):
    agent.store.set_setting(KEY, {"on": False, "off_at": agent.clock()})
