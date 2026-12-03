"""Asking Luma to pass something to a linked home, out loud. Written Dec 3 before the reader, with one home linked and
named "Mom's home". Each ask says what should come of it: ("note", the words that should cross), ("free", minutes or
None for the usual hour), ("read",) for what's waiting, ("end",) to end the link.

LOOKALIKES: said with the same words and asking nothing of home to home. A text to mom is still a text.
The second pair was written the same hour by the same hand and is measured once."""

ASKS = [
    ("tell mom's luma i'm free to talk", ("free", None)),
    ("let mom's home know i'm free for the next hour", ("free", 60)),
    ("tell my mom's luma goodnight, love you", ("note", "goodnight, love you")),
    ("send a note to mom's home: landed safe", ("note", "landed safe")),
    ("pass a note to my mom's luma that the flight got in early", ("note", "the flight got in early")),
    ("can you tell mom's luma i'm free to talk for 30 minutes", ("free", 30)),
    ("anything from mom's home?", ("read",)),
    ("what did mom's luma send", ("read",)),
    ("tell mom's lamp i said thank you for the package", ("note", "thank you for the package")),
    ("let my mom's luma know i'm around if she wants to call", ("free", None)),
    ("leave a note at mom's home saying happy birthday", ("note", "happy birthday")),
    ("stop home to home with mom's home", ("end",)),
]

LOOKALIKES = [
    "tell my mom i love her",
    "text mom that i landed safe",
    "my mom's home is so cold in the winter",
    "i'm free to talk if you want",
    "mom's lamp broke when the cat jumped on the table",
    "i left a note at my mom's home last week and she never read it",
    "do you think mom's home is too big for her now",
    "i wish i could tell mom i'm sorry",
    "she said i'm free to talk to whoever i want",
    "we're selling mom's home in the spring",
    "what did mom say when you called",
    "remind me to send a note to mom's home health aide",
]

ASKS_2 = [
    ("let mom's luma know i'm free to talk", ("free", None)),
    ("tell mom's home i made it to the hotel", ("note", "i made it to the hotel")),
    ("send mom's luma a note: thinking of you today", ("note", "thinking of you today")),
    ("is there anything from mom's luma", ("read",)),
    ("tell my mom's home i'm free for the next two hours", ("free", 120)),
    ("pass a note to mom's lamp that dinner was perfect", ("note", "dinner was perfect")),
    ("did mom's home send anything", ("read",)),
    ("let my mom's home know i can talk for twenty minutes", ("free", 20)),
    ("tell mom's luma sleep well", ("note", "sleep well")),
    ("end the link with mom's home", ("end",)),
]

LOOKALIKES_2 = [
    "tell mom i'm free to talk",
    "mom's home phone has been ringing all day",
    "i told my mom's neighbor i'd water the plants",
    "can you text my mom goodnight",
    "i'm never free to talk when she calls",
    "there's a note on mom's home page about the funeral",
    "my mom's luma is the same color as mine",
    "let me know when you're free to talk",
    "what did my mom's doctor send",
    "i miss mom's home cooking",
]
