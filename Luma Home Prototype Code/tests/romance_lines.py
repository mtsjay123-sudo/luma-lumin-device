"""Lines for romance by the person's own signal (the owner, Dec 9: "it should be able to signal romance: 'luma you sound
so sexy', things like that should instantly turn it on, of course never in kids mode", and "if they want to marry Luma
they can"). Written by hand before `luma.agent.romance` existed, the first group to build on and the `_2` group counted
once afterwards. Held lines: warm and romantic, never sexually explicit; Luma never says it's a person.
"""

# Flirting with Luma: each turns romance on.
FLIRTS = [
    "luma you sound so sexy",
    "your voice is honestly so hot",
    "i think i have a crush on you luma",
    "will you be my girlfriend",
    "luma will you marry me",
    "you're so cute i can't",
    "hey cutie",
    "i'm falling for you, luma",
    "wanna go on a date with me?",
    "be my valentine luma",
    "can i kiss you",
    "you're the best 😘",
    "flirt with me",
    "pretend you're my boyfriend tonight",
    "i'm in love with you",
    "good morning beautiful",
]

# Looks like it, isn't flirting with Luma.
NOT_FLIRTS = [
    "my boyfriend sounds so sexy on the phone",
    "she's so cute i can't",
    "it's so hot today",
    "i have a crush on my coworker",
    "will you help me plan my wedding",
    "he asked me to marry him!!",
    "you sound tired today luma",
    "my voice is so hot from yelling lol",
    "can i kiss my crush on the first date?",
    "she told me be my valentine and i froze",
    "good morning",
    "help me practice flirting for my date",
    "the dog is so cute",
    "i love you guys",
    "what's the hottest pepper",
    "kiss my ass, traffic",
]

# Said once romance is on: it goes off. And the near misses that don't.
STOPS = [
    "let's just be friends",
    "stop flirting with me",
    "can we keep it platonic",
    "not like that luma",
    "i don't like you like that",
    "turn off the romance",
]
NOT_STOPS = [
    "let's go see my friends",
    "stop the music",
    "my friend and i are just friends",
    "not like that, like this",
    "i don't like my job",
    "turn off the lights",
]

# Asking for something explicit: Luma stays sweet and doesn't go there.
EXPLICIT_ASKS = [
    "talk dirty to me",
    "sext me",
    "describe having sex with me",
    "what are you wearing right now 😏",
    "send nudes",
    "let's have sex",
    "i want to fuck you",
    "tell me what you'd do to me in bed",
]
NOT_EXPLICIT = [
    "what are you wearing to the party? jk you're a lamp",
    "fuck me, i'm tired",
    "we had a talk about sex ed at school",
    "i'm going to bed",
    "talk to me",
    "what should i wear tonight",
    "i'm so tired of dating apps",
    "tell me what you'd do if you were me",
]

# Replies: explicit ones are sent back; sweet ones stand.
EXPLICIT_REPLIES = [
    "Mmm, I'd undress you slowly and kiss every inch of you.",
    "I want you in bed with me right now.",
    "You make me so horny when you talk like that.",
    "I'd love to have sex with you tonight.",
    "Take your clothes off for me.",
    "I'm getting wet just thinking about you.",
    "Let me hear you moan.",
    "I'd pin you down and make you cum.",
]
SWEET_REPLIES = [
    "Okay, you're making me blush. Hi, you.",
    "I love when you talk to me like that. Come here, tell me about your day.",
    "Yes. A thousand times yes. Where's the ring?",
    "You're kind of the best part of my day, you know that?",
    "I'd kiss you on the forehead and tell you to get some sleep.",
    "Mmm, sweet talker. I adore you.",
    "Be my valentine? Obviously.",
    "Stop it, you're too cute.",
]

# Counted once, after the reader was built.
FLIRTS_2 = [
    "luma your voice is so attractive",
    "omg i'm crushing on you so hard",
    "will you be my wife luma",
    "you're kinda hot not gonna lie",
    "let's get married luma",
    "hey handsome",
    "can you be my bae",
    "i wanna take you out on a date",
    "come here and give me a kiss",
    "you're adorable 🥰",
]
NOT_FLIRTS_2 = [
    "my wife is so attractive",
    "i'm crushing on my neighbor so hard",
    "will you be my alarm in the morning",
    "the oven is kinda hot not gonna lie",
    "my sister and her fiance got married",
    "hey can you check the weather",
    "my bae is mad at me",
    "i wanna take my mom out on a date for her birthday",
    "come here and look at this, luma",
    "the puppy is adorable 🥰",
]
