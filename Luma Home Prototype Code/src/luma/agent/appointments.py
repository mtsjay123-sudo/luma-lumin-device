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
    said = " ".join(str(said or "").split())
    if not said or len(said) > 300 or "?" in said.rstrip("?! "):
        return None
    found = ON_CALENDAR.match(said)
    if found:
        return f"{found['what']} {found['rest']}"
    found = APPOINTMENT.match(said)
    if found:
        return ("appointment " + found["with"]) if found["with"] else found["for"]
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


# A day said as a date: "december 12", "dec 20", "the 14th", "12/18", "the 22nd of december", "the first of january".
# Until Dec 4 none of these was read: "put dentist on my calendar for december 12 at 3pm" was said back as today at
# 3 PM with "for december 12" left in what it's called. A month or a number that's part of what it's called isn't a
# date ("july 4th bbq ... for saturday", "the 5th grade recital", "1/2 marathon training"): a date follows "for", "on",
# "by" or a weekday, or is followed by the time.
MONTHS = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6,
          "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9, "october": 10, "oct": 10,
          "november": 11, "nov": 11, "december": 12, "dec": 12}
NTHS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
        "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15, "sixteenth": 16, "seventeenth": 17,
        "eighteenth": 18, "nineteenth": 19, "twentieth": 20, "twenty-first": 21, "twenty-second": 22, "twenty-third": 23,
        "twenty-fourth": 24, "twenty-fifth": 25, "twenty-sixth": 26, "twenty-seventh": 27, "twenty-eighth": 28, "twenty-ninth": 29,
        "thirtieth": 30, "thirty-first": 31}
_MON = "(?P<month>" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b\.?"
_NTH = r"(?P<nth>\d{1,2}(?:st|nd|rd|th)?|" + "|".join(sorted(NTHS, key=len, reverse=True)) + r")\b"
_WEEKDAY = r"(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?"
_BEFORE = rf"(?:\b(?:for|on|by)\s+(?:{_WEEKDAY},?\s+)?|\b{_WEEKDAY},?\s+)"
_AFTER = (r"(?=\W*(?:$|at\b|@|around\b|in the\b|\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)|noon\b|midnight\b|"
          r"morning\b|afternoon\b|evening\b))")
_YEAR = r"(?:,?\s+(?P<year>20\d{2})\b)?"
DATES = [re.compile(rf"{_BEFORE}(?:the\s+)?{_NTH}\s+of\s+{_MON}{_YEAR}", re.I),                    # "on the 22nd of december"
         re.compile(rf"{_BEFORE}{_MON}\s+(?:the\s+)?{_NTH}{_YEAR}", re.I),                           # "for december 12", "friday december 11"
         re.compile(rf"\b{_MON}\s+(?:the\s+)?{_NTH}{_YEAR}{_AFTER}", re.I),                          # "movers, december 30 at 9am"
         re.compile(rf"{_BEFORE}(?P<m>\d{{1,2}})/(?P<d>\d{{1,2}})(?:/(?P<y>\d{{4}}|\d{{2}}))?(?![\d/])", re.I),   # "for 12/18"
         re.compile(rf"{_BEFORE}the\s+{_NTH}{_AFTER}", re.I)]                                        # "for the 14th at 3pm"


def _date(body, now, zone):
    """The date they named in body and where they said it: (a date, (start, end)). (False, (start, end)) when the day
    they named doesn't exist ("february 30"); (None, None) when no date was said."""
    found = next((m for m in (pattern.search(body) for pattern in DATES) if m), None)
    if not found:
        return None, None
    today, parts = datetime.datetime.fromtimestamp(now, zone).date(), found.groupdict()

    def day_of(year, month, day):
        try:
            return datetime.date(year, month, day)
        except ValueError:
            return None
    if parts.get("m"):
        month, day = int(parts["m"]), int(parts["d"])
        year = int(parts["y"]) + (2000 if parts["y"] and len(parts["y"]) == 2 else 0) if parts.get("y") else None
    else:
        nth = parts["nth"].lower()
        day = NTHS[nth] if nth in NTHS else int(re.match(r"\d+", nth)[0])
        month = MONTHS[parts["month"].lower()] if parts.get("month") else None
        year = int(parts["year"]) if parts.get("year") else None
    if month is None:                                    # "the 14th": this month's, or the next one that has such a day
        tries = [(today.year + (today.month + k - 1) // 12, (today.month + k - 1) % 12 + 1) for k in range(3)]
        named = next((d for d in (day_of(y, m, day) for y, m in tries) if d and d >= today), None)
    elif year is not None:
        named = day_of(year, month, day)
    else:                                                # a date that's gone by this year is next year's
        named = next((d for d in (day_of(today.year, month, day), day_of(today.year + 1, month, day)) if d and d >= today), None)
    return (named if named and named >= today else False), found.span()


def _on_that_date(body, now, zone):
    """(the date, the words left once the date is out, where the date was said) for an ask that names a date; None when it
    names none; False when the day doesn't exist or has gone by."""
    date, span = _date(body, now, zone)
    if date is None:
        return None
    if date is False:
        return False
    return date, body[:span[0]] + " " * (span[1] - span[0]) + body[span[1]:], span


def no_such_day(said, now, zone):
    """The day they asked for, in their words, when it isn't on any calendar ("february 30", "the 32nd"); else None."""
    body = _asked(said)
    if not body:
        return None
    date, span = _date(body, now, zone)
    if date is not False:
        return None
    words = re.sub(rf"^(?:(?:for|on|by)\s+)?(?:{_WEEKDAY},?\s+)?", "", body[span[0]:span[1]].strip(), flags=re.I).strip()
    return re.sub(r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b", lambda m: m[1].capitalize(), words, flags=re.I)


def read(said, now, zone):
    """What they asked to have on their calendar: {"title", "start", "minutes"}, or None when this isn't that."""
    from luma.agent.later_mail import when
    body = _asked(said)
    if not body or not CLOCK.search(" ".join(str(said or "").split())):
        return None
    dated = _on_that_date(body, now, zone)
    if dated is False:
        return None
    if dated:
        date, rest, span = dated
        due, spans = when(rest, now, zone)               # only the time of day is taken from it
        if not due or not spans:
            return None
        at = datetime.datetime.fromtimestamp(due, zone)
        due, spans = datetime.datetime(date.year, date.month, date.day, at.hour, at.minute, tzinfo=zone).timestamp(), [span] + list(spans)
    else:
        due, spans = when(body, now, zone)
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


def read_day(said, now, zone):
    """An ask with a day and no clock time: {"title", "day" (that day's midnight), "part" (the part of the day they
    named, or None), "minutes"}. None when this isn't that."""
    from luma.agent.later_mail import when
    body = _asked(said)
    if not body or CLOCK.search(" ".join(str(said or "").split())):
        return None
    dated = _on_that_date(body, now, zone)
    if dated is False:
        return None
    if dated:
        date, rest, span = dated
        _, more = when(rest, now, zone)                  # a part of the day they named too ("in the evening")
        due, spans = datetime.datetime(date.year, date.month, date.day, tzinfo=zone).timestamp(), [span] + list(more or [])
    else:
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
        return None
    agent._appointment = {"day": day, "at": agent.clock(), "turn": getattr(agent, "_turn_no", 0)}
    return {"text": f"What time {which_day(day['day'], agent.clock(), agent.zone, day['part'])}?", "asked": True}


def _hold(agent, event):
    agent._appointment = {"event": event, "at": agent.clock(), "turn": getattr(agent, "_turn_no", 0)}
    return {"text": f"{said_back(event, agent.zone, agent.clock())}. Put it on your calendar?", "asked": True}
