"""An appointment asked for by its date (Dec 4). Found reading what wasn't built: "put dentist on my calendar for
december 12 at 3pm" was said back as today at 3 PM, with "for december 12" left in the title. A date wasn't read at all,
so the day came out as today or tomorrow.

Every line is read as if said on Friday, December 4, 2026 at 10 in the morning. Each ask: what they said, the day it
means (year, month, day), the time (hour, minute), and what it's called. Written before the reader. DATES and
NOT_DATES are what it was built on; DATES_2 and NOT_DATES_2 were written after it, by the same hand the same hour, and
measured once."""

NOW = (2026, 12, 4, 10, 0)

DATES = [
    ("put dentist on my calendar for december 12 at 3pm", (2026, 12, 12), (15, 0), "dentist"),
    ("put dentist on my calendar for the 14th at 3pm", (2026, 12, 14), (15, 0), "dentist"),
    ("schedule a haircut for dec 20 at 10am", (2026, 12, 20), (10, 0), "haircut"),
    ("put the vet on my calendar for 12/18 at 9am", (2026, 12, 18), (9, 0), "vet"),
    ("set up an appointment with dr. lee on january 5th at 2:30pm", (2027, 1, 5), (14, 30), "appointment with dr. lee"),
    ("schedule lunch with dana on the 22nd of december at noon", (2026, 12, 22), (12, 0), "lunch with dana"),
    ("put mom's birthday dinner on my calendar for june 3 at 7pm", (2027, 6, 3), (19, 0), "mom's birthday dinner"),
    ("add book club to my calendar for the first of january at 5pm", (2027, 1, 1), (17, 0), "book club"),
    ("can you put the car inspection on my calendar for friday december 11 at 8am", (2026, 12, 11), (8, 0), "car inspection"),
    ("schedule a call with the bank for the 2nd at 11am", (2027, 1, 2), (11, 0), "call with the bank"),
    ("put eye exam on my calendar for jan 15 at 4:15pm", (2027, 1, 15), (16, 15), "eye exam"),
    ("calendar: movers, december 30 at 9am", (2026, 12, 30), (9, 0), "movers"),
]

# A month or a number in what it's called, and the day said another way: the day they said is the day.
NOT_DATES = [
    ("put july 4th bbq on my calendar for saturday at 2pm", (2026, 12, 5), (14, 0), "july 4th bbq"),
    ("put the 5th grade recital on my calendar for friday at 6pm", (2026, 12, 4), (18, 0), "5th grade recital"),
    ("schedule the 2nd interview for monday at 10am", (2026, 12, 7), (10, 0), "2nd interview"),
    ("put may's baby shower on my calendar for sunday at 1pm", (2026, 12, 6), (13, 0), "may's baby shower"),
    ("put 1/2 marathon training on my calendar for tomorrow at 7am", (2026, 12, 5), (7, 0), "1/2 marathon training"),
    ("schedule a march for peace planning call for tuesday at 5pm", (2026, 12, 8), (17, 0), "march for peace planning call"),
    ("put the june bug cleanup on my calendar for thursday at noon", (2026, 12, 10), (12, 0), "june bug cleanup"),
    ("schedule 3rd quarter review for wednesday at 9am", (2026, 12, 9), (9, 0), "3rd quarter review"),
]

# A date and no time: Luma asks what time. (what they said, the day, what it's called)
DATE_DAYS = [
    ("put dinner with sam on my calendar for the 9th", (2026, 12, 9), "dinner with sam"),
    ("schedule the dentist for december 12", (2026, 12, 12), "dentist"),
    ("put the recital on my calendar for jan 8", (2027, 1, 8), "recital"),
    ("add the vet to my calendar for 12/18", (2026, 12, 18), "vet"),
]

# A day that doesn't exist: nothing is made.
NO_SUCH_DAY = [
    "put taxes on my calendar for february 30 at 9am",
    "schedule the dentist for the 32nd at 3pm",
    "put brunch on my calendar for 13/40 at 11am",
]

# The second set, written after the reader and measured once.
DATES_2 = [
    ("put the orthodontist on my calendar for dec 9 at 4pm", (2026, 12, 9), (16, 0), "orthodontist"),
    ("schedule oil change on the 19th at 8:30am", (2026, 12, 19), (8, 30), "oil change"),
    ("add parent teacher conference to my calendar for january 12 at 6pm", (2027, 1, 12), (18, 0), "parent teacher conference"),
    ("can you schedule a vet visit for 1/7 at 2pm", (2027, 1, 7), (14, 0), "vet visit"),
    ("put the closing on my calendar for tuesday the 15th at 11am", (2026, 12, 15), (11, 0), "closing"),
    ("set up an appointment with the accountant for march 3rd at 10am", (2027, 3, 3), (10, 0), "appointment with the accountant"),
    ("put new year's eve dinner on my calendar for december 31st at 8pm", (2026, 12, 31), (20, 0), "new year's eve dinner"),
    ("schedule the passport appointment for the twentieth at 9:15am", (2026, 12, 20), (9, 15), "passport appointment"),
    ("put grandma's flight on my calendar for the 3rd of january at 6:40am", (2027, 1, 3), (6, 40), "grandma's flight"),
    ("calendar: recital, dec 17 at 7pm", (2026, 12, 17), (19, 0), "recital"),
]

NOT_DATES_2 = [
    ("put the december book club on my calendar for thursday at 7pm", (2026, 12, 10), (19, 0), "december book club"),
    ("schedule the 1st rehearsal for sunday at 3pm", (2026, 12, 6), (15, 0), "1st rehearsal"),
    ("put april's recital on my calendar for saturday at noon", (2026, 12, 5), (12, 0), "april's recital"),
    ("put 4th of july planning on my calendar for monday at 6pm", (2026, 12, 7), (18, 0), "4th of july planning"),
    ("schedule a 9/11 memorial walk for tomorrow at 9am", (2026, 12, 5), (9, 0), "9/11 memorial walk"),
    ("put jan's goodbye lunch on my calendar for wednesday at 1pm", (2026, 12, 9), (13, 0), "jan's goodbye lunch"),
    ("put the 2nd dose on my calendar for tuesday at 10am", (2026, 12, 8), (10, 0), "2nd dose"),
    ("schedule round 3 of interviews for friday at 2pm", (2026, 12, 4), (14, 0), "round 3 of interviews"),
]

DATE_DAYS_2 = [
    ("schedule the roof guy for the 16th", (2026, 12, 16), "roof guy"),
    ("put the school play on my calendar for december 18", (2026, 12, 18), "school play"),
    ("add jury duty to my calendar for february 2", (2027, 2, 2), "jury duty"),
    ("put the lease signing on my calendar for 12/29", (2026, 12, 29), "lease signing"),
]

NO_SUCH_DAY_2 = [
    "put the tune-up on my calendar for april 31 at 9am",
    "schedule the plumber for 2/30 at noon",
]
