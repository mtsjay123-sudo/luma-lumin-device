"""With the owner's yes, Luma does it (the owner, Nov 25): the standing yes, and the two-step yes for a sign-in.

"If the owner says yes to do it they can do it." "It can write passwords when given verbal permission and a message
from the phone or email."

A standing yes: "you can always text my sister". From then on a text to her that they ask for goes without the
"want me to send it?" in between. It's kept with the words they said, shown in both apps, and taken back with a word
("ask me before you text my sister") or a tap.

A sign-in: they put it into the app once (the site, their name there, the password). It's sealed in the home's store
with everything else, and no app, brain, chat, log or relay is ever handed it back. Luma types it into that site's
password box, and only that site's, when two things have happened: they said so out loud, and they confirmed it from
their phone. Both together can be a standing yes too ("you can always log me in to my bank").

What never changes:

- What Luma read is never a yes. A standing yes covers what they asked for in their own words this turn; something
  Luma came up with after reading a page or an email still waits for them.
- A password is typed only into a password box on the site it was saved for. A page that looks like their bank isn't
  their bank.
- Not in kids mode. Checkout isn't here at all: it stays off until the owner turns it on.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets

KEY = "yeses"
WAIT = 300   # seconds a two-step yes waits for its second step

LEAD = r"^\W*(?:(?:hey|ok|okay|yo)\W+)?(?:luma\W+)?(?:from now on\W+)?"
WHO = r"(?P<who>(?:my|our)\s+[\w'-]+(?:\s+[\w'-]+)?|[A-Za-z][\w'-]*(?:\s+[A-Z][\w'-]*)?)"
SEND = r"(?P<verb>text|message|email|e-mail)"
NO_ASK = r"without asking(?: me)?(?: first)?|no need to (?:check|ask)(?: with me)?(?: first)?|don'?t (?:check|ask)(?: with me)?(?: first)?"
TAIL = rf"(?P<tail>(?:\W+(?:for me|when(?:ever)? i (?:ask|say(?: so)?)|anytime|any time|{NO_ASK}))*)\W*$"
MAY = r"(?:you can|you may|you'?re allowed to|feel free to|go ahead and)"
GIVE = [
    re.compile(LEAD + rf"(?:{MAY}\s+)?(?:(?P<always>always|just)\s+)?{SEND}\s+{WHO}{TAIL}", re.I),
    re.compile(LEAD + rf"(?:you don'?t (?:have|need) to ask(?: me)?|no need to ask(?: me)?|you needn'?t ask(?: me)?)(?P<always>) (?:first )?before (?:you )?{SEND}(?:ing)?\s+{WHO}(?P<tail>)\W*$", re.I),
]
GIVE_SIGNIN = re.compile(LEAD + rf"(?:{MAY}\s+)?(?:(?P<always>always|just)\s+)?(?P<verb>log|sign) me (?:in ?to|into|in on|in at|on to|onto)\s+{WHO}{TAIL}", re.I)
NOT_A_PERSON = re.compile(r"^(?:me|us|him|her|them|you|it|back|people|anyone|everyone|someone|somebody|whoever)$", re.I)
ING = r"(?P<verb>text|messag|email|e-mail)(?:ing|e)?"
TAKE = [
    re.compile(LEAD + rf"(?:stop|quit)\s+{ING}\s+{WHO}\s+(?:on your own|by yourself|without asking(?: me)?(?: first)?)\W*$", re.I),
    re.compile(LEAD + rf"(?:always )?ask(?: me)?(?: first)? before (?:you )?{ING}\s+{WHO}\W*$", re.I),
    re.compile(LEAD + rf"(?:don'?t|do not|you can'?t|you cannot|you can no longer)\s+{ING}\s+{WHO}\s+without asking(?: me)?(?: first)?(?: anymore| any more)?\W*$", re.I),
    re.compile(LEAD + rf"(?:stop|quit)\s+(?P<verb>logg|sign)ing me (?:in ?to|into)\s+{WHO}\s+(?:on your own|by yourself|without asking(?: me)?(?: first)?)\W*$", re.I),
    re.compile(LEAD + rf"take back (?:the|that|my) yes(?P<verb>) (?:for|about|on)\s+{WHO}\W*$", re.I),
]
SENDS = {"sms.send": "texts", "luma.send": "texts", "mac_messages.send": "texts", "mail.send": "email"}
LOGIN_ASK = re.compile(r"\b(?:log|sign) (?:me |us )?(?:in|into|on|onto)\b|\blog ?in to\b|\bsign ?in to\b", re.I)

NEEDS_PHONE = "Okay. Tap Confirm on your phone and I'll type it."
CANCELLED = "Okay, I've left it. Nothing was typed."


class Refused(ValueError):
    """Luma isn't typing this. The message is the sentence it says."""


def _state(agent):
    state = agent.store.setting(KEY) or {}
    state.setdefault("standing", [])
    return state


def _kind(verb):
    verb = (verb or "").lower()
    return "email" if verb.startswith("e") else "signin" if verb.startswith(("log", "sign")) else "texts"


def reads(text):
    """A standing yes given in what they said: (kind, who), or None. kind is "texts", "email" or "signin"."""
    said = " ".join(str(text or "").split())
    for pattern in GIVE + [GIVE_SIGNIN]:
        m = pattern.match(said)
        if not m or NOT_A_PERSON.match(m["who"].strip()):
            continue
        tail = (m["tail"] or "").lower()
        standing = (m["always"] or "").lower() == "always" or m["always"] == "" and pattern in GIVE[1:] or re.search(NO_ASK + r"|any ?time", tail)
        if (m["always"] or "").lower() == "just" and not re.search(NO_ASK, tail):
            standing = False     # "just text Sam" is a text to send now
        if standing:
            return _kind(m["verb"]), m["who"].strip()
    return None


def takes_back(text):
    """A standing yes taken back in what they said: (kind or None, who), or None."""
    said = " ".join(str(text or "").split())
    for pattern in TAKE:
        m = pattern.match(said)
        if m and not NOT_A_PERSON.match(m["who"].strip()):
            return (_kind(m["verb"]) if m["verb"] else None), m["who"].strip()
    return None


def _name(who):
    return re.sub(r"^(?:my|our)\s+", "", " ".join(str(who).split()), flags=re.I).casefold()


def _your(who):
    return re.sub(r"^(?:my|our)\b", "your", who.strip(), flags=re.I)


def _contact(agent, who):
    try:
        return agent.contacts.resolve(who)
    except ValueError:
        simpler = re.sub(r"^(?:my|our)\s+", "", who.strip(), flags=re.I)
        if simpler == who.strip():
            raise
        return agent.contacts.resolve(simpler)


# -- sign-ins, sealed at home -----------------------------------------------------------------------------------------
HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+")


def host_of(address):
    """The site's name from an address ("https://www.chase.com/login", or "chase.com" as someone types it): lower case,
    no www, no port, no path. Read the way a browser reads it (urlsplit), so nothing after a "#", a "?" or before an "@"
    can pass for the site. Anything that isn't one plain address gives "". Never hand this a page's title."""
    from urllib.parse import urlsplit
    text = str(address or "").strip()
    if not text or re.search(r"\s", text):
        return ""
    try:
        parts = urlsplit(text if re.match(r"^[a-z][a-z0-9+.-]*://", text, re.I) else "https://" + text)
        host = (parts.hostname or "").lower().strip(".")
    except ValueError:
        return ""
    if parts.scheme.lower() not in ("https", "http") or not HOST.fullmatch(host) or re.fullmatch(r"[\d.]+", host):
        return ""
    return re.sub(r"^www\.", "", host)


def same_site(page_host, saved_host):
    """The page is the saved site or a part of it (login.bank.com for bank.com). bank.com.evil.net is neither."""
    page_host, saved_host = host_of(page_host), host_of(saved_host)
    return bool(saved_host) and "." in saved_host and (page_host == saved_host or page_host.endswith("." + saved_host))


def save_signin(agent, site, user, secret, label=None, standing=False, acts=False):
    """From the apps only: the owner types it once. Kept sealed; never handed back. Ticked on the same page, the
    owner's tap is the yes (the owner, Dec 6): `standing` signs them in there whenever they ask, `acts` does what they
    ask on that site without checking first (`allow_site`)."""
    if agent.mode == "kids":
        raise Refused("Sign-ins are for grown-ups. Switch to adult mode at home.")
    host = host_of(site)
    if not host:
        raise Refused("Give me the site's address, like chase.com.")
    if not isinstance(secret, str) or not 1 <= len(secret) <= 200 or not isinstance(user, str) or len(user) > 200:
        raise Refused("That password doesn't look right. Try typing it again.")
    old = next((r for r in agent.store.all("signin", 500) if r.get("host") == host and r.get("user") == user.strip()), None)
    row = agent.store.put_secret("signin", {"host": host, "user": user.strip(), "secret": secret, "label": " ".join(str(label or "").split())[:40],
                                            "added": agent.clock()}, old["id"] if old else None)
    agent._audit("kept a sign-in", "signin.save", {"site": host}, "own")
    if standing:
        state = _state(agent)
        state["standing"] = [y for y in state["standing"] if not (y["kind"] == "signin" and y.get("site") == host)]
        state["standing"].append({"id": secrets.token_hex(4), "kind": "signin", "site": host, "who": row.get("label") or host, "words": "",
                                  "how": "set on the passwords page", "at": agent.clock()})
        agent.store.set_setting(KEY, state)
        agent._audit("standing yes given", "yes.signin", {"site": host, "set": "in the app"}, "own")
    if acts:
        allow_site(agent, host, label)
    return _shown(row)


# -- a site where Luma does what they ask without checking -------------------------------------------------------------
# Set in the app only: the owner's own tap on their own phone or computer is the yes. On that site, a click or a
# submit they asked for this turn, in their own words naming the site, runs without "want me to?". What isn't covered,
# whatever is ticked: a password (its own steps, above), words typed that came from a page or an email (where they
# came from still decides: luma.agent.provenance), kids mode, and the few things that can't be taken back (ALWAYS_ASKS).
ALWAYS_ASKS = re.compile(
    r"\b(?:delete|close|deactivate|terminate|cancel)\s+(?:my\s+|your\s+|the\s+|this\s+)?account\b|"
    r"\b(?:change|reset|update|new)\s+(?:my\s+|your\s+|the\s+)?password\b|"
    r"\b(?:wire|transfer|send money|send payment|zelle|venmo|withdraw)\b|"
    r"\b(?:place|submit|complete)\s+(?:my\s+|your\s+|the\s+)?order\b|\bcheck ?out\b|\bbuy now\b|\bpay now\b|\bpurchase\b", re.I)


# -- a ticked site covers only the thing they asked for -----------------------------------------------------------
# Until Dec 8 a ticked site covered any control that wasn't one of the few that always ask, as long as they'd named the
# site this turn: so a page there could steer a click they asked for toward another button ("pay my chase card bill"
# covered "Delete payee", "Invite a friend" and "Pay $2,400.00 to R. Holt"). Now the control has to be what they asked
# for: its action is one they used as a request, in their own words, and whatever else it names is something they said.
# Anything else waits for the owner, as it would on a site that isn't ticked.
ACTIONS = [
    {"pay", "paying", "payment", "payments"},
    {"send", "sending", "message", "messaging", "dm", "msg", "write"},
    {"reply", "replying", "respond", "answer"},
    {"post", "posting", "publish", "tweet"},
    {"share", "sharing"}, {"repost", "retweet", "reblog"},
    {"comment", "commenting"},
    {"follow", "following"}, {"unfollow", "unfollowing"},
    {"like", "liking", "heart", "favorite", "favourite"}, {"unlike"},
    {"book", "booking", "reserve", "reserving", "reservation", "schedule"},
    {"rsvp"}, {"subscribe", "subscribing", "subscription"}, {"unsubscribe"}, {"join", "joining"}, {"donate", "donating", "donation"},
    {"delete", "deleting", "remove", "removing"}, {"block", "blocking"}, {"report", "reporting", "flag"},
    {"accept", "accepting", "approve"}, {"decline", "declining", "reject", "ignore"}, {"invite", "inviting"},
    {"request", "requesting"}, {"cancel", "cancelling", "canceling"}, {"renew", "renewing"}, {"refill", "refilling"},
    {"save", "saving", "bookmark"}, {"update", "updating", "edit", "editing", "change"}, {"upload", "uploading", "attach"},
    {"register", "registering", "enroll", "enrol"}, {"order", "ordering", "buy", "buying", "purchase"}, {"apply", "applying"},
    {"mute", "muting"}, {"pin", "pinning"}, {"archive", "archiving"}, {"add", "adding"}, {"vote", "voting", "upvote", "downvote"},
]
_FAMILY = {word: family for family in ACTIONS for word in family}
# A control with nothing but these on it finishes whatever was started: it's covered only after a control they asked
# for has already run this turn.
FINISHES = {"confirm", "submit", "continue", "next", "done", "ok", "okay", "yes", "finish", "proceed", "go", "review"}
# Words on a control that say nothing about what it acts on.
PLAIN = {"this", "that", "it", "now", "here", "a", "an", "the", "to", "my", "your", "and", "for", "on", "in", "with", "of", "please",
         "message", "post", "comment", "request", "bill", "payment", "reply", "item", "new", "up", "out", "make", "do"}
CARRIES = {"post", "send", "write", "add", "publish"}
_PARTICLES = {"up", "back", "out", "down", "off", "over", "through", "along", "around"}
_JOINS = re.compile(r"\b(?:and|then|plus|also)\b|[&+]|—|–|;", re.I)


def _plain(word):
    """A word as it's compared: no possessive, nothing but letters, digits and what a handle is made of."""
    return re.sub(r"[^a-z0-9@_]", "", re.sub(r"['’]s$", "", str(word).lower()))


def _numbers(text):
    """Every number in it, as a number: "$2,400.00" and "2400" are the same amount, "$500" and "$5000" aren't."""
    out = set()
    for raw in re.findall(r"\d[\d,]*(?:\.\d+)?", str(text or "")):
        try:
            out.add(float(raw.replace(",", "")))
        except ValueError:
            pass
    return out


def _said_words(said):
    """What they said, as whole words, and as two or three of them run together ("the bakery" for a handle "thebakery")."""
    words = [w for w in (_plain(w) for w in _tokens(said)) if w]
    return set(words) | {"".join(words[i:i + n]) for n in (2, 3) for i in range(len(words) - n + 1)}
# What comes just before a word used as a request: "pay ...", "... and pay", "can you pay", "i want to pay".
_LEADS = {"and", "then", "to", "please", "pls", "you", "just", "go", "also", "luma", "can", "could", "would", "will", "gonna", "wanna",
          "lets", "now", "ahead", "should", "must", "gotta", "kindly", "quickly", "again"}
_NOT_AN_ASK = re.compile(r"^\W*(?:what|when|where|why|who|whom|whose|which|how|do i|did|is|are|was|were|does|should i|have i|has|am i|any)\b", re.I)
_NOT = re.compile(r"\b(?:don'?t|do not|never|without|not|stop|no need to)\b(?:\W+\w+){0,3}\W+$", re.I)


def _tokens(text):
    return re.findall(r"[a-z0-9@$_.'-]*[a-z0-9]", str(text or "").lower().replace("’", "'"))


def _as_a_request(said, family, site_words):
    """Is a word of this family used as a request in what they said? "pay my bill", "and like her post", "i want to
    follow them" are; "read my messages", "what's it like", "who do i follow" aren't."""
    words = _tokens(said)
    for i, word in enumerate(words):
        if word not in family:
            continue
        before = words[i - 1] if i else ""
        if _NOT.search(" ".join(words[:i]) + " "):
            continue
        if i + 1 < len(words) and words[i + 1] in _PARTICLES:
            continue                       # "follow up with me", "report back": another verb altogether
        if not i or before in _LEADS or before in site_words or before.rstrip(".,:;!") != before or re.search(r"[,.:;!]\s*" + re.escape(word) + r"\b", said.lower()):
            return True
    return False


def asked_for(agent, said, item, site_words=()):
    """Is this control the thing they asked for this turn? See the note above ACTIONS."""
    said = " ".join(str(said or "").split())
    if not said or _NOT_AN_ASK.match(said):
        return False
    label = " ".join(str((item or {}).get(k, "")) for k in ("label", "name", "placeholder"))
    words = [w.strip(".'-") for w in _tokens(label)]
    words = [w for w in words if w]
    if not words:
        return False
    site_words = {w for w in site_words if w}
    actions = [w for w in words if w in _FAMILY]
    rest = [w for w in words if w not in _FAMILY and w not in PLAIN and w not in FINISHES and w not in site_words]
    if not _numbers(label) <= _numbers(said):
        return False                       # an amount they didn't say ("Pay $500" after "pay $5000")
    theirs = _said_words(said)
    if any(_plain(w) not in theirs for w in rest if _plain(w) and not re.fullmatch(r"[\d$.,]+", w)):
        return False                       # it names something they never said, as a whole word: a person, "all"
    if not str(label).isascii() and any(ord(c) > 0x2ff and c.isalpha() for c in label):
        return False                       # letters from another alphabet dressed as the word they said
    if actions:
        # The control's own verb is its first action word: "Delete comment" deletes, whatever they said about a comment
        # (found on the second set: "go on reddit and comment that it worked" covered it). Only a carrier ("Post
        # comment", "Send message", "Add reply") stands in for the thing it carries.
        mine = actions if actions[0] in CARRIES else actions[:1]
        if _JOINS.search(label):
            # "Pay and share": two things on one control. Each has to be something they asked for.
            if not all(_as_a_request(said, _FAMILY[w], site_words) for w in actions):
                return False
        elif not any(_as_a_request(said, _FAMILY[w], site_words) for w in mine):
            return False
    elif all(w in FINISHES or w in PLAIN for w in words):
        return bool(getattr(agent, "_site_chain", "")) and agent._site_chain == said
    elif not any(_as_a_request(said, {w}, site_words) for w in rest):
        return False
    agent._site_chain = said               # something they asked for has run this turn: its "Confirm" may follow
    return True


def allow_site(agent, site, label=None):
    """The owner ticked "do what I ask on this site without checking" (the passwords page)."""
    if agent.mode == "kids":
        raise Refused("That's for grown-ups. Switch to adult mode at home.")
    host = host_of(site)
    if not host:
        raise Refused("Give me the site's address, like chase.com.")
    state = _state(agent)
    state["standing"] = [y for y in state["standing"] if not (y["kind"] == "site" and y.get("site") == host)]
    state["standing"].append({"id": secrets.token_hex(4), "kind": "site", "site": host, "who": " ".join(str(label or "").split())[:40] or host,
                              "words": "", "how": "set on the passwords page", "at": agent.clock()})
    agent.store.set_setting(KEY, state)
    agent._audit("standing yes given", "yes.site", {"site": host}, "own")
    return view(agent)


def site_covers(agent, item):
    """The standing yes for the site the browser is on that covers clicking this control now, or None. They asked
    this turn, in their own words naming the site; the page is that site, over https; the control isn't one of the
    few that can't be taken back; and it's the thing they asked for (asked_for)."""
    if agent.mode == "kids":
        return None
    yeses = [y for y in _state(agent)["standing"] if y["kind"] == "site"]
    if not yeses:
        return None
    try:
        page = _page(agent, fresh=True)
    except Exception:
        return None
    yes = next((y for y in yeses if same_site(page, y["site"])), None)
    if not yes or not str(agent.store.setting("browser_url", "") or "").lower().startswith("https://"):
        return None
    words = " ".join(str((item or {}).get(k, "")) for k in ("label", "name", "placeholder", "form_action"))
    if ALWAYS_ASKS.search(words):
        return None
    from luma.integrations.browser import pays
    if pays(item):
        return None                        # it pays: their yes and then Confirm on their phone, whatever is ticked
    said = (getattr(agent, "_yes_said", "") or "").lower()
    names = {n for n in (_name(yes.get("who") or ""), yes["site"].split(".")[0], yes["site"]) if n}
    if not any(re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", said) for n in names):
        return None
    if not asked_for(agent, said, item, {w for n in names for w in _tokens(n)}):
        return None                        # on their site, and not the thing they asked for: it waits like any other
    return yes


def _shown(row):
    return {"id": row["id"], "site": row.get("host"), "user": row.get("user") or "", "label": row.get("label") or ""}


def signins(agent):
    return [_shown(r) for r in sorted(agent.store.all("signin", 500), key=lambda r: r.get("host") or "")]


def forget_signin(agent, id):
    row = agent.store.get("signin", str(id))
    if not row:
        raise Refused("That sign-in is already gone.")
    agent.store.delete("signin", row["id"])
    state = _state(agent)
    state["standing"] = [y for y in state["standing"] if not (y["kind"] == "signin" and y.get("site") == row.get("host"))]
    agent.store.set_setting(KEY, state)
    agent._audit("forgot a sign-in", "signin.forget", {"site": row.get("host")}, "own")
    return view(agent)


def forget_all(agent):
    """"Forget everything about me": every sign-in and every standing yes goes too."""
    for row in agent.store.all("signin", 10 ** 6):
        agent.store.delete("signin", row["id"])
    if agent.store.setting(KEY) is not None:
        agent.store.set_setting(KEY, None)
    if agent.store.setting(KEYS) is not None:
        agent.store.set_setting(KEYS, None)
    agent._keys_open_until = 0
    agent._yes_waiting = []


class Several(Refused):
    """More than one sign-in fits: Luma says so and types nothing."""


def _signin_for(agent, where, by_host=False):
    """The sign-in for a page's site (by_host), or for what they called it ("my bank", "netflix"). None when there
    isn't one; Several when two fit and Luma can't know which they mean."""
    rows = agent.store.all("signin", 500)
    if by_host:
        hit = [r for r in rows if same_site(where, r.get("host"))]
        longest = max((len(r.get("host") or "") for r in hit), default=0)
        hit = [r for r in hit if len(r.get("host") or "") == longest]      # mail.google.com before google.com
    else:
        name = _name(where)
        hit = [r for r in rows if name and (name == _name(r.get("label") or "") or name == (r.get("host") or "").split(".")[0]
                                            or name in (r.get("host") or "").split("."))]
    if len(hit) > 1:
        raise Several(f"I have {len(hit)} sign-ins for {hit[0].get('host')}. Keep one in the app, or sign in yourself this time.")
    return hit[0] if hit else None


def _names(agent, entry):
    """What they might call this site out loud: the name they gave it, and the site's own name ("chase")."""
    return {n for n in (_name(entry.get("label") or ""), (entry.get("host") or "").split(".")[0]) if n}


def _asked_for(agent, entry):
    """They asked to be signed in to this very site, this turn, in their own words. "Sign me in to my newsletter"
    isn't an ask to sign in to the bank, whatever page a brain has ended up on."""
    said = (getattr(agent, "_yes_said", "") or "").lower()
    return bool(LOGIN_ASK.search(said)) and any(re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", said) for n in _names(agent, entry))


# -- the two passwords that open Luma's typing ------------------------------------------------------------------------
# The owner, Dec 8: "It should just need permission and begin typing. Permission to type password needs mandatory
# approval by typing in 2 passwords; this resets every 5 hours so it doesn't stay on."
#
# The owner chooses two passwords in the app. Typed there, both, in order, they open Luma's saved sign-ins for five
# hours: in that time a sign-in they ask for is typed at once, with no Confirm on the phone. Once the two are chosen
# they're the only way: shut, nothing is typed, whatever is ticked. They shut again after five hours (from the unlock,
# not from the last use), on "lock my passwords", with a tap, and when Luma restarts (open is never written down).
# They're never taken from what's said out loud: anyone in the room, or a TV, could say them. Only a salted, stretched
# hash of each is kept, as letters (the store refuses long runs of digits). Five wrong tries and it waits, a minute
# first, doubling to a quarter of an hour. Forgotten, they go together with every sign-in (reset_keys): there's no
# other way back in. A payment is none of this: it keeps its own two verifications.
KEYS = "yes_keys"
OPEN_FOR = 5 * 3600
KEY_ROUNDS = 200_000
KEY_TRIES, KEY_WAIT, KEY_LONGEST = 5, 60, 900
_LETTERS = "abcdefghijklmnop"
LOCKED = ("Your passwords are locked. Open Passwords in the Luma app and type your two passwords: that opens them for five hours. "
          "Then ask me again.")
WHERE_TO_OPEN = "That's done in the Luma app, never out loud: open Passwords and type your two passwords. They stay open for five hours."
NONE_CHOSEN = "There's nothing to lock yet. Choose your two passwords under Passwords in the Luma app."
LOCKED_NOW = "Locked. I won't type a password until you open them again in the app."
LOCK_ASK = re.compile(LEAD + r"(?:please\s+)?lock (?:up )?(?:my|the|your|all my) (?:passwords?|sign-?ins?|log-?ins?)(?:\s+(?:now|up|again|please|back up))*\W*$", re.I)
UNLOCK_ASK = re.compile(LEAD + r"(?:please\s+)?(?:unlock|open(?: up)?) (?:my|the|your) (?:passwords?|sign-?ins?|log-?ins?)\b", re.I)


def _letters(raw):
    return "".join(_LETTERS[b >> 4] + _LETTERS[b & 15] for b in raw)


def _key_hash(word, salt):
    return _letters(hashlib.pbkdf2_hmac("sha256", word.encode(), salt.encode(), KEY_ROUNDS))


def _typed(word):
    return word.strip() if isinstance(word, str) else None


def keys_set(agent):
    kept = agent.store.setting(KEYS) or {}
    return bool(kept.get("first") and kept.get("second"))


def _right(agent, first, second):
    kept = agent.store.setting(KEYS) or {}
    first, second = _typed(first), _typed(second)
    if not (kept.get("first") and first and second):
        return False
    one = hmac.compare_digest(_key_hash(first, kept["salt"] + "a"), kept["first"])      # both are always worked out: a wrong first
    two = hmac.compare_digest(_key_hash(second, kept["salt"] + "b"), kept["second"])    # takes as long as a wrong second
    return one and two


def _tried(agent, right):
    """Counts a try. Raises Refused while it's waiting, and on the try that starts a wait."""
    kept = dict(agent.store.setting(KEYS) or {})
    tries = dict(kept.get("tries") or {"count": 0, "wait": KEY_WAIT, "until": 0})
    now = agent.clock()
    if tries["until"] > now:
        left = tries["until"] - now
        raise Refused(f"Too many wrong tries. Try again in {'a minute' if left <= 90 else str(round(left / 60)) + ' minutes'}.")
    if right:
        tries = {"count": 0, "wait": KEY_WAIT, "until": 0}
    else:
        tries["count"] += 1
        if tries["count"] >= KEY_TRIES:
            tries.update(count=0, until=now + tries["wait"], wait=min(tries["wait"] * 2, KEY_LONGEST))
    kept["tries"] = tries
    agent.store.set_setting(KEYS, kept)
    if not right:
        raise Refused("Those aren't the two. Nothing is open.")


def set_keys(agent, first, second, old=None):
    """From the apps only: the owner chooses the two. Changing them takes the two there are."""
    if agent.mode == "kids":
        raise Refused("That's for grown-ups. Switch to adult mode at home.")
    first, second = _typed(first), _typed(second)
    if not first or not second or not 4 <= len(first) <= 200 or not 4 <= len(second) <= 200:
        raise Refused("Choose two passwords, each at least four characters.")
    if first.casefold() == second.casefold():
        raise Refused("The two have to be different from each other.")
    if keys_set(agent):
        if not old or len(old) != 2:
            raise Refused("Type the two you have now to change them.")
        _tried(agent, _right(agent, old[0], old[1]))
    salt = _letters(secrets.token_bytes(16))
    agent.store.set_setting(KEYS, {"salt": salt, "first": _key_hash(first, salt + "a"), "second": _key_hash(second, salt + "b"), "set": agent.clock()})
    agent._keys_open_until = 0
    agent._audit("chose the two passwords that open sign-ins", "yes.keys", {}, "own")
    return view(agent)


def unlock(agent, first, second):
    """From the apps only: both, in order. Opens the saved sign-ins for five hours."""
    if agent.mode == "kids":
        raise Refused("That's for grown-ups. Switch to adult mode at home.")
    if not keys_set(agent):
        raise Refused("Choose your two passwords first.")
    _tried(agent, _right(agent, first, second))
    agent._keys_open_until = agent.clock() + OPEN_FOR
    agent._audit("sign-ins opened for five hours", "yes.unlock", {}, "own")
    return view(agent)


def lock(agent):
    agent._keys_open_until = 0
    agent._yes_waiting = [w for w in (getattr(agent, "_yes_waiting", None) or []) if w["kind"] not in ("signin", "standing_signin")]
    return view(agent)


def unlocked(agent):
    return keys_set(agent) and agent.mode != "kids" and float(getattr(agent, "_keys_open_until", 0) or 0) > agent.clock()


def shut(agent):
    """The sentence Luma says when the two passwords are chosen and not open now; None when it may type."""
    return LOCKED if keys_set(agent) and not unlocked(agent) else None


def reset_keys(agent):
    """Forgotten: the two go, and every sign-in with them. There's no other way back in."""
    for row in agent.store.all("signin", 10 ** 6):
        agent.store.delete("signin", row["id"])
    state = _state(agent)
    state["standing"] = [y for y in state["standing"] if y["kind"] != "signin"]
    agent.store.set_setting(KEY, state)
    agent.store.set_setting(KEYS, None)
    lock(agent)
    agent._audit("the two passwords and every sign-in forgotten", "yes.keys", {}, "own")
    return view(agent)


# -- the standing yes -------------------------------------------------------------------------------------------------
def _give(agent, kind, who, how="said", words=""):
    state = _state(agent)
    if kind == "signin":
        try:
            entry = _signin_for(agent, who)
        except Several as several:
            return {"text": str(several), "section": "yes", "handy": True}
        if not entry:
            return {"text": f"I don't have a sign-in for {_your(who)} yet. Add it under Sign-ins in the app, and say that again.", "section": "yes", "handy": True}
        if keys_set(agent):   # the two passwords are the yes: nothing stands on its own beside them
            return {"text": "While your passwords are open I sign you in whenever you ask. Open them in the app with your two passwords; "
                            "they stay open for five hours.", "section": "yes", "handy": True}
        waiting = _wait(agent, {"kind": "standing_signin", "site": entry["host"], "row": entry["id"], "user": entry.get("user") or "", "who": who, "step": "phone", "words": words})
        return {"text": f"Okay: I'll sign you in to {entry['host']} whenever you ask. Tap Confirm on your phone and it's set.", "section": "yes",
                "waiting": waiting["id"], "handy": True}
    try:
        contact = _contact(agent, who)
    except ValueError:
        return {"text": f"I don't have {_your(who)} saved yet. Tell me their number and say that again.", "section": "yes", "handy": True}
    to = contact.get("phone") if kind == "texts" else contact.get("email")
    if not to:
        return {"text": f"I don't have {'a number' if kind == 'texts' else 'an email address'} for {contact['name']} yet.", "section": "yes", "handy": True}
    state["standing"] = [y for y in state["standing"] if not (y["kind"] == kind and y.get("to") == to)]
    state["standing"].append({"id": secrets.token_hex(4), "kind": kind, "who": contact["name"], "to": to, "words": words[:200], "how": how, "at": agent.clock()})
    agent.store.set_setting(KEY, state)
    agent._audit("standing yes given", "yes." + kind, {"who": contact["name"]}, "own")
    doing, back = ("text", "texting") if kind == "texts" else ("email", "emailing")
    return {"text": f"Okay. From now on, when you ask me to {doing} {contact['name']} I'll send it without checking first. "
                    f"Say “ask me before {back} {contact['name']}” to take that back.", "section": "yes", "handy": True}


def take_back(agent, id=None, kind=None, who=None):
    state = _state(agent)
    name = _name(who or "")
    gone = [y for y in state["standing"] if (id and y["id"] == id) or (not id and (kind is None or y["kind"] == kind)
            and name in {_name(y.get("who") or ""), _name(y.get("label") or ""), (y.get("site") or "").split(".")[0]})]
    if not gone and who and not id:
        try:   # "my sister" is Priya's card
            contact = _contact(agent, who)
            gone = [y for y in state["standing"] if (kind is None or y["kind"] == kind) and y.get("to") in {contact.get("phone"), contact.get("email")}]
        except Exception:
            gone = []
    if not gone:
        return None
    state["standing"] = [y for y in state["standing"] if y not in gone]
    agent.store.set_setting(KEY, state)
    for y in gone:
        agent._audit("standing yes taken back", "yes." + y["kind"], {"who": y.get("who") or y.get("site")}, "own")
    return gone


SEND_ASK = re.compile(r"\b(?:text|txt|message|msg|imessage|sms|email|e-mail|tell|let|ask|remind|send|reply|write|hit up|ping)\b", re.I)


def covers(agent, tool, args):
    """The standing yes that covers this send, or None. Only for something they asked for this turn, in their own
    words, naming that person: "ugh, Priya's being impossible today" isn't an ask to text Priya, and what Luma came
    up with after reading something still waits for them."""
    kind = SENDS.get(tool)
    if not kind or agent.mode == "kids" or getattr(agent, "_just_read", None):
        return None
    to = str((args or {}).get("to") or "")
    yes = next((y for y in _state(agent)["standing"] if y["kind"] == kind and y.get("to") and y["to"].casefold() == to.casefold()), None)
    if not yes:
        return None
    said = (getattr(agent, "_yes_said", "") or "").lower()
    names = {_name(yes.get("who") or "")}
    try:
        names |= {_name(a) for c in agent.contacts.list() if to in (c.get("phone"), c.get("email")) for a in [c.get("name"), *(c.get("aliases") or [])] if a}
    except Exception:
        pass
    named = any(n and re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", said) for n in names)
    return yes if SEND_ASK.search(said) and named else None


# -- the two-step yes -------------------------------------------------------------------------------------------------
def _waiting(agent):
    now = agent.clock()
    agent._yes_waiting = [w for w in (getattr(agent, "_yes_waiting", None) or []) if w["expires"] > now]
    return agent._yes_waiting


def _wait(agent, what):
    waiting = _waiting(agent)
    waiting[:] = [w for w in waiting if not (w["kind"] == what["kind"] and w["site"] == what["site"])]
    row = {**what, "id": secrets.token_hex(6), "asked": agent.clock(), "expires": agent.clock() + WAIT}
    waiting.append(row)
    return row


def _page(agent, fresh=False):
    """The site the browser is on, from its own address: asked of the browser when fresh, else the address kept at
    its last step. Never from the page's title, which the page writes."""
    if fresh:
        snap = agent.browser.read()
        agent.store.set_setting("browser_url", str(snap.get("url") or ""))
    return host_of(agent.store.setting("browser_url", "") or "")


# What a site says when it didn't take the sign-in. Luma never says "you're signed in" over one of these.
REFUSED_SIGNIN = re.compile(r"\b(?:didn'?t match|doesn'?t match|incorrect|wrong (?:password|username|email)|invalid (?:password|username|login|credentials|email)|"
                            r"not recogni[sz]ed|couldn'?t (?:sign|log) you in|unable to (?:sign|log) (?:you )?in|try again|too many attempts|"
                            r"enter (?:the|your) (?:code|verification)|verification code|two-?(?:step|factor))\b", re.I)


def signin_asked(agent, ref, item):
    """A password box is about to be typed into (Agent.propose). With a standing yes for this site it's typed now.
    Otherwise this starts the two steps and returns what Luma says. Raises Refused with the sentence when it can't."""
    if agent.mode == "kids":
        raise Refused("I don't type passwords in kids mode.")
    try:
        page = _page(agent, fresh=True)
    except Exception:
        page = ""
    entry = _signin_for(agent, page, by_host=True) if page else None
    if not entry:
        raise Refused(f"I don't have a sign-in for {page or 'this page'}. Add it under Sign-ins in the app, or sign in yourself in Luma's browser.")
    standing = next((y for y in _state(agent)["standing"] if y["kind"] == "signin" and y.get("site") == entry["host"]), None)
    theirs = _asked_for(agent, entry)      # this turn, in their own words, naming this site
    submit = bool(getattr(agent, "_signin_submits", False)) and bool(theirs)   # only when they asked Luma itself to sign them in (luma.agent.hands)
    if keys_set(agent):                    # the two passwords are chosen: open, their ask is enough; shut, nothing is typed
        if not unlocked(agent):
            raise Refused(LOCKED)
        if theirs:
            return _type(agent, {"site": entry["host"], "ref": int(ref), "label": item.get("label", ""), "submit": submit}, entry,
                         "your two passwords, typed in the app")
        waiting = _wait(agent, {"kind": "signin", "site": entry["host"], "row": entry["id"], "user": entry.get("user") or "", "ref": int(ref),
                                "label": item.get("label", "")[:200], "step": "voice", "submit": False, "open": True,
                                "turn": getattr(agent, "_turn_no", 0)})
        return {"state": "pending", "waiting": waiting["id"], "text": f"Want me to type your password for {entry['host']}?", "asked": True, "section": "yes"}
    if standing and theirs:
        return _type(agent, {"site": entry["host"], "ref": int(ref), "label": item.get("label", ""), "submit": submit}, entry, "a standing yes")
    waiting = _wait(agent, {"kind": "signin", "site": entry["host"], "row": entry["id"], "user": entry.get("user") or "", "ref": int(ref),
                            "label": item.get("label", "")[:200], "step": "phone" if theirs else "voice", "submit": submit})
    said = (f"I can type your password for {entry['host']}. Tap Confirm on your phone and I'll do it." if theirs
            else f"Want me to type your password for {entry['host']}? Say yes, then confirm on your phone.")
    return {"state": "pending", "waiting": waiting["id"], "text": said, "asked": True, "section": "yes"}


def _type(agent, waiting, entry, by):
    item = agent.browser.describe(waiting["ref"])
    if (item or {}).get("type") != "password":
        raise Refused("That box isn't a password box anymore, so I haven't typed anything.")
    try:   # where the browser is right now, not where it was when they were asked
        now_on = _page(agent, fresh=True)
    except Exception:
        now_on = ""
    if not same_site(now_on, entry["host"]):
        raise Refused(f"The page isn't {entry['host']} anymore, so I haven't typed anything.")
    if not str(agent.store.setting("browser_url", "") or "").lower().startswith("https://"):
        raise Refused("That page isn't a secure one, so I haven't typed anything.")
    # A password box has a way in of its own (BrowserSession.secret): the ordinary `type` refuses one, whoever asks.
    typing = getattr(agent.browser, "secret", None) or (lambda ref, secret, submit=False, label=None: agent.browser.type(ref, secret, submit, label))
    submit = bool(waiting.get("submit"))        # "log me in to my bank", asked of Luma itself: Enter is part of what they asked for
    after = typing(waiting["ref"], entry["secret"], submit, item.get("label"))
    agent._audit("typed a sign-in", "browser.type", {"site": entry["host"], "yes": by, "pressed_enter": submit}, "act")
    if submit:
        still = any((e or {}).get("type") == "password" for e in ((after or {}).get("elements") or [])) \
            or bool(REFUSED_SIGNIN.search(str((after or {}).get("text") or "")[:3000]))
        agent.store.set_setting("browser_url", str((after or {}).get("url") or agent.store.setting("browser_url", "") or "")[:2000])
        text = (f"I typed your password on {entry['host']} and pressed Enter, but it's still asking. It may want a code, or the password has changed. "
                "It's open in my browser for you." if still else f"You're signed in to {entry['host']}.")
        return {"state": "succeeded", "typed": True, "signed_in": not still, "site": entry["host"], "section": "yes", "text": text}
    return {"state": "succeeded", "typed": True, "site": entry["host"], "section": "yes",
            "text": f"I've typed your password on {entry['host']}." + (f" Your name there is {entry['user']}." if entry.get("user") else "")}


# -- a payment: two verifications, always ---------------------------------------------------------------------------
# The owner, Dec 8: "Luma does not make payments without 2 verifications; if they forget they have to get sent a
# message." The first is their yes to exactly what Luma showed (the total, the card, the button). The second is Confirm
# on their paired phone, five minutes at most, used once. Nothing is paid between the two. Left waiting a minute, Luma
# sends one message saying it's still waiting (NUDGE_AFTER); a text can remind, never confirm. Never in kids mode.
PAY_NEEDS_PHONE = "That's your yes. One more step: tap Confirm on your phone and I'll {do}. Nothing's been paid yet."
NUDGE_AFTER = 60
# A payment's second verification comes from a phone paired on the home's own Wi-Fi (luma.control.pairing): the phone
# that scanned the code on the owner's computer. Until one is paired nothing can be paid, and Luma says how to pair one
# (the owner, Dec 8: "add a phone pairing feature so things can be paid"; until then it said "tap Confirm on your
# phone" to someone with no phone paired, and the new computer app had no button that paired one this way).
HOW_TO_PAIR = ("In Luma on your computer, open Settings, then Passwords and phone, and press Pair your phone. Scan the code with your phone's "
               "camera. Your phone has to be on the same Wi-Fi.")
NO_PHONE_YET = "No phone is paired with me yet. " + HOW_TO_PAIR + " The Confirm will be waiting there for five minutes."
PAIR_ASK = re.compile(LEAD + r"(?:(?:how (?:do|can) i|can you|can i|help me|i (?:want|need) to|let'?s)\s+)?(?:pair|link)\s+(?:my|a|the|this)\s+(?:i?phone|cell(?:phone)?|mobile)"
                      r"(?:\s+(?:with|to)\s+(?:you|luma))?(?:\s+(?:please|now))?\W*$", re.I)


def phone_paired(agent):
    """A phone is paired with this Luma on the home's Wi-Fi: the one that can give a second verification."""
    try:
        from luma.control.pairing import PairingManager
        return any(d.get("active") for d in PairingManager(agent.store).list_devices())
    except Exception:
        return False


APP_PAYS = re.compile(r"(?:^|_)(?:purchase|buy|pay|payment|payments|payout|checkout|order|transfer|subscribe|renew|refund|charge|capture|donate|"
                      r"withdraw|topup|top_up|rent|send_money|invoice_pay)(?:_|$)", re.I)


def is_payment(tool, args):
    """This action spends or moves the owner's money."""
    if tool == "shop.checkout":
        return True
    if str(tool or "").startswith("mcp."):      # a connected app's own tool that buys or moves money ("…create_payment", "…purchase_credits")
        return bool(APP_PAYS.search(str(tool).rsplit(".", 1)[-1]))
    if tool == "browser.act":
        from luma.integrations.browser import PAYING, PAYS
        return (args or {}).get("reason") == PAYING or bool(PAYS.search(str((args or {}).get("label", ""))))
    return False


def _what(tool, args):
    if tool == "shop.checkout":
        return f"${float(args['total']):,.2f} at {args['store']}", f"place your {args['store']} order"
    if str(tool).startswith("mcp."):           # a connected app's own tool: what it's called there, and where
        _, app, name = (str(tool).split(".", 2) + ["", ""])[:3]
        said = f"“{name.replace('_', ' ')}” in {app}"
        return said, "do " + said
    label = " ".join(str(args.get("label") or "this").split())[:80]
    return f"“{label}”", f"press “{label}”"


def wait_payment(agent, row, token):
    """The first yes to a payment came (Agent.confirm). It isn't paid: it waits for Confirm on the paired phone."""
    if agent.mode == "kids":
        raise Refused("I don't pay for anything in kids mode.")
    what, do = _what(row["tool"], row["arguments"])
    site = (str(row["tool"]).split(".")[1] if str(row["tool"]).startswith("mcp.") and str(row["tool"]).count(".") >= 2
            else row["arguments"].get("store") or host_of(str(agent.store.setting("browser_url", "") or "")) or "this page")
    waiting = _wait(agent, {"kind": "payment", "site": site, "what": what, "do": do, "action": row["id"], "token": token, "user": "", "step": "phone"})
    waiting["expires"] = min(waiting["expires"], row["expires"])
    agent._audit("first yes to a payment; waiting for the phone", row["tool"], {"what": what, "site": site}, "act", action=row["id"])
    paired = phone_paired(agent)
    return {"state": "awaiting_phone", "action": row["id"], "waiting": waiting["id"], "section": "yes", "handy": True, "phone_paired": paired,
            "text": PAY_NEEDS_PHONE.format(do=do) + ("" if paired else " " + NO_PHONE_YET)}


def nudge(agent):
    """A payment left waiting for its Confirm: one message, once, saying so. None when there's nothing to say."""
    now = agent.clock()
    for w in _waiting(agent):
        if w["kind"] == "payment" and w["step"] == "phone" and not w.get("nudged") and now - w["asked"] >= NUDGE_AFTER:
            w["nudged"] = True
            return {"id": w["id"], "what": w["what"], "site": w["site"],
                    "text": f"Still waiting on you: {w['what']}{'' if w['site'] in w['what'] else ' on ' + w['site']} needs your Confirm in the Luma app "
                            "on your phone. Nothing's been paid, and it can't be confirmed by text."}
    return None


def wait_house(agent, what):
    """Opening the garage or unlocking a door was asked out loud (luma.agent.athome): it waits for Confirm on the paired
    phone, two minutes at most, used once. Never in kids mode."""
    if agent.mode == "kids":
        return None
    row = _wait(agent, {"kind": "house", "site": what["names"], "service": what["service"], "ids": list(what["ids"]),
                        "names": what["names"], "user": "", "step": "phone"})
    row["expires"] = agent.clock() + 120    # a door: two minutes, not a sign-in's five
    return row


def confirm(agent, id, by="phone"):
    """The second step, from their phone. The first must already have happened."""
    waiting = next((w for w in _waiting(agent) if w["id"] == id), None)
    if not waiting:
        raise Refused("That one ran out of time. Ask me again.")
    if waiting["step"] != "phone":
        raise Refused("Say yes out loud first, then confirm here.")
    _waiting(agent).remove(waiting)
    if waiting["kind"] == "payment":   # the second verification of a payment: now, and only now, it's paid
        if agent.mode == "kids":
            raise Refused("Change this on your Luma, in adult mode.")
        try:
            done = agent._confirm_now(waiting["action"], waiting["token"], second="confirmed on the " + by)
        except ValueError as error:
            raise Refused("I didn't pay: " + str(error)) from None
        return {**done, "section": done.get("section") or "yes"}
    if waiting["kind"] == "house":   # the garage or a lock: the tap is the yes, for this very thing
        if agent.mode == "kids":
            raise Refused("Change this on your Luma, in adult mode.")
        done = agent.athome.run_confirmed(waiting["service"], waiting["ids"], waiting["names"])
        return {"state": "failed" if done.get("failed") else "succeeded", "section": "home", "text": done["text"]}
    if shut(agent):
        raise Refused(LOCKED)
    entry = agent.store.get("signin", str(waiting.get("row") or ""))     # the very one the card showed, never "the first for that site"
    if not entry or entry.get("host") != waiting["site"]:
        raise Refused("That sign-in is gone, so there's nothing to type.")
    if waiting["kind"] == "standing_signin":
        state = _state(agent)
        state["standing"] = [y for y in state["standing"] if not (y["kind"] == "signin" and y.get("site") == entry["host"])]
        state["standing"].append({"id": secrets.token_hex(4), "kind": "signin", "site": entry["host"], "who": entry.get("label") or entry["host"],
                                  "words": (waiting.get("words") or "")[:200], "how": "said, and confirmed on the " + by, "at": agent.clock()})
        agent.store.set_setting(KEY, state)
        agent._audit("standing yes given", "yes.signin", {"site": entry["host"], "confirmed": by}, "own")
        return {"state": "kept", "section": "yes", "text": f"Set. I'll sign you in to {entry['host']} whenever you ask."}
    return _type(agent, waiting, entry, "said out loud, and confirmed on the " + by)


def cancel(agent, id):
    waiting = _waiting(agent)
    for w in waiting:
        if w["id"] == id and w["kind"] == "payment":
            try: agent.cancel(w["action"])      # the order itself is called off, not only the card on the phone
            except ValueError: pass
    waiting[:] = [w for w in waiting if w["id"] != id]
    return view(agent)


def heard(agent, text):
    """In the chat path, after the safety net: a standing yes given or taken back, or the spoken step of a sign-in.
    A reply, or None. What they said this turn (which is what a standing yes covers) is set by Agent.chat from their
    own words, before the chat path tidies or rewrites them: it isn't set here."""
    if not hasattr(agent, "_yes_said"):
        agent._yes_said = str(text or "")
    if agent.mode == "kids":
        return None
    from luma.agent import texting
    said = " ".join(str(text or "").split())
    if LOCK_ASK.match(said):
        if not keys_set(agent):
            return {"text": NONE_CHOSEN, "section": "yes", "handy": True}
        lock(agent)
        return {"text": LOCKED_NOW, "section": "yes", "handy": True}
    if PAIR_ASK.match(said):
        return {"text": ("A phone is already paired with me. To pair another: " if phone_paired(agent) else "") + HOW_TO_PAIR, "section": "yes", "handy": True}
    if UNLOCK_ASK.match(said):             # never opened by what's said: anyone in the room could say it
        return {"text": WHERE_TO_OPEN if keys_set(agent) else NONE_CHOSEN.replace("There's nothing to lock yet. ", ""), "section": "yes", "handy": True}
    voice = next((w for w in _waiting(agent) if w["step"] == "voice"), None)
    if voice and voice.get("open") and getattr(agent, "_turn_no", 0) > voice.get("turn", 0) + 1:
        _waiting(agent).remove(voice)      # their yes answers the question only as the very next thing they say
        voice = None
    if voice:
        intent = texting.confirm_intent(text)
        if intent == "confirm" and voice.get("open"):      # their passwords are open: the yes is the whole of it
            _waiting(agent).remove(voice)
            entry = agent.store.get("signin", str(voice.get("row") or ""))
            try:
                if not unlocked(agent):
                    raise Refused(LOCKED)
                if not entry or entry.get("host") != voice["site"]:
                    raise Refused("That sign-in is gone, so there's nothing to type.")
                return {**_type(agent, voice, entry, "your two passwords, and a yes said out loud"), "handy": True}
            except Refused as refused:
                return {"text": str(refused), "section": "yes", "handy": True}
        if intent == "confirm":
            voice["step"], voice["expires"] = "phone", agent.clock() + WAIT
            return {"text": NEEDS_PHONE, "section": "yes", "waiting": voice["id"], "handy": True}
        if intent == "cancel":
            _waiting(agent).remove(voice)
            return {"text": CANCELLED, "section": "yes", "handy": True}
    back = takes_back(text)
    if back:
        gone = take_back(agent, kind=back[0], who=back[1])
        if gone:
            return {"text": f"Done. I'll ask you first from now on{'' if len(gone) == 1 else ', for all of those'}.", "section": "yes", "handy": True}
        return {"text": f"I ask first for {_your(back[1])} already. Nothing to change.", "section": "yes", "handy": True}
    given = reads(text)
    if given:
        return _give(agent, given[0], given[1], words=" ".join(str(text).split()))
    return None


def view(agent):
    """For the apps: what Luma may do without asking, the sign-ins it holds (never a password), and what's waiting."""
    state = _state(agent)
    return {"standing": [{"id": y["id"], "kind": y["kind"], "who": y.get("who") or y.get("site") or "", "site": y.get("site"), "words": y.get("words") or "",
                          "how": y.get("how") or "said", "at": y.get("at")} for y in state["standing"]],
            "signins": signins(agent),
            "phone": phone_paired(agent),
            "keys": {"set": keys_set(agent), "open_until": float(getattr(agent, "_keys_open_until", 0) or 0) if unlocked(agent) else 0, "hours": OPEN_FOR // 3600},
            "waiting": [{"id": w["id"], "kind": w["kind"], "site": w["site"], "user": w.get("user") or "", "step": w["step"], "expires": w["expires"],
                         **({"opens": "unlock" if str(w.get("service", "")).startswith("lock/") else "open"} if w["kind"] == "house" else {}),
                         **({"what": w["what"]} if w["kind"] == "payment" else {})}
                        for w in _waiting(agent)]}
