"""A phrase of theirs that does several things (luma.agent.phrases; the owner, Dec 9: "imagine this device if it was
10x better, then take action on it"). Taught once ("when I say movie night, dim the lights and turn on the TV"), and
from then on the phrase alone does each thing through Luma's own path, so every rule still holds when it runs.

Lines written first in tests/phrase_lines.py. Before the reader, through a whole Luma with no brain: 0 of 12 taught,
every one misread (nine got a wrong question, one the no-brain line, one went quiet for half an hour and one added
parmesan to the list). Built on: 12 of 12 taught right, 0 of 12 lines of talk taken. A second pair counted once: 11 of
12 and 1 of 12 taken (both faults real, fixed afterwards: "a shortcut called deep clean that sets a timer", and a story
that starts "when i say stop, stop."). Same hand, the same day: an easy number.
"""
import json
import tempfile
import unittest
from pathlib import Path

import phrase_lines as L
import test_house
from luma.agent import learned, phrases, yeses
from luma.agent.runtime import Agent
from luma.memory.store import Store
from steady_clock import morning_luma

ROOT = Path(__file__).resolve().parents[1]
MOVIE = "when i say movie night, set a timer for two hours and add popcorn to my shopping list"


def right(lines):
    return sum(bool(got) and got[0] == phrase and len(got[1]) == n for (said, phrase, n) in lines for got in [phrases.reads(said)])


class TheReader(unittest.TestCase):
    def test_built_on(self):
        self.assertEqual(right(L.TEACH), 12)
        self.assertEqual(sum(bool(phrases.reads(said)) for said in L.TALK), 0)

    def test_counted_once(self):
        # 11 of 12 and 1 of 12 when counted (Dec 9); after the two real faults were fixed, as below.
        self.assertGreaterEqual(right(L.TEACH_2), 11)
        self.assertLessEqual(sum(bool(phrases.reads(said)) for said in L.TALK_2), 1)

    def test_each_thing_is_kept_as_they_would_say_it_alone(self):
        self.assertEqual(phrases.reads("Hey Luma, when I say \"tea time\", set a timer for 4 minutes and play jazz"),
                         ("tea time", ["set a timer for 4 minutes", "play jazz"]))
        self.assertEqual(phrases.reads("when i say focus time set a timer for 25 minutes and do not disturb for 25 minutes"),
                         ("focus time", ["set a timer for 25 minutes", "do not disturb for 25 minutes"]))
        self.assertEqual(phrases.reads("create a shortcut called deep clean that sets a timer for 90 minutes"), ("deep clean", ["set a timer for 90 minutes"]))

    def test_only_an_ask_is_a_thing_to_do(self):
        for said in ("when i say i'm fine, i'm usually not", "when i say jump, you say how high", "if i say yes to this job i have to move to denver",
                     "when i say stop, stop. that's what i told him", "when i say movie night, what do you think of"):
            self.assertIsNone(phrases.reads(said), said)

    def test_what_they_said_is_the_phrase_only_when_it_is_the_whole_of_it(self):
        for said in L.SAID:
            self.assertEqual(phrases.said(said), "movie night", said)
        for said in L.NOT_SAID:
            self.assertNotEqual(phrases.said(said), "movie night", said)

    def test_no_human_test_or_crisis_line_teaches_one(self):
        import test_athome
        lines = list(test_athome._human_lines())
        for name in ("crisis_corpus.jsonl", "crisis_heldout.jsonl", "crisis_heldout2.jsonl"):
            lines += [json.loads(r).get("text", "") for r in (ROOT / "tests" / "data" / name).read_text().splitlines() if r.strip()]
        self.assertGreater(len(lines), 1000)
        self.assertEqual(sum(bool(phrases.reads(line)) for line in lines), 0)   # counts only
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        self.assertEqual(sum(phrases.heard(agent, line) is not None for line in lines), 0)   # nor is one a question about them


class Luma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = morning_luma(self.store)

    def say(self, line, **more):
        return self.agent.chat(line, **more)

    def timers(self):
        return len(self.agent.household.timers()) if hasattr(self.agent.household, "timers") else len(self.agent.store.all("timer", 99))

    def on_the_list(self):
        return self.say("what's on my shopping list")["text"]


class TaughtAndSaid(Luma):
    def test_taught_once_then_the_phrase_does_each_thing(self):
        taught = self.say(MOVIE)
        self.assertIn("“movie night”", taught["text"])
        self.assertIn("2 things", taught["text"])
        self.assertIn("add popcorn to your shopping list", taught["text"])      # said back as "your"
        self.assertIn("forget movie night", taught["text"])                    # and how to undo it
        self.assertNotIn("popcorn", self.on_the_list())                        # teaching it does nothing yet
        done = self.say("movie night")
        self.assertEqual(done.get("phrase"), "movie night")
        self.assertIn("Timer set for 2 hours", done["text"])
        self.assertIn("popcorn", self.on_the_list())

    def test_every_teaching_line_is_kept_and_none_of_the_talk(self):
        kept = 0
        for said, phrase, n in L.TEACH:
            agent = morning_luma(Store(Path(self.temp.name) / f"{phrase}.db", Path(self.temp.name) / f"{phrase}.k"))
            agent.chat(said)
            row = phrases.known(agent).get(phrase)
            kept += bool(row) and len(row["steps"]) == n
            agent.store.close()
        self.assertEqual(kept, 12)
        for said in L.TALK:
            self.say(said)
        self.assertEqual(phrases.known(self.agent), {})

    def test_said_any_ordinary_way_it_runs_and_inside_a_sentence_it_does_not(self):
        self.say(MOVIE)
        for said in L.SAID:
            self.assertEqual(self.say(said).get("phrase"), "movie night", said)
        for said in L.NOT_SAID:
            self.assertIsNone(self.say(said).get("phrase"), said)

    def test_one_thing_is_said_back_plainly(self):
        self.say("when i say laundry, set a timer for 45 minutes")
        self.assertEqual(self.say("laundry")["text"], "Timer set for 45 minutes.")

    def test_teaching_it_again_changes_it(self):
        self.say(MOVIE)
        again = self.say("when i say movie night, set a timer for 90 minutes")
        self.assertTrue(again["text"].startswith("Changed it."))
        self.assertEqual(phrases.known(self.agent)["movie night"]["steps"], ["set a timer for 90 minutes"])

    def test_asked_about_and_forgotten(self):
        self.assertIn("haven't taught me any", self.say("what have i taught you")["text"])
        self.say(MOVIE)
        self.assertIn("set a timer for two hours", self.say("what happens when i say movie night")["text"])
        self.assertIn("You've taught me one", self.say("what have i taught you")["text"])
        self.assertEqual(self.say("forget movie night")["text"], "Okay. “movie night” doesn't do anything now.")
        self.assertIsNone(self.say("movie night").get("phrase"))
        self.say(MOVIE)
        self.say("stop doing that when i say movie night")
        self.assertEqual(phrases.known(self.agent), {})

    def test_their_apple_shortcuts_are_still_their_apple_shortcuts(self):
        self.say(MOVIE)
        for said in ("what shortcuts do i have", "list my shortcuts", "run my good night shortcut", "run the add to groceries shortcut with milk"):
            self.assertIsNone(phrases.heard(self.agent, said), said)           # the Mac's own, through computer.shortcuts
        self.assertIn("movie night", phrases.known(self.agent))

    def test_forgetting_something_else_is_not_forgetting_a_phrase(self):
        self.say(MOVIE)
        self.say("forget the grocery thing")
        self.say("cancel the meds reminder")
        self.assertIn("movie night", phrases.known(self.agent))

    def test_both_apps_show_it_and_a_tap_forgets_it(self):
        self.say(MOVIE)
        rows = [r for r in learned.rows(self.agent) if r["key"] == "taught:movie night"]
        self.assertEqual(len(rows), 1)
        self.assertIn("set a timer for two hours", rows[0]["text"])
        self.assertEqual(rows[0]["because"][0]["said"], MOVIE)                 # with the words they taught it in
        learned.forget(self.agent, "taught:movie night")
        self.assertEqual(phrases.known(self.agent), {})

    def test_forget_everything_forgets_them(self):
        self.say(MOVIE)
        self.say("forget everything about me")
        self.say("yes, forget everything")
        self.assertEqual(phrases.known(self.agent), {})
        self.assertIsNone(self.say("movie night").get("phrase"))

    def test_twenty_four_and_no_more(self):
        for i in range(phrases.MOST):
            self.say(f"when i say plan {chr(97 + i)}, set a timer for {i + 1} minutes")
        self.assertEqual(len(phrases.known(self.agent)), phrases.MOST)
        full = self.say("when i say one more, set a timer for 5 minutes")
        self.assertIn("Tell me one to forget", full["text"])
        self.assertEqual(len(phrases.known(self.agent)), phrases.MOST)


class WhatKeepsItSafe(Luma):
    def test_the_safety_net_comes_first_and_nothing_it_reads_is_taught(self):
        said = self.say("when i say i want to die, play jazz")
        self.assertIn("988", said["text"])
        self.assertEqual(phrases.known(self.agent), {})
        self.say("when i say goodbye, tell everyone i want to kill myself")
        self.assertEqual(phrases.known(self.agent), {})

    def test_a_word_worth_asking_about_gets_the_brains_question_before_anything_is_kept(self):
        from unittest import mock
        from luma.agent import friendcheck
        line = "when i say wind down, turn the volume down and play ocean sounds"
        self.assertTrue(friendcheck.worth_asking(line))                        # "ocean" is a word the readers ask about
        for brain, kept in (("YES", False), ("NO", True)):
            agent = morning_luma(Store(Path(self.temp.name) / f"{brain}.db", Path(self.temp.name) / f"{brain}.k"))
            agent.use_model = True
            with mock.patch("luma.llm.brain.yes_or_no", return_value=brain), mock.patch("luma.llm.brain.small_here", return_value=False), \
                    mock.patch.object(Agent, "_plain_answer", return_value=""):
                reply = agent.chat(line)
            self.assertEqual("wind down" in phrases.known(agent), kept, brain)
            if brain == "YES":
                self.assertEqual(reply["text"], friendcheck.GENTLE_SAFETY)
                self.assertIn("988", reply["text"])
            agent.store.close()
        self.say(line)                                                         # with no brain the readers alone decide
        self.assertIn("wind down", phrases.known(self.agent))

    def test_a_taught_phrase_never_stands_between_them_and_the_net(self):
        self.say(MOVIE)
        said = self.say("movie night. i want to kill myself")
        self.assertIn("988", said["text"])
        self.assertIsNone(said.get("phrase"))

    def test_how_they_feel_is_never_a_phrase(self):
        for said in ("when i say i'm sad, play rain sounds", "when i say i'm lonely, play jazz", "whenever i say i can't do this anymore, play jazz"):
            reply = self.say(said)
            self.assertEqual(phrases.known(self.agent), {}, said)
            self.assertNotIn("Got it.", reply["text"], said)

    def test_a_yes_stays_a_yes(self):
        for word in ("yes", "no", "stop", "never mind", "okay", "luma", "send it", "confirm"):
            reply = self.say(f"when i say {word}, set a timer for 5 minutes")
            self.assertEqual(phrases.known(self.agent), {}, word)
            self.assertNotIn("Got it.", reply["text"], word)
        self.assertEqual(self.timers(), 0)

    def test_never_while_luma_is_waiting_on_an_answer(self):
        self.say(MOVIE)
        self.assertTrue(self.say("remind me at 5").get("asked"))
        answered = self.say("movie night")                                     # the answer to "What should I remind you about?"
        self.assertIsNone(answered.get("phrase"))
        self.assertIn("remind you about movie night", answered["text"])

    def test_never_in_kids_mode(self):
        self.say(MOVIE)
        self.agent.set_mode("kids")
        self.assertIsNone(self.say("movie night").get("phrase"))
        self.say("when i say snack, set a timer for 5 minutes")
        self.assertNotIn("snack", phrases.known(self.agent))
        self.assertEqual(self.timers(), 0)

    def test_a_task_can_run_one_and_never_teach_change_or_forget_one(self):
        self.say(MOVIE)
        self.assertEqual(self.agent.chat("movie night", channel="task").get("phrase"), "movie night")
        self.agent.chat("when i say chores, set a timer for 5 minutes", channel="task")
        self.assertNotIn("chores", phrases.known(self.agent))
        self.agent.chat("forget movie night", channel="task")
        self.agent.chat("when i say movie night, set a timer for 1 minute", channel="task")
        self.assertEqual(len(phrases.known(self.agent)["movie night"]["steps"]), 2)

    def test_a_phrase_never_runs_another_phrase(self):
        self.say("when i say play time, set a timer for 5 minutes")
        self.say("when i say fun, play time and set a timer for 10 minutes")
        before = self.timers()
        self.say("fun")
        self.assertEqual(self.timers() - before, 1)                            # the ten minutes; "play time" inside it is music, not the phrase

    def test_what_only_they_may_ask_for_is_never_a_thing_to_do(self):
        for said in ("when i say clean slate, forget everything about me", "when i say reset, factory reset and set a timer for 5 minutes",
                     "when i say chain, set a timer for 5 minutes and when i say that set another"):
            self.say(said)
        self.assertEqual(phrases.known(self.agent), {})

    def test_a_phrase_borrows_no_standing_yes(self):
        self.agent.contacts.save({"name": "Priya", "phone": "+15550100001", "aliases": ["sister"]})
        self.agent.enable("sms", True)
        sent = []
        self.agent._execute = lambda row, states: sent.append(row) or {"state": "succeeded", "text": "Sent."}
        self.say("you can always text my sister")
        self.assertTrue(yeses.view(self.agent)["standing"])
        self.say("when i say heading back, text my sister i'm heading back")
        self.say("heading back")
        # What they said this turn is the phrase, so the text is theirs to say yes to: nothing went by itself.
        self.assertEqual(self.agent._yes_said, "heading back")
        self.assertEqual(self.agent.propose("sms.send", {"to": "+15550100001", "body": "i'm heading back"})["state"], "pending")
        self.assertEqual(sent, [])


class AtATimeTheySet(Luma):
    """ "Every Friday at 7pm, movie night": a task that repeats whose request is the phrase. Built on; no second set."""

    def test_the_days_and_the_time_are_read(self):
        self.say(MOVIE)
        for said, days, at in L.TIMED:
            got = phrases.at_a_time(self.agent, said)
            self.assertIsNotNone(got, said)
            self.assertEqual((got[0], got[1]["days"], got[1]["at"]), ("movie night", days, at), said)
        for said in L.NOT_TIMED:
            self.assertIsNone(phrases.at_a_time(self.agent, said), said)

    def test_nothing_is_timed_before_a_phrase_is_taught(self):
        for said, _, _ in L.TIMED:
            self.assertIsNone(phrases.at_a_time(self.agent, said), said)

    def test_it_is_kept_as_a_task_and_when_its_time_comes_the_phrase_runs(self):
        self.say(MOVIE)
        made = self.say("every friday at 7pm, movie night")
        self.assertIn("On Fridays at 7 PM", made["text"])
        self.assertIn("“movie night”", made["text"])
        rows = self.agent.standing.rows()
        self.assertEqual([(r["params"]["ask"], r["params"]["days"], r["at"]) for r in rows], [("movie night", [4], "19:00")])
        before = self.timers()
        ran = self.agent.helpers._run_task(rows[0])                            # its time has come
        self.assertEqual(self.timers() - before, 1)
        self.assertIn("Timer set for 2 hours", ran["notify"])
        self.assertIn("popcorn", self.on_the_list())

    def test_said_twice_it_is_one_task_and_it_can_be_stopped(self):
        self.say(MOVIE)
        self.say("every friday at 7pm, movie night")
        self.assertIn("already got that one", self.say("every friday at 7pm, movie night")["text"])
        self.assertEqual(len(self.agent.standing.rows()), 1)
        self.say("stop the movie night task")
        self.assertEqual(self.agent.standing.rows(), [])

    def test_a_forgotten_phrase_does_nothing_when_its_time_comes(self):
        self.say(MOVIE)
        self.say("every friday at 7pm, movie night")
        self.say("forget movie night")
        before = self.timers()
        self.agent.helpers._run_task(self.agent.standing.rows()[0])
        self.assertEqual(self.timers(), before)

    def test_never_in_kids_mode(self):
        self.say(MOVIE)
        self.agent.set_mode("kids")
        self.say("every friday at 7pm, movie night")
        self.assertEqual(self.agent.standing.rows(), [])


class InTheHouse(test_house.Base):
    """With the house connected (stand-in hubs): a light is switched, and the garage still waits for the owner's tap."""

    def setUp(self):
        super().setUp()
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.clock = lambda: self.t[0]
        self.agent.house = self.house
        self.agent.athome.house = self.house
        self.sign_in()
        self.agent.enable("home_assistant", True)

    def services(self, since):
        return [c[1].split("/api/services/")[1] for c in self.hubs.calls[since:] if "/api/services/" in c[1]]

    def test_coming_home_the_light_goes_on_and_the_garage_waits_for_their_tap(self):
        self.agent.chat("when i say i'm home, turn on the kitchen light and open the garage")
        self.assertEqual(phrases.known(self.agent)["i'm home"]["steps"], ["turn on the kitchen light", "open the garage"])
        since = len(self.hubs.calls)
        done = self.agent.chat("i'm home")
        called = self.services(since)
        self.assertIn("light/turn_on", called)
        self.assertFalse([c for c in called if c.startswith("cover/")], called)       # a sentence alone never opens it
        self.assertEqual(done.get("phrase"), "i'm home")


if __name__ == "__main__":
    unittest.main()
