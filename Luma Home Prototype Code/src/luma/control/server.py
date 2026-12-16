"""Local owner controls and an opt-in, paired HTTPS phone companion."""
from __future__ import annotations
import base64
import html
import os
import json
import secrets
import ssl
import subprocess
import threading
import re
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlsplit
from luma.llm.brain import BrainUnavailable
from luma.control.pairing import PairingManager, ensure_local_certificate, private_ipv4
from luma.integrations.phone_app import PhoneApp
from luma.control import work_api

ROOT = Path(__file__).parent / 'web'

def lan_addresses():
    """Read local interfaces only. Never infer a publicly reachable device URL."""
    import re
    try:
        import shutil
        if shutil.which('ip'):
            output = subprocess.run(['ip','-j','-4','address','show'], capture_output=True, text=True, timeout=3).stdout
            addresses = [a.get('local','') for i in json.loads(output) for a in i.get('addr_info',[]) if a.get('family') == 'inet']
        else:
            output = subprocess.run(['/sbin/ifconfig'], capture_output=True, text=True, timeout=3).stdout
            addresses = re.findall(r'\binet (\d+\.\d+\.\d+\.\d+)', output)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        addresses = []
    result = []
    for address in addresses:
        try: address = str(private_ipv4(address))
        except ValueError: continue
        if address not in result: result.append(address)
    return result

class ControlContext:
    def __init__(self, agent):
        self.agent = agent
        self.events = deque(maxlen=30)
        self.stop = threading.Event()
        self.pairing = PairingManager(agent.store)
        self.phone_server = None
        self.phone_origin = None
        self.owner_session = secrets.token_urlsafe(32)
        self.cli_token = secrets.token_urlsafe(32)  # this computer's `luma` terminal command, read from a file only the owner can open
        self.lock = threading.RLock()
        self.limits = {}
        self.phone_app = PhoneApp(agent)
        # After a factory reset this Luma has no store left: it stops, and whatever started it (luma.service) starts a
        # fresh one that has met nobody. A test puts its own hook here.
        self.after_reset = lambda: threading.Timer(1.0, lambda: os._exit(75)).start()
        agent.on_result = self.publish

    def publish(self, result):
        result.setdefault('event_id', secrets.token_hex(8))
        self.events.append({'created': time.time(), 'result': result})

    def say(self, text, cancel_event=None):
        event = cancel_event or self.agent.new_turn()
        def play():
            try:
                from luma.orchestrator import speak
                speak(text, self.agent, cancel_event=event, allow_muted=True)
            except Exception as error:
                self.publish({'text':'Voice could not play: ' + str(error)[:250]})
        threading.Thread(target=play, daemon=True).start()

    recording = None  # a Teach session in Luma's browser, while the owner shows Luma a task

    def allowed(self, key, count, seconds=60):
        now = time.monotonic()
        with self.lock:
            self.limits = {k: v for k, v in self.limits.items() if now-v[0] < seconds}
            start, used = self.limits.get(key, (now, 0))
            self.limits[key] = (start, used+1)
            return used < count

    def start_phone(self, host, port=8096):
        host = str(private_ipv4(host))
        if host not in lan_addresses(): raise ValueError('Connect this Mac to your home Wi-Fi first, then choose its local address.')
        with self.lock:
            if self.phone_server: return self.phone_origin
            cert, key = ensure_local_certificate(self.agent.store.db_path.parent / 'phone-tls', host)
            server = make_server(self.agent, port, context=self, phone_host=host)
            try:
                tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                tls.minimum_version = ssl.TLSVersion.TLSv1_2
                tls.load_cert_chain(cert, key)
                server.socket = tls.wrap_socket(server.socket, server_side=True)
            except Exception:
                server.server_close(); raise
            self.phone_origin = f'https://{host}:{server.server_port}'
            self.phone_server = server
            threading.Thread(target=server.serve_forever, daemon=True).start()
            return self.phone_origin


def start_link(ctx, bind='0.0.0.0', port=None, discovery_port=None):
    """Let a paired laptop reach this Luma over Wi-Fi (on the device, or a computer acting as the hub)."""
    from luma.control import link as luma_link
    with ctx.lock:
        if getattr(ctx, 'link_server', None): return link_status(ctx)
        host = luma_link.LinkHost(ctx.agent)
        cert, key = luma_link.certificate(ctx.agent.store.db_path.parent / 'link-tls', lan_addresses())
        server = make_server(ctx.agent, luma_link.LINK_PORT if port is None else port, context=ctx, link=host, bind=bind)
        try:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.minimum_version = ssl.TLSVersion.TLSv1_2
            tls.load_cert_chain(cert, key)
            server.socket = tls.wrap_socket(server.socket, server_side=True)
        except Exception:
            server.server_close(); raise
        host.port = server.server_port
        host.fingerprint = luma_link.fingerprints(cert)[0]
        if os.environ.get('LUMA_LINK_HOST') == '1':  # the device itself: say the code when a computer is looking for it
            def announce(code):
                try:
                    from luma.audio.tts import speak
                    speak('A computer wants to pair with me. The code is ' + ', '.join(' '.join(code[i:i+3]) for i in (0, 3)) + '.')
                except Exception:
                    pass
            host.announce = announce
        ctx.link_discovery = host.start_discovery(luma_link.DISCOVERY_PORT if discovery_port is None else discovery_port, bind='' if bind == '0.0.0.0' else bind)
        ctx.link_server, ctx.agent.link_host = server, host
        from luma.llm import brain
        brain.use_computer(host)  # the device thinks with the paired computer's brain while it's connected
        threading.Thread(target=server.serve_forever, daemon=True, name='luma-link').start()
    return link_status(ctx)


def stop_link(ctx):
    with ctx.lock:
        server = getattr(ctx, 'link_server', None)
        if server:
            server.shutdown(); server.server_close()
            try: ctx.link_discovery.close()
            except Exception: pass
        ctx.link_server = ctx.link_discovery = None
        ctx.agent.link_host = None
        from luma.llm import brain
        brain.use_computer(None)
    return link_status(ctx)


def link_status(ctx):
    agent = ctx.agent
    host = getattr(agent, 'link_host', None)
    device = agent.link.device()
    return {'device': device, 'online': agent.link.online() if device else False,
            'host': {'on': bool(host), 'code': host.code() if host else None, 'name': host.name() if host else None,
                     'peers': host.peers() if host else [], 'laptop_here': host.connected() if host else False, 'addresses': lan_addresses()}}


_account_retry = {'at': 0.0, 'running': False}


def _finish_account_later(agent):
    """An account made while Luma Cloud couldn't be reached joins it in the background, tried every few minutes."""
    if _account_retry['running'] or not agent.cloud.pending_account() or agent.clock() - _account_retry['at'] < 300:
        return
    _account_retry.update(at=agent.clock(), running=True)

    def run():
        try: agent.cloud.finish_pending()
        except Exception: pass
        finally: _account_retry['running'] = False
    threading.Thread(target=run, name='luma-account-retry', daemon=True).start()


_plus_retry = {'at': 0.0, 'running': False}


def _finish_plus_later(agent):
    """A yes to the Super Intelligence that was taken back while Luma Cloud couldn't be reached is taken back there
    too, tried every few minutes until it answers. (It was off at home from the moment they turned it off.)"""
    from luma.llm import plus
    if _plus_retry['running'] or not agent.store.setting(plus.TAKE_BACK) or agent.clock() - _plus_retry['at'] < 300:
        return
    _plus_retry.update(at=agent.clock(), running=True)

    def run():
        try: plus.finish(agent.store, agent.cloud)
        except Exception: pass
        finally: _plus_retry['running'] = False
    threading.Thread(target=run, name='luma-plus-retry', daemon=True).start()


_account_look = {'at': 0.0, 'running': False}
ACCOUNT_LOOK_EVERY = 900  # seconds


def _look_at_account_later(agent):
    """While the app is open, a signed-in Luma looks its account up again every fifteen minutes, in the background. That's
    how it learns they subscribed to Plus (so it can ask, once, about the Super Intelligence) or that a month turned over.
    Nothing new is sent: it's the account look-up Luma Cloud already answers for texting."""
    now = agent.clock()
    if _account_look['running'] or not agent.cloud.connected() or agent.mode == 'kids' or now - _account_look['at'] < 60:
        return
    cached = agent.store.setting('luma_cloud_account') or {}
    if now - float(cached.get('checked') or 0) < ACCOUNT_LOOK_EVERY:
        return
    _account_look.update(at=now, running=True)

    def run():
        try: agent.cloud.account(refresh=True)
        except Exception: pass
        finally: _account_look['running'] = False
    threading.Thread(target=run, name='luma-account-look', daemon=True).start()


def home_payload(agent, owner=True):
    """Everything the Luma Desktop home screen shows, in one request."""
    now = agent.clock()
    if owner:
        _finish_account_later(agent)
        _finish_plus_later(agent)
        _look_at_account_later(agent)
    approvals = []
    for row in agent.store.all('action', 40):
        if row.get('state') != 'pending' or row.get('expires', 0) < now: continue
        item = {k: v for k, v in row.items() if k != 'approval_hash'}
        token = agent.approval_tokens.get(row['id'])
        if owner and token: item['confirm_token'] = token[0]
        approvals.append(item)
    learned = [m for m in agent.store.all('memory', 60) if m.get('source') in {'feedback', 'noticed_in_conversation', 'explicit_user_request'}][:8]
    helpers = agent.helpers.list()
    return {
        'today': agent.today(),
        'zone': getattr(agent.zone, 'key', None),
        'cards': agent.feed.list(40),
        'approvals': approvals,
        'helpers': helpers,
        'ideas': agent.ideas(),
        'activity': agent.activity.view(),
        'threads': agent.thread_list(),
        'rules': agent.rules.all(),
        'learned': learned,
        'connections': {
            'mail': agent.mail.status(),
            'calendar': agent.calendar.status(),
            'browser': {'on': agent.integration_on('browser'), 'available': agent._browser_available()},
            'texting': {'route': agent.message_route, 'enabled': agent.texting_on()},
            'phone_app': None,
            'apps': agent.connectors.list() if owner else [],
            'app_presets': agent.connectors.presets(),
            'chrome': agent.chrome.status() if owner else None,
        },
        'profile': {'name': agent.profile.get('name') or '', 'photo': str(agent.store.setting('owner_photo_at', '') or ''), 'assistant': agent.store.setting('assistant_name') or ''},
        'taught': agent.taught.list() if owner and agent.mode != 'kids' else [],
        'about_done': bool((agent.store.setting('about') or {}).get('asked')) if agent.mode != 'kids' else True,
        'model': {'on': agent.use_model},
        'brain': _brain_status() if owner else None,
        'account': _account(agent) if owner else None,
        'identity': {'soul': agent.store.setting('soul') or '', 'self': agent.store.setting('self_model') or '', 'memory': agent.memory_quota(),
                     'style': agent.store.setting('their_style') or '', 'rapport': _rapport(agent)} if owner and agent.mode != 'kids' else None,
        'later_mail': [{k: r[k] for k in ('id', 'to', 'subject', 'send_at')} for r in agent.later_mail()] if owner and agent.mode != 'kids' else [],
        'glance': _glance(agent) if owner and agent.mode != 'kids' else None,
        'signup': agent.signup_status() if owner and agent.mode != 'kids' else {'done': True},
        'natural_voice': _natural_voice(agent) if owner else None,
        'talk': _talk(agent) if owner and agent.mode != 'kids' else None,
    }


def _rapport(agent):
    """How to be with them, as the app shows it: each line in plain words, with their own words as the reason."""
    from luma.agent import learned
    return learned.rows(agent)   # with the words of theirs Luma picked up and what it changed about itself


def _natural_voice(agent):
    """Where the new expressive voice is: off, getting ready, ready (and whether it can laugh), or resting after a problem."""
    try:
        from luma.audio import natural
        return {**natural.voice().status(), 'mode': agent.store.setting('natural_voice') or natural.DEFAULT_MODE,
                'choice': agent.store.setting('natural_voice_engine') or 'expressive'}
    except Exception as error:
        return {'supported': False, 'state': 'off', 'note': str(error)[:120]}


def _glance(agent):
    """What floats around the home canvas: the latest things Luma remembered and made."""
    memories = [{'id': m['id'], 'text': m['text'][:160], 'created': m.get('created'), 'source': m.get('source')}
                for m in agent.store.kept(40) if m.get('text') and not m.get('news')][:8]
    files = agent.store.all('file', 200)
    return {'memories': memories, 'files': {'count': len(files), 'docs': sum(1 for f in files if f.get('kind') in {'docx', 'pdf', 'deck', 'pptx'}),
                                            'recent': [{'id': f['id'], 'title': f.get('title') or f.get('name'), 'kind': f.get('kind')} for f in files[:4]]}}


def _account(agent):
    """Who's signed in to Luma here (never the credential itself). has_account: everyone needs one to get in, made
    with an email and a password; pending while Luma Cloud hasn't answered yet (it joins by itself)."""
    creds = agent.cloud.credentials or {}
    account = (agent.cloud.cached_account() or agent.store.setting('luma_cloud_account') or {}) if creds.get('email') else (agent.cloud.cached_account() or {})
    pending = agent.cloud.pending_account() or {}
    phone = str(creds.get('phone') or '')
    return {'signed_in': agent.cloud.signed_in(), 'name': creds.get('name') or pending.get('name') or '', 'phone': ('•••• ' + phone[-4:]) if phone else '',
            'plan': account.get('plan') or 'free', 'lock': bool(agent.store.setting('lock_touchid', False)),
            'has_account': agent.cloud.has_account() or agent.mode == 'kids', 'email': creds.get('email') or pending.get('email') or '',
            'pending': bool(pending) and not creds.get('email'), 'problem': pending.get('problem') or ''}


def _brain_status():
    from luma.llm import brain
    return brain.status()


def make_server(agent, port=8095, *, context=None, phone_host=None, link=None, bind=None):
    root_context = context is None
    ctx = context or ControlContext(agent)
    linked = link is not None  # Luma Link: a paired laptop's window, over HTTPS, as the owner
    companion = phone_host is not None and not linked

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, *args): pass

        def authorities(self):
            port = self.server.server_port
            if linked: return {f'{h}:{port}' for h in ['127.0.0.1','localhost','luma.local',*lan_addresses()]}
            return {f'{phone_host}:{port}'} if companion else {f'127.0.0.1:{port}', f'localhost:{port}'}

        def valid_host(self): return self.headers.get('Host') in self.authorities()

        def valid_origin(self):
            scheme = 'https' if companion or linked else 'http'
            return self.headers.get('Origin') in {f'{scheme}://{a}' for a in self.authorities()}

        def bearer(self):
            auth = self.headers.get('Authorization','')
            return auth[7:].strip() if auth.startswith('Bearer ') else None

        def cli_ok(self):
            """The `luma` command in this computer's terminal: loopback only, with the token from the owner-only file."""
            token = self.bearer()
            return (not companion and not linked and self.client_address[0] in {'127.0.0.1', '::1'} and bool(token)
                    and secrets.compare_digest(token, ctx.cli_token))

        def send_file(self, data, kind, name, inline=False, csp=None):
            self.send_response(200)
            safe = ''.join(c for c in name if c.isalnum() or c in '-_.') or 'luma-file'
            headers = {'Content-Type': kind, 'Content-Length': str(len(data)), 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                       'Referrer-Policy': 'no-referrer', 'Content-Disposition': 'inline' if inline else f'attachment; filename="{safe}"'}
            if csp: headers['Content-Security-Policy'] = csp
            for k, v in headers.items(): self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def read_json(self, limit):
            size = int(self.headers.get('Content-Length') or 0)
            if not 0 < size <= limit: raise ValueError('Request too large')
            data = json.loads(self.rfile.read(size) or b'{}')
            if not isinstance(data, dict): raise ValueError('Expected an object')
            return data

        def authenticated(self):
            if linked:
                cookies = SimpleCookie()
                try: cookies.load(self.headers.get('Cookie', ''))
                except Exception: cookies = SimpleCookie()
                token = cookies.get('luma_link')
                return bool(link.peer(token.value if token else None) or link.peer(self.bearer()))
            cookies = SimpleCookie()
            try: cookies.load(self.headers.get('Cookie', ''))
            except Exception: return False
            token = cookies.get('luma_phone' if companion else 'luma_owner')
            if not token: return False
            return bool(ctx.pairing.authenticate(token.value)) if companion else secrets.compare_digest(token.value, ctx.owner_session)

        def send(self, data, status=200, kind='application/json', *, owner_cookie=False, phone_token=None):
            encoded = json.dumps(data, ensure_ascii=False).encode() if kind=='application/json' else data
            self.send_response(status)
            for k, v in {'Content-Type':kind, 'Content-Length':str(len(encoded)), 'Cache-Control':'no-store', 'X-Content-Type-Options':'nosniff', 'Referrer-Policy':'no-referrer', 'X-Frame-Options':'DENY', 'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: https:; connect-src 'self'; frame-src 'self' https:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}.items(): self.send_header(k,v)
            if owner_cookie: self.send_header('Set-Cookie',f'luma_owner={ctx.owner_session}; HttpOnly; SameSite=Strict; Path=/')
            if phone_token: self.send_header('Set-Cookie',f'luma_phone={phone_token}; HttpOnly; Secure; SameSite=Strict; Max-Age=2592000; Path=/')
            self.end_headers()
            self.wfile.write(encoded)

        def chrome_extension(self, path):
            # Only the extension itself (or a tool with no Origin at all) may pair; a web page always sends its own Origin.
            origin=self.headers.get('Origin') or ''
            if origin and not origin.startswith('chrome-extension://'): return self.send({'error':'Only Luma for Chrome can pair.'},403)
            if not ctx.allowed(('ext',self.client_address[0]),60 if path.endswith('done') else 8): return self.send({'error':'Too many tries. Wait one minute.'},429)
            try: data=json.loads(self.rfile.read(min(int(self.headers.get('Content-Length') or 0),200_000)) or b'{}')
            except Exception: return self.send({'error':'Bad request'},400)
            if path.endswith('pair'):
                try: return self.send({'token':agent.chrome.pair(data.get('code'))})
                except ValueError as error: return self.send({'error':str(error)},403)
            token=(parse_qs(urlsplit(self.path).query).get('token') or [''])[0]
            if not agent.chrome.valid(token): return self.send({'error':'Pair Luma for Chrome again.'},403)
            agent.chrome.done(data.get('id'),data.get('result'))
            return self.send({'ok':True})

        def redirect(self, location):
            self.send_response(302)
            self.send_header('Location', location)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_GET(self):
            if not self.valid_host(): return self.send({'error':'Invalid device host'},403)
            path = urlsplit(self.path).path
            if linked and path.startswith('/link/'):
                return self.link_get(path)
            if path=='/api/ext/next' and not companion and not linked:
                # Luma for Chrome keeps this one request open; its paired token is its pass, not a cookie.
                token=(parse_qs(urlsplit(self.path).query).get('token') or [''])[0]
                if not agent.chrome.valid(token): return self.send({'error':'Pair Luma for Chrome again.'},403)
                return self.send({'command':agent.chrome.next(25)})
            static = {'/':('index.html','text/html'), '/app.js':('app.js','text/javascript'), '/companion.js':('companion.js','text/javascript'), '/style.css':('style.css','text/css'),
                      '/orb.js':('orb.js','text/javascript'),   # Luma as a drop of liquid light: one small file both apps draw it with
                      '/connect.js':('connect.js','text/javascript'), '/connect.css':('connect.css','text/css'),   # Your home, connected: one screen both apps draw
                      '/setup.js':('setup.js','text/javascript'), '/setup.css':('setup.css','text/css'),   # setting up on a computer: the first screen, and Getting started
                      '/phone/':('phone/index.html','text/html'), '/phone/phone.js':('phone/phone.js','text/javascript'), '/phone/phone.css':('phone/phone.css','text/css'),
                      '/phone/manifest.webmanifest':('phone/manifest.webmanifest','application/manifest+json'),
                      '/desktop/':('desktop/index.html','text/html'), '/desktop/desktop.js':('desktop/desktop.js','text/javascript'), '/desktop/desktop.css':('desktop/desktop.css','text/css')}
            if path=='/desktop': return self.redirect('/desktop/')
            if path=='/phone': return self.redirect('/phone/')
            if path in {'/phone/home.jpg','/phone/device.jpg','/phone/device.webp','/phone/icon.png','/desktop/night.jpg'}:
                return self.send((ROOT/path.removeprefix('/')).read_bytes(),kind={'webp':'image/webp','png':'image/png'}.get(path.rsplit('.',1)[-1],'image/jpeg'))
            if path=='/desktop/logo':
                # Drop your own logo at web/desktop/brand/logo.png and Luma Desktop uses it everywhere.
                custom = ROOT/'desktop'/'brand'/'logo.png'
                if custom.is_file(): return self.send(custom.read_bytes(),kind='image/png')
                svg = ROOT/'desktop'/'brand'/'logo.svg'
                if svg.is_file(): return self.send(svg.read_bytes(),kind='image/svg+xml')
                return self.send((ROOT/'desktop'/'mascot.svg').read_bytes(),kind='image/svg+xml')
            if re.fullmatch(r'/desktop/characters/[a-z-]{2,30}\.png', path) and (ROOT/path.removeprefix('/')).is_file():
                return self.send((ROOT/path.removeprefix('/')).read_bytes(),kind='image/png')
            if path in {'/desktop/fonts/geist.woff2','/desktop/fonts/instrument-serif.woff2','/desktop/fonts/instrument-serif-italic.woff2'}:
                return self.send((ROOT/path.removeprefix('/')).read_bytes(),kind='font/woff2')
            if path in static and not (companion and path.startswith('/desktop/')):
                file, kind = static[path]
                return self.send((ROOT/file).read_bytes(),kind=kind+'; charset=utf-8',owner_cookie=path in {'/','/desktop/','/phone/'} and not companion and not linked)
            if path=='/api/connect/oauth/callback' and not companion:
                # The app's sign-in page sends the owner's browser back here; the one-time state proves it's the sign-in Luma started.
                q=parse_qs(urlsplit(self.path).query)
                try:
                    app=agent.connectors.sign_in_finish((q.get('state') or [''])[0],(q.get('code') or [''])[0])
                    agent.enable('connectors',True)
                    then=app.get('then_url')
                    if isinstance(then,str) and then.startswith('https://'):
                        # "Connect my Gmail": signed in to the hub, now straight on to Google's own Allow page. Step two of two.
                        go=html.escape(then,quote=True)
                        page=(f"<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=\"1;url={go}\"><title>Almost there</title>"
                              f"<body style='font:16px -apple-system,sans-serif;display:grid;place-items:center;height:90vh'><div><h2>Signed in. One more: {html.escape(app.get('then_app') or 'the app')}.</h2>"
                              f"<p>Opening its page now. Press Allow and you're done. <a href=\"{go}\">Open it</a></p></div>")
                    else:
                        page=f"<!doctype html><meta charset=utf-8><title>Connected</title><body style='font:16px -apple-system,sans-serif;display:grid;place-items:center;height:90vh'><div><h2>{html.escape(app['name'])} is connected to Luma.</h2><p>You can close this tab and go back to Luma.</p></div>"
                except Exception as error:
                    page=f"<!doctype html><meta charset=utf-8><title>Not connected</title><body style='font:16px -apple-system,sans-serif;display:grid;place-items:center;height:90vh'><div><h2>That didn't connect.</h2><p>{html.escape(str(error)[:200])}</p></div>"
                return self.send(page.encode(),kind='text/html; charset=utf-8')
            if path=='/house/back':
                # Home Assistant's sign-in page sends the owner's browser back here with a one-time code (luma.agent.house).
                # The state proves it's the sign-in Luma started from the app, so this page needs no pairing of its own.
                q=parse_qs(urlsplit(self.path).query)
                try:
                    agent.house.ha_finish((q.get('state') or [''])[0],(q.get('code') or [''])[0])
                    agent.enable('home_assistant',True)
                    n=len(agent.house.usable())
                    page=(f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Connected</title>"
                          f"<body style='font:17px -apple-system,sans-serif;display:grid;place-items:center;height:90vh;margin:0 24px;text-align:center'><div>"
                          f"<h2>Your home is connected.</h2><p>Luma found {n} thing{'' if n==1 else 's'} it can use. That's it: it stays connected.</p>"
                          f"<p>Close this and go back to Luma.</p></div>")
                except Exception as error:
                    page=(f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Not connected</title>"
                          f"<body style='font:17px -apple-system,sans-serif;display:grid;place-items:center;height:90vh;margin:0 24px;text-align:center'><div>"
                          f"<h2>That didn't connect.</h2><p>{html.escape(str(error)[:200])}</p></div>")
                return self.send(page.encode(),kind='text/html; charset=utf-8')
            if path=='/api/session': return self.send({'viewer':'phone' if companion else 'owner', 'paired':self.authenticated(),
                                                      # which build of Luma is answering, so a newly installed app can replace an old one still running
                                                      'build':os.environ.get('LUMA_APP_BUILD',''), 'pid':os.getpid() if not companion else None})
            if path.startswith('/api/work/view/'): return work_api.serve_view(agent, path, self.send, self.send_file)
            if path.startswith('/api/work/') and (self.cli_ok() or self.authenticated()):
                return work_api.get(agent, path, urlsplit(self.path).query, self.send, self.send_file, viewer='phone' if companion else 'owner')
            if not self.authenticated(): return self.send({'error':'Pair this phone from the Mac, or reopen the local owner controls.'},401)
            if path.startswith('/files/'):
                row = agent.store.get('file', path[len('/files/'):])
                files = (agent.files_dir).resolve()
                as_pdf = 'as=pdf' in (urlsplit(self.path).query or '')
                if as_pdf and row and not row.get('pdf'): return self.send({'error':'File not found'},404)
                target = Path(row['pdf' if as_pdf else 'path']).resolve() if row else None
                if not row or files not in target.parents or not target.is_file(): return self.send({'error':'File not found'},404)
                data = target.read_bytes()
                self.send_response(200)
                kind = {'.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
                        '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                        '.pdf': 'application/pdf', '.html': 'text/html; charset=utf-8', '.wav': 'audio/wav', '.ics': 'text/calendar; charset=utf-8'}.get(target.suffix, 'application/octet-stream')
                safe = ''.join(c for c in row['name'] if c.isalnum() or c in '-_.') or 'luma-file'
                if as_pdf: safe = safe.rsplit('.', 1)[0] + '.pdf'
                headers = {'Content-Type': kind, 'Content-Length': str(len(data)), 'Content-Disposition': f'attachment; filename="{safe}"',
                           'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}
                if target.suffix == '.html' and 'view=1' in (urlsplit(self.path).query or ''):
                    # A Luma-made app, shown inside Luma: its own sandbox, no network, no way to reach Luma's controls.
                    headers.update({'Content-Disposition': 'inline', 'Content-Security-Policy': "sandbox allow-scripts allow-downloads; default-src 'none'; "
                                    "script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'self'"})
                for k, v in headers.items(): self.send_header(k, v)
                self.end_headers()
                return self.wfile.write(data)
            if path=='/api/insights':
                from luma.agent import insights
                return self.send(insights.overview(agent))
            if path=='/api/audit':
                # What Luma was asked to do and what happened, newest first: kept on this device, for the owner to read.
                return self.send({'audit': agent.audit_log(200)})
            if path=='/api/activity':
                # keep_awake: this computer is the paired Luma's hands, so Luma Desktop keeps it from dozing off (switch it off in What Luma can do here).
                hands=bool(agent.link.device()) and agent.link.computer.settings()['awake']
                return self.send({'activity':agent.activity.view(),'recent':agent.activity.recent[:5],'due_soon':agent.due_soon(),'keep_awake':hands})
            if path=='/api/activity/shot':
                image=agent.activity.image()
                if not image: return self.send({'error':'No picture yet'},404)
                return self.send(image,kind='image/jpeg')
            if path=='/api/photo':
                photo=agent.store.setting('owner_photo','')
                if not photo: return self.send({'error':'No photo yet'},404)
                return self.send(base64.b64decode(photo),kind='image/jpeg')
            if path=='/api/skills':
                if companion or agent.mode=='kids': return self.send({'error':'Manage skills on the Mac.'},403)
                return self.send({'skills':agent.skill_notes.list(),'folder':str(agent.skill_notes.folder)})
            if path=='/api/setup':
                # Setting up on this computer: what's really set up, so each row ticks itself (luma.control.setup). `?mac=1` also
                # asks macOS whether it lets Luma control this Mac. Only here: never a phone, never kids mode.
                if companion or linked or agent.mode=='kids': return self.send({'error':'Set Luma up on the computer itself.'},403)
                from luma.control import setup as setting_up
                return self.send({'setup':setting_up.view(agent, check=(parse_qs(urlsplit(self.path).query).get('mac') or [''])[0]=='1')})
            if path=='/api/computer':
                # What Luma may do on this computer when the device asks: set here, never from the phone.
                if companion or agent.mode=='kids': return self.send({'error':'Change this on the computer itself.'},403)
                return self.send(agent.link.computer.status())
            if path=='/api/browser/frame':
                # What Luma's browser shows right now, for the browser view in Luma's window.
                if companion or agent.mode=='kids': return self.send({'error':'Open the browser on the Mac.'},403)
                if not agent.integration_on('browser') or not agent.browser: return self.send({'frame':None})
                have=parse_qs(urlsplit(self.path).query).get('have',[None])[0]
                try: return self.send({'frame':agent.browser.frame(have)})
                except Exception as error: return self.send({'frame':None,'error':str(error)[:200]})
            if path=='/api/news':
                # The News page: what's new right now, by section or search.
                if agent.mode=='kids': return self.send({'error':'News is for grown-ups.'},403)
                q=parse_qs(urlsplit(self.path).query)
                one=lambda k: (q.get(k) or [''])[0]
                hours=one('hours')
                return self.send(agent.news_feed(topic=one('topic') or None, hours=int(hours) if hours.isdigit() else None, query=one('q') or None))
            if path=='/api/tts':
                # Luma's own voice (Kokoro, on this computer): one sentence at a time for the window to play.
                if companion: return self.send({'error':'Voice plays on the Mac.'},403)
                text=(parse_qs(urlsplit(self.path).query).get('text') or [''])[0].strip()[:600]
                if not text: return self.send({'error':'Nothing to say.'},400)
                try:
                    import tempfile
                    from luma.audio.tts import synthesize
                    from luma.audio.tts import silence
                    with tempfile.TemporaryDirectory() as folder:
                        out=os.path.join(folder,'say.wav')
                        prefs=agent.voice_preferences if isinstance(agent.voice_preferences,dict) else {}
                        try: synthesize(text,out,voice=prefs.get('voice') or 'luma',speed=prefs.get('speed'))
                        except ValueError as empty:
                            if 'empty' not in str(empty): raise
                            silence(out)  # only an emoji or a mark: a beat of quiet, not an error
                        with open(out,'rb') as f: return self.send(f.read(),kind='audio/wav')
                except Exception as error:
                    return self.send({'error':"Luma's natural voice isn't ready yet: "+str(error)[:120]},503)
            if path=='/api/today':
                from luma.control import today
                return self.send(today.payload(agent))
            if path=='/api/who':
                from luma.agent import who
                return self.send({'who':who.people(agent)})
            if path=='/api/backup':
                # Where backups go and when the last one was made (luma.memory.backup). Shown only on the computer Luma
                # runs on: a phone or a paired computer is told nothing about this computer's folders.
                if companion or linked or agent.mode=='kids': return self.send({'backup':None})
                from luma.memory import backup
                return self.send({'backup':backup.view()})
            if path=='/api/welcome':
                # The answers they gave when they ordered, if any are waiting for their yes (luma.agent.welcome).
                from luma.agent import welcome
                waiting=welcome.waiting(agent) if agent.mode!='kids' else None
                return self.send({'welcome':{'waiting':waiting,'ask':welcome.ASK if waiting else None}})
            if path=='/api/homes':
                # Home to home (luma.agent.homes): whether it's on, the homes linked and what's waiting. Never a key.
                from luma.agent import homes
                return self.send({'homes':homes.view(agent) if agent.mode!='kids' else {'on':False,'homes':[],'waiting':[],'kinds':[]}})
            if path=='/api/house':
                # Your home (luma.agent.house): the hubs connected once and the devices found. Names and kinds only, never a pass.
                if agent.mode=='kids': return self.send({'house':{}})
                return self.send({'house':{**agent.house.view(),'on':agent.integration_on('home_assistant')}})
            if path=='/api/vault':
                # The memory vault (luma.memory.vault): the yes screen's words, whether the yes is on record, and counts.
                # Never a key, a record's name or anything that was said.
                from luma.memory import vault
                if agent.mode=='kids': return self.send({'vault':{'on':False,'words':vault.WORDS,'records':0,'keeping':0,'keeping_all':False,'emptying':False,'trouble':False,'pushed_at':None}})
                return self.send({'vault':vault.view(agent)})
            if path=='/api/yes':
                # What Luma may do without asking, the sign-ins it holds (never a password), and what's waiting for a confirm.
                from luma.agent import yeses
                return self.send({'yes':yeses.view(agent) if agent.mode!='kids' else {'standing':[],'signins':[],'waiting':[],'phone':False,'keys':{'set':False,'open_until':0,'hours':5}}})
            if path=='/api/wifi':
                # Which Wi-Fi the device is on, and (asked for) the networks around it, to switch from the phone or computer.
                if agent.mode=='kids': return self.send({'error':'Switch to adult mode to change Wi-Fi.'},403)
                from luma.hardware.wifi import Wifi, WifiError
                wifi=Wifi()
                try:
                    out={'wifi':wifi.status()}
                    if out['wifi'].get('available') and parse_qs(urlsplit(self.path).query).get('scan')==['1']: out['networks']=wifi.scan()
                except WifiError as error: return self.send({'error':str(error)},503)
                return self.send(out)
            if path in ('/api/memory/folder','/api/space'):
                # The memory folder and what could go to make room: from the computer or the owner's phone, never in kids mode.
                if agent.mode=='kids': return self.send({'error':'Switch to adult mode to see memories.'},403)
                from luma.agent import memory_folder
                return self.send(memory_folder.folder(agent) if path=='/api/memory/folder' else memory_folder.space(agent))
            if path=='/api/storage':
                # The storage screen: how full, what's using the room, the biggest things, what could go, and the database's own
                # check. From the computer or the owner's paired phone; kids mode gets nothing personal.
                from luma.memory import storage
                return self.send(storage.summary(agent))
            if path=='/api/home':
                if agent.mode=='kids': return self.send({'kids':True,'today':agent.today(),'ideas':[],'cards':[],'approvals':[]})
                payload=home_payload(agent, owner=not companion)
                payload['connections']['phone_app']=ctx.phone_app.status() if not companion else None
                payload['events']=list(ctx.events)[-20:]
                payload['status']=agent.status()
                return self.send(payload)
            if path.startswith('/api/threads/'):
                ident=path[len('/api/threads/'):]
                if ident not in agent.transcripts: return self.send({'error':'That chat is gone.'},404)
                return self.send({'id':ident,'title':agent.thread_titles.get(ident),'messages':agent.transcripts[ident]})
            if path=='/api/state':
                adult = agent.mode!='kids'
                actions = [{k:v for k,v in r.items() if k!='approval_hash'} for r in agent.store.all('action',30)] if adult else []
                about_data = (agent.store.setting('about') or {}) if adult and not companion else {}
                return self.send({'viewer':'phone' if companion else 'owner', 'status':agent.status(), 'household':{'timers':agent.household.timers(mode=agent.mode),'records':agent.household.records(mode=agent.mode),'recipes':agent.household.recipes(mode=agent.mode),'briefing':agent.household.briefing(mode=agent.mode)}, 'workflows':agent.workflows.list() if adult else [], 'local_grocery_lists':agent.store.all('grocery_list',20) if adult else [], 'memories':agent.store.kept(300) if adult else [], 'contacts':agent.contacts.list() if adult else [], 'message_drafts':agent.store.all('phone_draft',20) if adult else [], 'sms_receipts':agent.store.all('sms_receipt',30) if adult else [], 'grocery_receipts':agent.store.all('grocery_receipt',15) if adult else [], 'tasks':agent._run('tasks.list',{})['tasks'], 'routines':[r for r in agent.store.all('routine') if r.get('mode','friend')==agent.mode], 'actions':actions, 'events':list(ctx.events)[-20:] if adult else [], 'booking_services':agent.bookings.services() if adult else [], 'files':[{'id':f['id'],'name':f['name'],'url':'/files/'+f['id'],'pdf_url':'/files/'+f['id']+'?as=pdf' if f.get('pdf') else None,'kind':f.get('kind'),'title':f.get('title'),'slides':f.get('slides'),'theme':f.get('theme'),'outline':f.get('outline'),'app':f.get('app'),'seconds':f.get('seconds'),'script':f.get('script'),'created':f.get('created')} for f in agent.store.all('file',40)] if adult else [], 'phone':{'origin':ctx.phone_origin, 'addresses':lan_addresses() if not companion and not ctx.phone_origin else [], 'devices':ctx.pairing.list_devices() if not companion and adult else []}, 'phone_app':ctx.phone_app.status() if adult and not companion else None, 'about':about_data})
            return self.send({'error':'Not found'},404)

        def link_get(self, path):
            q = parse_qs(urlsplit(self.path).query)
            if path == '/link/ping':
                return self.send({'ok': bool(link.peer(self.bearer())), 'name': link.name()})
            if path == '/link/enter':
                # The laptop's window, coming in with its one-minute ticket: a 30-day session, then the device's own Luma.
                session = link.redeem((q.get('ticket') or [''])[0])
                if not session: return self.send({'error': 'That link expired. Open Luma on your laptop again.'}, 403)
                self.send_response(302)
                self.send_header('Location', '/desktop/')
                self.send_header('Set-Cookie', f'luma_link={session}; HttpOnly; Secure; SameSite=Strict; Max-Age=2592000; Path=/')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            peer = link.peer(self.bearer())
            if not peer: return self.send({'error': 'Pair this computer with your Luma first.'}, 403)
            if path.startswith('/link/work/'):  # a paired laptop's terminal, running projects on the device
                return work_api.get(agent, '/api/work/' + path[len('/link/work/'):], urlsplit(self.path).query, self.send, self.send_file, viewer='laptop')
            if path == '/link/hands/next':
                return self.send({'job': link.next(25)})
            return self.send({'error': 'Not found'}, 404)

        def link_post(self, path):
            if not ctx.allowed(('link', self.client_address[0]), 6 if path == '/link/pair' else 600): return self.send({'error': 'Too many tries. Wait a minute.'}, 429)
            try: data = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length') or 0), 4_000_000)) or b'{}')
            except Exception: return self.send({'error': 'Bad request'}, 400)
            if path == '/link/pair':
                try: return self.send(link.pair(data.get('code'), data.get('name')))
                except ValueError as error: return self.send({'error': str(error)}, 403)
            peer = link.peer(self.bearer())
            if not peer: return self.send({'error': 'Pair this computer with your Luma first.'}, 403)
            if path == '/link/ticket': return self.send({'ticket': link.ticket(peer['id'])})
            if path.startswith('/link/work/'): return work_api.post(agent, '/api/work/' + path[len('/link/work/'):], data, self.send, viewer='laptop')
            if path == '/link/memory/sync': return self.send({'memories': link.sync(data.get('memories'))})
            if path == '/link/house/take':
                try: return self.send(link.take_house(data.get('house')))
                except ValueError as error: return self.send({'error': str(error)}, 400)
            if path == '/link/hands/done':
                link.done(data.get('id'), data.get('result'))
                return self.send({'ok': True})
            return self.send({'error': 'Not found'}, 404)

        def do_POST(self):
            path = urlsplit(self.path).path
            if linked and path.startswith('/link/') and self.valid_host():
                return self.link_post(path)
            if path in {'/api/ext/pair','/api/ext/done'} and not companion and self.valid_host():
                return self.chrome_extension(path)
            if path.startswith('/api/work/') and self.valid_host() and self.cli_ok():
                try: data = self.read_json(36_000_000)
                except Exception: return self.send({'error':'Bad request'},400)
                return work_api.post(agent, path, data, self.send)
            if not self.valid_host() or not self.valid_origin(): return self.send({'error':'Device origin required'},403)
            pairing = companion and path=='/api/phone/pair'
            if not pairing and not self.authenticated(): return self.send({'error':'Unauthorized device request'},403)
            # Driving the browser by hand is many small requests, so it has its own, larger allowance.
            driving = path=='/api/browser/drive'
            live = path in {'/api/live/frame','/api/live/stop'}  # the camera sends a picture every couple of seconds while Luma watches
            bucket, allowance = ('pair',10) if pairing else ('drive',900) if driving else ('live',150) if live else ('request',90)
            if not ctx.allowed((bucket, self.client_address[0]), allowance): return self.send({'error':'Too many requests. Wait one minute.'},429)
            if path=='/api/work/upload_video':
                # A video for a project, streamed straight to disk (phones film big). The window only.
                if companion or agent.mode=='kids': return self.send({'error':'Add videos on the Mac.'},403)
                if not self.headers.get('Content-Type','').split(';')[0].strip().startswith('video/'): return self.send({'error':'Send a video.'},415)
                try: size=int(self.headers.get('Content-Length','0') or 0)
                except ValueError: return self.send({'error':'Send the video again.'},411)
                query=parse_qs(urlsplit(self.path).query)
                name=re.sub(r'[^\w .()-]','_',query.get('name',['video.mp4'])[0]).strip()[:120] or 'video.mp4'
                try:
                    eng=work_api.engine(agent); pid=query.get('id',[''])[0]
                    eng.projects.write_stream(pid,f'uploads/{name}',self.rfile,size)
                    return self.send({'project':work_api.view(eng,eng.projects.get(pid),detail=True,agent=agent)})
                except ValueError as error: return self.send({'error':str(error)[:200]},400)
            if path.startswith('/api/work/'):
                # Projects: the window and a paired phone. Uploads are bigger than other requests.
                try: data = self.read_json(36_000_000)
                except Exception: return self.send({'error':'Bad request'},400)
                return work_api.post(agent, path, data, self.send, viewer='phone' if companion else 'owner')
            if path=='/api/live/frame':
                # Live view: one small picture from the camera, now. Kept in memory for a moment, never saved.
                if companion: return self.send({'error':'Show Luma your camera in the Luma app.'},403)
                if self.headers.get('Content-Type','').split(';')[0].strip()!='image/jpeg': return self.send({'error':'Send the camera picture as a JPEG.'},415)
                try: size=int(self.headers.get('Content-Length','0') or 0)
                except ValueError: return self.send({'error':'Send the picture again.'},411)
                if not 0<size<=600_000:
                    if 0<size<=4_000_000: self.rfile.read(size)  # read it first, so the app hears "too big" instead of a dropped connection
                    return self.send({'error':'That camera picture is too big.'},413)
                frame=self.rfile.read(size)
                query=parse_qs(urlsplit(self.path).query)
                question=query.get('q',[''])[0][:500]
                thread=query.get('thread',['main'])[0]
                try: result=agent.live_frame(frame,question,thread=thread if thread in agent.threads else 'main')
                except ValueError as error: return self.send({'error':str(error)[:200]},400)
                if result.get('alert') or question: ctx.publish(dict(result))  # other windows (and the speaker) hear it too
                return self.send(result)
            if path=='/api/live/stop':
                return self.send(agent.live_stop())
            if path=='/api/see':
                # A photo the owner shared, looked at locally. Big, so raw bytes like a recording.
                if companion: return self.send({'error':'Share photos with Luma on the Mac.'},403)
                kinds={'image/jpeg','image/png','image/webp','image/gif','image/heic','image/heif'}
                kind=self.headers.get('Content-Type','').split(';')[0].strip()
                if kind not in kinds: return self.send({'error':'Send a photo (JPEG, PNG, HEIC, WebP or GIF).'},415)
                try: size=int(self.headers.get('Content-Length','0') or 0)
                except ValueError: return self.send({'error':'Send the photo again.'},411)
                if not 0<size<=40_000_000: return self.send({'error':'That photo is too big. Keep it under about 40 MB.'},413)
                image=self.rfile.read(size)
                if kind in {'image/heic','image/heif'}:
                    from luma.skills.vision import as_jpeg
                    try: image=as_jpeg(image,kind)
                    except Exception as error: return self.send({'error':str(error)[:200] if isinstance(error,ValueError) else "I couldn't open that HEIC photo. Save it as JPEG and share it again."},415)
                question=parse_qs(urlsplit(self.path).query).get('q',[''])[0][:500]
                thread=parse_qs(urlsplit(self.path).query).get('thread',['main'])[0]
                thumb=self.headers.get('X-Luma-Thumb') or None  # a small copy for the chat history
                result=agent.see(image,question,thread=thread if thread in agent.threads else 'main',thumb=thumb)
                ctx.publish(result)
                return self.send(result)
            if path=='/api/listen':
                # A short recording from Luma's window becomes text, right here on this computer.
                if companion: return self.send({'error':'Talk to Luma on the Mac, or in the Luma phone app.'},403)
                kinds={'audio/webm':'.webm','audio/ogg':'.ogg','audio/wav':'.wav','audio/mp4':'.m4a'}
                kind=self.headers.get('Content-Type','').split(';')[0].strip()
                if kind not in kinds: return self.send({'error':'Send audio.'},415)
                try: size=int(self.headers.get('Content-Length','0') or 0)
                except ValueError: return self.send({'error':'Send the recording again.'},411)
                if not 0<size<=8_000_000: return self.send({'error':'That recording is too long. Keep it under a minute.'},413)
                clip=self.rfile.read(size)
                # ?for=partial: the words so far, shown while you talk. ?for=wake: is that "Hey Luma"? One quick pass each.
                purpose=parse_qs(urlsplit(self.path).query).get('for',[''])[0]
                try:
                    from luma.audio.stt import transcribe_clip
                except ImportError:
                    return self.send({'error':"I can't hear on this computer yet: my hearing is still being set up. Close Luma and open it again and it finishes by itself. Typing works meanwhile."},503)
                from luma.audio.backchannel import clean
                try: return self.send({'text':clean(transcribe_clip(clip,kinds[kind],quick=purpose in {'partial','wake'},keep=('bye',)))})
                except Exception as error: return self.send({'error':"I couldn't make out that recording. "+str(error)[:160]},500)
            if self.headers.get('Content-Type','').split(';')[0]!='application/json': return self.send({'error':'JSON required'},415)
            try:
                size = int(self.headers.get('Content-Length','0'))
                if not 0<size<=(80_000 if path=='/api/skills/add' else 12000): return self.send({'error':'Request exceeds limit'},413)
                data = json.loads(self.rfile.read(size))
                if not isinstance(data,dict): raise ValueError('Expected an object')
                if pairing:
                    result = ctx.pairing.pair(data.get('token'),data.get('name'))
                    return self.send({'paired':True,'device':result['device']},phone_token=result['token'])
                if path.startswith('/api/phone-app/'):
                    if companion or agent.mode=='kids': return self.send({'error':'Connect phones from Luma itself, in adult mode.'},403)
                    if path=='/api/phone-app/pair': result=ctx.phone_app.start_pairing(agent.profile.get('name') or 'Luma')
                    elif path=='/api/phone-app/remove': result=ctx.phone_app.remove(str(data.get('id','')))
                    else: return self.send({'error':'Not found'},404)
                elif path.startswith('/api/phone/'):
                    if companion or agent.mode=='kids': return self.send({'error':'Phone management is available only on the Mac owner controls.'},403)
                    if path=='/api/phone/start': result={'origin':ctx.start_phone(data.get('host'))}
                    elif path=='/api/phone/invite':
                        if not ctx.phone_origin: raise ValueError('Start the home Wi-Fi connection first.')
                        import qrcode
                        from qrcode.image.svg import SvgPathFillImage
                        invite = ctx.pairing.create_invite()
                        url = ctx.phone_origin+'/#pair='+invite['token']
                        svg = qrcode.make(url,image_factory=SvgPathFillImage).to_string()
                        result={'url':url,'expires_at':invite['expires_at'],'qr':'data:image/svg+xml;base64,'+base64.b64encode(svg).decode()}
                    elif path=='/api/phone/revoke': result={'revoked':ctx.pairing.revoke(data.get('id'))}
                    else: return self.send({'error':'Not found'},404)
                elif path in {'/api/skills/add','/api/skills/remove'}:
                    # SKILL.md guidance. Adding one waits for the owner's yes on the approval card; removing one doesn't need it.
                    if companion or agent.mode=='kids': return self.send({'error':'Manage skills on the Mac.'},403)
                    if path=='/api/skills/add': result=agent.propose('skills.install',{'content':str(data.get('content') or '')})
                    else: result=agent.skill_notes.remove(data.get('name'))
                elif path=='/api/setup':
                    if companion or linked or agent.mode=='kids': return self.send({'error':'Set Luma up on the computer itself.'},403)
                    from luma.control import setup as setting_up
                    result={'setup':setting_up.act(agent, data)}
                elif path=='/api/computer':
                    if companion or agent.mode=='kids': return self.send({'error':'Change this on the computer itself.'},403)
                    computer, act = agent.link.computer, data.get('action')
                    if act=='grant': result=computer.grant(data.get('folder'))
                    elif act=='revoke': result=computer.revoke(data.get('folder'))
                    elif act=='allow': result=computer.allow(data.get('what'), data.get('on') is True)
                    elif act in {'pause','resume'}: result=computer.pause(act=='pause')
                    else: raise ValueError('Choose grant, revoke, allow, pause or resume.')
                elif path=='/api/interrupt': result=agent.interrupt()
                elif path=='/api/speak':
                    if companion: return self.send({'error':'Voice playback is controlled on the Mac.'},403)
                    text=data.get('text')
                    if not isinstance(text,str) or not 1<=len(text.strip())<=2000: raise ValueError('Enter a short voice preview.')
                    from luma.memory.store import reject_payment_secrets
                    reject_payment_secrets(text)
                    ctx.say(text)
                    result={'ok':True,'summary':'Speaking on this Mac. Stop interrupts playback.'}
                elif path=='/api/activity/control':
                    action=data.get('action')
                    if action=='pause': result={'activity':agent.activity.pause()}
                    elif action=='resume': result={'activity':agent.activity.resume()}
                    elif action=='stop': result={'activity':agent.activity.stop()}
                    elif action=='show':
                        if companion: return self.send({'error':'Take over on the Mac.'},403)
                        view=agent.activity.view() or {}
                        agent.activity.pause()
                        agent._check('browser.open')
                        shown=agent.browser.show_for_sign_in(view.get('url') or 'https://www.google.com/')
                        result={'activity':agent.activity.view(),'url':shown.get('url'),'summary':"It's your browser now. I paused; press Resume when you're done."}
                    else: raise ValueError('Choose pause, resume, stop or show.')
                elif path=='/api/chat':
                    from luma.orchestrator import SpeechStream, spoken_reply
                    event=agent.new_turn()
                    # Start talking at the first sentence while the model is still writing.
                    stream=SpeechStream(agent,event,allow_muted=True).think_out_loud(data.get('text')) if data.get('voice') is True and not companion else None
                    thread=data.get('thread') or 'main'
                    if not isinstance(thread,str): raise ValueError('Choose a chat.')
                    try: result=agent.chat(data.get('text'),cancel_event=event,on_text=stream.feed if stream else None,thread=thread)
                    except ValueError as refused:  # a secret it won't keep, a grown-up thing in kids mode: said as a reply, never shown as an error
                        said=agent.said_instead(refused)
                        if said is None: raise
                        result={'text':said,'refused':True}
                    if thread!='main': result['thread']=thread
                    ctx.publish(result)
                    if stream and not event.is_set() and not stream.finish(wait=False):
                        ctx.say(spoken_reply(result), event)
                elif path=='/api/workflows/start' or path=='/api/workflows/resume':
                    result=agent.chat(data.get('goal'),agent_mode=True,resume_id=data.get('id') if path.endswith('resume') else None)
                    ctx.publish(result)
                elif path=='/api/workflows/stop': result=agent.workflows.stop(data.get('id'))
                elif path=='/api/confirm': result=agent.confirm(data.get('id'),data.get('token',''))
                elif path=='/api/cancel': result=agent.cancel(data.get('id'))
                elif path=='/api/setting':
                    key,value=data.get('key'),data.get('value')
                    # The phone can always turn the mic off; turning listening back on happens at home (the device or the computer).
                    if companion and key=='muted' and value is False: return self.send({'error':"Turn the mic back on at home, on your Luma or your computer."},403)
                    if companion and key not in {'hush','muted','nap'}: return self.send({'error':'Change device and integration settings on the Mac.'},403)
                    if key=='mode': agent.set_mode(value); ctx.events.clear()
                    elif key=='muted' and type(value) is bool: agent.set_muted(value)
                    elif key=='hush': agent.hush()
                    elif key=='nap' and (type(value) is bool or (type(value) is int and 1<=value<=180)):
                        # A nap from the app is the same nap as one asked for out loud (luma.agent.nap): nothing started until
                        # the time's up, and anything said wakes it. False wakes it.
                        from luma.agent import nap
                        if value is False: nap.wake(agent)
                        else:
                            began=nap.start(agent, nap.DEFAULT if value is True else value)
                            if not began.get('napping_until'): return self.send({'error':began['text']},409)
                    elif key=='naps' and type(value) is bool:
                        from luma.agent import nap
                        if not value: nap.wake(agent)
                        agent.store.set_setting('naps',value)
                    elif key=='barge_in' and type(value) is bool: agent.store.set_setting('barge_in',value)
                    elif key=='backchannels' and type(value) is bool: agent.store.set_setting('backchannels',value)
                    elif key=='news_ahead' and type(value) is bool: agent.store.set_setting('news_ahead',value)  # the news read every 15 minutes, unasked: off as Luma comes
                    elif key=='spend_cap' and type(value) is int and 10<=value<=2000: agent.store.set_setting('spend_cap',value)  # daily limit for orders Luma places, in dollars
                    elif key=='lock_touchid' and type(value) is bool: agent.store.set_setting('lock_touchid',value)
                    elif key=='daily_briefing_enabled' and type(value) is bool: agent.store.set_setting(key,value)
                    elif key in {'learn_from_chat','check_ins','diary_days'}: agent.set_presence(key,value)
                    elif key=='daily_briefing_hour' and type(value) is int and 0<=value<=23: agent.store.set_setting(key,value)
                    elif key in {'web_search','sms','home_assistant','shopping','booking','browser','music'} and type(value) is bool: agent.enable(key,value)
                    elif key in {'think_first','deep_mind','deliberate','show_thoughts'} and type(value) is bool: agent.store.set_setting(key,value)
                    elif key=='thinking_out_loud' and type(value) is bool: agent.store.set_setting(key,value)
                    elif key in {'brain_use_computer','lend_brain'} and type(value) is bool: agent.store.set_setting(key,value)  # the device thinking on the paired computer
                    elif key=='language' and isinstance(value,str):
                        from luma.agent import language
                        agent.store.set_setting('language',language.configure(value))
                    else: raise ValueError('Unsupported setting')
                    result={'ok':True}
                elif path=='/api/timers/start': result=agent.propose('timers.start',data)
                elif path=='/api/timers/control': result=agent.propose('timers.control',data)
                elif path=='/api/recipes/action': result=agent.propose('cooking.step',data)
                elif path=='/api/briefing': result=agent.household.briefing(mode=agent.mode)
                elif path=='/api/task/complete': result=agent.propose('tasks.complete',{'id':str(data.get('id',''))})
                else:
                    if agent.mode=='kids': raise ValueError('Personal and external action controls are unavailable in kids mode.')
                    if path=='/api/profile':
                        if companion: return self.send({'error':'Set the household personality on the Mac.'},403)
                        if set(data)=={'name'}: data={**(agent.store.setting('personality') or {}),'name':data['name']}
                        result={'profile':agent.set_profile(data)}
                    elif path=='/api/signup':
                        if companion: return self.send({'error':'Sign up on the Mac.'},403)
                        result=agent.complete_signup(data)
                    elif path=='/api/about':
                        if companion: return self.send({'error':'Set this up on the Mac.'},403)
                        result={'about':agent.set_about(data)}
                    elif path=='/api/photo':
                        # Your picture, shrunk on this computer first. Only a small JPEG is kept.
                        photo=data.get('photo')
                        if photo in (None,''):
                            agent.store.set_setting('owner_photo',''); agent.store.set_setting('owner_photo_at','')
                            result={'photo':''}
                        else:
                            if not isinstance(photo,str) or not photo.startswith('data:image/jpeg;base64,'): raise ValueError('Choose a photo.')
                            raw=base64.b64decode(photo.split(',',1)[1],validate=True)
                            if not raw.startswith(b'\xff\xd8') or len(raw)>9000: raise ValueError('That photo is too big. Try another one.')
                            stamp=str(int(time.time()))
                            agent.store.set_setting('owner_photo',base64.b64encode(raw).decode()); agent.store.set_setting('owner_photo_at',stamp)
                            result={'photo':stamp}
                    elif path=='/api/voice/preferences':
                        if companion: return self.send({'error':'Set the household voice on the Mac.'},403)
                        before=(agent.voice_preferences or {}).get('voice')
                        result={'voice_preferences':agent.set_voice_preferences(data)}
                        from luma.audio import natural
                        if before!=result['voice_preferences'].get('voice') and natural.voice().state=='ready':
                            # The new voice learns whichever classic voice they picked.
                            natural.voice().state='off'
                            natural.voice().prepare_in_background(agent.store.setting('natural_voice_engine') or 'expressive', result['voice_preferences'].get('voice') or 'luma', delay=0)
                    elif path=='/api/voice/natural':
                        # The new expressive voice: auto (on when this Mac can run it), on or off; and which open model.
                        if companion: return self.send({'error':'Set the voice on the Mac.'},403)
                        from luma.audio import natural
                        mode=data.get('mode') or agent.store.setting('natural_voice') or natural.DEFAULT_MODE
                        engine=data.get('engine') or agent.store.setting('natural_voice_engine') or 'expressive'
                        if mode not in ('auto','on','off') or engine not in ('expressive','studio'): raise ValueError('Choose auto, on or off, and expressive or studio.')
                        changed=engine!=(agent.store.setting('natural_voice_engine') or 'expressive')
                        agent.store.set_setting('natural_voice',mode); agent.store.set_setting('natural_voice_engine',engine)
                        v=natural.voice()
                        if mode=='off': v.stop()
                        elif changed or v.state in ('off','failed','waiting'):
                            if changed: v.stop()
                            v.prepare_in_background(engine,(agent.voice_preferences or {}).get('voice') or 'luma',delay=0)
                        result={'natural_voice':{**v.status(),'mode':mode,'choice':engine}}
                    elif path=='/api/personality/preset':
                        if companion: return self.send({'error':'Select personality on the Mac.'},403)
                        result={'profile':agent.set_preset(data.get('preset'),data.get('adult_confirmed',False))}
                    elif path=='/api/character':
                        if companion: return self.send({'error':'Pick characters on the Mac.'},403)
                        agent.store.set_setting('character', None)
                        result={'talk':_talk(agent)}
                    elif path=='/api/quiet-hours':
                        if companion: return self.send({'error':'Set quiet hours on the Mac.'},403)
                        result=agent.set_quiet_hours(data.get('start'),data.get('end'))
                    elif path=='/api/household/save': result={'record':agent.household.save_record(**data,mode=agent.mode)}
                    elif path=='/api/household/delete': result={'deleted':agent.household.delete_record(data.get('id'),mode=agent.mode)}
                    elif path=='/api/recipes/save': result={'recipe':agent.household.save_recipe(**data,mode=agent.mode)}
                    elif path=='/api/recipes/delete': result={'deleted':agent.household.delete_recipe(data.get('id'),mode=agent.mode)}
                    elif path=='/api/groceries/save':
                        from luma.integrations.commerce import validate_list
                        ident=data.get('id')
                        existing=agent.store.get('grocery_list',ident) if isinstance(ident,str) else None
                        if ident is not None and not existing: raise ValueError('Choose an existing grocery list to edit.')
                        result={'list':agent.store.put('grocery_list',{**validate_list({k:v for k,v in data.items() if k!='id'}),'created':existing['created'] if existing else agent.clock()},ident),'summary':'Saved locally. You can prepare a family text or create a merchant list later.'}
                    elif path=='/api/groceries/delete': result={'deleted':agent.store.delete('grocery_list',str(data.get('id','')))}
                    elif path=='/api/groceries/family':
                        row=agent.store.get('grocery_list',str(data.get('id','')))
                        if not row: raise ValueError('Save the exact grocery list first.')
                        body='Could you pick up these groceries? ' + ', '.join(f"{i['quantity']} {i['unit']} {i['name']}" for i in row['items']) + '.'
                        if len(body)>1000: raise ValueError('This list is too long for a text; prepare a shorter message.')
                        result=agent.prepare_message(data.get('recipient'),body)
                    elif path=='/api/memory/save':
                        row=agent.store.get('memory',str(data.get('id','')))
                        if not row: raise ValueError('Choose a saved memory.')
                        text=data.get('text')
                        if not isinstance(text,str) or not 1<=len(text.strip())<=2000: raise ValueError('Memory must contain 1–2000 characters.')
                        result={'memory':agent.store.put('memory',{**row,'text':text.strip()},row['id'])}
                    elif path=='/api/memory/delete': result={'deleted':agent.store.delete('memory',str(data.get('id','')))}
                    elif path=='/api/factory-reset':
                        # Everything forgotten for real (luma.memory.reset): the key is destroyed first. Only from the
                        # computer Luma runs on, only in adult mode, and only with the words typed out. Never from a
                        # phone, never by voice, never by anything a brain proposes.
                        if companion or linked: return self.send({'error':'Erase everything from the computer your Luma runs on.'},403)
                        if agent.mode=='kids': return self.send({'error':'Change this on your Luma, in adult mode.'},403)
                        if data.get('confirm')!='erase everything': return self.send({'error':'Type “erase everything” to do this. It can\'t be undone.'},400)
                        from luma.memory import reset
                        ctx.stop.set(); agent.interrupt()
                        gone=reset.factory_reset(agent.store)
                        self.send({'reset':True,'gone':gone,'text':'Everything is erased. Luma is starting again as new.'})
                        ctx.after_reset()
                        return
                    elif path=='/api/backup':
                        # A backup the owner keeps (luma.memory.backup): everything Luma holds in one file, sealed under a
                        # passphrase only they know, written to a folder on this computer and sent nowhere. Only from the
                        # computer Luma runs on, only in adult mode. The passphrase is used and dropped: it's never kept,
                        # logged or sent back, and an older backup is never written over.
                        if companion or linked: return self.send({'error':'Make a backup from the computer your Luma runs on.'},403)
                        if agent.mode=='kids': return self.send({'error':'Change this on your Luma, in adult mode.'},403)
                        from luma.memory import backup
                        said,again=data.get('passphrase'),data.get('again')
                        if not isinstance(said,str) or not said.strip(): return self.send({'error':'Choose a passphrase first.'},400)
                        if said!=again: return self.send({'error':"Those two weren't the same. Nothing was written."},400)
                        try:
                            where=backup.folder(); out=backup.make(agent.store,said,backup.new_name(where))
                        except backup.Refused as refused: return self.send({'error':str(refused)},400)
                        except OSError: return self.send({'error':"Luma couldn't write to that folder. Nothing was written."},500)
                        self.send({'backup':{**backup.view(where),'file':out['file'],'records':out['records'],'bytes':out['bytes']},
                                   'text':'Backed up. Keep the passphrase somewhere safe: without it nobody can open this file, Luma included.'})
                        return
                    elif path=='/api/yes':
                        # The owner's yes (luma.agent.yeses). A sign-in is typed in here once and never sent back. The
                        # second step of a two-step yes counts only from the paired phone: that's what "a message from
                        # their phone" is. Taking something back works from either.
                        if agent.mode=='kids': return self.send({'error':'Change this on your Luma, in adult mode.'},403)
                        from luma.agent import yeses
                        act=str(data.get('action',''))
                        try:
                            if act=='confirm':
                                if not companion: return self.send({'error':'Confirm it on your phone. That second step has to come from there.'},403)
                                done=yeses.confirm(agent,str(data.get('id','')),by='phone'); ctx.publish(done)
                                result={'yes':yeses.view(agent),'done':{k:done[k] for k in ('state','text') if k in done}}
                            elif act=='cancel': result={'yes':yeses.cancel(agent,str(data.get('id','')))}
                            elif act=='take_back': yeses.take_back(agent,id=str(data.get('id',''))); result={'yes':yeses.view(agent)}
                            elif act=='signin': yeses.save_signin(agent,data.get('site'),data.get('user') or '',data.get('secret'),data.get('label'),standing=data.get('standing') is True,acts=data.get('acts') is True); result={'yes':yeses.view(agent)}
                            elif act=='allow_site': result={'yes':yeses.allow_site(agent,data.get('site'),data.get('label'))}
                            elif act=='forget_signin': result={'yes':yeses.forget_signin(agent,str(data.get('id','')))}
                            # The two passwords that open Luma's typing for five hours: chosen and typed here, never out loud,
                            # and neither is ever sent back.
                            elif act=='keys': result={'yes':yeses.set_keys(agent,data.get('first'),data.get('second'),old=(data.get('old_first'),data.get('old_second')) if data.get('old_first') is not None else None)}
                            elif act=='unlock': result={'yes':yeses.unlock(agent,data.get('first'),data.get('second'))}
                            elif act=='lock': result={'yes':yeses.lock(agent)}
                            elif act=='reset_keys':
                                if data.get('sure')!='forget every sign-in': raise yeses.Refused('Say you are sure: this forgets every sign-in too.')
                                result={'yes':yeses.reset_keys(agent)}
                            else: raise ValueError('Choose what to change.')
                        except yeses.Refused as refused: return self.send({'error':str(refused)},400)
                    elif path=='/api/homes':
                        # Home to home (luma.agent.homes): switched on or off, a link made with the other owner's code, what
                        # may leave this home, a link ended. A key is never sent back, and nothing here sends a note: that's
                        # asked of Luma out loud.
                        if agent.mode=='kids': return self.send({'error':'Change this on your Luma, in adult mode.'},403)
                        from luma.agent import homes
                        act=str(data.get('action',''))
                        made=None
                        try:
                            if act in {'on','off'}: agent.store.set_setting(homes.SETTING,act=='on')
                            elif act=='invite': made=homes.invite(agent,data.get('name') or '')
                            elif act=='accept': made={'answer':homes.accept(agent,str(data.get('invite','')),str(data.get('code','')),data.get('name') or '')['answer']}
                            elif act=='finish': homes.finish(agent,str(data.get('answer','')))
                            elif act=='allow': homes.allow(agent,str(data.get('id','')),str(data.get('kind','')),bool(data.get('yes',True)))
                            elif act=='unlink': homes.unlink(agent,str(data.get('id','')))
                            elif act=='shown': homes.shown(agent,str(data.get('id','')))
                            else: raise ValueError('Choose what to change.')
                        except homes.Refused as refused: return self.send({'error':str(refused)},400)
                        result={'homes':homes.view(agent),**({'made':made} if made else {})}
                    elif path=='/api/house':
                        # Your home (luma.agent.house), set up once: Find looks on this Wi-Fi; Home Assistant is signed in to on
                        # its own page (the browser comes back to /house/back) or with a pasted token; a Roku is added as found;
                        # Hue waits for its button. Connecting turns Home on. Open is the owner's tap on the garage or a lock:
                        # that tap is the yes. From the owner's computer or their paired phone; never in kids mode.
                        if agent.mode=='kids': return self.send({'error':'Ask a grown-up to set up the house.'},403)
                        from luma.agent.house import HouseError
                        act=str(data.get('action',''))
                        made={}
                        try:
                            if act=='find': made={'found':agent.house.find()}
                            elif act=='connect_all':
                                # The one press: look, and connect everything that needs no account and no button.
                                made=agent.house.connect_all()
                                if made['added']: agent.enable('home_assistant',True)
                            elif act=='connect': agent.house.connect(str(data.get('hub','')),data.get('where')); agent.enable('home_assistant',True)
                            elif act=='ha_start':
                                home=(ctx.phone_origin if companion and ctx.phone_origin else 'http://'+str(self.headers.get('Host','')))   # Luma, as this browser reaches it
                                made={'go':agent.house.ha_start(data.get('where') or 'http://homeassistant.local:8123',home)}
                            elif act=='ha_token': agent.house.ha_token(data.get('where'),data.get('token')); agent.enable('home_assistant',True)
                            elif act=='roku': agent.house.roku_add(data.get('where')); agent.enable('home_assistant',True)
                            elif act=='hue':
                                made=agent.house.hue_pair(data.get('where'))
                                if not made.get('waiting'): agent.enable('home_assistant',True)
                                made={'waiting':made.get('waiting',False),'text':made.get('text','')}
                            elif act=='refresh':
                                hubs=agent.house.state()['hubs']
                                if 'ha' in hubs: agent.house.ha_refresh_devices()
                                if 'hue' in hubs: agent.house.hue_refresh_devices()
                            elif act=='use': agent.house.use(str(data.get('id','')),data.get('on') is not False)
                            elif act=='forget': agent.house.forget(str(data.get('hub','')))
                            elif act in {'on','off'}: agent.enable('home_assistant',act=='on')
                            elif act=='open':
                                d=agent.house.device(str(data.get('id','')))
                                if not d: raise HouseError("I'm not set up to use that one.")
                                service='lock/unlock' if d['kind']=='lock' else 'cover/open_cover'
                                made={'done':agent.athome.run_confirmed(service,[d['id']],d['name'])['text']}
                            elif act=='close':
                                d=agent.house.device(str(data.get('id','')))
                                if not d: raise HouseError("I'm not set up to use that one.")
                                service='lock/lock' if d['kind']=='lock' else 'cover/close_cover'
                                made={'done':agent.athome._call(service,[d['id']],{},('Locked ' if d['kind']=='lock' else 'Closing ')+d['name']+'.',by="the owner's tap")['text']}
                            else: raise ValueError('Choose what to change.')
                        except HouseError as error: return self.send({'error':str(error)},400)
                        result={'house':{**agent.house.view(),'on':agent.integration_on('home_assistant')},**made}
                    elif path=='/api/vault':
                        # The memory vault's yes (luma.memory.vault): said on the screen that shows its words, by the owner's
                        # computer or their paired phone, and it carries the version of the words it showed. Taken back the
                        # same way: nothing is sent from that moment and the box is emptied, now if the relay answers and on
                        # the next round if it doesn't.
                        if agent.mode=='kids': return self.send({'error':'Change this on your Luma, in adult mode.'},403)
                        from luma.memory import vault
                        act=str(data.get('action',''))
                        if act=='yes':
                            if type(data.get('version')) is not int: raise ValueError('Read the words first.')
                            vault.say_yes(agent,data['version'])
                            agent._vault_at=0.0   # the first copy starts on the next tick, not in an hour
                        elif act=='keep':
                            # There's nothing to put in the vault until Luma keeps their days. Switched on from here (the
                            # phone is the only app a lamp has); switching it off deletes them, and stays where it was.
                            from luma.agent.runtime import FOREVER
                            agent.set_presence('diary_days',FOREVER)
                        elif act=='no':
                            carrier=None
                            try:
                                if agent.cloud.connected(): carrier=agent.cloud.vault()
                            except Exception: carrier=None
                            vault.take_back(agent,carrier)
                        else: raise ValueError('Choose what to change.')
                        result={'vault':vault.view(agent)}
                    elif path=='/api/welcome':
                        # Day one already knows you (luma.agent.welcome): at pairing the app hands over what they answered
                        # when they ordered. Nothing is kept until their yes, said out loud or tapped here.
                        if agent.mode=='kids': return self.send({'error':'Change this on your Luma, in adult mode.'},403)
                        from luma.agent import welcome
                        act=str(data.get('action',''))
                        if act=='offer': result={'welcome':{'ask':welcome.offer(agent,data.get('answers')),'waiting':welcome.waiting(agent)}}
                        elif act in {'yes','no'}: result={'welcome':{'text':welcome.answer(agent,act,tapped=True),'waiting':welcome.waiting(agent)}}
                        else: raise ValueError('Choose what to change.')
                    elif path=='/api/who':
                        # The lock and the greeting (luma.agent.who). The passcode is chosen, changed and reset here and only
                        # here: by the owner's computer or a paired phone, never by anything said in the room. It's never sent back.
                        if agent.mode=='kids': return self.send({'error':'Change this on your Luma, in adult mode.'},403)
                        from luma.agent import who
                        act,pid=str(data.get('action','')),re.sub(r'[^a-z0-9_-]','',str(data.get('person') or 'owner').lower())[:24] or 'owner'
                        if act=='choose': result=who.choose(agent,data.get('phrase'),pid,name=data.get('name'))
                        elif act=='reset': result=who.clear(agent,pid)
                        elif act=='greeting': result=who.set_greeting(agent,data.get('line'),pid,name=data.get('name'))
                        elif act=='quiet' and type(data.get('minutes')) is int: result=who.set_quiet(agent,data['minutes'])
                        elif act=='lock': who.lock(agent); result=who.people(agent)
                        elif act=='unlock': result=who.from_the_app(agent,pid)
                        elif act=='remove' and pid!='owner': result=who.remove(agent,pid)
                        else: raise ValueError('Choose what to change.')
                        result={'who':result}
                    elif path=='/api/rapport/forget':  # one line of "How to be with me", gone for good
                        if agent.mode=='kids': return self.send({'error':'Change this on your Luma, in adult mode.'},403)  # a paired phone may: it can forget a memory too
                        from luma.agent import learned
                        try: learned.forget(agent, str(data.get('key','')))   # a line of how to be with them, a word of theirs, or a change Luma made to itself
                        except ValueError as gone: return self.send({'error':str(gone)},400)
                        result={'rapport':_rapport(agent)}
                    elif path=='/api/wifi/join':
                        if agent.mode=='kids': return self.send({'error':'Switch to adult mode to change Wi-Fi.'},403)
                        from luma.hardware.wifi import Wifi
                        result={'wifi':Wifi().join(data.get('ssid'),data.get('password') or '')}  # the password goes to NetworkManager only, never stored or logged here
                    elif path in ('/api/memory/forget','/api/space/clean'):
                        if agent.mode=='kids': return self.send({'error':'Switch to adult mode to clear memories.'},403)
                        from luma.agent import memory_folder
                        if path=='/api/memory/forget':
                            ids=data.get('ids') if isinstance(data.get('ids'),list) else None
                            days=data.get('older_than_days')
                            result=memory_folder.forget(agent,ids=[str(i) for i in ids][:500] if ids else None,kind=data.get('kind') or None,
                                                        older_than_days=days if type(days) is int else None)
                        else: result=memory_folder.clean(agent,str(data.get('key','')))
                    elif path in ('/api/storage/remove','/api/storage/cap','/api/storage/repair'):
                        if agent.mode=='kids': return self.send({'error':'Switch to adult mode to manage storage.'},403)
                        from luma.memory import storage
                        if path=='/api/storage/remove': result=storage.remove(agent,str(data.get('kind',''))[:10],str(data.get('id',''))[:80])
                        elif path=='/api/storage/cap': result=storage.set_cap(agent,data.get('gb'))
                        else: result=agent.store.repair()
                    elif path=='/api/memory/add':
                        if companion or agent.mode=='kids': return self.send({'error':'Add memories on the Mac.'},403)
                        text=' '.join(str(data.get('text') or '').split())
                        if not 2<=len(text)<=500: raise ValueError('Write the memory in a sentence (up to 500 characters).')
                        from luma.memory.store import reject_payment_secrets
                        reject_payment_secrets(text)
                        result={'memory':agent.store.put('memory',{'text':text,'source':'explicit_user_request','created':agent.clock()})}
                    elif path=='/api/identity':
                        # Luma's soul: who the owner wants it to be, in their words. And a fresh start for who it has become.
                        if companion or agent.mode=='kids': return self.send({'error':'Change who Luma is on the Mac.'},403)
                        if 'soul' in data:
                            soul=str(data.get('soul') or '').strip()
                            if len(soul)>1500: raise ValueError('Keep the soul under 1,500 characters.')
                            agent.store.set_setting('soul',soul or None)
                        if data.get('reset_self'): agent.store.set_setting('self_model',None)
                        if 'assistant_name' in data:
                            called=re.sub(r"[^A-Za-z' -]","",str(data.get('assistant_name') or '')).strip()[:20]
                            agent.store.set_setting('assistant_name',None if not called or called.lower()=='luma' else called)
                        result={'identity':{'soul':agent.store.setting('soul') or '','self':agent.store.setting('self_model') or ''}}
                    elif path=='/api/threads/new': result=agent.new_thread(data.get('title'))
                    elif path=='/api/threads/delete': result=agent.delete_thread(str(data.get('id','')))
                    elif path=='/api/shop/compare':
                        query=data.get('query')
                        if not isinstance(query,str) or not 2<=len(query.strip())<=120: raise ValueError('Tell me what to look for.')
                        limit=data.get('max_price')
                        result=agent.chat(f"find me the cheapest {query.strip()}"+(f" under ${int(limit)}" if isinstance(limit,int) and limit>0 else ''))
                        ctx.publish(result)
                    elif path=='/api/shop/add':
                        from luma.skills.shopping import money
                        offer=data.get('offer') or {}
                        if not isinstance(offer,dict): raise ValueError('Pick a product.')
                        price=offer.get('price')
                        price=money(float(price)) if isinstance(price,(int,float)) else str(price or '')
                        result=agent.propose('shop.add_to_cart',{'store':str(offer.get('store','')),'title':str(offer.get('title',''))[:200],'price':price,'url':str(offer.get('url',''))})
                    elif path=='/api/helpers/create':
                        if companion: return self.send({'error':'Set up helpers on the Mac.'},403)
                        params={k:data.get(k) for k in ('query','target','site','goal') if data.get(k) not in (None,'')}
                        result={'helper':agent.helpers.create(str(data.get('kind','')),data.get('title'),params,data.get('every') or 'daily',data.get('at') or None)}
                    elif path=='/api/helpers/update':
                        changes={k:data[k] for k in ('enabled','run_now','every') if k in data}
                        result={'helper':agent.helpers.update(str(data.get('id','')),**changes)}
                    elif path=='/api/helpers/delete': result={'deleted':agent.helpers.delete(str(data.get('id','')))}
                    elif path=='/api/cards/read': result={'card':agent.feed.mark_read(data.get('id'))}
                    elif path=='/api/cards/delete': result={'deleted':agent.feed.delete(data.get('id'))}
                    elif path=='/api/feedback': result=agent.feedback(str(data.get('id','')),data.get('value'),data.get('note'))
                    elif path=='/api/files/open':
                        # Open something Luma made in this computer's own app for it (Word, Pages, Preview, your browser).
                        if companion: return self.send({'error':'Open files on the Mac.'},403)
                        row=agent.store.get('file',str(data.get('id','')))
                        files=agent.files_dir.resolve()
                        target=Path(row['path']).resolve() if row else None
                        if not row or files not in target.parents or not target.is_file(): raise ValueError('That file is gone.')
                        opener=['open',str(target)] if os.uname().sysname=='Darwin' else ['xdg-open',str(target)]
                        try: subprocess.Popen(opener,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                        except OSError as error: raise ValueError("This computer has nothing to open that with.") from error
                        result={'opened':row['name']}
                    elif path.startswith('/api/link/'):
                        # Luma Link from this computer: find the device, pair, open it, or let other computers connect here.
                        if companion or linked: return self.send({'error':'Set up Luma Link from the computer itself.'},403)
                        from luma.control import link as luma_link
                        what=path[len('/api/link/'):]
                        if what=='status': result=link_status(ctx)
                        elif what=='discover':
                            extra=[str(data.get('address')).strip()] if data.get('address') else []
                            result={'devices':agent.link.discover(targets=extra, port=int(data.get('discovery_port') or luma_link.DISCOVERY_PORT))}
                        elif what=='pair':
                            result={'device':agent.link.pair(str(data.get('host') or ''),int(data.get('port') or luma_link.LINK_PORT),str(data.get('fingerprint') or ''),str(data.get('code') or ''))}
                        elif what=='enter': result=agent.link.enter()
                        elif what=='forget': agent.link.forget(); result=link_status(ctx)
                        elif what=='give-house':
                            # The owner's tap in the app is the yes: the home goes to their paired lamp.
                            if agent.mode=='kids': return self.send({'error':'Not in kids mode.'},403)
                            result=agent.link.give_house(bool(data.get('forget_here')))
                        elif what=='host':
                            result=start_link(ctx) if data.get('on') else stop_link(ctx)
                            agent.store.set_setting('link_host',bool(data.get('on')))
                        elif what=='revoke':
                            if getattr(agent,'link_host',None): agent.link_host.revoke(str(data.get('id','')))
                            result=link_status(ctx)
                        else: return self.send({'error':'Not found'},404)
                    elif path=='/api/brain':
                        # Which brain Luma thinks with: the local one, a bigger local one, or Claude with the owner's own key.
                        # The owner's phone can turn the Super Intelligence off, the way it can turn the mic off, and never on:
                        # from the phone, what leaves the home can only get smaller.
                        action=data.get('action')
                        if agent.mode=='kids' or (companion and action!='plus_no'): return self.send({'error':'Change Luma\'s brain on the Mac.'},403)
                        from luma.llm import brain
                        if action=='cloud_on': result=brain.set_cloud(True,key=data.get('key'),model=data.get('model'))
                        elif action=='cloud_off': result=brain.set_cloud(False)
                        elif action=='forget_key': result=brain.forget_key()
                        # Luma Plus's Super Intelligence: the owner's answer on the yes screen, and turning it off again.
                        elif action=='plus_yes': result=brain.set_plus(True)
                        elif action=='plus_no': result=brain.set_plus(False)
                        elif action=='plus_kids': result=brain.set_plus(kids=bool(data.get('on')))
                        elif action=='plus_model': result=brain.set_plus(model=str(data.get('model') or ''))
                        elif action=='get_bigger': result=brain.fetch_bigger()
                        elif action=='get_studio': result=brain.fetch_bigger(studio=True)
                        elif action in {'use_small','use_big'}: brain.use_small(action=='use_small'); result=brain.status()
                        # The huge brain (colibri, on a big Mac): get it, start it, turn it on or off, talk with it or not.
                        elif action=='huge_get': brain.install_huge(); result=brain.status()
                        elif action=='huge_on': brain.set_huge(True,chat=data.get('chat')); result=brain.status()
                        elif action=='huge_off': brain.set_huge(False); result=brain.status()
                        # Luma's own brain: the add-on trained on Luma's conversations, published when it's at least as honest as the stock one.
                        elif action=='own_get': result=brain.fetch_own()
                        elif action in {'own_on','own_off'}: result=brain.set_own(action=='own_on')
                        elif action=='huge_start':
                            from luma.llm import colibri
                            threading.Thread(target=colibri.start,daemon=True,name='colibri-start').start(); result=brain.status()
                        else: raise ValueError('Choose a brain setting.')
                        result={'brain':result}
                    elif path=='/api/rules':
                        if companion: return self.send({'error':'Change rules on the Mac.'},403)
                        result={'rules':agent.rules.set(str(data.get('id','')),str(data.get('value','')))}
                    elif path.startswith('/api/connect/'):
                        if companion: return self.send({'error':'Connect apps on the Mac.'},403)
                        what=path[len('/api/connect/'):]
                        if what=='mail':
                            servers={k:data.get(k) for k in ('imap_host','smtp_host','smtp_port') if data.get(k)}
                            result={'mail':agent.mail.connect(data.get('address'),data.get('app_password'),**servers)}
                            agent.enable('mail',True)
                        elif what=='calendar':
                            result={'calendar':agent.calendar.connect(data.get('url'))}
                            agent.enable('calendar',True)
                        elif what=='quick_app':
                            # "Connect Gmail": through the apps hub, one Allow on the app's own page (plus a one-time hub sign-in first).
                            app=str(data.get('app') or '').lower()
                            if not re.fullmatch(r'[a-z0-9_]{2,40}',app): return self.send({'error':'Pick an app.'},400)
                            if agent.mode=='kids': return self.send({'error':'Connecting apps is for grown-ups.'},403)
                            if agent.connectors.hub():
                                url=agent.connectors.app_link(app); agent.enable('connectors',True)
                                result={'already':not url,'url':url,'hub':True}
                            else:
                                result={'url':agent.connectors.sign_in_start('Apps','',f"http://127.0.0.1:{self.server.server_port}/api/connect/oauth/callback",preset='apps',then=app)['auth_url'],'hub':False}
                        elif what=='app_signin':
                            result=agent.connectors.sign_in_start(data.get('name'),data.get('url'),f"http://127.0.0.1:{self.server.server_port}/api/connect/oauth/callback",preset=data.get('preset'))
                        elif what=='app':
                            result={'app':agent.connectors.add(data.get('name'),url=data.get('url') or '',command=data.get('command') or '',
                                                               token=data.get('token') or '',preset=data.get('preset'),folder=data.get('folder') or '')}
                            agent.enable('connectors',True)
                        elif what=='chrome':
                            # Put Luma for Chrome in a plain folder the owner can pick in Chrome's "Load unpacked", and show it.
                            if data.get('action')=='unpair': agent.chrome.unpair(); result={'chrome':agent.chrome.status()}
                            else:
                                from luma.integrations.chrome_bridge import install
                                folder=install(ROOT/'chrome',self.server.server_port)
                                if not os.environ.get('LUMA_CHROME_DIR'):
                                    opener=['open','-R',str(folder/'manifest.json')] if os.uname().sysname=='Darwin' else ['xdg-open',str(folder)]
                                    try: subprocess.Popen(opener,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                                    except OSError: pass
                                result={'folder':str(folder),'chrome':agent.chrome.status()}
                        elif what=='app_remove':
                            result=agent.connectors.remove(str(data.get('id','')))
                        elif what=='disconnect':
                            service=data.get('service')
                            if service=='mail': result={'mail':agent.mail.disconnect()}; agent.enable('mail',False)
                            elif service=='calendar': result={'calendar':agent.calendar.disconnect()}; agent.enable('calendar',False)
                            else: raise ValueError('Choose mail or calendar.')
                        else: return self.send({'error':'Not found'},404)
                    elif path=='/api/contacts/save': result=agent.contacts.save(data)
                    elif path=='/api/contacts/delete': result={'deleted':agent.contacts.delete(data.get('id'))}
                    elif path in {'/api/browser/drive', '/api/browser/go'}:
                        # The owner driving Luma's browser from Luma's window: Luma steps back while they do.
                        if companion: return self.send({'error':'Drive the browser on the Mac.'},403)
                        agent._check('browser.open')
                        view=agent.activity.view() or {}
                        if view.get('state')=='running': agent.activity.pause()
                        if path.endswith('go'):
                            target=str(data.get('url') or '').strip()
                            if not target: raise ValueError('Type a web address or something to search for.')
                            if ' ' in target or '.' not in target: target='https://duckduckgo.com/?q='+quote_plus(target)
                            page=agent.browser.open(target)
                            result={'url':page.get('url'),'title':page.get('title')}
                        else: result=agent.browser.drive(data.get('kind'),{k:data.get(k) for k in ('x','y','dy','text','key') if k in data})
                        teaching=ctx.recording
                        if teaching is not None:
                            # Teach is on: keep what they did as a step (passwords are never kept).
                            result['steps']=teaching.add('go' if path.endswith('go') else data.get('kind'),data,result)
                    elif path=='/api/browser/teach':
                        if companion or agent.mode=='kids': return self.send({'error':'Teach Luma on the Mac.'},403)
                        from luma.agent.taught import Recorder
                        action=data.get('action')
                        if action=='start':
                            agent._check('browser.open')
                            here=agent.browser.read().get('url') if agent.browser else None
                            if not here or here=='about:blank': raise ValueError('Open the page where the task starts, then press Teach.')
                            ctx.recording=Recorder(here)
                            result={'recording':True,'steps':0,'summary':"I'm watching. Do the task once, then name it and press Save."}
                        elif action=='save':
                            row=agent.taught.save(data.get('name'),ctx.recording); ctx.recording=None
                            result={'taught':{'id':row['id'],'name':row['name'],'steps':len(row['steps'])},'summary':f"Saved. Say “run {row['name']}” any time."}
                        elif action=='cancel': ctx.recording=None; result={'recording':False}
                        else: raise ValueError('Start, save or cancel.')
                    elif path=='/api/taught/delete': result={'deleted':agent.taught.delete(str(data.get('id','')))}
                    elif path=='/api/taught/run':
                        # By id, so two tasks with similar names can't be mixed up.
                        if agent.mode=='kids': return self.send({'error':'Ask a grown-up.'},403)
                        row=agent.store.get('taught',str(data.get('id','')))
                        if not row: raise ValueError('That task is gone.')
                        agent._check('browser.open')
                        with agent.lock: result=agent.taught.run(row)
                    elif path=='/api/news/read':
                        # A story from the News page, as plain words to read inside Luma.
                        if agent.mode=='kids': return self.send({'error':'News is for grown-ups.'},403)
                        from luma.skills import news
                        try: result=news.read_article(str(data.get('url') or ''))
                        except ValueError: raise
                        except Exception: result={'url':data.get('url'),'title':'','source':'','image':None,'paragraphs':[]}
                    elif path=='/api/browser/cookies':
                        # The app's own browser and Luma's share sign-ins, both ways, on this computer only.
                        if companion or linked: return self.send({'error':'Only on this computer.'},403)
                        agent._check('browser.open')
                        if data.get('action')=='get': result={'cookies':agent.browser.cookies(data.get('url') or None)}
                        elif data.get('action')=='set':
                            cookies=data.get('cookies')
                            if not isinstance(cookies,list): raise ValueError('Send a list of cookies.')
                            result={'added':agent.browser.add_cookies(cookies)}
                        else: raise ValueError('Get or set.')
                    elif path in {'/api/browser/show', '/api/browser/hide'}:
                        if companion: return self.send({'error':"Sign in to sites on the Mac."},403)
                        agent._check('browser.open')
                        result = agent.browser.show_for_sign_in(data.get('url') or 'https://www.instagram.com/') if path.endswith('show') else agent.browser.hide()
                        if path.endswith('show'): result = {'summary': 'Sign in in the Luma browser window, then tap Done signing in.', 'url': result.get('url')}
                    elif path in {'/api/account/create','/api/account/signin','/api/account/leave'}:
                        # The Luma account everyone signs up with: an email and a password (the password never leaves this computer).
                        if companion: return self.send({'error':'Sign in on the Mac.'},403)
                        if not ctx.allowed(('account',self.client_address[0]),8): return self.send({'error':'Too many tries. Wait a minute and try again.'},429)
                        from luma.integrations.providers import ProviderError as _CloudTrouble
                        try:
                            if path.endswith('create'): result=agent.cloud.create_account(data.get('name'),data.get('email'),data.get('password'),device_name='Luma')
                            elif path.endswith('signin'): result=agent.cloud.sign_in(data.get('email'),data.get('password'),device_name='Luma')
                            else: result=agent.cloud.sign_out_account()
                        except _CloudTrouble as trouble:
                            return self.send({'error':str(trouble),'code':getattr(trouble,'code','') or 'cloud'},getattr(trouble,'status',0) if getattr(trouble,'status',0) in (400,401,409,429) else 503)
                        result={**result,'account':_account(agent)}
                    elif path in {'/api/account/start','/api/account/finish','/api/account/signout'}:
                        # Signing in to Luma (phone number and a texted code). Doesn't change how texts are sent.
                        if companion: return self.send({'error':'Sign in on the Mac.'},403)
                        if not ctx.allowed(('account',self.client_address[0]),8): return self.send({'error':'Too many tries. Wait a minute and try again.'},429)
                        if path.endswith('start'): result=agent.cloud.start_signup(data.get('name'),data.get('phone'))
                        elif path.endswith('finish'):
                            result=agent.cloud.finish_signup(data.get('code'),device_name='Luma')
                            name=' '.join(str((agent.cloud.credentials or {}).get('name') or '').split())[:60]
                            if name and not agent.profile.get('name'): agent.set_profile({**agent.profile,'name':name.split()[0]})
                        else: result=agent.cloud.sign_out()
                        result={**result,'account':_account(agent)}
                    elif path.startswith('/api/texting/'):
                        if companion and path not in {'/api/texting/account','/api/texting/upgrade','/api/texting/numbers'}:
                            return self.send({'error':"Set up Luma's number on the Mac."},403)
                        if path=='/api/texting/start': result=agent.cloud.start_signup(data.get('name'),data.get('phone'))
                        elif path=='/api/texting/finish':
                            result=agent.cloud.finish_signup(data.get('code'),device_name='Luma')
                            agent.set_message_route('luma_number')
                        elif path=='/api/texting/account': result={'account':agent.cloud.account(refresh=True)}
                        elif path=='/api/texting/numbers': result=agent.cloud.number_options(data.get('area_code'))
                        elif path=='/api/texting/upgrade': result={'url':agent.cloud.upgrade_link(data.get('number'))}
                        elif path=='/api/texting/claim': result={'account':agent.cloud.claim_number(data.get('number'))}
                        elif path=='/api/texting/manage': result={'url':agent.cloud.manage_link()}
                        elif path=='/api/texting/signout':
                            result=agent.cloud.sign_out()
                            if agent.message_route=='luma_number': agent.set_message_route('phone_draft')
                        else: return self.send({'error':'Not found'},404)
                    elif path=='/api/messages/route':
                        if companion: return self.send({'error':'Choose the sending account on the Mac.'},403)
                        result=agent.set_message_route(data.get('route'))
                    elif path=='/api/groceries/nearby':
                        agent._check('food.checkout'); result=agent.groceries.nearby(data)
                    elif path=='/api/groceries/create':
                        agent._check('food.checkout'); result=agent.groceries.create_list(data)
                        agent.store.put('grocery_receipt',result,result['local_receipt_id'])
                    elif path=='/api/messages/prepare': result=agent.prepare_message(data.get('recipient'),data.get('body'))
                    elif path=='/api/mail/compose':
                        if data.get('send_at'):
                            result=agent.propose('mail.schedule',{'to':str(data.get('to','')),'subject':str(data.get('subject','')),'body':str(data.get('body','')),'send_at':str(data.get('send_at'))})
                            result['text']='Here it is with your changes. Schedule it?'
                        else:
                            result=agent.propose('mail.send',{'to':str(data.get('to','')),'subject':str(data.get('subject','')),'body':str(data.get('body','')),'reply_to_id':str(data.get('reply_to_id') or '')})
                            result['text']='Here it is with your changes. Send it?'
                    elif path=='/api/mail/later/cancel': result=agent.cancel_later_mail(ident=str(data.get('id','')))
                    elif path=='/api/messages/status': result=agent.message_status(data.get('action_id'))
                    elif path=='/api/messages/delete-draft': result={'deleted':agent.store.delete('phone_draft',str(data.get('id','')))}
                    elif path=='/api/booking/availability': result=agent.propose('booking.availability',data)
                    elif path=='/api/booking/prepare': result=agent.propose('booking.create',data)
                    elif path=='/api/booking/status':
                        agent._check('booking.create'); result=agent.bookings.status(data)
                    else: return self.send({'error':'Not found'},404)
                if result.get('state')=='pending' and not result.get('event_id'): ctx.publish(result)
                return self.send(result)
            except BrainUnavailable as e: return self.send({'error':str(e),'brain_down':True},503)
            except (ValueError,TypeError,KeyError) as e: return self.send({'error':str(e)},400)
            except RuntimeError as e: return self.send({'error':str(e)},502)
            except Exception:
                import traceback; traceback.print_exc()  # into the runtime log, so a problem can be found and fixed
                return self.send({'error':"Something went wrong on my side, and nothing was sent or bought. Try that again. If it keeps happening, Help → Runtime Log shows why."},500)

    server=ThreadingHTTPServer((bind or phone_host or '127.0.0.1',port),Handler)
    server.daemon_threads=True
    if root_context and not phone_host:
        agent.oauth_redirect=f"http://127.0.0.1:{server.server_port}/api/connect/oauth/callback"  # where app sign-ins come back to
    server.agent_stop=ctx.stop
    server.control_context=ctx
    if root_context:
        write_cli_token(agent, ctx.cli_token, server.server_port)
        ctx.phone_app.start()
        from luma.hardware import firstrun
        def pair_phone(ip):  # the home Wi-Fi page for phones comes up at the lamp's new address, with one invite for the phone that knew the code
            return ctx.start_phone(ip)+'/#pair='+ctx.pairing.create_invite()['token']
        # On the device only: not online, its own setup network and a page for a phone; online with no phone paired, the door to pair one.
        firstrun.start_watch(say=lambda text: ctx.publish({'type':'notice','text':text}), pair=pair_phone,
                             unpaired=lambda: not any(d.get('active') for d in ctx.pairing.list_devices()))
        try: agent.helpers.ensure_system()
        except Exception: pass
        def clock_loop():
            while not ctx.stop.wait(1):
                try:
                    event=agent.tick()
                    if event:
                        ctx.events.append(event)
                        threading.Thread(target=ctx.phone_app.notify,args=(event,),daemon=True).start()
                        if not agent.muted and not event.get('silent'):
                            agent.rings_over(event)  # a timer or an alarm cuts in on Luma talking, a long story included
                            from luma.orchestrator import speak
                            speak(event.get('say') or event['text'],agent)  # 'say': a locked Luma says only that something came in
                except Exception: pass
        threading.Thread(target=clock_loop,daemon=True).start()
        try:
            from luma.hardware import ring   # the light under the dome, moving with Luma's voice: only on a lamp told it has one (LUMA_RING)
            ring.start(agent, ctx.stop)
        except Exception: pass
    return server


def _talk(agent):
    """How Luma talks with them: the style they picked, the character it's playing, and how much slang it knows."""
    from luma.agent import banter, slang
    from luma.llm.prompts import PERSONALITY_PRESETS
    profile = agent.profile
    return {'preset': profile.get('preset', 'everyday'), 'adult': bool(profile.get('adult_confirmed')), 'age': agent.age_years(),
            'presets': {k: v['label'] for k, v in PERSONALITY_PRESETS.items()}, 'character': banter.character_label(agent.store.setting('character')),
            'slang': slang.size(), 'jokes': len(agent.store.setting('bits') or []), 'taught': len(agent.store.setting('taught_words') or {})}


def write_cli_token(agent, token, port):
    """Where the `luma` terminal command finds this Luma: a file only the owner's account can read (like an SSH key)."""
    try:
        path = agent.store.db_path.parent / 'cli.json'
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as out: json.dump({'port': port, 'token': token, 'pid': os.getpid()}, out)
        os.chmod(path, 0o600)
    except OSError:
        pass


def serve(agent,port,phone_host=None,phone_port=8096):
    server=make_server(agent,port)
    ctx=server.control_context
    if phone_host: ctx.start_phone(phone_host,phone_port)
    print(f'LUMA local control: http://127.0.0.1:{server.server_port}/',flush=True)
    try:
        from luma.llm import brain as _brain
        h=_brain.health()
        print('LUMA brain: '+('ready' if h['ok'] else 'NOT READY - '+h['say']),flush=True)  # the first thing to check in the runtime log
    except Exception as error: print(f'LUMA brain check failed: {error}',flush=True)
    if ctx.phone_origin: print('LUMA phone connection: '+ctx.phone_origin,flush=True)
    try:
        from luma.llm import colibri as _colibri
        if agent.store.setting('brain_huge',False) and _colibri.installed():
            threading.Thread(target=_colibri.start,daemon=True,name='colibri-start').start()  # the huge brain comes up with Luma
    except Exception as error: print(f'LUMA huge brain not started: {error}',flush=True)
    def hands_free():
        try:
            from luma.orchestrator import start_hands_free
            start_hands_free(agent,server.agent_stop)
        except Exception as error:  # never let the microphone take Luma down
            # The desktop app installs Luma without voice; typing still works.
            print(f'LUMA voice is off ({getattr(error,"name",None) or error}). Typing and the app\'s own voice still work.',flush=True)
    threading.Thread(target=hands_free,daemon=True).start()
    def brain_ready():
        # The brain loads and reads Luma's steady instructions now, so the first thing said is answered as fast as the rest.
        # (A $250 device already does this when Luma is made; a stand-in brain or no brain has nothing to read.)
        try:
            if agent.use_model and agent.planner is None and os.environ.get('LUMA_DEVICE_TIER','').strip().lower()!='budget':
                agent._warm_brain()
        except Exception:
            pass
    threading.Thread(target=brain_ready,daemon=True,name='luma-brain-warm').start()
    def ears():
        # The desktop app gets Luma's speech model ready in the background, so the mic is quick the first time.
        try:
            from luma.audio.stt import warm_up
            warm_up()
        except ImportError:
            pass
    if os.environ.get('LUMA_WHISPER_DOWNLOAD')=='1': threading.Thread(target=ears,daemon=True,name='luma-ears').start()
    def voice():
        # Luma's natural voice, loaded once now so the first reply plays right away.
        try:
            from luma.audio.tts import warm_up
            prefs=agent.voice_preferences if isinstance(agent.voice_preferences,dict) else {}
            warm_up(prefs.get('voice') or 'luma')
        except Exception:
            pass
        # The new expressive voice (Apple Silicon): downloads once in the background; the classic voice talks until it's ready.
        try:
            from luma.audio import natural
            if natural.supported() and (agent.store.setting('natural_voice') or natural.DEFAULT_MODE) != 'off':
                natural.voice().prepare_in_background(agent.store.setting('natural_voice_engine') or 'expressive', prefs.get('voice') or 'luma')
        except Exception as error:
            print(f'LUMA new voice not started: {error}',flush=True)
    threading.Thread(target=voice,daemon=True,name='luma-voice').start()
    # Luma Link: on the device (LUMA_LINK_HOST=1) or a computer the owner made the hub, let paired laptops in;
    # on a laptop paired with a device, keep memories in sync and be the device's hands.
    if os.environ.get('LUMA_LINK_HOST')=='1' or agent.store.setting('link_host'):
        try: start_link(ctx)
        except Exception as error: print(f'LUMA link not started: {error}',flush=True)
    try: agent.link.start()
    except Exception: pass
    import signal
    previous_signals = {}
    def stop_on_signal(signum, frame):
        ctx.stop.set(); agent.interrupt()
        threading.Thread(target=server.shutdown, daemon=True).start()
    if threading.current_thread() is threading.main_thread():
        for signum in (signal.SIGTERM, signal.SIGINT):
            previous_signals[signum] = signal.signal(signum, stop_on_signal)
    # On the lamp: tell systemd Luma is up, then keep saying it's still answering (luma.control.watchdog). A Luma that
    # stops answering is restarted by systemd; elsewhere this does nothing.
    try:
        from luma.control import watchdog
        watchdog.start(server.server_port, ctx.stop)
    except Exception as error: print(f'LUMA watchdog not started: {error}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        ctx.stop.set(); agent.set_muted(True); ctx.phone_app.stop()
        if ctx.phone_server: ctx.phone_server.shutdown(); ctx.phone_server.server_close()
        for signum, previous in previous_signals.items(): signal.signal(signum, previous)
        agent.interrupt(); agent.device.close()
        server.server_close(); agent.store.close()
