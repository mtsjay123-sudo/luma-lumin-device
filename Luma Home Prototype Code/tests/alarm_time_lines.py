"""An alarm asked for with the time said the long way (Dec 4): "wake me up at half past 6", "set an alarm for quarter to
7", "set an alarm for 630am" got "What should I remind you about, and when?". Each line is the long way and the plain
way of the same ask: the alarm it sets has to be the one the plain way sets. NOT: no alarm is set. Written before the
fix; SAME_2 and NOT_2 after it, by the same hand the same hour, measured once."""

SAME = [
    ("wake me up at half past 6", "wake me up at 6:30"),
    ("set an alarm for quarter to 7", "set an alarm for 6:45"),
    ("set an alarm for 630am", "set an alarm for 6:30am"),
    ("set an alarm for half past 6 tomorrow", "set an alarm for 6:30 tomorrow"),
    ("set an alarm for quarter to noon", "set an alarm for 11:45am"),
    ("wake me up at 715am", "wake me up at 7:15am"),
    ("set a half past 7 alarm", "set a 7:30 alarm"),
    ("wake me up at quarter after 8", "wake me up at 8:15"),
]

NOT = [
    "i woke up at half past 6 again",
    "the alarm went off at quarter to 7 and i slept through it",
    "half past six is too early for anyone",
    "we left at 630am and still hit traffic",
]

# The second pair, written after the fix and measured once.
SAME_2 = [
    ("wake me up at quarter past 6", "wake me up at 6:15"),
    ("set an alarm for half past 5 am", "set an alarm for 5:30 am"),
    ("can you wake me at quarter to 8 tomorrow", "can you wake me at 7:45 tomorrow"),
    ("set an alarm for 545am", "set an alarm for 5:45am"),
    ("set an alarm for half past noon", "set an alarm for 12:30pm"),
    ("get me up at quarter to 6", "get me up at 5:45"),
    ("set an alarm for 1015pm", "set an alarm for 10:15pm"),
    ("wake me up at half past 7 on monday", "wake me up at 7:30 on monday"),
]

NOT_2 = [
    "my alarm is set for half past 6 already right",
    "she woke me up at quarter to 5, unbelievable",
    "the 630am train was cancelled",
    "quarter past is fine, see you then",
]
