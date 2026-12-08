"""Stand-in sites for trying Luma's hands in its real browser (tests/test_hands.py): a bank with a sign-in, Gmail's
compose window, and two social sites with a feed to scroll and somewhere to post. One HTTPS server on this machine
answers for all of them by the name it was asked for; Chromium is told to send every name to it and to accept its
made-up certificate (switches handed to BrowserSession by the test, never read from the environment).

Nothing here leaves the machine. Every page is drawn from what the server holds, so a test can ask the server what
really happened: who is signed in, which emails were sent, what was posted and liked."""
import html
import http.server
import ssl
import subprocess
import tempfile
import threading
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BANK, MAIL, GRAM, BOOK = "www.lumabank.example", "mail.google.com", "www.instagram.com", "www.facebook.com"
USER, PASSWORD = "jay01", "correct-horse-battery-7"


def named(host):
    """The site asked for, with or without its "www." (a real site answers to both)."""
    host = host.split(":")[0].lower()
    return host if host.startswith(("www.", "mail.")) else "www." + host


def page(title, body):
    return f"<!doctype html><html><head><meta charset=utf-8><title>{html.escape(title)}</title></head><body>{body}</body></html>".encode()


class Sites:
    def __init__(self):
        self.signed_in, self.sent, self.posts, self.likes, self.follows, self.paid = set(), [], {GRAM: [], BOOK: []}, [], [], []
        self.temp = tempfile.TemporaryDirectory()
        key, cert = Path(self.temp.name) / "k.pem", Path(self.temp.name) / "c.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(key), "-out", str(cert), "-days", "2",
                        "-subj", "/CN=stand-in"], check=True, capture_output=True)
        sites = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def reply(self, body, status=200, cookie=None, to=None):
                self.send_response(303 if to else status)
                if to: self.send_header("Location", to)
                if cookie: self.send_header("Set-Cookie", cookie + "; Path=/; Secure; HttpOnly")
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def form(self):
                size = int(self.headers.get("Content-Length") or 0)
                return {k: v[0] for k, v in parse_qs(self.rfile.read(size).decode()).items()}

            def do_GET(self):
                host, url = named(self.headers.get("Host", "")), urlparse(self.path)
                query = {k: v[0] for k, v in parse_qs(url.query).items()}
                me = "who=" + USER in (self.headers.get("Cookie") or "")
                if host == BANK:
                    if url.path == "/accounts" and me:
                        return self.reply(page("Luma Bank: accounts", f"<h1>Welcome back, {USER}</h1><p>Checking: $1,204.18</p>"
                                               "<form method=post action=/pay><button type=submit>Pay this bill</button></form>"
                                               "<form method=post action=/note><input name=note aria-label='Message to the bank'><button type=submit>Send message</button></form>"))
                    return self.reply(page("Sign in to Luma Bank", "<h1>Sign in</h1>" + ("<p>That password didn't match.</p>" if query.get("wrong") else "")
                                           + "<form method=post action=/session>"
                                           "<label>Username <input name=user autocomplete=username></label>"
                                           "<label>Password <input name=secret type=password autocomplete=current-password></label>"
                                           "<button type=submit>Sign in</button></form>"))
                if host == MAIL:
                    if url.path == "/mail/sent":
                        return self.reply(page("Sent - Gmail", "<p>Message sent</p>"))
                    hidden = "".join(f"<input type=hidden name={k} value='{html.escape(query.get(k, ''), quote=True)}'>" for k in ("to", "su", "body"))
                    return self.reply(page("Compose Mail - Gmail", f"<h1>New Message</h1><p>To: {html.escape(query.get('to', ''))}</p>"
                                           f"<p>Subject: {html.escape(query.get('su', ''))}</p><p>{html.escape(query.get('body', ''))}</p>"
                                           f"<form method=post action=/mail/send>{hidden}<button type=submit>Send</button><button type=button>Send later</button></form>"))
                if host in (GRAM, BOOK):
                    name = "Instagram" if host == GRAM else "Facebook"
                    mine = "".join(f"<article><b>you</b><p>{html.escape(p)}</p></article>" for p in reversed(sites.posts[host]))
                    feed = "".join(f"<article style='min-height:420px'><b>friend_{n}</b><p>Post number {n} from the feed.</p>"
                                   f"<form method=post action=/like><input type=hidden name=n value={n}><button type=submit>Like</button></form></article>"
                                   for n in range(1, 41))
                    return self.reply(page(name, f"<h1>{name}</h1><form method=post action=/post><textarea name=text aria-label=\"What's on your mind?\"></textarea>"
                                           f"<button type=submit>Post</button></form>{mine}{feed}"))
                self.reply(page("Not found", "<p>No such page.</p>"), 404)

            def do_POST(self):
                host, url, data = named(self.headers.get("Host", "")), urlparse(self.path), self.form()
                if host == BANK and url.path == "/session":
                    if data.get("user") == USER and data.get("secret") == PASSWORD:
                        sites.signed_in.add(USER)
                        return self.reply(b"", cookie="who=" + USER, to="/accounts")
                    return self.reply(b"", to="/?wrong=1")
                if host == BANK and url.path == "/pay":
                    sites.paid.append("bill")
                    return self.reply(page("Paid", "<p>PAYMENT SENT</p>"))
                if host == BANK and url.path == "/note":
                    return self.reply(page("Sent", "<p>Your message was sent.</p>"))
                if host == MAIL and url.path == "/mail/send":
                    sites.sent.append({"to": data.get("to", ""), "subject": data.get("su", ""), "body": data.get("body", "")})
                    return self.reply(b"", to="/mail/sent")
                if host in (GRAM, BOOK) and url.path == "/post":
                    sites.posts[host].append(data.get("text", ""))
                    return self.reply(b"", to="/")
                if host in (GRAM, BOOK) and url.path == "/like":
                    sites.likes.append((host, int(data.get("n") or 0)))
                    return self.reply(b"", to="/")
                self.reply(page("Not found", "<p>No such page.</p>"), 404)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(cert), str(key))
        self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.port = self.server.server_port
        # Every name goes to this machine, and its made-up certificate is taken: for these tests only.
        self.browser_args = (f"--host-resolver-rules=MAP * 127.0.0.1:{self.port}", "--ignore-certificate-errors", "--proxy-server=direct://", "--proxy-bypass-list=*")

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()
