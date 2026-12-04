"""A timer asked for the way people ask (Dec 4). With no brain, "set a timer for half an hour", "set a timer for an
hour and a half" and "set a 20 minute timer for the pasta" all got "How long should the timer be?": the code that
starts a timer read only a whole number and a unit, in two word orders.

ASKS: what they said, how many seconds, and its name when they gave one. NOT: no timer is started. Written before the
reader. ASKS_2 and NOT_2 were written after it, by the same hand the same hour, and measured once."""

ASKS = [
    ("set a timer for half an hour", 1800, None),
    ("set a timer for an hour and a half", 5400, None),
    ("timer for two and a half minutes", 150, None),
    ("set a timer for 5 and a half minutes", 330, None),
    ("set a 20 minute timer for the pasta", 1200, "pasta"),
    ("set a timer for ten minutes", 600, None),
    ("timer 15 minutes", 900, None),
    ("start a timer for 1 hour and 15 minutes", 4500, None),
    ("set a timer for 2 hours 30 minutes", 9000, None),
    ("can you set a timer for 45 minutes", 2700, None),
    ("set a pasta timer for 12 minutes", 720, "pasta"),
    ("set a timer for 90 seconds please", 90, None),
    ("put a timer on for 20 minutes", 1200, None),
    ("give me a 3 minute timer", 180, None),
    ("set a timer for a minute and a half", 90, None),
    ("20 minute timer", 1200, None),
]

NOT = [
    "i set a timer for 20 minutes and still burned the rice",
    "the timer went off an hour and a half ago",
    "what's a good timer app",
    "set a timer",
    "my half an hour run felt great",
    "the oven timer is broken",
    "do you think 20 minutes is enough time",
    "remind me in half an hour to check the oven",
    "how do timers work on you",
    "i need 20 minutes to myself",
]

# The second pair, written after the reader and measured once.
ASKS_2 = [
    ("set a timer for 25 minutes", 1500, None),
    ("start a 10 minute egg timer", 600, "egg"),
    ("hey luma set a timer for an hour", 3600, None),
    ("timer for 30 seconds", 30, None),
    ("could you start a timer for three and a half minutes", 210, None),
    ("set another timer for 8 minutes", 480, None),
    ("set a laundry timer for 1 hour 10 minutes", 4200, "laundry"),
    ("please set a 45 second timer", 45, None),
    ("set a timer for 1.5 hours", 5400, None),
    ("set a timer for fifteen minutes for the cookies", 900, "cookies"),
    ("start a five minute timer", 300, None),
    ("set the timer for 40 mins", 2400, None),
]

NOT_2 = [
    "we set a timer for an hour and nobody heard it",
    "is 20 minutes a long time for a timer",
    "the 10 minute timer on the microwave is stuck",
    "cancel the timer",
    "how much time is left on the timer",
    "i'll time myself for an hour tomorrow",
    "set a reminder for 20 minutes from now",
    "an hour and a half is too long for a nap",
]
