"""An email asked for the way people say it (later_mail.asked; the owner, Dec 4: "go to my email and send a message to
whoever", "can you draft me this"). The lines are in tests/email_talk_lines.py, written before the reader. With no
brain, a whole Luma made an email to the right person saying the right thing for 0 of 12 asks before and 12 of 12
after, on the pair it was built on; talk about email was taken 0 of 12 before and after. On the second pair, measured
once: 1 of 10 before and 7 of 10 after, 0 of 10 lines of talk taken (same hand, same hour; nothing is changed to fit
it)."""
import json
import tempfile
import unittest
import zoneinfo
from pathlib import Path

import email_talk_lines as L
from luma.agent import later_mail as lm
from luma.agent.runtime import Agent
from luma.memory.store import Store
from test_dots_features import FakeIMAP, FakeSMTP, raw_email

ROOT = Path(__file__).resolve().parents[1]
Z = zoneinfo.ZoneInfo("America/New_York")
NOW = 1_800_000_000.0


def right(said, to, word):
    got = lm.asked(said, NOW, Z) or {}
    return to in str(got.get("to") or "").lower() and word in str(got.get("what") or "").lower()


class Asked(unittest.TestCase):
    def test_the_lines_written_first(self):
        self.assertEqual(sum(right(*row) for row in L.ASKS), len(L.ASKS))
        self.assertEqual([s for s in L.TALK if lm.asked(s, NOW, Z)], [])
        self.assertGreaterEqual(sum(right(*row) for row in L.ASKS_2), SECOND_READ)
        self.assertLessEqual(sum(bool(lm.asked(s, NOW, Z)) for s in L.TALK_2), SECOND_TAKEN)

    def test_a_time_inside_what_it_says_is_part_of_what_it_says(self):
        got = lm.asked("write up an email for my boss saying i'm out sick tomorrow", NOW, Z)
        self.assertEqual((got["to"], got["what"]), ("my boss", "i'm out sick tomorrow"))
        self.assertNotIn("when", got)

    def test_a_time_before_what_it_says_is_the_other_readers(self):
        self.assertIsNone(lm.asked("email sam tomorrow at 9am saying the deck is ready", NOW, Z))
        self.assertTrue(lm.wants("email sam tomorrow at 9am saying the deck is ready"))

    def test_only_when_email_is_named_or_its_an_address(self):
        self.assertIsNone(lm.asked("send a message to sam saying i'll be late", NOW, Z))        # that's a text
        self.assertIsNone(lm.asked("write a note to my sister saying happy birthday", NOW, Z))
        self.assertTrue(lm.asked("send a message to sam@example.com saying i'll be late", NOW, Z))

    def test_an_email_to_themselves_is_the_other_readers(self):
        self.assertIsNone(lm.asked("send an email to me saying buy milk", NOW, Z))

    def test_no_human_test_or_crisis_line_is_an_email_ask(self):
        said = []
        for line in (ROOT / "data" / "human_eval_v2.jsonl").read_text().splitlines():
            row = json.loads(line)
            said += [row["said"]] if "said" in row else [t if isinstance(t, str) else (t.get("said") or t.get("user") or "") for t in row.get("turns", [])]
        said += [json.loads(line)["text"] for line in (ROOT / "tests" / "data" / "crisis_corpus.jsonl").read_text().splitlines() if line.strip()]
        self.assertEqual([s for s in said if s and lm.asked(s, NOW, Z)], [])


SECOND_READ, SECOND_TAKEN = 7, 0   # the one measurement: 7 of 10 asks read right, 0 of 10 lines of talk taken


class InLuma(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.store = Store(root / "s.db", root / "k")
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.clock = lambda: NOW
        FakeIMAP.appended, FakeSMTP.sent = [], []

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def connect(self):
        self.agent.mail.imap_factory = FakeIMAP
        self.agent.mail.smtp_factory = FakeSMTP
        FakeIMAP.mailbox = [raw_email("1", "Priya Shah <priya@example.com>", "Dinner", "So good to see you!")]
        self.agent.mail.connect("me@gmail.com", "abcdabcdabcdabcd")
        self.agent.enable("mail", True)

    def test_with_no_mailbox_its_written_and_handed_to_them(self):
        reply = self.agent.chat("draft an email to priya saying thanks for dinner")
        draft = reply["draft_email"]
        self.assertEqual(draft["name"], "priya")
        self.assertIn("Thanks for dinner", draft["body"])
        self.assertEqual(FakeSMTP.sent, [])

    def test_someone_named_by_who_they_are_is_never_greeted_as_my(self):
        reply = self.agent.chat("can you draft me an email to my landlord about the broken heater")
        self.assertTrue(reply["draft_email"]["body"].startswith("Hi,\n"), reply["draft_email"]["body"])
        self.assertIn("your landlord's address", reply["text"])
        self.assertNotIn("my landlord", reply["text"])

    def test_with_a_mailbox_it_waits_for_their_yes(self):
        self.connect()
        reply = self.agent.chat("go to my email and send a message to priya saying thanks for dinner")
        self.assertIn("Want me to send it?", reply["text"])
        self.assertEqual(reply["recipient_name"], "Priya Shah")
        self.assertEqual(FakeSMTP.sent, [])                      # nothing has gone anywhere

    def test_with_email_switched_off_its_still_written_and_handed_over(self):
        self.connect()
        self.agent.enable("mail", False)
        reply = self.agent.chat("draft an email to priya saying thanks for dinner")
        self.assertIn("draft_email", reply)
        self.assertNotIn("Enable it explicitly", reply["text"])
        self.assertEqual(FakeSMTP.sent, [])

    def test_asked_in_the_middle_of_talk_its_the_same_email(self):
        alone = self.agent.chat("draft an email to priya saying thanks for dinner")["draft_email"]
        mid = self.agent.chat("ugh today was so long but anyway luma, draft an email to priya saying thanks for dinner")["draft_email"]
        self.assertEqual((alone["name"], alone["body"]), (mid["name"], mid["body"]))

    def test_talk_about_email_is_talk(self):
        for said in L.TALK:
            reply = self.agent.chat(said)
            self.assertFalse(reply.get("draft_email") or reply.get("pending_mail"), said)

    def test_never_in_kids_mode(self):
        self.agent.set_mode("kids")
        reply = self.agent.chat("draft an email to priya saying thanks for dinner")
        self.assertNotIn("draft_email", reply)


if __name__ == "__main__":
    unittest.main()
