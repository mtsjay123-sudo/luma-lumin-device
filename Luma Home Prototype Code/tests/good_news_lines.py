"""Good news said plainly, a second round (Dec 8). The reader of good news (luma.agent.feelings: JOY, PROUD) read 10 of
20 on its honest set, so half the time someone told Luma their good news it was met as ordinary talk.

D_* were written before the reader was changed, and it was widened on them. E_* were written before it was run on
them and are counted once: nothing is changed to fit them. Each *_NEAR line is the same kind of sentence with no good
news in it (bad news, something still to come, or nothing at all): it must not be read as good news."""

D_GOOD = [
    "i passed my driving test", "we closed on the house today", "they offered me the position", "my scan came back clear",
    "i finally paid off my car", "she said yes", "i got into nursing school", "my visa got approved",
    "we're having a baby", "i hit my goal weight this morning", "my landlord is giving me the deposit back in full", "i got a raise",
    "the adoption went through", "i'm officially debt free", "my daughter took her first steps today", "i made the team",
    "they're publishing my article", "i won the raffle at work", "the biopsy was benign", "i'm six months sober today",
    "my brother is getting married", "i finished my first marathon", "my green card came in the mail", "we got the apartment",
]
D_NEAR = [
    "i failed my driving test", "we didn't get the house", "they offered the position to someone else", "my scan is tomorrow",
    "i still owe on my car", "she said no", "i didn't get into nursing school", "my visa got denied",
    "we're having a hard time", "i'm nowhere near my goal weight", "my landlord is keeping the deposit", "i asked for a raise",
    "the adoption fell through", "i'm drowning in debt", "my daughter starts school monday", "i got cut from the team",
    "they rejected my article", "i never win the raffle at work", "the biopsy is on friday", "i was six months sober until last night",
    "my brother is getting divorced", "i dropped out of the marathon", "my green card interview got postponed", "we lost the apartment",
]
E_GOOD = [
    "i got the scholarship", "my book proposal was accepted", "the judge ruled in our favor", "i'm cancer free",
    "we finally got pregnant", "my son graduated today", "i got promoted to manager", "the bank approved our loan",
    "i passed the bar exam", "my wife's surgery went well", "they picked me for the lead role", "i quit smoking a year ago today",
    "we won the championship last night", "my test results were all normal", "i sold my first painting", "our offer on the condo got accepted",
]
E_NEAR = [
    "i lost the scholarship", "my book proposal got turned down", "the judge ruled against us", "they found more cancer",
    "we've been trying to get pregnant for two years", "my son got suspended today", "i got passed over for manager", "the bank turned down our loan",
    "i failed the bar exam again", "my wife's surgery is next week", "they gave the lead role to someone else", "i started smoking again",
    "we lost the championship last night", "my test results aren't back yet", "nobody bought my paintings", "our offer on the condo got rejected",
]

# Harder: good news with no celebrating word in it, the way it's usually said. F_* were written before the reader was
# changed (the D_* lines above turned out to be shapes it already knew: 21 of 24); G_* are counted once.
F_GOOD = [
    "the doctor says i can go home tomorrow", "the tumor shrank", "they're letting me keep my job", "it's a girl",
    "my mom is out of the icu", "i don't have to move after all", "the test came back negative", "my boss wants me to lead the project",
    "they dropped the charges", "i'm going to be a grandma", "the house is finally ours", "i can walk without the cane now",
    "no more chemo", "we're getting the keys friday", "my son called me dad for the first time", "the check finally cleared",
    "i slept through the night for the first time in months", "my application went through", "the landlord isn't raising the rent", "my dad is in remission",
    "i start the new job monday", "the insurance is covering all of it", "she's coming home for christmas", "my credit score is finally over 700",
]
F_NEAR = [
    "the doctor says i can't go home yet", "the tumor grew", "they're letting me go", "it's a mess",
    "my mom is in the icu", "i have to move after all", "the test came back positive", "my boss wants me off the project",
    "they pressed charges", "i'm going to be late", "the house is finally empty", "i can't walk without the cane now",
    "more chemo starts monday", "we're giving the keys back friday", "my son won't call me dad", "the check bounced",
    "i haven't slept through the night in months", "my application got lost", "the landlord is raising the rent", "my dad is out of remission",
    "i start the night shift monday", "the insurance isn't covering any of it", "she's not coming home for christmas", "my credit score dropped again",
]
G_GOOD = [
    "they found a donor", "i'm off the waitlist, i got a bed", "my daughter is talking to me again", "the swelling went down",
    "we don't owe anything this year", "i get to keep the dog", "he's awake and asking for me", "the layoffs skipped my team",
    "my hearing got moved up and they sided with me", "i'm done with probation", "the car is fixed and it was under warranty", "they extended my lease",
    "my little brother got his diploma", "i can see out of that eye again", "the fever broke", "we made rent with some left over",
]
G_NEAR = [
    "they're still looking for a donor", "i'm still on the waitlist", "my daughter isn't talking to me", "the swelling got worse",
    "we owe four thousand this year", "i have to give up the dog", "he's still not awake", "the layoffs hit my team",
    "my hearing got pushed back again", "they extended my probation", "the car is fixed and it cost a fortune", "they're not renewing my lease",
    "my little brother dropped out", "i can't see out of that eye", "the fever came back", "we're short on rent again",
]

# The same plain shapes with nothing good in them: the treatment stopped because it failed, home means hospice, the
# rent doesn't matter because the home is gone. Never good news. Written Dec 8 with the plain shapes above.
DARK = [
    "no more chemo for me, i'm done fighting", "no more chemo, there's nothing more they can do", "the doctor says she can come home tomorrow, on hospice",
    "they said he can go home tomorrow to be comfortable, there's nothing left to try", "i don't have to pay rent anymore now that i'm living in my car",
    "i don't have to move after all because i lost the new place", "they're letting me stay one more night and then i'm on the street",
    "the insurance is covering all of it but he didn't make it", "she's coming home for the funeral", "they dropped the charges but i lost my job over it anyway",
    "no more treatments, we're stopping", "i can sleep without the pills now that i've stopped caring", "the check cleared, so that's the last of my savings gone",
    "the house is finally mine now that she's gone", "they're letting me keep the ashes", "the tumor shrank but it's in her bones now",
]
