"""Their computer, at the speed of saying it (the owner, Dec 15: "we need it working instant").

Until now a click or a word typed on their computer went through a brain: it read the window, chose a button, and Luma
asked "Want me to press Send?" before every one. Two trips to the brain, two passes over the window and a question, for
a thing they had just said in so many words.

Here the plain ones are read by code and done in one pass, with no brain and no question:

- **a button by its name**: "click send", "press new note", "click compose in mail"
- **typing**: "type see you at six", "type luma lamp in the search box" (where the cursor is, or the field they named;
  as keystrokes, so nothing already there is replaced)
- **a key or a move**: "press enter", "new tab", "close this tab", "go back", "scroll down", "select all", "paste"

Their words are the yes, and only their words: the button's own name has to be what they said (the computer checks,
`luma.control.computer.DO_SCRIPT`), this turn, by them (never a task's words, never something Luma read). It runs only
where the owner switched on both "Click and type in apps" and "Do what I say right away" on that computer; with either
off, everything is exactly as it was (the brain reads the window and Luma asks). Held back whatever is switched on: a
button that pays or can't be taken back (it's asked about, or left for them to press), a password field, and the apps
Luma never touches (Terminal, password managers, System Settings). Never in kids mode, never from anything the safety
readers read.

What it isn't: it doesn't see the screen and it doesn't work out a goal ("book me a flight" is still the brain's, with
its questions). It does the thing they named, as fast as the computer answers. Nothing here has run on a real Mac.
"""
from __future__ import annotations

import re

LEAD = r"^\W*(?:(?:hey |yo |ok(?:ay)? )?luma[,:]?\s+)?(?:please\s+|can you\s+|could you\s+|go ahead and\s+|now\s+|then\s+)?"
TAIL = r"(?:\s+(?:please|for me|real quick))?\W*$"
# An app named after "in": only ones known by name, so "click turn on notifications" isn't a click in an app called that.
NAMES = {"imessage": "Messages", "imessages": "Messages", "messages": "Messages", "vs code": "Visual Studio Code", "vscode": "Visual Studio Code",
         "word": "Microsoft Word", "excel": "Microsoft Excel", "outlook": "Microsoft Outlook", "teams": "Microsoft Teams", "chrome": "Google Chrome",
         "facetime": "FaceTime", "textedit": "TextEdit", "whatsapp": "WhatsApp", "xcode": "Xcode", "tv": "TV"}
KNOWN = (r"imessages?|notes|mail|messages|slack|spotify|finder|calendar|reminders|safari|chrome|word|excel|pages|numbers|keynote|discord|zoom|teams|"
         r"music|photos|whatsapp|notion|figma|xcode|vs ?code|outlook|preview|textedit|maps|facetime|podcasts|books|obsidian|todoist|linear")
IN_APP = r"(?:\s+(?:in|on)\s+(?:the\s+|my\s+)?(?P<app>" + KNOWN + r")(?:\s+app)?)?"
KIND = r"(?:\s+(?:button|tab|link|menu(?: item)?|option|check ?box|icon))?"
# "click" is a computer's word. "press", "hit", "tap" and "select" are also talk ("press charges", "hit the gym"): those
# are acted on only when a button of that name is really there, and are talk otherwise.
SURE = re.compile(LEAD + r"(?:double[- ]?click|left[- ]?click|click)(?:\s+on)?\s+(?:the\s+)?(?P<what>.+?)" + KIND + IN_APP + TAIL, re.I)
MAYBE = re.compile(LEAD + r"(?:press|hit|tap|push|select|choose|check|uncheck|tick)(?:\s+on)?\s+(?:the\s+)?(?P<what>.+?)" + KIND + IN_APP + TAIL, re.I)
NOT_THEIRS = re.compile(r"\b(?:i|i'm|me|you|your|we|he|she|they|him|her|them|his|their)\b", re.I)
TYPE = re.compile(LEAD + r"type(?:\s+(?:in|out))?\s+(?P<text>.+?)(?:\s+(?:in|into)\s+(?:the\s+|my\s+)?(?P<field>[\w ]{2,40}?)\s+(?:field|box|bar))?\s*$", re.I | re.S)
ABOUT_TYPING = re.compile(r"^(?:of|a|an|the|faster|slower|better|too|so|like|with|on|at|really|very)\b|\?\s*$", re.I)   # "type of music", "type faster"
ARROW = r"(?:\s+arrow)?(?:\s+key)?"
KEYS = [(re.compile(LEAD + said + IN_APP + TAIL, re.I), key) for said, key in (
    (r"(?:press|hit|tap|push)\s+(?:the\s+)?(?:enter|return)(?:\s+key)?", "enter"),
    (r"(?:press|hit|tap|push)\s+(?:the\s+)?esc(?:ape)?(?:\s+key)?", "escape"),
    (r"(?:press|hit|tap|push)\s+(?:the\s+)?tab(?:\s+key)?", "tab"),
    (r"(?:press|hit|tap|push)\s+(?:the\s+)?space(?:\s*bar)?(?:\s+key)?", "space"),
    (r"(?:press|hit|tap|push)\s+(?:the\s+)?(?:delete|backspace)(?:\s+key)?", "delete"),
    (r"(?:press|hit|tap|push)\s+(?:the\s+)?up" + ARROW, "up"), (r"(?:press|hit|tap|push)\s+(?:the\s+)?down" + ARROW, "down"),
    (r"(?:press|hit|tap|push)\s+(?:the\s+)?left" + ARROW, "left"), (r"(?:press|hit|tap|push)\s+(?:the\s+)?right" + ARROW, "right"),
    (r"(?:scroll\s+(?:way|all the way)\s+down|scroll down a lot|keep scrolling(?:\s+down)?)", "scroll down a lot"),
    (r"(?:scroll\s+(?:way|all the way)\s+up|scroll up a lot)", "scroll up a lot"),
    (r"(?:scroll(?:\s+(?:the\s+)?(?:page|window))?\s+down|page down)(?:\s+(?:a bit|a little|some|more))?", "scroll down"),
    (r"(?:scroll(?:\s+(?:the\s+)?(?:page|window))?\s+(?:back\s+)?up|page up)(?:\s+(?:a bit|a little|some|more))?", "scroll up"),
    (r"(?:scroll|go|jump)\s+(?:back\s+)?(?:all the way\s+)?to the top(?:\s+of the page)?", "top"),
    (r"(?:scroll|go|jump)\s+(?:all the way\s+)?to the (?:bottom|end)(?:\s+of the page)?", "bottom"),
    (r"select (?:all|everything)", "select all"),
    (r"(?:(?:press|hit)\s+copy|copy (?:this|it|the text|the selection))", "copy"),          # a bare "copy that" is talk
    (r"(?:(?:press|hit)\s+)?paste(?:\s+(?:it|that|this))?(?:\s+(?:in|here))?", "paste"),
    (r"(?:(?:press|hit)\s+undo|undo (?:the\s+)?(?:typing|last (?:thing|change)))", "undo"),   # a bare "undo that" is Luma's own
    (r"(?:press|hit)\s+redo", "redo"),
    (r"(?:(?:press|hit)\s+save|save (?:the\s+|this\s+)?(?:file|document|doc))", "save"),
    (r"(?:(?:press|hit)\s+find|find on (?:the\s+|this\s+)?page)", "find"),
    (r"(?:(?:open|make|start)\s+)?(?:a\s+)?new tab", "new tab"),
    (r"close (?:this\s+|the\s+|that\s+)?tab", "close tab"),
    (r"(?:reopen|bring back) (?:that\s+|the\s+|my\s+)?(?:last\s+)?(?:closed\s+)?tab", "reopen tab"),
    (r"(?:(?:open|make)\s+)?(?:a\s+)?new window", "new window"),
    (r"close (?:this\s+|that\s+)window", "close window"),                                    # "close the window" is the house's
    (r"(?:go to (?:the\s+)?)?next tab", "next tab"),
    (r"(?:go to (?:the\s+)?)?(?:previous|prev|last) tab|go back a tab", "previous tab"),
    (r"go back(?:\s+(?:a|one) page)?|back a page", "back"),
    (r"go forward(?:\s+(?:a|one) page)?", "forward"),
    (r"(?:reload|refresh)(?:\s+(?:the\s+|this\s+)?(?:page|tab|window))?", "reload"),
    (r"zoom in", "zoom in"), (r"zoom out", "zoom out"),
    (r"(?:(?:go|make it)\s+)?full ?screen", "full screen"),
)]
SCROLLS = {"scroll down", "scroll up", "scroll down a lot", "scroll up a lot", "top", "bottom"}
SAID = {"enter": "Pressed Enter.", "escape": "Pressed Escape.", "tab": "Pressed Tab.", "space": "Pressed Space.", "delete": "Deleted.",
        "copy": "Copied.", "paste": "Pasted.", "cut": "Cut.", "undo": "Undone.", "redo": "Redone.", "select all": "All selected.", "save": "Saved.",
        "find": "Find is open.", "new tab": "New tab.", "close tab": "Closed that tab.", "reopen tab": "It's back.", "new window": "New window.",
        "close window": "Closed that window.", "next tab": "Next tab.", "previous tab": "Previous tab.", "back": "Back a page.", "forward": "Forward a page.",
        "reload": "Reloaded.", "zoom in": "Zoomed in.", "zoom out": "Zoomed out.", "full screen": "Full screen.", "top": "At the top.", "bottom": "At the bottom."}
# One word, as the very next thing after Luma did something on their computer (found Dec 16, the first run through the
# real Mac app: "select all", then "copy", and a brain answered "Copied." with nothing copied). Out of nowhere a bare
# "copy" or "save" is still talk; "undo" stays Luma's own.
BARE = re.compile(LEAD + r"(?P<key>copy|cut|save|redo|find)" + TAIL, re.I)
FOLLOWS = 120     # seconds after the last thing done at their word that one word alone still means the computer
OFF_FOR = 60      # seconds Luma remembers that a computer has this switched off, so talk isn't sent there again and again
PAYS = re.compile(r"\b(?:pay|buy|purchase|donate|check ?out|subscribe|renew|upgrade|order|bid|tip|transfer|wire|withdraw|deposit|zelle|venmo|send (?:money|payment))\b", re.I)


def _app(m):
    name = (m.groupdict().get("app") or "").lower().strip()
    return NAMES.get(name.replace("vs code", "vscode"), NAMES.get(name, name.title())) if name else ""


def reads(text):
    """What they asked their computer to do, or None: {"act": "press" | "type" | "key", ...}. Nothing is touched."""
    said = " ".join(str(text or "").split())
    if not said or len(said) > 400:
        return None
    for pattern, key in KEYS:
        m = pattern.match(said)
        if m:
            return {"act": "key", "key": key, "app": _app(m), "sure": True}
    m = TYPE.match(str(text or "").strip())
    if m and not ABOUT_TYPING.search(m["text"].strip()):
        return {"act": "type", "text": m["text"].strip()[:2000], "field": (m["field"] or "").strip(), "app": "", "sure": True}
    for pattern, sure in ((SURE, True), (MAYBE, False)):
        m = pattern.match(said)
        if m:
            words = m["what"].strip(" \"'“”.")
            if not words or len(words.split()) > 6 or (not sure and NOT_THEIRS.search(words)):
                return None
            return {"act": "press", "words": words, "app": _app(m), "sure": sure}
    return None


def _safe(text):
    from luma.agent import friendcheck
    return not (friendcheck.at_risk(text) or friendcheck.worth_asking(text))


def _send(agent, job):
    args = {k: job[k] for k in ("act", "app", "words", "text", "field", "key") if job.get(k)}
    if agent.link_host:
        if not agent.link_host.connected():
            return {"error": "no_computer"}
        return agent.link_host.send("ui.do", wait=15, **args) or {"error": "no_answer"}
    task = {"kind": "ui.do", **args}
    got = agent.link.computer.do(task)
    agent.link.computer.record(task, got)
    return got


def _names(names):
    names = [f"“{n}”" for n in names if n][:6]
    return ", ".join(names[:-1]) + (" or " if len(names) > 1 else "") + names[-1] if names else ""


def heard(agent, text, lowered=None, cancel_event=None):
    """A reply, or None when it isn't one of these, or when that computer hasn't switched this on (then it's as it was)."""
    job = reads(text)
    if not job:
        m = BARE.match(" ".join(str(text or "").split()))
        if m and 0 <= agent.clock() - getattr(agent, "_atonce_did", -1e12) <= FOLLOWS:
            job = {"act": "key", "key": m["key"].lower(), "app": "", "sure": True}
    if not job or agent.mode == "kids" or not agent.computer_ready() or not _safe(text):
        return None
    if not str(getattr(agent, "_yes_said", "") or "").strip():
        return None                      # a task's words aren't theirs said now
    if job["act"] == "key" and job["key"] in SCROLLS:
        if agent.integration_on("browser") and str(agent.store.setting("browser_url", "") or ""):
            return None                  # a page is open in Luma's own browser: "scroll down" is that page's
    if getattr(agent, "_atonce_off", 0) > agent.clock():
        return None
    if cancel_event is not None and cancel_event.is_set():
        return None
    got = _send(agent, job) or {}
    error = str(got.get("error") or "")
    if error in {"no_computer", "no_answer"} or " is off on this computer" in error or "works on a Mac" in error:
        if " is off on this computer" in error:
            agent._atonce_off = agent.clock() + OFF_FOR
        return None                      # not switched on there: the brain's way, with its questions, as before
    sure, where = job["sure"], str(got.get("app") or job.get("app") or "that window")
    shown = {k: job[k] for k in ("act", "app", "words", "field", "key") if job.get(k)}     # what was typed is never written down
    if error:
        return {"text": error, "section": "computer", "handy": True, "failed": True} if sure else None
    if got.get("missed") == "which":
        return {"text": f"Which one in {where}: {_names(got.get('names') or [])}?", "section": "computer", "handy": True, "asked": True}
    if got.get("missed"):
        if not sure:
            return None                  # "press charges", "hit the gym": no such button, so it was talk
        seen = _names(got.get("names") or [])
        what = job.get("words") or job.get("field") or "that"
        return {"text": f"I don't see “{what}” in {where}." + (f" I can see {seen}." if seen else ""), "section": "computer", "handy": True, "failed": True}
    if got.get("held"):
        label = str(got.get("label") or "")[:120]
        if PAYS.search(label):
            agent._audit("held back", "computer.do", {**shown, "label": label}, "never", note="it pays")
            return {"text": f"“{label}” pays, so I won't press it on a sentence alone. That one's yours to press.", "section": "computer", "handy": True}
        try:                             # it can't be taken back: asked about the usual way, with its yes
            return {**agent.propose("computer.ui_press", {"app": where, "ref": int(got.get("ref") or 0), "role": str(got.get("role") or ""), "label": label}),
                    "section": "computer", "handy": True}
        except ValueError as refused:
            return {"text": str(refused), "section": "computer", "handy": True}
    if got.get("pressed") or got.get("typed") or got.get("did"):
        agent._atonce_did = agent.clock()
    agent._audit("did at their word", "computer.do", shown, "act", note=f"“{' '.join(str(text).split())[:120]}”" if job["act"] != "type" else "they said what to type")
    if got.get("pressed"):
        return {"text": f"Pressed “{str(got['pressed'])[:80]}”.", "section": "computer", "handy": True, "did": "press"}
    if got.get("typed"):
        return {"text": "Typed.", "section": "computer", "handy": True, "did": "type"}
    if got.get("did"):
        return {"text": SAID.get(job.get("key"), "Scrolled." if job.get("key") in SCROLLS else "Done."), "section": "computer", "handy": True, "did": "key"}
    return {"text": "That didn't work in that app.", "section": "computer", "handy": True, "failed": True} if sure else None
