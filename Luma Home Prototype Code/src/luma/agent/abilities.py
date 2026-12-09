"""What Luma can really do, said from what's actually set up on this computer.

A small model asked "do you have a connector for news?" or "can you schedule
emails?" tends to say no. These answers come from Luma's real abilities and
connections instead, so it never denies something it can do, and never claims
something that isn't connected yet.
"""
from __future__ import annotations

import re

ASKS_ALL = re.compile(
    r"\bwhat (?:all |else |exactly |even )?(?:(?:can|could) (?:you|luma|u|she|it)|(?:you|luma|u) (?:can|could)) (?:do|help (?:me |us )?with)\b"
    r"(?!\s+(?:about|with|to|if|when|on|for (?:my|this|that|the|her|him|them))\b)"
    r"|\bwhat (?:are|r) (?:your|luma'?s|ur|her) (?:abilities|capabilities|features|skills|powers|superpowers)\b"
    r"|\bwhat (?:do you|does luma) do\b(?!\s+(?:when|if|with|about|for|to|on|all|at|in|while|every|after|before|during|these|lately|now)\b)|\bwhat (?:are you|is luma) (?:capable of|good at|able to do)\b"
    r"|\bhow (?:can|could) (?:you|luma) help(?: me| us)?\s*[?!.]*$|\bwhat can i (?:ask|use|get) (?:you|luma)(?: to do| for)?\b"
    r"|\b(?:show|tell) (?:me|us|em|them|him|her|\w{1,4}) (?:what|everything) (?:you|luma) can do\b"
    r"|^\W*(?:help|capabilities|features|abilities|what can you do|what do you do)\W*$", re.I)
ASKS_ONE = re.compile(
    r"\b(?:do|does|have|has) (?:you|luma|u)(?: (?:already|even|currently))? (?:have|support|got|offer|get)\s+(?:an?\s+|any\s+|the\s+)?"
    r"(?P<kind>connectors?|connections?|integrations?|plugins?|skills?|access|features?|abilit(?:y|ies)|ways?|apps?|tools?|feeds?)\s+"
    r"(?:for|to|with|into|that (?:gets?|reads?|does))\s+(?:the\s+)?(?P<what>[^?.!]{2,60})"
    r"|\b(?:do|does) (?:you|luma|u) (?:have|get|support)\s+(?:access to\s+)?(?P<live>real[- ]?time|live|current|the latest)\s+(?P<what2>[a-z][^?.!]{1,40})"
    r"|\b(?:are|is) (?:you|luma) (?:connected to|hooked up to|plugged into|linked to)\s+(?:the\s+|my\s+)?(?P<what3>[^?.!]{2,60})", re.I)

AREAS = [
    ("news", r"news|headlines|current events|world events|what'?s happening"),
    ("schedule", r"schedul\w*\s+e-?mails?|e-?mails? (?:for )?later|send e-?mails? later"),
    ("email", r"e-?mails?|gmail|inbox|outlook|icloud mail|yahoo mail|mail"),
    ("calendar", r"calendars?|agenda|meetings?|events?|appointments?"),
    ("texts", r"texts?|texting|sms|imessages?|messages?"),
    ("weather", r"weather|forecast"),
    ("shopping", r"shop(?:ping)?|prices?|amazon|walmart|target|best buy|stores?|deals?|buy(?:ing)?|carts?|groceries"),
    ("social", r"instagram|insta|tiktok|twitter|x\.com|facebook|reddit|linkedin|youtube|social(?: media)?"),
    ("vision", r"photos?|pictures?|images?|camera|vision|see"),
    ("voice", r"voice|talk(?:ing)?|speak(?:ing)?|listen(?:ing)?|hear(?:ing)?|mic(?:rophone)?"),
    ("reminders", r"remind(?:ers?)?|timers?|notes?|to-?dos?|tasks?"),
    ("alarms", r"alarms?|alarm clocks?|wake me up|wake-?up calls?"),
    ("lists", r"(?:shopping|grocery|to-?do) lists?|lists?"),
    ("home", r"lights?|smart home|home assistant|thermostat|smart plugs?|plugs?|locks?|switch(?:es)?|devices?"),
    ("music", r"music|radio|songs?|spotify|sleep sounds?|white noise|rain sounds?"),
    ("decks", r"slides?|decks?|powerpoint|keynote|presentations?"),
    ("documents", r"documents?|docs?|word docs?|pdfs?|letters?|reports?|resumes?|essays?|trackers?|checklists?|flash ?cards?|apps?|podcasts?|dashboards?"),
    ("chrome", r"(?:google )?chrome|my browser|(?:my )?tabs?"),
    ("web", r"internet|the web|web|online|google|search(?:ing)?|brows(?:e|ing|er)|look(?:ing)? things up|data|information|info|updates?|sports scores?|scores?|stocks?"),
]
NEWS_SOURCES = "Google News, BBC, NPR, The Verge, TechCrunch, Hacker News and ESPN"


def asked(text):
    """'all' for "what can you do", (area or None, their words) for "do you have a connector for X", else None."""
    text = str(text or "")
    one = ASKS_ONE.search(text)
    if one:
        raw = " ".join((one["what"] or one["what2"] or one["what3"] or "").split()).strip(" ,")
        raw = re.sub(r"\b(?:right now|now|please|too|as well|yet|already|or not)\b", "", raw, flags=re.I).strip(" ,")
        live = bool(one["live"])
        for key, words in AREAS:
            if re.search(rf"\b(?:{words})\b", raw, re.I):
                return key, raw
        if live or (one["kind"] or "").lower().startswith(("connector", "connection", "integration", "plugin", "app")):
            return None, raw
        return None if not raw else (None, raw) if one["what3"] else None
    if ASKS_ALL.search(text):
        return "all"
    # "can you even send texts?", "do you do email": a short question about one ability, not a request to do it now
    can = re.match(r"^\W*(?:can|could|do|does) (?:you|luma|u) (?:even |actually |really |also |still )?(?P<rest>[a-z' -]{2,40}?)\W*$", text, re.I)
    if can and re.match(r"see (?:what|how|why|where|if|whether|who|my point|the (?:point|problem|issue|difference|irony|pattern))\b", can["rest"], re.I):
        return None   # "do you see what i mean" is a figure of speech: it got "Yes. Drop or paste a photo in the chat"
    if can and re.match(r"^\W*(?:can|could) ", text, re.I) and re.match(r"see (?:me|us|my|this|that|him|her|it|them|the)\b", can["rest"], re.I):
        return "see_now", can["rest"]   # "can you see me" got the same: it asks what Luma sees now
    if can and len(can["rest"].split()) <= 4:
        for key, words in AREAS:
            if re.search(rf"\b(?:{words})\b", can["rest"], re.I):
                return key, can["rest"]
    return None


def _join(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


# The crowd simulation (Dec 9, a million made-up people): "what can you do" got the whole list, 448 words, about three minutes
# out loud on a lamp; 89,147 turns were "far too long to say", every one of them this. Asked plainly, Luma says the short one and
# offers the rest; the whole list is for "everything you can do", "the full list", or a yes right after the offer.
SHORT = ("Here's what I can do, in short: talk about anything, and remember what matters to you. Alarms, timers, reminders and lists. "
         "Music and sleep sounds. The news, the weather and scores. Your lights and TV once they're connected. And with your OK, "
         "emails, texts and your calendar. Want the whole list?")


def short(state):
    """The short answer, true to what's connected: email and the calendar are named as waiting when they are."""
    if state.get("mail") and state.get("calendar"):
        return SHORT
    return SHORT.replace("emails, texts and your calendar.", "texts, and emails and your calendar once you connect them.")
FULL = re.compile(r"\b(?:everything|all (?:of )?the things|all) (?:that )?(?:you|luma|u) (?:can|could) do\b|\b(?:the )?(?:whole|full|entire|complete) list\b|"
                  r"\ball (?:your|of your|ur) (?:abilities|capabilities|features|skills)\b|\bin (?:full|detail)\b", re.I)
# Never a bare "ok": it's how people say "got it", and the crowd's "ok" after the offer got the whole 448 words (Dec 9).
YES = re.compile(r"^\W*(?:yes|yeah|yep|yup|sure|go ahead|please|yes please|go for it|tell me|let'?s hear it|hit me)\W*(?:please)?\W*$", re.I)


def overview(state):
    mail = "" if state.get("mail") else " (connect your email in Apps first; it takes a minute)"
    cal = "" if state.get("calendar") else " (paste your calendar's link in Apps)"
    eyes = "" if state.get("vision") else " (my vision model finishes downloading in the background)"
    apps = state.get("apps") or []
    lines = [
        "Here's what I can do, all from this computer. Nothing gets sent, posted or bought without your OK.",
        "• News, live: what happened in the last few hours, or the latest on anything.",
        "• Look things up: weather, scores, prices, opening hours, facts.",
        "• Shopping: find the cheapest price across stores and add it to your cart. Checkout stays yours.",
        f"• Email: go through your inbox, write replies, and send or schedule emails for later{mail}.",
        f"• Calendar: what's coming up, and plan your day or week{cal}.",
        "• Texts: write them and send them from your number or Luma's.",
        "• Reminders, timers, notes, and anything you want me to remember.",
        "• Around the house: alarms (“wake me up at 7 on weekdays”), shopping and to-do lists, a stopwatch, the time anywhere, "
        "days until anything, conversions, a coin or dice, and do not disturb.",
        "• On the Luma at home: sleep sounds (rain, ocean, white noise, a fire), music from your own folder or the radio, the volume, "
        "and your lights, plugs and thermostat through Home Assistant once you connect it. I never unlock a door.",
        "• Your sites: open Instagram, X, Reddit or any site in my own browser, catch you up, and repeat a task you show me once.",
        f"• Photos: drop one in and ask me about it{eyes}.",
        "• Voice: tap the mic and just talk. I answer out loud and keep listening.",
        "• Your Chrome: add Luma for Chrome (Connectors) and I open tabs, play music in a tab in the back, and read the page you're on.",
        "• Your apps: sign in once under Connectors and I can work in Gmail, Calendar, Slack, Notion and 1,500+ more; on a Mac I can also run "
        "your Shortcuts (Reminders, Notes, Home, Things...) and open, read and click in any app, each change after your OK.",
        "• Make things: slide decks, Word documents, PDFs, little apps (trackers, checklists, flashcards, countdowns) and podcast episodes in my own voice.",
        "• Get to know you: say “grill me” and I'll interview you, and you can see and edit everything I remember under Identity.",
        "• Thinking through big decisions with you.",
        "• Helpers that run on their own: price watches, a morning inbox check, a daily news card.",
        "• Tasks on a schedule: “every weekday at 8, tell me the weather”, “remind me to call Mom every Sunday at 6”. I say them out loud.",
    ]
    if apps:
        lines.append(f"• Connected apps: {_join(apps[:6])}.")
    lines.append("Try: “what happened in the last 10 hours”, “email Sam tomorrow at 9 saying the deck's ready”, or “find the cheapest AirPods Pro”.")
    return "\n".join(lines)


def about(key, state):
    address = state.get("mail_address")
    if key == "news":
        return (f"Yes, news is built in, no connector needed. I read {NEWS_SOURCES} every hour, and when you ask about something "
                "I search Google News right then, so it's minutes old, not hours. Ask me “what happened in the last 10 hours” or “latest on the Fed”.")
    if key in {"email", "schedule"}:
        verbs = "send or schedule emails for later, like “email Sam tomorrow at 9 saying the deck's ready”"
        if state.get("mail"):
            return f"Yes, your email ({address}) is connected. I can go through your inbox, write replies, and {verbs}. Every email waits for your OK."
        return ("Yes. Tell me who it's to, what to say and when, and I'll write it and open it in Gmail ready to send or schedule. No password needed. "
                "If you'd rather I send and schedule them on my own, connect your email under Connectors.")
    if key == "calendar":
        if state.get("calendar"):
            return "Yes, your calendar's connected. Ask “what's on tomorrow” or “plan my week” and I'll work from what's really on it."
        return "Yes. Paste your calendar's private iCal link right here and I'll tell you what's coming up and plan your day or week around it."
    if key == "texts":
        return "Yes. I write texts and send them from your number (through Messages on this Mac) or from Luma's number, always after you OK the exact words."
    if key == "weather":
        return "Yes. Ask me “weather tomorrow” or “is it going to rain tonight” and I'll look it up live."
    if key == "shopping":
        return "Yes. I compare real prices across stores in my own browser and can add the cheapest to your cart. Checkout and payment always stay with you."
    if key == "social":
        return "Yes. Sign in once in my browser (Apps, then tap the app) and I can catch you up on your feed. Posting, liking and messaging always wait for your OK."
    if key == "see_now":
        return "Not right now. I can only see when you turn the camera on, or when you show me a photo."
    if key == "vision":
        ready = "" if state.get("vision") else " My vision model is still downloading in the background, so give it a few minutes."
        return "Yes. Drop or paste a photo in the chat and ask me about it. It never leaves this computer." + ready
    if key == "voice":
        return "Yes. Tap the mic (or press ⌘⇧Space) and just talk. I answer out loud and keep listening, back and forth, until you say stop."
    if key == "reminders":
        return "Yes. “Remind me in 20 minutes to …”, “remind me tomorrow at 9 to …”, timers, notes, and things you want me to remember."
    if key == "alarms":
        return "Yes. “Wake me up at 7”, “set an alarm for 6:30 on weekdays”, “what alarms do I have”. They ring through do not disturb, and “snooze” gives you nine more minutes."
    if key == "lists":
        return "Yes. “Add milk and eggs to my shopping list”, “what's on my to-do list”, “take eggs off”. Any list you name, kept here at home."
    if key == "home":
        if state.get("home_assistant"):
            return "Yes, your Home Assistant is connected. Say “turn off the living room lights”, “dim the lamp to 20%” or “set the thermostat to 22”. I lock doors but never unlock them."
        return ("Yes, through Home Assistant: add its address, a token and the devices I may use in my settings, then turn on Home. "
                "After that, “lights off”, “set the thermostat to 22” and your scenes just work. I lock doors but never unlock them.")
    if key == "music":
        return ("Yes. On the Luma at home I play sleep sounds (rain, ocean, white noise, a fire) made right there, songs from your own music folder, "
                "and the radio once you turn on Music in my settings (only what you ask for, like “jazz”, goes to a free radio directory). On a computer, I open it in YouTube Music.")
    if key == "decks":
        return "Yes. Say “make a pitch deck for …” and I'll build a PowerPoint you can open in Keynote too."
    if key == "documents":
        return ("Yes. Ask for a document (“write a one-page proposal for…”, it opens in Word or Pages), a PDF, a little app "
                "(“make me a spending tracker”, “packing list: passport, charger”, “flashcards for Spanish verbs”, “countdown to Christmas”) "
                "or a podcast (“make me a morning podcast”). Everything lands in your Library.")
    if key == "chrome":
        if state.get("chrome"):
            return "Yes, Luma for Chrome is connected. Say “open YouTube”, “play some lofi” (it plays in a tab in the back) or “what's on this page?”."
        return ("Yes, with Luma for Chrome. Open Connectors, tap Get Luma for Chrome, add it in Chrome once and type the code it shows. "
                "Then I can open tabs, play music in a tab in the back, and read the page you're on.")
    return "Yes. I have my own browser and web search, so I look things up live: prices, weather, scores, opening hours, facts."


def unknown(raw, state):
    for app in state.get("apps") or []:
        if app.lower() in raw.lower() or raw.lower() in app.lower():
            return f"Yes, {app} is connected. Just tell me what you need from it."
    return (f"Not built in for {raw}, but I can still help: I can open it in my browser and do it with you, you can show me once with Teach and "
            f"I'll repeat it, or if {raw} has a connector (an MCP server) you can add it under Apps, Connected apps.")
