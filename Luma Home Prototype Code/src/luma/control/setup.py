"""Setting Luma up on a computer (the owner, Dec 16: "the setup menus should look like this video, make mine even
better ... instant control is easy to set up as well as connectors, one stop shop").

What the setup screen (`web/setup.js`) stands on:

- `view`: what's really set up, read from Luma itself, so a row ticks itself and never has to be believed.
- one real thing done on their desktop when they tap: a short note, never written over anything of theirs.
- instant control in one tap: both switches on, then macOS is asked for the one permission it needs (Accessibility)
  and the right page of System Settings is opened. macOS decides; Luma only looks, and ticks the row when it's allowed.

All of it only from the computer Luma runs on, never from a phone, never in kids mode (the route checks). Nothing here
calls a network."""
from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path

NOTE_NAME = "A note from Luma"
PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
# JavaScript for Automation: is the app that started Luma trusted to control this Mac? The second asks macOS to show
# its own prompt, which also puts that app in the Accessibility list, so all that's left is one switch.
TRUSTED = 'ObjC.import("ApplicationServices"); $.AXIsProcessTrusted()'
ASK = ('ObjC.import("ApplicationServices"); ObjC.import("Foundation"); '
       '$.AXIsProcessTrustedWithOptions($.NSDictionary.dictionaryWithObjectForKey($.kCFBooleanTrue, "AXTrustedCheckOptionPrompt"))')
NOT_A_MAC = "Clicking and typing in apps works on a Mac for now."
# The second thing macOS wants before a click or a key goes anywhere (found Dec 16 on the first real build of the app):
# Luma clicks and types through macOS's own System Events, and macOS asks about that separately ("Luma wants access to
# control System Events"), the first time it's tried. Left alone, that question would come up in the middle of the first
# "click send". The only way to know the answer is to try something harmless, so setup does, once Accessibility is on.
EVENTS = 'Application("System Events").processes.length'
EVENTS_PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_Automation"
EVENTS_WAIT = 120   # seconds their answer is waited for; macOS's question stays up meanwhile
_asking, _keeping = threading.Lock(), threading.Lock()


def _mac():
    return sys.platform == "darwin"


def allowed(run=None, ask=False):
    """Has macOS been told to let Luma control this Mac? False when it hasn't, or when macOS doesn't answer."""
    if not _mac():
        return False
    run = run or subprocess.run
    try:
        done = run(["osascript", "-l", "JavaScript", "-e", ASK if ask else TRUSTED], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0 and (done.stdout or "").strip().lower() == "true"


def ask_macos(run=None):
    """macOS shows its own prompt and the Accessibility page opens. Nothing is changed by Luma: the switch is theirs."""
    ok = allowed(run, ask=True)
    if not ok:
        try:
            (run or subprocess.run)(["open", PANE], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
    return ok


def events_allowed(run=None, wait=EVENTS_WAIT):
    """May Luma send clicks and keys through System Events? True, False (macOS said no), or None (no answer yet).
    The first time, macOS shows its own question and this waits for their answer; afterwards it answers at once."""
    if not _mac():
        return False
    try:
        done = (run or subprocess.run)(["osascript", "-l", "JavaScript", "-e", EVENTS], capture_output=True, text=True, timeout=wait)
    except subprocess.TimeoutExpired:
        return None
    except (OSError, subprocess.SubprocessError):
        return False
    if done.returncode == 0:
        return True
    return False if "-1743" in (done.stderr or "") or "not authorized" in (done.stderr or "").lower() else None


def _ask_events(agent, run=None):
    """Find out, without holding the page up: macOS's question can sit there for as long as they take to answer it."""
    def work():
        try:
            got = events_allowed(run)
            if got is not None:
                _keep(agent, events=got)
        finally:
            _asking.release()
    if not _asking.acquire(blocking=False):
        return   # already asking: one question on their screen at a time
    if run is not None:
        work()   # a stand-in answers at once (the tests)
    else:
        threading.Thread(target=work, name="luma-setup-events", daemon=True).start()


def _write(path, text):
    with open(path, "x", encoding="utf-8") as out:   # "x": never over a file that's there
        out.write(text)


def leave_note(agent):
    """A short note on their Desktop, because they tapped. A new name every time: never over anything of theirs."""
    name = str((agent.store.setting("personality") or {}).get("name") or "").strip().split(" ")[0][:40]
    desktop = Path.home() / "Desktop"
    folder = desktop if desktop.is_dir() else Path.home()
    text = (f"Hi{' ' + name if name else ''},\n\n"
            "This is the note you asked me to leave. It's here because you tapped the button, and for no other reason.\n\n"
            "When you want something done on this computer, just say it.\n\n"
            "Luma\n")
    for n in range(1, 200):
        path = folder / (f"{NOTE_NAME}.txt" if n == 1 else f"{NOTE_NAME} {n}.txt")
        try:
            _write(path, text)
        except FileExistsError:
            continue
        except PermissionError:
            raise ValueError("macOS didn't let me into your Desktop. When it asks, choose Allow, then tap this again.")
        except OSError:
            raise ValueError("I couldn't write to your Desktop just now. Try once more.")
        return {"path": str(path), "name": path.name, "where": folder.name}
    raise ValueError("There are a lot of my notes on your Desktop already. Clear a few and tap this again.")


def _state(agent):
    return dict(agent.store.setting("setup") or {})


def _keep(agent, **changes):
    with _keeping:
        agent.store.set_setting("setup", {**_state(agent), **changes})


def view(agent, check=False, run=None):
    """What's set up, for the setup screen and the Getting started card. Counts and yes/no only: never a name of a
    device, a site, a password or anything said. `check` asks macOS (a quarter of a second), so only when the page asks."""
    from luma.agent import yeses
    st, comp = _state(agent), agent.link.computer.settings()
    name = str((agent.store.setting("personality") or {}).get("name") or "").strip().split(" ")[0]
    can = _mac()
    on = bool(comp["control"] and comp["quick"])
    ok = allowed(run) if (can and check) else bool(st.get("allowed")) and can
    if can and check and ok != bool(st.get("allowed")):
        _keep(agent, allowed=ok)
    if can and check and on and ok and st.get("events") is not True:
        _ask_events(agent, run)   # the second question, asked here so it never comes up mid-command; never before their tap
        st = _state(agent)
    events = st.get("events") if (can and ok) else None   # True, False (macOS said no) or None (not answered yet)
    try:
        things = sum(1 for d in agent.house.view()["devices"] if d.get("use", True))
    except Exception:
        things = 0
    try:
        apps = sum(1 for a in agent.connectors.list() if a.get("connected"))
    except Exception:
        apps = 0
    try:
        phone, keys, signins = bool(yeses.phone_paired(agent)), bool(yeses.keys_set(agent)), len(yeses.signins(agent))
    except Exception:
        phone, keys, signins = False, False, 0
    rows = [{"id": "tried", "done": bool(st.get("note"))},
            {"id": "instant", "done": on and ok and events is True},
            {"id": "home", "done": things > 0},
            {"id": "phone", "done": phone},
            {"id": "passwords", "done": keys or signins > 0},
            {"id": "apps", "done": apps > 0}]
    if not can:
        rows = [r for r in rows if r["id"] != "instant"]
    return {"name": name, "tried": bool(st.get("note")), "note": st.get("note") or None,
            "instant": {"can": can, "on": on, "allowed": ok, "events": events, "done": on and ok and events is True},
            "computer": {"apps": bool(comp["apps"]), "folders": len(comp["folders"]), "paused": bool(comp["paused"])},
            "home": things, "phone": phone, "passwords": {"keys": keys, "signins": signins}, "apps": apps,
            "list": rows, "done": sum(1 for r in rows if r["done"]), "of": len(rows), "finished": bool(st.get("finished")),
            "hidden": bool(st.get("hidden"))}


def act(agent, data, run=None):
    """One tap on the setup screen. Their tap is the yes for that one thing, on this computer, and nothing more."""
    if agent.mode == "kids":
        raise ValueError("Setting this computer up isn't available in kids mode.")
    action = str((data or {}).get("action") or "")
    computer = agent.link.computer
    if action == "note":
        note = leave_note(agent)
        _keep(agent, note=note)
        computer._record("note", note["name"], True)
    elif action == "reveal":
        note = _state(agent).get("note")
        if not note:
            raise ValueError("There's no note of mine to show yet.")
        if _mac():
            try:
                (run or subprocess.run)(["open", "-R", note["path"]], capture_output=True, text=True, timeout=5)   # only the note Luma wrote: never a path from the page
            except (OSError, subprocess.SubprocessError):
                raise ValueError("Finder didn't answer. The note is on your Desktop.")
    elif action == "instant":
        if not _mac():
            raise ValueError(NOT_A_MAC)
        computer.allow("control", True)
        computer.allow("quick", True)
        # In Luma Desktop the app itself asks macOS (its own prompt is the surest); `quiet` says it will, so nobody is asked twice.
        _keep(agent, allowed=allowed(run) if (data or {}).get("quiet") is True else ask_macos(run))
        return view(agent, check=True, run=run)
    elif action == "ask":
        if not _mac():
            raise ValueError(NOT_A_MAC)
        _keep(agent, allowed=ask_macos(run))
        return view(agent, check=True, run=run)
    elif action == "events":
        # macOS said no to System Events, or the question was missed: open the page where that switch is, and try again.
        if not _mac():
            raise ValueError(NOT_A_MAC)
        if _state(agent).get("events") is False:
            try:
                (run or subprocess.run)(["open", EVENTS_PANE], capture_output=True, text=True, timeout=5)
            except (OSError, subprocess.SubprocessError):
                pass
        return view(agent, check=True, run=run)
    elif action == "open_apps":
        computer.allow("apps", True)
    elif action == "folders":
        for name in ("Desktop", "Documents", "Downloads"):
            if (Path.home() / name).is_dir():
                try:
                    computer.grant(str(Path.home() / name))
                except ValueError:
                    pass
    elif action == "finish":
        _keep(agent, finished=True)
    elif action == "again":
        _keep(agent, finished=False, hidden=False)
    elif action == "hide":
        _keep(agent, hidden=True)
    else:
        raise ValueError("That isn't a step of setting up.")
    return view(agent)
