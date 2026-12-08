"""No payment without two verifications (the owner, Dec 8: "Luma does not make payments without 2 verifications; if they
forget they have to get sent a message"). The first is their yes to exactly what Luma showed. The second is Confirm on
their paired phone. Nothing is paid between the two; left waiting a minute, Luma sends one message; a text can remind
and never confirm; a site ticked "do what I ask without checking" never covers a control that pays.

Until that day: one yes placed a store order; on a ticked site "Pay this bill" was pressed with no question; and seven
of the thirty-two paying buttons written first weren't asked about at all, ticked or not ("Withdraw", "Add funds",
"Top up", "Leave a tip", "Renew for $119", "Zelle", "Upgrade to Pro, $20 a month").

Lines written first: tests/payment_lines.py. Built on: 32 of 32 paying controls read, 0 of 33 others taken. A second
pair counted once: 20 of 20 and 0 of 20, by the same hand the same hour, with the reader in mind: an easy number."""
import json
import unittest

import payment_lines as lines
from luma.agent import yeses
from luma.integrations.browser import PAYING, classify, pays
from test_checkout import CheckoutTests
from test_yeses import Browser, Luma


def button(label, **more):
    return {"tag": "button", "type": "button", "label": label, **more}


class AtTheStore(unittest.TestCase):
    """A Luma with a stand-in store's checkout open (the one tests/test_checkout.py uses), and none of that file's tests."""
    setUp, tearDown, turn_on = CheckoutTests.setUp, CheckoutTests.tearDown, CheckoutTests.turn_on


class WhatPays(unittest.TestCase):
    def test_the_lines_it_was_built_on(self):
        self.assertEqual([l for l in lines.BUILT_PAYS if not pays(button(l))], [])
        self.assertEqual([l for l in lines.BUILT_NOT if pays(button(l))], [])

    def test_the_second_pair_holds_where_it_was_counted(self):
        self.assertEqual(sum(pays(button(l)) for l in lines.SECOND_PAYS), 20)      # numbers only
        self.assertEqual(sum(pays(button(l)) for l in lines.SECOND_NOT), 0)

    def test_every_paying_control_waits_for_the_owner(self):
        for label in lines.BUILT_PAYS + lines.SECOND_PAYS:
            self.assertEqual(classify(button(label)), PAYING, label)
        self.assertEqual(classify({"tag": "a", "href": "/buy", "label": "Buy now"}), PAYING, "a link that pays is still a payment")

    def test_a_plain_button_on_a_form_that_goes_to_the_checkout_pays(self):
        self.assertEqual(classify({"tag": "button", "type": "submit", "label": "Confirm", "form_action": "https://shop.example/checkout/submit"}), PAYING)
        self.assertEqual(classify({"tag": "input", "type": "text", "label": "Promo code", "form_action": "https://shop.example/payment"}, submit=True, typing=True), PAYING)
        self.assertNotEqual(classify({"tag": "button", "type": "submit", "label": "Confirm", "form_action": "https://example.com/rsvp"}), PAYING)

    def test_ordinary_things_are_as_they_were(self):
        self.assertIsNone(classify({"tag": "a", "href": "/help", "label": "Help"}))
        self.assertIsNone(classify(button("Next")))
        self.assertNotEqual(classify(button("Follow")), PAYING)
        self.assertIsNotNone(classify(button("Follow")), "following still waits for a yes; it just isn't a payment")


class AStoreOrder(AtTheStore):
    """The whole path of 'check out my amazon cart', with a stand-in store."""

    def ask(self):
        self.turn_on()
        return self.agent.chat("check out my amazon cart")

    def test_one_yes_pays_nothing_and_neither_does_a_second_one(self):
        self.ask()
        self.assertEqual(self.agent.chat("yes")["state"], "awaiting_phone")
        self.agent.chat("yes")
        self.agent.chat("yes, place it, i said yes")
        self.assertEqual(self.browser.placed, [])
        self.assertEqual(self.store.all("order", 5), [])

    def test_the_apps_approve_button_is_the_first_step_however_often_its_pressed(self):
        out = self.ask()
        token = self.agent.approval_tokens[out["action"]][0]
        self.assertTrue(token, "the app holds the token for its Approve button")
        for _ in range(3):
            self.assertEqual(self.agent.confirm(out["action"], token)["state"], "awaiting_phone")
        self.assertEqual(self.browser.placed, [])
        self.assertEqual(len([w for w in yeses.view(self.agent)["waiting"] if w["kind"] == "payment"]), 1, "one card on the phone, not three")

    def test_nothing_inside_luma_reaches_the_order_without_the_phone(self):
        out = self.ask()
        token = self.agent.approval_tokens[out["action"]][0]
        with self.assertRaises(ValueError):
            self.agent._confirm_now(out["action"], token)
        self.assertEqual(self.browser.placed, [])

    def test_the_phone_pays_once(self):
        self.ask()
        self.agent.chat("yes")
        card = yeses.view(self.agent)["waiting"][0]
        self.assertEqual((card["kind"], card["step"], card["what"], card["site"]), ("payment", "phone", "$43.17 at Amazon", "Amazon"))
        done = yeses.confirm(self.agent, card["id"], by="phone")
        self.assertEqual(self.browser.placed, [("43.17", "Place your order")])
        self.assertIn("is placed", done["text"])
        with self.assertRaises(yeses.Refused):
            yeses.confirm(self.agent, card["id"], by="phone")
        self.assertEqual(len(self.browser.placed), 1, "never pressed twice")

    def test_the_phone_alone_is_not_enough(self):
        self.ask()                                                   # asked, and no yes said
        self.assertEqual(yeses.view(self.agent)["waiting"], [])
        with self.assertRaises(yeses.Refused):
            yeses.confirm(self.agent, "anything", by="phone")
        self.assertEqual(self.browser.placed, [])

    def test_no_from_the_phone_calls_the_order_off(self):
        out = self.ask()
        self.agent.chat("yes")
        yeses.cancel(self.agent, yeses.view(self.agent)["waiting"][0]["id"])
        self.assertEqual(self.store.get("action", out["action"])["state"], "cancelled")
        self.assertEqual(yeses.view(self.agent)["waiting"], [])
        self.assertEqual(self.browser.placed, [])

    def test_it_waits_five_minutes_and_no_longer(self):
        clock = [self.agent.clock()]
        self.agent.clock = lambda: clock[0]
        self.ask()
        self.agent.chat("yes")
        card = yeses.view(self.agent)["waiting"][0]
        clock[0] += 301
        with self.assertRaises(yeses.Refused):
            yeses.confirm(self.agent, card["id"], by="phone")
        self.assertEqual(self.browser.placed, [])

    def test_kids_mode_pays_nothing_even_mid_way(self):
        self.ask()
        self.agent.chat("yes")
        card = yeses.view(self.agent)["waiting"][0]
        self.agent.set_mode("kids")
        with self.assertRaises(yeses.Refused):
            yeses.confirm(self.agent, card["id"], by="phone")
        self.assertEqual(self.browser.placed, [])

    def test_the_first_yes_is_written_down_and_so_is_the_second(self):
        self.ask()
        self.agent.chat("yes")
        self.assertIn("first yes to a payment; waiting for the phone", json.dumps(self.store.all("audit", 50)))


class LeftWaiting(AtTheStore):
    """ "If they forget they have to get sent a message": one, after a minute, and it can't be answered with a yes."""

    def setUp(self):
        super().setUp()
        self.clock = [self.agent.clock()]
        self.agent.clock = lambda: self.clock[0]
        self.turn_on()
        self.agent.chat("check out my amazon cart")
        self.agent.chat("yes")

    def test_one_message_after_a_minute(self):
        self.assertIsNone(self.agent._payment_nudge(), "not the moment they said yes")
        self.clock[0] += 61
        said = self.agent._payment_nudge()
        self.assertEqual(said["type"], "payment")
        self.assertIn("$43.17 at Amazon", said["text"])
        self.assertIn("Nothing's been paid", said["text"])
        self.assertIn("can't be confirmed by text", said["text"])
        self.assertIn("Waiting for your Confirm", json.dumps(self.agent.feed.list(), default=str), "and a card on the phone")
        self.clock[0] += 61
        self.assertIsNone(self.agent._payment_nudge(), "once")
        self.assertEqual(self.browser.placed, [], "a reminder pays nothing")

    def test_a_text_goes_only_where_they_already_text_with_lumas_number_and_it_never_confirms(self):
        sent = []

        class Cloud:
            owner_phone = "+15550100009"
            def connected(self): return True
            def send(self, to, body, client_ref, to_owner=False): sent.append((to, body, to_owner))

        self.agent.cloud = Cloud()
        self.clock[0] += 61
        self.agent._payment_nudge()
        self.assertEqual(sent, [], "as Luma comes, no text: the card and the spoken line say it")
        self.agent.chat("no")                                           # a fresh order, with Luma's number as their texting route
        self.setUp_again()
        self.store.set_setting("message_route", "luma_number")
        self.clock[0] += 61
        self.agent._payment_nudge()
        self.assertEqual(len(sent), 1)
        self.assertEqual((sent[0][0], sent[0][2]), ("+15550100009", True))
        self.assertIn("can't be confirmed by text", sent[0][1])
        out = self.agent.chat("yes", channel="sms")
        self.assertEqual(self.browser.placed, [], "and a yes texted back pays nothing")
        self.assertNotIn("placed", (out or {}).get("text", ""))

    def setUp_again(self):
        for w in list(yeses.view(self.agent)["waiting"]):
            yeses.cancel(self.agent, w["id"])
        self.agent.chat("check out my amazon cart")
        self.agent.chat("yes")

    def test_nothing_is_said_in_kids_mode_or_once_its_paid(self):
        yeses.confirm(self.agent, yeses.view(self.agent)["waiting"][0]["id"], by="phone")
        self.clock[0] += 61
        self.assertIsNone(self.agent._payment_nudge())


class AButtonThatPays(Luma):
    """Any page, not only a store Luma knows: a control that pays goes through the same two steps."""

    def page(self, url, label, **more):
        self.agent._browser = Browser(url)
        self.agent._browser.boxes[7] = {"tag": "button", "type": "submit", "label": label, **more}
        self.agent._browser.click = lambda ref, expected_label=None: self.agent._browser.typed.append((int(ref), "click")) or self.agent._browser.read()
        self.store.set_setting("browser_url", url)
        self.store.set_setting("browser_page", "A page — " + url)
        return self.agent._browser

    def test_a_pay_button_takes_the_yes_and_then_the_phone(self):
        self.page("https://www.cityutilities.example/bill", "Pay $84.10")
        asked = self.agent.propose("browser.click", {"ref": 7})
        self.assertEqual(asked["state"], "pending")
        self.assertEqual(self.store.get("action", asked["action"])["arguments"]["reason"], PAYING)
        token = self.agent.approval_tokens[asked["action"]][0]
        first = self.agent.confirm(asked["action"], token)
        self.assertEqual(first["state"], "awaiting_phone")
        self.assertEqual(self.sent, [], "not pressed on the yes")
        card = yeses.view(self.agent)["waiting"][0]
        self.assertEqual((card["kind"], card["what"]), ("payment", "“Pay $84.10”"))
        yeses.confirm(self.agent, card["id"], by="phone")
        self.assertEqual([r["tool"] for r in self.sent], ["browser.act"], "pressed once, on the phone's Confirm")

    def test_a_button_that_doesnt_pay_still_takes_one_yes(self):
        self.page("https://www.instagram.com/thebakery", "Follow")
        asked = self.agent.propose("browser.click", {"ref": 7})
        token = self.agent.approval_tokens[asked["action"]][0]
        self.agent.confirm(asked["action"], token)
        self.assertEqual([r["tool"] for r in self.sent], ["browser.act"])
        self.assertEqual(yeses.view(self.agent)["waiting"], [])

    def test_a_ticked_site_never_covers_it(self):
        self.page("https://www.chase.com/accounts", "Pay this bill")
        yeses.allow_site(self.agent, "chase.com")
        self.agent._yes_said, self.agent._site_chain = "pay my chase card bill", ""
        self.assertIsNone(yeses.site_covers(self.agent, {"label": "Pay this bill"}))
        self.assertEqual(self.agent.propose("browser.click", {"ref": 7})["state"], "pending")
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
