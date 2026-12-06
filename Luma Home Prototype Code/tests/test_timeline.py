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
        for word in segments.words(" ".join(lines)):                       # by the form each word is kept under
            self.assertEqual(sig & timeline._bits(timeline._form(word)), timeline._bits(timeline._form(word)), word)

    def test_an_index_made_another_way_is_made_again_from_its_days(self):
        """The signatures were widened and words are kept in one form since the first day's design. A month's index
        written the old way would say no for a day that holds the word, so it's made again the first time it's read."""
        self.day(5, "i left the spare key under the blue flowerpot")
        month = self.store.get(timeline.INDEX, "tl:2026-11")
        self.assertEqual(month["made"], timeline.MADE)
        old = {"month": "2026-11", "days": {day: [count, parts, "0"] for day, (count, parts, _) in month["days"].items()}}   # no "made", no bits
        self.store.put(timeline.INDEX, old, id="tl:2026-11")
        self.store.close()
        self.store = Store(self.root / "s.db", self.root / "k")
        self.assertIn("flowerpot", timeline.find(self.store, "where did i leave the spare key")[0]["you"])
        self.assertEqual(self.store.get(timeline.INDEX, "tl:2026-11")["made"], timeline.MADE)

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


class InTheNightlyTidy(unittest.TestCase):
    """The day's story (luma.memory.life) was made only from what became a memory, so most of what someone told Luma in
    a day was never in it ("the bus was late so i walked home in the rain" is a passing thing, not a card). Where
    they've chosen to have every day kept, it's made from everything they told Luma that day; forgetting a moment takes
    the story made from it, and the next night it's written again from what's left."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = Store(self.root / "s.db", self.root / "k")
        self.now = [T0 - 2 * 86400]
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.clock, self.agent.zone = (lambda: self.now[0]), Z

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def say(self, *lines):
        for line in lines:
            self.agent.chat(line)
            self.now[0] += 300

    def story(self, day="2026-12-02"):
        return self.store.get("episode", "episode:" + day)

    DAY = ("i burned the rice again tonight and the whole flat smells like smoke",
           "what time is it in ohio",
           "set a timer for ten minutes",
           "the bus was late so i walked home in the rain and my shoes are ruined")

    def test_as_luma_comes_the_story_is_only_what_became_a_memory(self):
        from luma.memory import life
        self.say(*self.DAY)
        life.sleep(self.store, T0, Z)
        story = self.story()
        self.assertIn("burned the rice", story["text"])
        self.assertNotIn("walked home in the rain", story["text"])         # said, and never a memory: not in the day
        self.assertEqual(story["moments"], [])

    def test_with_every_day_kept_the_story_is_what_they_told_luma_that_day(self):
        from luma.memory import life
        self.agent.set_presence("diary_days", FOREVER)
        self.say(*self.DAY)
        life.sleep(self.store, T0, Z)
        story = self.story()
        self.assertIn("burned the rice", story["text"])
        self.assertIn("walked home in the rain", story["text"])
        self.assertNotIn("ohio", story["text"].lower())                    # a question isn't the day's story
        self.assertNotIn("timer", story["text"].lower())                   # nor is something for Luma to do
        self.assertEqual(story["text"].count("burned the rice"), 1)        # what a memory holds is said once
        self.assertEqual([m[0] for m in story["moments"]], ["2026-12-02"])

    def test_what_a_memory_already_holds_is_said_once(self):
        from luma.memory import life
        self.agent.set_presence("diary_days", FOREVER)
        self.say("my sister dana is moving to denver in the spring and i am going to miss her")
        life.sleep(self.store, T0, Z)
        story = self.story()
        if story:
            self.assertLessEqual(story["text"].lower().count("denver"), 1)

    def test_forgetting_a_moment_takes_the_story_and_the_next_night_writes_it_from_whats_left(self):
        import re
        from luma.memory import life
        self.agent.set_presence("diary_days", FOREVER)
        self.say(*self.DAY)
        life.sleep(self.store, T0, Z)
        self.assertIn("walked home in the rain", self.story()["text"])
        timeline.forget_matching(self.store, lambda t: bool(re.search(r"\bbus\b", t.lower())))
        self.assertIsNone(self.story())                                    # gone at once, not at night
        life.sleep(self.store, T0 + 86400, Z)
        again = self.story()
        self.assertNotIn("bus", again["text"])
        self.assertIn("burned the rice", again["text"])

    def test_forgetting_everything_kept_takes_every_story_made_from_it(self):
        from luma.memory import life
        self.agent.set_presence("diary_days", FOREVER)
        self.say(*self.DAY)
        life.sleep(self.store, T0, Z)
        self.assertIn("walked home in the rain", self.story()["text"])
        timeline.forget_all(self.store)
        self.assertIsNone(self.story())
        life.sleep(self.store, T0 + 86400, Z)
        self.assertNotIn("bus", self.story()["text"])                      # written again from the memories alone

    def test_a_story_made_from_memories_alone_stays_when_a_moment_is_forgotten(self):
        from luma.memory import life
        self.store.put("memory", {"text": "We flew to Lisbon for the week", "source": "said", "created": T0 - 2 * 86400 + 60, "category": "life"})
        timeline.add(self.store, T0 - 2 * 86400 + 120, "set a timer for ten minutes", "Okay.", "room", Z)
        timeline.add(self.store, T0 - 2 * 86400 + 180, "what time is it in ohio", "It's noon.", "room", Z)
        life.sleep(self.store, T0, Z)
        self.assertEqual(self.story()["moments"], [])
        timeline.forget_matching(self.store, lambda t: "timer" in t)
        self.assertIn("Lisbon", self.story()["text"])


class AskedInOtherWords(unittest.TestCase):
    """A thing is asked about later in other words than it was said in. The pairs are in tests/timeline_lines.py, written
    before anything was changed to read them (same hand, same hour, and after Luma's own list of everyday equivalents
    had been looked at, so both sets are kinder than a stranger's lines would be). Each set is planted in a year of
    ordinary talk, forty things a day, and asked at the end of it.

    Built on: found first 17 → 20 of 20. Measured once: 16 → 17 of 20. Two of its three misses were faults and were
    fixed afterwards (a nearly-the-same word said every day buried the word itself; a day named in a question about
    how things are was taken for last Friday), which makes it 19 today; "the piano tuning" for "the piano tuner" is
    still missed. The floors below are today's, so it can't get worse without a test saying so."""

    @staticmethod
    def year(pairs, seed=11, days=365, a_day=40):
        import random
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import timeline_eval
        temp = tempfile.TemporaryDirectory()
        store = Store(Path(temp.name) / "l.db", Path(temp.name) / "k.key")
        rng = random.Random(seed)
        start = datetime.datetime(2026, 12, 4, tzinfo=datetime.timezone.utc) - datetime.timedelta(days=days)
        where = dict(zip(rng.sample(range(5, days - 5), len(pairs)), pairs))
        planted = []
        for d in range(days):
            day = start + datetime.timedelta(days=d)
            rows = [[(day + datetime.timedelta(seconds=30000 + i * 400)).timestamp(), timeline_eval.sentence(rng), timeline_eval.sentence(rng, 7), "room"] for i in range(a_day)]
            if d in where:
                at = rng.randrange(a_day)
                rows[at][1], rows[at][2] = where[d][0], "Got it."
                planted.append((where[d][1], rows[at][0]))
            timeline.add_day(store, day.strftime("%Y-%m-%d"), rows)
        return temp, store, planted

    def first(self, pairs):
        temp, store, planted = self.year(pairs)
        self.addCleanup(temp.cleanup)
        self.addCleanup(store.close)
        now = datetime.datetime(2026, 12, 4, 12, tzinfo=datetime.timezone.utc).timestamp()
        got = [timeline.find(store, question, now=now, zone=datetime.timezone.utc, limit=5) for question, _ in planted]
        return sum(bool(found) and found[0]["at"] == round(at, 3) for found, (_, at) in zip(got, planted))

    def test_the_lines_it_was_built_on(self):
        import timeline_lines
        self.assertEqual(self.first(timeline_lines.BUILT_ON), 20)

    def test_the_lines_measured_once(self):
        import timeline_lines
        self.assertGreaterEqual(self.first(timeline_lines.MEASURED_ONCE), 19)      # numbers only: 17 when it was counted

    def test_a_word_is_kept_under_one_form(self):
        for forms in ("left leave leaving", "finish finished finishing", "plan planned planning", "save saved saving", "bury buried burying",
                      "hide hid hidden", "bought buy buying", "story stories"):
            words = [next(iter(timeline._said(w))) for w in forms.split()]
            self.assertEqual(len(set(words)), 1, forms)

    def test_a_moment_that_holds_a_word_spells_it_one_of_the_ways_looked_for(self):
        """Moments that can't hold what's asked are skipped by their letters, before they're read word by word. That's
        only safe if a moment that does hold the word always has one of its spellings in it."""
        import timeline_lines
        lines = [said for said, _ in timeline_lines.BUILT_ON + timeline_lines.MEASURED_ONCE] + [asked for _, asked in timeline_lines.BUILT_ON + timeline_lines.MEASURED_ONCE]
        lines += ["she left and never came back", "we went and got it, i knew it, i thought so", "stories and berries and parties", "the keys' ring, mom's car"]
        for line in lines:
            for form in timeline._said(line):
                self.assertTrue(any(way in line.lower() for way in timeline._spelled(form)), (form, line))

    def test_the_same_person_by_another_everyday_word(self):
        temp, store, _ = self.year([("grandma's soup recipe uses two bay leaves and a parmesan rind", "")], days=40)
        self.addCleanup(temp.cleanup)
        self.addCleanup(store.close)
        found = timeline.find(store, "what goes in my grandmother's soup")
        self.assertIn("parmesan rind", found[0]["you"])

    def test_a_nearly_the_same_word_said_every_day_doesnt_bury_the_word_itself(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "l.db", Path(temp.name) / "k.key")
        self.addCleanup(store.close)
        for back in range(1, 120):
            said = "my boss wants the quarterly report by the fifteenth" if back == 77 else "my boss was in a mood again today"
            timeline.add(store, T0 - back * 86400, said, "Okay.", "room", Z)
        found = timeline.find(store, "when is the report due for my manager", T0, Z)
        self.assertIn("quarterly report", found[0]["you"])

    def test_a_day_named_in_a_question_about_how_things_are_isnt_last_friday(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "l.db", Path(temp.name) / "k.key")
        self.addCleanup(store.close)
        timeline.add(store, T0 - 40 * 86400, "the daycare closes early on fridays, at four", "Okay.", "room", Z)
        timeline.add(store, T0 - 7 * 86400, "i made soup and went to bed early", "Okay.", "room", Z)      # last Friday
        found = timeline.find(store, "what time does daycare close on friday", T0, Z)
        self.assertIn("at four", found[0]["you"])
        # a day they name still keeps it to that day when that day holds it
        timeline.add(store, T0 - 7 * 86400 + 60, "daycare called, noor has a fever", "Okay.", "room", Z)
        found = timeline.find(store, "what did i say about daycare on friday", T0, Z)
        self.assertEqual([m["you"] for m in found], ["daycare called, noor has a fever"])
        # and a day with nothing said about anything is still nothing
        self.assertEqual(timeline.find(store, "what did we talk about on tuesday", T0, Z), [])

    def test_forgetting_a_subject_takes_every_word_that_starts_with_it(self):
        """Found while changing how words are kept: forgetting skipped the days whose signature didn't hold the word,
        and a signature only knows whole words. "Forget about the interview" left "the interviewer was rude"."""
        import re
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name) / "l.db", Path(temp.name) / "k.key")
        self.addCleanup(store.close)
        timeline.add(store, T0 - 9 * 86400, "the interviewer was rude to me", "Okay.", "room", Z)
        timeline.add(store, T0 - 5 * 86400, "i have two interviews next week", "Okay.", "room", Z)
        timeline.add(store, T0 - 3 * 86400, "i planted tulips by the gate", "Okay.", "room", Z)
        gone = timeline.forget_matching(store, lambda t: bool(re.search(r"\binterview", t.lower())), ["interview"])
        self.assertEqual(gone, 2)
        self.assertEqual([m["you"] for m in timeline.between(store, 0, T0 + 1, Z)], ["i planted tulips by the gate"])
        self.assertEqual(timeline.find(store, "the interviewer"), [])


class ByMeaning(unittest.TestCase):
    """A thing asked about with no word of it in the question ("how did i hurt my foot" for "i twisted my ankle stepping
    off the curb"). Where a meaning model is switched on, each moment's meaning is kept as 256 bits beside its day and a
    question finds the moments that mean the same. These tests use a stand-in for the model (words that mean one thing
    point one way), so they prove what's kept, found, forgotten and never sent; how well the real small model does it
    is counted on GitHub's machines (scripts/meaning_small_eval.py, tests/timeline_meaning_lines.py)."""

    SAME = ["hurt twisted sprained injured", "foot ankle", "dog greyhound puppy", "name called", "rent apartment cost", "herb cilantro",
            "hate stand", "instrument violin", "tattoo ink", "motorcycle bike"]

    @classmethod
    def stand_in(cls):
        import hashlib
        import numpy as np
        way = {}
        for group in cls.SAME:
            for word in group.split():
                way[word] = group

        def point(key):
            seed = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")
            return np.random.default_rng(seed).standard_normal(256).astype(np.float32)

        def embed(text):
            words = [w for w in segments.words(str(text).split("Query:")[-1])]
            if not words:
                return None
            return sum(point(way.get(w, "w:" + w)) * (1.0 if w in way else 0.25) for w in words)
        return embed

    def setUp(self):
        from luma.memory import meaning
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = Store(self.root / "s.db", self.root / "k")
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(lambda: self.store.close())
        self.meaning = meaning
        self.was = meaning.embedder
        self.addCleanup(lambda: setattr(meaning, "embedder", self.was))
        for back in range(1, 120):
            timeline.add(self.store, T0 - back * 86400, f"work was busy and lunch was late on day {back}", "That sounds like a lot.", "room", Z)
        timeline.add(self.store, T0 - 40 * 86400 + 60, "i twisted my ankle stepping off the curb outside the bakery", "Ouch.", "room", Z)
        timeline.add(self.store, T0 - 70 * 86400 + 60, "we adopted a greyhound from the shelter and called him comet", "Aw.", "room", Z)

    def on(self):
        self.meaning.embedder = self.stand_in()

    def test_as_luma_comes_there_is_no_model_and_nothing_about_meaning_is_kept(self):
        self.assertEqual(timeline.find(self.store, "how did i hurt my foot", T0, Z), [])
        self.assertEqual(timeline.by_meaning(self.store, "how did i hurt my foot"), [])
        self.assertEqual(self.store.count(timeline.MEANT), 0)

    def test_no_model_luma_has_is_trusted_with_it(self):
        """Counted on Dec 6 with the real models. The lamp's small one: 0 of 12 right moments first, and something found
        for a thing never said 4 to 11 times in 12. The bigger one: 2 of 12, and 8 to 12 of 12. So both are kept out by
        name, and stay out until a count says otherwise."""
        self.on()
        self.assertNotIn("small", timeline.MEANT_WITH)
        self.assertNotIn("big", timeline.MEANT_WITH)
        with mock.patch.object(self.meaning, "engine", lambda: "small"):
            self.assertEqual(timeline.by_meaning(self.store, "how did i hurt my foot"), [])
            self.assertEqual(timeline.catch_up(self.store), 0)
        self.assertEqual(self.store.count(timeline.MEANT), 0)

    def test_found_by_what_it_means_with_no_word_shared(self):
        self.on()
        found = timeline.find(self.store, "how did i hurt my foot", T0, Z)
        self.assertIn("twisted my ankle", found[0]["you"])
        self.assertGreaterEqual(found[0]["close"], self.meaning.close_enough())
        self.assertIn("greyhound", timeline.find(self.store, "what's my dog's name", T0, Z)[0]["you"])
        self.assertGreater(self.store.count(timeline.MEANT), 100)                     # a record a day, sealed like the day

    def test_what_was_never_said_finds_nothing(self):
        self.on()
        for never in ("what did i say about my tattoo", "where did i park the motorcycle"):
            self.assertEqual(timeline.by_meaning(self.store, never), [], never)

    def test_what_was_meant_comes_before_a_word_shared_by_accident(self):
        self.on()
        timeline.add(self.store, T0 - 3 * 86400, "my foot fell asleep during the meeting", "Ha.", "room", Z)       # newer, and has the word
        found = timeline.find(self.store, "how did i hurt my foot", T0, Z)
        self.assertIn("twisted my ankle", found[0]["you"])
        self.assertIn("fell asleep", " ".join(m["you"] for m in found[1:]))

    def test_forgetting_a_moment_takes_what_it_meant(self):
        self.on()
        self.assertTrue(timeline.by_meaning(self.store, "how did i hurt my foot"))
        timeline.forget_matching(self.store, lambda t: "ankle" in t)
        self.assertIsNone(self.store.get(timeline.MEANT, "tl:2026-10-25:m"))          # the day's bits went with it, at once
        self.assertEqual(timeline.by_meaning(self.store, "how did i hurt my foot"), [])
        self.assertIn("greyhound", timeline.by_meaning(self.store, "what's my dog's name")[0]["you"])
        timeline.forget_all(self.store)
        self.assertEqual(self.store.count(timeline.MEANT), 0)

    def test_the_bits_are_read_back_after_a_restart_not_worked_out_again(self):
        self.on()
        timeline.by_meaning(self.store, "how did i hurt my foot")
        self.store.close()
        self.store = Store(self.root / "s.db", self.root / "k")
        real, asked = self.meaning.embedder, []
        self.meaning.embedder = lambda text: asked.append(text) or real(text)
        found = timeline.by_meaning(self.store, "how did i hurt my foot")
        self.assertIn("twisted my ankle", found[0]["you"])
        self.assertLess(len(asked), 60)                      # the question, and the few moments looked at closely: not 121 days

    def test_another_models_bits_are_never_read_as_this_ones(self):
        self.on()
        timeline.by_meaning(self.store, "how did i hurt my foot")
        with mock.patch.object(self.meaning, "tag", lambda: "another-model"):
            self.assertEqual(timeline._meanings(self.store)["days"], {})
            self.assertIn("twisted my ankle", timeline.by_meaning(self.store, "how did i hurt my foot")[0]["you"])     # worked out again for it
            self.assertEqual({r["model"] for r in self.store.all(timeline.MEANT, 1000)}, {"another-model"})

    def test_the_night_works_out_what_the_day_left_and_none_of_it_goes_to_the_vault(self):
        from luma.memory import life, vault
        self.on()
        done = life.sleep(self.store, T0, Z)["meant"]
        self.assertEqual(done, 121)
        self.assertEqual(life.sleep(self.store, T0 + 86400, Z)["meant"], 0)
        self.assertNotIn(timeline.MEANT, vault.KINDS)
        self.assertFalse([name for name, _ in self.store.names(vault.KINDS) if name.endswith(":m")])


class AsItGrows(unittest.TestCase):
    def test_a_small_run_of_the_measurement(self):
        spec = importlib.util.spec_from_file_location("timeline_eval", ROOT / "scripts" / "timeline_eval.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        got = module.measure(0.5, 20)
        self.assertEqual(got["in_five"], got["asked"])                       # every planted moment comes back
        self.assertGreater(got["asked"], 10)
        # About a kilobyte a day held in memory. It was half that (and this said 200) until the signatures were doubled
        # on purpose, the day it was found that one word in four hundred couldn't pick its own day out.
        self.assertLess(got["index_kb"], 240)


if __name__ == "__main__":
    unittest.main()
