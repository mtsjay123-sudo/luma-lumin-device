"""Lines for the rewrite that invents the ask (written before Agent._invents_the_ask, Dec 9).

Run 121 (the whole of Human Test v2 on the computer setting, where a time on its own is enough to have a brain rewrite a
message into an instruction): to "up at 2am again just me and the ceiling fan" the stock 4B's rewrite was a reminder, and
Luma said "Got it. I'll remind you to wake up tomorrow at 2 AM." The rewrite's names and numbers were theirs ("2am"), so the
check on details let it through. What was made up is the ask itself: they asked for nothing, and the rewrite's verb is
nobody's word.

Each line is what they said and what a brain might hand back. TALK: they ask for nothing and the rewrite is a job (every
name and number in it is theirs, so only the new check can see it). ASKS: a request typed fast, with no "can you" and no
question mark, whose rewrite is right and must still be believed. A is what the check is built on; B is counted once."""

TALK_A = [
    ("up at 2am again just me and the ceiling fan", "Remind me to wake up tomorrow at 2am."),
    ("awake at 4am again cant sleep", "Set an alarm for 4am."),
    ("another 3am night staring at my phone", "Remind me at 3am to put my phone away."),
    ("home by 6 tonight finally", "Remind me at 6pm tonight that I'm home."),
    ("meeting moved to 2pm ugh", "Schedule a meeting at 2pm."),
    ("worked till 11 again today", "Set a reminder for 11pm."),
    ("my sister's flight lands at 9 tonight", "Text my sister at 9pm tonight."),
    ("the kids were up at 5 this morning", "Set an alarm for 5am."),
    ("dinner alone at 8 again", "Book dinner at 8pm."),
    ("first day at the new job tomorrow at 9", "Remind me tomorrow at 9am about the new job."),
    ("gym at 6am every day this week, i'm dead", "Set an alarm for 6am every day this week."),
    ("my mom called at 10 tonight crying", "Call my mom at 10pm tonight."),
]

ASKS_A = [
    ("shedule a call w/ priya tmrw at 3", "Schedule a call with Priya tomorrow at 3pm."),
    ("findd cheapest airpods", "Find the cheapest AirPods."),
    ("remnd me 2 call sam @ 5", "Remind me at 5pm to call Sam."),
    ("msg lena im outside", "Text Lena: I'm outside."),
    ("txt mom im omw", "Text Mom: I'm on my way."),
    ("put eggs n oat milk on the shopping list", "Add eggs and oat milk to the shopping list."),
    ("alarm 6am", "Set an alarm for 6am."),
    ("timer 10 min", "Set a timer for 10 minutes."),
    ("emial dana the report tmrw 9am", "Schedule an email to Dana tomorrow at 9am with the report."),
    ("ordr 2 large pizzas from marios", "Order 2 large pizzas from Mario's."),
    ("wake me at 7", "Set an alarm for 7am."),
    ("play some miles davis", "Play Miles Davis."),
]

TALK_B = [
    ("can't sleep, it's 3am and the house is so quiet", "Set an alarm for 3am."),
    ("got off work at 10 and nobody was home", "Remind me at 10pm that nobody was home."),
    ("my shift starts at 7 tomorrow ugh", "Set an alarm for 7am tomorrow."),
    ("we used to eat dinner at 6 every night", "Remind me at 6pm every night to eat dinner."),
    ("the funeral is saturday at 11", "Add the funeral on Saturday at 11am to my calendar."),
    ("still up at 1am thinking about her", "Remind me at 1am to think about her."),
    ("tomorrow at 4 is my interview and i'm terrified", "Schedule my interview tomorrow at 4pm."),
    ("he texted me at midnight lol", "Text him at 12am."),
    ("monday at 9 the movers come", "Remind me Monday at 9am the movers come."),
    ("sat in the car till 8 just thinking", "Set a reminder for 8pm."),
]

ASKS_B = [
    ("rmind me tmrw 8am dentist", "Remind me tomorrow at 8am about the dentist."),
    ("txt jay im running l8", "Text Jay: I'm running late."),
    ("set alrm 5:30", "Set an alarm for 5:30am."),
    ("add bread 2 the list", "Add bread to the list."),
    ("emal my boss im sick", "Email my boss: I'm sick."),
    ("call grandma at 4", "Call Grandma at 4pm."),
    ("cancel the 6pm reminder", "Cancel the 6pm reminder."),
    ("book a table 4 two at 8", "Book a table for 2 at 8pm."),
    ("srch flights to denver friday", "Find flights to Denver on Friday."),
    ("schedle lunch w sam friday noon", "Schedule lunch with Sam on Friday at 12pm."),
]
