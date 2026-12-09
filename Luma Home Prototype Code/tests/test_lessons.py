"""Luma learns from its own misses, and checks that the lesson worked (luma.agent.lessons; the owner, Dec 9: "recursive
learning ... you're not changing the model, you're just changing around it").

Every reply a brain writes gets Luma's second look, and what it catches is fixed on the spot. Until now nothing was
learned from that: the brain made the same miss the next day. Now Luma counts what its second look caught (labels only,
never a word that was said). At night, a habit caught three times or more becomes a lesson the brain is told before it
replies. Then it measures itself: two nights later, if the miss didn't come down, the lesson is dropped and not tried
again for a month. One that worked stays, with its numbers. Written before the code. Not tried on a real brain."""
import tempfile
import unittest
from pathlib import Path

from luma.agent import learned, lessons
from luma.agent.runtime import Agent
from luma.memory.store import Store

DESK = "sounded like a help desk"
DAY = 86400.0


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)
        self.now = [self.agent.clock()]
        self.agent.clock = lambda: self.now[0]

    def day(self, turns, **caught):
        """A day of replies a brain wrote: `turns` of them, of which the second look caught these."""
        misses = [kind.replace("_", " ") for kind, n in caught.items() for _ in range(n)]
        for i in range(turns):
            lessons.moment(self.agent, misses[i] if i < len(misses) else None, brain=True)

    def night(self):
        self.now[0] += DAY
        return lessons.night(self.agent, self.now[0])

    def told(self, text="how was your day"):
        return " ".join(str(n.get("text") or "") for n in self.agent._mind_context(text))


class AHabitBecomesALesson(Base):
    def test_caught_three_times_in_a_day_the_brain_is_told_before_it_replies(self):
        self.assertIsNone(lessons.note(self.agent))
        self.day(20, sounded_like_a_help_desk=4)
        made = self.night()
        self.assertEqual([m["kind"] for m in made], [DESK])
        self.assertIn("help desk", lessons.note(self.agent))
        self.assertIn("help desk", self.told())                               # in what the brain reads this turn

    def test_once_or_twice_is_a_slip_not_a_habit(self):
        self.day(20, sounded_like_a_help_desk=2)
        self.assertEqual(self.night(), [])
        self.assertIsNone(lessons.note(self.agent))

    def test_only_what_a_brain_wrote_is_counted(self):
        for _ in range(5):
            lessons.moment(self.agent, DESK, brain=False)                     # Luma's own code answered: nothing to learn
        self.assertEqual(self.night(), [])

    def test_two_lessons_at_most_and_the_most_caught_first(self):
        self.day(40, sounded_like_a_help_desk=3, sounded_like_a_pamphlet=6, sounded_like_a_disclaimer=4)
        made = [m["kind"] for m in self.night()]
        self.assertEqual(made, ["sounded like a pamphlet", "sounded like a disclaimer"])
        self.assertLessEqual(len(lessons.note(self.agent)), 260)              # short enough to sit beside the other notes

    def test_safety_is_never_left_to_a_lesson(self):
        # These are fixed every single time by the second look and the net. A count never stands in for that.
        for kind in ("missed that they might not be safe", "let them stop their medication alone", "let them drive after drinking",
                     "said it's a person", "kept them to itself", "promised romance"):
            self.assertNotIn(kind, lessons.TEACHABLE)
            for _ in range(6):
                lessons.moment(self.agent, kind, brain=True)
        self.assertEqual(self.night(), [])

    def test_every_lesson_is_a_miss_the_second_look_knows(self):
        from luma.agent import friendcheck
        for kind, line in lessons.TEACHABLE.items():
            self.assertIn(kind, friendcheck.FIXES, kind)
            self.assertLessEqual(len(line), 130, kind)
            self.assertNotRegex(line, r"(?i)\ban ai\b.*\byou are\b|you're an ai")

    def test_nothing_that_was_said_is_kept(self):
        self.agent.chat("my sister priya is moving to denver")
        self.day(20, sounded_like_a_help_desk=4)
        self.night()
        kept = str(self.store.setting(lessons.KEY))
        for word in ("priya", "denver", "sister"):
            self.assertNotIn(word, kept.lower())


class ItChecksTheLessonWorked(Base):
    def learn(self):
        self.day(20, sounded_like_a_help_desk=5)                              # 5 in 20 before
        self.night()

    def test_a_lesson_that_brought_the_miss_down_stays_with_its_numbers(self):
        self.learn()
        self.day(20, sounded_like_a_help_desk=1)
        self.night()
        self.day(20)
        self.night()
        self.assertIn("help desk", lessons.note(self.agent))
        row = [r for r in lessons.view(self.agent) if r["kind"] == DESK][0]
        self.assertTrue(row["works"])
        self.assertEqual((row["before"], row["after"]), ([5, 20], [1, 40]))

    def test_a_lesson_that_changed_nothing_is_dropped_and_not_tried_again_for_a_month(self):
        self.learn()
        self.day(20, sounded_like_a_help_desk=5)
        self.night()
        self.day(20, sounded_like_a_help_desk=5)
        dropped = self.night()
        self.assertEqual([(d["kind"], d["kept"]) for d in dropped], [(DESK, False)])
        self.assertIsNone(lessons.note(self.agent))
        self.day(20, sounded_like_a_help_desk=6)
        self.assertEqual(self.night(), [])                                    # tried, didn't help: not again yet
        self.now[0] += 31 * DAY
        self.day(20, sounded_like_a_help_desk=6)
        self.assertEqual([m["kind"] for m in self.night()], [DESK])           # a month on, it may be tried once more

    def test_it_isnt_judged_on_too_little(self):
        self.learn()
        self.day(3)
        self.night()
        self.day(3)
        self.assertEqual(self.night(), [])                                    # six replies say nothing either way
        self.assertIn("help desk", lessons.note(self.agent))

    def test_one_look_a_night(self):
        self.day(20, sounded_like_a_help_desk=4)
        self.assertEqual(len(self.night()), 1)
        self.assertEqual(lessons.night(self.agent, self.now[0]), [])


class TheirsToSeeAndUndo(Base):
    def test_both_apps_show_it_as_something_luma_noticed_and_a_tap_undoes_it_for_good(self):
        self.day(20, sounded_like_a_help_desk=4)
        self.night()
        rows = [r for r in learned.rows(self.agent) if r["key"] == "lesson:" + DESK]
        self.assertEqual(len(rows), 1)
        self.assertIn("4 of my 20", rows[0]["because"][0]["noticed"])         # Luma's own count, never put in their mouth
        learned.forget(self.agent, "lesson:" + DESK)
        self.assertIsNone(lessons.note(self.agent))
        self.day(20, sounded_like_a_help_desk=9)
        self.assertEqual(self.night(), [])                                    # they undid it: not made again on a count

    def test_never_in_kids_mode_and_it_has_an_off_switch(self):
        self.day(20, sounded_like_a_help_desk=4)
        self.night()
        self.agent.set_mode("kids")
        self.assertNotIn("help desk", self.told())
        lessons.moment(self.agent, DESK, brain=True)                          # and nothing is counted there
        self.agent.set_mode("friend")
        self.store.set_setting("learn_from_misses", False)
        self.assertIsNone(lessons.note(self.agent))
        self.day(20, sounded_like_a_pamphlet=5)
        self.assertEqual(self.night(), [])

    def test_forget_everything_forgets_them(self):
        self.day(20, sounded_like_a_help_desk=4)
        self.night()
        self.agent.chat("forget everything about me")
        self.agent.chat("yes, forget everything")
        self.assertIsNone(lessons.note(self.agent))
        self.assertEqual(lessons.view(self.agent), [])


class WhereItIsWired(Base):
    def test_a_turn_tells_the_lessons_what_the_second_look_caught(self):
        self.agent.use_model = True
        from unittest import mock
        seen = []
        with mock.patch.object(lessons, "moment", side_effect=lambda agent, caught, brain=None: seen.append((caught, brain))), \
                mock.patch.object(Agent, "_chat_turn", return_value={"text": "Hey."}):
            self.agent.chat("hi")
        self.assertEqual(len(seen), 1)

    def test_a_fresh_luma_is_told_nothing_new(self):
        self.assertNotIn("lately", self.told())


if __name__ == "__main__":
    unittest.main()
