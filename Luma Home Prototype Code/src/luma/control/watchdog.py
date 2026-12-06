"""Telling the lamp's service manager that Luma is up, and still answering (the owner, Dec 6: "it should work 24/7").

systemd restarts Luma when it stops (hardware/luma.service), but a Luma that's still running and doesn't answer (a hung
brain call, a deadlock) was never restarted: nothing could tell. With `Type=notify` and `WatchdogSec=`, systemd hands
Luma a socket (NOTIFY_SOCKET) and how often it wants to hear from it (WATCHDOG_USEC). Luma says READY=1 once it's
listening, then WATCHDOG=1 only after its own web page answers a real request; when it doesn't for a whole watchdog
period, systemd stops it and starts it again. With no NOTIFY_SOCKET (a computer, the tests), nothing here does anything.
"""
from __future__ import annotations

import os
import socket
import threading
import urllib.request


def _address():
    where = os.environ.get("NOTIFY_SOCKET") or ""
    if not where:
        return None
    return "\0" + where[1:] if where.startswith("@") else where   # "@..." is an abstract socket


def notify(message):
    """Send one line to systemd. False when there's nobody to tell or it couldn't be said."""
    address = _address()
    if not address:
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.connect(address)
            sock.sendall(message.encode())
        return True
    except OSError:
        return False


def every():
    """Seconds between "still here"s: half of what systemd asked for, or None when it asked for none."""
    try:
        usec = int(os.environ.get("WATCHDOG_USEC") or 0)
    except ValueError:
        return None
    return usec / 2e6 if usec > 0 else None


def answers(port, timeout=10):
    """Luma's own page answers a real request on this machine."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{int(port)}/api/session", timeout=timeout) as response:
            return response.status == 200
    except Exception:
        return False


def start(port, stop, check=None):
    """READY=1 now, then WATCHDOG=1 each period while `check()` (by default: the page answers) is true. Returns the
    thread, or None when systemd isn't listening."""
    if not _address():
        return None
    notify("READY=1")
    period = every()
    if not period:
        return None
    check = check or (lambda: answers(port, timeout=max(1.0, period / 2)))

    def beat():
        while not stop.wait(period):
            if check():
                notify("WATCHDOG=1")
    thread = threading.Thread(target=beat, daemon=True, name="luma-watchdog")
    thread.start()
    return thread
