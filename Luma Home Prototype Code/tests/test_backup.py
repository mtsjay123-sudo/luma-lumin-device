"""A backup the owner keeps, and getting a Luma back from it (luma.memory.backup; docs/GAME_PLAN.md, E3)."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from luma.agent.runtime import Agent
from luma.memory import backup, reset
from luma.memory.store import Store

ROOT = Path(__file__).resolve().parents[1]
PASS = "four quiet green lamps"


class Home(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "home"
        self.store = Store(self.home / "s.db", self.home / "k")
        self.agent = Agent(store=self.store, use_model=False)
        self.agent.chat("my sister's name is Dana")
        self.agent.chat("remember that the spare key is under the blue pot")
        self.store.set_setting("volume", 4)
        self.file = Path(self.temp.name) / "out" / "luma.backup"

    def tearDown(self):
        try:
            self.store.close()
        except Exception:
            pass

    def fresh(self, name="new"):
        return Path(self.temp.name) / name / "s.db", Path(self.temp.name) / name / "k"


class MakingOne(Home):
    def test_it_is_one_file_that_says_nothing_without_the_passphrase(self):
        out = backup.make(self.store, PASS, self.file)
        raw = self.file.read_bytes()
        self.assertTrue(raw.startswith(backup.MAGIC))
        for word in (b"Dana", b"blue pot", b"spare key", self.store.key_path.read_bytes().strip()):
            self.assertNotIn(word, raw)
        self.assertEqual(oct(self.file.stat().st_mode & 0o777), "0o600")
        self.assertGreater(out["records"], 0)
        self.assertIn("the files you gave Luma", out["not_in_it"])            # nobody thinks those came along
        for wrong in ("four quiet green lamp", "", "FOUR QUIET GREEN LAMPS"):
            with self.assertRaises(backup.Refused):
                backup.look(self.file, wrong)
        self.assertEqual(backup.look(self.file, PASS)["records"], out["records"])

    def test_a_weak_passphrase_is_refused_and_an_older_backup_is_never_written_over(self):
        for weak in ("", "luma", "password", "aaaaaaaaaaaaaaaa", "cat dog pig"):
            with self.assertRaises(backup.Refused, msg=weak):
                backup.make(self.store, weak, self.file)
        self.assertFalse(self.file.exists())
        backup.make(self.store, PASS, self.file)
        with self.assertRaisesRegex(backup.Refused, "already a file"):
            backup.make(self.store, PASS, self.file)

    def test_luma_goes_on_working_while_it_is_made(self):
        backup.make(self.store, PASS, self.file)
        self.assertIn("Dana", self.agent.chat("what's my sister's name again?")["text"])
        self.assertTrue(self.store.health()["ok"])


class GettingItBack(Home):
    def test_a_new_luma_knows_what_the_old_one_knew(self):
        made = backup.make(self.store, PASS, self.file)
        db, key = self.fresh()
        out = backup.restore(self.file, PASS, db, key)
        self.assertEqual((out["ok"], out["records"]), (True, made["records"]))
        self.assertEqual(oct(key.stat().st_mode & 0o777), "0o600")
        store = Store(db, key)
        self.addCleanup(store.close)
        agent = Agent(store=store, use_model=False)
        self.assertIn("Dana", agent.chat("what's my sister's name again?")["text"])
        self.assertEqual(store.setting("volume"), 4)
        self.assertTrue(store.health()["ok"])

    def test_after_everything_is_erased_the_backup_brings_it_back_on_the_same_lamp(self):
        backup.make(self.store, PASS, self.file)
        db, key = self.store.db_path, self.store.key_path
        reset.factory_reset(self.store)
        self.assertFalse(key.exists())
        backup.restore(self.file, PASS, db, key)
        self.store = Store(db, key)
        self.assertIn("Dana", Agent(store=self.store, use_model=False).chat("what's my sister's name again?")["text"])

    def test_never_onto_a_home_that_is_there(self):
        backup.make(self.store, PASS, self.file)
        with self.assertRaisesRegex(backup.Refused, "already has a home"):
            backup.restore(self.file, PASS, self.store.db_path, self.store.key_path)
        self.assertIn("Dana", self.agent.chat("what's my sister's name again?")["text"])      # and nothing was touched

    def test_the_wrong_passphrase_or_a_changed_file_restores_nothing(self):
        backup.make(self.store, PASS, self.file)
        db, key = self.fresh()
        with self.assertRaises(backup.Refused):
            backup.restore(self.file, "four quiet green lamp", db, key)
        raw = bytearray(self.file.read_bytes())
        raw[len(raw) // 2] ^= 1
        changed = self.file.with_name("changed.backup")
        changed.write_bytes(bytes(raw))
        with self.assertRaises(backup.Refused):
            backup.restore(changed, PASS, db, key)
        with self.assertRaisesRegex(backup.Refused, "isn't a Luma backup"):
            other = self.file.with_name("notes.txt"); other.write_text("hello"); backup.restore(other, PASS, db, key)
        self.assertFalse(key.exists())
        self.assertFalse(db.exists())

    def test_what_was_forgotten_before_the_backup_is_not_in_it(self):
        self.agent.chat("forget about the spare key")
        backup.make(self.store, PASS, self.file)
        db, key = self.fresh()
        backup.restore(self.file, PASS, db, key)
        store = Store(db, key)
        self.addCleanup(store.close)
        self.assertEqual([m for m in store.memories() if "blue pot" in str(m)], [])


if __name__ == "__main__":
    unittest.main()


class TheButton(unittest.TestCase):
    """The route the computer app's Back up button calls (game plan E3): only from the computer Luma runs on, the
    passphrase twice, one sealed file in a folder of the owner's, and nothing of the passphrase kept or sent back."""

    def setUp(self):
        import threading
        from luma.agent.runtime import Agent
        from luma.control.server import make_server
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "state"
        self.home.mkdir()
        self.where = Path(self.temp.name) / "Luma backups"
        os.environ["LUMA_BACKUP_DIR"] = str(self.where)
        self.addCleanup(lambda: os.environ.pop("LUMA_BACKUP_DIR", None))
        self.store = Store(self.home / "s.db", self.home / "k")
        self.agent = Agent(store=self.store, use_model=False)
        self.store.put("memory", {"text": "Their sister is Priya.", "kind": "fact"})
        self.server = make_server(self.agent, 0)
        self.ctx = self.server.control_context
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.addCleanup(lambda: (self.ctx.stop.set(), self.server.shutdown(), self.server.server_close(), self.store.close()))

    def call(self, data=None, owner=True):
        import urllib.error
        import urllib.request
        headers = {"Content-Type": "application/json", "Origin": self.base}
        if owner:
            headers["Cookie"] = "luma_owner=" + self.ctx.owner_session
        request = urllib.request.Request(self.base + "/api/backup", data=None if data is None else json.dumps(data).encode(), headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                raw = response.read()
                return response.status, json.loads(raw), raw.decode()
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw), raw.decode()

    def test_one_sealed_file_and_the_passphrase_is_never_kept_or_sent_back(self):
        words = "four quiet kettles tuesday"
        self.assertEqual(self.call()[1], {"backup": {"folder": str(self.where), "last": None, "count": 0, "not_in_it": list(backup.NOT_IN_IT)}})
        status, said, raw = self.call({"passphrase": words, "again": words})
        self.assertEqual(status, 200, said)
        self.assertNotIn(words, raw)
        made = Path(said["backup"]["file"])
        self.assertEqual(made.parent, self.where)
        self.assertEqual(backup.look(made, words)["records"], said["backup"]["records"])
        self.assertNotIn(b"Priya", made.read_bytes())
        self.assertEqual(oct(made.stat().st_mode & 0o777), "0o600")
        again = Path(self.call({"passphrase": words, "again": words})[1]["backup"]["file"])
        self.assertNotEqual(again, made, "a second one the same day never writes over the first")
        status, shown, _ = self.call()
        self.assertEqual((shown["backup"]["count"], shown["backup"]["last"]["name"]), (2, again.name))
        kept = b"".join(path.read_bytes() for path in self.home.iterdir() if path.is_file())
        self.assertNotIn(words.encode(), kept)
        self.assertEqual([row for row in self.agent.audit_log(200) if words in json.dumps(row)], [])

    def test_refused_as_a_sentence_and_nothing_is_written(self):
        self.assertEqual(self.call({"passphrase": "four quiet kettles tuesday", "again": "four quiet kettles tuesday"}, owner=False)[0], 403)
        for data, word in (({"passphrase": "four quiet kettles tuesday", "again": "four quiet kettles wednesday"}, "same"),
                           ({"passphrase": "short", "again": "short"}, "longer"), ({"passphrase": "", "again": ""}, "passphrase"),
                           ({"passphrase": None, "again": None}, "passphrase")):
            status, said, _ = self.call(data)
            self.assertEqual(status, 400, data)
            self.assertIn(word, said["error"])
        self.assertFalse(self.where.exists() and list(self.where.iterdir()))

    def test_never_from_a_phone_a_paired_computer_or_kids_mode(self):
        source = (ROOT / "src" / "luma" / "control" / "server.py").read_text()
        post = source[source.index("elif path=='/api/backup':"):source.index("elif path=='/api/yes':")]
        self.assertIn("if companion or linked: return self.send(", post)
        get = source[source.index("if path=='/api/backup':"):source.index("if path=='/api/welcome':")]
        self.assertIn("if companion or linked or agent.mode=='kids': return self.send({'backup':None})", get)
        self.agent.set_mode("kids")
        status, said, _ = self.call({"passphrase": "four quiet kettles tuesday", "again": "four quiet kettles tuesday"})
        self.assertIn(status, (400, 403))          # the server's own kids-mode guard answers before the route does
        self.assertIn("kids mode", said["error"])
        self.assertFalse(self.where.exists() and list(self.where.iterdir()))
        self.assertEqual(self.call()[1], {"backup": None})
