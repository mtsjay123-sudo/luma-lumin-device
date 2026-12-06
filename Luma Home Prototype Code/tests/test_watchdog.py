"""Luma on the lamp, all day and all night (the owner, Dec 6: "it should work 24/7"): it tells systemd it's up and,
while its own page answers, that it's still there (luma.control.watchdog), so a Luma that hangs is restarted like one
that crashed; and after five quick stops it rests a quarter of an hour instead of staying down for good
(hardware/luma-retry.timer). Spoken to here through a real socket of the kind systemd hands over; systemd itself
hasn't run any of it (no lamp exists)."""
import os
import re
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from luma.control import watchdog

ROOT = Path(__file__).resolve().parents[1]


class Listening(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = os.path.join(self.temp.name, "notify")
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.sock.bind(self.path)
        self.sock.settimeout(0.05)
        self.addCleanup(self.sock.close)
        self.stop = threading.Event()
        self.addCleanup(self.stop.set)

    def heard(self, seconds):
        got, end = [], time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                got.append(self.sock.recv(256).decode())
            except socket.timeout:
                pass
        return got

    def test_ready_then_still_here_only_while_it_answers(self):
        answering = [True]
        with mock.patch.dict(os.environ, {"NOTIFY_SOCKET": self.path, "WATCHDOG_USEC": "100000"}):
            self.assertIsNotNone(watchdog.start(0, self.stop, check=lambda: answering[0]))
            first = self.heard(0.4)
            self.assertEqual(first[0], "READY=1")
            self.assertGreaterEqual(first.count("WATCHDOG=1"), 3)
            answering[0] = False                       # hung: it stops saying so, and systemd does the rest
            self.heard(0.1)
            self.assertNotIn("WATCHDOG=1", self.heard(0.4))

    def test_nothing_happens_where_systemd_isnt_listening(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NOTIFY_SOCKET", None)
            self.assertIsNone(watchdog.start(0, self.stop))
            self.assertFalse(watchdog.notify("READY=1"))

    def test_the_check_is_a_real_request_to_lumas_own_page(self):
        import tempfile as tf
        from luma.agent.runtime import Agent
        from luma.control.server import make_server
        from luma.memory.store import Store
        folder = tf.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = Store(Path(folder.name) / "s.db", Path(folder.name) / "k")
        self.addCleanup(store.close)
        server = make_server(Agent(store=store, use_model=False), 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.assertTrue(watchdog.answers(server.server_port))
        self.assertFalse(watchdog.answers(1, timeout=1))   # nobody there


class TheServiceFiles(unittest.TestCase):
    def test_systemd_is_told_and_listens(self):
        unit = (ROOT / "hardware" / "luma.service").read_text()
        self.assertRegex(unit, r"(?m)^Type=notify$")
        self.assertRegex(unit, r"(?m)^NotifyAccess=main$")
        self.assertGreaterEqual(int(re.search(r"(?m)^WatchdogSec=(\d+)$", unit).group(1)), 60)

    def test_after_resting_it_is_started_again(self):
        timer = (ROOT / "hardware" / "luma-retry.timer").read_text()
        service = (ROOT / "hardware" / "luma-retry.service").read_text()
        self.assertRegex(timer, r"(?m)^OnUnitActiveSec=15min$")
        self.assertIn("systemctl is-active --quiet luma.service ||", service)
        self.assertIn("systemctl reset-failed luma.service", service)
        self.assertIn("luma-retry.timer", (ROOT / "hardware" / "luma.service").read_text())


if __name__ == "__main__":
    unittest.main()
