"""A phrase of theirs that does several things (luma.agent.phrases), in the words people use.

Written Dec 9, before the reader. Each teaching line is (what they said, the phrase, how many things it does). The
look-alikes are talk with the same words in it: nothing may be taught from one, and nothing may be done.

TEACH and TALK are what the reader was built on. TEACH_2 and TALK_2 were written after it and counted once: the honest
number. Same hand, the same day, so they're close in shape to the first set: an easy number.
"""

TEACH = [
    ("when i say movie night, set a timer for two hours and add popcorn to my shopping list", "movie night", 2),
    ("from now on when i say bedtime, play rain sounds and set an alarm for 7am", "bedtime", 2),
    ("whenever i say leaving, turn the volume down and add check the stove to my to-do list", "leaving", 2),
    ("when i say focus time set a timer for 25 minutes and do not disturb for 25 minutes", "focus time", 2),
    ("every time i say laundry, set a timer for 45 minutes", "laundry", 1),
    ("if i say game day, add chips to my shopping list, add salsa to my shopping list and set a timer for 3 hours", "game day", 3),
    ("Hey Luma, when I say \"tea time\", set a timer for 4 minutes and play jazz", "tea time", 2),
    ("when you hear me say quiet hours, turn the volume down and do not disturb until 7am", "quiet hours", 2),
    ("i want to teach you something. when i say gym, set a timer for an hour and add protein powder to my shopping list", "gym", 2),
    ("okay so from now on, whenever i say nap time, set an alarm for 30 minutes and play ocean sounds", "nap time", 2),
    ("make a shortcut called pasta night: set a timer for 11 minutes and add parmesan to my shopping list", "pasta night", 2),
    ("when i say im home turn the volume up and play jazz", "im home", 2),
]

TALK = [
    "when i say no i mean no",
    "when i say i'm fine, i'm usually not",
    "people always laugh when i say my last name",
    "my mom freaks out whenever i say i'm tired",
    "when i say something he just shuts down and walks out",
    "what did i mean when i said movie night earlier",
    "when i say jump, you say how high, that's how my old boss was",
    "i hate it when i say the wrong thing and everyone goes quiet",
    "do you get annoyed when i say the same thing twice",
    "when i say i love you, i mean it",
    "if i say yes to this job i have to move to denver",
    "every time i say goodnight to the kids they ask for one more story",
]

# What running one sounds like once "movie night" is taught, and what only has the words in it.
SAID = ["movie night", "Movie night!", "hey luma, movie night", "movie night please", "MOVIE NIGHT", "okay movie night"]
NOT_SAID = [
    "we had movie night at my sister's yesterday",
    "is it movie night tonight",
    "movie night was honestly the best part of my week",
    "i miss movie night with my dad",
    "what should we watch for movie night",
    "remind me about movie night on friday at 6pm",
]

TEACH_2 = [
    ("when i say cooking, set a timer for 20 minutes and play jazz", "cooking", 2),
    ("whenever i say good night luma, set an alarm for 6:30am and play rain sounds", "good night luma", 2),
    ("from now on if i say study mode, do not disturb for an hour and set a timer for an hour", "study mode", 2),
    ("when i say grocery run add milk to my shopping list and add eggs to my shopping list", "grocery run", 2),
    ("luma, when i say workout, set a timer for 40 minutes, turn the volume up and play hip hop", "workout", 3),
    ("any time i say chill, turn the volume down and play ocean sounds", "chill", 2),
    ("when i tell you school run, set an alarm for 7:15am and add pack lunches to my to-do list", "school run", 2),
    ("create a shortcut called deep clean that sets a timer for 90 minutes", "deep clean", 1),
    ("when i say brew, set a timer for 4 minutes", "brew", 1),
    ("each time i say heading out, turn the volume down, add lock up to my to-do list and set a timer for 5 minutes", "heading out", 3),
    ("so when i say pizza night, set a timer for 12 minutes and add napkins to my shopping list", "pizza night", 2),
    ("teach you a new one: when i say reading time, do not disturb for 45 minutes and play rain sounds", "reading time", 2),
]

TALK_2 = [
    "when i say i'll be there, i'm there, you know that about me",
    "he rolls his eyes whenever i say anything about money",
    "when i say hi to her she just looks at her phone",
    "if i say what i really think i'll get fired",
    "you know what i mean when i say it's been a week",
    "every time i say her name my chest gets tight",
    "when i say stop, stop. that's what i told him",
    "is it weird that i get nervous when i say my order out loud",
    "my therapist says to breathe when i say something hard",
    "when i say never, i usually mean not yet",
    "i was joking when i said set the house on fire",
    "whenever i say play it cool i do the opposite lol",
]

# A phrase at a time they set, once "movie night" is taught: (what they said, the days, the time). Built on; no second set.
TIMED = [
    ("every friday at 7pm, movie night", [4], "19:00"),
    ("every weekday at 7am, movie night", [0, 1, 2, 3, 4], "07:00"),
    ("Every Saturday at 8:30pm do movie night", [5], "20:30"),
    ("movie night every sunday at 6", [6], "18:00"),
    ("every night at 9, movie night", [], "21:00"),
    ("each friday at 7 pm run movie night", [4], "19:00"),
    ("hey luma, every friday at 7:30pm, movie night", [4], "19:30"),
    ("every weekend at 8pm, movie night please", [5, 6], "20:00"),
]
NOT_TIMED = [
    "every friday we used to do movie night at my grandma's",
    "movie night every week was the one thing my dad never missed",
    "every time we have movie night someone falls asleep",
    "i wish every night was movie night",
    "is movie night every friday or every saturday",
    "every friday at 7pm, game night",
]
