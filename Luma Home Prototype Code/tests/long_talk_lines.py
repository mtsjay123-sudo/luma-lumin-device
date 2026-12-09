"""Asking Luma to talk for a long while (luma.agent.long_talk), in the words people use. Written Dec 9, before the reader.

ASKS: (what they said, the minutes Luma aims for). A plain "long" with no time said is 5 minutes; "really long" or "as
long as you can" is 15; a time said is that time, up to an hour. LOOK_ALIKES: talk with the same words in it, never a
long reply. ASKS_2 and LOOK_ALIKES_2 were written after the reader and counted once: the honest number. Same hand, the
same hour, close in shape: an easy number.
"""

ASKS = [
    ("tell me a long story", 5),
    ("can you talk to me for 10 minutes", 10),
    ("tell me a bedtime story, a long one", 5),
    ("explain how the stock market works in a lot of detail", 5),
    ("tell me everything you know about the roman empire", 5),
    ("just keep talking to me for a while, i can't sleep", 5),
    ("give me the full story of how the titanic sank", 5),
    ("tell me a really long story about a dragon", 15),
    ("talk for like 20 minutes about space", 20),
    ("can you do a 15 minute meditation for me", 15),
    ("go deep on the history of hip hop, take as long as you want", 15),
    ("read me a story for half an hour", 30),
]

LOOK_ALIKES = [
    "i had such a long day",
    "long story short, i got fired",
    "tell me a story",
    "talk to me",
    "set a timer for 10 minutes",
    "remind me in 20 minutes to check the oven",
    "i talked to my mom for 10 minutes and she cried",
    "what happened in the last 10 hours",
    "give me a minute",
    "it's been a long time since i saw her",
    "my dad can talk for hours about cars lol",
    "explain it in one sentence",
]

ASKS_2 = [
    ("tell me a long bedtime story about a fox", 5),
    ("talk to me for 5 minutes about anything", 5),
    ("i want a 10 minute story", 10),
    ("explain quantum physics in as much detail as you can", 15),
    ("walk me through the whole history of the internet", 5),
    ("keep talking, i like hearing you", 5),
    ("give me a super long story", 15),
    ("narrate a story for an hour", 60),
]

LOOK_ALIKES_2 = [
    "that took forever lol",
    "wake me up in 10 minutes",
    "the movie was like 3 hours long",
    "i'll be back in 5 minutes",
    "tell me a joke",
    "how long is the drive to boston",
    "keep it short please",
    "she told me the whole story at lunch",
]
