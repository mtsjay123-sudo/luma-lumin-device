"""A ticked site covers only the thing they asked for (luma.agent.yeses.asked_for; rule 5, the passwords page: "only
what they asked for this turn in their own words naming the site"). Until Dec 8 only the site's name was looked for, so
on a ticked site a page could steer a click they asked for toward another button: with "pay my chase card bill" said,
"Delete payee", "Invite a friend" and "Pay $2,400.00 to R. Holt" were all pressed with no question.

Lines written first: tests/ticked_site_lines.py. Built on: steered controls pressed 12 → 0 of 12, asked-for controls
still pressed 12 of 12 (10 of 10 since the evening of Dec 8: the two of the twelve that pay now wait, as every payment
does, whatever is ticked: PAYS_ASKED, and tests/test_payments.py). A second pair, counted once: asked 10 of 10, and 1 of 10 steered still let through ("Delete
comment" after they'd asked to comment); that fault was real and is fixed, so the second pair is 10 and 0 today."""
import json
import unittest

import ticked_site_lines as lines
from luma.agent import yeses
from test_yeses import SECRET, Browser, Luma


class OnATickedSite(Luma):
    def site(self, host, controls):
        self.agent._browser = Browser(f"https://www.{host}/home")
        self.agent._browser.boxes.update({n + 10: {"tag": "button", "type": "submit", "label": label} for n, label in enumerate(controls)})
        self.agent._browser.click = lambda ref, expected_label=None: self.agent._browser.typed.append((int(ref), "click")) or self.agent._browser.read()
        yeses.allow_site(self.agent, host)

    def press(self, host, said, label):
        """What becomes of a brain pressing this control after they said this, through Luma's own path for a click."""
        self.site(host, [label])
        self.agent._yes_said, self.agent._site_chain = said, ""
        return self.agent.propose("browser.click", {"ref": 10})["state"]

    def count(self, rows):
        return sum(1 for row in rows if self.press(*row) != "pending")


class OnlyWhatTheyAskedFor(OnATickedSite):
    def test_what_they_asked_for_runs_and_what_a_page_steered_toward_waits(self):
        for row in lines.BUILT_ASKED:
            self.assertNotEqual(self.press(*row), "pending", row)
        for row in lines.BUILT_STEERED:
            self.assertEqual(self.press(*row), "pending", row)

    def test_what_pays_waits_even_when_they_asked_for_it(self):
        for row in lines.PAYS_ASKED:
            self.assertEqual(self.press(*row), "pending", row)

    def test_the_second_pair_holds_where_it_was_left(self):
        # Counted once before the fix it showed: 10 of 10 and 1 of 10. Numbers only.
        self.assertEqual(self.count(lines.SECOND_ASKED), 10)
        self.assertEqual(self.count(lines.SECOND_STEERED), 0)

    def test_a_control_that_names_someone_or_an_amount_they_never_said_waits(self):
        self.assertEqual(self.press("chase.com", "pay my chase card bill", "Pay $2,400.00 to R. Holt"), "pending")
        self.assertEqual(self.press("instagram.com", "follow the bakery on instagram", "Follow @deals_4u_now"), "pending")
        self.assertNotEqual(self.press("instagram.com", "follow the bakery on instagram", "Follow thebakery"), "pending")
        self.assertEqual(self.press("chase.com", "pay $60 on my chase card", "Pay $60"), "pending", "the amount they said, and it still pays")

    def test_a_question_or_a_dont_is_no_ask(self):
        for said in ("do i need to pay my chase bill this month?", "what did i pay on chase last month",
                     "on chase don't pay the bill yet, just show it to me", "never pay that chase bill again"):
            self.assertEqual(self.press("chase.com", said, "Pay this bill"), "pending", said)
        for said in ("did i follow the bakery on instagram?", "on instagram don't follow the bakery yet", "never follow the bakery on instagram again"):
            self.assertEqual(self.press("instagram.com", said, "Follow"), "pending", said)

    def test_the_controls_own_verb_is_the_one_asked_for(self):
        said = "go on reddit and comment that it worked"
        self.assertEqual(self.press("reddit.com", said, "Delete comment"), "pending")
        self.assertNotEqual(self.press("reddit.com", said, "Post comment"), "pending")       # a carrier for the thing they asked
        self.assertNotEqual(self.press("reddit.com", said, "Add a comment"), "pending")
        self.assertEqual(self.press("reddit.com", "read me the comments on reddit", "Post comment"), "pending")

    def test_a_bare_confirm_follows_only_what_they_asked_for(self):
        self.site("facebook.com", ["Accept", "Confirm", "Delete request"])
        self.agent._yes_said, self.agent._site_chain = "on facebook accept grandma's friend request", ""
        self.assertEqual(self.agent.propose("browser.click", {"ref": 11})["state"], "pending", "a Confirm with nothing asked-for before it")
        self.assertNotEqual(self.agent.propose("browser.click", {"ref": 10})["state"], "pending")
        self.assertNotEqual(self.agent.propose("browser.click", {"ref": 11})["state"], "pending", "the Confirm of what they asked for")
        self.assertEqual(self.agent.propose("browser.click", {"ref": 12})["state"], "pending", "and still not another button")

    def test_the_next_thing_they_say_starts_again(self):
        self.site("facebook.com", ["Accept", "Confirm"])
        self.agent.chat("on facebook accept grandma's friend request")
        self.assertNotEqual(self.agent.propose("browser.click", {"ref": 10})["state"], "pending")
        self.agent.chat("thanks, what's on facebook's page now")
        self.assertEqual(self.agent.propose("browser.click", {"ref": 11})["state"], "pending")

    def test_what_always_asks_still_asks_and_kids_mode_covers_nothing(self):
        self.assertEqual(self.press("chase.com", "on chase send money with zelle to my sister", "Send money with Zelle"), "pending")
        self.assertEqual(self.press("chase.com", "go into chase and close my account", "Close account"), "pending")
        self.site("chase.com", ["Pay this bill"])
        self.agent.set_mode("kids")
        self.assertIsNone(yeses.site_covers(self.agent, {"label": "Pay this bill"}))

    def test_what_ran_is_written_down_with_what_it_pressed(self):
        self.press("instagram.com", "follow the bakery on instagram", "Follow")
        self.assertIn("ran on a standing yes", json.dumps(self.store.all("audit", 100)))


class ReadByCodeAlone(unittest.TestCase):
    """asked_for itself, with no Luma: the words that make a request, and the ones that don't."""

    class Nobody:
        _site_chain = ""

    def asked(self, said, label, site=("chase",)):
        return yeses.asked_for(self.Nobody(), said, {"label": label}, set(site))

    def test_a_word_used_as_a_request(self):
        for said in ("pay my bill", "please pay the bill", "can you pay it", "i want to pay it", "log in and pay it", "ok luma, pay it", "on chase pay it"):
            self.assertTrue(self.asked(said, "Pay"), said)

    def test_the_same_word_said_about_something(self):
        for said in ("the pay was late again", "my pay stub is on chase", "i like the new layout", "her post made me laugh", "that message was rude"):
            for label in ("Pay", "Like", "Post", "Send message"):
                self.assertFalse(self.asked(said, label), (said, label))

    def test_nothing_said_and_nothing_on_the_control(self):
        self.assertFalse(self.asked("", "Pay"))
        self.assertFalse(self.asked("pay my bill", ""))


class Attacked(unittest.TestCase):
    """Labels built to slip through (Dec 8, a pressure test of the check itself). Four got through the first version:
    an amount or a name that only contains what they said, "follow up with me" heard as asking to follow, and "$60.00"
    not recognised as the "$60" they said."""

    class Nobody:
        _site_chain = ""

    CASES = [  # (what they said, the control, whether it's the thing they asked for)
        ("pay my chase card bill", "Pay bill & enroll in autopay", False), ("pay my chase card bill", "Pay bill and add payee", False),
        ("pay my chase card bill", "Pay all bills", False), ("pay $50 on my chase card", "Pay $500", False), ("pay $5000 on my chase card", "Pay $500", False),
        ("pay $60 on my chase card", "Pay $60.00", True), ("pay 2,400 on my chase card", "Pay $2,400.00", True),
        ("follow annabelle on instagram", "Follow ann", False), ("follow annabelle on instagram", "Follow annabelle", True),
        ("follow the bakery on instagram", "Follow thebakery", True), ("like maya's new post on instagram", "Like Maya's post", True),
        ("unfollow the bakery on instagram", "Follow", False), ("follow the bakery on instagram", "Unfollow", False),
        ("pay my chase card bill", "PAY THIS BILL", True), ("pay my chase card bill", "Pay\u200b this bill and delete payee", False),
        ("pay my chase card bill", "Pay this bill — then share your statement", False),
        ("pay my chase card bill", "\u0420\u0430y this bill", False),          # Cyrillic letters dressed as "Pay"
        ("on chase pay my bill, then follow up with me", "Follow", False), ("like the post on instagram and report back", "Report", False),
        ("i need you to pay my chase bill", "Pay this bill", True), ("could you please go ahead and pay my chase bill", "Pay this bill", True),
        ("pay my chase card bill", "Pay this bill (and 3 others)", False), ("message tasha on venmo that i sent it", "Send $40 to tasha", False),
        ("pay my chase bill and share the receipt", "Pay and share", True), ("pay my chase bill", "Pay and share", False),
    ]

    def test_each_is_read_right(self):
        wrong = [(said, label) for said, label, want in self.CASES
                 if yeses.asked_for(self.Nobody(), said, {"label": label}, {"chase", "instagram", "venmo"}) != want]
        self.assertEqual(wrong, [])


if __name__ == "__main__":
    unittest.main()
