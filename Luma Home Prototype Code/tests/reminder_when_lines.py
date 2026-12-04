"""More ways of saying when (Dec 4). After a reminder asked for by its date turned out to ring on the wrong day, the
same reader was tried on other ordinary ways of saying when, through a whole Luma with no brain. Four more answered
"Got it" and were set for the wrong time: "the day after tomorrow at 9am" (set for tomorrow), "a week from today at
noon" (today), "in an hour and a half" (one hour), "in 3 days at 2pm" (10 AM: the 2pm ignored).

Every line is read as if said on Friday, December 4, 2026 at 10 in the morning. Each: what they said, the day it should
ring (year, month, day), the time (hour, minute), and what it's about. Written before the fix. WHEN and SAME are what
it was built on; WHEN_2 and SAME_2 were written after it, by the same hand the same hour, and measured once."""

NOW = (2026, 12, 4, 10, 0)

WHEN = [
    ("remind me the day after tomorrow at 9am to call mom", (2026, 12, 6), (9, 0), "call mom"),
    ("remind me in an hour and a half to flip the laundry", (2026, 12, 4), (11, 30), "flip the laundry"),
    ("remind me a week from today at noon to check the mail", (2026, 12, 11), (12, 0), "check the mail"),
    ("remind me in 3 days at 2pm to follow up", (2026, 12, 7), (14, 0), "follow up"),
    ("remind me at half past 5 to leave", (2026, 12, 4), (17, 30), "leave"),
    ("remind me at quarter to 9 to log on", (2026, 12, 4), (20, 45), "log on"),
    ("remind me at 530pm to start dinner", (2026, 12, 4), (17, 30), "start dinner"),
    ("remind me two weeks from friday at 10am to renew the lease", (2026, 12, 18), (10, 0), "renew the lease"),
    ("remind me a week from tomorrow to call the dentist", (2026, 12, 12), (9, 0), "call the dentist"),
    ("remind me in two and a half hours to take the bread out", (2026, 12, 4), (12, 30), "take the bread out"),
    ("remind me the day after tomorrow to water the plants", (2026, 12, 6), (9, 0), "water the plants"),
    ("remind me first thing tomorrow to call the bank", (2026, 12, 5), (9, 0), "call the bank"),
]

# The same words in what it's about, and the time said plainly: these were right before and have to stay right.
SAME = [
    ("remind me to buy half a dozen eggs at 5", (2026, 12, 4), (17, 0), "buy half a dozen eggs"),
    ("remind me at 3pm to give sam a quarter for the meter", (2026, 12, 4), (15, 0), "give sam a quarter for the meter"),
    ("remind me tomorrow at 9am about the day after the wedding", (2026, 12, 5), (9, 0), "the day after the wedding"),
    ("remind me at 6 to watch the first thing on my list", (2026, 12, 4), (18, 0), "watch the first thing on my list"),
    ("remind me friday at 3pm to send the half year report", (2026, 12, 4), (15, 0), "send the half year report"),
    ("remind me in an hour to take a half tablet", (2026, 12, 4), (11, 0), "take a half tablet"),
    ("remind me next friday at 3pm to call the vet", (2026, 12, 11), (15, 0), "call the vet"),
    ("remind me in two weeks to renew the lease", (2026, 12, 18), (10, 0), "renew the lease"),
]

# The second pair, written after the fix and measured once.
WHEN_2 = [
    ("remind me the day after tomorrow at 6pm to pick up the dry cleaning", (2026, 12, 6), (18, 0), "pick up the dry cleaning"),
    ("remind me in a day and a half to check the dough", (2026, 12, 5), (22, 0), "check the dough"),
    ("remind me three weeks from today to book flights", (2026, 12, 25), (9, 0), "book flights"),
    ("remind me in 2 days at 8am to move the car", (2026, 12, 6), (8, 0), "move the car"),
    ("remind me at quarter past 4 to pick up the kids", (2026, 12, 4), (16, 15), "pick up the kids"),
    ("remind me at half past 11 to take the pill", (2026, 12, 4), (11, 30), "take the pill"),
    ("remind me at 1145am to join the call", (2026, 12, 4), (11, 45), "join the call"),
    ("remind me a week from monday at 9am about the audit", (2026, 12, 14), (9, 0), "the audit"),
    ("remind me in one week at 5pm to pay the sitter", (2026, 12, 11), (17, 0), "pay the sitter"),
    ("remind me first thing monday to email the landlord", (2026, 12, 7), (9, 0), "email the landlord"),
    ("remind me in an hour and a half about the laundry", (2026, 12, 4), (11, 30), "the laundry"),
    ("remind me at quarter to noon to stretch", (2026, 12, 4), (11, 45), "stretch"),
]

SAME_2 = [
    ("remind me at 4 to cut the cake in half", (2026, 12, 4), (16, 0), "cut the cake in half"),
    ("remind me at 7pm to watch the first half", (2026, 12, 4), (19, 0), "watch the first half"),
    ("remind me saturday at 10am to give dana a quarter of the cake", (2026, 12, 5), (10, 0), "give dana a quarter of the cake"),
    ("remind me in 20 minutes to check the 3 day forecast", (2026, 12, 4), (10, 20), "check the 3 day forecast"),
    ("remind me at 9pm to set the alarm for half past six", (2026, 12, 4), (21, 0), "set the alarm for half past six"),
    ("remind me tomorrow morning to do first things first", (2026, 12, 5), (9, 0), "do first things first"),
    ("remind me monday at 2pm to plan the week after next", (2026, 12, 7), (14, 0), "plan the week after next"),
    ("remind me at 5 to pay sam back the 20 bucks", (2026, 12, 4), (17, 0), "pay sam back the 20 bucks"),
]
