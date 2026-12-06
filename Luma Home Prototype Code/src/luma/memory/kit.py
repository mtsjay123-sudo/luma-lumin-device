"""The memory kit: Luma's memory, for another assistant to plug into.

The owner, Dec 4: "a way for these companies to have endless memory". This is the same memory Luma has, behind one
small class, with no Luma in it: no voice, no brain, no personality. An assistant hands it what was said and asks it
what it knows; the model that does the talking is theirs.

    from luma.memory.kit import Memory

    memory = Memory("/var/lib/acme/memory/user-4821")       # a folder for one person: a sealed database and its key
    memory.heard("i left the spare key under the blue flowerpot", reply="Got it.")
    ...
    lines = memory.context("where's my spare key?")         # a few lines to put in front of any model
    memory.forget_about("the spare key")                    # and it's gone, with the way to find it

What it keeps, and how (the same rules Luma keeps for itself):

- Every moment, in order, to the second, for as long as the folder exists (luma.memory.timeline): a day's moments
  sealed together, found by their words in milliseconds at any size, and by their meaning where a meaning model is on.
- Lasting facts, which know what's true now from what used to be (luma.memory.store): "I moved to Denver" ends
  "I live in Austin".
- Sealed at rest with a key that sits beside the database and nowhere else. Nothing here opens a connection.
- A long run of digits (a card number) is masked before it's kept. What the store refuses as a secret isn't kept.
- A moment someone might not be safe in is never kept (so it's never said back). That's Luma's own reader by default;
  an assistant with its own can pass it (`keeps=`). There's no way to switch the check off, only to replace it.
- Forgetting is exact before it's fast: a moment, a subject, a day, everything before a date, everything.
- The vault (luma.memory.vault) is the only thing that leaves, and only after `vault_yes`: each day locked a second
  time with a key made from this folder's key, kept in a box only this folder can sign for. Whoever runs the database
  can't read it. `vault_stop` empties the box.

What it isn't: a hosted service, a package on an index, or a model. One process at a time uses a folder. Word forms
are English. See docs/MEMORY_KIT.md.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from pathlib import Path

from luma.memory import timeline, vault
from luma.memory.store import Store

SMALL = set("a an the and or but if so to of in on at for with from is are was were be been it its this that these those my your his her "
            "their our me you i we they he she about thing stuff what when where who how did do does".split())


def _lumas_rule():
    """Luma's own readers of a moment someone might not be safe in. A moment they read is never kept."""
    from luma.agent import friendcheck
    from luma.agent.runtime import CRISIS, SPANISH_CRISIS

    def keeps(said):
        low = str(said or "").lower()
        return not (CRISIS.search(low) or SPANISH_CRISIS.search(low) or friendcheck.at_risk(said))
    return keeps


class Memory:
    """One person's memory, in one folder. `zone` is their time zone (a tzinfo); `clock` is the time, for tests.
    `keeps(said) -> bool` decides whether a moment may be kept at all; left out, it's Luma's own rule."""

    def __init__(self, folder, zone=None, clock=time.time, keeps=None):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.keeps = keeps if keeps is not None else _lumas_rule()
        if not callable(self.keeps):
            raise TypeError("keeps has to be something that can be called with what was said")
        self.store = Store(self.folder / "memory.db", self.folder / "memory.key")
        self.zone, self.clock, self.mode = zone or timezone.utc, clock, "friend"

    def close(self):
        self.store.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ── moments ──────────────────────────────────────────────────────────────────────────────────────────────────
    def heard(self, said, reply="", at=None, where=""):
        """One turn: what they said, and what was said back. True when it was kept."""
        said = str(said or "").strip()
        if not said or not self.keeps(said):
            return False
        return timeline.add(self.store, self.clock() if at is None else float(at), said, reply, where, self.zone)

    def _told(self, moment):
        then = datetime.fromtimestamp(moment["at"], self.zone)
        long_ago = self.clock() - moment["at"] > 300 * 86400
        return {"said": moment["you"], "reply": moment["luma"], "at": moment["at"], "day": moment["day"], "where": moment["channel"],
                "when": then.strftime("%A %b %-d, %Y" if long_ago else "%A %b %-d"), **({"close": moment["close"]} if "close" in moment else {})}

    def ask(self, question, limit=5):
        """The moments that best answer a question, best first: by its words, by a time it names ("last tuesday", "in
        march", "on december 4"), and by its meaning where a meaning model is on."""
        return [self._told(m) for m in timeline.find(self.store, str(question or ""), self.clock(), self.zone, limit=limit)]

    def context(self, question, limit=3):
        """A few lines to put in front of a model: the facts and the moments that bear on what was just asked, each with
        the day it was said. Empty when there's nothing."""
        lines = []
        known = self.recall(question, limit=limit)
        for fact in known["facts"]:
            lines.append(("They told you (no longer true): " if fact["ended"] else "They told you: ") + fact["text"])
        for moment in self.ask(question, limit=limit):
            lines.append(f"On {moment['when']} they said: {moment['said']}")
        return "\n".join(lines)

    def on(self, day):
        """Everything said on a day ("2026-12-04"), in order."""
        return [self._told(m) for m in timeline.on(self.store, str(day))]

    def between(self, start, end, limit=1000):
        """Everything said from one time up to another, in order."""
        return [self._told(m) for m in timeline.between(self.store, float(start), float(end), self.zone, limit)]

    # ── lasting facts ────────────────────────────────────────────────────────────────────────────────────────────
    def remember(self, fact, at=None):
        """A lasting fact, in their own words ("My sister's name is Dana"). A newer one about the same thing takes the
        older one's place when they're asked about. Returns its id, or None when it can't be kept."""
        fact = " ".join(str(fact or "").split())
        if not fact or not self.keeps(fact):
            return None
        try:
            return self.store.put("memory", {"text": fact, "source": "said", "category": "life", "created": self.clock() if at is None else float(at)})["id"]
        except ValueError:
            return None

    def recall(self, question, limit=5):
        """What's known that answers a question: {"known": False when they never said, "facts": [{"text", "at", "ended"}]}."""
        found = self.store.search(str(question or ""), limit=limit, now=self.clock(), zone=self.zone)
        return {"known": bool(found.get("known", found.get("memories"))),
                "facts": [{"id": m["id"], "text": m.get("text", ""), "at": m.get("created"), "ended": bool(m.get("ended"))} for m in found.get("memories", [])]}

    # ── forgetting ───────────────────────────────────────────────────────────────────────────────────────────────
    def forget_last(self, within=900):
        """The newest moment, when it was said in the last `within` seconds. True when one went."""
        return bool(timeline.forget_last(self.store, within, self.clock(), self.zone))

    def forget_about(self, what):
        """Every moment and every fact that mentions all of these words (a word counts by how it starts: "interview"
        takes "the interviewer"). Returns how many went."""
        keys = [w for w in re.findall(r"[a-z0-9']+", str(what or "").lower()) if w not in SMALL]
        if not keys:
            return 0
        matches = lambda text: all(re.search(rf"\b{re.escape(k)}", str(text).lower()) for k in keys)  # noqa: E731
        gone = sum(bool(self.store.delete("memory", m["id"])) for m in self.store.all("memory", 10 ** 9) if matches(m.get("text")))
        return gone + timeline.forget_matching(self.store, matches)

    def forget_day(self, day):
        return timeline.forget_day(self.store, str(day))

    def forget_before(self, when):
        """Every moment said before a time. Facts stay: they're what's true, not when it was said."""
        return timeline.forget_before(self.store, float(when), self.zone)

    def forget_everything(self):
        """Every moment, every fact and everything made from them. The vault's next round deletes every locked copy."""
        gone = timeline.forget_all(self.store)
        for kind in ("memory", "vector", "episode", "life"):
            for record in self.store.all(kind, 10 ** 9):
                gone += bool(self.store.delete(kind, record["id"]))
        return gone

    def stats(self):
        """How much is kept: days, moments, the first and last day, facts, and the bytes on disk."""
        size = (self.folder / "memory.db").stat().st_size if (self.folder / "memory.db").exists() else 0
        return {**timeline.stats(self.store), "facts": self.store.count("memory"), "bytes": size}

    # ── the vault: a locked copy somewhere else, only after a yes ────────────────────────────────────────────────
    def vault_words(self):
        """What a person has to be shown before they say yes, and the version of it."""
        return vault.WORDS

    def vault_on(self):
        return vault.on(self)

    def vault_yes(self, version):
        """Their yes to the words in `vault_words()`, as they stand: pass the version they were shown."""
        vault.say_yes(self, version)
        return True

    def vault_round(self, carrier):
        """One round with whoever holds the boxes: what's new goes, locked; what was forgotten here is deleted there; an
        emptying that was owed is done. Nothing is asked of the carrier without the yes."""
        if vault.owed(self) and not vault.on(self):
            return {"sent": 0, "deleted": vault.finish(self, carrier), "left": 0}
        return vault.push(self, carrier)

    def vault_stop(self, carrier=None):
        """The yes taken back: nothing goes from now on and the box is emptied, now if a carrier is given and answers,
        on the next `vault_round` if not."""
        return vault.take_back(self, carrier)

    def vault_restore(self, carrier):
        """Onto an empty folder that holds the same key (a copy of memory.key): every day in the box, opened and kept."""
        return vault.pull(self, carrier)
