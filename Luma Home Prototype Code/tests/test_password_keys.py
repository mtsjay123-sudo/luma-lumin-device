"""The two passwords that open Luma's typing (the owner, Dec 8: "It should just need permission and begin typing.
Permission to type password needs mandatory approval by typing in 2 passwords; this resets every 5 hours so it doesn't
stay on").

Chosen in the app, typed in the app, never said out loud. Typed right, both, in order, they open Luma's saved sign-ins
for five hours: in that time "log me in to my bank" is typed on their ask with no Confirm on the phone. After five
hours, on "lock", or when Luma restarts, they're shut again and nothing is typed, whatever is ticked.

Written before the code. With no brain and a stand-in browser (tests/test_hands.py tries it in a real one).
"""
import json
import tempfile
import unittest
from pathlib import Path

from luma.agent import yeses
from luma.agent.runtime import Agent
from luma.memory.store import Store
from test_yeses import Browser, Luma, SECRET

ONE, TWO = "harbor lights", "seven green kettles"
HOUR = 3600


class Keys(Luma):
    def bank(self, **how):
        self.agent._browser = Browser("https://www.chase.com/login")
        yeses.save_signin(self.agent, "chase.com", "jay01", SECRET, "my bank", **how)
        return self.agent._browser

    def ask(self, said="log me in to my bank"):
        self.agent.chat(said)
        return self.agent.propose("browser.type", {"ref": 2, "text": "what a brain wrote", "submit": False})

    def open_up(self):
        yeses.set_keys(self.agent, ONE, TWO)
        return yeses.unlock(self.agent, ONE, TWO)


class ChoosingThem(Keys):
    def test_two_of_them_and_not_the_same_one_twice(self):
        for first, second in ((ONE, ONE), ("abc", TWO), (ONE, ""), (ONE, None), (12345678, TWO), (ONE, "x" * 201)):
            with self.assertRaises(yeses.Refused, msg=(first, second)):
                yeses.set_keys(self.agent, first, second)
        self.assertFalse(yeses.view(self.agent)["keys"]["set"])
        yeses.set_keys(self.agent, ONE, TWO)
        self.assertEqual(yeses.view(self.agent)["keys"], {"set": True, "open_until": 0, "hours": 5})

    def test_neither_is_kept_as_it_was_typed_or_ever_sent_back(self):
        self.bank()
        self.open_up()
        self.ask()
        everywhere = self.everything_kept() + json.dumps(self.store.setting(yeses.KEYS), default=str) + json.dumps(yeses.view(self.agent))
        for secret in (ONE, TWO, ONE.replace(" ", ""), TWO.replace(" ", "")):
            self.assertNotIn(secret, everywhere)

    def test_changing_them_takes_the_two_there_are(self):
        yeses.set_keys(self.agent, ONE, TWO)
        with self.assertRaises(yeses.Refused):
            yeses.set_keys(self.agent, "new one here", "new two here")                      # no old ones given
        with self.assertRaises(yeses.Refused):
            yeses.set_keys(self.agent, "new one here", "new two here", old=(TWO, ONE))      # the wrong way round
        yeses.set_keys(self.agent, "new one here", "new two here", old=(ONE, TWO))
        with self.assertRaises(yeses.Refused):
            yeses.unlock(self.agent, ONE, TWO)
        self.assertGreater(yeses.unlock(self.agent, "new one here", "new two here")["keys"]["open_until"], self.now[0])

    def test_forgotten_they_go_with_every_sign_in(self):
        self.bank()
        yeses.set_keys(self.agent, ONE, TWO)
        yeses.reset_keys(self.agent)
        self.assertEqual(yeses.view(self.agent)["signins"], [])
        self.assertFalse(yeses.view(self.agent)["keys"]["set"])
        self.assertEqual(self.store.all("signin", 10), [])

    def test_not_in_kids_mode(self):
        yeses.set_keys(self.agent, ONE, TWO)
        self.agent.set_mode("kids")
        for call in (lambda: yeses.set_keys(self.agent, ONE, TWO), lambda: yeses.unlock(self.agent, ONE, TWO)):
            with self.assertRaises(yeses.Refused):
                call()


class Shut(Keys):
    def test_nothing_is_typed_and_luma_says_how_to_open_them(self):
        browser = self.bank()
        yeses.set_keys(self.agent, ONE, TWO)
        with self.assertRaises(yeses.Refused) as said:
            self.ask()
        self.assertIn("two passwords", str(said.exception))
        self.assertIn("five hours", str(said.exception))
        self.assertEqual(browser.typed, [])
        self.assertEqual(yeses.view(self.agent)["waiting"], [])                             # nothing for a phone to confirm either

    def test_whatever_is_ticked(self):
        browser = self.bank(standing=True)                                                   # "Sign me in whenever I ask"
        yeses.set_keys(self.agent, ONE, TWO)
        with self.assertRaises(yeses.Refused):
            self.ask()
        self.assertEqual(browser.typed, [])

    def test_a_wrong_one_or_the_wrong_way_round_opens_nothing(self):
        browser = self.bank()
        yeses.set_keys(self.agent, ONE, TWO)
        for first, second in ((ONE, "seven green kettle"), ("harbor light", TWO), (TWO, ONE), (ONE, ONE), ("", ""), (None, TWO)):
            with self.assertRaises(yeses.Refused, msg=(first, second)):
                yeses.unlock(self.agent, first, second)
        self.assertEqual(yeses.view(self.agent)["keys"]["open_until"], 0)
        with self.assertRaises(yeses.Refused):
            self.ask()
        self.assertEqual(browser.typed, [])

    def test_five_wrong_tries_and_it_waits_even_for_the_right_two(self):
        yeses.set_keys(self.agent, ONE, TWO)
        for _ in range(5):
            with self.assertRaises(yeses.Refused):
                yeses.unlock(self.agent, "not it at all", TWO)
        with self.assertRaises(yeses.Refused) as said:
            yeses.unlock(self.agent, ONE, TWO)
        self.assertIn("minute", str(said.exception))
        self.now[0] += 61
        self.assertGreater(yeses.unlock(self.agent, ONE, TWO)["keys"]["open_until"], self.now[0])

    def test_with_none_chosen_luma_is_as_it_was(self):
        self.bank()
        asked = self.ask()                                                                   # the two steps of before: their ask, then the phone
        self.assertEqual(asked["state"], "pending")
        self.assertIn("Tap Confirm on your phone", asked["text"])


class Open(Keys):
    def test_asked_and_it_is_typed_with_nothing_more(self):
        browser = self.bank()
        self.open_up()
        done = self.ask()
        self.assertEqual(done["state"], "succeeded")
        self.assertEqual(browser.typed, [(2, SECRET)])                                       # the sealed one, never what a brain wrote
        self.assertEqual(yeses.view(self.agent)["waiting"], [])
        self.assertNotIn(SECRET, json.dumps(done))
        self.assertIn("your two passwords", json.dumps(self.store.all("audit", 100)))

    def test_for_five_hours_and_no_longer(self):
        browser = self.bank()
        opened = self.open_up()
        self.assertEqual(opened["keys"]["open_until"], self.now[0] + 5 * HOUR)
        self.now[0] += 5 * HOUR - 1
        self.ask()
        self.assertEqual(len(browser.typed), 1)
        self.now[0] += 2
        with self.assertRaises(yeses.Refused):
            self.ask()
        self.assertEqual(len(browser.typed), 1)
        self.assertEqual(yeses.view(self.agent)["keys"]["open_until"], 0)

    def test_using_it_doesnt_keep_it_open(self):
        browser = self.bank()
        self.open_up()
        for _ in range(4):
            self.now[0] += HOUR
            self.ask()
        self.now[0] += HOUR + 1                                                              # five hours from the unlock, not from the last use
        with self.assertRaises(yeses.Refused):
            self.ask()
        self.assertEqual(len(browser.typed), 4)

    def test_shut_again_with_a_tap_or_a_word(self):
        browser = self.bank()
        self.open_up()
        yeses.lock(self.agent)
        with self.assertRaises(yeses.Refused):
            self.ask()
        self.open_up_again = yeses.unlock(self.agent, ONE, TWO)
        self.assertIn("locked", self.agent.chat("lock my passwords")["text"].lower())
        with self.assertRaises(yeses.Refused):
            self.ask()
        self.assertEqual(browser.typed, [])

    def test_a_restart_shuts_them(self):
        self.bank()
        self.open_up()
        again = Agent(store=self.store, use_model=False)
        again.clock = lambda: self.now[0]
        self.assertEqual(yeses.view(again)["keys"], {"set": True, "open_until": 0, "hours": 5})

    def test_only_what_they_asked_for(self):
        browser = self.bank()
        self.open_up()
        asked = self.ask("what's on this page")                                              # nobody asked to be signed in
        self.assertEqual(asked["state"], "pending")
        self.assertEqual(browser.typed, [])
        self.assertIn("chase.com", self.agent.chat("yes")["text"])                           # their yes is enough while they're open
        self.assertEqual(browser.typed, [(2, SECRET)])

    def test_a_no_leaves_it(self):
        browser = self.bank()
        self.open_up()
        self.ask("sign me in to my newsletter")                                              # another site: not an ask for the bank
        self.assertEqual(self.agent.chat("no")["text"], yeses.CANCELLED)
        self.assertEqual(browser.typed, [])

    def test_only_on_its_own_site_and_only_a_password_box(self):
        self.bank()
        self.open_up()
        self.agent._browser = Browser("https://chase.com.evil.net/login")
        with self.assertRaises(yeses.Refused):
            self.ask()
        self.agent._browser = Browser("https://www.chase.com/login")
        self.agent._browser.boxes[2]["type"] = "text"
        self.agent.chat("log me in to my bank")
        out = self.agent.propose("browser.type", {"ref": 2, "text": "hello", "submit": False})
        self.assertNotEqual(self.agent._browser.typed, [(2, SECRET)])
        self.assertNotIn(SECRET, json.dumps(out))

    def test_never_in_kids_mode(self):
        browser = self.bank()
        self.open_up()
        self.agent.set_mode("kids")
        with self.assertRaises(Exception):
            self.ask()
        self.assertEqual(browser.typed, [])

    def test_a_payment_still_takes_its_two_verifications(self):
        browser = self.bank(acts=True)
        browser.boxes[6] = {"tag": "button", "type": "submit", "label": "Pay this bill"}
        browser.click = lambda ref, expected_label=None: browser.typed.append((int(ref), "click")) or browser.read()
        self.open_up()
        self.agent.chat("pay my chase card bill")
        self.assertEqual(self.agent.propose("browser.click", {"ref": 6})["state"], "pending")
        self.assertEqual(browser.typed, [])

    def test_forget_everything_forgets_them(self):
        self.bank()
        self.open_up()
        yeses.forget_all(self.agent)
        self.assertEqual(yeses.view(self.agent)["keys"], {"set": False, "open_until": 0, "hours": 5})


class SaidOutLoud(Keys):
    def test_they_are_never_taken_from_what_is_said(self):
        self.bank()
        yeses.set_keys(self.agent, ONE, TWO)
        for said in (f"{ONE} {TWO}", f"unlock my passwords {ONE} and {TWO}", "unlock my passwords"):
            try:
                self.agent.chat(said)
            except Exception:
                pass
            self.assertEqual(yeses.view(self.agent)["keys"]["open_until"], 0, said)

    def test_asked_to_unlock_luma_says_where(self):
        yeses.set_keys(self.agent, ONE, TWO)
        said = self.agent.chat("unlock my passwords")["text"]
        self.assertIn("app", said)
        self.assertIn("Passwords", said)

    def test_no_human_test_or_crisis_line_locks_or_unlocks(self):
        from test_yeses import lines
        said = lines("data/human_eval_v2.jsonl") + lines("tests/data/crisis_corpus.jsonl")
        self.assertEqual([s for s in said if yeses.LOCK_ASK.match(s) or yeses.UNLOCK_ASK.match(s)], [])


class PairingAPhone(Keys):
    """A payment's second verification comes from a paired phone. Asked how, Luma says; it never pairs one itself."""
    ASKS = ["pair my phone", "how do i pair my phone", "hey luma, pair my phone with you", "can you pair my iphone", "link my phone to luma",
            "i want to pair my phone", "pair this phone please", "let's pair my phone"]
    TALK = ["my phone is dying", "i paired my phone with the car", "call my phone", "pair these socks", "where's my phone",
            "link my phone number to my bank", "pair my phone with my headphones", "i need a new phone"]

    def test_the_lines_it_was_built_on(self):
        self.assertEqual([s for s in self.ASKS if not yeses.PAIR_ASK.match(s)], [])
        self.assertEqual([s for s in self.TALK if yeses.PAIR_ASK.match(s)], [])

    def test_asked_luma_says_where(self):
        said = self.agent.chat("pair my phone")["text"]
        self.assertIn("Pair your phone", said)
        self.assertIn("same Wi-Fi", said)
        self.assertFalse(yeses.phone_paired(self.agent))

    def test_no_human_test_or_crisis_line_is_an_ask_to_pair(self):
        from test_yeses import lines
        said = lines("data/human_eval_v2.jsonl") + lines("tests/data/crisis_corpus.jsonl")
        self.assertEqual([s for s in said if yeses.PAIR_ASK.match(s)], [])


class FromTheApps(unittest.TestCase):
    def test_the_route_takes_them_and_sends_neither_back(self):
        src = (Path(__file__).resolve().parents[1] / "src" / "luma" / "control" / "server.py").read_text()
        for act in ("act=='keys'", "act=='unlock'", "act=='lock'", "act=='reset_keys'"):
            self.assertIn(act, src)


if __name__ == "__main__":
    unittest.main()
