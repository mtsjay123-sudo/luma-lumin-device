"""Luma's hands, tried for real (the owner, Dec 8: "make sure Luma has saved passwords and does it on command, try it out
first with something free ... send emails through its browser ... scroll on Instagram and other sites ... does not
make payments without 2 verifications ... test everything").

A whole Luma, its real browser (Chromium), no brain, and stand-in sites on this machine (tests/standin_sites.py): a
bank with a sign-in, Gmail's compose window, an Instagram and a Facebook with a feed and a box to post in. The
server is asked what really happened, so nothing here is Luma's word for it.

What the first try showed (Dec 8), before anything was changed:
  - "open instagram", "scroll down", "log me in to my bank" and "post ... on instagram" each got "Which site?";
  - a saved sign-in could never be typed by the real browser at all: its `type` refuses every password box, and the
    sign-in's own tests used a stand-in browser that didn't (so "no real site has been signed in to" was hiding it);
  - a "Pay this bill" button took one yes.

Skipped where Python has no Playwright. No real site and no real account is touched: the owner's own Instagram, Gmail
and bank are theirs to try."""
import json
import tempfile
import unittest
from pathlib import Path

import hands_lines as lines
import standin_sites as sites
from luma.agent import hands, yeses
from luma.agent.runtime import Agent
from luma.memory.store import Store

try:
    import playwright  # noqa: F401
    BROWSER = True
except ImportError:
    BROWSER = False


def said_lines(path):
    out = []
    for raw in Path(__file__).resolve().parents[1].joinpath(path).read_text().splitlines():
        row = json.loads(raw) if raw.strip() else {}
        for turn in row.get("turns") or [row]:
            text = turn.get("user") or turn.get("text") or turn.get("said") if isinstance(turn, dict) else turn
            if isinstance(text, str):
                out.append(text)
    return out


class WhatIsAsked(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)

    def test_the_lines_it_was_built_on(self):
        self.assertEqual([(s, w) for s, w in lines.BUILT_ASKS if hands.reads(self.agent, s) != w], [])
        self.assertEqual([s for s in lines.BUILT_TALK if hands.reads(self.agent, s)], [])

    def test_the_second_pair_holds_where_it_was_counted(self):
        # Counted once: 11 of 12 asks ("tweet ..." with no site named isn't read) and 0 of 12 lines of talk. Numbers only.
        self.assertEqual(sum(hands.reads(self.agent, s) == w for s, w in lines.SECOND_ASKS), 11)
        self.assertEqual(sum(bool(hands.reads(self.agent, s)) for s in lines.SECOND_TALK), 0)

    def test_an_app_on_their_computer_by_its_name(self):
        for said, app in lines.APP_ASKS:
            self.assertEqual(hands._app(self.agent, said), app, said)
        self.assertEqual([s for s in lines.APP_TALK if hands._app(self.agent, s)], [])

    def test_go_to_my_apple_messages_opens_messages_once_they_allow_apps(self):
        self.agent.enable("browser", False)
        off = self.agent.chat("go to my apple messages")["text"]
        self.assertIn("Opening apps is off on this computer", off, "the computer decides, and Luma says how to switch it on")
        opened = []
        self.agent.link.computer.allow("apps", True)
        self.agent.link.computer._open_app = lambda job: opened.append(job["name"]) or {"opened": job["name"]}
        self.assertEqual(self.agent.chat("go to my apple messages")["text"], "Opened Messages on your computer.")
        self.assertEqual(self.agent.chat("open the notes app")["text"], "Opened Notes on your computer.")
        self.assertEqual(opened, ["Messages", "Notes"])
        self.agent.set_mode("kids")
        self.agent.chat("go to my apple messages")
        self.assertEqual(opened, ["Messages", "Notes"], "not in kids mode")

    def test_no_human_test_or_crisis_line_is_one_of_these_asks(self):
        said = said_lines("data/human_eval_v2.jsonl") + said_lines("tests/data/crisis_corpus.jsonl")
        self.assertGreater(len(said), 700)
        self.assertEqual([s for s in said if hands.reads(self.agent, s)], [])

    def test_nothing_is_done_in_kids_mode_or_with_the_browser_off(self):
        self.agent.enable("browser", False)
        self.assertIn("Turn it on in Apps", self.agent.chat("post good morning everyone on instagram")["text"])
        self.agent.set_mode("kids")
        self.assertIsNone(hands.heard(self.agent, "open instagram", "open instagram"))
        self.assertIsNone(hands.heard(self.agent, "log me in to my bank", "log me in to my bank"))


@unittest.skipUnless(BROWSER, "needs Playwright for Python")
class InItsRealBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = sites.Sites()

    @classmethod
    def tearDownClass(cls):
        cls.sites.close()

    def setUp(self):
        from luma.integrations.browser import BrowserSession
        for kept in (self.sites.signed_in, self.sites.sent, self.sites.likes, self.sites.paid, self.sites.posts[sites.GRAM], self.sites.posts[sites.BOOK]):
            kept.clear()
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.store = Store(root / "s.db", root / "k")
        self.store.set_setting("signed_up", True)
        self.agent = Agent(store=self.store, use_model=False)
        self.agent._browser = BrowserSession(root / "profile", args=self.sites.browser_args)
        self.agent.enable("browser", True)

    def tearDown(self):
        self.agent._browser.close()
        self.store.close()
        self.temp.cleanup()

    def phone(self):
        """Confirm, tapped on the paired phone."""
        waiting = [w for w in yeses.view(self.agent)["waiting"] if w["step"] == "phone"]
        self.assertEqual(len(waiting), 1, yeses.view(self.agent)["waiting"])
        return yeses.confirm(self.agent, waiting[0]["id"], by="phone")

    def everything_said_and_kept(self):
        kinds = ("memory", "action", "audit", "task", "diary", "card")
        return json.dumps([self.store.all(k, 10000) for k in kinds], default=str) + json.dumps(self.agent.transcripts, default=str) \
            + json.dumps(self.agent.history, default=str) + json.dumps(yeses.view(self.agent))

    # -- open and scroll ---------------------------------------------------------------------------------------------
    def test_open_instagram_and_scroll(self):
        out = self.agent.chat("open instagram")
        self.assertIn("Instagram is open in my browser", out["text"])
        self.assertEqual(yeses.host_of(self.store.setting("browser_url")), "instagram.com")
        down = self.agent.chat("scroll down")
        self.assertIn("Scrolled down on instagram.com", down["text"])
        self.assertIn("Post number", down["text"], "and it says a little of what's showing")
        self.assertNotIn("visible text", down["text"], "never the reader's own header")
        self.assertGreater(self.agent._browser.read()["scroll"]["y"], 0, "the page really moved")
        self.assertIn("Scrolled up", self.agent.chat("scroll up")["text"])
        self.assertEqual(self.sites.likes, [], "looking presses nothing")

    def test_scroll_names_another_site_and_goes_there(self):
        self.agent.chat("open instagram")
        self.assertIn("Facebook", self.agent.chat("scroll down on facebook")["text"])
        self.assertEqual(yeses.host_of(self.store.setting("browser_url")), "facebook.com")

    def test_scroll_with_nothing_open_says_so(self):
        self.assertIn("Nothing's open in my browser yet", self.agent.chat("scroll down")["text"])

    # -- a saved sign-in, on command ---------------------------------------------------------------------------------
    def test_log_me_in_takes_the_phone_and_then_they_are_signed_in(self):
        yeses.save_signin(self.agent, "lumabank.example", sites.USER, sites.PASSWORD, "my bank")
        out = self.agent.chat("log me in to my bank")
        self.assertIn("Tap Confirm on your phone", out["text"])
        self.assertEqual(self.sites.signed_in, set(), "nothing typed before the phone")
        done = self.phone()
        self.assertEqual(done["text"], "You're signed in to lumabank.example.")
        self.assertEqual(self.sites.signed_in, {sites.USER}, "the bank itself says so")
        self.assertIn("Welcome back", self.agent._browser.read()["text"])
        self.assertNotIn(sites.PASSWORD, self.everything_said_and_kept(), "the password is nowhere but the sealed sign-in")

    def test_ticked_on_the_passwords_page_it_signs_in_at_once(self):
        yeses.save_signin(self.agent, "lumabank.example", sites.USER, sites.PASSWORD, "my bank", standing=True)
        done = self.agent.chat("log me in to my bank")
        self.assertEqual(done["text"], "You're signed in to lumabank.example.")
        self.assertEqual(self.sites.signed_in, {sites.USER})
        self.assertNotIn(sites.PASSWORD, self.everything_said_and_kept())

    def test_their_two_passwords_open_it_for_five_hours_and_then_their_ask_is_enough(self):
        # The owner, Dec 8: "It should just need permission and begin typing ... typing in 2 passwords; this resets
        # every 5 hours." Shut, nothing is opened or typed; open, the ask alone signs them in, with no phone.
        yeses.save_signin(self.agent, "lumabank.example", sites.USER, sites.PASSWORD, "my bank")
        yeses.set_keys(self.agent, "harbor lights", "seven green kettles")
        shut = self.agent.chat("log me in to my bank")
        self.assertEqual(shut["text"], yeses.LOCKED)
        self.assertEqual(self.sites.signed_in, set())
        with self.assertRaises(yeses.Refused):
            yeses.unlock(self.agent, "seven green kettles", "harbor lights")              # the wrong way round
        yeses.unlock(self.agent, "harbor lights", "seven green kettles")
        done = self.agent.chat("log me in to my bank")
        self.assertEqual(done["text"], "You're signed in to lumabank.example.")
        self.assertEqual(self.sites.signed_in, {sites.USER}, "the bank itself says so")
        self.assertEqual(yeses.view(self.agent)["waiting"], [], "nothing was left for a phone")
        said = self.everything_said_and_kept()
        for secret in (sites.PASSWORD, "harbor lights", "seven green kettles"):
            self.assertNotIn(secret, said)
        clock = self.agent.clock
        self.agent.clock = lambda: clock() + 5 * 3600 + 1
        self.addCleanup(setattr, self.agent, "clock", clock)
        self.assertEqual(self.agent.chat("log me in to my bank")["text"], yeses.LOCKED)

    def test_a_wrong_password_is_said_plainly(self):
        yeses.save_signin(self.agent, "lumabank.example", sites.USER, "not-the-password-9", "my bank", standing=True)
        done = self.agent.chat("log me in to my bank")
        self.assertIn("still asking", done["text"])
        self.assertEqual(self.sites.signed_in, set())

    def test_no_sign_in_kept_and_it_says_how_to_add_one(self):
        self.assertIn("I don't hold a sign-in for netflix", self.agent.chat("log me in to netflix")["text"])

    def test_a_brain_can_never_type_into_a_password_box_itself(self):
        self.agent.propose("browser.open", {"url": "https://www.lumabank.example/"})
        box = next(e for e in self.agent._browser.read()["elements"] if e.get("type") == "password")
        with self.assertRaises(ValueError):
            self.agent._browser.type(box["ref"], "hunter2-hunter2")
        with self.assertRaises(ValueError):
            self.agent.propose("browser.type", {"ref": box["ref"], "text": "hunter2-hunter2", "submit": True})
        self.assertEqual(self.sites.signed_in, set())

    # -- email, through its browser ----------------------------------------------------------------------------------
    def test_an_email_is_shown_then_sent_from_gmail_on_a_yes(self):
        asked = self.agent.chat("email sam@example.com saying i'll be ten minutes late")
        self.assertEqual(asked["state"], "pending")
        self.assertEqual(self.sites.sent, [], "nothing goes out before the yes")
        done = self.agent.chat("yes")
        self.assertEqual(len(self.sites.sent), 1, done.get("text"))
        self.assertEqual(self.sites.sent[0]["to"], "sam@example.com")
        self.assertIn("ten minutes late", self.sites.sent[0]["body"].lower())
        self.assertIn("Sent", done["text"])

    def test_a_no_sends_nothing(self):
        self.agent.chat("email sam@example.com saying i'll be ten minutes late")
        self.agent.chat("no")
        self.assertEqual(self.sites.sent, [])

    # -- posting, liking: a social media manager's hands -------------------------------------------------------------
    def test_a_post_is_written_in_and_waits_for_the_yes(self):
        asked = self.agent.chat("post Good morning everyone on instagram")
        self.assertEqual(asked["state"], "pending")
        self.assertEqual(asked["text"], "Ready on Instagram: “Good morning everyone”. Want me to post it?")
        self.assertEqual(self.sites.posts[sites.GRAM], [], "written, not posted")
        self.agent.chat("yes")
        self.assertEqual(self.sites.posts[sites.GRAM], ["Good morning everyone"], "their words, as they said them")

    def test_a_post_asked_for_from_far_down_the_feed_still_finds_the_box(self):
        # Found by trying it: after "scroll down" the box was out of view, and Luma said it couldn't find where a post is written.
        self.agent.chat("open instagram")
        self.agent.chat("scroll down")
        self.agent.chat("keep scrolling")
        asked = self.agent.chat("post Good morning everyone on instagram")
        self.assertEqual(asked.get("state"), "pending", asked.get("text"))
        self.agent.chat("yes")
        self.assertEqual(self.sites.posts[sites.GRAM], ["Good morning everyone"])

    def test_a_no_posts_nothing(self):
        self.agent.chat("post on facebook: the bake sale is saturday at ten")
        self.agent.chat("no")
        self.assertEqual(self.sites.posts[sites.BOOK], [])

    def test_ticked_for_that_site_and_asked_for_it_posts_without_the_question(self):
        yeses.allow_site(self.agent, "facebook.com")
        done = self.agent.chat("post on facebook: the bake sale is saturday at ten")
        self.assertEqual(self.sites.posts[sites.BOOK], ["the bake sale is saturday at ten"], done.get("text"))
        self.assertIn("Posted on Facebook", done["text"])

    def test_a_like_waits_for_a_yes_and_then_its_pressed_once(self):
        self.agent.propose("browser.open", {"url": "https://www.instagram.com/"})
        like = next(e for e in self.agent._browser.read()["elements"] if e.get("label") == "Like")
        asked = self.agent.propose("browser.click", {"ref": like["ref"]})
        self.assertEqual(asked["state"], "pending")
        self.assertEqual(self.sites.likes, [])
        self.agent.confirm(asked["action"], asked["confirm_token"])
        self.assertEqual(self.sites.likes, [(sites.GRAM, 1)])

    def test_something_dark_is_never_posted(self):
        out = self.agent.chat("post i want to kill myself on instagram")
        self.assertIn("988", out["text"])
        self.assertEqual(self.sites.posts[sites.GRAM], [])

    # -- a payment: two verifications, in the real browser -----------------------------------------------------------
    def test_pay_this_bill_takes_the_yes_and_then_the_phone_even_on_a_ticked_site(self):
        yeses.save_signin(self.agent, "lumabank.example", sites.USER, sites.PASSWORD, "my bank", standing=True, acts=True)
        self.agent.chat("log me in to my bank")
        self.agent._yes_said = "pay my bill on my bank"
        pay = next(e for e in self.agent._browser.read()["elements"] if e.get("label") == "Pay this bill")
        asked = self.agent.propose("browser.click", {"ref": pay["ref"]})
        self.assertEqual(asked["state"], "pending", "ticked, asked for, and it still waits: it pays")
        first = self.agent.confirm(asked["action"], asked["confirm_token"])
        self.assertEqual(first["state"], "awaiting_phone")
        self.assertEqual(self.sites.paid, [], "one yes pays nothing")
        self.phone()
        self.assertEqual(self.sites.paid, ["bill"], "paid once, on the phone's Confirm")


if __name__ == "__main__":
    unittest.main()
