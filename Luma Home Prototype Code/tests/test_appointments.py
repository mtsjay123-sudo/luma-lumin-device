"""Putting something on their own calendar (src/luma/agent/appointments.py). The lines are in tests/appointment_lines.py,
written before the reader: 12 of 12 asks read right and 0 of 12 lines of talk taken on the pair it was built on; 10 of
10 and 0 of 10 on a second pair measured once (same hand, same hour: easy shapes)."""
import datetime
import json
import tempfile
import unittest
import zoneinfo
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
