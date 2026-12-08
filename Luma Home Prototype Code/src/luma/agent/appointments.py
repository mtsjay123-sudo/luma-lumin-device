"""Putting something on their own calendar (the owner, Dec 4: "setup an appointment for this").

Luma reads a calendar from a feed, which can't be written to, and it holds no sign-in to anyone's calendar. So an
appointment is made the way any calendar takes one from outside: a small invite file. They ask ("put dentist on my
calendar for friday at 3pm"), Luma says it back with the day and the time, and on their yes it makes the file. They open
it on their phone or computer and their own calendar adds it. Nothing is sent anywhere and no calendar is touched
without them.

An ask needs a day; with a day and no clock time ("put dentist on my calendar for friday") Luma asks "What time on
Friday?" and the next thing they say is the time, or it isn't and nothing is made. "my calendar is a mess this week" is
talk, "what's on my calendar friday" is a question, and "remind me about the dentist friday at 3pm" is still a reminder.
Never an ask, a time or a yes from anything the safety readers read. Not in kids mode."""
from __future__ import annotations

import datetime
import re
import secrets

LEAD = r"^\W*(?:(?:hey |ok(?:ay)? |yo )?luma[, ]+)?(?:(?:can|could|would|will) you |please |go ahead and |i need you to |i'?d like you to )*(?:please )?"
ON_CALENDAR = re.compile(LEAD + r"(?:put|add|stick|throw|pop|get)\s+(?P<what>.+?)\s+(?:on|to|in|into|onto)\s+(?:my|the|our)\s+calendar\b(?P<rest>.*)$", re.I)
APPOINTMENT = re.compile(LEAD + r"(?:set ?up|make|book|schedule|create|add)\s+(?:me\s+)?an?\s+appointment\b(?:\s+(?:on|in|to)\s+(?:my|the|our)\s+calendar)?\s*"
                         r"(?:(?P<with>with\s+.+)|(?:for|about|to see|at)\s+(?P<for>.+))$", re.I)
# "book me a dentist appointment for friday at 3pm" (it got "What should I remind you about, and when?")
KIND = re.compile(LEAD + r"(?:set ?up|make|book|schedule|create|add|get)\s+(?:me\s+)?(?:an?|my|the)\s+(?P<kind>[a-z][a-z' -]{1,30}?)\s+appointment\b(?P<rest>.*)$", re.I)
SCHEDULE = re.compile(LEAD + r"schedule\s+(?P<body>.+)$", re.I)
COLON = re.compile(r"^\W*calendar\s*[:,-]\s*(?P<body>.+)$", re.I)
NOT_AN_EVENT = re.compile(r"^(?:me\s+)?(?:an?\s+|the\s+|this\s+|that\s+)?(?:e-?mail|text|message|reminder|post|tweet|send|payment|delivery of an email)\b", re.I)
# "schedule is brutal this saturday": the word is their schedule, not an ask to make one
ABOUT_A_SCHEDULE = re.compile(r"^(?:is|was|has|had|looks?|feels?|seems?|got|gets|will be|been|\'?s)\b", re.I)
CLOCK = re.compile(r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)|\bnoon\b|\bmidnight\b|\b\d{1,2}:\d{2}\b", re.I)
YES = re.compile(r"^\W*(?:yes|yeah|yep|yup|sure|ok|okay|please|please do|go ahead|do it|put it on|add it|that'?s (?:right|it|fine)|sounds good)\b[\s.!,]*(?:please|thanks|thank you)?[\s.!]*$", re.I)
NO = re.compile(r"^\W*(?:no|nope|nah|don'?t|please don'?t|never ?mind|cancel|wait|not that|leave it)\b", re.I)
ASK_LASTS = 120
LASTS = 60               # minutes, unless they say


def _asked(said):
    """What they want on the calendar, as they said it with its day and time still in it; None when this isn't an ask."""
    from luma.agent.later_mail import spoken_times
    said = spoken_times(" ".join(str(said or "").split()))     # "for friday at three pm", as the microphone writes it
    if not said or len(said) > 300 or "?" in said.rstrip("?! "):
        return None
    found = ON_CALENDAR.match(said)
    if found:
        return f"{found['what']} {found['rest']}"
    found = APPOINTMENT.match(said)
    if found:
        return ("appointment " + found["with"]) if found["with"] else found["for"]
    found = KIND.match(said)
    if found and not NOT_AN_EVENT.match(found["kind"]):
        return f"{found['kind']} appointment {found['rest']}"
    found = SCHEDULE.match(said) or COLON.match(said)
    if not found or NOT_AN_EVENT.match(found["body"]) or ABOUT_A_SCHEDULE.match(found["body"]):
        return None
    return found["body"]


def _title(body, spans):
    title = "".join(ch for i, ch in enumerate(body) if not any(a <= i < b for a, b in spans))
    title = re.sub(r"\b(?:for|on|at|to|this|next|the)\s*$", "", re.sub(r"\s+", " ", title).strip(" ,.;:!-"), flags=re.I)
    for _ in range(3):
        title = re.sub(r"\s+(?:for|on|at|to|in|this|next|please|pls|thanks)$", "", title.strip(" ,.;:!-"), flags=re.I)
        title = re.sub(r"^(?:a|an|the|my|our|me|for|on)\s+", "", title.strip(), flags=re.I)
    title = re.sub(r"\s+(?:on|to|in)\s+(?:my|the|our)\s+calendar$", "", title, flags=re.I).strip(" ,.;:!-")
    return title if title and len(title) <= 80 and len(title.split()) <= 10 else None


def no_such_day(said, now, zone):
    """The day they asked for, in their words, when it isn't on any calendar ("February 30", "the 32nd"); else None."""
    from luma.agent import dates
    body = _asked(said)
    return dates.missing(body, now, zone) if body else None


def read(said, now, zone):
    """What they asked to have on their calendar: {"title", "start", "minutes"}, or None when this isn't that."""
    from luma.agent.later_mail import spoken_times, when
    said = spoken_times(str(said or ""))                 # "friday at three pm", as the microphone writes it
    body = _asked(said)
    if not body or not CLOCK.search(" ".join(str(said or "").split())):
        return None
    due, spans = when(body, now, zone)                   # a weekday, "tomorrow", or a date ("december 12", "the 14th", "12/18")
    if not due or not spans or due <= now:
        return None
    title = _title(body, spans)
    return {"title": title, "start": float(due), "minutes": LASTS} if title else None


PART = re.compile(r"\b(morning|afternoon|evening|night|tonight)\b", re.I)
NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
MINUTES = {"thirty": 30, "fifteen": 15, "forty-five": 45, "forty five": 45, "o'clock": 0, "oclock": 0}
TIME = re.compile(r"^\W*(?:(?:at|around|about|like|say|maybe|probably|make it|let'?s say|let'?s do|how about)\s+)*"
                  r"(?:(?P<word>noon|midnight)|(?P<h>\d{1,2}|" + "|".join(NUMBERS) + r")(?::(?P<m>\d{2})|\s+(?P<mw>" + "|".join(MINUTES) + r"))?"
                  r"\s*(?P<ap>am|pm|a\.m\.|p\.m\.|in the (?:morning|afternoon|evening)|at night)?)\W*(?:please|thanks)?\W*$", re.I)


def read_what(said, now, zone):
    """An ask that names the thing and no day at all ("schedule a haircut", "book me a dentist appointment"): its title,
    so Luma can ask when. None when this isn't that, or when what's named isn't plainly a thing to schedule."""
    from luma.agent.later_mail import spoken_times, when
    said = spoken_times(" ".join(str(said or "").split()))
    body = _asked(said)
    if not body or CLOCK.search(said):
        return None
    due, spans = when(body, now, zone)
    if due or spans:
        return None
    plain = SCHEDULE.match(said)
    if plain and not KIND.match(said) and not re.match(r"(?:me\s+)?(?:an?|the|my|our)\s+\w", plain["body"], re.I):
        return None                                     # "schedule sucks", "schedule lunch"? only "schedule a haircut"
    title = _title(body, [])
    if not title or title.lower() in {"it", "that", "this", "them", "something", "stuff", "things", "everything"}:
        return None
    return title


def read_day(said, now, zone):
    """An ask with a day and no clock time: {"title", "day" (that day's midnight), "part" (the part of the day they
    named, or None), "minutes"}. None when this isn't that."""
    from luma.agent.later_mail import spoken_times, when
    said = spoken_times(str(said or ""))
    body = _asked(said)
    if not body or CLOCK.search(" ".join(str(said or "").split())):
        return None
    due, spans = when(body, now, zone)
    if not due or not spans:
        return None
    day = datetime.datetime.fromtimestamp(due, zone).replace(hour=0, minute=0, second=0, microsecond=0)
    if day.date() < datetime.datetime.fromtimestamp(now, zone).date():
        return None
    title = _title(body, spans)
    if not title:
        return None
    part = PART.search(" ".join(body[a:b] for a, b in spans))
    return {"title": title, "day": day.timestamp(), "part": {"tonight": "evening", "night": "evening"}.get(part[1].lower(), part[1].lower()) if part else None,
            "minutes": LASTS}


def time_said(said, part=None):
    """The time they answered "What time?" with, as (hour, minute); None when what they said isn't just a time.
    A bare "3" is the afternoon and a bare "10" the morning, unless they'd named a part of the day or name one now."""
    found = TIME.match(" ".join(str(said or "").split()))
    if not found:
        return None
    if found["word"]:
        return (12, 0) if found["word"].lower() == "noon" else (0, 0)
    hour = int(found["h"]) if found["h"].isdigit() else NUMBERS[found["h"].lower()]
    minute = int(found["m"]) if found["m"] else MINUTES.get((found["mw"] or "").lower(), 0)
    if not 1 <= hour <= 12 or minute > 59:
        if found["m"] and not found["ap"] and 13 <= hour <= 23 and minute <= 59:
            return hour, minute                                     # "14:30"
        return None
    said_part = (found["ap"] or "").lower().replace(".", "")
    if said_part in ("am", "in the morning"):
        late = False
    elif said_part:
        late = True
    elif part:
        late = part != "morning"
    else:
        late = hour <= 7 or hour == 12                               # 8 to 11 is the morning; 12 is noon; 1 to 7 is the afternoon
    return (hour % 12 + (12 if late else 0), minute)


def which_day(day, now, zone, part=None):
    """The day as Luma asks about it: "today", "tomorrow", "on Friday", "on December 16"; with a part of the day,
    "Friday afternoon"."""
    then, today = datetime.datetime.fromtimestamp(day, zone).date(), datetime.datetime.fromtimestamp(now, zone).date()
    away = (then - today).days
    name = "today" if away == 0 else "tomorrow" if away == 1 else then.strftime("%A") if away < 7 else f"{then.strftime('%B')} {then.day}"
    if part:
        return "this " + part if away == 0 else f"{name} {part}"
    return name if away <= 1 else "on " + name


def said_back(event, zone, now=None):
    """The appointment as Luma says it back. The year is said when it isn't this one."""
    start = datetime.datetime.fromtimestamp(event["start"], zone)
    hour = start.strftime("%I").lstrip("0") + (start.strftime(":%M") if start.minute else "") + " " + start.strftime("%p")
    hour = {"12 PM": "noon", "12 AM": "midnight"}.get(hour, hour)
    year = f", {start.year}" if now is not None and start.year != datetime.datetime.fromtimestamp(now, zone).year else ""
    return f"{event['title'][:1].upper() + event['title'][1:]}, {start.strftime('%A, %B')} {start.day}{year} at {hour}"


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
        if safe and agent.clock() - held["at"] <= ASK_LASTS and getattr(agent, "_turn_no", 0) <= held.get("turn", 0) + 1:
            if "event" in held and YES.match(said):
                return agent._make_invite(held["event"])
            if "day" in held:                                        # they were asked "What time on Friday?"
                at = time_said(said, held["day"]["part"])
                start = held["day"]["day"] + at[0] * 3600 + at[1] * 60 if at else 0
                if at and start > agent.clock():
                    return _hold(agent, {"title": held["day"]["title"], "start": float(start), "minutes": held["day"]["minutes"]})
                if at:
                    return {"text": "That time's already gone by. Nothing's on your calendar."}
            if "what" in held and not NO.match(said):                # they were asked "What day and time?"
                again = f"put {held['what']} on my calendar for {said}"
                event = read(again, agent.clock(), agent.zone)
                if event:
                    return _hold(agent, event)
                day = read_day(again, agent.clock(), agent.zone)
                if day:
                    agent._appointment = {"day": day, "at": agent.clock(), "turn": getattr(agent, "_turn_no", 0)}
                    return {"text": f"What time {which_day(day['day'], agent.clock(), agent.zone, day['part'])}?", "asked": True}
            if NO.match(said) and len(said.split()) <= 6:
                return {"text": "Okay. I've left your calendar alone."}
    event = read(said, agent.clock(), agent.zone) if safe else None
    if event:
        return _hold(agent, event)
    day = read_day(said, agent.clock(), agent.zone) if safe else None
    if not day:
        missing = no_such_day(said, agent.clock(), agent.zone) if safe else None
        if missing:                                       # "february 30": nothing is made, and Luma says why
            return {"text": f"I can't find {missing} on the calendar, so I haven't made anything. Tell me the day again and I'll set it up."}
        what = read_what(said, agent.clock(), agent.zone) if safe else None
        if what:                                          # "schedule a haircut" got "Connect your calendar right here (paste its private iCal link)"
            agent._appointment = {"what": what, "at": agent.clock(), "turn": getattr(agent, "_turn_no", 0)}
            return {"text": "Sure. What day and time?", "asked": True}
        return None
    agent._appointment = {"day": day, "at": agent.clock(), "turn": getattr(agent, "_turn_no", 0)}
    return {"text": f"What time {which_day(day['day'], agent.clock(), agent.zone, day['part'])}?", "asked": True}


def _hold(agent, event):
    agent._appointment = {"event": event, "at": agent.clock(), "turn": getattr(agent, "_turn_no", 0)}
    return {"text": f"{said_back(event, agent.zone, agent.clock())}. Put it on your calendar?", "asked": True}
