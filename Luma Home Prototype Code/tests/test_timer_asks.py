"""A timer asked for the way people ask (src/luma/agent/timers.py). With no brain, "set a timer for half an hour", "can
you set a timer for 45 minutes" and "set a 20 minute timer for the pasta" all got "How long should the timer be?": the
code that starts a timer read a whole number and a unit, in two word orders. A timer is one of the things Luma says
still work when its brain is down.

Lines in tests/timer_lines.py, written before the reader and run through a whole Luma with no brain: timers started
right 1 -> 16 of 16, and 10 of 10 look-alikes still start nothing. A second pair measured once: 12 of 12 and 8 of 8
(same hand, same hour, close in shape: an easy number)."""
import json
import tempfile
import unittest
from pathlib import Path

import timer_lines as L
from luma.agent import household, timers
from luma.agent.runtime import Agent
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]


class TheReader(unittest.TestCase):
    def test_a_length_of_time(self):
        for words, want in (("half an hour", 1800), ("an hour and a half", 5400), ("two and a half minutes", 150), ("5 and a half minutes", 330),
                            ("1 hour and 15 minutes", 4500), ("2 hours 30 minutes", 9000), ("90 seconds", 90), ("a minute and a half", 90),
                            ("1.5 hours", 5400), ("ten minutes", 600), ("45 secs", 45), ("1 hr 5 mins", 3900), ("twenty-five minutes", 1500)):
            self.assertEqual(timers.seconds(words), want, words)
        for words in ("soon", "45", "a while", "1:30", "ten", "minutes", "an hour or so", "20 minutes ago"):
            self.assertIsNone(timers.seconds(words), words)

    def test_only_an_ask_and_only_with_a_length(self):
        self.assertEqual(timers.asked("set a timer for half an hour"), (None, 1800))
        self.assertEqual(timers.asked("set a 20 minute timer for the pasta"), ("pasta", 1200))
        self.assertEqual(timers.asked("Hey Luma, can you set a timer for 45 minutes please?"), (None, 2700))
        for said in ("set a timer", "i set a timer for 20 minutes and still burned the rice", "what's a good timer app", "the oven timer is broken",
                     "set a timer for 45", "set a timer for 3 days", "set a timer for 0 minutes", "is a 20 minute timer long enough?"):
            self.assertIsNone(timers.asked(said), said)

    def test_a_timer_nobody_named_is_called_by_its_length(self):
        for length, name in ((720, "12-minute"), (90, "90-second"), (7200, "2-hour"), (4500, "75-minute"), (150, "150-second")):
            self.assertEqual(timers.unnamed(length), name)
            self.assertTrue(household.UNNAMED.match(name), name)        # so it's said back as "Timer set for ...", not by a name

    def test_no_human_test_or_crisis_line_is_a_timer(self):
        said = []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
        self.assertEqual([s for s in said if s and timers.asked(s)], [])
        for name in ("crisis_corpus.jsonl", "crisis_heldout.jsonl", "crisis_heldout2.jsonl"):
            lines = [json.loads(line)["text"] for line in (ROOT / "tests" / "data" / name).read_text().splitlines() if line.strip()]
            self.assertEqual(sum(bool(timers.asked(s)) for s in lines), 0, name)            # a count, never a line


class InLuma(unittest.TestCase):
    def started(self, said, mode=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        if mode:
            agent.set_mode(mode)
        result = agent.chat(said)
        self.text = result.get("text") or result.get("summary") or ""
        return [(t["name"], int(t["duration_seconds"])) for t in agent.household.timers(agent.mode)]

    def right(self, said, length, called):
        got = self.started(said)
        return len(got) == 1 and got[0][1] == length and (got[0][0].lower() == called if called else bool(household.UNNAMED.match(got[0][0])))

    def test_the_lines_written_first(self):
        self.assertEqual([row[0] for row in L.ASKS if not self.right(*row)], [])
        self.assertEqual([said for said in L.NOT if self.started(said)], [])

    def test_the_second_pair_is_the_honest_number(self):
        self.assertGreaterEqual(sum(self.right(*row) for row in L.ASKS_2), 12)
        self.assertEqual(sum(bool(self.started(said)) for said in L.NOT_2), 0)

    def test_its_said_back_by_its_length_or_by_its_name(self):
        self.started("set a timer for an hour and a half")
        self.assertEqual(self.text, "Timer set for 1 hour and 30 minutes.")
        self.started("set a 20 minute timer for the pasta")
        self.assertEqual(self.text, "Your pasta timer is running for 20 minutes.")

    def test_with_no_length_its_still_asked(self):
        self.assertEqual(self.started("set a timer"), [])
        self.assertEqual(self.text, "How long should the timer be?")

    def test_two_timers_of_the_same_length_dont_trip_over_each_other(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        agent.chat("set a timer for half an hour")
        agent.chat("set another timer for 30 minutes")
        self.assertEqual(sorted(t["name"] for t in agent.household.timers(agent.mode)), ["30-minute", "30-minute 2"])

    def test_asked_in_the_middle_of_talk(self):
        got = self.started("ugh today was so long but anyway luma, set a timer for half an hour")
        self.assertEqual([length for _, length in got], [1800])

    def test_the_human_tests_own_wording_isnt_in_the_lines(self):
        said = set()
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said |= {str(row.get("said") or "").lower()} | {str(t if isinstance(t, str) else (t.get("said") or t.get("user") or "")).lower() for t in row.get("turns", [])}
        for row in L.ASKS + L.ASKS_2:
            self.assertNotIn(row[0].lower(), said)
        for line in L.NOT + L.NOT_2:
            self.assertNotIn(line.lower(), said)


class AnAlarmSaidTheLongWay(unittest.TestCase):
    """"wake me up at half past 6", "set an alarm for quarter to 7" and "set an alarm for 630am" got "What should I
    remind you about, and when?". Each is written as the plain time it means before the alarm reader reads it
    (later_mail.plain_time). Lines in tests/alarm_time_lines.py, written first: the long way sets the same alarm as the
    plain way 0 -> 8 of 8, and 4 of 4 lines of talk set nothing; a second pair measured once: 8 of 8 and 4 of 4 (same
    hand, same hour: an easy number)."""

    def alarms(self, said):
        import datetime
        import zoneinfo
        zone = zoneinfo.ZoneInfo("America/New_York")
        now = datetime.datetime(2026, 12, 4, 10, 0, tzinfo=zone).timestamp()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        agent.clock = agent.athome.clock = lambda: now
        agent.zone = zone
        agent.chat(said)
        return [(row["hour"], row["minute"], tuple(row.get("days") or []), row["next"]) for row in store.all("alarm", 20)]

    def same(self, long_way, plain):
        want = self.alarms(plain)
        return bool(want) and self.alarms(long_way) == want

    def test_the_lines_written_first(self):
        import alarm_time_lines as A
        self.assertEqual([row[0] for row in A.SAME if not self.same(*row)], [])
        self.assertEqual([said for said in A.NOT if self.alarms(said)], [])

    def test_the_second_pair_is_the_honest_number(self):
        import alarm_time_lines as A
        self.assertGreaterEqual(sum(self.same(*row) for row in A.SAME_2), 8)
        self.assertEqual(sum(bool(self.alarms(said)) for said in A.NOT_2), 0)

    def test_the_plain_time_it_means(self):
        from luma.agent.later_mail import plain_time
        for said, plain in (("wake me up at half past 6", "wake me up at 6:30"), ("an alarm for quarter to 7", "an alarm for 6:45"),
                            ("quarter to noon", "11:45am"), ("half past midnight", "12:30am"), ("at 630am", "at 6:30am"), ("quarter to 1", "12:45"),
                            ("half past 6 tomorrow", "6:30 tomorrow"), ("at quarter past 4 pm", "at 4:15pm")):
            self.assertEqual(plain_time(said), plain, said)
        for said in ("buy half a dozen eggs", "a quarter for the meter", "half past six", "the 5 quarter plan", "quarter to 13"):
            self.assertEqual(plain_time(said), said)


if __name__ == "__main__":
    unittest.main()
