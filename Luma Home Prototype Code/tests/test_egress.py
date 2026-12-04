"""What leaves the home (scripts/egress_check.py): every connection Luma tries to make is recorded and refused.

With its settings as they come, an ordinary conversation and a day of Luma's own background work reach for nothing
outside this machine. This covers the conversation path, the background tick and the scheduled helpers; the lamp's whole
service still gets a day with a packet capture before anyone says "nothing leaves"."""
import sys
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import egress_check  # noqa: E402


class TheWatch(unittest.TestCase):
    def test_it_sees_and_refuses_a_real_attempt(self):
        with egress_check.Watch() as watch:
            with self.assertRaises(Exception):
                # A fresh opener: urlopen keeps the first one it built, and an earlier test may have built it with a proxy.
                urllib.request.build_opener().open("https://example.com", timeout=3)
            self.assertEqual(watch.take(), ["example.com:443"])

    def test_this_machine_is_not_outside(self):
        with egress_check.Watch() as watch:
            watch._note("127.0.0.1", 8080)
            watch._note("localhost", 80)
            self.assertEqual(watch.take(), [])


class ADay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = egress_check.run()

    def test_talking_reaches_for_nothing(self):
        self.assertEqual(self.out["talk"], [])

    def test_a_day_of_background_work_reaches_for_nothing(self):
        self.assertEqual(self.out["background"], [])


class EachSwitchAlone(unittest.TestCase):
    """docs/GAME_PLAN.md, E4: "each switch turned on alone opens only its own host". Not covered here: the browser
    inside Luma (its tools aren't installed where the tests run) and the news feeds."""

    @classmethod
    def setUpClass(cls):
        cls.out = egress_check.alone()

    def test_each_one_reaches_only_its_own_host(self):
        self.assertEqual(self.out["leaks"], {})
        for name, hosts in self.out["alone"].items():
            self.assertTrue(hosts, name + " reached for nothing, so this proved nothing")     # each really did try

    def test_the_ones_that_can_be_tried_here_were_tried(self):
        tried = set(self.out["alone"])
        for name in ("weather (the web switch, as it comes)", "a coin's price (the web switch)", "a share's price (the web switch)",
                     "the radio (Music)", "the house (Home)"):
            self.assertIn(name, tried)

    def test_with_everything_off_asking_reaches_nothing(self):
        self.assertEqual(self.out["everything_off"], [])


class WhatTheAppSchedules(unittest.TestCase):
    """Found on Dec 4, while checking that the memory vault left the count at 0: the count was 0 because the check's Luma
    was never given what the app gives a real one when it starts (helpers.ensure_system, in control/server.py). One of
    those is a reader that fetched the news every fifteen minutes, with nobody asking and no switch that stopped it, the
    web switch included. Given it, a day of background work reached for 17 hosts. Reading ahead is now off until the
    owner switches it on (news_ahead), and never with the web switch off; asked for the news, Luma still reads it then."""

    def luma(self):
        import human_eval
        s = human_eval.Session(lambda *a, **k: {"type": "reply", "text": "Okay."})
        self.addCleanup(s.close)
        s.agent.helpers.ensure_system()
        return s

    def read_ahead(self, s):
        reader = next(r for r in s.agent.store.all("helper", 60) if r.get("kind") == "news")
        s.agent.helpers.run(reader["id"])

    def test_the_days_background_work_is_the_apps_own(self):
        out = egress_check.run()
        self.assertIn("news", out["helpers"])                      # the check's Luma has what the app schedules
        self.assertEqual(out["background"], [])
        self.assertEqual(out["talk"], [])

    def test_as_luma_comes_the_news_isnt_read_ahead(self):
        with egress_check.Watch() as watch:
            s = self.luma()
            watch.take()
            self.read_ahead(s)
            self.assertEqual(watch.take(), [])

    def test_what_luma_says_about_it_is_true_either_way(self):
        """The phone's make-room sheet said "I read them again on my own every 15 minutes" of a Luma that no longer does."""
        from luma.agent import memory_folder
        s = self.luma()
        s.agent.store.set_setting("news", {"fetched": s.agent.clock(), "items": [{"title": "A made-up headline", "source": "Nowhere", "url": "https://example.com"}], "failed": []})
        said = lambda: next(o["detail"] for o in memory_folder.space(s.agent)["options"] if o["key"] == "news")
        self.assertEqual(said(), "I read them again when you ask for the news.")
        s.agent.store.set_setting("news_ahead", True)
        self.assertEqual(said(), "I read them again on my own every 15 minutes.")

    def test_switched_on_it_reads_and_only_the_news(self):
        with egress_check.Watch() as watch:
            s = self.luma()
            s.agent.store.set_setting("news_ahead", True)
            watch.take()
            self.read_ahead(s)
            reached = {h.split(":")[0] for h in watch.take()}
        self.assertTrue(reached)                                   # it really did try
        self.assertEqual(sorted(h for h in reached if not h.endswith(egress_check.news_hosts())), [])

    def test_with_the_web_switch_off_nothing_is_read_ahead_even_switched_on(self):
        with egress_check.Watch() as watch:
            s = self.luma()
            s.agent.store.set_setting("news_ahead", True)
            s.agent.enable("web_search", False)
            watch.take()
            self.read_ahead(s)
            self.assertEqual(watch.take(), [])

    def test_never_in_kids_mode(self):
        with egress_check.Watch() as watch:
            s = self.luma()
            s.agent.store.set_setting("news_ahead", True)
            s.agent.set_mode("kids")
            watch.take()
            self.read_ahead(s)
            self.assertEqual(watch.take(), [])


if __name__ == "__main__":
    unittest.main()
