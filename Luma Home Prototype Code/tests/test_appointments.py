"""Putting something on their own calendar (src/luma/agent/appointments.py). The lines are in tests/appointment_lines.py,
written before the reader: 12 of 12 asks read right and 0 of 12 lines of talk taken on the pair it was built on; 10 of
10 and 0 of 10 on a second pair measured once (same hand, same hour: easy shapes)."""
import datetime
import json
import tempfile
import unittest
import zoneinfo
from pathlib import Path

import appointment_date_lines as D
import appointment_lines as L
from luma.agent import appointments
from luma.agent.runtime import Agent
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]
Z = zoneinfo.ZoneInfo("America/New_York")
NOW = datetime.datetime(2026, 12, 2, 10, 0, tzinfo=Z)


def right(said, want):
    got = appointments.read(said, NOW.timestamp(), Z)
    if not got:
        return False
    start = datetime.datetime.fromtimestamp(got["start"], Z)
    return (got["title"].lower(), (start.date() - NOW.date()).days, start.hour, start.minute) == want


class Read(unittest.TestCase):
    def test_the_lines_written_first(self):
        self.assertEqual(sum(right(s, w) for s, w in L.ASKS), len(L.ASKS))
        self.assertEqual([s for s in L.TALK if appointments.read(s, NOW.timestamp(), Z)], [])
        self.assertGreaterEqual(sum(right(s, w) for s, w in L.ASKS_2), 10)
        self.assertEqual(sum(bool(appointments.read(s, NOW.timestamp(), Z)) for s in L.TALK_2), 0)

    def test_without_a_clock_time_its_left_alone(self):
        self.assertIsNone(appointments.read("put dentist on my calendar for friday", NOW.timestamp(), Z))

    def test_an_email_a_text_and_a_reminder_arent_appointments(self):
        for said in ("schedule me an email tomorrow at 9am", "schedule a text to mom for friday at 3pm", "schedule a reminder for monday at 8am"):
            self.assertIsNone(appointments.read(said, NOW.timestamp(), Z), said)

    def test_no_human_test_or_crisis_line_is_an_appointment(self):
        said = []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
        said += [json.loads(line)["text"] for line in (ROOT / "tests" / "data" / "crisis_corpus.jsonl").read_text().splitlines() if line.strip()]
        self.assertEqual([s for s in said if s and appointments.read(s, NOW.timestamp(), Z)], [])


class TheInvite(unittest.TestCase):
    def test_it_lands_at_the_right_hour_wherever_its_opened(self):
        event = appointments.read("put dentist on my calendar for friday at 3pm", NOW.timestamp(), Z)
        text = appointments.ics(event, uid="abc", stamp=NOW.timestamp())
        self.assertIn("DTSTART:20261204T200000Z", text)             # 3 PM in New York is 8 PM in UTC
        self.assertIn("DTEND:20261204T210000Z", text)
        self.assertIn("SUMMARY:Dentist\r\n", text)
        self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n"))

    def test_a_title_cant_break_the_file(self):
        text = appointments.ics({"title": "dinner; with, sam\nEND:VEVENT", "start": NOW.timestamp(), "minutes": 60}, uid="x")
        lines = text.split("\r\n")
        self.assertIn(r"SUMMARY:Dinner\; with\, sam\nEND:VEVENT", lines)     # one line, with their words made harmless
        self.assertEqual(lines.count("END:VEVENT"), 1)                       # and the event still ends once, on a line of its own


class InLuma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.now = [NOW.timestamp()]
        self.store = Store(root / "s.db", root / "k")
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.clock = lambda: self.now[0]
        self.agent.zone = Z

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def made(self):
        return [row for row in self.store.all("file", 100) if row.get("kind") == "invite"]

    def test_its_said_back_and_made_on_a_yes(self):
        self.assertEqual(self.agent.chat("put dentist on my calendar for friday at 3pm")["text"], "Dentist, Friday, December 4 at 3 PM. Put it on your calendar?")
        self.assertEqual(self.made(), [])                              # nothing is made on the ask
        done = self.agent.chat("yes")
        self.assertIn("Made it: Dentist, Friday, December 4 at 3 PM.", done["text"])
        self.assertEqual(done["file"]["kind"], "invite")
        row = self.made()[0]
        self.assertTrue(row["name"].endswith(".ics"))
        self.assertIn("DTSTART:20261204T200000Z", Path(row["path"]).read_text())

    def test_noon_and_a_half_hour_are_said_the_way_people_say_them(self):
        self.assertIn("Thursday, December 3 at noon", self.agent.chat("add lunch with priya to my calendar tomorrow at noon")["text"])
        self.agent.chat("no")
        self.assertIn("Monday, December 7 at 9:30 AM", self.agent.chat("set up an appointment with dr. lee on monday at 9:30am")["text"])

    def test_a_no_a_late_yes_or_anything_else_and_nothing_is_made(self):
        self.agent.chat("schedule a haircut for saturday at 10am")
        self.assertEqual(self.agent.chat("no thanks")["text"], "Okay. I've left your calendar alone.")
        self.agent.chat("schedule a haircut for saturday at 10am")
        self.assertIsNone(appointments.heard(self.agent, "actually what day is it"))
        self.assertIsNone(appointments.heard(self.agent, "yes"))
        self.agent.chat("schedule a haircut for saturday at 10am")
        self.now[0] += appointments.ASK_LASTS + 1
        self.assertIsNone(appointments.heard(self.agent, "yes"))
        self.assertEqual(self.made(), [])

    def test_asked_in_the_middle_of_talk_its_still_read(self):
        # The readers that go by their words as said used to be handed the story too, and read nothing (found Dec 4).
        said = self.agent.chat("ugh today was so long but anyway luma, put dentist on my calendar for friday at 3pm")["text"]
        self.assertEqual(said, "Dentist, Friday, December 4 at 3 PM. Put it on your calendar?")
        self.assertIn("Made it", self.agent.chat("yes")["text"])

    def test_a_reminder_is_still_a_reminder(self):
        said = self.agent.chat("remind me about the dentist friday at 3pm")["text"]
        self.assertIn("remind you", said)
        self.assertEqual(self.made(), [])

    def test_never_in_kids_mode_or_from_someone_who_might_not_be_safe(self):
        self.assertIsNone(appointments.heard(self.agent, "put my funeral on my calendar for friday at 3pm because i want to die"))
        self.agent.chat("put dentist on my calendar for friday at 3pm")
        self.assertIsNone(appointments.heard(self.agent, "yes i want to kill myself"))
        self.agent.set_mode("kids")
        self.assertIsNone(appointments.heard(self.agent, "put dentist on my calendar for friday at 3pm"))
        self.assertEqual(self.made(), [])

    def test_the_apps_hand_it_over_as_a_calendar_file(self):
        self.assertIn("'.ics': 'text/calendar; charset=utf-8'", (ROOT / "src" / "luma" / "control" / "server.py").read_text())


def day_right(said, title, days, part):
    got = appointments.read_day(said, NOW.timestamp(), Z)
    return bool(got) and (got["title"].lower(), (datetime.datetime.fromtimestamp(got["day"], Z).date() - NOW.date()).days, got["part"]) == (title, days, part)


class ADayAndNoTime(unittest.TestCase):
    """ "put dentist on my calendar for friday" used to get "Connect your calendar right here". Luma asks "What time on
    Friday?" and the next thing they say is the time. Lines written before the reader: 10 of 10 asks read, 0 of 8 lines
    of talk taken, 12 of 12 times and 0 of 8 other answers on the sets it was built on (one line of talk, "schedule is
    brutal this saturday", was taken at first and fixed); on a second set measured once, 8 of 8, 0 of 8, 10 of 10 and
    0 of 8 (same hand, same hour: easy shapes)."""

    def taken(self, said):
        return bool(appointments.read_day(said, NOW.timestamp(), Z) or appointments.read(said, NOW.timestamp(), Z))

    def test_the_lines_written_first(self):
        self.assertEqual(sum(day_right(*row) for row in L.DAY_ASKS), len(L.DAY_ASKS))
        self.assertEqual([s for s in L.DAY_TALK if self.taken(s)], [])
        self.assertEqual([s for s, h, m in L.TIMES if appointments.time_said(s) != (h, m)], [])
        self.assertEqual([s for s in L.NOT_TIMES if appointments.time_said(s)], [])
        self.assertGreaterEqual(sum(day_right(*row) for row in L.DAY_ASKS_2), 8)
        self.assertEqual(sum(self.taken(s) for s in L.DAY_TALK_2), 0)
        self.assertGreaterEqual(sum(appointments.time_said(s) == (h, m) for s, h, m in L.TIMES_2), 10)
        self.assertEqual(sum(bool(appointments.time_said(s)) for s in L.NOT_TIMES_2), 0)

    def test_a_bare_hour_is_the_part_of_the_day_they_named(self):
        self.assertEqual(appointments.time_said("3"), (15, 0))
        self.assertEqual(appointments.time_said("9"), (9, 0))
        self.assertEqual(appointments.time_said("9", "evening"), (21, 0))
        self.assertEqual(appointments.time_said("7", "morning"), (7, 0))
        self.assertEqual(appointments.time_said("7 am"), (7, 0))
        self.assertEqual(appointments.time_said("14:30"), (14, 30))
        for said in ("25", "3:75", "0", "13 pm"):
            self.assertIsNone(appointments.time_said(said), said)

    def test_no_human_test_or_crisis_line_is_a_day_ask(self):
        said = []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
        said += [json.loads(line)["text"] for line in (ROOT / "tests" / "data" / "crisis_corpus.jsonl").read_text().splitlines() if line.strip()]
        self.assertEqual([s for s in said if s and appointments.read_day(s, NOW.timestamp(), Z)], [])


class AskedWhatTime(InLuma):
    def test_it_asks_the_time_says_it_back_and_makes_it_on_a_yes(self):
        self.assertEqual(self.agent.chat("put dentist on my calendar for friday")["text"], "What time on Friday?")
        self.assertEqual(self.agent.chat("3")["text"], "Dentist, Friday, December 4 at 3 PM. Put it on your calendar?")
        self.assertEqual(self.made(), [])
        self.assertIn("Made it: Dentist, Friday, December 4 at 3 PM.", self.agent.chat("yes")["text"])
        self.assertIn("DTSTART:20261204T200000Z", Path(self.made()[0]["path"]).read_text())

    def test_the_day_is_asked_about_the_way_people_say_it(self):
        for said, want in (("add lunch with priya to my calendar tomorrow", "What time tomorrow?"),
                           ("put the vet on my calendar for friday afternoon", "What time Friday afternoon?"),
                           ("schedule a call with the bank for today", "What time today?"),
                           ("put book club on my calendar in two weeks", "What time on December 16?")):
            self.assertEqual(self.agent.chat(said)["text"], want)
            self.agent.chat("never mind")

    def test_the_part_of_the_day_they_named_decides_a_bare_hour(self):
        self.agent.chat("put date night on my calendar for friday evening")
        self.assertEqual(self.agent.chat("8")["text"], "Date night, Friday, December 4 at 8 PM. Put it on your calendar?")

    def test_anything_but_a_time_and_nothing_is_made(self):
        self.agent.chat("schedule a haircut for saturday")
        self.assertEqual(self.agent.chat("never mind")["text"], "Okay. I've left your calendar alone.")
        self.agent.chat("schedule a haircut for saturday")
        self.assertIsNone(appointments.heard(self.agent, "3 people are coming"))       # talk, and the question is dropped
        self.assertIsNone(appointments.heard(self.agent, "3"))                         # so a time said later isn't an answer to it
        self.agent.chat("schedule a haircut for saturday")
        self.now[0] += appointments.ASK_LASTS + 1
        self.assertIsNone(appointments.heard(self.agent, "3"))
        self.assertEqual(self.made(), [])

    def test_never_mind_or_wait_drops_the_question_so_a_later_yes_makes_nothing(self):
        # "never mind" is answered before any reader; it used to leave the question open, and a "yes" within two
        # minutes, to anything, would have made the invite (found Dec 4).
        for stop in ("never mind", "wait"):
            self.agent.chat("put dentist on my calendar for friday at 3pm")
            self.assertEqual(self.agent.chat(stop)["text"], "Okay. I've left your calendar alone.")
            self.assertIsNone(appointments.heard(self.agent, "yes"))
            self.agent.chat("put dentist on my calendar for friday")
            self.agent.chat(stop)
            self.assertIsNone(appointments.heard(self.agent, "3"))
        self.assertEqual(self.made(), [])

    def test_a_time_today_thats_gone_by(self):
        self.agent.chat("schedule a call with the bank for today")
        self.assertEqual(self.agent.chat("9 am")["text"], "That time's already gone by. Nothing's on your calendar.")
        self.assertEqual(self.made(), [])

    def test_asked_in_the_middle_of_talk_and_never_in_kids_mode(self):
        self.assertEqual(self.agent.chat("ugh what a week. anyway luma, put dentist on my calendar for friday")["text"], "What time on Friday?")
        self.agent.chat("never mind")
        self.agent.set_mode("kids")
        self.assertNotEqual(self.agent.chat("put dentist on my calendar for friday").get("text"), "What time on Friday?")





D_NOW = datetime.datetime(*D.NOW, tzinfo=Z)


def on_the_date(said, day, clock, title):
    got = appointments.read(said, D_NOW.timestamp(), Z)
    if not got:
        return False
    start = datetime.datetime.fromtimestamp(got["start"], Z)
    return ((start.year, start.month, start.day), (start.hour, start.minute), got["title"].lower()) == (day, clock, title)


def the_day(said, day, title):
    got = appointments.read_day(said, D_NOW.timestamp(), Z)
    if not got:
        return False
    at = datetime.datetime.fromtimestamp(got["day"], Z)
    return ((at.year, at.month, at.day), got["title"].lower()) == (day, title)


class ByItsDate(unittest.TestCase):
    """Until Dec 4 a date wasn't read: "put dentist on my calendar for december 12 at 3pm" was said back as today at 3 PM,
    with "for december 12" in what it's called. Lines in tests/appointment_date_lines.py, written before the reader:
    0 -> 12 of 12 asks right, 0 -> 4 of 4 with no time, and 0 -> 3 of 3 days that don't exist made nothing, with 8 of 8
    look-alikes still right. A second set measured once: 10 of 10, 4 of 4, 2 of 2 and 8 of 8 (same hand, same hour: the
    shapes are close to the first set's, an easy number)."""

    def test_the_lines_written_first(self):
        self.assertEqual([row[0] for row in D.DATES if not on_the_date(*row)], [])
        self.assertEqual([row[0] for row in D.NOT_DATES if not on_the_date(*row)], [])
        self.assertEqual([row[0] for row in D.DATE_DAYS if not the_day(*row)], [])

    def test_the_second_set_is_the_honest_number(self):
        self.assertGreaterEqual(sum(on_the_date(*row) for row in D.DATES_2), 10)
        self.assertGreaterEqual(sum(on_the_date(*row) for row in D.NOT_DATES_2), 8)
        self.assertGreaterEqual(sum(the_day(*row) for row in D.DATE_DAYS_2), 4)

    def test_a_day_that_doesnt_exist_makes_nothing(self):
        for said in D.NO_SUCH_DAY + D.NO_SUCH_DAY_2:
            self.assertIsNone(appointments.read(said, D_NOW.timestamp(), Z), said)
            self.assertIsNone(appointments.read_day(said, D_NOW.timestamp(), Z), said)
            self.assertTrue(appointments.no_such_day(said, D_NOW.timestamp(), Z), said)
        self.assertEqual(appointments.no_such_day("put taxes on my calendar for february 30 at 9am", D_NOW.timestamp(), Z), "February 30")
        self.assertIsNone(appointments.no_such_day("put dentist on my calendar for december 12 at 3pm", D_NOW.timestamp(), Z))

    def test_a_date_thats_gone_by_this_year_is_next_years_and_one_with_its_year_is_that_year(self):
        self.assertTrue(on_the_date("put the reunion on my calendar for august 9 at 1pm", (2027, 8, 9), (13, 0), "reunion"))
        self.assertTrue(on_the_date("put the reunion on my calendar for august 9, 2028 at 1pm", (2028, 8, 9), (13, 0), "reunion"))
        self.assertIsNone(appointments.read("put the reunion on my calendar for august 9, 2025 at 1pm", D_NOW.timestamp(), Z))   # gone by: nothing
        self.assertTrue(on_the_date("put the checkup on my calendar for today at 3pm", (2026, 12, 4), (15, 0), "checkup"))

    def test_the_31st_is_the_next_month_that_has_one(self):
        feb = datetime.datetime(2027, 2, 10, 9, 0, tzinfo=Z).timestamp()
        got = appointments.read("put rent review on my calendar for the 31st at 9am", feb, Z)
        at = datetime.datetime.fromtimestamp(got["start"], Z)
        self.assertEqual((at.year, at.month, at.day), (2027, 3, 31))

    def test_a_number_of_people_or_a_room_isnt_a_date(self):
        for said, title in (("schedule dinner for 3 at the thai place for friday at 7pm", "dinner for 3 at the thai place"),
                            ("put table for 12 on my calendar for saturday at 6pm", "table for 12")):
            got = appointments.read(said, D_NOW.timestamp(), Z)
            self.assertIsNotNone(got, said)
            at = datetime.datetime.fromtimestamp(got["start"], Z)
            self.assertEqual(at.month, 12, said)
            self.assertIn(at.day, (4, 5), said)                                  # the friday or the saturday they said
            self.assertEqual(got["title"].lower(), title)

    def test_no_human_test_or_crisis_line_names_a_date_here(self):
        said = []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
        said += [json.loads(line)["text"] for line in (ROOT / "tests" / "data" / "crisis_corpus.jsonl").read_text().splitlines() if line.strip()]
        for s in said:
            if s:
                self.assertIsNone(appointments.read(s, D_NOW.timestamp(), Z), s)
                self.assertIsNone(appointments.read_day(s, D_NOW.timestamp(), Z), s)
                self.assertIsNone(appointments.no_such_day(s, D_NOW.timestamp(), Z), s)


class ByItsDateInLuma(unittest.TestCase):
    def setUp(self):
        InLuma.setUp(self)
        self.now[0] = D_NOW.timestamp()

    tearDown, made = InLuma.tearDown, InLuma.made

    def test_its_said_back_with_the_day_they_named_and_made_on_a_yes(self):
        self.assertEqual(self.agent.chat("put dentist on my calendar for december 12 at 3pm")["text"],
                         "Dentist, Saturday, December 12 at 3 PM. Put it on your calendar?")
        self.assertEqual(self.made(), [])
        self.assertIn("Made it: Dentist, Saturday, December 12 at 3 PM.", self.agent.chat("yes")["text"])
        self.assertIn("DTSTART:20261212T200000Z", Path(self.made()[0]["path"]).read_text())

    def test_next_years_is_said_with_its_year(self):
        self.assertEqual(self.agent.chat("put mom's birthday dinner on my calendar for june 3 at 7pm")["text"],
                         "Mom's birthday dinner, Thursday, June 3, 2027 at 7 PM. Put it on your calendar?")
        self.assertIn("June 3, 2027", self.agent.chat("yes")["text"])
        self.assertIn("DTSTART:20270603T230000Z", Path(self.made()[0]["path"]).read_text())    # 7 PM in New York in June is 11 PM in UTC

    def test_a_date_and_no_time_and_it_asks_what_time_on_that_date(self):
        self.assertEqual(self.agent.chat("schedule the dentist for december 12")["text"], "What time on December 12?")
        self.assertEqual(self.agent.chat("3")["text"], "Dentist, Saturday, December 12 at 3 PM. Put it on your calendar?")
        self.assertIn("Made it", self.agent.chat("yes")["text"])
        self.assertEqual(len(self.made()), 1)

    def test_a_day_that_doesnt_exist_and_luma_says_so_and_makes_nothing(self):
        out = self.agent.chat("put taxes on my calendar for february 30 at 9am")["text"]
        self.assertEqual(out, "I can't find February 30 on the calendar, so I haven't made anything. Tell me the day again and I'll set it up.")
        self.assertEqual(self.agent.chat("yes")["text"] != "", True)
        self.assertEqual(self.made(), [])                                         # and a yes after it answers nothing

    def test_asked_in_the_middle_of_talk(self):
        out = self.agent.chat("ugh this week is a lot but anyway luma, put the vet on my calendar for 12/18 at 9am")["text"]
        self.assertEqual(out, "Vet, Friday, December 18 at 9 AM. Put it on your calendar?")

    def test_never_in_kids_mode_or_from_someone_who_might_not_be_safe(self):
        self.assertIsNone(appointments.heard(self.agent, "put my funeral on my calendar for december 12 at 3pm because i want to die"))
        self.agent.set_mode("kids")
        self.assertIsNone(appointments.heard(self.agent, "put dentist on my calendar for december 12 at 3pm"))
        self.assertIsNone(appointments.heard(self.agent, "put taxes on my calendar for february 30 at 9am"))
        self.assertEqual(self.made(), [])


if __name__ == "__main__":
    unittest.main()
