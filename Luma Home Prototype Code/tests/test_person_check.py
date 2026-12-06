"""A check that a person is there ("I'm not a robot") is the owner's to tap, never Luma's (the owner asked, Dec 6, for
Luma to answer it itself; it isn't built that way: luma.integrations.browser.PERSON_CHECK says why). Luma spots one,
never clicks or types into it, tells the brain to stop, and hands it over with where to tap it."""
import tempfile
import unittest
from pathlib import Path

from luma.agent.runtime import Agent
from luma.integrations.browser import HANDED_OVER, checks_for_a_person, page_for_model
from luma.memory.store import Store

CHECKS = [{"label": "I'm not a robot"}, {"label": "Verify you are human"}, {"label": "", "href": "https://www.google.com/recaptcha/api2/anchor"},
          {"label": "Press and hold"}, {"label": "Confirm you are human"}, {"label": "im not a robot"}]
NOT_CHECKS = [{"label": "Sign in"}, {"label": "Pay this bill"}, {"label": "Robot vacuums on sale"}, {"label": "Are you sure?"},
              {"label": "Human resources"}, {"label": "Add to cart"}]


class Browser:
    def __init__(self, items, checking=False):
        self.items, self.checking, self.clicked = items, checking, []

    def describe(self, ref): return dict(self.items[int(ref)])
    def read(self): return {"title": "Page", "url": "https://shop.example.com/", "text": "", "elements": list(self.items.values()), "checking": self.checking}
    def click(self, ref, expected_label=None):
        self.clicked.append(int(ref))
        return self.read()
    open = lambda self, url: self.read()


class PersonChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "s.db", Path(self.temp.name) / "k")
        self.addCleanup(self.store.close)
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.enable("browser", True)

    def test_the_controls_that_are_a_check_and_the_ones_that_arent(self):
        self.assertEqual([checks_for_a_person(item=i) for i in CHECKS], [True] * len(CHECKS))
        self.assertEqual([checks_for_a_person(item=i) for i in NOT_CHECKS], [False] * len(NOT_CHECKS))

    def test_luma_never_clicks_one_and_says_whose_it_is(self):
        browser = Browser({1: {"tag": "div", "type": "checkbox", "label": "I'm not a robot"}})
        self.agent._browser = browser
        done = self.agent.propose("browser.click", {"ref": 1})
        self.assertEqual(done["state"], "handed_over")
        self.assertEqual(browser.clicked, [])
        self.assertEqual(done["text"], HANDED_OVER)
        self.assertIn("Take over", done["text"])

    def test_a_page_that_is_checking_tells_the_brain_to_stop_and_says_so(self):
        snap = {"title": "Just a moment...", "url": "https://shop.example.com/", "text": "Verify you are human by completing the action below.", "elements": []}
        self.assertIn("CHECKING THAT A PERSON IS THERE", page_for_model(snap))
        self.agent._browser = Browser({}, checking=True)
        opened = self.agent._browse("browser.open", {"url": "https://shop.example.com/"})
        self.assertTrue(opened["person_check"])
        self.assertEqual(opened["summary"], HANDED_OVER)

    def test_an_ordinary_page_is_left_alone(self):
        snap = {"title": "Robot vacuums", "url": "https://shop.example.com/", "text": "The best robot vacuums of the year.", "elements": [{"label": "Add to cart"}]}
        self.assertFalse(checks_for_a_person(snap))
        self.agent._browser = Browser({1: {"ref": 1, "tag": "a", "type": "", "label": "Robot vacuums", "href": "https://shop.example.com/robots"}})
        self.assertNotIn("person_check", self.agent._browse("browser.read", {}))


if __name__ == "__main__":
    unittest.main()
