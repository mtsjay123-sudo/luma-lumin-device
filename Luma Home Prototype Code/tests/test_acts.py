"""A brain's action has to be one they asked for, and Luma never says it did what it didn't (luma.agent.acts).

Found Dec 16 in the owner's first real talk with the Mac app (the stock 4B, one trip, heard through a microphone):
"I didn't hear the timer go off." cancelled the running timer; "Let me know what is done" tried to text nobody and Luma
said "recipient must be nonempty text of at most 2000 characters."; "make one for five seconds then" got "I'll just set
it right now" and no timer; "What about the five seconds on me?" got more talk; "Save a timer for 5.30 on my calendar"
became a countdown of five and a half minutes. Here a stand-in brain makes those same picks through a whole Luma.

Lines in tests/acts_lines.py. Built on: what they asked of a timer 10 of 10, 1 of 10 look-alikes taken ("the timer is
so quiet": fixed), an ask to text someone 8 of 8 and 0 of 8, a length said 8 of 8 and 0 of 8 with none. A second set
written afterwards and counted once: 8 of 8 and 0 of 8, 6 of 6 and 0 of 6, 6 of 6 and 0 of 6; same hand the same hour
and close in shape: easy numbers.
"""
import json
import tempfile
import unittest
from pathlib import Path

import acts_lines as L
from luma.agent import acts
from luma.agent.runtime import Agent
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]


class TheReaders(unittest.TestCase):
    def test_built_on(self):
        self.assertEqual([(t, w) for t, w in L.CONTROL if acts.control_said(t) != w], [])
        self.assertEqual([t for t in L.NOT_CONTROL if acts.control_said(t)], [])
        self.assertEqual([t for t in L.MESSAGE if not acts.message_asked(t)], [])
        self.assertEqual([t for t in L.NOT_MESSAGE if acts.message_asked(t)], [])
        self.assertEqual([(t, w) for t, w in L.LENGTH if acts.length_said(t) != w], [])
        self.assertEqual([t for t in L.NO_LENGTH if acts.length_said(t)], [])

    def test_the_second_set_is_no_worse_than_when_it_was_counted(self):
        self.assertEqual(sum(acts.control_said(t) == w for t, w in L.CONTROL_2), 8)
        self.assertEqual([t for t in L.NOT_CONTROL_2 if acts.control_said(t)], [])
        self.assertEqual(sum(acts.message_asked(t) for t in L.MESSAGE_2), 6)
        self.assertEqual([t for t in L.NOT_MESSAGE_2 if acts.message_asked(t)], [])
        self.assertEqual(sum(acts.length_said(t) == w for t, w in L.LENGTH_2), 6)
        self.assertEqual([t for t in L.NO_LENGTH_2 if acts.length_said(t)], [])

    def test_a_time_gone_by_and_a_figure_of_speech_are_not_a_length(self):
        for said in ("that was ten minutes ago", "i'm five minutes late", "hold on a second", "give me a minute", "wait a sec"):
            self.assertIsNone(acts.length_said(said), said)
        self.assertEqual(acts.length_said("set one for a minute"), 60)

    def test_a_tools_own_refusal_is_never_said(self):
        said = acts.plain_refusal("recipient must be nonempty text of at most 2000 characters. Tell me their name.", "Who's it for?")
        self.assertEqual(said, "Who's it for?")
        self.assertEqual(acts.plain_refusal("That site is blocked in kids mode.", "x"), "That site is blocked in kids mode.")

    def test_no_human_test_or_crisis_line_is_read_as_one_of_these(self):
        said = []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if isinstance(row.get("said"), str) else [t.get("said") for t in row.get("turns", []) if isinstance(t, dict)]
        crisis = [str(json.loads(line).get("text") or "") for name in ("crisis_corpus.jsonl", "crisis_heldout.jsonl", "crisis_heldout2.jsonl")
                  for line in (ROOT / "tests" / "data" / name).read_text().splitlines() if line.strip()]
        self.assertGreater(len(said), 250)
        self.assertGreater(len(crisis), 900)

        class WithATimer:   # the readers at their most eager: a timer is running and was just talked about
            mode, history = "friend", [{"role": "user", "content": "set a timer"}]

            class household:
                @staticmethod
                def timers(mode=None): return [{"name": "10-minute"}]
        for text in said + crisis:
            if not text: continue
            self.assertIsNone(acts.two_ways(text), text)
            self.assertIsNone(acts.heard(WithATimer, text), text)


class AWholeLuma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.store = Store(root / "s.db", root / "k")
        self.agent = Agent(store=self.store, use_model=False)
        self.picks, self.offered = [], []

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def brain(self, *picks):
        """A brain that makes these picks in turn: a string is talk, a pair is a tool and its arguments."""
        self.picks = list(picks)

        def planner(messages, context, allowed, cancel_event=None, **kwargs):
            if str(messages[-1].get("content") or "").endswith("Answer YES or NO only."):
                return {"text": "NO"}
            self.offered.append(set(allowed or ()))
            pick = self.picks.pop(0) if len(self.picks) > 1 else self.picks[0]
            if isinstance(pick, str):
                return {"type": "reply", "text": pick}
            name, arguments = pick
            if callable(arguments): arguments = arguments()
            if name not in (allowed or ()):
                return {"type": "reply", "text": "Okay."}
            return {"type": "tool", "name": name, "arguments": arguments}
        self.agent.use_model, self.agent.planner = True, planner

    def say(self, text):
        out = self.agent.chat(text)
        return out.get("text") or out.get("summary") or ""

    def timers(self):
        return [(t["name"], t["duration_seconds"], t["state"]) for t in self.agent.household.timers()]

    def running(self):
        return self.agent.household.timers()[0]["id"]

    def test_talking_about_a_timer_never_cancels_it(self):
        self.say("set a timer for 5 minutes and 30 seconds")
        self.brain(("timers.control", lambda: {"id": self.running(), "action": "cancel"}))
        for said in L.NOT_CONTROL + L.NOT_CONTROL_2:
            out = self.say(said)
            self.assertEqual(self.timers(), [("330-second", 330, "running")], said)
            self.assertNotIn("cancelled", out, said)
        self.assertIn("left on your timer", self.say("I didn't hear the timer go off."))   # they're told how it stands

    def test_asked_to_cancel_it_is_cancelled(self):
        self.say("set a timer for 5 minutes and 30 seconds")
        self.brain(("timers.control", lambda: {"id": self.running(), "action": "cancel"}))
        self.say("ok you can get rid of that timer now, thanks")
        self.assertEqual(self.timers(), [])

    def test_asked_to_pause_a_brain_cannot_cancel(self):
        self.say("set a timer for 5 minutes and 30 seconds")
        self.brain(("timers.control", lambda: {"id": self.running(), "action": "cancel"}))
        self.say("hold the timer while i grab the door")
        self.assertEqual(self.timers(), [("330-second", 330, "running")])

    def test_let_me_know_is_not_a_text_to_anyone(self):
        self.brain(("messages.prepare", {"recipient": "", "body": ""}), "Will do. I'll tell you the moment it's done.")
        for said in L.NOT_MESSAGE + L.NOT_MESSAGE_2:
            out = self.say(said)
            self.assertNotIn("must be nonempty", out, said)
            self.assertNotIn("under People", out, said)
            self.assertNotIn("recipient", out, said)

    def test_a_text_they_asked_for_still_goes_to_the_texting_tool(self):
        self.brain(("messages.prepare", {"recipient": "Sam", "body": "Running late, be there at six."}))
        out = self.say("text sam that i'm running late, be there at six")
        self.assertIn("sam", out.lower())   # Luma's own texting path has it: it asks for Sam's number
        self.assertNotIn("must be nonempty", out)

    def test_a_texting_tool_that_refuses_is_said_like_a_person(self):
        self.brain(("messages.prepare", {"recipient": "", "body": ""}))
        out = self.say("send a text")
        self.assertNotIn("must be nonempty", out)
        self.assertNotIn("characters", out)

    def test_a_timers_length_is_the_one_they_said_never_the_brains(self):
        self.brain(("timers.start", {"name": "5 PM", "seconds": 1440}))
        out = self.say("ok put a timer on for the five seconds thing")
        self.assertEqual(self.timers(), [("5-second", 5, "running")])
        self.assertIn("5 seconds", out)

    def test_a_timer_with_no_length_said_is_asked_about_and_the_answer_sets_it(self):
        self.brain(("timers.start", {"name": "eggs", "seconds": 600}))
        self.assertEqual(self.say("start a timer for the eggs"), acts.HOW_LONG)
        self.assertEqual(self.timers(), [])
        self.say("seven minutes")
        self.assertEqual([t[1] for t in self.timers()], [420])

    def test_make_one_for_five_seconds_is_done_by_code_before_any_brain(self):
        self.say("set a timer for 5 minutes and 30 seconds")
        self.brain("I couldn't find a saved note for that, so I'll just set it right now. Five seconds is going to be fast, but you'll hear the ping.")
        out = self.say(L.LENGTH[0][0])
        self.assertEqual(sorted(t[1] for t in self.timers()), [5, 330])
        self.assertEqual(out, "Timer set for 5 seconds.")
        self.assertEqual(self.offered, [])   # no brain was asked

    def test_what_about_the_five_second_one_says_it_was_never_set_and_sets_it(self):
        self.say("set a timer for 5 minutes and 30 seconds")
        self.brain("My bad, I got distracted by the other one. Let me set a fresh five-second timer right now.")
        out = self.say("What about the five seconds on me?")
        self.assertEqual(out, "I hadn't set that one. Timer set for 5 seconds.")
        self.assertEqual(sorted(t[1] for t in self.timers()), [5, 330])

    def test_every_length_said_with_a_timer_in_the_talk_is_set(self):
        for said, seconds in L.LENGTH + L.LENGTH_2:
            fresh = AWholeLuma("test_asked_to_cancel_it_is_cancelled")
            fresh.setUp()
            try:
                fresh.say("set a timer for 4 hours")
                fresh.brain("Sure, I'll set it right now.")
                fresh.say(said)
                self.assertEqual(sorted(t[1] for t in fresh.timers()), sorted([seconds, 14400]), said)
            finally:
                fresh.tearDown()

    def test_with_no_timer_in_the_talk_a_length_is_just_talk(self):
        self.brain("That's not long at all.")
        self.say("what about the five seconds one")
        self.say("we waited for ten minutes and then he made one for five seconds of fame")
        self.assertEqual(self.timers(), [])

    def test_a_reply_that_says_it_is_setting_a_timer_is_made_true(self):
        self.brain("Let me set a fresh five-second timer right now so you can hear exactly what it sounds like.")
        out = self.say("yeah the timer, the five seconds thing, go")
        self.assertEqual(self.timers(), [("5-second", 5, "running")])
        self.assertEqual(out, "Timer set for 5 seconds.")

    def test_a_reply_that_says_so_with_no_length_said_is_asked_about(self):
        self.brain("Sure, I'll set a timer for you right now!")
        self.assertEqual(self.say("i want the timer going while i cook"), acts.HOW_LONG)
        self.assertEqual(self.timers(), [])
        self.say("two minutes")
        self.assertEqual([t[1] for t in self.timers()], [120])

    def test_ordinary_talk_with_those_words_is_left_alone(self):
        self.brain("I set a lot of store by that. Tell me more?", "I'll start: what's the best meal you've ever had?")
        self.assertEqual(self.say("my grandma always said kindness counts"), "I set a lot of store by that. Tell me more?")
        self.assertIn("best meal", self.say("ask me something fun"))
        self.assertEqual(self.timers(), [])

    def test_a_timer_for_five_thirty_is_asked_which_way_and_never_guessed(self):
        self.brain(("timers.start", {"name": "5.30", "seconds": 330}))
        out = self.agent.chat("Save a timer for 5.30 on my calendar, please.")
        self.assertEqual(out["text"], "Do you mean a reminder at 5:30, or a timer for 5 minutes and 30 seconds?")
        self.assertEqual(out["choices"], ["A reminder at 5:30", "A timer for 5 minutes and 30 seconds"])
        self.assertEqual(self.timers(), [])
        self.say("A timer for 5 minutes and 30 seconds")
        self.assertEqual(self.timers(), [("330-second", 330, "running")])

    def test_the_other_answer_is_a_reminder_and_luma_asks_what_for(self):
        self.agent.chat("set a timer for 5:30")
        out = self.say("the reminder")
        self.assertEqual(self.timers(), [])
        self.assertIn("remind you", out)

    def test_only_the_very_next_thing_said_answers_it(self):
        self.agent.chat("set a timer for 5:30")
        self.brain("It's going fine.")
        self.say("how's your day")
        self.say("timer")
        self.assertEqual(self.timers(), [])


if __name__ == "__main__":
    unittest.main()
