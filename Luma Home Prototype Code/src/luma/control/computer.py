"""Computer mode: what Luma may do on this computer when the device asks.

The device is the brain; a paired computer is its hands. Opening a web page or
playing music needs nothing set up. Everything else is off until the person at
this computer turns it on, here, and only here:

  * look in folders they picked (find files by name, read text files),
  * open apps by name,
  * look at the screen (off unless they switch it on),
  * click and type in apps (on a Mac, through its accessibility system; off unless they switch it on, and the device asks
    the owner before every click and every bit of typing),
  * do what they say at once (the owner, Dec 15: "we need it working instant"): with clicking and typing on, and this
    switched on too, "click Send", "type hello", "new tab" or "scroll down" is done in one pass with no question, when
    the button's own name is in what they said. Their words are the yes. Anything that pays, deletes an account, erases
    or resets is never pressed that way: it still asks. Off unless they switch it on,
  * run commands in the Terminal (off unless they switch it on; the device shows the exact command and asks first, every time),
  * run their Apple Shortcuts on a Mac, which reach almost any app (Reminders, Notes, Home, Things, Todoist...); off unless
    they switch it on, and the device shows which shortcut and what it will send, and asks first, every time.

Some things are never done from here at all: anything under a folder that holds
keys, passwords or wallets, any file outside the picked folders (symlinks
included), changing or deleting files, typing into password fields, and
clicking or typing in apps that run commands or hold passwords (Terminal,
Keychain, password managers, System Settings). Every request is written to a log on
this computer, and Pause stops all of it at once until they resume.
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

KINDS = {"files.find", "files.read", "app.open", "screen.look", "ui.read", "ui.press", "ui.type", "ui.do", "shell.run", "shortcuts.list", "shortcuts.run"}
# never read from, or even list, anything that looks like keys, passwords or wallets
SECRET = re.compile(r"(?:^|[/\\])(?:\.ssh|\.gnupg|\.aws|\.azure|\.kube|\.docker|\.netrc|\.npmrc|\.pypirc|\.env(?:\.[\w-]+)?|keychains?|"
                    r"id_(?:rsa|dsa|ecdsa|ed25519)(?:\.pub)?|[^/\\]*\.(?:pem|key|p12|pfx|kdbx|keychain-db)|[^/\\]*(?:password|passwd|secret|wallet|credential)[^/\\]*)(?:$|[/\\])", re.I)
# no quotes, &, ;, | or slashes (nothing a shell could read as a command), and no dots, so "evil.bat" can't be opened as an app
APP_NAME = re.compile(r"\w[\w +-]{0,59}")
TEXT_LIMIT = 60_000
FILE_LIMIT = 2_000_000
WALK_LIMIT = 20_000
LOG_LIMIT = 200
# Typing here could run a command or touch passwords, so Luma never clicks or types in these.
OFF_LIMITS = re.compile(r"^(?:terminal|iterm2?|warp|alacritty|kitty|hyper|ghostty|script editor|automator|shortcuts|console|activity monitor|"
                        r"keychain access|passwords|1password(?: \d+)?|bitwarden|lastpass|dashlane|keeper|enpass|"
                        r"system settings|system preferences|disk utility|migration assistant|boot camp assistant|installer|luma(?: desktop)?)$", re.I)
UI_LIMIT = 150  # elements described per window
TERMINALS = re.compile(r"^(?:terminal|iterm2?|warp|alacritty|kitty|hyper|ghostty)$", re.I)
# Even with a yes, never: anything that needs the admin password, wipes a disk or the home folder, reads saved passwords or keys,
# pipes a download straight into a shell, or turns the computer off.
NEVER_RUN = re.compile(r"(?:^|[;&|]\s*|\$\(\s*|`\s*)(?:sudo|su|doas|passwd|mkfs\S*|fdisk|diskutil\s+(?:erase|zero|secureerase|partition)\w*|dd\s|shutdown|reboot|halt|"
                       r"launchctl\s+(?:unload|bootout)|csrutil|nvram)\b|\brm\s+-[a-z]*r[a-z]*f?\s+(?:/|~|\$HOME)(?:\s|$|/\*)|:\(\)\s*\{|"
                       r"\bsecurity\s+(?:find|dump|export)|\b(?:curl|wget)\b[^|]*\|\s*(?:sudo\s+)?(?:ba|z|fi)?sh\b|\bchmod\s+-R\s+777\s+/|>\s*/dev/(?:disk|sd)", re.I)
RUN_TIMEOUT = 60
SHORTCUT_TIMEOUT = 120
SHORTCUT_INPUT = 4000
OUTPUT_LIMIT = 8000
# The accessibility tree of one window, read and acted on through System Events. The job comes in as JSON in argv; nothing
# from it is ever spliced into the script. Password fields are never read or typed into. Refs are positions in the window's
# element list; press and type check the element is still the one the owner approved (same role and label) before acting.
UI_SCRIPT = r"""
function run(argv) {
  var job = JSON.parse(argv[0]);
  var se = Application("System Events");
  var procs = job.app ? se.applicationProcesses.whose({name: job.app}) : se.applicationProcesses.whose({frontmost: true});
  if (procs.length === 0) return JSON.stringify({error: "not_running"});
  var proc = procs[0];
  var app = proc.name();
  if (!job.app && /^(?:luma|electron)/i.test(app)) return JSON.stringify({error: "which_app", app: app});
  if (job.blocked && new RegExp(job.blocked, "i").test(app)) return JSON.stringify({error: "off_limits", app: app});
  var wins = proc.windows();
  if (wins.length === 0) return JSON.stringify({error: "no_window", app: app});
  var all = wins[0].entireContents();
  function str(f) { try { var v = f(); return v === null || v === undefined ? "" : String(v); } catch (e) { return ""; } }
  function label(el) { return (str(function () { return el.name(); }) || str(function () { return el.description(); }) || str(function () { return el.title(); })).slice(0, 120); }
  function secure(el) { return /Secure/.test(str(function () { return el.subrole(); })) || /password/i.test(label(el)); }
  if (job.kind === "ui.read") {
    var keep = /^AX(?:Button|TextField|TextArea|SearchField|ComboBox|CheckBox|RadioButton|PopUpButton|MenuButton|Link|Tab|StaticText|Heading|MenuItem|Cell)$/;
    var out = [];
    for (var i = 0; i < all.length && out.length < job.limit && i < 3000; i++) {
      var el = all[i], role = str(function () { return el.role(); });
      if (!keep.test(role)) continue;
      var item = {ref: i, role: role.replace(/^AX/, ""), label: label(el)};
      if (/TextField|TextArea|SearchField|ComboBox|StaticText|CheckBox/.test(role)) item.value = secure(el) ? "" : str(function () { return el.value(); }).slice(0, 200);
      if (secure(el)) item.secure = true;
      if (str(function () { return el.enabled(); }) === "false") item.disabled = true;
      if (!item.label && !item.value) continue;
      out.push(item);
    }
    return JSON.stringify({app: app, window: str(function () { return wins[0].name(); }).slice(0, 120), elements: out});
  }
  var el = all[job.ref];
  if (!el) return JSON.stringify({error: "changed", app: app});
  var role = str(function () { return el.role(); }).replace(/^AX/, "");
  if (role !== job.role || label(el) !== job.label) return JSON.stringify({error: "changed", app: app});
  if (job.kind === "ui.press") {
    try { el.actions["AXPress"].perform(); } catch (e) { return JSON.stringify({error: "cant_press", app: app}); }
    return JSON.stringify({app: app, pressed: job.label});
  }
  if (job.kind === "ui.type") {
    if (secure(el)) return JSON.stringify({error: "password", app: app});
    try { el.focused = true; } catch (e) {}
    try { el.value = job.text; } catch (e) {}
    if (str(function () { return el.value(); }) !== job.text) {
      proc.frontmost = true;
      delay(0.2);
      se.keystroke(job.text);
    }
    return JSON.stringify({app: app, typed: job.label});
  }
  return JSON.stringify({error: "unknown"});
}
"""
# Doing what they said at once, in one pass: the window is read and the thing is done in the same run, so there's one
# wait and not two. A button is pressed only when its own name is the words they said (the whole name, its first words,
# or whole words inside it; never part of a word). Typing goes where the cursor already is, or into the field they named,
# as keystrokes: nothing that's already there is replaced. A key is one of the few named below. A password field is never
# typed into, and a button that pays or can't be taken back is handed back unpressed (`held`).
DO_SCRIPT = r"""
function run(argv) {
  var job = JSON.parse(argv[0]);
  var se = Application("System Events");
  var procs = job.app ? se.applicationProcesses.whose({name: job.app}) : se.applicationProcesses.whose({frontmost: true});
  if (procs.length === 0) return JSON.stringify({error: "not_running"});
  var proc = procs[0];
  var app = proc.name();
  if (!job.app && /^(?:luma|electron)/i.test(app)) return JSON.stringify({error: "which_app", app: app});
  if (new RegExp(job.blocked, "i").test(app)) return JSON.stringify({error: "off_limits", app: app});
  function str(f) { try { var v = f(); return v === null || v === undefined ? "" : String(v); } catch (e) { return ""; } }
  if (job.act === "key") {
    if (job.app) { proc.frontmost = true; delay(0.15); }
    for (var n = 0; n < job.times; n++) {
      if (job.using.length) se.keyCode(job.code, {using: job.using}); else se.keyCode(job.code);
    }
    return JSON.stringify({app: app, did: job.key});
  }
  var wins = proc.windows();
  if (wins.length === 0) return JSON.stringify({error: "no_window", app: app});
  var all = wins[0].entireContents();
  function label(el) { return (str(function () { return el.name(); }) || str(function () { return el.description(); }) || str(function () { return el.title(); })).slice(0, 120); }
  function secure(el) { return /Secure/.test(str(function () { return el.subrole(); })) || /password/i.test(label(el)); }
  function norm(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, " ").replace(/^ +| +$/g, ""); }
  function fits(l, want) { return l === want ? 0 : l.indexOf(want + " ") === 0 ? 1 : (" " + l + " ").indexOf(" " + want + " ") >= 0 ? 2 : 9; }
  function named(roles, words) {
    var want = norm(words), best = [], tier = 9, seen = [];
    for (var i = 0; i < all.length && i < 3000; i++) {
      var el = all[i], role = str(function () { return el.role(); });
      if (!roles.test(role)) continue;
      var shown = label(el), l = norm(shown);
      if (!l || str(function () { return el.enabled(); }) === "false") continue;
      if (seen.length < 8 && seen.indexOf(shown) < 0) seen.push(shown);
      var t = fits(l, want);
      if (t < tier) { tier = t; best = []; }
      if (t === tier && t < 9) best.push({i: i, role: role.replace(/^AX/, ""), label: shown});
    }
    var names = [];
    for (var b = 0; b < best.length; b++) if (names.indexOf(best[b].label) < 0) names.push(best[b].label);
    return {best: best, names: names, seen: seen};
  }
  if (job.act === "press") {
    var found = named(/^AX(?:Button|CheckBox|RadioButton|PopUpButton|MenuButton|Link|Tab|MenuItem|Cell|DisclosureTriangle)$/, job.words);
    if (!found.best.length) return JSON.stringify({error: "not_found", app: app, seen: found.seen});
    if (found.names.length > 1) return JSON.stringify({error: "which", app: app, choices: found.names.slice(0, 6)});
    var hit = found.best[0];
    if (new RegExp(job.hold, "i").test(hit.label)) return JSON.stringify({app: app, held: true, ref: hit.i, role: hit.role, label: hit.label});
    try { all[hit.i].actions["AXPress"].perform(); } catch (e) { return JSON.stringify({error: "cant_press", app: app}); }
    return JSON.stringify({app: app, pressed: hit.label});
  }
  if (job.act === "type") {
    var fields = /^AX(?:TextField|TextArea|SearchField|ComboBox)$/, target = null;
    if (job.field) {
      var f = named(fields, job.field);
      if (!f.best.length) return JSON.stringify({error: "not_found", app: app, seen: f.seen});
      if (f.names.length > 1) return JSON.stringify({error: "which", app: app, choices: f.names.slice(0, 6)});
      target = all[f.best[0].i];
    } else {
      var open = [];
      for (var k = 0; k < all.length && k < 3000; k++) {
        var one = all[k];
        if (!fields.test(str(function () { return one.role(); }))) continue;
        if (str(function () { return one.focused(); }) === "true") { target = one; break; }
        open.push(one);
      }
      if (!target && open.length === 1) target = open[0];
      if (!target) return JSON.stringify({error: "where", app: app});
    }
    if (secure(target)) return JSON.stringify({error: "password", app: app});
    proc.frontmost = true;
    try { target.focused = true; } catch (e) {}
    delay(0.15);
    if (str(function () { return target.focused(); }) !== "true") return JSON.stringify({error: "where", app: app});
    se.keystroke(job.text);
    return JSON.stringify({app: app, typed: label(target) || "there"});
  }
  return JSON.stringify({error: "unknown"});
}
"""
# The keys Luma will press when asked by name: what it's called, the key's code on a Mac keyboard, what's held with it,
# and how many times. Nothing else can be sent as a key: no free text, no quit, no force quit, no lock, no log out.
KEYS = {
    "enter": (36, [], 1), "escape": (53, [], 1), "tab": (48, [], 1), "space": (49, [], 1), "delete": (51, [], 1),
    "up": (126, [], 1), "down": (125, [], 1), "left": (123, [], 1), "right": (124, [], 1),
    "scroll down": (121, [], 1), "scroll up": (116, [], 1), "scroll down a lot": (121, [], 4), "scroll up a lot": (116, [], 4),
    "top": (126, ["command down"], 1), "bottom": (125, ["command down"], 1),
    "copy": (8, ["command down"], 1), "paste": (9, ["command down"], 1), "cut": (7, ["command down"], 1),
    "undo": (6, ["command down"], 1), "redo": (6, ["command down", "shift down"], 1), "select all": (0, ["command down"], 1),
    "save": (1, ["command down"], 1), "find": (3, ["command down"], 1),
    "new tab": (17, ["command down"], 1), "close tab": (13, ["command down"], 1), "new window": (45, ["command down"], 1),
    "close window": (13, ["command down"], 1), "reopen tab": (17, ["command down", "shift down"], 1),
    "next tab": (48, ["control down"], 1), "previous tab": (48, ["control down", "shift down"], 1),
    "back": (33, ["command down"], 1), "forward": (30, ["command down"], 1), "reload": (15, ["command down"], 1),
    "zoom in": (24, ["command down"], 1), "zoom out": (27, ["command down"], 1), "full screen": (3, ["command down", "control down"], 1),
}
# A button with one of these in its name is never pressed on a sentence alone: it pays, or it can't be taken back.
HOLD = re.compile(r"\b(?:pay|buy|purchase|donate|check ?out|subscribe|renew|upgrade|order|place (?:an? |my |your |the )?(?:order|bid)|send (?:money|payment)|"
                  r"transfer|wire|withdraw|deposit|zelle|venmo|tip|bid|"
                  r"(?:delete|close|deactivate|remove|terminate) (?:my |your |the |this )?account|(?:change|reset) (?:my |your |the )?password|"
                  r"erase|format|factory reset|reset (?:all|this|settings)|empty (?:the )?trash|delete all|delete everything|sign out of all)\b", re.I)
UI_ERRORS = {
    "not_running": "That app isn't open on this computer.", "no_window": "That app has no window open right now.",
    "which_app": "Which app should I look at? Tell me its name, like Notes or Mail.",
    "off_limits": "I don't click or type in that app: it can run commands or holds passwords.",
    "changed": "That window changed since I looked. I'll look again before doing anything.",
    "cant_press": "That didn't press. It may not be a button I can use.", "password": "I never type into password fields. Type that one yourself.",
    "where": "Click where you want me to type, then say it again.",
}
QUICK_OFF = "Doing what you say right away is off on this computer. Turn it on in Luma Desktop: Settings, then What Luma can do on this computer."


class Computer:
    def __init__(self, store, clock):
        self.store, self.clock = store, clock

    # settings, changed only from this computer
    def settings(self):
        saved = self.store.setting("computer_mode") or {}
        return {"folders": [f for f in saved.get("folders", []) if isinstance(f, str)], "apps": bool(saved.get("apps", False)),
                "screen": bool(saved.get("screen", False)), "control": bool(saved.get("control", False)), "terminal": bool(saved.get("terminal", False)),
                "shortcuts": bool(saved.get("shortcuts", False)), "quick": bool(saved.get("quick", False)),
                "awake": bool(saved.get("awake", True)), "paused": bool(saved.get("paused", False))}

    def _save(self, **changes):
        self.store.set_setting("computer_mode", {**self.settings(), **changes})
        return self.status()

    def status(self):
        return {**self.settings(), "log": self.log()[-30:]}

    def grant(self, folder):
        path = Path(os.path.expanduser(str(folder or "").strip())).resolve()
        if not str(folder or "").strip() or not path.is_dir():
            raise ValueError("Pick a folder that exists on this computer.")
        home = Path.home().resolve()
        drives = [Path(p) for p in ("/Volumes", "/media", "/mnt") if Path(p).is_dir()]
        if not any(root in path.parents for root in [home] + drives):
            raise ValueError("Pick a folder inside your home folder, like Documents, or on an external drive.")
        inner = path.relative_to(home).parts if home in path.parents else path.parts[2:]
        if SECRET.search(str(path)) or any(p.startswith(".") for p in inner) or (inner and inner[0] in {"Library", "AppData"}):
            raise ValueError("That folder holds app data, keys or passwords, so Luma stays out of it.")
        folders = [f for f in self.settings()["folders"] if f != str(path)] + [str(path)]
        return self._save(folders=folders[-12:])

    def revoke(self, folder):
        return self._save(folders=[f for f in self.settings()["folders"] if f != str(folder)])

    def allow(self, what, on):
        if what not in {"apps", "screen", "control", "terminal", "shortcuts", "awake", "quick"}:
            raise ValueError("Choose apps, screen, control, terminal, shortcuts, awake or quick.")
        return self._save(**{what: bool(on)})

    def pause(self, on=True):
        self._record("pause" if on else "resume", "Paused here" if on else "Resumed", True)
        return self._save(paused=bool(on))

    # the log
    def log(self):
        return list(self.store.setting("computer_log") or [])

    def _record(self, kind, what, ok):
        entries = self.log() + [{"kind": kind, "what": str(what)[:160], "ok": bool(ok), "at": self.clock()}]
        self.store.set_setting("computer_log", entries[-LOG_LIMIT:])

    def record(self, job, result):
        """Called for every request from the device, including the ones Chrome handles."""
        what = (job.get("url") or job.get("query") or job.get("path") or job.get("name") or job.get("command") or job.get("label") or job.get("words")
                or job.get("key") or job.get("app") or "")      # what was typed is never written down
        self._record(str(job.get("kind"))[:20], what, not (isinstance(result, dict) and result.get("error")))

    # the work
    def do(self, job):
        kind = job.get("kind")
        if self.settings()["paused"]:
            return {"error": "Luma is paused on this computer. Resume it there to keep going."}
        handler = {"files.find": self._find, "files.read": self._read, "app.open": self._open_app, "screen.look": self._look,
                   "ui.read": self._ui, "ui.press": self._ui, "ui.type": self._ui, "ui.do": self._do, "shell.run": self._run,
                   "shortcuts.list": self._shortcuts, "shortcuts.run": self._shortcut}.get(kind)
        if not handler:
            return {"error": "This computer can't do that one."}
        try:
            return handler(job)
        except (OSError, ValueError, TypeError) as error:
            return {"error": str(error)[:200] or "That didn't work on this computer."}

    def _folders(self):
        roots = []
        for f in self.settings()["folders"]:
            path = Path(f).resolve()
            if path.is_dir(): roots.append(path)
        if not roots:
            raise ValueError("No folders are shared with Luma on this computer yet. Share one in Luma Desktop: Settings, then What Luma can do on this computer.")
        return roots

    def inside(self, path):
        """The real file this path points to, if it's in a shared folder and not a secret; otherwise None."""
        try:
            real = Path(os.path.expanduser(str(path))).resolve()
        except (OSError, RuntimeError):
            return None
        if SECRET.search(str(real)):
            return None
        for root in self._folders():
            if real == root or root in real.parents:
                return None if any(p.startswith(".") for p in real.relative_to(root).parts) else real
        return None

    def _find(self, job):
        words = [w for w in re.findall(r"[\w.-]+", str(job.get("query") or "").casefold()) if w][:6]
        if not words:
            raise ValueError("Tell me part of the file's name.")
        limit = max(1, min(int(job.get("limit") or 12), 30))
        found, seen = [], 0
        for root in self._folders():
            for here, dirs, files in os.walk(root, followlinks=False):
                dirs[:] = [d for d in dirs if not d.startswith(".") and not SECRET.search("/" + d + "/")]
                for name in files:
                    seen += 1
                    if name.startswith(".") or SECRET.search("/" + name):
                        continue
                    if all(w in name.casefold() for w in words):
                        path = Path(here) / name
                        if path.is_symlink():
                            continue  # it may point outside the shared folder
                        try: st = path.stat()
                        except OSError: continue
                        found.append({"name": name, "path": str(path), "folder": root.name, "size": st.st_size, "modified": st.st_mtime})
                if seen > WALK_LIMIT or len(found) >= limit:
                    break
            if seen > WALK_LIMIT or len(found) >= limit:
                break
        found.sort(key=lambda f: -f["modified"])
        return {"files": found[:limit], "looked_through": seen}

    def _read(self, job):
        real = self.inside(job.get("path") or "")
        if real is None:
            raise ValueError("That file isn't in a folder you've shared with Luma.")
        if not real.is_file():
            raise ValueError("I couldn't find that file.")
        if real.stat().st_size > FILE_LIMIT:
            raise ValueError("That file is too big to read here.")
        data = real.read_bytes()
        if b"\0" in data[:4096]:
            raise ValueError("That's not a text file, so I can't read it here.")
        text = data.decode("utf-8", errors="replace")
        return {"name": real.name, "path": str(real), "text": text[:TEXT_LIMIT], "cut": len(text) > TEXT_LIMIT}

    def _open_app(self, job):
        if not self.settings()["apps"]:
            raise ValueError("Opening apps is off on this computer. Turn it on in Luma Desktop: Settings, then What Luma can do on this computer.")
        name = str(job.get("name") or "").strip()
        if not APP_NAME.fullmatch(name):
            raise ValueError("Tell me the app's name, like Spotify or Notes.")
        if os.name == "nt":
            try: os.startfile(name)  # ShellExecute: finds registered apps by name, no shell in between
            except OSError: raise ValueError(f"I couldn't find an app called {name} on this computer.")
            return {"opened": name}
        cmd = ["open", "-a", name] if sys.platform == "darwin" else ["gtk-launch", name.lower()]
        try:
            done = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError(f"I couldn't open {name} on this computer.")
        if done.returncode != 0:
            raise ValueError(f"I couldn't find an app called {name} on this computer.")
        return {"opened": name}

    def _look(self, job):
        if not self.settings()["screen"]:
            raise ValueError("Looking at the screen is off on this computer. Turn it on in Luma Desktop: Settings, then What Luma can do on this computer.")
        shot = Path(tempfile.mkdtemp(prefix="luma-look-")) / "screen.png"
        try:
            if sys.platform == "darwin":
                subprocess.run(["screencapture", "-x", "-t", "png", str(shot)], timeout=15, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                from PIL import ImageGrab
                ImageGrab.grab().save(shot)
            from PIL import Image
            with Image.open(shot) as im:
                im.thumbnail((1600, 1600))
                im.convert("RGB").save(shot.with_suffix(".jpg"), quality=80)
            return {"image_b64": base64.b64encode(shot.with_suffix(".jpg").read_bytes()).decode(), "mime": "image/jpeg"}
        except (ImportError, OSError, subprocess.SubprocessError):
            raise ValueError("I couldn't see the screen on this computer.")
        finally:
            for p in (shot, shot.with_suffix(".jpg")):
                p.unlink(missing_ok=True)
            shot.parent.rmdir()

    def _ui(self, job, run=subprocess.run):
        """Read an app window's buttons and fields, or press or type in one the owner approved. Mac only for now."""
        if not self.settings()["control"]:
            raise ValueError("Clicking and typing in apps is off on this computer. Turn it on in Luma Desktop: Settings, then What Luma can do on this computer.")
        if sys.platform != "darwin":
            raise ValueError("Clicking and typing in apps works on a Mac for now.")
        kind, app = job.get("kind"), str(job.get("app") or "").strip()
        if app and not APP_NAME.fullmatch(app):
            raise ValueError("Tell me the app's name, like Notes or Mail.")
        # Reading what's in a Terminal window is fine once Terminal is turned on here; typing in it never is (commands go through shell.run).
        reading_terminal = kind == "ui.read" and app and TERMINALS.match(app) and self.settings()["terminal"]
        if app and OFF_LIMITS.match(app) and not reading_terminal:
            raise ValueError(UI_ERRORS["off_limits"])
        blocked = OFF_LIMITS.pattern.replace("terminal|iterm2?|warp|alacritty|kitty|hyper|ghostty|", "") if reading_terminal else OFF_LIMITS.pattern
        task = {"kind": kind, "app": app, "limit": UI_LIMIT, "blocked": blocked}
        if kind in {"ui.press", "ui.type"}:
            if type(job.get("ref")) is not int or job["ref"] < 0 or not str(job.get("label") or "") or not str(job.get("role") or ""):
                raise ValueError("Look at the window first, then pick something from it.")
            task.update(ref=job["ref"], label=str(job["label"])[:120], role=str(job["role"])[:40])
        if kind == "ui.type":
            text = str(job.get("text") or "")
            if not text or len(text) > 2000 or "\x00" in text:
                raise ValueError("Tell me what to type (up to 2,000 characters).")
            task["text"] = text
        try:
            done = run(["osascript", "-l", "JavaScript", "-e", UI_SCRIPT, json.dumps(task)], capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("That app didn't answer in time.")
        if done.returncode != 0:
            said = (done.stderr or "").lower()
            # A key press that macOS won't allow says so in other words (found on a real Mac, Dec 16: "osascript is not
            # allowed to send keystrokes. (1002)"), and Luma said "I couldn't reach that app", which helps nobody.
            if "-1719" in said or "-25211" in said or "(1002)" in said or "assistive" in said or "not allowed to send keystrokes" in said:
                raise ValueError("macOS needs to let Luma use this computer: System Settings, Privacy & Security, Accessibility, then turn on Luma.")
            # The other switch (found Dec 16, the first real build): Luma clicks and types through System Events, and
            # macOS keeps its own yes for that.
            if "-1743" in said or "not authorized to send apple events" in said:
                raise ValueError("macOS hasn't let Luma click and type yet: System Settings, Privacy & Security, Automation, Luma, then turn on System Events.")
            raise ValueError("I couldn't reach that app.")
        try:
            got = json.loads(done.stdout.strip() or "{}")
        except ValueError:
            raise ValueError("I couldn't read that app's window.")
        if got.get("error"):
            raise ValueError(UI_ERRORS.get(got["error"], "That didn't work in that app."))
        return got

    def _do(self, job, run=subprocess.run):
        """What they said, done at once and in one pass: press the button they named, type where the cursor is, or one
        named key. Only with clicking and typing on and this switched on too, both here. What comes back says what was
        done, or why not; a button that pays or can't be taken back comes back `held`, unpressed. Mac only for now."""
        on = self.settings()
        if not on["control"]:
            raise ValueError("Clicking and typing in apps is off on this computer. Turn it on in Luma Desktop: Settings, then What Luma can do on this computer.")
        if not on["quick"]:
            raise ValueError(QUICK_OFF)
        if sys.platform != "darwin":
            raise ValueError("Clicking and typing in apps works on a Mac for now.")
        act, app = job.get("act"), str(job.get("app") or "").strip()
        if app and not APP_NAME.fullmatch(app):
            raise ValueError("Tell me the app's name, like Notes or Mail.")
        if app and OFF_LIMITS.match(app):
            raise ValueError(UI_ERRORS["off_limits"])
        task = {"act": act, "app": app, "blocked": OFF_LIMITS.pattern, "hold": HOLD.pattern}
        if act == "press":
            words = " ".join(str(job.get("words") or "").split())
            if not words or len(words) > 80 or not re.search(r"[A-Za-z0-9]", words):
                raise ValueError("Tell me the name on the button.")
            task["words"] = words
        elif act == "type":
            text = str(job.get("text") or "")
            if not text or len(text) > 2000 or re.search(r"[\x00-\x08\x0b-\x1f\x7f]", text):
                raise ValueError("Tell me what to type (up to 2,000 characters).")
            task.update(text=text, field=" ".join(str(job.get("field") or "").split())[:60])
        elif act == "key":
            key = str(job.get("key") or "")
            if key not in KEYS:
                raise ValueError("That isn't a key I press.")
            code, using, times = KEYS[key]
            task.update(key=key, code=code, using=using, times=times)
        else:
            raise ValueError("This computer can't do that one.")
        try:
            done = run(["osascript", "-l", "JavaScript", "-e", DO_SCRIPT, json.dumps(task)], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("That app didn't answer in time.")
        if done.returncode != 0:
            said = (done.stderr or "").lower()
            # A key press that macOS won't allow says so in other words (found on a real Mac, Dec 16: "osascript is not
            # allowed to send keystrokes. (1002)"), and Luma said "I couldn't reach that app", which helps nobody.
            if "-1719" in said or "-25211" in said or "(1002)" in said or "assistive" in said or "not allowed to send keystrokes" in said:
                raise ValueError("macOS needs to let Luma use this computer: System Settings, Privacy & Security, Accessibility, then turn on Luma.")
            # The other switch (found Dec 16, the first real build): Luma clicks and types through System Events, and
            # macOS keeps its own yes for that.
            if "-1743" in said or "not authorized to send apple events" in said:
                raise ValueError("macOS hasn't let Luma click and type yet: System Settings, Privacy & Security, Automation, Luma, then turn on System Events.")
            raise ValueError("I couldn't reach that app.")
        try:
            got = json.loads(done.stdout.strip() or "{}")
        except ValueError:
            raise ValueError("I couldn't read that app's window.")
        if got.get("error") in {"not_found", "which"}:      # said plainly by Luma, with what it could see
            names = [str(n)[:120] for n in (got.get("seen") or got.get("choices") or []) if isinstance(n, str)][:8]
            return {"missed": got["error"], "app": str(got.get("app") or "")[:60], "names": names}
        if got.get("error"):
            raise ValueError(UI_ERRORS.get(got["error"], "That didn't work in that app."))
        return got

    def _run(self, job, run=subprocess.run):
        """One command the owner approved, in their own shell, in their home folder. What it prints comes back (the end of it, if it's long)."""
        if not self.settings()["terminal"]:
            raise ValueError("Running commands is off on this computer. Turn it on in Luma Desktop: Settings, then What Luma can do on this computer.")
        command = str(job.get("command") or "").strip()
        if not command or len(command) > 2000 or "\x00" in command:
            raise ValueError("Tell me the command to run.")
        if NEVER_RUN.search(command) or SECRET.search(command.replace(" ", "/")):
            raise ValueError("I won't run that one: it needs your admin password, could wipe something, or touches passwords and keys. Run it yourself if you're sure.")
        shell = (["cmd", "/c", command] if os.name == "nt" else [os.environ.get("SHELL") if os.path.basename(os.environ.get("SHELL", "")) in {"zsh", "bash"} else "/bin/bash", "-lc", command])
        try:
            done = run(shell, cwd=str(Path.home()), capture_output=True, text=True, timeout=RUN_TIMEOUT, stdin=subprocess.DEVNULL,
                       env={**os.environ, "TERM": "dumb", "PAGER": "cat", "GIT_PAGER": "cat", "NO_COLOR": "1"})
        except subprocess.TimeoutExpired:
            raise ValueError(f"That ran longer than {RUN_TIMEOUT} seconds, so I stopped it.")
        except OSError:
            raise ValueError("I couldn't start a shell on this computer.")
        out = ((done.stdout or "") + (("\n" + done.stderr) if done.stderr else "")).strip()
        cut = len(out) > OUTPUT_LIMIT
        return {"command": command, "exit": done.returncode, "output": out[-OUTPUT_LIMIT:], "cut": cut}

    # Apple Shortcuts: the owner's own automations, each of which can reach an app (Reminders, Notes, Home, Things...)
    def _shortcuts_on(self):
        if sys.platform != "darwin":
            raise ValueError("Shortcuts is a Mac app, and this computer isn't a Mac. I can still open apps here if that's on.")
        if not self.settings()["shortcuts"]:
            raise ValueError("Running Shortcuts is off on this computer. Turn it on in Luma Desktop: Settings, then What Luma can do on this computer.")

    def _shortcuts(self, job, run=None):
        """The names of their shortcuts, as the Shortcuts app lists them."""
        self._shortcuts_on()
        run = run or subprocess.run
        try:
            done = run(["shortcuts", "list"], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("I couldn't reach the Shortcuts app on this computer.")
        names = [n.strip() for n in (done.stdout or "").splitlines() if n.strip()]
        return {"shortcuts": names[:300], "count": len(names)}

    def _shortcut(self, job, run=None):
        """One shortcut the owner approved, by its exact name, with the text they saw as its input. What it hands back comes back."""
        self._shortcuts_on()
        run = run or subprocess.run
        name = " ".join(str(job.get("name") or "").split())
        text = str(job.get("input") or "")
        if not name or len(name) > 120 or "\x00" in name + text:
            raise ValueError("Tell me which shortcut to run, by its name.")
        if len(text) > SHORTCUT_INPUT:
            raise ValueError("That's too much to hand a shortcut at once. Try a shorter input.")
        known = self._shortcuts({}, run=run)["shortcuts"]
        match = next((n for n in known if n == name), None) or next((n for n in known if n.casefold() == name.casefold()), None)
        if not match:
            raise ValueError(f"There's no shortcut called “{name}” on this computer. Ask me to list them, or make it in the Shortcuts app.")
        with tempfile.TemporaryDirectory(prefix="luma-shortcut-") as folder:
            argv = ["shortcuts", "run", match, "--output-path", os.path.join(folder, "out.txt"), "--output-type", "public.plain-text"]
            if text:
                Path(folder, "in.txt").write_text(text, encoding="utf-8")
                argv[3:3] = ["--input-path", os.path.join(folder, "in.txt")]
            try:
                done = run(argv, capture_output=True, text=True, timeout=SHORTCUT_TIMEOUT, stdin=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                raise ValueError(f"“{match}” ran longer than {SHORTCUT_TIMEOUT // 60} minutes, so I stopped waiting for it.")
            except OSError:
                raise ValueError("I couldn't reach the Shortcuts app on this computer.")
            if done.returncode != 0:
                why = (done.stderr or "").strip().splitlines()
                raise ValueError(f"“{match}” didn't finish" + (f": {why[-1][:160]}" if why else ".") + " It may need you to answer something on the Mac.")
            out = Path(folder, "out.txt")
            said = out.read_text(encoding="utf-8", errors="replace").strip() if out.is_file() else ""
        cut = len(said) > OUTPUT_LIMIT
        return {"shortcut": match, "output": said[:OUTPUT_LIMIT], "cut": cut}

