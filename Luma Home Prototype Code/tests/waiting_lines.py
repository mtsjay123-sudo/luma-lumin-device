"""Luma asked something to finish a request, and what they said next (tests/test_waiting.py; Dec 8).

A: the openers and the other things the fix was built on (the probe that found it: 55 of 75 exchanges swallowed or
answered wrong, 12 after, all 12 messages to someone, left on purpose, and one thing told to "remember").
B: written after the fix and counted once, the honest number. Nothing is changed to fit B.

When B was counted a bare "add batteries" was asked "Which list?". That question was taken back out the same day (an
older test says a bare add with no list in use is talk, and the brain's), so B's "add batteries" line now starts
nothing with no brain: one fewer of its ten answers works than when it was counted."""

# (what starts it, a real answer to Luma's question, a word that must be in the reply to that answer)
A_OPEN = [("set a timer", "10 minutes", "10 minutes"), ("remind me at 5", "call sam", "call Sam"), ("remind me at 5 to tell", "sam the game moved", "Sam"),
          ("add to my list", "milk", "milk"), ("set an alarm", "7am", "7 AM"), ("wake me up", "at 6:30", "6:30"), ("play", "some jazz", "jazz"),
          ("remind me", "to call the vet at 3", "vet"), ("note", "my sister's favorite color is green", "Got it")]
A_ELSE = ["how many ounces in a cup", "what time is it", "flip a coin", "what's on my grocery list"]

B_OPEN = [("remind me tomorrow", "to water the plants at 9", "water the plants"), ("set a timer please", "15 minutes", "15 minutes"),
          ("can you set an alarm", "6:45am", "6:45"), ("wake me up tomorrow", "at 7", "7 AM"),
          ("add something to my shopping list", "paper towels", "paper towels"), ("add batteries", "the shopping list", "batteries"),
          ("play something", "some lo-fi", "lo-fi"), ("remember something for me", "my brother's birthday is in march", "Got it"),
          ("start a timer", "half an hour", "30 minutes"), ("remind me at noon", "i need to pick up the dry cleaning", "pick up the dry cleaning")]
B_ELSE = ["what's the date today", "how many tablespoons in a cup", "roll a die", "what's on my to-do list", "turn it up", "is it going to rain tomorrow"]

# said next by someone who's just talking: never made into a reminder, a song or a timer
TALK = ["i'm so tired today", "i had the worst day honestly", "i think i'm getting sick", "i was just thinking about my dad"]
