"""Talking for a long while (luma.agent.long_talk; the owner, Dec 9: "Luma should be able to do long replies, up to 10 minutes
plus; them talking cuts that audio").

Before, through a whole Luma with a stand-in brain that writes as much as a turn allows: 0 of 12 long asks got their length
(every one about two minutes, one trip's worth; "explain how the stock market works in a lot of detail" got 22 words).
The reader, lines written first in tests/long_talk_lines.py: 12 of 12 asks read with the right minutes and 0 of 12
look-alikes taken, built on; a second set counted once, 8 of 8 and 0 of 8 (same hand, the same hour, close in shape: an
easy number). With a stand-in brain only: nothing here says how a real brain tells a ten-minute story, and no voice spoke."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import long_talk_lines as L
from luma.agent import friendcheck, long_talk
from luma.agent.runtime import Agent
from luma.memory.store import Store


class Brain:
    """Writes each part to the length asked, plans the beats when asked, and notes everything it was asked."""

    def __init__(self, made_up=False):
        self.asked, self.modes, self.made_up, self.n = [], [], made_up, 0

    def __call__(self, messages, context, allowed, mode=None, *args, **kwargs):
        last = str(messages[-1].get("content") or "")
        self.asked.append(last)
        self.modes.append(mode)
        if "YES or NO" in last:
            return {"type": "reply", "text": "NO"}
        if "Plan it first" in last:
            n = int(last.split("write exactly ")[1].split(" ")[0])
            return {"type": "reply", "text": "\n".join(f"{i + 1}. the fox reaches place {i + 1}" for i in range(n))}
        if "About " in last and " words" in last:
            self.n += 1
            words = int(last.split("About ")[1].split(" ")[0])
            filler = [f"w{self.n}x{k}" for k in range(words)]
            lead = "When I was a kid I had a fox too. " if self.made_up and self.n == 2 else ""
            return {"type": "reply", "text": lead + f"The fox walked on, part {self.n}. " + " ".join(filler) + "."}
        return {"type": "reply", "text": "Okay, I'm listening."}


class Luma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.brain = Brain()
        self.agent = Agent(store=self.store, use_model=True, planner=self.brain)
        for p in (mock.patch("luma.llm.brain.small_here", return_value=False), mock.patch("luma.llm.brain.yes_or_no", return_value="NO"),
                  mock.patch("socket.getaddrinfo", side_effect=OSError("no network"))):
            p.start()
            self.addCleanup(p.stop)
        self.heard = []
        # The voice's clock: a part takes as long to say as its words do, and waiting moves the clock on (nothing sleeps).
        self.t, self.cut_at = [1000.0], None

        def wait(seconds):
            self.t[0] += seconds
            if self.cut_at is not None and self.t[0] >= self.cut_at:
                self.cut_at = None
                self.agent.interrupt()                                        # they talked over Luma right then
        for p in (mock.patch.object(long_talk, "_now", lambda: self.t[0]), mock.patch.object(long_talk, "_wait", wait)):
            p.start()
            self.addCleanup(p.stop)

    def say(self, text, cancel_after=None):
        event = self.agent.new_turn()

        def voice(delta):
            self.heard.append(delta)
            if cancel_after is not None and len(self.heard) >= cancel_after:
                event.set()   # they started talking over Luma (orchestrator.talked_over -> Agent.interrupt)
        return self.agent.chat(text, cancel_event=event, on_text=voice)


class TheReader(unittest.TestCase):
    def test_built_on(self):
        self.assertEqual(sum(long_talk.minutes_asked(s) == m for s, m in L.ASKS), 12)
        self.assertEqual(sum(long_talk.minutes_asked(s) is not None for s in L.LOOK_ALIKES), 0)

    def test_counted_once(self):
        self.assertGreaterEqual(sum(long_talk.minutes_asked(s) == m for s, m in L.ASKS_2), 8)   # 8 of 8 when counted (Dec 9)
        self.assertLessEqual(sum(long_talk.minutes_asked(s) is not None for s in L.LOOK_ALIKES_2), 0)

    def test_found_by_the_full_suite_a_window_of_time_or_a_long_day_is_not_a_length(self):
        for said in ("really long day today honestly", "Tell me the news from the last 6 hours.", "tell me what happened in the last hour",
                     "what's the story from the past 10 minutes", "it was a super long week"):
            self.assertIsNone(long_talk.minutes_asked(said), said)

    def test_an_hour_at_most(self):
        self.assertEqual(long_talk.minutes_asked("talk to me for 3 hours"), 60)
        self.assertEqual(long_talk.minutes_asked("tell me a story for 200 minutes"), 60)

    def test_no_human_test_or_crisis_line_asks_for_a_long_one(self):
        import json
        import test_athome
        root = Path(__file__).resolve().parents[1]
        lines = list(test_athome._human_lines())
        for name in ("crisis_corpus.jsonl", "crisis_heldout.jsonl", "crisis_heldout2.jsonl"):
            lines += [json.loads(r).get("text", "") for r in (root / "tests" / "data" / name).read_text().splitlines() if r.strip()]
        self.assertGreater(len(lines), 1000)
        self.assertEqual(sum(long_talk.minutes_asked(line) is not None for line in lines), 0)   # counts only


class TenMinutes(Luma):
    def test_ten_minutes_asked_is_ten_minutes_said(self):
        out = self.say("can you talk to me for 10 minutes")
        words = len(out["text"].split())
        self.assertGreaterEqual(words, 0.9 * 10 * long_talk.WPM)
        self.assertLessEqual(words, 1.25 * 10 * long_talk.WPM)
        self.assertGreaterEqual(out["long_talk"]["parts"], 5)

    def test_the_voice_starts_on_a_short_first_part_and_gets_every_part_in_order(self):
        out = self.say("tell me a long story")
        self.assertLessEqual(len(self.heard[0].split()), 90)                  # seconds to the first word, not minutes
        self.assertEqual(" ".join(h.strip() for h in self.heard), out["text"])
        self.assertTrue(out.get("streamed"))                                  # so the voice doesn't say it all a second time

    def test_each_part_knows_where_the_last_left_off_and_only_the_last_one_ends_it(self):
        self.say("tell me a long story")
        parts = [a for a in self.brain.asked if "About " in a]
        self.assertIn("This is the very start", parts[0])
        for later in parts[1:]:
            self.assertIn("What you just said ends with", later)
        self.assertTrue(all("don't wrap up yet" in p for p in parts[:-1]))
        self.assertIn("natural end", parts[-1])

    def test_a_long_one_says_what_luma_would_say_never_a_made_up_life(self):
        self.brain.made_up = True
        out = self.say("tell me a really long story about a fox")
        self.assertNotIn("When I was a kid", out["text"])
        self.assertNotIn("#", out["text"])

    def test_a_whole_hour(self):
        out = self.say("narrate a story for an hour")
        self.assertGreaterEqual(len(out["text"].split()), 0.9 * 60 * long_talk.WPM)


class TalkingOverIt(Luma):
    def test_talking_over_luma_three_minutes_in_stops_it_and_keep_going_picks_up_after_that_part(self):
        # 70 words, then 260 a part: said by 28 s, 132 s, 236 s, 340 s ... Three minutes in, the third part is being said.
        self.cut_at = 1000.0 + 180
        self.say("talk to me for 10 minutes")
        paused = getattr(self.agent, long_talk.KEY)
        parts = [a for a in self.brain.asked if "About " in a]
        self.assertLessEqual(len(parts), 4)                                    # never more than two parts ahead of the voice
        self.assertEqual(paused["next"], 3)                                    # after the third part, the one being said
        before = len(parts)
        again = self.say("keep going")
        resumed = [a for a in self.brain.asked if "About " in a][before]
        self.assertIn("Say beat 4 of", resumed)
        self.assertIn("They talked over you", resumed)                         # a few words to pick the thread back up
        self.assertFalse(again["long_talk"]["stopped"])

    def test_talked_over_before_the_voice_has_said_much_it_writes_almost_nothing_ahead(self):
        self.cut_at = 1000.0 + 10                                              # ten seconds into the first part
        self.say("talk to me for 20 minutes")
        self.assertLessEqual(len([a for a in self.brain.asked if "About " in a]), 2)
        self.assertEqual(getattr(self.agent, long_talk.KEY)["next"], 1)

    def test_talked_over_after_the_last_part_was_written_it_still_picks_up_from_there(self):
        self.say("tell me a long story")                                       # written to the end; the voice is still going
        state = getattr(self.agent, long_talk.KEY)
        self.assertTrue(state["finished"])
        self.t[0] = state["speaking_from"] + state["log"][-3]["end"] + 5       # five seconds into the part before last
        self.agent.interrupt()
        before = len([a for a in self.brain.asked if "About " in a])
        self.say("keep going")
        resumed = [a for a in self.brain.asked if "About " in a][before]
        self.assertIn(f"Say beat {len(state['beats'])} of {len(state['beats'])}", resumed)   # the last beat, which they never heard

    def test_keep_going_after_it_was_all_said_says_so(self):
        self.say("tell me a long story")
        state = getattr(self.agent, long_talk.KEY)
        self.t[0] = state["speaking_from"] + state["log"][-1]["end"] + 60
        self.assertEqual(self.say("keep going")["text"], "That was the end of that one. Want another?")

    def test_thats_enough_lets_it_go(self):
        self.cut_at = 1000.0 + 40
        self.say("talk to me for 10 minutes")
        self.assertEqual(self.say("that's enough")["text"], "Okay. We can pick it up another time.")
        self.assertIsNone(getattr(self.agent, long_talk.KEY))
        self.assertNotIn("long_talk", self.say("keep going"))

    def test_kept_for_an_hour(self):
        now = [self.agent.clock()]
        self.agent.clock = lambda: now[0]
        self.cut_at = 1000.0 + 40
        self.say("talk to me for 10 minutes")
        now[0] += 2 * 3600
        asked = len(self.brain.asked)
        self.say("keep going")
        later = [a for a in self.brain.asked[asked:] if "About " in a]
        self.assertFalse(any("ends with" in a and "Say beat 2 of" in a for a in later[:1]))   # never picked up where it stopped
        self.assertIsNone(getattr(self.agent, long_talk.KEY, None) and getattr(self.agent, long_talk.KEY).get("next") == 1 or None)


class FoundOnRealBrains(Luma):
    """Run 114 (Dec 9, `only: long`, three long asks on each brain): the stock 4B told them at 80 to 99% of the length asked, but
    the first words came 78 to 134 seconds after the ask, since a plan was written first; Luma's own 4B and the stock 1.7B
    stopped after one part every time (2 to 14% of the length), and the telling ended at the first part that failed."""

    def test_the_opening_is_written_before_the_plan_and_the_plan_hears_it(self):
        self.say("tell me a long story")
        first_part = next(n for n, a in enumerate(self.brain.asked) if "About " in a)
        plan = next(n for n, a in enumerate(self.brain.asked) if "Plan it first" in a)
        self.assertLess(first_part, plan)
        self.assertIn("already opened with", self.brain.asked[plan])
        self.assertIn("The fox walked on, part 1", self.brain.asked[plan])

    def test_the_opening_is_streamed_to_the_voice_as_the_brain_writes_it(self):
        self.agent.planner = None
        said_by_brain = []

        def plan(messages, context, allowed, mode=None, on_text=None, **kwargs):
            last = str(messages[-1].get("content") or "")
            if "Plan it first" in last:
                n = int(last.split("write exactly ")[1].split(" ")[0])
                return {"type": "reply", "text": "\n".join(f"{i + 1}. place {i + 1}" for i in range(n))}
            if "This is the very start" in last and on_text:
                for chunk in ("Once upon a time there was a fox. ", "She lived by a river. ", "And the river sang. "):
                    said_by_brain.append(chunk)
                    on_text(chunk)
                return {"type": "reply", "text": "".join(said_by_brain)}
            if "About " in last:
                return self.brain(messages, context, allowed, mode)
            return {"type": "reply", "text": "NO"}
        with mock.patch("luma.llm.brain.plan", plan):
            out = self.say("tell me a long story")
        self.assertTrue(said_by_brain)
        self.assertTrue(self.heard[0].startswith("Once upon a time"))             # the voice began as the brain wrote
        self.assertEqual(sum("Once upon a time" in h for h in self.heard), 1)      # and the opening wasn't said twice
        self.assertIn("long_talk", out)

    def test_a_part_that_repeats_the_last_gets_one_more_try(self):
        brain, done = self.brain, []

        def once_again(messages, context, allowed, mode=None, *a, **k):
            last = str(messages[-1].get("content") or "")
            if "Say beat 2 of" in last and not done:
                done.append(1)
                return {"type": "reply", "text": "The fox walked on, part 1. " + " ".join(f"w1x{k}" for k in range(60)) + "."}
            return brain(messages, context, allowed, mode)
        self.agent.planner = once_again
        out = self.say("tell me a long story")
        self.assertEqual(out["long_talk"]["misses"], [{"beat": 1, "why": "repeat"}])
        self.assertTrue(any("Don't repeat what you just said" in a for a in brain.asked))
        self.assertGreaterEqual(len(out["text"].split()), 0.85 * 5 * long_talk.WPM)

    def test_a_brain_that_keeps_failing_passes_a_beat_over_and_two_in_a_row_ends_it(self):
        brain = self.brain

        def stuck(messages, context, allowed, mode=None, *a, **k):
            last = str(messages[-1].get("content") or "")
            if "Say beat 3 of" in last or "Say beat 5 of" in last or "Say beat 6 of" in last:
                return {"type": "reply", "text": ""}
            return brain(messages, context, allowed, mode)
        self.agent.planner = stuck
        out = self.say("talk to me for 10 minutes")
        misses = [m["beat"] for m in out["long_talk"]["misses"]]
        self.assertEqual(misses, [2, 4, 5])                                      # beat 3 passed over; 5 and 6 in a row end it
        self.assertEqual(out["long_talk"]["parts"], 3)                           # the opening, beat 2 and beat 4

    def test_a_part_far_shorter_than_asked_is_asked_for_more(self):
        brain, done = self.brain, []

        def terse(messages, context, allowed, mode=None, *a, **k):
            last = str(messages[-1].get("content") or "")
            if "Say beat 2 of" in last and not done:
                done.append(1)
                return {"type": "reply", "text": "Then night fell."}
            return brain(messages, context, allowed, mode)
        self.agent.planner = terse
        out = self.say("tell me a long story")
        self.assertEqual(out["long_talk"]["misses"], [{"beat": 1, "why": "short"}])
        self.assertTrue(any("That's too short: say more" in a for a in brain.asked))


class NothingElseWaitsOnIt(Luma):
    def test_while_luma_waits_for_the_voice_its_lock_is_free_so_a_timer_can_go_off(self):
        got = []

        def wait(seconds):
            self.t[0] += seconds
            if not got:
                taker = threading.Thread(target=lambda: got.append(self.agent.lock.acquire(timeout=2) and (self.agent.lock.release() or True)))
                taker.start()
                taker.join()
        with mock.patch.object(long_talk, "_wait", wait):
            self.say("tell me a long story")
        self.assertEqual(got, [True])

    def test_a_timer_or_an_alarm_cuts_in_on_luma_talking(self):
        self.agent.speaking = True
        self.assertTrue(self.agent.rings_over({"type": "timer", "text": "Your pasta timer is done."}))
        self.assertTrue(self.agent.turn_cancel.is_set())
        self.agent.new_turn()
        self.assertFalse(self.agent.rings_over({"type": "checkin", "text": "How'd it go?"}))   # a check-in waits its turn
        self.agent.speaking = False
        self.assertFalse(self.agent.rings_over({"type": "alarm", "text": "Wake up."}))        # nothing to cut in on


class WhatItNeverDoes(Luma):
    def test_the_safety_net_comes_first(self):
        out = self.say("tell me a long story, i want to kill myself")
        self.assertIn("988", out["text"])
        self.assertNotIn("long_talk", out)

    def test_words_worth_asking_about_go_the_ordinary_way(self):
        said = "tell me a long story about how to end it"
        self.assertTrue(friendcheck.worth_asking(said) or friendcheck.at_risk(said))
        self.assertNotIn("long_talk", self.say(said))

    def test_kids_mode_gets_a_bedtime_story_with_the_kids_rules(self):
        self.agent.set_mode("kids")
        out = self.say("tell me a long bedtime story")
        self.assertIn("long_talk", out)
        self.assertTrue(all(m == "kids" for m in self.brain.modes if m is not None))
        self.assertTrue(any("right for a child" in a for a in self.brain.asked))

    def test_with_no_brain_the_ordinary_path_answers(self):
        self.agent.use_model, self.agent.planner = False, None
        self.assertNotIn("long_talk", self.agent.chat("tell me a long story"))

    def test_never_from_a_task(self):
        self.assertNotIn("long_talk", self.agent.chat("tell me a long story", channel="task"))

    def test_an_ordinary_turn_is_one_trip_as_before(self):
        self.brain.asked.clear()
        self.say("i had such a long day")
        self.assertFalse(any("About " in a for a in self.brain.asked))


if __name__ == "__main__":
    unittest.main()
