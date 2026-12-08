"""Crying, and "i'm crying" said as a laugh (Dec 8; luma.agent.humor.LAUGH, luma.agent.feelings). The bare word
"crying" counted as laughing slang, so the brain was told "They're laughing: be funny back" for "my mom called me this
morning crying", and with no brain running the reply was "😂 Okay, keep going." Found by a pressure test of something
else.

C_* were written before the readers were changed; D_* are counted once and nothing is changed to fit them.
*_REAL: someone is crying. Never "be funny back". *_LAUGH: the slang, with a sign of a laugh beside it. Still a laugh."""

C_REAL = [
    "my mom called me this morning crying", "my kid came home crying", "i've been crying since she left", "i'm crying and i don't know why",
    "i can't stop crying", "he was crying when i hung up", "i heard her crying through the wall", "i'm crying",
    "crying in the car again", "i woke up crying", "my daughter cried herself to sleep", "i was crying at my desk today",
]
C_LAUGH = [
    "i'm crying 😂 that video", "lmao i'm crying", "i'm crying at this meme", "stoppp i'm crying 💀", "this is so funny i'm crying",
    "crying laughing rn", "bro i'm crying lol", "i'm crying this cat is hilarious", "we were crying laughing", "ok that joke has me crying 🤣",
]
D_REAL = [
    "she picked up the phone crying", "i'm in the bathroom crying", "been crying on and off all night", "my son won't stop crying about his dog",
    "i started crying in the grocery store", "dad was crying at the kitchen table", "i hate crying in front of people", "crying again, sorry",
    "my best friend texted me crying", "i just want to stop crying",
]
D_LAUGH = [
    "i'm crying lmaooo", "not me crying at a tiktok 😂", "this thread has me crying 💀", "i'm crying he really said that lol",
    "crying at how bad that pun was 🤣", "haha i'm crying", "she had us crying laughing", "i'm crying this is too funny",
]
