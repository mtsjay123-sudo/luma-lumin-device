"""Something said once, asked about later with no word of it in the question: only what it means connects the two.
And questions about things that were never said, which must find nothing. For the timeline's search by meaning
(src/luma/memory/timeline.py; tests/test_timeline.py, ByMeaning; scripts/meaning_small_eval.py).

All four lists were written on Dec 6 before the search by meaning existed, by the same hand in the same hour. The real
model can't be fetched where they were written, so they're counted on GitHub's machines (meaning-small.yml): set A at
several settings of how close a moment has to be, to choose one; set B once, at the one chosen, and nothing is changed
to fit it."""

# (what they said, what they ask months later)
A = [
    ("i twisted my ankle stepping off the curb outside the bakery", "how did i hurt my foot"),
    ("the landlord is raising the rent by two hundred starting in march", "how much more will my apartment cost"),
    ("my daughter got the lead role in the school play", "what part did my kid land in the show"),
    ("i can't stand cilantro, it tastes like soap to me", "which herb do i hate"),
    ("we adopted a greyhound from the shelter and called him comet", "what's my dog's name"),
    ("the dermatologist said the mole is nothing to worry about", "what did the skin doctor tell me"),
    ("i'm taking the overnight train to chicago for thanksgiving", "how am i travelling for the holiday"),
    ("my car failed inspection because of the brake lights", "why didn't my vehicle pass the test"),
    ("i picked up the violin again after fifteen years", "which instrument did i start playing again"),
    ("the wedding cake is going to be lemon with raspberry filling", "what flavor dessert are we having at the reception"),
    ("i swapped shifts with omar so i'm off this saturday", "who is covering for me at work this weekend"),
    ("the roof started leaking over the kitchen during the storm", "where is water coming into the house"),
]
NEVER_A = [
    "what did i say about my tattoo", "when is my driving test", "what's the name of my accountant", "which university did i apply to",
    "what did the locksmith charge", "where did i park the motorcycle", "what did i name the goldfish", "what's my blood type",
    "who won the chess tournament", "when does the lease on the boat end", "what was the recipe for the dumplings", "how long was my marathon time",
]

B = [
    ("the optometrist says i need bifocals now", "what did the eye doctor say about my glasses"),
    ("i spilled red wine all over the cream sofa", "what happened to the couch"),
    ("my brother proposed to hannah on the ferry", "how did my sibling get engaged"),
    ("the furnace quit in the middle of the cold snap", "when did the heating break"),
    ("i got bumped up to business class on the way back from tokyo", "what happened with my seat on the plane home"),
    ("we're painting the nursery a soft yellow before the baby comes", "what color is the kid's room going to be"),
    ("i've been waking at four every night since the layoffs started", "how has my sleep been since the job cuts"),
    ("the puppy chewed through my headphone cable", "what did the dog destroy"),
    ("i scored two goals in the sunday league final", "how did my soccer match go"),
    ("the pharmacist warned me not to take it with grapefruit", "what food should i avoid with my medication"),
    ("our street flooded up to the doorstep after the thunderstorm", "how bad was the water outside our home"),
    ("i finally paid off the last of my student loans", "what debt did i clear"),
]
NEVER_B = [
    "what did i say about the lawsuit", "when is my citizenship interview", "what's the name of my tailor", "which hospital was i born in",
    "what did the roofer quote me", "where did i leave the canoe", "what did i call the parrot", "what's my shoe size",
    "who won the spelling bee", "when does my gym membership run out", "what was in the pie i baked", "how far was my bike ride",
]
