"""A reminder asked for by its date (Dec 4). "remind me on december 12 at 3pm to call the vet" answered "Got it. I'll
remind you about december 12 to call the vet at 3 PM" and set it for today at 3 PM: eight days early, and nothing on
the 12th. The reader of days and times (later_mail.when) knew weekdays and "tomorrow" and no dates.

Every line is read as if said on Friday, December 4, 2026 at 10 in the morning, through a whole Luma with no brain.
Each: what they said, the day it should ring (year, month, day), the time (hour, minute), and what it's about.
Written before the reader. DATES and NOT_DATES are what it was built on; DATES_2 and NOT_DATES_2 were written after
it, by the same hand the same hour, and measured once."""

NOW = (2026, 12, 4, 10, 0)

DATES = [
    ("remind me on december 12 at 3pm to call the vet", (2026, 12, 12), (15, 0), "call the vet"),
    ("remind me to call the vet on december 12 at 3pm", (2026, 12, 12), (15, 0), "call the vet"),
    ("remind me on the 14th at 9am to pay rent", (2026, 12, 14), (9, 0), "pay rent"),
    ("remind me to renew my passport on jan 5 at noon", (2027, 1, 5), (12, 0), "renew my passport"),
    ("remind me on 12/18 at 8am about the school play", (2026, 12, 18), (8, 0), "the school play"),
    ("set a reminder for december 20 at 10am to pick up the cake", (2026, 12, 20), (10, 0), "pick up the cake"),
    ("remind me december 12 to call the vet", (2026, 12, 12), (9, 0), "call the vet"),
    ("remind me to wish mom happy birthday on june 3", (2027, 6, 3), (9, 0), "wish mom happy birthday"),
    ("remind me by march 1 to file my taxes", (2027, 3, 1), (9, 0), "file my taxes"),
    ("remind me on friday december 11 at 8am about the inspection", (2026, 12, 11), (8, 0), "the inspection"),
    ("don't let me forget the recital on the 17th at 6pm", (2026, 12, 17), (18, 0), "the recital"),
    ("remind me on the 22nd of december at 4pm to pick up grandma", (2026, 12, 22), (16, 0), "pick up grandma"),
]

# A month or a number in what it's about, and the day said another way: the day they said is the day.
NOT_DATES = [
    ("remind me to buy july 4th decorations tomorrow at 9am", (2026, 12, 5), (9, 0), "buy july 4th decorations"),
    ("remind me about the may 5 deadline on monday at 10am", (2026, 12, 7), (10, 0), "the may 5 deadline"),
    ("remind me to pay the 2nd installment on friday at noon", (2026, 12, 4), (12, 0), "pay the 2nd installment"),
    ("remind me to book a table for 4 on saturday at 7pm", (2026, 12, 5), (19, 0), "book a table for 4"),
    ("remind me to watch the 9/11 documentary tonight at 8", (2026, 12, 4), (20, 0), "watch the 9/11 documentary"),
    ("remind me at 5 to call sam on the 3rd floor", (2026, 12, 4), (17, 0), "call sam on the 3rd floor"),
    ("remind me to add 1/2 cup of sugar in 10 minutes", (2026, 12, 4), (10, 10), "add 1/2 cup of sugar"),
    ("remind me to ask jan about the march numbers tomorrow at 9am", (2026, 12, 5), (9, 0), "ask jan about the march numbers"),
]

# The second pair, written after the reader and measured once.
DATES_2 = [
    ("remind me on dec 15 at 7am to take out the recycling", (2026, 12, 15), (7, 0), "take out the recycling"),
    ("remind me to send the rent check on the 28th at 10am", (2026, 12, 28), (10, 0), "send the rent check"),
    ("can you remind me on january 2 at 9am to cancel the trial", (2027, 1, 2), (9, 0), "cancel the trial"),
    ("remind me to call grandpa on the 25th", (2026, 12, 25), (9, 0), "call grandpa"),
    ("set a reminder for 12/21 at 5pm to wrap presents", (2026, 12, 21), (17, 0), "wrap presents"),
    ("remind me on tuesday the 8th at noon about the dentist", (2026, 12, 8), (12, 0), "the dentist"),
    ("remind me february 14 to book the restaurant", (2027, 2, 14), (9, 0), "book the restaurant"),
    ("ping me on the 30th at 8pm to back up my phone", (2026, 12, 30), (20, 0), "back up my phone"),
    ("remind me to renew the car registration by april 1", (2027, 4, 1), (9, 0), "renew the car registration"),
    ("remind me on the first of january at 10am to start the budget", (2027, 1, 1), (10, 0), "start the budget"),
]

NOT_DATES_2 = [
    ("remind me to order the december newsletter proofs tomorrow at 2pm", (2026, 12, 5), (14, 0), "order the december newsletter proofs"),
    ("remind me to pick up 2/3 of the order on monday at 4pm", (2026, 12, 7), (16, 0), "pick up 2/3 of the order"),
    ("remind me about april's party tonight at 7", (2026, 12, 4), (19, 0), "april's party"),
    ("remind me to finish the 1st draft on sunday at 3pm", (2026, 12, 6), (15, 0), "finish the 1st draft"),
    ("remind me in 20 minutes to check on may", (2026, 12, 4), (10, 20), "check on may"),
    ("remind me to buy 12 eggs tomorrow at 10am", (2026, 12, 5), (10, 0), "buy 12 eggs"),
    ("remind me to email the june invoices on wednesday at 9am", (2026, 12, 9), (9, 0), "email the june invoices"),
    ("remind me at 6 to move the car for the 4th street cleaning", (2026, 12, 4), (18, 0), "move the car for the 4th street cleaning"),
]
