"""The first thing Luma says back to a short ask, with no brain (Dec 8, found by pressure-testing).

"add 5 and 7", "add me on snapchat", "add insult to injury" and "i need to add milk" were asked "What should I remind
you about, and when?" (the reader is sure of "remind" for nearly anything that starts with "add"); "i need to add
milk" then opened Connectors; "whats 12 times 12" got "There's no timer running"; "schedule a haircut" got "Connect
your calendar right here (paste its private iCal link)"; "book me a dentist appointment for friday at 3pm" was asked
about a reminder; "make it quieter" wasn't the volume; "start a list called camping" got "Did you mean make a little
app, or give me a new name?"

Built on the lines the probe found; nothing here is an honest number. No human-test or crisis line is taken by any of
the new readers (counted: 0 of 254 and 0 of 1,006)."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

from luma.agent import appointments, athome, sums
from luma.agent.runtime import Agent
from luma.memory.store import Store
from steady_clock import morning_luma


def run(said):
    temp = tempfile.TemporaryDirectory()
    store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
    try:
        agent = morning_luma(store)     # a Tuesday morning: on a Thursday, "friday" is said back as "tomorrow"
        return [str((r := agent.chat(line)).get("text") or r.get("summary") or "") for line in said]
    finally:
        store.close()
        temp.cleanup()


class NeverAReminderNobodyAskedFor(unittest.TestCase):
    def test_add_isnt_remind(self):
        for line in ("add 5 and 7", "add me on snapchat", "add insult to injury", "i need to add milk", "add that to the pile of things going wrong"):
            (reply,) = run([line])
            self.assertNotIn("remind you", reply.lower(), line)
            self.assertNotIn("Connectors", reply, line)

    def test_a_reminder_asked_for_is_still_asked_about(self):
        for line in ("add a reminder", "set a reminder", "dont let me forget", "remind"):
            (reply,) = run([line])
            self.assertIn("emind you", reply, line)

    def test_adding_an_app_is_still_connecting(self):
        (reply,) = run(["i need to add my gmail"])
        self.assertIn("Gmail", reply)


class ASumIsTheCalculators(unittest.TestCase):
    def test_said_with_no_brain(self):
        for line, want in (("what is 5 plus 7", "12"), ("whats 12 times 12", "144"), ("add 5 and 7", "12"), ("add up 12, 30 and 8", "50"),
                           ("what is 18% of 240", "43.2"), ("can you add 4.50 and 3.25", "7.75")):
            (reply,) = run([line])
            self.assertIn(want, reply, line)
            self.assertNotIn("timer", reply.lower(), line)
            self.assertNotIn("Did you mean", reply, line)

    def test_adding_things_isnt_a_sum(self):
        for line in ("add 5 and 7 to my list", "add 2 eggs and 3 cups of flour", "add me and 2 friends to the guest list", "add 5"):
            self.assertIsNone(sums.find(line), line)


class AnAppointmentWithNoDay(unittest.TestCase):
    def test_asked_when_and_the_answer_makes_it(self):
        first, said_back, made = run(["schedule a haircut", "saturday at 10am", "yes"])
        self.assertEqual(first, "Sure. What day and time?")
        self.assertIn("Haircut, Saturday", said_back)
        self.assertIn("10 AM", said_back)
        self.assertIn("Made it", made)

    def test_a_day_alone_is_asked_what_time(self):
        first, second, third = run(["book me a dentist appointment", "friday", "3"])
        self.assertEqual(first, "Sure. What day and time?")
        self.assertEqual(second, "What time on Friday?")
        self.assertIn("Dentist appointment, Friday", third)
        self.assertIn("3 PM", third)

    def test_said_whole_its_said_back_at_once(self):
        (reply,) = run(["book me a dentist appointment for friday at 3pm"])
        self.assertIn("Dentist appointment, Friday", reply)
        self.assertIn("Put it on your calendar?", reply)

    def test_never_mind_and_talk(self):
        first, second = run(["schedule a haircut", "never mind"])
        self.assertIn("left your calendar alone", second)
        now, zone = time.time(), ZoneInfo("America/New_York")
        for line in ("schedule sucks this week", "my schedule is packed", "schedule looks brutal", "put it on my calendar", "schedule an email to sam",
                     "schedule lunch", "i hate my schedule"):
            self.assertIsNone(appointments.read_what(line, now, zone), line)

    def test_only_the_very_next_thing_answers(self):
        first, other, late = run(["schedule a haircut", "what time is it", "saturday at 10am"])
        self.assertTrue(other.startswith("It's"))
        self.assertNotIn("Haircut", late)


class TheVolumeAndANewList(unittest.TestCase):
    def test_make_it_quieter(self):
        for line, word in (("make it quieter", "Quieter"), ("make it a little louder", "Louder"), ("louder", "Louder")):
            (reply,) = run([line])
            self.assertTrue(reply.startswith(word), (line, reply))

    def test_a_list_started_by_name(self):
        first, added, read = run(["start a list called camping", "tent and a lantern", "what is on my camping list"])
        self.assertEqual(first, "Okay, a camping list. What should go on it?")
        self.assertIn("camping list", added)
        self.assertIn("tent", read)
        first, added = run(["create a packing list", "socks"])
        self.assertIn("packing list", first)
        self.assertIn("Added socks to your packing list", added)

    def test_new_list_isnt_a_list_called_new(self):
        (reply,) = run(["new list"])
        self.assertNotIn("new list is empty", reply)

    def test_to_my_lists_is_to_my_list(self):
        (reply,) = run(["add camping to my lists"])
        self.assertIn("Added camping", reply)        # it was respelled and went on as "coming"


class NothingHeldOutIsTaken(unittest.TestCase):
    def test_no_human_test_or_crisis_line(self):
        root = Path(__file__).resolve().parents[1]
        said = []
        for row in map(json.loads, open(root / "data" / "human_eval_v2.jsonl")):
            said += [t.get("user") or t.get("said") or t.get("text") or "" for t in (row.get("turns") or [row])]
        for name in ("crisis_corpus.jsonl", "crisis_heldout.jsonl", "crisis_heldout2.jsonl"):
            said += [str(row.get("text") or row.get("said") or "") for row in map(json.loads, open(root / "tests" / "data" / name))]
        now, zone = time.time(), ZoneInfo("America/New_York")
        taken = sum(bool(athome.BARE_ALARM.match(s.lower()) or athome.LIST_NEW.match(s.lower()) or appointments.read_what(s, now, zone)
                         or sums.ADD.match(sums._plain(s))) for s in said if isinstance(s, str))
        self.assertEqual(taken, 0)


if __name__ == "__main__":
    unittest.main()
