"""Something asked of Luma in the middle of talk (the owner, Dec 4: "but anyway luma go to my email and send a message",
"but anyway luma can you draft me this"). Written before anything was measured or changed.

PIVOTS: (what they were saying, how they turn to Luma, what they ask). What should come of it is what comes of the ask
said by itself. TALK: the same turns of phrase with nothing asked of Luma; these stay talk, whole.
The second pair was written the same hour by the same hand and is measured once."""

PIVOTS = [
    ("ugh today was so long", "but anyway luma,", "set a timer for ten minutes"),
    ("my sister called again about the wedding", "anyway luma", "remind me to call her back at 6"),
    ("i can't believe how cold it got", "but anyway, luma,", "add soup to my grocery list"),
    ("so that's the whole story with my landlord", "anyways luma", "what's on my grocery list"),
    ("i think the interview went okay", "oh and luma,", "wake me up at 7 tomorrow"),
    ("honestly i'm just tired of cooking", "but anyway luma", "what time is it in tokyo"),
    ("we watched that show you'd hate", "anyway, luma,", "turn the volume up"),
    ("the dog finally stopped barking", "but anyway luma,", "play some rain sounds"),
    ("i don't know what to make for dinner", "oh luma,", "flip a coin"),
    ("she never did text me back lol", "but anyway luma", "text my sister that i'm running late"),
    ("work was fine i guess", "anyway luma,", "how many ounces are in a cup"),
    ("i keep forgetting to drink water", "so luma,", "remind me to drink water every day at 2"),
]

TALK = [
    "ugh today was so long but anyway how was yours",
    "but anyway luma, you always listen and i appreciate it",
    "anyway i told my mom to set a timer and she forgot",
    "but anyway she said to remind her later and i never did",
    "my sister said anyway luma is a weird name for a lamp",
    "anyway luma i just wanted to say goodnight",
    "but anyway luma, do you think i was too harsh with him",
    "so anyway the timer went off and the cake was already burnt",
    "oh and luma, i got the job",
    "anyway i should add that he apologized first",
    "but anyway luma that's the whole story",
    "anyways i was going to text my sister but i chickened out",
]

PIVOTS_2 = [
    ("my knees are killing me after that hike", "but anyway luma,", "set a timer for twenty minutes"),
    ("the neighbors are at it again", "anyway luma", "add earplugs to my shopping list"),
    ("i finally cleaned out the garage", "oh and luma,", "remind me to take the trash out at 8"),
    ("that movie was way too long", "but anyway, luma,", "what's on my shopping list"),
    ("my boss moved the meeting again", "anyways luma,", "wake me up at 6 tomorrow"),
    ("i think i'm getting a cold", "but anyway luma", "turn the volume down"),
    ("the cat knocked my coffee over", "anyway, luma,", "roll a die"),
    ("i haven't talked to dad in a while", "so luma,", "text my dad that i'll call him sunday"),
    ("it's been raining all week", "but anyway luma,", "what time is it in london"),
    ("i burned the rice again", "oh luma,", "how many cups are in a quart"),
]

TALK_2 = [
    "but anyway luma, thanks for hearing me out",
    "anyway i set a timer and still forgot the laundry",
    "so anyway luma is what i named it",
    "but anyway he told me to add him on facebook and i haven't",
    "oh and luma, she said yes",
    "anyway luma i'm heading to bed",
    "but anyway luma, was i wrong to say that",
    "anyways my dad said he'd remind me and of course he didn't",
    "so luma, guess who called today",
    "but anyway the alarm never went off and i missed the train",
]

# A command word inside a story (found Dec 4 in TALK and TALK_2 above: four of those lines got "How long should the
# timer be?" or a reminder made of the story; the guard, runtime.narrated, was built on those four). These two sets were
# written after the guard and measured once: the story must stay talk, the ask must still be done.
STORIES = [
    "so i set an alarm for six and slept right through it",
    "my mom told me to add more salt and she was right",
    "he said he'd text me when he landed and he never did",
    "i was going to remind her about the rent but i lost my nerve",
    "we set a timer for the kids and they ignored it completely",
    "my boss asked me to send the report twice today",
    "i tried to turn the volume down and the remote died",
    "she promised she'd call me back and it's been a week",
    "i forgot to add eggs to the list and had to go back",
    "they told us to play something quieter so we left",
    "my brother said he'd wake me up and of course he didn't",
    "i meant to text my sister happy birthday and it slipped my mind",
]
STILL_ASKS = [
    "set an alarm for six",
    "add more salt to my grocery list",
    "text my sister happy birthday",
    "remind me about the rent on friday at 9",
    "set a timer for fifteen minutes",
    "turn the volume down",
    "i need a timer for twenty minutes",
    "can you add eggs to the list",
    "wake me up at 6",
    "i forgot the eggs, add eggs to my grocery list",
    "please remind me to call her back at 3",
    "play something quieter",
]
