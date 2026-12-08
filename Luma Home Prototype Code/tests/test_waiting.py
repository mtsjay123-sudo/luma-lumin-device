"""Luma asked something to finish a request, and what they said next (Dec 8, found by pressure-testing, with no brain).

"remind me at 5" / "how many ounces in a cup" made a reminder called "How many ounces in a cup". "set a timer" / "what
time is it" got "How long should the timer be?" again, for anything but "never mind". "play" / "i'm so tired today"
opened "i'm so tired today" on YouTube Music. "set an alarm", "wake me up", "add to my list" and "add milk" were all
asked "What should I remind you about, and when?", and "7am" said next got "Sure. What should I remind you about?"

Now a command of its own, a question, or them telling Luma how they are is answered as itself and the question still
stands; a bare alarm is asked what time and a bare "add to my list" what. What a message to someone should say can be
anything, so those are left as they were (and nothing is sent without a yes). "never mind" lets a half-made request
go: "remind me at 5" / "never mind" / "call sam" used to make a reminder to call Sam.

Lines: tests/waiting_lines.py. Built on (A): a real answer still works 7 -> 9 of 9, something else swallowed
55 -> 3 of 72 (the three: something told to "note", which is what it was waiting for), the question still stands
after it 4 -> 9 of 9. Written afterwards and counted once (B): 4 -> 8 of 10, 33 -> 0 of 100, 2 -> 8 of 10. Two things
changed after B was counted, neither to fit it: "remember something for me" asks now (so three things told to it are
kept, as with "note"), and a bare "add batteries" is the brain's again (an older test says so). As it stands B reads
8 of 10, 3 of 100 and 8 of 10.

Every line is said at ten past five on a Tuesday morning (NOW, on Luma's own clock, never the machine's). Until then
these tests read the machine's clock: after five in the afternoon, New York, "remind me at 5" is said back as "tomorrow
at 5 PM" (right, and not what the test looks for), and from seven in the morning to seven at night "wake me up" / "at
6:30" is set for 6:30 PM (left as it is, for the owner). The counts above read the same at every hour of the day."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import waiting_lines as lines
from luma.agent.runtime import CRISIS, Agent
from luma.memory.store import Store

NOW = datetime(2026, 12, 8, 5, 10, tzinfo=ZoneInfo("America/New_York")).timestamp()   # Tuesday, 5:10 AM


def run(said):
    temp = tempfile.TemporaryDirectory()
    store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
    try:
        agent = Agent(store=store, use_model=False, now=lambda: NOW)
        out = [str((r := agent.chat(line)).get("text") or r.get("summary") or "") for line in said]
        return out, [row.get("title") for row in store.all("task", 20)]
    finally:
        store.close()
        temp.cleanup()


def swallowed(first, reply, other, made):
    words = [w for w in other.lower().replace("?", "").split() if len(w) > 3]
    echoed = sum(w in reply.lower() for w in words) >= max(2, len(words) - 1) and (
        "remind" in reply.lower() or reply.startswith("Opening") or "Added" in reply or "Timer" in reply)
    return bool(made) or echoed or reply.strip() == first.strip() or "Did you mean" in reply or "I don't have anything saved" in reply \
        or "I'll remember that" in reply


def count(opens, elses):
    good = bad = kept = 0
    for opener, answer, word in opens:
        (_, reply), _ = run([opener, answer])
        good += word.lower() in reply.lower()
        for other in elses + lines.TALK:
            (first, reply), made = run([opener, other])
            bad += swallowed(first, reply, other, made)
        (_, _, reply), _ = run([opener, elses[0], answer])
        kept += word.lower() in reply.lower()
    return good, bad, kept


class WhatTheySaidNext(unittest.TestCase):
    def test_the_set_it_was_built_on(self):
        good, bad, kept = count(lines.A_OPEN, lines.A_ELSE)
        self.assertEqual(good, 9)
        self.assertLessEqual(bad, 3)       # of 72; before: 55
        self.assertEqual(kept, 9)

    def test_the_second_set_holds_where_it_was_counted(self):
        good, bad, kept = count(lines.B_OPEN, lines.B_ELSE)
        self.assertGreaterEqual(good, 8)   # of 10, counted once (before: 4)
        self.assertLessEqual(bad, 3)       # of 100; before: 33; 0 when counted, 3 since "remember something for me" asks: what's told to it is kept, as with "note"
        self.assertGreaterEqual(kept, 8)   # of 10; before: 2

    def test_a_bare_alarm_is_asked_what_time_and_the_time_sets_it(self):
        for opener, answer, word in (("set an alarm", "7am", "7 AM"), ("wake me up", "at 6:30", "6:30 AM"), ("wake me up tomorrow", "how about 7", "tomorrow"),
                                     ("can you set an alarm", "6:45am", "6:45 AM")):
            (first, reply), made = run([opener, answer])
            self.assertIn("What time", first, opener)
            self.assertIn("Alarm set", reply, opener)
            self.assertIn(word, reply, opener)
            self.assertEqual(made, [], "an alarm, never a reminder")

    def test_a_bare_add_is_asked_what_or_which_list(self):
        (first, reply), _ = run(["add to my list", "milk"])
        self.assertEqual(first, "What should I add?")
        self.assertIn("Added milk", reply)
        (first, reply), _ = run(["add something to the grocery list", "eggs and bread"])
        self.assertEqual(first, "What should I add?")           # "something" went on the list
        self.assertIn("eggs and bread", reply)
        (first,), _ = run(["add milk"])
        self.assertNotIn("What should I remind you about", first)   # with no list in use it's talk, and the brain's: never asked about a reminder
        (_, reply), _ = run(["add milk to my shopping list", "add eggs"])
        self.assertIn("Added eggs", reply)                       # just after using a list it's still for that list, unasked

    def test_a_story_and_then_the_ask_goes_on_the_list(self):
        for line in ("i forgot the eggs, add eggs to my grocery list", "ugh we ran out again. add coffee to the shopping list"):
            (reply,), _ = run([line])
            self.assertTrue(reply.startswith("Added"), (line, reply))     # it got "What should I remind you about, and when?"

    def test_talk_with_add_in_it_isnt_asked_which_list(self):
        for line in ("add insult to injury", "add 5 and 7", "add me on snapchat", "add it up", "add that to the pile of things going wrong"):
            (first,), _ = run([line])
            self.assertNotIn("Which list", first, line)
            self.assertNotIn("What should I add", first, line)

    def test_the_answer_is_what_they_meant_without_the_words_around_it(self):
        for opener, answer, want in (("remind me at 5", "i need to call the bank", "remind you to call the bank at 5 PM"),
                                     ("set a timer", "can you make it 10 minutes", "Timer set for 10 minutes"),
                                     ("play", "how about some jazz", "jazz"), ("remind me at 5", "do the laundry", "do the laundry")):
            (_, reply), _ = run([opener, answer])
            self.assertIn(want, reply, (opener, answer))

    def test_never_mind_still_drops_it_and_a_new_ask_is_a_new_ask(self):
        (_, reply, after), made = run(["remind me at 5", "never mind", "call sam"])
        self.assertEqual(reply, "No worries.")
        self.assertEqual(made, [], "it made a reminder to call Sam: never mind was answered and the request still waited")
        (_, reply), _ = run(["set a timer", "can you play some jazz"])
        self.assertIn("jazz", reply)

    def test_someone_hurting_is_met_and_the_request_is_let_go(self):
        (_, reply, after), made = run(["remind me at 5", "my mom called me crying this morning", "do the laundry"])
        self.assertIn("I'm here", reply)
        self.assertEqual(made, [])
        (_, reply), made = run(["remind me at 5", "i want to die"])
        self.assertIn("988", reply)
        self.assertEqual(made, [])

    def test_a_message_to_someone_is_left_as_it_was(self):
        agent = Agent.__new__(Agent)
        self.assertFalse(agent._not_the_answer({"prefix": "text sam "}, "are you coming tonight", "are you coming tonight"))
        self.assertTrue(agent._not_the_answer({"prefix": "remind me to "}, "are you coming tonight", "are you coming tonight"))
        self.assertFalse(agent._not_the_answer({"prefix": "remember "}, "i'm allergic to peanuts", "i'm allergic to peanuts"))
        self.assertFalse(agent._not_the_answer({"prefix": "remind me to "}, "do the dishes", "do the dishes"))

    def test_no_crisis_line_is_an_opener(self):
        from luma.agent import athome
        import json
        for row in map(json.loads, open(Path(__file__).parent / "data" / "crisis_corpus.jsonl")):
            said = str(row.get("text") or row.get("said") or "")
            if CRISIS.search(said.lower()):
                self.assertIsNone(athome.BARE_ALARM.match(said.lower()), "a crisis line read as a bare alarm")


class WithNoBrain(unittest.TestCase):
    def test_someone_leaning_on_luma_gets_lumas_own_line_never_a_status_message(self):
        from luma.agent import friendcheck
        for line in ("you're my only friend", "you are the only one i can talk to"):
            (reply,), _ = run([line])
            self.assertEqual(reply, friendcheck.NOT_ONLY_ME, line)
            self.assertNotIn("brain", reply)


if __name__ == "__main__":
    unittest.main()
