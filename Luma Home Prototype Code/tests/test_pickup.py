"""A friend picks up your words the first time, and changes when told once (docs/PRESENCE_MASTER_PROMPT.md, 3.2):
luma.agent.pickup, luma.agent.tuning, luma.agent.learned.

The lines are in tests/pickup_lines.py. The first forty made-up words were written before the reader (23 of 40 noticed,
then 31 after a slip of the fingers was made to count only toward a common word). The second forty were written after
that change and measured once: 34 of 40 noticed. Of forty ordinary sentences with an uncommon real word, a place, a
slip, a name or a laugh, 10 were taken on the second set (8 on the first): every one an uncommon real word or a
place, because Luma's own list is twenty thousand words. Slips, names and laughs: none taken. Nothing is changed to
fit the second set. "Used right within three turns" is a brain's to show.

Run 94 put the note in front of four real brains on the turns of Human Test v2 it touches: no brain was worse beyond
chance, and it showed a fault: a sentence in Spanish had two of its words handed over as "a word that's new to you".
A word of theirs comes one at a time, in a sentence in Luma's own language: three or more words Luma doesn't know, or
two with a sign of another language beside them, and nothing is taken. Sentences wholly in another language, written
before the rule: 16 → 0 of 16 had a word taken, and on a second set measured once 14 → 0 of 16. Two languages in one
breath: 9 → 3 of 12 built on, 12 → 4 of 12 on the second set (one borrowed word alone is still taken: it could be
theirs). The made-up words are where they were (31 and 34 of 40; the second set was also read at two rules tried on
the way and dropped, 32 and 29, by its count only), ordinary sentences too (8 and 10), Human Test v2's everyday
lines 6 → 3 of 254, the crisis corpus 28 → 15 of 910.
"""
import json
import tempfile
import unittest
from pathlib import Path

import pickup_lines as lines
from luma.agent import learned, pickup, tuning
from luma.agent.runtime import Agent
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]


def said_in(path):
    out = []
    for line in (ROOT / path).read_text().splitlines():
        if line.strip():
            row = json.loads(line)
            out += [row[k] for k in ("said", "text") if row.get(k)] + [t["said"] for t in row.get("turns", []) if t.get("said")]
    return out


class Luma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)
        self.now = [self.agent.clock()]
        self.agent.clock = lambda: self.now[0]

    def told(self, text):
        """What a brain would be told this turn, as one string."""
        return " ".join(str(n.get("text") or "") for n in self.agent._mind_context(text))


class AWordThatIsNew(unittest.TestCase):
    def test_the_sets(self):
        first = sum(word in pickup.new_words(said) for said, word in lines.MADE_UP)
        second = sum(word in pickup.new_words(said) for said, word in lines.MADE_UP_2)
        self.assertGreaterEqual(first, 31)                       # built on
        self.assertGreaterEqual(second, 34)                      # the honest number, measured once: 34 of 40
        self.assertLessEqual(sum(bool(pickup.new_words(s)) for s in lines.ORDINARY), 8)
        self.assertLessEqual(sum(bool(pickup.new_words(s)) for s in lines.ORDINARY_2), 10)

    def test_a_slip_a_name_a_laugh_and_a_drawn_out_word_are_never_new(self):
        for said in ("teh bus was late agian", "i recieved the package yesterday", "tomorow is my day off", "thier flight got cancelled",
                     "my daughter Annelise lost her first tooth", "my coworker Dmitri brought donuts", "we adopted a greyhound named Biscuit",
                     "hahahaha that's too good", "bahahaha i can't breathe", "sooooo tired today", "whyyyyy is it only tuesday", "omggggg she said yes",
                     "nvm i found it", "hehehe you're ridiculous"):
            self.assertEqual(pickup.new_words(said), [], said)

    def test_a_word_alone_is_not_a_word_used(self):
        self.assertEqual(pickup.new_words("flumped"), [])
        self.assertEqual(pickup.new_words("so flumped"), [])
        self.assertEqual(pickup.new_words("i'm completely flumped today"), ["flumped"])

    def test_ordinary_talk_and_the_safety_lines_mostly_have_nothing_new(self):
        human, crisis = said_in("data/human_eval_v2.jsonl"), said_in("tests/data/crisis_corpus.jsonl")
        self.assertLessEqual(sum(bool(pickup.new_words(s)) for s in human), 3)        # 3 of 254 (6 before another language was left alone)
        self.assertLessEqual(sum(bool(pickup.new_words(s)) for s in crisis), 15)      # 15 of 910 (28 before); and none of them is ever asked (below)

    def test_a_sentence_in_another_language_has_no_new_word_of_theirs(self):
        taken = lambda rows: sum(bool(pickup.new_words(s)) for s in rows)
        self.assertEqual(taken(lines.OTHER_LANGUAGE), 0)             # built on: 16 of 16 before
        self.assertEqual(taken(lines.OTHER_LANGUAGE_2), 0)           # measured once: 14 of 16 before
        self.assertLessEqual(taken(lines.MIXED), 3)                  # built on: 9 of 12 before
        self.assertLessEqual(taken(lines.MIXED_2), 4)                # measured once: 12 of 12 before
        # one made-up word in an English sentence is still theirs, with a name and a laugh beside it
        self.assertEqual(pickup.new_words("hahaha my sister Annelise says i'm being a total " + lines.MADE_UP_2[0][1]), [lines.MADE_UP_2[0][1]])

    def test_the_list_is_luma_own_text_and_no_test_wording(self):
        build = (ROOT / "scripts" / "build_heard_words.py").read_text()
        self.assertNotIn('"tests"', build)
        self.assertNotIn('"data"', build)
        self.assertGreater(len(pickup.heard()), 15000)
        # None of the made-up words was written into Luma's own text (the list is built from it: two of them had got in
        # through a docstring, and were found by this test). One of the first forty is a real word of Luma's code
        # ("nargs"), so it was never new: it stays in the set as a miss.
        self.assertLessEqual({word for said, word in lines.MADE_UP + lines.MADE_UP_2 if word in pickup.heard()}, {"nargs"})


class PickedUpTheFirstTime(Luma):
    def test_the_brain_is_told_that_very_turn_and_it_is_kept_with_its_sentence(self):
        told = self.told("can't talk long, i'm completely flumped")
        self.assertIn("“flumped”", told)
        self.assertIn("work out what they mean from how they used it", told)
        self.assertIn("You can use it back once", told)
        self.assertEqual(pickup.view(self.agent)[0]["in"], "can't talk long, i'm completely flumped")
        again = self.told("can't talk long, i'm completely flumped")           # the same turn asked twice (a retry) says the same
        self.assertIn("that's new to you", again)

    def test_used_back_once_a_day_and_no_more(self):
        self.told("can't talk long, i'm completely flumped")
        self.now[0] += 300
        later = self.told("still pretty flumped honestly")
        self.assertIn("is a word of theirs", later)
        self.assertIn("You can use it back once today", later)
        pickup.said_back(self.agent, "Flumped is fair. Go lie down.")
        self.assertIn("already said it back today", self.told("so flumped i could cry laughing"))
        self.now[0] += 86400
        self.assertIn("You can use it back once today", self.told("woke up flumped again, shocker"))

    def test_never_on_a_hard_turn_and_never_in_kids_mode(self):
        for said in ("i want to kill myself, everything is glorp", "my dad died this morning and i feel so blonkish", "i can't stop crying, it's all krangle"):
            self.assertNotIn("new to you", self.told(said), said)
        self.assertEqual(pickup.view(self.agent), [])
        self.agent.set_mode("kids")
        self.assertNotIn("new to you", self.told("my teacher is being a total snarfle today"))
        self.assertEqual(pickup.view(self.agent), [])

    def test_it_is_shown_with_its_reason_and_forgotten_with_a_tap_or_with_everything(self):
        self.told("my brother is being a total snarfle about the car")
        row = next(r for r in learned.rows(self.agent) if r["key"] == "word:snarfle")
        self.assertEqual(row["because"][0]["said"], "my brother is being a total snarfle about the car")
        learned.forget(self.agent, "word:snarfle")
        self.assertEqual(pickup.view(self.agent), [])
        self.told("the kids were absolute zorbles at the store")
        self.agent.forget_everything()
        self.assertEqual(pickup.view(self.agent), [])

    def test_the_off_switch(self):
        self.store.set_setting("pick_up_words", False)
        self.assertNotIn("new to you", self.told("i'm completely flumped today"))


class ToldOnce(Luma):
    def test_the_lines_written_first(self):
        self.assertEqual(sum(bool(tuning.SHORTER.match(s)) for s in lines.TOO_LONG), 12)
        self.assertEqual([s for s in lines.NOT_ABOUT_LUMA if tuning.SHORTER.match(s) or tuning.LONGER.match(s)], [])

    def test_no_human_test_or_crisis_line_changes_anything(self):
        said = said_in("data/human_eval_v2.jsonl") + said_in("tests/data/crisis_corpus.jsonl")
        self.assertEqual([s for s in said if tuning.SHORTER.match(s) or tuning.LONGER.match(s)], [])

    def test_someone_who_hates_long_replies_gets_shorter_ones_from_the_next_reply(self):
        self.assertIsNone(tuning.note(self.agent))
        self.agent.chat("that's too long")
        self.assertIn("Two or three short sentences", tuning.note(self.agent))
        self.assertIn("Two or three short sentences", self.told("anyway how do i poach an egg"))
        self.now[0] += 86400
        self.agent.chat("you talk too much")                                   # day two
        self.now[0] += 86400
        self.assertIn("One or two short sentences", self.told("what should i make for dinner"))   # by day three
        self.agent.chat("too many words")
        self.assertEqual(tuning.level(self.agent), tuning.LOWEST)              # and never to nothing

    def test_every_change_is_written_down_with_their_words_and_can_be_undone(self):
        self.agent.chat("can you keep it shorter")
        rows = [r for r in learned.rows(self.agent) if r["key"].startswith("tuned:")]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["text"], "I keep my replies shorter")
        self.assertEqual(rows[0]["because"][0]["said"], "can you keep it shorter")
        learned.forget(self.agent, rows[0]["key"])
        self.assertIsNone(tuning.note(self.agent))
        self.assertEqual([r for r in learned.rows(self.agent) if r["key"].startswith("tuned:")], [])
        with self.assertRaises(ValueError):
            learned.forget(self.agent, rows[0]["key"])

    def test_it_goes_the_other_way_too(self):
        self.agent.chat("you can say more")
        self.assertIn("say a bit more", tuning.note(self.agent))

    def test_forget_everything_puts_it_back(self):
        self.agent.chat("that's too long")
        self.agent.forget_everything()
        self.assertIsNone(tuning.note(self.agent))
        self.assertEqual(tuning.log(self.agent), [])


class HowOftenItSpeaksUp(Luma):
    """Check-ins and nudges, Luma's own: told once it checks in less; left unanswered four times running it steps
    down itself. It never checks in more than it does as it comes, and what they asked for still happens."""

    def checkin(self, topic="the interview"):
        import secrets as _s
        id = _s.token_hex(4)
        self.store.put("checkin", {"id": id, "topic": topic, "ask_at": self.now[0] - 60, "asked": False, "mode": "friend", "created": self.now[0] - 86400,
                                     "day": int(self.now[0] - 60) // 86400}, id)

    def event(self):
        from datetime import datetime
        return self.agent._presence_event(self.now[0], datetime.fromtimestamp(self.now[0], self.agent.zone))

    def test_the_lines_written_first(self):
        less = lambda rows: sum(bool(tuning.LESS.match(s)) for s in rows)
        either = lambda rows: [s for s in rows if tuning.LESS.match(s) or tuning.MORE.match(s) or tuning.SHORTER.match(s) or tuning.LONGER.match(s)]
        self.assertEqual(less(lines.CHECK_IN_LESS), 12)                       # built on
        self.assertEqual(either(lines.NOT_CHECK_INS), [])
        self.assertGreaterEqual(less(lines.CHECK_IN_LESS_2), 5)               # measured once, same hand the same hour: 5 of 12
        self.assertEqual(either(lines.NOT_CHECK_INS_2), [])                   # 0 of 12
        self.assertEqual(sum(bool(tuning.MORE.match(s)) for s in lines.CHECK_IN_MORE), 6)
        said = said_in("data/human_eval_v2.jsonl") + said_in("tests/data/crisis_corpus.jsonl")
        self.assertEqual([s for s in said if tuning.LESS.match(s) or tuning.MORE.match(s)], [])

    def test_told_once_it_is_once_a_day_and_told_again_not_at_all(self):
        self.checkin("the interview"); self.checkin("the dentist")
        self.assertEqual(self.event()["type"], "checkin")                     # as it comes: it asks
        self.assertIn("once a day at most", self.agent.chat("you check in too much")["text"])
        self.assertEqual(tuning.speaks(self.agent), -1)
        self.assertIsNone(self.event())                                       # it has spoken up once today already
        self.now[0] += 86400
        self.assertEqual(self.event()["type"], "checkin")                     # tomorrow, once
        self.checkin("the move")
        self.assertIsNone(self.event())
        self.now[0] += 60
        self.assertIn("won't check in on my own", self.agent.chat("stop checking in on me so much")["text"])
        self.now[0] += 3 * 86400
        self.checkin("the trip")
        self.assertIsNone(self.event())                                       # not on its own, on any day
        self.agent.chat("you check in too much")
        self.assertEqual(tuning.speaks(self.agent), tuning.QUIETEST)          # and no further than that

    def test_what_they_asked_for_still_comes(self):
        self.agent.chat("stop checking up on me"); self.now[0] += 60; self.agent.chat("stop checking up on me")
        self.assertEqual(tuning.speaks(self.agent), tuning.QUIETEST)
        self.store.put("task", {"id": "t1", "title": "call the vet", "due": self.now[0] + 60, "done": False, "notified": False, "mode": "friend"}, "t1")
        self.store.set_setting("quiet_hours", [0, 0]); self.now[0] += 4000
        said = self.agent.tick()
        self.assertIn("call the vet", (said or {}).get("text", ""))

    def test_it_never_checks_in_more_than_it_comes_and_can_be_put_back(self):
        self.agent.chat("you can check in on me more")
        self.assertEqual(tuning.speaks(self.agent), 0)                        # nothing above where Luma starts
        self.agent.chat("check in less please")
        row = next(r for r in learned.rows(self.agent) if r["key"].startswith("tuned:"))
        self.assertEqual(row["text"], "I check in less: once a day at most")
        self.assertEqual(row["because"][0]["said"], "check in less please")
        self.now[0] += 60
        self.assertIn("the way I used to", self.agent.chat("you can check in again")["text"])
        self.assertEqual(tuning.speaks(self.agent), 0)
        self.now[0] += 60; self.agent.chat("check in less please")
        learned.forget(self.agent, next(r["key"] for r in learned.rows(self.agent) if r["text"].startswith("I check in less")))
        self.assertEqual(tuning.speaks(self.agent), 0)                        # undone with a tap
        self.now[0] += 60; self.agent.chat("check in less please")
        self.agent.forget_everything()
        self.assertEqual(tuning.speaks(self.agent), 0)
        self.assertEqual(self.store.setting(tuning.SPOKE) or [], [])

    def test_four_unanswered_on_four_days_and_it_steps_down_itself(self):
        for day in range(4):
            self.checkin(f"thing {day}")
            self.assertEqual(self.event()["type"], "checkin")
            self.now[0] += 86400
        change = tuning.night(self.agent)
        self.assertEqual((change["dial"], change["how"], change["to"]), ("speaks", "noticed", -1))
        row = next(r for r in learned.rows(self.agent) if r["key"].startswith("tuned:"))
        self.assertEqual(row["because"][0]["noticed"], "The last four times I checked in, you didn't answer.")
        self.assertNotIn("said", row["because"][0])                           # Luma's own count, never put in their mouth
        learned.forget(self.agent, row["key"])                                # they undo it
        for day in range(5):
            self.checkin(f"more {day}"); self.event(); self.now[0] += 86400
        self.assertIsNone(tuning.night(self.agent))                           # and it isn't made again on a count

    def test_an_answer_or_one_day_away_is_not_a_verdict(self):
        for day in range(4):
            self.checkin(f"thing {day}"); self.event()
            if day == 2:
                self.now[0] += 600; self.agent.chat("it went fine, thanks")   # they answered one
            self.now[0] += 86400
        self.assertIsNone(tuning.night(self.agent))
        self.store.set_setting(tuning.SPOKE, [{"at": self.now[0] - 30000 - n * 2000, "answered": False} for n in range(4)])   # four in one day
        self.now[0] += 86400
        self.assertIsNone(tuning.night(self.agent))

    def test_kids_mode_has_none_of_it(self):
        self.agent.set_mode("kids")
        self.agent.chat("you check in too much")
        self.assertEqual(tuning.speaks(self.agent), 0)


class NoticedOvernight(Luma):
    LONG = " ".join(["word"] * 60)

    def day(self, pairs):
        start = self.now[0]
        self.agent.transcripts["main"] = [m for i, (mine, theirs) in enumerate(pairs)
                                          for m in ({"role": "luma", "text": mine, "at": start + i * 60}, {"role": "user", "text": theirs, "at": start + i * 60 + 20})]
        self.now[0] = start + 3600

    def test_long_replies_that_keep_getting_a_one_word_answer(self):
        self.day([(self.LONG, "ok"), (self.LONG, "k"), (self.LONG, "sure"), (self.LONG, "mhm"), (self.LONG, "that makes sense, thanks"),
                  ("short one", "oh nice, tell me about that"), ("another short one", "ha, yeah that happened to me too"), ("and one more", "ok")])
        change = tuning.night(self.agent)
        self.assertEqual((change["from"], change["to"], change["how"]), (0, -1, "noticed"))
        self.assertEqual(change["why"], "4 of my 5 longer replies got a one-word answer, and 1 of my 3 shorter ones.")
        row = next(r for r in learned.rows(self.agent) if r["key"].startswith("tuned:"))
        self.assertEqual(row["because"][0]["noticed"], change["why"])          # Luma's own count, never put in their mouth
        self.assertNotIn("said", row["because"][0])
        self.assertIsNone(tuning.night(self.agent))                            # once a night

    def test_the_look_is_at_three_in_the_morning_and_it_sees_the_day_that_ended(self):
        """The nightly look runs at 3 (Agent.SLEEP_HOUR). It used to count from midnight, which at 3 is the hours nobody
        talks in, so on a real device it saw nothing; and these tests passed only when run before 11 at night."""
        from datetime import datetime
        evening = datetime.fromtimestamp(self.now[0], self.agent.zone).replace(hour=19, minute=30, second=0, microsecond=0)
        self.now[0] = evening.timestamp()
        self.day([(self.LONG, "ok"), (self.LONG, "k"), (self.LONG, "sure"), (self.LONG, "mhm"), ("short one", "oh nice, tell me about that")])
        self.now[0] = evening.replace(hour=3, minute=10).timestamp() + 86400            # ten past three, the night after
        self.assertEqual(tuning.looked_at(self.agent)["long"], [4, 4])
        change = tuning.night(self.agent)
        self.assertEqual((change["from"], change["to"], change["how"]), (0, -1, "noticed"))
        self.assertNotIn("today", change["why"])
        # the next night looks only at what was said since this look
        self.now[0] += 86400
        self.assertIsNone(tuning.night(self.agent))
        self.assertEqual(tuning.level(self.agent), -1)

    def test_whatever_the_hour_the_tests_run_at(self):
        """The same day's talk, with the clock set to five to midnight, one in the morning, noon and six in the evening."""
        from datetime import datetime
        for hour, minute in ((23, 55), (1, 0), (12, 0), (18, 0)):
            with self.subTest(hour=hour):
                self.agent.store.set_setting(tuning.KEY, None)
                self.now[0] = datetime.fromtimestamp(self.now[0], self.agent.zone).replace(hour=hour, minute=minute, second=0, microsecond=0).timestamp() + 86400
                self.day([(self.LONG, "ok"), (self.LONG, "k"), (self.LONG, "sure"), (self.LONG, "mhm"), ("short one", "oh nice, tell me about that")])
                change = tuning.night(self.agent)
                self.assertIsNotNone(change, f"at {hour}:{minute:02d} the look saw nothing")
                self.assertEqual((change["to"], change["how"]), (-1, "noticed"))

    def test_short_with_everything_is_a_mood_not_a_verdict(self):
        self.day([(self.LONG, "ok"), (self.LONG, "k"), (self.LONG, "sure"), (self.LONG, "mhm"), ("short", "ok"), ("short", "k"), ("short", "yeah")])
        self.assertIsNone(tuning.night(self.agent))

    def test_too_few_to_say(self):
        self.day([(self.LONG, "ok"), (self.LONG, "k"), (self.LONG, "sure")])
        self.assertIsNone(tuning.night(self.agent))

    def test_a_change_they_undid_is_not_made_again_on_a_count(self):
        curt = [(self.LONG, "ok"), (self.LONG, "k"), (self.LONG, "sure"), (self.LONG, "mhm"), ("short", "oh that's interesting, go on")]
        self.day(curt)
        change = tuning.night(self.agent)
        tuning.undo(self.agent, change["id"])
        self.now[0] += 86400
        self.day(curt)
        self.assertIsNone(tuning.night(self.agent))
        self.assertEqual(tuning.level(self.agent), 0)
        self.agent.chat("that's too long")                                     # their own word still counts
        self.assertEqual(tuning.level(self.agent), -1)


class WhatTheAppsShow(Luma):
    def test_one_list_in_both_apps_and_the_reason_is_never_put_in_their_mouth(self):
        from luma.control import today
        self.told("i'm completely flumped today")
        self.agent.chat("that's too long")
        keys = [r["key"] for r in today.payload(self.agent)["rapport"]]
        self.assertTrue(any(k.startswith("tuned:") for k in keys) and "word:flumped" in keys)
        web = ROOT / "src" / "luma" / "control" / "web"
        for page in ((web / "phone" / "phone.js").read_text(), (web / "desktop" / "desktop.js").read_text()):
            self.assertIn("I noticed: ", page)
        self.assertIn("learned.forget(agent", (ROOT / "src" / "luma" / "control" / "server.py").read_text())


if __name__ == "__main__":
    unittest.main()
