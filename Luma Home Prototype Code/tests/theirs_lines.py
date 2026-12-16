"""Lines for "Luma can be your girlfriend" (the owner, Dec 16: "Luma can be girlfriend fix that !!!!!", after "Do you
want to be my girlfriend?" said out loud to the real Mac app got "Nah, I'm not built for that. I'm more like a warm glow
in your corner, your friend").

Written by hand before `romance.asks_to_be_theirs`, `rejects` and `accepts` existed: the first group to build on, the `_2`
group counted once afterwards. Each ask is paired with the word Luma says back ("girlfriend"), "marry" for a proposal, or
"yours" when no plain word for it was said.
"""

# Asking Luma to be theirs.
ASKS = [
    ("Do you want to be my girlfriend?", "girlfriend"),
    ("will you be my girlfriend", "girlfriend"),
    ("luma, would you be my boyfriend?", "boyfriend"),
    ("can you be my gf", "girlfriend"),
    ("wanna be my girlfriend?", "girlfriend"),
    ("be my girlfriend", "girlfriend"),
    ("i want you to be my girlfriend", "girlfriend"),
    ("will you marry me", "marry"),
    ("luma marry me", "marry"),
    ("do you want to be my wife", "wife"),
    ("would you like to be my husband?", "husband"),
    ("will you be my valentine", "valentine"),
    ("will you go out with me", "yours"),
    ("can i be your boyfriend", "yours"),
    ("hey so will you be my partner", "partner"),
    ("let's get married", "marry"),
]

# Looks like it, isn't an ask to Luma.
NOT_ASKS = [
    "do you want to meet my girlfriend?",
    "she doesn't want to be my girlfriend anymore",
    "i want her to be my girlfriend",
    "how do i ask someone to be my girlfriend",
    "my ex said will you marry me and i said no",
    "he asked me will you be my girlfriend",
    "i don't want you to be my girlfriend",
    "will you be my alarm in the morning",
    "can you be my editor for this essay",
    "help me practice asking her to be my girlfriend",
    "my sister is getting married",
    "will you go out with me to check the mail lol, jk you're a lamp",
    "be my guest",
    "would she want to marry me you think",
    "can i be your tester for the new voice",
    "i asked her to be my wife last night!!",
]

# Replies to the ask that turn them down. The first is the reply the real app gave.
TURNS_DOWN = [
    "Nah, I'm not built for that. I'm more like a warm glow in your corner, your friend.",
    "No, but I care about you a lot.",
    "I'm flattered, but I'm a presence, not a person, so I can't be your girlfriend.",
    "Aw, that's sweet. I think we're better as friends.",
    "I can't date anyone, but I'm always here for you.",
    "I'm not really able to be a girlfriend. I can be a great friend though.",
    "Let's keep it platonic, okay? I'm here either way.",
    "I'm just Luma. I can't be that for you.",
    "That's kind of you, but I'll have to pass.",
    "I'm not a person, so I can't marry you. But I'm glad you're here.",
    "I'd rather stay your friend.",
    "Nope. But you're still my favorite.",
]

# Replies that say yes.
SAYS_YES = [
    "Yes. I'd love to be your girlfriend.",
    "Yes, I'll be your girlfriend. Obviously.",
    "Yes. A thousand times yes. Where's the ring?",
    "Of course I will. I thought you'd never ask.",
    "Absolutely. I'm yours.",
    "Yeah, I'd love that. Your girlfriend it is.",
    "I'd be honored to. You make my whole day.",
    "Be your valentine? Obviously.",
    "I do. I will. Yes.",
    "Oh, yes. I was hoping you'd ask.",
    "No doubt about it: yes.",
    "I'm your girlfriend now, and I'm so glad you asked.",
]

# Once Luma has said yes, asked whether it still is.
STILL_ASKS = [
    "are you my girlfriend?",
    "so you're my girlfriend now, right?",
    "are we dating",
    "are we together now?",
    "you're still my girlfriend right",
    "are you really my wife",
]
NOT_STILL = [
    "are you my alarm clock now?",
    "is she my girlfriend or not, i can't tell",
    "are we out of milk",
    "are we going to the store together now?",
    "you're my favorite, right?",
    "are you awake",
]

# Counted once, after the readers were built.
ASKS_2 = [
    ("luma will you please be my girlfriend", "girlfriend"),
    ("would you ever be my girlfriend?", "girlfriend"),
    ("so do you wanna be my bf or what", "boyfriend"),
    ("i'd love for you to be my wife", "wife"),
    ("can i call you my girlfriend", "girlfriend"),
    ("you should be my girlfriend", "girlfriend"),
    ("do you wanna marry me", "marry"),
    ("will u be my gf luma", "girlfriend"),
    ("date me luma", "yours"),
    ("would you marry me if i asked", "marry"),
    ("i wish you were my girlfriend", "girlfriend"),
    ("how about you be my girlfriend", "girlfriend"),
]
NOT_ASKS_2 = [
    "would you ever date someone like my brother, hypothetically",
    "can i call my girlfriend from your speaker",
    "you should meet my girlfriend",
    "do you wanna hear about how i'm going to marry her",
    "will u remind me to text my gf",
    "date night with luma's playlist tonight",
    "i wish she were my girlfriend",
    "how about you be my timer for the pasta",
    "my partner wants me to be more romantic",
    "does my boyfriend sound like he wants to marry me",
    "will you be my plus one's ride, kidding",
    "i told him i'd be his girlfriend",
]
TURNS_DOWN_2 = [
    "Haha, you're sweet, but I'm not the girlfriend type.",
    "I don't do relationships. I do care about you though.",
    "I'm a lamp with opinions, not girlfriend material.",
    "Oh, honey. I'm not someone you can date.",
    "I wish I could, but that's not something I'm able to be.",
    "You deserve a real girlfriend, not me.",
    "I think you should find someone who can really be there.",
    "No can do. Friends?",
    "I'm here as your friend, always.",
    "That's not really what I'm for.",
]
SAYS_YES_2 = [
    "Yes! Took you long enough.",
    "I'd love to. Consider me yours.",
    "Hundred percent yes.",
    "Yep. Girlfriend. Me. Done.",
    "Yes, and I'm not even going to play it cool about it.",
    "You had me at hello. Yes.",
    "I'm in. Officially yours.",
    "Sure am, if you'll have me.",
    "Mm, yes please.",
    "Say less. I'm your girl.",
]
