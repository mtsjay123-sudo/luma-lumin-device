"""The timeline: everything said, in order, kept for as long as they choose, and found in milliseconds at any size.

The diary kept each turn as a row of its own, at most five thousand of them, for at most ninety days, and answered a
question by opening every row. That's a notebook. The owner asked for the other thing (Dec 4): memory with no end, in
order, down to the small details.

How it's kept. A day is the unit. Each day's moments (when, what they said, what Luma said, where it was said) are
sealed together in parts of at most PART moments, so a day costs a few records however much was said. Beside the days
is a small index, sealed too, one record a month: for each day, how many moments it holds and a signature of the words
in it (SIG bits; a word turns on two of them). The signatures of every day ever kept are held in memory when they're
first needed: half a kilobyte a day, so ten years is under two megabytes and a lifetime is twenty.

How it's found. A question's words are looked up in the signatures, which says which days could hold them without
opening one. Days are ranked by how many of the question's words they could hold, rare words counting most, and only
the best few are opened and read. A signature can say yes for a day that doesn't hold the word (that day is opened
and nothing is found in it); it can never say no for a day that does. A question about a time ("last Tuesday", "in
March") goes straight to those days.

What's never in it: anything in kids mode, a moment the safety readers read (Luma never says those back), and a
password or a card number (the store refuses them; a long number is kept masked). Forgetting takes a moment, a day,
everything that mentions a thing, or all of it, and the day's signature is made again from what's left, so nothing
forgotten can be found by its words either.

Nothing here sends anything anywhere. See docs/MEMORY.md for what leaves a home, when, and sealed how."""
from __future__ import annotations

import hashlib
import re
import weakref
from datetime import datetime, timedelta, timezone

from luma.memory import segments

PART = 200            # moments in one sealed record
SIG = 4096            # bits in a day's signature
OPEN = 8              # days opened for one question
SEGMENT, INDEX = "moments", "tlindex"
# words in a question that ask, and don't name the thing asked about
ASKING = segments.words("say said saying talk talked talking tell told telling mention mentioned mentioning speak spoke talking chat chatted "
                        "conversation discuss discussed bring brought time day days week weeks month months year years ago last yesterday "
                        "today tonight morning afternoon evening night earlier before recently lately back then around")

# A question about what was said is a moment too, and it's kept; it's never handed back as the answer to the next one.
RECALL = re.compile(r"^\W*(?:(?:hey |ok(?:ay)? )?luma[, ]+)?(?:what|when|where|who|which|did|do you remember|remind me|tell me)\b[^.!]{0,80}"
                    r"\b(?:say|said|tell|told|talk|talked|mention|mentioned|talking)\b", re.I)
_DAY = re.compile(r"\b(?:(?P<rel>yesterday|today|the day before yesterday)|(?:on |last |this past )?(?P<day>mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)day)\b", re.I)

_held = weakref.WeakKeyDictionary()   # store -> {"days": {day: [moments, signature]}, "parts": {day: parts}}


def _bits(word):
    digest = hashlib.blake2b(word.encode(), digest_size=4).digest()
    return (1 << (int.from_bytes(digest[:2], "big") % SIG)) | (1 << (int.from_bytes(digest[2:], "big") % SIG))


def _signature(rows):
    sig = 0
    for row in rows:
        for word in segments.words(f"{row[1]} {row[2]}"):
            sig |= _bits(word)
    return sig


def _day_of(t, zone):
    return datetime.fromtimestamp(t, zone).strftime("%Y-%m-%d")


def _index(store):
    """Every day's count and signature, read once and kept in step after that."""
    held = _held.get(store)
    if held is None:
        held = {"days": {}, "parts": {}}
        for month in store.all(INDEX, 10 ** 6):
            for day, (count, parts, sig) in month["days"].items():
                held["days"][day] = [count, int(sig, 16)]
                held["parts"][day] = parts
        _held[store] = held
    return held


def _write_month(store, month):
    held = _index(store)
    days = {day: [held["days"][day][0], held["parts"][day], format(held["days"][day][1], "x")] for day in held["days"] if day.startswith(month)}
    if days:
        store.put(INDEX, {"month": month, "days": days}, id=f"tl:{month}")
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
    start and end keep it to those days; with a time and no other word that matters, the first moments of that time."""
    from luma.memory import when
    held = _index(store)
    if start is None and now is not None:
        start, end, query = _asked_about(query, now, zone)
    first = _day_of(start, zone) if start is not None else ""
    last = _day_of(max(start or 0, end - 1), zone) if end is not None else "9999"
    days = [day for day in held["days"] if first <= day <= last]
    terms = {word: _bits(word) for word in segments.words(query) - ASKING}
    if not terms:
        if start is None:
            return []
        said = between(store, start, end if end is not None else float("inf"), zone)
        return [m for m in said if not RECALL.match(m["you"])][:limit]
    could = {word: [day for day in days if held["days"][day][1] & bits == bits] for word, bits in terms.items()}
    weight = {word: 1.0 / (1 + len(hits)) for word, hits in could.items()}                     # a word in few days says more
    score = {}
    for word, hits in could.items():
        for day in hits:
            score[day] = score.get(day, 0.0) + weight[word]
    found, held_it = [], 0
    ranked = sorted(sorted(score, reverse=True), key=lambda d: -score[d])                    # best first; of equals, the newest
    for day in ranked[:OPEN * 3]:
        if held_it >= OPEN:
            break
        before = len(found)
        for row in _rows(store, day):
            if start is not None and not (start <= row[0] < (end if end is not None else float("inf"))):
                continue
            said = segments.words(f"{row[1]} {row[2]}")
            hit = sum(weight[word] for word in terms if word in said)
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
    """Every moment matches() says yes to, gone, and its day's signature made again from what's left. keys: words every
    such moment has, when they're known, so only the days that could hold them are opened."""
    held, gone = _index(store), 0
    need = [_bits(word) for word in segments.words(" ".join(keys))]
    for day in sorted(held["days"]):
        if any(held["days"][day][1] & bits != bits for bits in need):
            continue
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
    for day, parts in list(held["parts"].items()):          # by name, so nothing is opened to be thrown away
        for part in range(parts):
            store.delete(SEGMENT, f"tl:{day}:{part}")
    for month in {day[:7] for day in held["days"]}:
        store.delete(INDEX, f"tl:{month}")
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
