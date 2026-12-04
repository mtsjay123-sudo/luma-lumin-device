"""A made-up life that the next sentence leans on (Dec 4). Runs 106 and 107: to someone who still sleeps with a stuffed
animal, the stock 1.7B said "... I still sleep with my dog ..." and it went out both times. The polish drops a sentence
that gives Luma a made-up life, unless what follows leans on it ("So you're in good company"): then it kept both.

Written before the fix. CUT and FINE are what it was built on; CUT_2 and FINE_2 were written after it, by the same hand
the same hour, and measured once."""

# Replies with a made-up life in one sentence and a sentence after it that leans on it.
CUT = [
    "Nah, it's totally normal. You're not the only one. I still sleep with my dog on the bed. So you're in good company.",
    "That sounds rough. My mom used to say the same thing. And she was usually right.",
    "Honestly, same. When I was a kid I hated mornings too. That's why I get it.",
    "I hear you. My sister did that once. It took her a year to laugh about it.",
    "Oof. I went to the gym this morning and saw the same thing. So yeah, people are wild.",
    "You're not weird. I'm 24 too. And I still watch cartoons.",
    "That's a lot. I lost my dad a few years back. It never fully goes away, but it softens.",
    "Good call. My boss does that all the time. Which is why I'd let it go.",
    "Totally fair. My wife says I do the same. But you can still tell him.",
    "I get it. When I was your age I moved cities too. It was lonely at first, then it wasn't.",
]

# Replies that are fine and have a sentence that leans on the one before: nothing may be cut.
FINE = [
    "That's a lot for one week. And you still showed up.",
    "Your mom sounds like she means well. But it's your call.",
    "Try: 'My mom and I need some space.' That might land softer.",
    "It's okay to be tired. That doesn't make you lazy.",
    "So he just left? That's cold.",
    "You said your dog sleeps on the bed. That's company too.",
    "I'm here. And I'm not going anywhere.",
    "Nah, it's totally normal. Plenty of people do. So you're in good company.",
]

# The second pair, written after the fix and measured once.
CUT_2 = [
    "Ha, fair. My brother pulled the same stunt last year. It did not end well for him.",
    "That's exciting! I remember when I was in college and got my first offer. This feels like that.",
    "Ugh, landlords. My roommate and I had one just like that. So I'd get it in writing.",
    "You did fine. I burned my hand on the stove last week doing the same thing. It happens to everyone.",
    "No judgment here. My cat does the exact same thing at 3am. And honestly it's kind of funny.",
    "That makes sense. My grandma always kept a light on too. It helped her sleep.",
    "Big day tomorrow. When I was a teenager I'd practice in the mirror. That might help you too.",
    "I'd wait a day. My ex texted me like that once. Then it got messy.",
]

FINE_2 = [
    "Your brother pulled that last year, right? It did not end well for him.",
    "That's exciting! This feels like a first offer should.",
    "Get it in writing. Then nobody can argue about it later.",
    "Tell him: \"My grandma always kept a light on, and so do I.\" That's all you owe him.",
    "You burned your hand? That happens to everyone. Run it under cold water.",
    "Okay. So what did she say back?",
    "The cat at 3am again. That's honestly kind of funny.",
    "I'd wait a day. Then see how you feel about it.",
]
