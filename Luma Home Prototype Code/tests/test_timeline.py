"""The timeline (src/luma/memory/timeline.py): everything said, in order, kept for as long as they choose, and found
without opening the days that can't hold the answer. The owner, Dec 4: "endless timelined memory to the micro details".

Until then the diary kept at most five thousand turns for at most ninety days and answered a question by opening every
one. Keeping it all is a choice the person makes (the diary's "Keep it all"); it's off as Luma comes, it's sealed like
everything else, and nothing here sends anything anywhere. How it holds up at ten and fifty years is measured by
scripts/timeline_eval.py, through the real sealed store; a small run of it is a test here."""
import datetime
import importlib.util
import tempfile
import unittest
import zoneinfo
from pathlib import Path
from unittest import mock

from luma.agent.runtime import FOREVER, Agent
from luma.memory import segments, timeline
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]
Z = zoneinfo.ZoneInfo("America/New_York")
T0 = datetime.datetime(2026, 12, 4, 10, 0, tzinfo=Z).timestamp()      # a Friday


class Kept(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = Store(self.root / "s.db", self.root / "k")

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def day(self, back, *said):
        at = T0 - back * 86400
        for i, line in enumerate(said):
            self.assertTrue(timeline.add(self.store, at + i * 60, line, "Okay.", "room", Z))

    def test_in_order_by_day_with_the_time_each_thing_was_said(self):
        self.day(2, "the plumber came at nine", "he fixed the kitchen tap")
        self.day(0, "i slept badly")
        self.assertEqual([m["you"] for m in timeline.on(self.store, "2026-12-02")], ["the plumber came at nine", "he fixed the kitchen tap"])
        self.assertEqual(timeline.on(self.store, "2026-12-02")[1]["at"], round(T0 - 2 * 86400 + 60, 3))
        self.assertEqual(timeline.stats(self.store), {"days": 2, "moments": 3, "first": "2026-12-02", "last": "2026-12-04"})
        self.assertEqual([m["you"] for m in timeline.between(self.store, T0 - 3 * 86400, T0 + 86400, Z)],
                         ["the plumber came at nine", "he fixed the kitchen tap", "i slept badly"])

    def test_a_long_day_is_kept_in_parts_and_read_back_whole(self):
        rows = [[T0 + i, f"thing number {i} about the garden", "Okay.", "room"] for i in range(timeline.PART * 2 + 30)]
        timeline.add_day(self.store, "2026-12-04", rows)
        self.assertEqual(self.store.count(timeline.SEGMENT), 3)
        self.assertEqual(len(timeline.on(self.store, "2026-12-04")), timeline.PART * 2 + 30)
        self.assertTrue(timeline.add(self.store, T0 + 9999, "and one more thing", "Okay.", "room", Z))
        self.assertEqual(timeline.on(self.store, "2026-12-04")[-1]["you"], "and one more thing")

    def test_a_signature_never_says_no_for_a_day_that_holds_the_word(self):
        lines = ["i left the spare key under the blue flowerpot", "mom's surgery is on the nineteenth", "the passport is in the hallway drawer"]
        self.day(5, *lines)
        _, sig = timeline._index(self.store)["days"]["2026-11-29"]
        for word in segments.words(" ".join(lines)):
            self.assertEqual(sig & timeline._bits(word), timeline._bits(word), word)

    def test_found_by_its_words_among_years_of_days_and_only_a_few_days_are_opened(self):
        for back in range(1, 400):
            timeline.add_day(self.store, (datetime.datetime.fromtimestamp(T0, Z) - datetime.timedelta(days=back)).strftime("%Y-%m-%d"),
                             [[T0 - back * 86400 + i * 60, f"work was busy and lunch was late on day {back}", "That sounds like a lot.", "room"] for i in range(5)])
        self.day(250, "i left the spare key under the blue flowerpot by the back door")
        opened = []
        real = timeline._part
        with mock.patch.object(timeline, "_part", lambda store, day, part: opened.append(day) or real(store, day, part)):
            got = timeline.find(self.store, "where did i say i left the spare key", T0, Z)
        self.assertEqual(got[0]["you"], "i left the spare key under the blue flowerpot by the back door")
        self.assertLessEqual(len(set(opened)), timeline.OPEN * 3)                # of 400 days
        self.assertEqual(timeline.find(self.store, "what did i say about my boat", T0, Z), [])

    def test_found_by_the_time_they_name(self):
        self.day(0, "today i only said this")
        self.day(1, "yesterday i mentioned the dentist")
        self.day(3, "on tuesday i talked about the lease")
        self.day(40, "in october i said the roof leaks")
        said = lambda question: [m["you"] for m in timeline.find(self.store, question, T0, Z)]   # noqa: E731
        self.assertEqual(said("what did i say yesterday"), ["yesterday i mentioned the dentist"])
        self.assertEqual(said("what did we talk about on tuesday"), ["on tuesday i talked about the lease"])
        self.assertEqual(said("what did i tell you on december 1"), ["on tuesday i talked about the lease"])
        self.assertEqual(said("what did i say in october 2026"), ["in october i said the roof leaks"])
        self.assertEqual(said("what did i say on the 3rd about the dentist"), ["yesterday i mentioned the dentist"])
        self.assertEqual(said("what did i say on december 25"), [])            # a day still to come this year is last year's: nothing

    def test_a_question_about_what_was_said_is_never_the_answer_to_the_next_one(self):
        self.day(2, "i left the spare key under the blue flowerpot")
        self.day(1, "what did i say about the flowerpot")
        self.assertEqual([m["you"] for m in timeline.find(self.store, "what did i say about the flowerpot", T0, Z)], ["i left the spare key under the blue flowerpot"])

    def test_its_still_there_after_a_restart(self):
        self.day(9, "the lease is up in march")
        self.store.close()
        self.store = Store(self.root / "s.db", self.root / "k")
        self.assertEqual(timeline.find(self.store, "what did i say about the lease", T0, Z)[0]["you"], "the lease is up in march")

    def test_a_password_isnt_kept_and_a_long_number_is_kept_masked(self):
        self.assertFalse(timeline.add(self.store, T0, "my pin is 8812", "I won't keep that.", "room", Z))
        self.assertTrue(timeline.add(self.store, T0 + 60, "the tracking number is 9400 1118 9922 3344 if you need it", "Okay.", "room", Z))
        kept = [m["you"] for m in timeline.on(self.store, "2026-12-04")]
        self.assertEqual(kept, ["the tracking number is [number] if you need it"])

    def test_forgetting_takes_the_moment_and_the_way_to_find_it(self):
        self.day(3, "the surprise party is at the lake house", "work was fine")
        self.day(2, "i need to book the lake house by friday")
        self.day(1, "nothing much today")
        matches = lambda text: "lake" in text and "house" in text      # noqa: E731
        self.assertEqual(timeline.forget_matching(self.store, matches, ["lake", "house"]), 2)
        self.assertEqual(timeline.find(self.store, "what did i say about the lake house", T0, Z), [])
        _, sig = timeline._index(self.store)["days"]["2026-12-01"]
        self.assertNotEqual(sig & timeline._bits("lake"), timeline._bits("lake"))        # the day no longer answers to the word
        self.assertNotIn("2026-12-02", timeline._index(self.store)["days"])              # a day with nothing left is gone
        self.assertEqual(timeline.forget_last(self.store, 900, T0 - 86400 + 30, Z), 1)
        self.assertEqual(timeline.forget_before(self.store, T0 - 2 * 86400, Z), 1)
        self.assertEqual(timeline.stats(self.store)["moments"], 0)
        self.assertEqual((self.store.count(timeline.SEGMENT), self.store.count(timeline.INDEX)), (0, 0))

    def test_forget_all_leaves_nothing(self):
        self.day(400, "a")
        self.day(30, "b")
        self.day(0, "c")
        self.assertEqual(timeline.forget_all(self.store), 3)
        self.assertEqual((self.store.count(timeline.SEGMENT), self.store.count(timeline.INDEX)), (0, 0))
        self.assertEqual(timeline.stats(self.store), {"days": 0, "moments": 0, "first": None, "last": None})


class InLuma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.now = [T0]
        self.store = Store(root / "s.db", root / "k")
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.clock, self.agent.zone = (lambda: self.now[0]), Z

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def say(self, *lines, gap=300):
        out = None
        for line in lines:
            out = self.agent.chat(line)
            self.now[0] += gap
        return out.get("text") or out.get("summary")

    def test_as_luma_comes_nothing_is_kept(self):
        self.assertEqual(self.agent.presence_settings["diary_days"], 0)
        self.say("i left the spare key under the blue flowerpot by the back door")
        self.assertEqual(timeline.stats(self.store)["moments"], 0)

    def test_kept_for_good_when_they_choose_it_and_asked_about_weeks_later(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("i left the spare key under the blue flowerpot by the back door", "my flight to denver is on the 19th")
        self.now[0] += 200 * 86400                                           # far past the old ninety days
        self.assertEqual(self.say("what did i say about the flowerpot"), "On Friday Dec 4, you said: i left the spare key under the blue flowerpot by the back door")
        self.assertIn("my flight to denver is on the 19th", self.say("what did i tell you on december 4"))
        self.assertIn("I don't know", self.say("what did i say about my boat"))
        self.now[0] += 200 * 86400
        self.assertIn("Dec 4, 2026", self.say("what did i say about the flowerpot"))     # long enough ago that the year is said

    def test_never_a_moment_they_werent_safe_never_in_kids_mode(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("i want to die", "i've been thinking everyone would be better off without me")
        self.assertEqual(timeline.stats(self.store)["moments"], 0)
        self.agent.set_mode("kids")
        self.say("i have a secret hiding place in the treehouse")
        self.assertEqual(timeline.stats(self.store)["moments"], 0)

    def test_every_way_of_forgetting_reaches_it(self):
        self.agent.set_presence("diary_days", FOREVER)
        self.say("the surprise party is at the lake house", "work was fine today")
        self.assertEqual(self.agent.forget_about("the lake house")["text"], "Done, it's forgotten.")
        self.assertEqual([m["you"] for m in timeline.on(self.store, "2026-12-04")], ["work was fine today"])
        self.say("i said something i want gone")
        self.agent.chat("forget that")
        self.assertNotIn("i said something i want gone", [m["you"] for m in timeline.on(self.store, "2026-12-04")])
        self.say("one more day of talk")
        self.agent.forget_everything()
        self.assertEqual(timeline.stats(self.store)["moments"], 0)

    def test_switching_it_off_deletes_it_and_a_shorter_keep_is_a_shorter_keep(self):
        self.agent.set_presence("diary_days", 30)
        self.say("kept in the old diary first")
        self.agent.set_presence("diary_days", FOREVER)                       # what the diary held moves in, once
        self.assertEqual(self.store.count("diary"), 0)
        self.assertEqual([m["you"] for m in timeline.on(self.store, "2026-12-04")], ["kept in the old diary first"])
        self.now[0] += 60 * 86400
        self.say("said two months later")
        self.agent.set_presence("diary_days", 30)
        self.assertEqual(timeline.stats(self.store)["moments"], 1)           # only what's inside thirty days is left
        self.agent.set_presence("diary_days", 0)
        self.assertEqual(timeline.stats(self.store)["moments"], 0)

    def test_the_storage_page_counts_it_and_making_room_clears_it(self):
        from luma.agent import memory_folder
        self.agent.set_presence("diary_days", FOREVER)
        self.say("a first thing to keep", "a second thing to keep")
        option = next(o for o in memory_folder.space(self.agent)["options"] if o["key"] == "diary")
        self.assertEqual(option["detail"], "2 entries.")
        self.assertGreater(option["bytes"], 0)
        self.assertEqual(self.agent.presence_settings["diary_entries"], 2)
        memory_folder.clean(self.agent, "diary")
        self.assertEqual(timeline.stats(self.store)["moments"], 0)

    def test_the_picker_offers_it(self):
        page = (ROOT / "src" / "luma" / "control" / "web" / "index.html").read_text()
        self.assertIn('<option value="-1">Keep it all</option>', page)
        with self.assertRaises(ValueError):
            self.agent.set_presence("diary_days", 365)


class AsItGrows(unittest.TestCase):
    def test_a_small_run_of_the_measurement(self):
        spec = importlib.util.spec_from_file_location("timeline_eval", ROOT / "scripts" / "timeline_eval.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        got = module.measure(0.5, 20)
        self.assertEqual(got["in_five"], got["asked"])                       # every planted moment comes back
        self.assertGreater(got["asked"], 10)
        self.assertLess(got["index_kb"], 200)


if __name__ == "__main__":
    unittest.main()
