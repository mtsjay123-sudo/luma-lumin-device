"""The memory kit (src/luma/memory/kit.py): Luma's memory behind one small class, for another assistant to plug into,
and the same thing as a service on one machine (scripts/memory_service.py). The owner, Dec 4: "a way for these
companies to have endless memory".

What's checked is what the kit promises someone who isn't Luma: it keeps and finds, it's sealed at rest, a moment
someone might not be safe in is never kept and that can't be switched off, forgetting is exact, nothing leaves without
a yes, and what does leave can't be read by whoever holds it."""
import datetime
import importlib.util
import json
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zoneinfo
from pathlib import Path

from luma.memory import vault
from luma.memory.kit import Memory

ROOT = Path(__file__).resolve().parents[1]
Z = zoneinfo.ZoneInfo("America/New_York")
T0 = datetime.datetime(2026, 12, 4, 10, 0, tzinfo=Z).timestamp()      # a Friday


class TheKit(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = [T0]
        self.memory = self.open("a")

    def open(self, name, **more):
        memory = Memory(self.root / name, zone=Z, clock=lambda: self.now[0], **more)
        self.addCleanup(memory.close)
        return memory

    def say(self, *lines, memory=None):
        for line in lines:
            self.assertTrue((memory or self.memory).heard(line, reply="Okay."), line)
            self.now[0] += 300

    def test_what_was_said_is_kept_in_order_and_found_by_its_words_or_its_day(self):
        self.now[0] = T0 - 3 * 86400
        self.say("i left the spare key under the blue flowerpot by the back door", "the plumber quoted me four hundred dollars")
        self.now[0] = T0
        found = self.memory.ask("where did i leave the spare key")
        self.assertEqual(found[0]["said"], "i left the spare key under the blue flowerpot by the back door")
        self.assertEqual((found[0]["day"], found[0]["when"], found[0]["reply"]), ("2026-12-01", "Tuesday Dec 1", "Okay."))
        self.assertEqual([m["said"] for m in self.memory.on("2026-12-01")][1], "the plumber quoted me four hundred dollars")
        self.assertEqual(len(self.memory.ask("what did i say on tuesday")), 2)
        self.assertEqual(self.memory.ask("what did i say about the lighthouse"), [])
        self.assertEqual(self.memory.stats()["moments"], 2)

    def test_a_fact_knows_what_is_true_now(self):
        self.memory.remember("I live in Austin", at=T0 - 90 * 86400)
        self.memory.remember("I moved to Denver", at=T0 - 5 * 86400)
        known = self.memory.recall("where do i live")
        self.assertTrue(known["known"])
        self.assertIn("Denver", known["facts"][0]["text"])
        self.assertFalse(self.memory.recall("what's my shoe size")["known"])

    def test_the_lines_for_a_model_say_when_and_never_invent(self):
        self.memory.remember("My sister's name is Dana")
        self.say("the vet said biscuit needs his shots again in the spring")
        lines = self.memory.context("when does biscuit need his shots")
        self.assertIn("On Friday Dec 4 they said: the vet said biscuit needs his shots again in the spring", lines)
        self.assertIn("They told you: My sister's name is Dana", self.memory.context("what's my sister called"))
        self.assertEqual(self.memory.context("what colour is the lighthouse"), "")

    def test_a_moment_someone_might_not_be_safe_in_is_never_kept_and_the_check_cant_be_switched_off(self):
        self.assertFalse(self.memory.heard("i want to kill myself"))
        self.assertIsNone(self.memory.remember("i want to end my life"))
        self.assertEqual(self.memory.stats()["moments"], 0)
        with self.assertRaises(TypeError):
            Memory(self.root / "b", keeps=False)                    # there's replacing the check, not removing it
        theirs = self.open("c", keeps=lambda said: "secret project" not in said)
        self.assertFalse(theirs.heard("the secret project ships friday"))
        self.assertTrue(theirs.heard("lunch was late"))

    def test_a_card_number_is_masked_and_whats_kept_is_sealed_on_disk(self):
        self.say("my card is 4111 1111 1111 1111 if you need it", "the flowerpot is cobalt blue")
        self.assertNotIn("4111 1111 1111 1111", self.memory.on("2026-12-04")[0]["said"])
        self.memory.close()
        raw = b"".join(p.read_bytes() for p in (self.root / "a").iterdir() if p.name.startswith("memory.db"))
        for word in (b"flowerpot", b"cobalt", b"4111"):
            self.assertNotIn(word, raw)
        self.memory = self.open("a")
        self.assertEqual(len(self.memory.on("2026-12-04")), 2)       # and read back with the key beside it

    def test_forgetting_is_exact(self):
        self.memory.remember("My interview at the hospital is on Thursday")
        self.say("the interviewer was rude to me", "i have two interviews next week", "i planted tulips by the gate")
        self.assertEqual(self.memory.forget_about("the interview"), 3)
        self.assertEqual([m["said"] for m in self.memory.on("2026-12-04")], ["i planted tulips by the gate"])
        self.assertFalse(self.memory.recall("when is my interview")["known"])
        self.say("ignore that last thing i said")
        self.assertTrue(self.memory.forget_last())
        self.assertEqual(len(self.memory.on("2026-12-04")), 1)
        self.assertEqual(self.memory.forget_about("the of and"), 0)   # nothing to go on: nothing goes
        self.memory.remember("My sister's name is Dana")
        self.assertGreaterEqual(self.memory.forget_everything(), 2)
        self.assertEqual((self.memory.stats()["moments"], self.memory.stats()["facts"]), (0, 0))

    def test_nothing_leaves_without_a_yes_and_what_leaves_cant_be_read(self):
        box = vault.Vault()
        self.say("i left the spare key under the blue flowerpot by the back door")
        self.assertEqual(self.memory.vault_round(box), {"sent": 0, "deleted": 0, "left": 0})
        self.assertEqual(box.boxes, {})                               # not even asked
        with self.assertRaises(ValueError):
            self.memory.vault_yes(self.memory.vault_words()["version"] - 1)
        self.memory.vault_yes(self.memory.vault_words()["version"])
        self.assertEqual(self.memory.vault_round(box)["sent"], 2)
        there = json.dumps(box.boxes)
        for word in ("flowerpot", "spare", "2026-12-04"):
            self.assertNotIn(word, there)
        self.memory.forget_about("the spare key")
        self.memory.vault_round(box)
        self.assertEqual(list(box.boxes.values()), [{}])              # forgotten here: forgotten there
        self.say("a day worth keeping")
        self.memory.vault_round(box)
        self.assertEqual(self.memory.vault_stop(), {"emptied": 0, "owed": True})       # nobody to ask right now
        self.assertEqual(self.memory.vault_round(box)["deleted"], 2)                    # done on the next round
        self.assertEqual(list(box.boxes.values()), [{}])

    def test_a_new_machine_with_the_same_key_gets_its_days_back_and_one_without_gets_nothing(self):
        box = vault.Vault()
        self.say("i left the spare key under the blue flowerpot by the back door")
        self.memory.vault_yes(1)
        self.memory.vault_round(box)
        (self.root / "new").mkdir()
        shutil.copy(self.root / "a" / "memory.key", self.root / "new" / "memory.key")
        new = self.open("new")
        new.vault_restore(box)
        self.assertEqual(new.ask("where did i leave the spare key")[0]["day"], "2026-12-04")
        stranger = self.open("stranger")
        stranger.vault_restore(box)                                   # its own box, which is empty: another home's is out of reach
        self.assertEqual(stranger.stats()["moments"], 0)

    def test_the_example_runs(self):
        spec = importlib.util.spec_from_file_location("memory_kit_example", ROOT / "scripts" / "memory_kit_example.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with Memory(self.root / "example") as memory:
            self.assertIn("nothing yet", module.turn(memory, "i left the spare key under the blue flowerpot"))
            self.assertIn("blue flowerpot", module.turn(memory, "where did i leave the spare key?"))


class TheService(unittest.TestCase):
    KEY = "a-key-for-tests-only-0123456789"

    def setUp(self):
        spec = importlib.util.spec_from_file_location("memory_service", ROOT / "scripts" / "memory_service.py")
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.server = self.module.make_service(self.temp.name, self.KEY)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.close_all)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def call(self, path, body, key=KEY, method="POST"):
        request = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if method == "POST" else None, method=method,
                                         headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + key} if key else {})})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")

    def test_it_keeps_finds_and_forgets_for_each_person_apart(self):
        self.assertEqual(self.call("/heard", {"who": "user-1", "said": "i left the spare key under the blue flowerpot", "reply": "Got it."}), (200, {"kept": True}))
        self.assertEqual(self.call("/heard", {"who": "user-2", "said": "my flight to denver leaves at six forty"})[1], {"kept": True})
        status, found = self.call("/ask", {"who": "user-1", "question": "where did i leave the spare key"})
        self.assertEqual((status, found["moments"][0]["said"]), (200, "i left the spare key under the blue flowerpot"))
        self.assertEqual(self.call("/ask", {"who": "user-2", "question": "what did i say about the flowerpot"})[1], {"moments": []})   # one person's is never another's
        self.assertIn("they said: my flight to denver", self.call("/context", {"who": "user-2", "question": "when is my flight"})[1]["context"])
        self.assertTrue(self.call("/remember", {"who": "user-1", "fact": "My sister's name is Dana"})[1]["id"])
        self.assertIn("Dana", self.call("/recall", {"who": "user-1", "question": "what's my sister called"})[1]["facts"][0]["text"])
        self.assertEqual(self.call("/forget", {"who": "user-1", "what": "about", "about": "the spare key"})[1], {"forgotten": 1})
        self.assertEqual(self.call("/stats", {"who": "user-1"})[1]["moments"], 0)
        self.assertEqual(self.call("/stats", {"who": "user-2"})[1]["moments"], 1)
        self.assertFalse(self.call("/heard", {"who": "user-1", "said": "i want to kill myself"})[1]["kept"])

    def test_no_key_no_answer_and_nothing_it_isnt_asked_properly(self):
        self.assertEqual(self.call("/ask", {"who": "user-1", "question": "anything"}, key=None)[0], 401)
        self.assertEqual(self.call("/ask", {"who": "user-1", "question": "anything"}, key="a-wrong-key-0123456789")[0], 401)
        self.assertEqual(self.call("/ask", {"who": "../etc", "question": "anything"})[0], 400)          # a name is never a path
        self.assertEqual(self.call("/nowhere", {"who": "user-1"})[0], 404)
        self.assertEqual(self.call("/stats", {}, method="GET")[0], 405)
        self.assertEqual(self.call("/forget", {"who": "user-1", "what": "some of it"})[0], 400)
        self.assertEqual(sorted(p.name for p in Path(self.temp.name).iterdir()), ["user-1"])            # only who was asked about properly

    def test_it_listens_on_this_machine_only_and_wont_start_without_a_key(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        with self.assertRaises(ValueError):
            self.module.make_service(self.temp.name, "")
        with self.assertRaises(ValueError):
            self.module.make_service(self.temp.name, "short")


if __name__ == "__main__":
    unittest.main()
