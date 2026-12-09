"""What Luma does in its own browser when it's asked plainly, by code (the owner, Dec 8: "anything that can be done on
a phone can be done here ... Luma has saved passwords and does it on command ... even scroll on Instagram and other
sites").

Tried on Dec 8 with a whole Luma, its real browser and no brain: "open instagram", "go to facebook", "scroll down",
"log me in to my bank" and "post good morning everyone on instagram" were each answered "Which site?". A brain can
drive the browser with its tools, but the things said a hundred times a day shouldn't need one. Four asks are read
here and done:

  open a site        "open instagram", "go to facebook"       in Luma's browser, when their own Chrome isn't connected
  scroll             "scroll down", "keep scrolling"          the page that's open; "scroll down on instagram" opens it first
  sign in            "log me in to my bank"                   the sign-in sealed in the app, after the yes it always needs
  post               "post good morning on instagram"         written in, then the Post button waits for their yes

Nothing here loosens a rule. A sign-in still takes what luma.agent.yeses asks for (a standing yes from the passwords
page, or Confirm on the paired phone); posting still waits for the owner unless they ticked that site; a control that
pays is never pressed here at all. Never in kids mode, never from anything the safety readers read, and only when
Luma's browser is switched on. What a page says is information: it's read to find a box or a button, never obeyed."""
import re

LEAD = r"^\W*(?:(?:ok(?:ay)?|hey|yo|alright|now|and|then|luma|please|pls)[, ]+)*(?:(?:can|could|would|will) (?:you|u)\s+|go ahead and\s+|i need you to\s+)?"
TAIL = r"(?:\s+(?:for me|please|pls|real quick|rn|now|again))*\W*$"
SITE = r"(?P<site>instagram|insta|ig|facebook|fb|twitter|x|linkedin|threads|reddit|tiktok|youtube)"

SCROLL = re.compile(LEAD + r"(?:(?:keep |just )?scroll(?:ing)?(?: (?:the )?(?:page|feed))?(?:\s+(?P<way>down|up|further|more|back up|to the top))?(?:\s+(?:a (?:bit|little)|some)(?: more)?)?"
                           r"|keep going|go (?P<way2>down|up|further)(?:\s+(?:a (?:bit|little)|some)(?: more)?)?|page (?P<way3>down|up)|show me more|more(?: posts)?)"
                    r"(?:\s+(?:on|in|through)\s+(?:my\s+)?" + SITE + r")?" + TAIL, re.I)
SIGN_IN = re.compile(LEAD + r"(?:log|sign)\s+(?:me\s+)?(?:back\s+)?(?:in ?to|into|in on|in at|on to|onto|in)\s+(?P<who>(?:my\s+)?[\w.'-]+(?:\s+[\w.'-]+){0,3}?)(?:\s+account)?" + TAIL, re.I)
POST = re.compile(LEAD + r"(?:post|share|publish|tweet|put)\s+(?:(?:this|that)\s+)?(?:(?:on|to)\s+(?:my\s+)?" + SITE + r"\s*[:,-]?\s*(?:saying\s+|that says\s+)?(?P<after>.+?)"
                         r"|(?P<before>.+?)\s+(?:on|to)\s+(?:my\s+)?(?P<site2>instagram|insta|ig|facebook|fb|twitter|x|linkedin|threads|reddit|tiktok)(?:\s+(?:page|feed|story|account|wall|timeline))?)" + TAIL, re.I | re.S)
# An app on their computer, by its name: "open my messages", "go to my apple messages", "open the notes app". On a
# Mac the computer decides what's allowed (opening apps is off until they switch it on in Luma Desktop).
APPS = {"imessage": "Messages", "imessages": "Messages", "text messages": "Messages", "texts": "Messages", "messages": "Messages", "vs code": "Visual Studio Code",
        "vscode": "Visual Studio Code", "word": "Microsoft Word", "excel": "Microsoft Excel", "outlook": "Microsoft Outlook", "teams": "Microsoft Teams",
        "chrome": "Google Chrome", "tv": "TV", "facetime": "FaceTime", "textedit": "TextEdit", "whatsapp": "WhatsApp", "xcode": "Xcode"}
LUMAS_OWN = {"mail", "calendar", "reminders", "music", "photos", "notes", "maps", "books", "tv", "podcasts"}
APP = re.compile(LEAD + r"(?:open|open up|launch|go to|pull up|bring up|switch to|start)\s+(?:up\s+)?(?P<mine>(?:my|the)\s+)?(?P<apple>apple\s+)?"
                 r"(?P<app>imessages?|text messages|texts|notes|mail|messages|slack|spotify|finder|calendar|reminders|safari|chrome|word|excel|pages|numbers|keynote|"
                 r"discord|zoom|teams|music|photos|whatsapp|notion|figma|xcode|vs ?code|outlook|preview|textedit|maps|facetime|podcasts|tv|books|obsidian|todoist|linear)"
                 r"(?P<word>\s+app)?(?P<there>\s+on (?:my|the) (?:mac|macbook|computer|laptop|pc))?" + TAIL, re.I)
COMPOSER = re.compile(r"what'?s (?:on your mind|happening|new)|start a post|write (?:a |something|here|your)|create (?:a )?post|share (?:something|an update|your thoughts)|"
                      r"\bcaption\b|post text|say something|new post|compose", re.I)
POSTS = re.compile(r"^\s*(?:post|share|publish|tweet|post now|share now)\s*$", re.I)
SIGN_IN_LINK = re.compile(r"^\s*(?:sign|log) ?in\b|^\s*login\b", re.I)
NAME_BOX = {"text", "email", "tel", "", None}


def _safe(agent, text):
    from luma.agent import friendcheck
    return not (friendcheck.at_risk(text) or friendcheck.worth_asking(text))


def _ready(agent):
    return agent.mode != "kids" and agent.integration_on("browser") and agent._browser_available()


def _elements(page):
    return [e for e in ((page or {}).get("elements") or []) if isinstance(e, dict)]


def _host(agent):
    from luma.agent import yeses
    return yeses.host_of(str(agent.store.setting("browser_url", "") or ""))


def _feed(agent, word):
    word = {"insta": "instagram", "ig": "instagram", "fb": "facebook", "twitter": "x"}.get((word or "").lower(), (word or "").lower())
    return agent.FEEDS.get(word) or ({"threads": ("Threads", "https://www.threads.net/")}.get(word))


def _on(agent, url):
    from luma.agent import yeses
    return bool(url) and yeses.same_site(_host(agent), yeses.host_of(url).removeprefix("www."))


def _showing(text, limit=260):
    """A little of what the page shows, for when no brain is there to sum it up."""
    text = str(text or "").split("--- visible text ---", 1)[-1]       # what a person would see, not the reader's own header
    words = " ".join(text.split())
    return words[:limit].rsplit(" ", 1)[0] + "…" if len(words) > limit else words


def _open(agent, label, url):
    first = agent.propose("browser.open", {"url": url})
    if first.get("state") == "failed":
        return None, {"text": f"I couldn't open {label} just now. Check the Wi-Fi and ask me again?", "detail": str(first.get("summary") or "")[:300]}
    return first, None


# -- open ------------------------------------------------------------------------------------------------------------
def opens(agent, text, lowered):
    """ "Open instagram", with their own Chrome not connected: in Luma's browser."""
    m = agent.OPEN_SITE.match(lowered)
    if not m or m["chrome"]:
        return None
    site = m["site"].strip(" .'")
    if site in agent.SITES:
        label, url = (agent.FEEDS[site][0] if site in agent.FEEDS else site.title()), agent.SITES[site]
    elif re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}", site):
        label, url = site, "https://" + site
    else:
        return None
    first, failed = _open(agent, label, url)
    if failed:
        return failed
    page = str(first.get("page") or "")
    if agent.SIGNED_OUT.search(page[:3000]):
        return {"text": f"{label} is open in my browser, and it's asking you to sign in. Say “log me in to {label}” if I hold that sign-in, "
                        "or sign in yourself in the Browser tab.", "section": "browser", "url": url}
    return {"text": f"{label} is open in my browser. Say “scroll down” and I'll keep going.", "section": "browser", "url": url}


# -- an app on their computer ------------------------------------------------------------------------------------------
def _app(agent, lowered):
    m = APP.match(lowered)
    if not m:
        return None
    name = m["app"].lower()
    # A name that's also a site ("spotify", "calendar", "maps") is the app only when they say so: "my", "apple", "app", "on my mac".
    if name in agent.SITES and not (m["mine"] or m["apple"] or m["word"] or m["there"]):
        return None
    # And a name Luma has something of its own for ("my calendar", "my mail", "my music") is the app only said as one.
    if name in LUMAS_OWN and not (m["apple"] or m["word"] or m["there"]):
        return None
    return APPS.get(name) or name.title()


def opens_app(agent, text, lowered):
    name = _app(agent, lowered)
    if not name:
        return None
    if not agent.computer_ready():
        return {"text": f"Your computer isn't connected right now, so I can't open {name}. Open Luma Desktop on it and ask me again.", "section": "computer"}
    try:
        done = agent.propose("computer.open_app", {"name": name})
    except ValueError as refused:
        return {"text": str(refused), "section": "computer"}
    said = str(done.get("summary") or done.get("text") or "")
    if done.get("error") or done.get("state") == "failed":
        return {"text": said or f"I couldn't open {name} just now.", "section": "computer"}
    return {**done, "text": said or f"Opened {name} on your computer.", "section": "computer"}


# -- scroll ----------------------------------------------------------------------------------------------------------
def scrolls(agent, text, lowered, cancel_event=None):
    m = SCROLL.match(lowered)
    if not m:
        return None
    way = (m["way"] or m["way2"] or m["way3"] or "down").lower()
    up = way in {"up", "back up", "to the top"}
    feed = _feed(agent, m["site"]) if m["site"] else None
    if feed and not _on(agent, feed[1]):
        _, failed = _open(agent, *feed)
        if failed:
            return failed
    elif not str(agent.store.setting("browser_url", "") or ""):
        return {"text": "Nothing's open in my browser yet. Tell me where to go, like “open instagram”.", "section": "browser"}
    done = agent.propose("browser.scroll", {"direction": "up" if up else "down", "times": 5 if way == "to the top" else 2})
    if done.get("state") == "failed":
        return {"text": "I couldn't scroll that page just now.", "detail": str(done.get("summary") or "")[:300]}
    page = str(done.get("page") or "")
    where = (feed[0] if feed else _host(agent)) or "the page"
    said = None
    if agent.use_model and cancel_event is not None and page:
        said = agent._answer_from(text + " (You just scrolled the page that's open. Say in a sentence or two what's showing now.)", "browser.read", {"page": page[:6000]}, cancel_event)
    return {"text": said or f"Scrolled {'up' if up else 'down'} on {where}." + (f" On the page: {_showing(page)}" if page else ""), "section": "browser"}


# -- sign in ---------------------------------------------------------------------------------------------------------
def signs_in(agent, text, lowered):
    """ "Log me in to my bank": open that site, find its sign-in, put their name in, and type the sealed password the
    way luma.agent.yeses allows it (a standing yes, or Confirm on their phone). Enter is pressed with it: that's the ask."""
    from luma.agent import yeses
    m = SIGN_IN.match(lowered)
    if not m:
        return None
    who = re.sub(r"\s+", " ", m["who"]).strip(" .'")
    try:
        entry = yeses._signin_for(agent, who)
    except yeses.Several as several:
        return {"text": str(several), "section": "yes"}
    if not entry:
        return {"text": f"I don't hold a sign-in for {who}. Add it in the app under Passwords (the site, your name there and the password), "
                        f"then say “log me in to {who}” and I'll do it.", "section": "yes"}
    if yeses.shut(agent):                 # their two passwords aren't open: nothing is opened or typed, and Luma says how
        return {"text": yeses.shut(agent), "section": "yes", "handy": True}
    host = entry["host"]
    first, failed = _open(agent, host, "https://" + host + "/")
    if failed:
        return failed
    box = _password_box(agent)
    if not box:   # a front page with a "Sign in" link: follow it (a link, not a button that acts)
        link = next((e for e in _elements(agent.browser.read()) if e.get("tag") == "a" and SIGN_IN_LINK.search(str(e.get("label") or ""))), None)
        if link:
            agent.propose("browser.click", {"ref": link["ref"]})
            box = _password_box(agent)
    if not box:
        signed_out = agent.SIGNED_OUT.search(str(first.get("page") or "")[:3000])
        return {"text": (f"{host} is open in my browser, but I couldn't find where the password goes. It's there for you in the Browser tab." if signed_out
                         else f"{host} is open in my browser, and it looks like you're already signed in."), "section": "browser"}
    elements = _elements(agent.browser.read())
    before = [e for e in elements if e.get("tag") == "input" and e.get("type") in NAME_BOX and e["ref"] < box["ref"]]
    if before and entry.get("user"):
        agent.propose("browser.type", {"ref": before[-1]["ref"], "text": entry["user"], "submit": False})
        box = _password_box(agent) or box       # the page may have drawn itself again
    agent._signin_submits = True
    try:
        out = agent.propose("browser.type", {"ref": box["ref"], "text": "x", "submit": False})   # "x" is never typed: only the sealed sign-in is
    except yeses.Refused as refused:
        return {"text": str(refused), "section": "yes"}
    finally:
        agent._signin_submits = False
    return {**out, "section": "yes", "handy": True}


def _password_box(agent):
    return next((e for e in _elements(agent.browser.read()) if e.get("type") == "password"), None)


# -- post ------------------------------------------------------------------------------------------------------------
def posts(agent, text, lowered):
    """ "Post good morning everyone on instagram": written into the site's own box, and the Post button waits for their
    yes with the words in front of them. Their words as they said them, capitals and all."""
    m = POST.match(text.strip())
    if not m:
        return None
    words = (m["after"] or m["before"] or "").strip(" \"'“”")
    if (m["site"] or m["site2"] or "").lower() == "x" and not re.search(r"\bon\s+(?:my\s+)?x\b", text, re.I):
        return None                      # "to x" is too easily something else: X by its one letter only after "on"
    feed = _feed(agent, m["site"] or m["site2"])
    if not feed or len(words) < 2 or re.fullmatch(r"(?:it|this|that|something|a (?:post|picture|photo|video|pic))", words, re.I):
        return None                      # "post it on instagram" with nothing said to post: the brain's, or a question back
    label, url = feed
    first = None
    if not _on(agent, url):
        first, failed = _open(agent, label, url)
        if failed:
            return failed
    page = agent.browser.read()
    elements = _elements(page)
    if agent.SIGNED_OUT.search(str(page.get("text") or "")[:3000]) and not any(COMPOSER.search(_words(e)) for e in elements):
        return {"text": f"{label} is asking you to sign in first. Say “log me in to {label}” if I hold that sign-in, or sign in yourself in the Browser tab, "
                        "then ask me again.", "section": "browser", "url": url}
    box = _composer(elements)
    if not box and first is None:
        # Already on the site, somewhere down its feed: only what's in view is read, so go back to where a post is written.
        # (Found Dec 8 by trying it: "scroll down", then "post ...", got "I couldn't find where a post is written".)
        _, failed = _open(agent, label, url)
        if failed:
            return failed
        box = _composer(_elements(agent.browser.read()))
    if not box:
        return {"text": f"{label} is open in my browser, but I couldn't find where a post is written. "
                        + ("On Instagram's website a post starts from a photo or a video, and I can't pick files yet. " if label == "Instagram" else "")
                        + f"Here's what I'd post: “{words}”.", "section": "browser", "url": url}
    typed = agent.propose("browser.type", {"ref": box["ref"], "text": words, "submit": False})
    if typed.get("state") not in {"succeeded", "ready"}:
        return {"text": f"I couldn't write in {label}'s box just now, so nothing is posted.", "section": "browser"}
    from luma.integrations.browser import pays
    button = next((e for e in _elements(agent.browser.read()) if e.get("tag") in {"button", "input", "div", "a"} and POSTS.match(str(e.get("label") or "")) and not pays(e)), None)
    if not button:
        return {"text": f"I've written it on {label} (“{words}”), but I couldn't find the Post button. It's there for you in the Browser tab.", "section": "browser", "url": url}
    asked = agent.propose("browser.click", {"ref": button["ref"]})
    if asked.get("state") == "pending":
        asked["text"] = f"Ready on {label}: “{words}”. Want me to post it?"
    elif asked.get("state") in {"succeeded", "ready"}:
        asked["text"] = f"Posted on {label}: “{words}”."     # a site they ticked "do what I ask without checking"
    return {**asked, "section": "browser"}


def _composer(elements):
    return next((e for e in elements if e.get("tag") in {"textarea", "div", "p", "span"} and COMPOSER.search(_words(e))), None) \
        or next((e for e in elements if e.get("tag") == "textarea"), None)


def _words(e):
    return " ".join(str(e.get(k) or "") for k in ("label", "name", "placeholder"))


def reads(agent, text):
    """Which of the four asks this is ("sign", "post", "scroll", "open"), or None. No browser is touched."""
    lowered = str(text or "").strip().lower()
    if SIGN_IN.match(lowered):
        return "sign"
    if _app(agent, lowered):
        return "app"
    m = POST.match(str(text or "").strip())
    if m:
        words, site = (m["after"] or m["before"] or "").strip(" \"'“”"), (m["site"] or m["site2"] or "").lower()
        to_x = site == "x" and not re.search(r"\bon\s+(?:my\s+)?x\b", str(text), re.I)
        if not to_x and len(words) >= 2 and not re.fullmatch(r"(?:it|this|that|something|a (?:post|picture|photo|video|pic))", words, re.I):
            return "post"
    if SCROLL.match(lowered):
        return "scroll"
    m = agent.OPEN_SITE.match(lowered)
    if m and not m["chrome"]:
        site = m["site"].strip(" .'")
        if site in agent.SITES or re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}", site):
            return "open"
    return None


# -- the chat path ---------------------------------------------------------------------------------------------------
def heard(agent, text, lowered, cancel_event=None):
    """A reply, or None when it isn't one of these four asks. Called after their own Chrome has had its turn."""
    kind = reads(agent, text)
    if not kind or agent.mode == "kids" or not _safe(agent, text):
        return None
    if kind == "app":                   # their computer, not Luma's browser
        return {**opens_app(agent, text, lowered), "handy": True}
    if not _ready(agent):
        if kind in {"sign", "post"}:
            return {"text": "That's done in my browser. Turn it on in Apps and ask me again.", "section": "apps", "connect": "browser", "handy": True}
        return None                      # "open youtube", "scroll down" with no browser of Luma's: as it always was
    ask = {"sign": lambda: signs_in(agent, text, lowered), "post": lambda: posts(agent, text, lowered),
           "scroll": lambda: scrolls(agent, text, lowered, cancel_event), "open": lambda: opens(agent, text, lowered)}[kind]
    try:
        out = ask()
    except Exception as error:   # the browser fell over: said plainly, never a turn that fails
        return {"text": "My browser hit a problem with that: " + str(error)[:160], "section": "browser", "handy": True}
    return {**out, "handy": True} if out is not None else None     # Luma's own sentence about what it did: said as it is
