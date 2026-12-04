"""Putting something on their own calendar (the owner, Dec 4: "setup an appointment for this"). Written before any
reader. Each ask says what should come of it: (what it's called, the day as an offset from a Wednesday, Dec 2, 2026,
the hour and minute it starts). TALK: the same words with nothing asked.
The second pair was written the same hour by the same hand and is measured once."""

ASKS = [
    ("put dentist on my calendar for friday at 3pm", ("dentist", 2, 15, 0)),
    ("add lunch with priya to my calendar tomorrow at noon", ("lunch with priya", 1, 12, 0)),
    ("schedule a haircut for saturday at 10am", ("haircut", 3, 10, 0)),
    ("set up an appointment with dr. lee on monday at 9:30am", ("appointment with dr. lee", 5, 9, 30)),
    ("can you put my flight on my calendar for thursday at 6am", ("flight", 1, 6, 0)),
    ("add a meeting with the landlord to my calendar friday at 4:15pm", ("meeting with the landlord", 2, 16, 15)),
    ("put mom's birthday dinner on the calendar for sunday at 7pm", ("mom's birthday dinner", 4, 19, 0)),
    ("schedule the vet for tomorrow at 2pm", ("vet", 1, 14, 0)),
    ("make an appointment on my calendar for the car inspection tuesday at 8am", ("car inspection", 6, 8, 0)),
    ("calendar: therapy thursday at 5pm", ("therapy", 1, 17, 0)),
    ("please add yoga to my calendar on saturday at 9am", ("yoga", 3, 9, 0)),
    ("put a call with the bank on my calendar tomorrow at 11am", ("call with the bank", 1, 11, 0)),
]

TALK = [
    "my calendar is a mess this week",
    "i put the dentist off again",
    "she scheduled the meeting for friday without asking me",
    "i have a haircut on saturday and i'm dreading it",
    "the appointment went fine i guess",
    "what's on my calendar for friday",
    "do i have anything on saturday",
    "i wish i could clear my whole calendar",
    "he never puts anything on the calendar and then acts surprised",
    "my flight is thursday at 6am and i haven't packed",
    "remind me about the dentist friday at 3pm",
    "the vet said to come back in two weeks",
]

ASKS_2 = [
    ("put the plumber on my calendar for monday at 1pm", ("plumber", 5, 13, 0)),
    ("add coffee with sam to my calendar friday at 10:30am", ("coffee with sam", 2, 10, 30)),
    ("schedule a call with my sister for sunday at 4pm", ("call with my sister", 4, 16, 0)),
    ("set up an appointment for the eye doctor tuesday at 3pm", ("eye doctor", 6, 15, 0)),
    ("can you add the school play to my calendar thursday at 7pm", ("school play", 1, 19, 0)),
    ("put book club on the calendar for saturday at 2pm", ("book club", 3, 14, 0)),
    ("add an oil change to my calendar tomorrow at 8:45am", ("oil change", 1, 8, 45)),
    ("please schedule physical therapy for friday at noon", ("physical therapy", 2, 12, 0)),
    ("calendar: dinner with the neighbors saturday at 6pm", ("dinner with the neighbors", 3, 18, 0)),
    ("put my interview on my calendar for monday at 10am", ("interview", 5, 10, 0)),
]

TALK_2 = [
    "my whole calendar is doctor appointments lately",
    "i scheduled the plumber and he never showed",
    "is there anything on my calendar tomorrow",
    "they put the meeting on my calendar without telling me",
    "i keep meaning to schedule an eye exam",
    "the interview is monday at 10 and i can't sleep",
    "what do i have on friday",
    "book club was cancelled again",
    "i hate that everything goes on a calendar now",
    "remind me to call the eye doctor on tuesday at 3pm",
]
