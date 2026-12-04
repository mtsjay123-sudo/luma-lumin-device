"""A day said as a date: "december 12", "dec 20", "the 14th", "12/18", "the 22nd of december", "the first of january".

Until Dec 4 nothing in Luma read one. The reader of days and times (later_mail.when) knew weekdays, "tomorrow" and
clock times, so "remind me on december 12 at 3pm to call the vet" answered "Got it" and rang today at 3 PM, and "put
dentist on my calendar for december 12 at 3pm" was said back as today. This is the one reader, used by reminders, by
when an email goes out, and by appointments.

A month or a number that's part of what the thing is about isn't a date ("july 4th decorations ... tomorrow", "the 5th
grade recital", "1/2 cup", "a table for 4"): a date follows "for", "on", "by" or a weekday, or is followed by the time,
"to", "about" or the end. A date that's gone by this year is next year's; "the 14th" is this month's or the next
month that has one. A day that doesn't exist ("february 30") is told apart from no date at all."""
from __future__ import annotations

import datetime
import re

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
_THEN = _AFTER[:-2] + r"|to\b|about\b|that\b|so\b))"      # ... or what it's for: "december 12 to call the vet", "on 12/18 about the play"
_YEAR = r"(?:,?\s+(?P<year>20\d{2})\b)?"
DATES = [re.compile(rf"{_BEFORE}(?:the\s+)?{_NTH}\s+of\s+{_MON}{_YEAR}", re.I),                    # "on the 22nd of december"
         re.compile(rf"{_BEFORE}{_MON}\s+(?:the\s+)?{_NTH}{_YEAR}", re.I),                           # "for december 12", "friday december 11"
         re.compile(rf"\b{_MON}\s+(?:the\s+)?{_NTH}{_YEAR}{_THEN}", re.I),                           # "movers, december 30 at 9am"
         re.compile(rf"{_BEFORE}(?P<m>\d{{1,2}})/(?P<d>\d{{1,2}})(?:/(?P<y>\d{{4}}|\d{{2}}))?(?![\d/]){_THEN}", re.I),   # "for 12/18 at 9am", never "for 1/2 cup"
         re.compile(rf"{_BEFORE}the\s+{_NTH}{_THEN}", re.I)]                                         # "for the 14th at 3pm", never "on the 3rd floor"


def named(body, now, zone, past=False):
    """The date they named in body and where they said it: (a date, (start, end)). (False, (start, end)) when the day
    they named doesn't exist ("february 30"); (None, None) when no date was said. past: they're asking about a day
    that's been ("what did I say on december 4"), so it's the latest such day up to today, never one still to come."""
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
    if past:
        if month is None:                                # "the 14th": this month's if it's been, else the last month that had one
            tries = [(today.year + (today.month - k - 1) // 12, (today.month - k - 1) % 12 + 1) for k in range(3)]
            named = next((d for d in (day_of(y, m, day) for y, m in tries) if d and d <= today), None)
        elif year is not None:
            named = day_of(year, month, day)
        else:
            named = next((d for d in (day_of(today.year, month, day), day_of(today.year - 1, month, day)) if d and d <= today), None)
        return (named if named and named <= today else False), found.span()
    if month is None:                                    # "the 14th": this month's, or the next one that has such a day
        tries = [(today.year + (today.month + k - 1) // 12, (today.month + k - 1) % 12 + 1) for k in range(3)]
        named = next((d for d in (day_of(y, m, day) for y, m in tries) if d and d >= today), None)
    elif year is not None:
        named = day_of(year, month, day)
    else:                                                # a date that's gone by this year is next year's
        named = next((d for d in (day_of(today.year, month, day), day_of(today.year + 1, month, day)) if d and d >= today), None)
    return (named if named and named >= today else False), found.span()


def missing(text, now, zone):
    """The day they named, in their words, when it isn't on any calendar ("February 30", "the 32nd"); else None."""
    date, span = named(text, now, zone)
    if date is not False:
        return None
    words = re.sub(rf"^(?:(?:for|on|by)\s+)?(?:{_WEEKDAY},?\s+)?", "", text[span[0]:span[1]].strip(), flags=re.I).strip()
    return re.sub(r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b", lambda m: m[1].capitalize(), words, flags=re.I)
