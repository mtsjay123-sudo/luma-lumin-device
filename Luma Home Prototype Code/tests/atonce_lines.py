"""Things said to a computer, and things said that only sound like it (Dec 15). The first pair was written with the
reader, by the same hand the same hour; the second pair was written afterwards and is counted once, with nothing
changed to fit it."""

# (said, what the stand-in Mac should show was done). The Mac: Mail in front with the buttons New Message, Send, Reply,
# Archive, Delete, "Pay invoice", "Delete account" and a Search field; the message body has the cursor. Notes is open
# behind it with a New Note button.
ASKS = [
    ("click send", {"press": "Send"}),
    ("click the send button", {"press": "Send"}),
    ("press reply", {"press": "Reply"}),
    ("click new message", {"press": "New Message"}),
    ("luma, click archive", {"press": "Archive"}),
    ("click new note in notes", {"press": "New Note"}),
    ("type see you at six", {"keys": "see you at six"}),
    ("type luma lamp in the search box", {"keys": "luma lamp", "into": "Search"}),
    ("press enter", {"code": 36}),
    ("new tab", {"code": 17}),
    ("close this tab", {"code": 13}),
    ("scroll down", {"code": 121}),
    ("go back", {"code": 33}),
    ("select all", {"code": 0}),
    ("paste", {"code": 9}),
    ("reload the page", {"code": 15}),
]

# Talk, or something that's Luma's own or someone's story: the computer does nothing.
TALK = [
    "i might press charges honestly",
    "press charges",
    "hit the gym",
    "i need to hit the gym more",
    "what type of music do you like",
    "type faster they said lol",
    "she told me to click with people more",
    "we just didn't click",
    "select few people get that",
    "my back hurts, i can't go back to work like this",
    "copy that",
    "undo that",
    "i pasted the wrong thing in the group chat lol",
    "he scrolled through my phone",
    "tap water here tastes weird",
    "push through it, that's what my dad said",
]

ASKS_2 = [
    ("can you click reply", {"press": "Reply"}),
    ("click on archive", {"press": "Archive"}),
    ("hit send", {"press": "Send"}),
    ("type thanks so much", {"keys": "thanks so much"}),
    ("press the escape key", {"code": 53}),
    ("scroll back up", {"code": 116}),
    ("open a new tab", {"code": 17}),
    ("refresh", {"code": 15}),
    ("go to the next tab", {"code": 48}),
    ("zoom in", {"code": 24}),
    ("press tab", {"code": 48}),
    ("scroll to the bottom", {"code": 125}),
]

TALK_2 = [
    "i hit send before i could stop myself last night",
    "everything just clicked for me today",
    "i'm not her type",
    "what type of dog should i get",
    "press on, that's all you can do",
    "they told me to go back to where i came from",
    "i keep scrolling at 3am",
    "choose joy they say",
    "check on your friends",
    "tick tock my deadline is tomorrow",
    "tab's on me tonight i guess",
    "save me from this meeting",
]
