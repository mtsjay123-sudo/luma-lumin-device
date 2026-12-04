"""A reminder that repeats must never quietly become a one-time one (Dec 4). "every other day at 9am remind me to water
the plants" answered "Got it. I'll remind you about every other day to water the plants tomorrow at 9 AM" and set one
reminder. And once times said the long way were read (the same day), "remind me every day at quarter to 9 to take my
meds" went from being asked when to one reminder that night: found an hour later by trying it.

Read as if said on Friday, December 4, 2026 at 10 in the morning, through a whole Luma with no brain.
REPEATS: what they said, the days it repeats on (Monday is 0; none means every day), and the time. These become a task
that repeats. CANT: Luma can't repeat that way yet, so nothing at all is set and it says so, never a one-time
reminder. ONCE: an ordinary one-time reminder with "every" in it, set as before. Written before the fix; the _2 sets
after it, by the same hand the same hour, measured once."""

REPEATS = [
    ("remind me every day at quarter to 9 to take my meds", [], "08:45"),
    ("every weekday at half past 8 tell me the weather", [0, 1, 2, 3, 4], "08:30"),
    ("every night at half past 9 remind me to lock the door", [], "21:30"),
    ("remind me every monday at 630am to take the bins out", [0], "06:30"),
    ("every weekday at 8, tell me the weather", [0, 1, 2, 3, 4], "08:00"),
    ("remind me to call mom every sunday at 6", [6], "18:00"),
    ("remind me every day to take my meds", [], "09:00"),
    ("every friday at noon remind me to submit my timesheet", [4], "12:00"),
]

CANT = [
    "every other day at 9am remind me to water the plants",
    "on the first of every month remind me to pay rent",
    "every 15th remind me to pay the card",
    "remind me every two weeks to change the filter",
    "remind me every other friday at 5pm to send the invoice",
    "remind me monthly to check the smoke alarm",
]

ONCE = [
    ("remind me at 5 to check every door", (2026, 12, 4), (17, 0), "check every door"),
    ("remind me tomorrow at 9am to thank everyone", (2026, 12, 5), (9, 0), "thank everyone"),
    ("remind me tonight to text everybody the address", (2026, 12, 4), (20, 0), "text everybody the address"),
    ("remind me at noon to back up every photo", (2026, 12, 4), (12, 0), "back up every photo"),
]

# The second sets, written after the fix and measured once.
REPEATS_2 = [
    ("every morning at quarter past 7 tell me the weather", [], "07:15"),
    ("remind me every weekday at half past 5 to log my hours", [0, 1, 2, 3, 4], "17:30"),
    ("every sunday at 1030am remind me to call grandma", [6], "10:30"),
    ("remind me every night at quarter to 10 to take my pill", [], "21:45"),
    ("every saturday at 9, remind me to water the garden", [5], "09:00"),
    ("remind me every evening to stretch", [], "18:00"),
]

CANT_2 = [
    "remind me every three days to check the dough starter",
    "every other week remind me to wash the sheets",
    "remind me on the 1st of every month to pay the mortgage",
    "remind me weekly to call my sister",
    "each month remind me to check my credit score",
]

ONCE_2 = [
    ("remind me at 3pm to email everyone the agenda", (2026, 12, 4), (15, 0), "email everyone the agenda"),
    ("remind me tomorrow at 8am to take my daily vitamin", (2026, 12, 5), (8, 0), "take my daily vitamin"),
    ("remind me at 6 to read the weekly report", (2026, 12, 4), (18, 0), "read the weekly report"),
    ("remind me tonight to check every window", (2026, 12, 4), (20, 0), "check every window"),
]
