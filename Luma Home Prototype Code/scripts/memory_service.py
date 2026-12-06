#!/usr/bin/env python3
"""The memory kit as a small service on this machine, for an assistant that isn't written in Python.

    LUMA_MEMORY_KEY=<a long random string> python scripts/memory_service.py --folder /var/lib/acme/memory --port 8765

One folder holds a memory for each person (a sealed database and its key, in a folder named for them). Every call
carries the key (`Authorization: Bearer <key>`) and says who it's about (`"who"`: letters, digits, dashes).

    POST /heard     {"who", "said", "reply"?, "at"?}          -> {"kept": true}
    POST /ask       {"who", "question", "limit"?}              -> {"moments": [{"said", "reply", "when", "day", "at"}]}
    POST /context   {"who", "question", "limit"?}              -> {"context": "lines to put in front of a model"}
    POST /remember  {"who", "fact"}                            -> {"id": "..."}
    POST /recall    {"who", "question"}                        -> {"known": true, "facts": [...]}
    POST /forget    {"who", "what": "last" | "about" | "day" | "before" | "everything", "about"?, "day"?, "before"?}
    POST /stats     {"who"}                                    -> {"days", "moments", "facts", "bytes", ...}

It listens on this machine only (127.0.0.1) and there's no switch for anything wider: what's said to an assistant
shouldn't cross a network in the clear because a flag was easy to set. It won't start without a key. It opens no
connection of its own. The vault isn't offered here: its yes belongs on a screen a person reads (luma.memory.kit).
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

WHO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
LONGEST = 64 * 1024


def make_service(folder, key, port=0, keeps=None):
    """The server, not yet serving. `key` is what every call has to carry."""
    from luma.memory.kit import Memory
    if not key or len(key) < 16:
        raise ValueError("The service needs a key of at least 16 characters (LUMA_MEMORY_KEY).")
    root, people, lock = Path(folder), {}, threading.Lock()

    def memory_of(who):
        if not WHO.match(str(who or "")):
            raise ValueError("Say who it's about: letters, digits and dashes.")
        with lock:
            if who not in people:
                people[who] = (Memory(root / who, keeps=keeps), threading.Lock())
            return people[who]

    def act(path, body):
        memory, one_at_a_time = memory_of(body.get("who"))
        limit = max(1, min(20, int(body.get("limit") or 5)))
        with one_at_a_time:
            if path == "/heard":
                return {"kept": memory.heard(body.get("said"), reply=str(body.get("reply") or ""), at=body.get("at"), where=str(body.get("where") or ""))}
            if path == "/ask":
                return {"moments": memory.ask(body.get("question"), limit=limit)}
            if path == "/context":
                return {"context": memory.context(body.get("question"), limit=min(limit, 5))}
            if path == "/remember":
                return {"id": memory.remember(body.get("fact"), at=body.get("at"))}
            if path == "/recall":
                return memory.recall(body.get("question"), limit=limit)
            if path == "/stats":
                return memory.stats()
            if path == "/forget":
                what = body.get("what")
                if what == "last":
                    return {"forgotten": int(memory.forget_last())}
                if what == "about":
                    return {"forgotten": memory.forget_about(body.get("about"))}
                if what == "day":
                    return {"forgotten": memory.forget_day(body.get("day"))}
                if what == "before":
                    return {"forgotten": memory.forget_before(float(body.get("before")))}
                if what == "everything":
                    return {"forgotten": memory.forget_everything()}
                raise ValueError('Say what to forget: "last", "about", "day", "before" or "everything".')
        raise LookupError(path)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):   # nothing said is ever written to a log
            pass

        def answer(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            given = self.headers.get("Authorization") or ""
            if not hmac.compare_digest(given.encode(), ("Bearer " + key).encode()):
                return self.answer(401, {"error": "That isn't the key."})
            try:
                size = int(self.headers.get("Content-Length") or 0)
                if not 0 < size <= LONGEST:
                    return self.answer(413, {"error": "Too much, or nothing, was sent."})
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError("Send an object.")
                return self.answer(200, act(self.path.split("?")[0], body))
            except LookupError:
                return self.answer(404, {"error": "There's nothing at that address."})
            except (ValueError, TypeError) as error:
                return self.answer(400, {"error": str(error)[:200]})

        def do_GET(self):
            self.answer(405, {"error": "Every call is a POST with the key."})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)

    def close():
        server.shutdown()
        server.server_close()
        for memory, _ in people.values():
            memory.close()
    server.close_all = close
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--folder", required=True)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        server = make_service(args.folder, os.environ.get("LUMA_MEMORY_KEY", ""), args.port)
    except ValueError as error:
        raise SystemExit(str(error))
    print(f"memory kit on http://127.0.0.1:{server.server_port} (this machine only)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.close_all()


if __name__ == "__main__":
    main()
