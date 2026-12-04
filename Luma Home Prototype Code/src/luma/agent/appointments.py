"""Putting something on their own calendar (the owner, Dec 4: "setup an appointment for this").

Luma reads a calendar from a feed, which can't be written to, and it holds no sign-in to anyone's calendar. So an
appointment is made the way any calendar takes one from outside: a small invite file. They ask ("put dentist on my
calendar for friday at 3pm"), Luma says it back with the day and the time, and on their yes it makes the file. They open
it on their phone or computer and their own calendar adds it. Nothing is sent anywhere and no calendar is touched
without them.

Only an ask with a clock time in it is taken; "my calendar is a mess this week" is talk, "what's on my calendar
friday" is a question, and "remind me about the dentist friday at 3pm" is still a reminder. Never an ask or a yes from
anything the safety readers read. Not in kids mode."""
from __future__ import annotations

import datetime
import re
import secrets

LEAD = r"^\W*(?:(?:hey |ok(?:ay)? |yo )?luma[, ]+)?(?:(?:can|could|would|will) you |please |go ahead and |i need you to |i'?d like you to )*(?:please )?"
ON_CALENDAR = re.compile(LEAD + r"(?:put|add|stick|throw|pop|get)\s+(?P<what>.+?)\s+(?:on|to|in|into|onto)\s+(?:my|the|our)\s+calendar\b(?P<rest>.*)$", re.I)
APPOINTMENT = re.compile(LEAD + r"(?:set ?up|make|book|schedule|create|add)\s+(?:me\s+)?an?\s+appointment\b(?:\s+(?:on|in|to)\s+(?:my|the|our)\s+calendar)?\s*"
                         r"(?:(?P<with>with\s+.+)|(?:for|about|to see|at)\s+(?P<for>.+))$", re.I)
SCHEDULE = re.compile(LEAD + r"schedule\s+(?P<body>.+)$", re.I)
COLON = re.compile(r"^\W*calendar\s*[:,-]\s*(?P<body>.+)$", re.I)
NOT_AN_EVENT = re.compile(r"^(?:me\s+)?(?:an?\s+|the\s+|this\s+|that\s+)?(?:e-?mail|text|message|reminder|post|tweet|send|payment|delivery of an email)\b", re.I)
CLOCK = re.compile(r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)|\bnoon\b|\bmidnight\b|\b\d{1,2}:\d{2}\b", re.I)
YES = re.compile(r"^\W*(?:yes|yeah|yep|yup|sure|ok|okay|please|please do|go ahead|do it|put it on|add it|that'?s (?:right|it|fine)|sounds good)\b[\s.!,]*(?:please|thanks|thank you)?[\s.!]*$", re.I)
NO = re.compile(r"^\W*(?:no|nope|nah|don'?t|please don'?t|never ?mind|cancel|wait|not that|leave it)\b", re.I)
ASK_LASTS = 120
LASTS = 60               # minutes, unless they say


def read(said, now, zone):
    """What they asked to have on their calendar: {"title", "start", "minutes"}, or None when this isn't that."""
    from luma.agent.later_mail import when
    said = " ".join(str(said or "").split())
    if not said or len(said) > 300 or "?" in said.rstrip("?! ") or not CLOCK.search(said):
        return None
    found = ON_CALENDAR.match(said)
    if found:
        body = f"{found['what']} {found['rest']}"
    else:
        found = APPOINTMENT.match(said)
        if found:
            body = ("appointment " + found["with"]) if found["with"] else found["for"]
        else:
            found = SCHEDULE.match(said) or COLON.match(said)
            if not found or NOT_AN_EVENT.match(found["body"]):
                return None
            body = found["body"]
    due, spans = when(body, now, zone)
    if not due or not spans or due <= now:
        return None
    title = "".join(ch for i, ch in enumerate(body) if not any(a <= i < b for a, b in spans))
    title = re.sub(r"\b(?:for|on|at|to|this|next|the)\s*$", "", re.sub(r"\s+", " ", title).strip(" ,.;:!-"), flags=re.I)
    for _ in range(3):
        title = re.sub(r"\s+(?:for|on|at|to|in|this|next|please|pls|thanks)$", "", title.strip(" ,.;:!-"), flags=re.I)
        title = re.sub(r"^(?:a|an|the|my|our|me|for|on)\s+", "", title.strip(), flags=re.I)
    title = re.sub(r"\s+(?:on|to|in)\s+(?:my|the|our)\s+calendar$", "", title, flags=re.I).strip(" ,.;:!-")
    if not title or len(title) > 80 or len(title.split()) > 10:
        return None
    return {"title": title, "start": float(due), "minutes": LASTS}


def said_back(event, zone):
    start = datetime.datetime.fromtimestamp(event["start"], zone)
    hour = start.strftime("%I").lstrip("0") + (start.strftime(":%M") if start.minute else "") + " " + start.strftime("%p")
    hour = {"12 PM": "noon", "12 AM": "midnight"}.get(hour, hour)
    return f"{event['title'][:1].upper() + event['title'][1:]}, {start.strftime('%A, %B')} {start.day} at {hour}"


def _escape(text):
    return str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", " ").replace("\n", "\\n")


def ics(event, uid=None, stamp=None):
    """The invite, as every calendar reads it. Times are written in UTC, so it lands at the right hour wherever it's opened."""
    utc = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # noqa: E731
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Luma//Luma//EN", "CALSCALE:GREGORIAN", "BEGIN:VEVENT",
             f"UID:{uid or secrets.token_hex(12)}@luma", f"DTSTAMP:{utc(stamp if stamp is not None else event['start'])}",
             f"DTSTART:{utc(event['start'])}", f"DTEND:{utc(event['start'] + event['minutes'] * 60)}",
             f"SUMMARY:{_escape(event['title'][:1].upper() + event['title'][1:])}", "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lines) + "\r\n"


def heard(agent, said):
    """What Luma answers when they ask for something on their calendar, or answer its "Put it on your calendar?".
    None when this wasn't that."""
    if getattr(agent, "mode", "friend") == "kids":
        return None
    from luma.agent import friendcheck
    said = " ".join(str(said or "").split())
    safe = not (friendcheck.at_risk(said) or friendcheck.worth_asking(said))
    held = getattr(agent, "_appointment", None)
    if held:
        agent._appointment = None
        if safe and agent.clock() - held["at"] <= ASK_LASTS:
            if YES.match(said):
                return agent._make_invite(held["event"])
            if NO.match(said) and len(said.split()) <= 6:
                return {"text": "Okay. I've left your calendar alone."}
    event = read(said, agent.clock(), agent.zone) if safe else None
    if not event:
        return None
    agent._appointment = {"event": event, "at": agent.clock()}
    return {"text": f"{said_back(event, agent.zone)}. Put it on your calendar?", "asked": True}
