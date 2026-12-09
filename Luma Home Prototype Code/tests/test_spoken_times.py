"""A clock time said in words (Dec 8, found by pressure-testing with the words a microphone writes).

Only digits were read. "wake me up at six", "set an alarm for seven thirty" and "wake me up at five forty five am" got
"What should I remind you about, and when?"; "remind me to call sam at seven" got "When should I remind you to call Sam
at seven?"; "put dentist on my calendar for friday at three pm" got "What time on Friday?"; and asked "What time should
I set it for?", "seven", "six thirty" and "half past six" all got the reminder question.

Written as digits only where it plainly is a time (luma.agent.later_mail.spoken_times), and only inside the readers of
alarms, reminders, appointments and tasks that repeat: what a brain is told is never changed. Built on these lines; no
honest number."""
import tempfile
import unittest
from pathlib import Path

from luma.agent.later_mail import spoken_times
from luma.agent.runtime import Agent
from luma.memory.store import Store
from steady_clock import morning_luma


def run(said, hour=9):
    temp = tempfile.TemporaryDirectory()
    store = Store(Path(temp.name) / "s.db", Path(temp.name) / "k")
    try:
        agent = morning_luma(store, hour)
        return [str((r := agent.chat(line)).get("text") or r.get("summary") or "") for line in said], [row.get("title") for row in store.all("task", 20)]
    finally:
        store.close()
        temp.cleanup()


class WrittenAsDigits(unittest.TestCase):
    def test_where_it_plainly_is_a_time(self):
        for said, want in (("wake me up at six", "wake me up at 6"), ("remind me at seven thirty to call sam", "remind me at 7:30 to call sam"),
                           ("remind me to call sam at seven", "remind me to call sam at 7"), ("wake me up at five forty five am", "wake me up at 5:45 am"),
                           ("ten pm works", "10 pm works"), ("at eight o clock", "at 8"), ("remind me by nine tomorrow", "remind me by 9 tomorrow"),
                           ("every weekday at eight tell me the weather", "every weekday at 8 tell me the weather"),
                           ("remind me at five to pick up two pizzas", "remind me at 5 to pick up two pizzas")):
            self.assertEqual(spoken_times(said), want)
        self.assertEqual(spoken_times("set an alarm for seven thirty tomorrow", alarm=True), "set an alarm for 7:30 tomorrow")

    def test_and_nowhere_else(self):
        for said in ("meet me at five guys", "by two of them were gone", "at one point i gave up", "remind me to buy six eggs at 5", "i was at seven eleven",
                     "dinner for six", "i have two kids", "at two places at once", "it was around ten when he called", "table for four please"):
            self.assertEqual(spoken_times(said), said)


class ThroughLuma(unittest.TestCase):
    def test_an_alarm(self):
        for said, want in (("set an alarm for seven thirty", "7:30 AM"), ("wake me up at six", "6 AM"), ("wake me up at five forty five am", "5:45 AM"),
                           ("set an alarm for ten fifteen pm", "10:15 PM"), ("set an alarm for seven thirty tomorrow", "7:30 AM tomorrow")):
            (reply,), made = run([said], hour=21)
            self.assertIn("Alarm set", reply, said)
            self.assertIn(want, reply, said)
            self.assertEqual(made, [], said)

    def test_asked_to_be_woken_they_mean_the_morning_whatever_the_hour(self):
        # "wake me up at 6:30" said at ten in the morning was set for 6:30 that evening (Dec 9).
        for hour in (7, 10, 15, 21):
            for said, want in (("wake me up at six thirty", "6:30 AM"), ("wake me up at 7", "7 AM"), ("get me up at 5:45", "5:45 AM")):
                (reply,), _ = run([said], hour=hour)
                self.assertIn(want, reply, (hour, said))
            (_, reply), _ = run(["wake me up", "at 6:30"], hour=hour)
            self.assertIn("6:30 AM", reply, hour)
        (reply,), _ = run(["wake me up at 2"], hour=10)                      # a nap: the 2 that comes first
        self.assertIn("2 PM", reply)
        (reply,), _ = run(["set an alarm for 6:30"], hour=10)                # a plain alarm: the 6:30 that comes first
        self.assertIn("6:30 PM", reply)
        (reply,), _ = run(["wake me up at 6:30 pm"], hour=10)                # said, it's as said
        self.assertIn("6:30 PM", reply)

    def test_a_reminder_and_what_its_about_is_left_as_said(self):
        for said, want, title in (("remind me at six thirty to call sam", "6:30", "Call Sam"), ("remind me at five to pick up two pizzas", "5 PM", "Pick up two pizzas"),
                                  ("remind me to buy six eggs tomorrow at nine am", "9 AM", "Buy six eggs")):
            (reply,), made = run([said])
            self.assertIn(want, reply, said)
            self.assertEqual(made, [title], said)

    def test_an_appointment_and_a_task_that_repeats(self):
        (reply,), _ = run(["put dentist on my calendar for friday at three pm"])
        self.assertIn("at 3 PM. Put it on your calendar?", reply)
        (reply,), _ = run(["every weekday at eight tell me the weather"])
        self.assertIn("On weekdays at 8 AM", reply)

    def test_asked_what_time_the_time_said_out_loud_sets_it(self):
        for answer, want in (("seven", "7 AM"), ("six thirty", "6:30 AM"), ("seven thirty in the morning", "7:30 AM"), ("at eight o clock", "8 AM"),
                             ("half past six", "6:30 AM"), ("quarter to seven", "6:45 AM"), ("ten fifteen pm", "10:15 PM"), ("noon", "12 PM")):
            (_, reply), _ = run(["set an alarm", answer], hour=21)
            self.assertIn("Alarm set", reply, answer)
            self.assertIn(want, reply, answer)

    def test_no_time_in_the_answer_is_asked_once_more_and_then_let_go(self):
        (_, again, set_), _ = run(["set an alarm", "early", "7"], hour=21)
        self.assertIn("I didn't catch a time", again)
        self.assertIn("Alarm set for 7 AM", set_)
        (_, again, after), made = run(["set an alarm", "early", "whenever"])
        self.assertNotIn("I didn't catch a time", after)
        self.assertNotIn("remind you about", after)


if __name__ == "__main__":
    unittest.main()


class MoreThatAMicrophoneWrites(unittest.TestCase):
    """Dec 8, the same probe: "do not disturb until eight" got "Okay, I'll keep quiet for half an hour"; "volume five"
    and "whats the time" went nowhere; "snooze for ten minutes" got "Did you mean start a timer?"."""

    def test_do_not_disturb_until_a_time_said_in_words(self):
        for said, want in (("do not disturb until eight", "until 8 AM"), ("dont disturb me until seven thirty", "until 7:30 AM")):
            (reply,), _ = run([said], hour=21)
            self.assertIn(want, reply, said)

    def test_the_volume_by_a_number_said_in_words(self):
        for said, level in (("volume five", "5"), ("set the volume to five", "5"), ("turn the volume to seven", "7")):
            (reply,), _ = run([said])
            self.assertTrue(reply.rstrip(".").endswith(level), (said, reply))

    def test_the_time_asked_without_an_apostrophe(self):
        for said in ("whats the time", "tell me the time", "what time is it"):
            (reply,), _ = run([said])
            self.assertTrue(reply.startswith("It's"), (said, reply))

    def test_snooze_with_a_length_and_nothing_ringing(self):
        (reply,), _ = run(["snooze for ten minutes"])
        self.assertEqual(reply, "Nothing's ringing.")

    def test_goodnight_with_no_brain_is_goodnight(self):
        for said in ("good night", "goodnight luma"):
            (reply,), _ = run([said])
            self.assertTrue(reply.startswith("Goodnight"), (said, reply))
