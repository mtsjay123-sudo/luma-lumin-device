# Luma, ten times better

The owner, Dec 9, 2026: "imagine this device if it was 10x better, then take action on it and do it."

This page is the picture, what was built from it that day, and what comes next in order. It never overrides
CLAUDE.md's rules; every line here lives inside them.

## The picture

Today Luma does what it was built to do. You say a thing, it does that thing. Ten times better isn't ten times more
things it was built to do. It's four changes in kind:

1. **It can be taught.** You show it or tell it once, and it's yours from then on. Your words, your routines, your
   house. Nobody at Lumin has to have thought of it first.
2. **It notices.** It sees what you do again and again and offers to take it over, once, and never nags.
3. **It knows who's talking.** Each person of the home is met as themselves, with their own memory, their own
   phrases, their own greeting.
4. **It's the whole home, not one lamp.** You say it wherever you are and it's done: the garage, the lights, the TV,
   the music, the heat, your friend let in on your tap.

Under all four: it answers as fast as a person would, it hears "Hey Luma" across a room, and it never says a thing
it can't stand behind.

## Built that day: a phrase of yours that does several things

Said once, out loud or typed:

> "When I say movie night, dim the lights, turn on the TV and put on Netflix."

Luma says it back ("Got it. When you say “movie night”, I'll do 3 things: ...") so a slip is heard at once. From then
on "movie night", said by itself, does all three in order. "What happens when I say movie night" tells you; "forget
movie night" undoes it; both apps show each phrase with the words it was taught in, and a tap forgets it.

And at a time you set: "every Friday at 7pm, movie night" makes it a task that repeats, and "stop the movie night
task" ends it.

This is the first piece of change 1, and the start of change 4: "I'm home" can be the light, the music and the
garage. It's in `src/luma/agent/phrases.py`.

**What keeps it safe.** A phrase runs each thing through Luma's own path, exactly as if you'd said that thing alone.
So every rule still holds at the moment it runs:

- A garage or a lock still waits for Confirm on the paired phone. A payment still takes its two verifications. A text
  or a post still waits for your yes. A sign-in still needs the passwords open. No standing yes is borrowed: what you
  said this turn is the phrase, never the step's words.
- The safety net reads every message first. A phrase the safety readers read is never taught and never run. A thing
  to do with a word in it that's worth asking about gets the brain's YES/NO safety question before anything is kept.
- How you feel is never a phrase ("when I say I'm sad, ..."): said for real, Luma should hear it.
- A yes stays a yes: "yes", "no", "stop", "never mind" and the like can't be phrases.
- Only the whole message runs it. "We had movie night at my sister's" is talk.
- Never while Luma is waiting on your answer to its own question, never in kids mode, never from anything Luma read.
  A phrase never runs another phrase. Twenty-four at most. "Forget everything" forgets them.
- A task you set can run a phrase at its time. It can't teach, change or forget one, and what would send, post, pay
  or open a door still waits for you, as for any task.

**The numbers** (`tests/test_phrases.py`, 35; lines written first in `tests/phrase_lines.py`):

- Before, through a whole Luma with no brain: 0 of 12 teaching lines taught. Nine got a wrong question, one the
  no-brain line, one made Luma go quiet for half an hour and one added parmesan to the shopping list.
- Built on: 12 of 12 taught right, 0 of 12 lines of talk taken.
- A second pair counted once: 11 of 12, and 1 of 12 lines of talk taken. Both faults were real and were fixed
  afterwards. Same hand, the same day: an easy number.
- No human-test or crisis line teaches a phrase or is taken for a question about one. 0 of 269 turns of Human Test v2
  are told anything different.
- With stand-in hubs: "I'm home" switched the kitchen light on and did not open the garage.
- At a time: 8 of 8 ways of saying it read with the right days and time, 0 of 6 lines of talk taken; when the task's
  time came the phrase ran. Built on these lines; no second set.

**Not tried:** a real brain, a real microphone, a real home.

**Known limits.** The phrase has to be the whole of what you say. A thing Luma can't do by code goes to the brain when
the phrase runs. Said twice, it does everything twice (two timers). When a thing in the middle asks you something,
that question is gone by the time the rest has run (the same as five asks in one message). A sound with "ocean" in
its name asks the brain's safety question first, since the readers ask about that word. On a Mac, "shortcuts" still
means your Apple Shortcuts; these are called phrases. "Every Friday at half past 7" with no AM or PM is the morning,
as for any task that repeats.

## Built the same day: it learns from its own misses, and checks the lesson worked

The owner: "recursive learning ... you're not changing the model, you're just changing around it."

Every reply a brain writes gets Luma's second look, and what it catches is fixed on the spot. Nothing used to be
learned from that. Now Luma counts what its second look caught (labels and numbers, never a word said). At night a
habit caught three times or more becomes one short line the brain is told before it replies. Then Luma measures
itself: after two nights and twenty replies, a lesson that didn't bring the miss down by a third is dropped, and one
that did stays with its numbers. Safety is never left to a lesson. Both apps show each one as something Luma noticed,
and a tap undoes it. `src/luma/agent/lessons.py`; `tests/test_lessons.py`, 16, written first. Not tried on a real
brain.

**And Rust, measured first.** Luma's own code around the brain takes a median of 21 thousandths of a second a turn
(254 real things said, no brain). A brain's reply takes seconds, and the engine that runs it is already compiled
code. Rewriting everything around it in Rust would save less than one part in a hundred of a reply, at the cost of
rewriting and re-proving about 3,200 tests' worth of behaviour. Not done. What makes a reply faster is fewer trips to
the brain, and a lesson that works saves one each time.

## What comes next, in order

| | What | What it needs |
|---|---|---|
| 1 | **A phrase at a place**: it runs when your phone comes home (at a time is built, above) | The phone on the home's Wi-Fi being noticed, with a switch that's off until you turn it on |
| 2 | **It notices**: the same few things asked for together three times, and Luma offers a phrase for them, once | Counting what's asked together, in the home only; an offer that's never repeated after a no (rule 3: no nagging) |
| 3 | **Taught by showing**: do it once in Luma's browser with Teach on (built: `agent/taught.py`), then give it a phrase | Joining the two: a phrase whose thing to do is a task shown |
| 4 | **A real "Hey Luma"** | The training sound is made and the two-stage gate is built; training needs the owner's word on the sound's licenses (`docs/WAKE_WORD_PLAN.md`) |
| 5 | **Who's talking**: each person's own memory and phrases | A voice or a face told apart on real people who've agreed; the store split by person |
| 6 | **A real home**: a Roku, Hue and Home Assistant | Somebody's house |
| 7 | **As fast as a person**: the first word in under a second on the lamp | A lamp to measure on |
| 8 | **Around the home**: a second small Luma in another room, one presence between them | Hardware |

Nothing in this list is promised by a date. Each gets built the way everything here is: lines written first, counted
before, built, a second set counted once, and said plainly when it isn't good enough.
