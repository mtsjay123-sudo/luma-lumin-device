"""A whole reminder taken for a sentence cut off (Dec 4). "remind me tomorrow at 9 to email the landlord" got "You got
cut off after 'to email the landlord'. What should I tell them?" and nothing was set: a reminder whose thing to do is
to email, text or tell somebody, with the time said first, was read as the start of an email.

Read as if said on Friday, December 4, 2026 at 10 in the morning, through a whole Luma with no brain. WHOLE: what they
said, the day, the time, what it's about. CUT: really cut off, so nothing is kept and Luma asks them to finish.
Written before the fix; WHOLE_2 and CUT_2 after it, by the same hand the same hour, measured once."""

NOW = (2026, 12, 4, 10, 0)

WHOLE = [
    ("remind me tomorrow at 9 to email the landlord", (2026, 12, 5), (9, 0), "email the landlord"),
    ("remind me monday morning to email the landlord", (2026, 12, 7), (9, 0), "email the landlord"),
    ("remind me on monday to text sam", (2026, 12, 7), (9, 0), "text sam"),
    ("remind me at 5 to tell mom", (2026, 12, 4), (17, 0), "tell mom"),
    ("remind me tonight to message the group", (2026, 12, 4), (20, 0), "message the group"),
    ("remind me first thing monday to email the landlord", (2026, 12, 7), (9, 0), "email the landlord"),
    ("remind me at noon to text dana back", (2026, 12, 4), (12, 0), "text dana back"),
    ("remind me friday at 3 to let the dog out", (2026, 12, 4), (15, 0), "let the dog out"),
]

CUT = [
    "remind me to",
    "remind me tomorrow to",
    "remind me to email the",
    "remind me at 5 to tell",
    "remind me to text my",
    "remind me about",
    "remind me to call and",
    "remind me tomorrow at 9 to email",
]

# The second pair, written after the fix and measured once.
WHOLE_2 = [
    ("remind me tomorrow at 8am to text coach", (2026, 12, 5), (8, 0), "text coach"),
    ("remind me at 6 to tell the kids", (2026, 12, 4), (18, 0), "tell the kids"),
    ("remind me sunday to email grandma", (2026, 12, 6), (9, 0), "email grandma"),
    ("can you remind me tonight to message priya", (2026, 12, 4), (20, 0), "message priya"),
    ("remind me in an hour to let maintenance in", (2026, 12, 4), (11, 0), "let maintenance in"),
    ("remind me on the 9th to email hr", (2026, 12, 9), (9, 0), "email hr"),
    ("don't let me forget to text my sister tomorrow", (2026, 12, 5), (9, 0), "text my sister"),
    ("remind me monday at 10 to tell jordan about the keys", (2026, 12, 7), (10, 0), "tell jordan about the keys"),
]

CUT_2 = [
    "remind me tomorrow to text",
    "remind me to email my",
    "remind me at 7 to ask",
    "remind me to tell her about the",
    "remind me on monday to",
    "remind me to send",
]
