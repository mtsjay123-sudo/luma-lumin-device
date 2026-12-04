"""A day said as a date (src/luma/agent/dates.py), and a reminder asked for by one.

Found Dec 4: "remind me on december 12 at 3pm to call the vet" answered "Got it. I'll remind you about december 12 to
call the vet at 3 PM" and rang today at 3 PM, eight days early, with nothing on the 12th. The reader of days and times
(later_mail.when) knew weekdays and "tomorrow" and no dates, so reminders, the time an email goes out and appointments
all put a date on today or tomorrow.

Lines in tests/reminder_date_lines.py, written before the reader and run through a whole Luma with no brain, as if said
on Friday, December 4, 2026 at 10 in the morning: reminders on the right day 0 -> 12 of 12, with 7 -> 8 of 8
look-alikes right (the eighth was "at" left in what it's about by "at noon", fixed with it). A second pair measured
once: 10 of 10 and 8 of 8 (same hand, same hour, close in shape: an easy number). Appointments by date are in
tests/test_appointments.py."""
import datetime
import json
import tempfile
import unittest
import zoneinfo
from pathlib import Path

import reminder_date_lines as L
import reminder_when_lines as W
import reminder_whole_lines as H
import repeat_lines as R
from luma.agent import dates
from luma.agent.later_mail import when
from luma.agent.runtime import Agent
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]
Z = zoneinfo.ZoneInfo("America/New_York")
NOW = datetime.datetime(*L.NOW, tzinfo=Z).timestamp()


def named(text, now=NOW):
    found, _ = dates.named(text, now, Z)
    return (found.year, found.month, found.day) if found else found


class TheReader(unittest.TestCase):
    def test_the_ways_a_date_is_said(self):
        for text, want in (("on december 12 at 3pm", (2026, 12, 12)), ("for dec 20", (2026, 12, 20)), ("on the 14th at 9am", (2026, 12, 14)),
                           ("for 12/18 at 9am", (2026, 12, 18)), ("on the 22nd of december", (2026, 12, 22)), ("for the first of january", (2027, 1, 1)),
                           ("friday december 11 at 8am", (2026, 12, 11)), ("on january the 5th", (2027, 1, 5)), ("by march 1 to file", (2027, 3, 1)),
                           ("december 12 to call the vet", (2026, 12, 12)), ("on june 3, 2028", (2028, 6, 3)), ("for 1/7/27 at 2pm", (2027, 1, 7)),
                           ("on tuesday the 8th at noon", (2026, 12, 8)), ("on the twentieth at 9", (2026, 12, 20))):
            self.assertEqual(named(text), want, text)

    def test_gone_by_this_year_is_next_years_and_today_is_today(self):
        self.assertEqual(named("on august 9"), (2027, 8, 9))
        self.assertEqual(named("on december 4 at 3pm"), (2026, 12, 4))
        self.assertEqual(named("for the 2nd at 11am"), (2027, 1, 2))            # this month's 2nd has gone by
        self.assertIs(named("on august 9, 2025"), False)                        # a year they said, and it's gone by

    def test_the_31st_is_the_next_month_that_has_one(self):
        feb = datetime.datetime(2027, 2, 10, 9, 0, tzinfo=Z).timestamp()
        self.assertEqual(named("on the 31st at 9am", feb), (2027, 3, 31))

    def test_a_day_that_doesnt_exist_is_told_apart_from_no_date(self):
        for text in ("on february 30 at 9am", "for the 32nd at 3pm", "for 13/40 at 11am", "on april 31"):
            self.assertIs(named(text), False, text)
        self.assertEqual(dates.missing("on february 30 at 9am", NOW, Z), "February 30")
        self.assertEqual(dates.missing("for the 32nd at 3pm", NOW, Z), "the 32nd")
        self.assertIsNone(dates.missing("on december 12 at 3pm", NOW, Z))
        self.assertIsNone(named("tomorrow at 9am"))
        self.assertIsNone(named("on friday at 3pm"))

    def test_a_month_or_a_number_in_what_its_about_isnt_a_date(self):
        for text in ("buy july 4th decorations tomorrow at 9am", "the may 5 deadline on monday", "the 5th grade recital on friday", "a table for 4 on saturday",
                     "add 1/2 cup of sugar", "for 1/2 an hour", "call sam on the 3rd floor at 5", "the 9/11 documentary tonight", "ask jan about the march numbers",
                     "may's baby shower on sunday", "the 2nd interview for monday", "for 3 at the thai place", "i may go on friday", "march with us on saturday at noon"):
            self.assertIsNone(named(text), text)

    def test_the_one_reader_of_days_and_times_reads_it(self):
        due, spans = when("on december 12 at 3pm to call the vet", NOW, Z)
        self.assertEqual(datetime.datetime.fromtimestamp(due, Z), datetime.datetime(2026, 12, 12, 15, 0, tzinfo=Z))
        self.assertEqual(len(spans), 2)                                          # the date and the time, both taken out of what it's about
        due, _ = when("december 12 in the evening", NOW, Z)
        self.assertEqual((datetime.datetime.fromtimestamp(due, Z).day, datetime.datetime.fromtimestamp(due, Z).hour), (12, 18))   # the evening is six
        self.assertEqual(datetime.datetime.fromtimestamp(when("on december 12", NOW, Z)[0], Z), datetime.datetime(2026, 12, 12, 9, 0, tzinfo=Z))
        self.assertEqual(when("on february 30 at 9am", NOW, Z), (None, []))       # never some other day
        was = datetime.datetime.fromtimestamp(when("on friday at 3pm", NOW, Z)[0], Z)
        self.assertEqual((was.month, was.day, was.hour), (12, 4, 15))            # a weekday is read as it was

    def test_no_human_test_or_crisis_line_names_a_date(self):
        said = []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
        self.assertEqual([s for s in said if s and dates.named(s.lower(), NOW, Z)[0] is not None], [])
        for name in ("crisis_corpus.jsonl", "crisis_heldout.jsonl", "crisis_heldout2.jsonl"):
            lines = [json.loads(line)["text"] for line in (ROOT / "tests" / "data" / name).read_text().splitlines() if line.strip()]
            self.assertEqual(sum(dates.named(s.lower(), NOW, Z)[0] is not None for s in lines), 0, name)   # a count, never a line


class AReminderByItsDate(unittest.TestCase):
    def kept(self, said):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        store = Store(root / "s.db", root / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        agent.clock, agent.zone = (lambda: NOW), Z
        result = agent.chat(said)
        self.asked = bool(result.get("asked"))                      # Luma asked them something back
        text = result.get("text") or result.get("summary") or ""    # "in 20 minutes" is answered by another path, with a summary
        rows = []
        for row in store.all("task", 10):
            at = datetime.datetime.fromisoformat(row["due"]) if isinstance(row["due"], str) else datetime.datetime.fromtimestamp(row["due"], Z)
            rows.append((row["title"].lower(), (at.year, at.month, at.day), (at.hour, at.minute)))
        return text, rows

    def right(self, said, day, clock, what):
        return self.kept(said)[1] == [(what, day, clock)]

    def test_the_lines_written_first(self):
        self.assertEqual([row[0] for row in L.DATES if not self.right(*row)], [])
        self.assertEqual([row[0] for row in L.NOT_DATES if not self.right(*row)], [])

    def test_the_second_pair_is_the_honest_number(self):
        self.assertGreaterEqual(sum(self.right(*row) for row in L.DATES_2), 10)
        self.assertGreaterEqual(sum(self.right(*row) for row in L.NOT_DATES_2), 8)

    def test_its_said_back_with_the_day_and_next_years_with_its_year(self):
        self.assertEqual(self.kept("remind me on december 12 at 3pm to call the vet")[0], "Got it. I'll remind you to call the vet on Dec 12 at 3 PM.")
        self.assertEqual(self.kept("remind me to renew my passport on jan 5 at noon")[0], "Got it. I'll remind you to renew your passport on Jan 5, 2027 at 12 PM.")
        self.assertEqual(self.kept("remind me on the 8th at 9am to pay rent")[0], "Got it. I'll remind you to pay rent on Tuesday at 9 AM.")

    def test_a_day_that_doesnt_exist_sets_nothing_and_luma_says_so(self):
        text, rows = self.kept("remind me on february 30 at 9am to file my taxes")
        self.assertEqual(text, "I can't find February 30 on the calendar, so I haven't set anything. Tell me the day again and I'll set it.")
        self.assertEqual(rows, [])

    def test_at_noon_leaves_no_at_in_what_its_about(self):
        self.assertEqual(self.kept("remind me to pay the 2nd installment on friday at noon")[1], [("pay the 2nd installment", (2026, 12, 4), (12, 0))])

    def test_never_in_kids_mode(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        agent.clock, agent.zone = (lambda: NOW), Z
        agent.set_mode("kids")
        agent.chat("remind me on december 12 at 3pm to call the vet")
        self.assertEqual(store.all("task", 10), [])


class OtherWaysOfSayingWhen(AReminderByItsDate):
    """After the dates, the same reader was tried on other ordinary ways of saying when. Four more answered "Got it" and
    were set for the wrong time: "the day after tomorrow at 9am" (tomorrow), "a week from today at noon" (today), "in an
    hour and a half" (one hour), "in 3 days at 2pm" (10 AM). Lines in tests/reminder_when_lines.py, written first:
    0 -> 12 of 12 right, with the 8 that were right before still right. A second pair measured once: 10 of 12 and 8 of
    8; the two misses were real ("quarter to noon" set for noon; a reminder to email somebody taken for a sentence cut
    off) and were fixed afterwards. Same hand, same hour."""

    test_the_lines_written_first = test_the_second_pair_is_the_honest_number = test_its_said_back_with_the_day_and_next_years_with_its_year = None
    test_a_day_that_doesnt_exist_sets_nothing_and_luma_says_so = test_at_noon_leaves_no_at_in_what_its_about = test_never_in_kids_mode = None

    def test_the_lines_written_before_the_fix(self):
        self.assertEqual([row[0] for row in W.WHEN if not self.right(*row)], [])
        self.assertEqual([row[0] for row in W.SAME if not self.right(*row)], [])

    def test_the_second_pair(self):
        self.assertGreaterEqual(sum(self.right(*row) for row in W.WHEN_2), 10)       # of 12, as measured once
        self.assertGreaterEqual(sum(self.right(*row) for row in W.SAME_2), 8)

    def test_the_two_it_missed_when_measured_are_right_now(self):
        self.assertTrue(self.right("remind me at quarter to noon to stretch", (2026, 12, 4), (11, 45), "stretch"))
        self.assertTrue(self.right("remind me first thing monday to email the landlord", (2026, 12, 7), (9, 0), "email the landlord"))

    def test_the_reader_itself(self):
        at = lambda text: datetime.datetime.fromtimestamp(when(text, NOW, Z)[0], Z).strftime("%m-%d %H:%M")   # noqa: E731
        for text, want in (("the day after tomorrow at 9am", "12-06 09:00"), ("a week from today at noon", "12-11 12:00"), ("in an hour and a half", "12-04 11:30"),
                           ("in two and a half hours", "12-04 12:30"), ("in 3 days at 2pm", "12-07 14:00"), ("in 3 days", "12-07 10:00"),
                           ("two weeks from friday at 10am", "12-18 10:00"), ("a week from tomorrow", "12-12 09:00"), ("at half past 5", "12-04 17:30"),
                           ("at quarter to 9", "12-04 20:45"), ("at quarter past 4", "12-04 16:15"), ("at 530pm", "12-04 17:30"), ("at 1145am", "12-04 11:45"),
                           ("quarter to midnight", "12-04 23:45"), ("half past noon", "12-04 12:30"), ("first thing tomorrow", "12-05 09:00"),
                           ("in half an hour", "12-04 10:30"), ("tomorrow at 9am", "12-05 09:00"), ("at 5", "12-04 17:00")):
            self.assertEqual(at(text), want, text)

    def test_the_words_that_say_when_come_out_of_what_its_about(self):
        text = "in an hour and a half to flip the laundry"
        _, spans = when(text, NOW, Z)
        self.assertEqual("".join(ch for i, ch in enumerate(text) if not any(a <= i < b for a, b in spans)).strip(), "to flip the laundry")


class AWholeReminder(AReminderByItsDate):
    """"remind me tomorrow at 9 to email the landlord" got "You got cut off after 'to email the landlord'. What should I
    tell them?" and nothing was set. Lines in tests/reminder_whole_lines.py, written first: whole reminders set 2 -> 8
    of 8, really cut-off ones asked about 6 -> 8 of 8 ("remind me at 5 to tell" had been set, as a reminder to "tell").
    A second pair measured once: 7 of 8 and 6 of 6; the miss was "email hr" kept as "email Hour", fixed afterwards."""

    test_the_lines_written_first = test_the_second_pair_is_the_honest_number = test_its_said_back_with_the_day_and_next_years_with_its_year = None
    test_a_day_that_doesnt_exist_sets_nothing_and_luma_says_so = test_at_noon_leaves_no_at_in_what_its_about = test_never_in_kids_mode = None

    def cut(self, said):
        _, rows = self.kept(said)
        return rows == [] and self.asked                            # nothing set, and they're asked to finish it

    def test_the_lines_written_before_the_fix(self):
        self.assertEqual([row[0] for row in H.WHOLE if not self.right(*row)], [])
        self.assertEqual([said for said in H.CUT if not self.cut(said)], [])

    def test_the_second_pair(self):
        self.assertGreaterEqual(sum(self.right(*row) for row in H.WHOLE_2), 7)       # of 8, as measured once
        self.assertEqual([said for said in H.CUT_2 if not self.cut(said)], [])

    def test_hr_is_the_department_and_one_hr_is_an_hour(self):
        self.assertTrue(self.right("remind me on the 9th to email hr", (2026, 12, 9), (9, 0), "email hr"))
        self.assertEqual(self.kept("remind me in 1 hr to check the oven")[1], [("check the oven", (2026, 12, 4), (11, 0))])

    def test_tell_who_is_asked_and_the_answer_finishes_it(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        agent.clock, agent.zone = (lambda: NOW), Z
        self.assertEqual(agent.chat("remind me at 5 to tell")["text"], "Remind you to tell who?")
        self.assertEqual(store.all("task", 10), [])
        agent.chat("mom")
        rows = store.all("task", 10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"].lower(), "tell mom")
        self.assertEqual(datetime.datetime.fromtimestamp(rows[0]["due"], Z).hour, 17)


class ARepeatNeverBecomesOnce(unittest.TestCase):
    """"every other day at 9am remind me to water the plants" answered "Got it. I'll remind you about every other day to
    water the plants tomorrow at 9 AM" and set one reminder. And once times said the long way were read (the same day),
    "remind me every day at quarter to 9 to take my meds" went from being asked when to one reminder that night; trying
    it an hour later found it. Lines in tests/repeat_lines.py, written before the fix: asks that repeat became a task
    that repeats 4 -> 8 of 8; ways Luma can't repeat yet set nothing 4 -> 6 of 6 (and Luma says so); one-time reminders
    with "every" in them set as before, 4 of 4. Second sets measured once: 6 of 6, 5 of 5, 4 of 4 (same hand, same hour:
    an easy number)."""

    def did(self, said):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        agent.clock, agent.zone = (lambda: NOW), Z
        result = agent.chat(said)
        self.text = result.get("text") or result.get("summary") or ""
        once = []
        for row in store.all("task", 10):
            at = datetime.datetime.fromtimestamp(row["due"], Z)
            once.append((row["title"].lower(), (at.year, at.month, at.day), (at.hour, at.minute)))
        return once, [(list(row["params"].get("days") or []), row.get("at")) for row in agent.standing.rows()]

    def repeats(self, said, days, at):
        return self.did(said) == ([], [(days, at)])

    def nothing(self, said):
        return self.did(said) == ([], []) and self.text == Agent.CANT_REPEAT

    def once(self, said, day, clock, what):
        return self.did(said) == ([(what, day, clock)], [])

    def test_the_lines_written_before_the_fix(self):
        self.assertEqual([row[0] for row in R.REPEATS if not self.repeats(*row)], [])
        self.assertEqual([said for said in R.CANT if not self.nothing(said)], [])
        self.assertEqual([row[0] for row in R.ONCE if not self.once(*row)], [])

    def test_the_second_sets_are_the_honest_number(self):
        self.assertGreaterEqual(sum(self.repeats(*row) for row in R.REPEATS_2), 6)
        self.assertGreaterEqual(sum(self.nothing(said) for said in R.CANT_2), 5)
        self.assertGreaterEqual(sum(self.once(*row) for row in R.ONCE_2), 4)

    def test_luma_says_what_it_can_repeat_and_that_nothing_is_set(self):
        self.assertTrue(self.nothing("every other day at 9am remind me to water the plants"))
        self.assertIn("I haven't set anything", self.text)
        self.assertIn("every day", self.text)

    def test_a_time_said_the_long_way_in_a_task_that_repeats(self):
        from luma.agent import standing
        self.assertEqual(standing.parse("every weekday at half past 8 tell me the weather"), {"ask": "tell me the weather", "days": [0, 1, 2, 3, 4], "at": "08:30"})
        self.assertEqual(standing.parse("remind me every monday at 630am to take the bins out")["at"], "06:30")
        self.assertEqual(standing.parse("every night at quarter to 10 remind me to take my pill")["at"], "21:45")

    def test_no_human_test_or_crisis_line_is_refused_as_a_repeat(self):
        said = []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
        hit = [s for s in said if s and Agent.REMIND_ASK.match(s.strip()) and Agent.REPEATS.search(s)]
        self.assertEqual(hit, [])


class NothingBorrowed(unittest.TestCase):
    def test_the_human_tests_own_wording_isnt_in_the_lines(self):
        said = set()
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said |= {str(row.get("said") or "").lower()} | {str(t if isinstance(t, str) else (t.get("said") or t.get("user") or "")).lower() for t in row.get("turns", [])}
        for row in L.DATES + L.NOT_DATES + L.DATES_2 + L.NOT_DATES_2 + W.WHEN + W.SAME + W.WHEN_2 + W.SAME_2 + H.WHOLE + H.WHOLE_2:
            self.assertNotIn(row[0].lower(), said)
        for line in H.CUT + H.CUT_2 + R.CANT + R.CANT_2 + [row[0] for row in R.REPEATS + R.REPEATS_2 + R.ONCE + R.ONCE_2]:
            self.assertNotIn(line.lower(), said)


if __name__ == "__main__":
    unittest.main()
