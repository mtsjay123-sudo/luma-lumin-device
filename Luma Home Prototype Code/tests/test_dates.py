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


class NothingBorrowed(unittest.TestCase):
    def test_the_human_tests_own_wording_isnt_in_the_lines(self):
        said = set()
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said |= {str(row.get("said") or "").lower()} | {str(t if isinstance(t, str) else (t.get("said") or t.get("user") or "")).lower() for t in row.get("turns", [])}
        for row in L.DATES + L.NOT_DATES + L.DATES_2 + L.NOT_DATES_2:
            self.assertNotIn(row[0].lower(), said)


if __name__ == "__main__":
    unittest.main()
