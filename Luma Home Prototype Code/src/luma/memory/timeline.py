"""The timeline: everything said, in order, kept for as long as they choose, and found in milliseconds at any size.

The diary kept each turn as a row of its own, at most five thousand of them, for at most ninety days, and answered a
question by opening every row. That's a notebook. The owner asked for the other thing (Dec 4): memory with no end, in
order, down to the small details.

How it's kept. A day is the unit. Each day's moments (when, what they said, what Luma said, where it was said) are
sealed together in parts of at most PART moments, so a day costs a few records however much was said. Beside the days
is a small index, sealed too, one record a month: for each day, how many moments it holds and a signature of the words
in it (SIG bits; a word turns on LIT of them). The signatures of every day ever kept are held in memory when they're
first needed: a kilobyte a day, so ten years is under four megabytes and a lifetime is twenty.

Why that many bits. With 4,096 and two a word (the first day's design), about one word in four hundred had both its
bits among the ones ordinary words turn on every day, so it looked present in every day and couldn't pick its own day
out: at fifty years, one planted moment in two hundred was lost that way. With 8,192 and three, it's one in tens of
thousands.

How it's found. A question's words are looked up in the signatures, which says which days could hold them without
opening one. Days are ranked by how many of the question's words they could hold, rare words counting most, and only
the best few are opened and read. A signature can say yes for a day that doesn't hold the word (that day is opened
and nothing is found in it); it can never say no for a day that does. A question about a time ("last Tuesday", "in
March") goes straight to those days.

What's never in it: anything in kids mode, a moment the safety readers read (Luma never says those back), and a
password or a card number (the store refuses them; a long number is kept masked). Forgetting takes a moment, a day,
everything that mentions a thing, or all of it, and the day's signature is made again from what's left, so nothing
forgotten can be found by its words either.

By meaning too, where a meaning model is switched on: see "By meaning" below.

Nothing here sends anything anywhere. See docs/MEMORY.md for what leaves a home, when, and sealed how."""
from __future__ import annotations

import functools
import hashlib
import re
import weakref
from datetime import datetime, timedelta, timezone

from luma.memory import segments

PART = 200            # moments in one sealed record
SIG = 8192            # bits in a day's signature
LIT = 3               # bits a word turns on
# How the signatures are made. A month's index written another way (fewer bits, words kept in another form) is made
# again from its days the first time it's read: a signature made the old way would say no for a day that holds the word.
MADE = 2
OPEN = 8              # days opened for one question
NEARLY = 0.6          # what a nearly-the-same word counts for, beside the word itself
SEGMENT, INDEX = "moments", "tlindex"
MEANT = "tlmeaning"   # a day's moments, each as 256 bits of what it means (only where a meaning model is switched on)
LOOKS = 40            # moments looked at closely for one question asked by meaning
CAUGHT_UP = 600       # moments whose meaning is worked out on the way to answering a question; the rest wait for the night
# Which meaning models may find a moment for a question. Not the lamp's small one: counted with the real model on
# Dec 6 (tests/timeline_meaning_lines.py, set A, a year of ordinary talk), the right moment came first 0 times in 12 at
# every setting, and something was "found" for a thing never said 4 to 11 times in 12. A row of numbers a word-piece,
# averaged, puts "how did i hurt my foot" nearer to any talk about feet than to "i twisted my ankle". Nor the bigger
# one: right first 2 times in 12, and something found for a thing never said 8 to 12 times in 12 where it found anything.
# A model is added here only when it has been counted the same way and tells the two apart ("test" is the tests'
# stand-in). Closeness alone hasn't done it; the next try has a brain read the few closest before anything is said.
MEANT_WITH = ("test",)
# words in a question that ask, and don't name the thing asked about
ASKING = segments.words("say said saying talk talked talking tell told telling mention mentioned mentioning speak spoke talking chat chatted "
                        "conversation discuss discussed bring brought time day days week weeks month months year years ago last yesterday "
                        "today tonight morning afternoon evening night earlier before recently lately back then around")

# A question about what was said is a moment too, and it's kept; it's never handed back as the answer to the next one.
RECALL = re.compile(r"^\W*(?:(?:hey |ok(?:ay)? )?luma[, ]+)?(?:what|when|where|who|which|did|do you remember|remind me|tell me)\b[^.!]{0,80}"
                    r"\b(?:say|said|tell|told|talk|talked|mention|mentioned|talking)\b", re.I)
_DAY = re.compile(r"\b(?:(?P<rel>yesterday|today|the day before yesterday)|(?:on |last |this past )?(?P<day>mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)day)\b", re.I)

_held = weakref.WeakKeyDictionary()   # store -> {"days": {day: [moments, signature]}, "parts": {day: parts}}


# A thing is asked about later in another form of the word it was said in: "where did i leave it" for "i left it",
# "which book did i finish" for "i finished it". A word is kept and looked for by the form under all of them.
_PAST = {}
for _base, _forms in (("leave", "left"), ("hide", "hid hidden"), ("lend", "lent"), ("buy", "bought"), ("bring", "brought"), ("tell", "told"),
                      ("go", "went gone"), ("take", "took taken"), ("give", "gave given"), ("make", "made"), ("get", "got gotten"), ("pay", "paid"),
                      ("find", "found"), ("lose", "lost"), ("keep", "kept"), ("meet", "met"), ("sell", "sold"), ("send", "sent"),
                      ("write", "wrote written"), ("eat", "ate eaten"), ("drink", "drank drunk"), ("drive", "drove driven"), ("fly", "flew flown"),
                      ("run", "ran"), ("see", "saw seen"), ("come", "came"), ("know", "knew known"), ("think", "thought"), ("feel", "felt"),
                      ("begin", "began begun"), ("break", "broke broken"), ("choose", "chose chosen"), ("forget", "forgot forgotten"),
                      ("grow", "grew grown"), ("hear", "heard"), ("hold", "held"), ("mean", "meant"), ("ride", "rode ridden"), ("sing", "sang sung"),
                      ("sit", "sat"), ("sleep", "slept"), ("spend", "spent"), ("stand", "stood"), ("swim", "swam swum"), ("teach", "taught"),
                      ("throw", "threw thrown"), ("wake", "woke woken"), ("wear", "wore worn"), ("win", "won"), ("build", "built"),
                      ("catch", "caught"), ("fall", "fell fallen"), ("steal", "stole stolen"), ("speak", "spoke spoken"), ("freeze", "froze frozen"),
                      ("dig", "dug"), ("feed", "fed"), ("fight", "fought"), ("sweep", "swept"), ("tear", "tore torn"), ("lay", "laid")):
    for _f in _forms.split():
        _PAST[_f] = _base
_DOUBLED = re.compile(r"([bdgklmnprt])\1$")


@functools.lru_cache(maxsize=50000)
def _form(word):
    """The form a word is kept and looked for under: "left", "leave", "leaving" are one; so are "plan" and "planned"."""
    word = _PAST.get(word, word)
    if len(word) > 4 and word.endswith("ied"):
        word = word[:-3] + "y"
    elif len(word) > 5 and word.endswith("ing"):
        word = word[:-3]
    elif len(word) > 4 and word.endswith("ed"):
        word = word[:-2]
    word = _DOUBLED.sub(r"\1", word)
    if len(word) > 3 and word.endswith("e"):
        word = word[:-1]
    return word


_DROPPED = re.compile(r"\b(?:" + "|".join(sorted(w for w in _PAST if w in segments.STOP)) + r")\b") if any(w in segments.STOP for w in _PAST) else None


def _said(text):
    """The words of something said, each in the form it's kept under. A past form the everyday reader drops as too
    common to matter ("left") still counts here when its plain form doesn't ("leave"): "i left my umbrella at the
    dentist's" has to be found by "where did i leave my umbrella"."""
    out = {_form(word) for word in segments.words(text)}
    if _DROPPED:
        out |= {_form(w) for w in _DROPPED.findall(str(text or "").lower()) if _PAST[w] not in segments.STOP}
    return out


@functools.lru_cache(maxsize=50000)
def _places(word):
    """Where a word's bits sit in a day's signature: three small numbers. Until Dec 6 the cache held each word's whole
    8,192-bit mask, up to a kilobyte a word, so a Luma that had heard 50,000 words held tens of megabytes for it
    (found by a month-long soak with every day kept)."""
    digest = hashlib.blake2b(word.encode(), digest_size=2 * LIT).digest()
    return tuple(int.from_bytes(digest[2 * n:2 * n + 2], "big") % SIG for n in range(LIT))


def _bits(word):
    out = 0
    for place in _places(word):
        out |= 1 << place
    return out


def _signature(rows):
    places = set()
    for row in rows:
        for word in _said(f"{row[1]} {row[2]}"):
            places.update(_places(word))
    return sum(1 << place for place in places)


_SURFACES = {}
for _f, _base in _PAST.items():
    _SURFACES.setdefault(_form(_base), set()).add(_f)


def _spelled(form):
    """Every way a kept form can be spelled in what was said: itself (a word's form is how the word starts), "stori" for
    "story" ("stories"), and the past forms that don't look like it ("left" for "leav"). A moment that holds a word in
    this form has one of these in it, letter for letter, so a moment with none of them needn't be read word by word."""
    return {form} | ({form[:-1] + "i"} if form.endswith("y") else set()) | _SURFACES.get(form, set())


def _asked(query):
    """What a question's words could have been said as: {the word's form: (the forms that are the same thing, the forms
    that are nearly it)}. The same thing is the same person by another everyday word ("my mother" for "mom"); nearly it
    is Luma's list of everyday words for one thing ("manager" for "boss"), which counts for less."""
    from luma.memory import index
    out = {}
    for word in segments.words(query) - ASKING:
        same = {_form(word)} | {_form(w) for kin in index.KIN.get(word, []) for w in segments.words(kin)}
        near = {_form(w) for w in index.SAME.get(word, ())} - same
        out[_form(word)] = (same, near)
    return out


def _day_of(t, zone):
    return datetime.fromtimestamp(t, zone).strftime("%Y-%m-%d")


def _index(store):
    """Every day's count and signature, read once and kept in step after that."""
    held = _held.get(store)
    if held is None:
        held = {"days": {}, "parts": {}}
        stale = []
        for month in store.all(INDEX, 10 ** 6):
            if month.get("made") != MADE:
                stale.append(month["month"])
            for day, (count, parts, sig) in month["days"].items():
                held["days"][day] = [count, int(sig, 16)]
                held["parts"][day] = parts
        _held[store] = held
        for month in stale:
            for day in [d for d in held["days"] if d.startswith(month)]:
                held["days"][day][1] = _signature(_rows(store, day))
            _write_month(store, month)
    return held


def _write_month(store, month):
    held = _index(store)
    days = {day: [held["days"][day][0], held["parts"][day], format(held["days"][day][1], "x")] for day in held["days"] if day.startswith(month)}
    if days:
        store.put(INDEX, {"month": month, "days": days, "made": MADE}, id=f"tl:{month}")
    elif store.get(INDEX, f"tl:{month}"):
        store.delete(INDEX, f"tl:{month}")


def _part(store, day, part):
    return (store.get(SEGMENT, f"tl:{day}:{part}") or {"rows": []})["rows"]


def _rows(store, day):
    held = _index(store)
    return [row for part in range(held["parts"].get(day, 0)) for row in _part(store, day, part)]


def _put_day(store, day, rows):
    """A whole day, written again: its parts, its count and its signature. No rows, and the day is gone."""
    held = _index(store)
    was = held["parts"].get(day, 0)
    parts = [rows[i:i + PART] for i in range(0, len(rows), PART)]
    for n, part in enumerate(parts):
        store.put(SEGMENT, {"day": day, "part": n, "rows": part}, id=f"tl:{day}:{n}")
    for n in range(len(parts), was):
        store.delete(SEGMENT, f"tl:{day}:{n}")
    if rows:
        held["days"][day], held["parts"][day] = [len(rows), _signature(rows)], len(parts)
    else:
        held["days"].pop(day, None)
        held["parts"].pop(day, None)
    _write_month(store, day[:7])
    if was:   # a day written again is a day something was forgotten from: what was made from it goes too
        from luma.memory import life
        life.story_goes(store, [day])
        _unmean(store, [day])


def add(store, t, you, luma="", channel="", zone=timezone.utc):
    """One moment, kept at the end of its day. False when the store won't hold it (a password, a card number)."""
    from luma.memory.store import mask_long_numbers
    held = _index(store)
    day = _day_of(t, zone)
    row = [round(float(t), 3), mask_long_numbers(str(you or "").strip()[:2000]), mask_long_numbers(str(luma or "").strip()[:1000]), str(channel or "")[:24]]
    count, sig = held["days"].get(day, [0, 0])
    last = max(0, held["parts"].get(day, 1) - 1)
    rows = _part(store, day, last) if count else []
    if len(rows) >= PART:
        last, rows = last + 1, []
    try:
        store.put(SEGMENT, {"day": day, "part": last, "rows": rows + [row]}, id=f"tl:{day}:{last}")
    except ValueError:
        return False
    held["days"][day], held["parts"][day] = [count + 1, sig | _signature([row])], last + 1
    _write_month(store, day[:7])
    return True


def add_day(store, day, rows):
    """A whole day at once (a restore, or a test that builds ten years): rows of [when, they said, Luma said, where]."""
    _put_day(store, day, [[round(float(r[0]), 3), str(r[1]), str(r[2]), str(r[3]) if len(r) > 3 else ""] for r in rows])


def _moment(day, row):
    return {"day": day, "at": row[0], "you": row[1], "luma": row[2], "channel": row[3] if len(row) > 3 else ""}


def on(store, day):
    """Everything said on a day, in order."""
    return [_moment(day, row) for row in _rows(store, day)]


def between(store, start, end, zone=timezone.utc, limit=10 ** 6):
    """Everything said from start up to end, in order."""
    held, out = _index(store), []
    first, last = _day_of(start, zone), _day_of(max(start, end - 1), zone)
    for day in sorted(d for d in held["days"] if first <= d <= last):
        out += [_moment(day, row) for row in _rows(store, day) if start <= row[0] < end]
        if len(out) >= limit:
            break
    return out[:limit]


def find(store, query, now=None, zone=timezone.utc, limit=5, start=None, end=None):
    """The moments that best answer a question, best first. A time in the question ("last Tuesday", "in March") or
    start and end keep it to those days; with a time and no other word that matters, the first moments of that time.
    A day named in a question about how things are ("what time does daycare close on friday") isn't last Friday: when
    the days named hold nothing of what's asked about, every day is looked in."""
    named = start is None and now is not None
    if named:
        start, end, query = _asked_about(query, now, zone)
    terms = _asked(query)
    if not terms:
        if start is None:
            return []
        said = between(store, start, end if end is not None else float("inf"), zone)
        return [m for m in said if not RECALL.match(m["you"])][:limit]
    found = _look(store, terms, start, end, zone, limit)
    if not found and named and start is not None:
        found = _look(store, terms, None, None, zone, limit)
    return _with_meaning(store, query, found, start, end, zone, limit)


# ── By meaning ────────────────────────────────────────────────────────────────────────────────────────────────────
# Words find "i left my umbrella at the dentist's" from "where did i leave my umbrella". They can't find "i twisted my
# ankle stepping off the curb" from "how did i hurt my foot": no word is shared. Where a meaning model that has earned
# it is switched on (MEANT_WITH: none has yet), each moment's meaning is kept as 256 bits, a day to a record, sealed
# like the day itself. A question is turned into
# the same bits, every moment is compared at once (a million of them is 32 MB and tens of milliseconds), and the
# closest few are opened and looked at properly. What's close in meaning is put first, then what only words found. Never sent anywhere; thrown away with the day when
# anything in that day is forgotten, and worked out again from what's left.

_meant = weakref.WeakKeyDictionary()   # store -> {"model": tag, "days": {day: array (moments, 32) of bytes}, "stack": None}
_POP = None


def _numpy():
    global _POP
    import numpy as np
    if _POP is None:
        _POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint16)
    return np


def _as_bits(vector):
    np = _numpy()
    return np.packbits(np.asarray(vector).reshape(-1)[:256] > 0)


def _meanings(store):
    """Every day's bits kept for the model that's here now, read once."""
    from luma.memory import meaning
    np, tag = _numpy(), meaning.tag()
    held = _meant.get(store)
    if held is None or held["model"] != tag:
        import base64
        held = {"model": tag, "days": {}, "stack": None}
        for record in store.all(MEANT, 10 ** 6):
            if record.get("model") == tag and record.get("bits"):
                bits = np.frombuffer(base64.b64decode(record["bits"]), dtype=np.uint8)
                if bits.size == 32 * int(record.get("n") or 0):
                    held["days"][record["day"]] = bits.reshape(-1, 32)
        _meant[store] = held
    return held


def _unmean(store, days):
    """These days changed (something was forgotten): their bits go, so nothing forgotten can be found by what it meant."""
    held = _meant.get(store)
    for day in days:
        store.delete(MEANT, f"tl:{day}:m")
        if held is not None:
            held["days"].pop(day, None)
    if held is not None:
        held["stack"] = None


def catch_up(store, most=CAUGHT_UP):
    """Work out the meaning of moments that don't have one yet, the newest days first, at most `most` of them. Returns
    how many were worked out; 0 when no meaning model is switched on."""
    from luma.memory import meaning
    if not meaning.available(store) or meaning.engine() not in MEANT_WITH:
        return 0
    import base64
    np, index, held, done = _numpy(), _index(store), _meanings(store), 0
    for day in sorted(index["days"], reverse=True):
        have = held["days"].get(day)
        count = index["days"][day][0]
        if have is not None and len(have) == count:
            continue
        if done >= most:
            break
        rows = _rows(store, day)
        keep = have if have is not None and len(have) < len(rows) else np.zeros((0, 32), dtype=np.uint8)
        fresh = []
        for row in rows[len(keep):]:
            vector = meaning._embed(row[1])
            fresh.append(_as_bits(vector) if vector is not None else np.zeros(32, dtype=np.uint8))   # nothing to read in it: no bits
        bits = np.vstack([keep] + fresh) if fresh else keep
        store.put(MEANT, {"day": day, "model": held["model"], "n": int(len(bits)), "bits": base64.b64encode(bits.tobytes()).decode()}, id=f"tl:{day}:m")
        held["days"][day], held["stack"] = bits, None
        done += len(fresh)
    return done


def _stack(held):
    np = _numpy()
    if held["stack"] is None:
        days = sorted(held["days"])
        if not days:
            return None
        held["stack"] = (np.vstack([held["days"][d] for d in days]), [d for d in days for _ in range(len(held["days"][d]))],
                         [i for d in days for i in range(len(held["days"][d]))])
    return held["stack"]


def by_meaning(store, query, limit=5, start=None, end=None, zone=timezone.utc, close=None):
    """The moments closest in meaning to a question, closest first, each with how close ("close", a cosine). Only the
    ones close enough to count. Nothing when no meaning model is switched on."""
    from luma.memory import meaning
    if not meaning.available(store) or meaning.engine() not in MEANT_WITH or not stats(store)["moments"]:
        return []
    asked = meaning._embed(meaning.asking(query))
    if asked is None:
        return []
    np = _numpy()
    catch_up(store)
    stack = _stack(_meanings(store))
    if stack is None:
        return []
    bits, days, places = stack
    apart = _POP[np.bitwise_xor(bits, _as_bits(asked))].sum(axis=1)
    apart = np.where(bits.any(axis=1), apart, 256)                                             # a moment with no bits is never close
    close = meaning.close_enough() if close is None else close
    exact = meaning.engine() in ("small", "test")       # the big model is too slow to read forty moments again for one question
    found, opened = [], {}
    for at in np.argsort(apart, kind="stable")[:LOOKS]:
        guess = float(np.cos(np.pi * float(apart[at]) / 256.0))
        if not exact and guess < close:
            break
        day, place = days[int(at)], places[int(at)]
        rows = opened.setdefault(day, _rows(store, day))
        if place >= len(rows):
            continue
        row = rows[place]
        if RECALL.match(row[1]) or (start is not None and not (start <= row[0] < (end if end is not None else float("inf")))):
            continue
        how = guess
        if exact:
            vector = meaning._embed(row[1])
            how = float(np.dot(vector, asked)) if vector is not None else 0.0
        if how >= close:
            found.append((how, row[0], {**_moment(day, row), "close": round(how, 3)}))
    return [m for _, _, m in sorted(found, key=lambda f: (-f[0], -f[1]))[:limit]]


def _with_meaning(store, query, found, start, end, zone, limit):
    """What words found, with what they missed added by meaning. What's close in meaning comes first, the closest first,
    whether or not a word of it is in the question; then what only words found. A common word shared by accident ("my
    foot fell asleep") shouldn't outrank what was meant ("i twisted my ankle")."""
    try:
        meant = by_meaning(store, query, limit, start, end, zone)
    except Exception:
        meant = []
    if not meant:
        return found
    have = {(m["day"], m["at"]) for m in meant}
    return (meant + [m for m in found if (m["day"], m["at"]) not in have])[:limit]


def _look(store, terms, start, end, zone, limit):
    held = _index(store)
    first = _day_of(start, zone) if start is not None else ""
    last = _day_of(max(start or 0, end - 1), zone) if end is not None else "9999"
    days = [day for day in held["days"] if first <= day <= last]
    def holds(forms):
        masks = [_bits(form) for form in forms]
        return {day for day in days if any(held["days"][day][1] & b == b for b in masks)}
    exact = {word: holds(same) for word, (same, near) in terms.items()}
    nearly = {word: holds(near) - exact[word] if near else set() for word, (same, near) in terms.items()}
    # A word in few days says more. A word's own rarity is what counts: "report" said once isn't made common by "boss",
    # a nearly-the-same word, being said every day.
    weight = {word: 1.0 / (1 + (len(exact[word]) or len(nearly[word]))) for word in terms}
    score = {}
    for word in terms:
        for day in exact[word]:
            score[day] = score.get(day, 0.0) + weight[word]
        for day in nearly[word]:
            score[day] = score.get(day, 0.0) + weight[word] * NEARLY
    found, held_it = [], 0
    spelled = sorted(set().union(*(_spelled(form) for same, near in terms.values() for form in same | near)))
    ranked = sorted(sorted(score, reverse=True), key=lambda d: -score[d])                    # best first; of equals, the newest
    for day in ranked[:OPEN * 3]:
        if held_it >= OPEN:
            break
        before = len(found)
        for row in _rows(store, day):
            if start is not None and not (start <= row[0] < (end if end is not None else float("inf"))):
                continue
            text = f"{row[1]} {row[2]}"
            low = text.lower()
            if not any(way in low for way in spelled):
                continue
            said = _said(text)
            hit = sum(weight[word] * (1.0 if same & said else NEARLY if near & said else 0.0) for word, (same, near) in terms.items())
            if hit and not RECALL.match(row[1]):
                found.append((hit, row[0], _moment(day, row)))
        held_it += len(found) > before                                                       # a signature can say yes for nothing
    return [m for _, _, m in sorted(found, key=lambda f: (-f[0], -f[1]))[:limit]]


def _asked_about(query, now, zone):
    """(start, end, the question without the words that named the time): a date ("on december 4", "the 14th"), a day
    ("yesterday", "on tuesday": the last one), or a stretch ("in march", "last spring", "three weeks ago")."""
    from luma.agent import dates
    from luma.memory import when
    low = str(query or "").lower()
    today = datetime.fromtimestamp(now, zone).replace(hour=0, minute=0, second=0, microsecond=0)
    date, where = dates.named(low, now, zone, past=True)
    if date:
        start = datetime(date.year, date.month, date.day, tzinfo=zone)
        return start.timestamp(), (start + timedelta(days=1)).timestamp(), low[:where[0]] + " " + low[where[1]:]
    found = _DAY.search(low)
    if found:
        if found["rel"]:
            back = {"today": 0, "yesterday": 1}.get(found["rel"].lower(), 2)
        else:
            names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
            back = (today.weekday() - names.index(found["day"][:3].lower())) % 7 or 7        # "on tuesday", said on a Tuesday, is last week's
        start = today - timedelta(days=back)
        return start.timestamp(), (start + timedelta(days=1)).timestamp(), low[:found.start()] + " " + low[found.end():]
    span = when.window(query, now, zone)
    if span:
        start, end = (t.timestamp() if hasattr(t, "timestamp") else t for t in span[:2])
        return start, end, query
    return None, None, query


def forget_day(store, day):
    held = _index(store)
    count = held["days"].get(day, [0])[0]
    _put_day(store, day, [])
    return count


def forget_matching(store, matches, keys=()):
    """Every moment matches() says yes to, gone, and its day's signature made again from what's left. Every day is
    opened: forgetting has to be right before it's fast. (The signatures could say which days hold a word, but what's
    being forgotten is matched by how a word starts, "interview" taking "the interviewer" with it, and a signature only
    knows whole words: a day skipped on its say-so would keep what they asked to have forgotten.) keys isn't used."""
    held, gone = _index(store), 0
    for day in sorted(held["days"]):
        rows = _rows(store, day)
        kept = [row for row in rows if not matches(f"{row[1]} {row[2]}")]
        if len(kept) < len(rows):
            gone += len(rows) - len(kept)
            _put_day(store, day, kept)
    return gone


def forget_before(store, cutoff, zone=timezone.utc):
    """Everything said before cutoff."""
    held, gone, edge = _index(store), 0, _day_of(cutoff, zone)
    for day in sorted(d for d in held["days"] if d <= edge):
        rows = _rows(store, day)
        kept = [row for row in rows if row[0] >= cutoff]
        if len(kept) < len(rows):
            gone += len(rows) - len(kept)
            _put_day(store, day, kept)
    return gone


def forget_last(store, within, now, zone=timezone.utc):
    """The newest moment, when it was said in the last `within` seconds ("forget that")."""
    held = _index(store)
    for day in sorted(held["days"], reverse=True)[:2]:
        rows = _rows(store, day)
        if rows and now - rows[-1][0] < within:
            _put_day(store, day, rows[:-1])
            return 1
        if rows:
            break
    return 0


def forget_all(store):
    held = _index(store)
    gone = sum(count for count, _ in held["days"].values())
    if gone:
        from luma.memory import life
        life.story_goes(store, list(held["days"]))            # a story made from what was said goes with it
    for day, parts in list(held["parts"].items()):          # by name, so nothing is opened to be thrown away
        for part in range(parts):
            store.delete(SEGMENT, f"tl:{day}:{part}")
    for month in {day[:7] for day in held["days"]}:
        store.delete(INDEX, f"tl:{month}")
    _unmean(store, list(held["days"]))
    _held.pop(store, None)
    return gone


def stats(store):
    """How much is kept: days, moments, and the first and last day."""
    held = _index(store)
    days = sorted(held["days"])
    return {"days": len(days), "moments": sum(count for count, _ in held["days"].values()), "first": days[0] if days else None,
            "last": days[-1] if days else None}


def days_ago(day, now, zone=timezone.utc):
    then = datetime.strptime(day, "%Y-%m-%d").date()
    return (datetime.fromtimestamp(now, zone).date() - then) // timedelta(days=1)
