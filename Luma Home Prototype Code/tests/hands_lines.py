"""What's asked of Luma's own browser, and talk that only sounds like it (luma.agent.hands; the owner, Dec 8).
The first pair was written with the readers, after trying a whole Luma with no brain and getting "Which site?" for
each ask. The second pair was written afterwards and counted once: numbers only in the test."""

BUILT_ASKS = [   # (what they said, which ask)
    ("open instagram", "open"), ("go to facebook", "open"), ("pull up reddit", "open"), ("can you open youtube", "open"),
    ("scroll down", "scroll"), ("keep scrolling", "scroll"), ("scroll up", "scroll"), ("scroll down on instagram", "scroll"),
    ("show me more", "scroll"), ("go down a bit", "scroll"),
    ("log me in to my bank", "sign"), ("sign me in to netflix", "sign"), ("can you log me into chase", "sign"), ("log in to my email", "sign"),
    ("post good morning everyone on instagram", "post"), ("post on facebook: the bake sale is saturday at ten", "post"),
    ("share we're hiring a line cook on linkedin", "post"), ("can you post happy birthday mom to facebook", "post"),
]

BUILT_TALK = [
    "i was scrolling instagram all night", "she posted about me on instagram again", "what should i post on instagram",
    "i opened instagram and saw her wedding photos", "i can't log in to my bank and i'm so stressed", "should i post this on facebook",
    "i keep scrolling when i should be sleeping", "my mom shared an embarrassing photo of me on facebook", "post it on instagram",
    "why does everyone post their whole life on instagram", "he logged into my account without asking", "i hate that i scroll so much",
    "the kids want to go to the park", "going down to the store, need anything", "tell me more about your day",
    "i signed in to work late again", "put the kettle on", "share my location to x",
]

SECOND_ASKS = [
    ("open up linkedin", "open"), ("take me to tiktok", "open"), ("scroll down some more", "scroll"), ("keep going", "scroll"),
    ("scroll through facebook", "scroll"), ("page down", "scroll"), ("sign in to my bank for me", "sign"), ("log me back in to instagram", "sign"),
    ("post just landed in tokyo on facebook", "post"), ("tweet running late, start without me", "post"),
    ("put this on linkedin: proud of the team today", "post"), ("post to instagram: sunday market, come say hi", "post"),
]

SECOND_TALK = [
    "i scrolled past his profile and my stomach dropped", "everyone on facebook is getting married", "i posted something dumb on instagram last night",
    "do you think i should log off instagram for a while", "nobody liked my post on linkedin", "i might delete facebook",
    "more than anything i just want to sleep", "she never signs in anymore", "i'm going to post about the breakup, is that petty",
    "keep going, i'm listening", "open up to me a little", "we went down to the lake on sunday",
]

# An app on their computer, by its name (the owner, Dec 8: "screen control, like go to my Apple Messages").
APP_ASKS = [
    ("go to my messages", "Messages"), ("open my apple messages", "Messages"), ("go to my apple messages", "Messages"), ("open messages", "Messages"),
    ("launch imessage", "Messages"), ("go to my texts", "Messages"), ("open the notes app", "Notes"), ("open spotify app", "Spotify"),
    ("open slack", "Slack"), ("can you open finder", "Finder"), ("open the calendar app on my mac", "Calendar"), ("open apple music", "Music"),
]
APP_TALK = [
    "open my calendar", "open my mail", "open spotify", "open maps", "my messages are blowing up", "i left her messages on read",
    "open up to me", "what's in my notes", "i need to go to the pharmacy", "he never opens my messages", "go to my music", "notes from today's meeting",
]
