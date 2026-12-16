"""Lines for "a brain's action has to be one they asked for" (Dec 16, the owner's first real talk with the Mac app).

What happened, on the stock 4B answering in one trip: "I didn't hear the timer go off." cancelled the running timer;
"Let me know what is done" tried to text nobody and Luma said "recipient must be nonempty text of at most 2000
characters."; "make one for five seconds then" got "I'll just set it right now" and no timer; "What about the five
seconds on me?" (heard for "one") got a timer called "5 PM" nobody asked for; "Save a timer for 5.30 on my calendar"
became a countdown of 5 minutes 30 seconds.

The first group of each is what the readers were built on; the `_2` group was written afterwards and counted once.
"""

# They ask for a timer to be stopped, paused or carried on: (what they said, the action a brain may take).
CONTROL = [
    ("cancel the timer", "cancel"),
    ("stop that timer please", "cancel"),
    ("you can kill the timer now", "cancel"),
    ("never mind the timer", "cancel"),
    ("turn the timer off", "cancel"),
    ("get rid of the pasta timer", "cancel"),
    ("pause the timer", "pause"),
    ("hold the timer for a sec", "pause"),
    ("resume the timer", "resume"),
    ("okay start the timer back up", "resume"),
]
# They talk about a timer and ask for nothing to be stopped: a brain that reaches for cancel is told no.
NOT_CONTROL = [
    "I didn't hear the timer go off.",
    "did the timer go off yet",
    "how long is left on the timer",
    "where is the timer saved at",
    "tell me when the timer is set",
    "was that the timer or my phone",
    "i can't see the timer anywhere",
    "the timer is so quiet",
    "what does the timer sound like",
    "is the timer still going",
]

# They ask for a message to someone.
MESSAGE = [
    "text sam that i'm running late",
    "send my sister a message saying happy birthday",
    "tell mom i'll call her tonight",
    "let dana know the keys are under the mat",
    "message the group that dinner's at 7",
    "can you reply to jordan and say yes",
    "shoot alex a text",
    "ask priya if she's free saturday",
]
# They don't: a brain that reaches for the texting tool here talks instead.
NOT_MESSAGE = [
    "Let me know what is done",
    "let me know when it's done",
    "tell me when the timer is set",
    "tell me a joke",
    "let me know how it goes",
    "what did you do",
    "ask me anything",
    "tell me what you think",
]

# A length said somewhere in what they said, with a timer in the talk: (what they said, seconds).
LENGTH = [
    ("And what, where, where, where, I hear that, what, I hear it in the chat, make, actually make one for five seconds "
     "then so I can see how, where it comes from.", 5),
    ("What about the five seconds on me?", 5),
    ("ok do another one for ten minutes", 600),
    ("set it for 2 minutes instead", 120),
    ("try one for thirty seconds", 30),
    ("make that an hour and a half", 5400),
    ("start one for 45 secs", 45),
    ("give me another for half an hour", 1800),
]
# No length in it: a brain that starts a timer here is asked back "How long should the timer be?".
NO_LENGTH = [
    "Save a timer for 5.30 on my calendar, please.",
    "set a timer",
    "start a timer for the eggs",
    "can you time this",
    "set a timer for a little while",
    "timer please",
    "I didn't hear the timer go off.",
    "tell me when the timer is set",
]

# Counted once, after the readers were built.
CONTROL_2 = [
    ("please end the timer", "cancel"),
    ("scrap that timer", "cancel"),
    ("shut the timer off", "cancel"),
    ("delete my 10 minute timer", "cancel"),
    ("ok you can stop it now", "cancel"),
    ("pause it for a minute", "pause"),
    ("unpause the timer", "resume"),
    ("keep the timer going again", "resume"),
]
NOT_CONTROL_2 = [
    "the timer never rang",
    "why didn't the timer ring",
    "i missed the timer",
    "what happened to my timer",
    "is there a timer on right now",
    "can you hear the timer",
    "that timer was fast",
    "the timer went off while i was in the shower",
]
MESSAGE_2 = [
    "send a text to my brother",
    "tell my landlord the heat is out",
    "let my mom know i landed",
    "dm chris that i'm outside",
    "write to tasha and say thank you",
    "ping devon about the game",
]
NOT_MESSAGE_2 = [
    "let me know if you hear it",
    "tell me the time",
    "let me think",
    "ask me later",
    "tell me about your day",
    "you let me know when you're ready",
]
LENGTH_2 = [
    ("okay now make one for three minutes", 180),
    ("do it for 20 seconds this time", 20),
    ("what about a ten second one", 10),
    ("actually set that for an hour", 3600),
    ("can you run another for 90 seconds", 90),
    ("put one on for two and a half minutes", 150),
]
NO_LENGTH_2 = [
    "set one for later",
    "time me",
    "start the clock",
    "put a timer on my calendar for 6.15",
    "i need a timer for the laundry",
    "make a timer",
]
