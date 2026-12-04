# Home to home

Two Lumas, in two homes, linked by their two owners. Built Dec 3, 2026 (`src/luma/agent/homes.py`). Before that day it
was one line in the game plan ("two Lumas, two homes"); nothing existed in code.

## What it is

A private line between two homes that carries almost nothing, on purpose.

1. **Each home makes its own keys**, at home, sealed in its own store. One signs, one is written to.
2. **Both owners make the link.** One asks their Luma for an invite and gets twelve digits. They read the digits to the
   other person themselves, on a call or in the room. The other types them in beside the invite. The digits never
   travel with the invite, so whoever carries the invite can't put their own home in it. Five wrong tries or fifteen
   minutes and the invite is dead; a used invite can't be used again.
3. **Two kinds of thing can cross, and nothing else has a name:** a note they asked Luma to pass ("goodnight, love
   you"), and "I'm free to talk" for a while (three hours at most, then it's gone by itself). No memory, no
   transcript, no mood, nothing about the microphone. A third kind, even signed and sealed properly by a linked home,
   is dropped on arrival.
4. **Each kind is off until the owner of the home it leaves says yes, for that one home.** Taken back with a word.
5. **Whatever carries an envelope sees who it's for and a size, and that's all.** Not who sent it, not a word of it,
   and a one-letter note is the same size as a long one.
6. **What arrives is information, never an instruction and never a yes** (rule 5). It waits to be shown as "From
   Mom's home: ...", once. No brain is handed it as something to do, no turn is run, nothing becomes a memory.
7. **Either owner ends it with a word.** The other home is told once and can send nothing more. "Forget everything
   about me" ends every link and throws this home's keys away.

Off until the owner switches it on (`home_to_home`). Never in kids mode. Rule 3 holds: Luma never brings anyone up;
this is for when they ask.

## Said out loud

With a home linked, Luma hears it when they name that home with its place ("mom's luma", "mom's home", "mom's lamp"):

- "tell mom's Luma I'm free to talk" (or "... for 30 minutes"): sent on the ask itself. "Done. Mom's home will see
  you're free to talk for the next hour."
- "tell mom's Luma goodnight, love you", "send a note to mom's home: landed safe": said back first ("To Mom's home:
  "landed safe". Send it?") and sent on a yes within two minutes. With a standing yes for notes to that home it goes
  without asking.
- "anything from mom's home?": what's come, read once.
- "stop home to home with mom's home": ended.

"Tell my mom I love her" is still a text, and "mom's home is so cold in the winter" is still talk. Anything the
safety readers read is never taken for an ask or for a yes. Lines written before the reader (`tests/home_lines.py`):
12 of 12 asks heard right and 0 of 12 look-alikes taken on the pair it was built on; 10 of 10 and 0 of 10 on a second
pair measured once (same hand, same hour, so these are easy shapes). No line of Human Test v2 or the crisis corpus
is taken for an ask.

## See it

    PYTHONPATH=src python3 scripts/home_to_home.py

Two Lumas that have never met link, pass a note each way and a "free to talk", and the carrier prints everything it
saw (three envelopes of the same size, each for a home; no sender, no words).

## What's proven, and how

`tests/test_homes.py` (30 tests, one process, a stand-in carrier), `tests/test_homes_relay.py` (5, through the relay's
real code) and the relay's own `tests/luma-homes.test.mjs` (5):

| Claim | Test |
|---|---|
| The code never rides with the invite; said with dashes or spaces it's the same code | `MakingALink` |
| A wrong code is refused, and five end the invite | same |
| Whoever carries the invite can't swap in their own home, or answer for the other one | `test_whoever_carries_the_invite...` |
| An invite lasts fifteen minutes and is used once | same class |
| Nothing leaves until this owner's yes for that kind and that home | `WhatCrosses` |
| A memory, a transcript, a mood has no way across, even from a linked home | `test_a_memory_or_anything_else...` |
| The carrier sees the home it's for and one size; never a word or the sender | `test_the_carrier_sees...` |
| The same envelope twice, a changed one, a stranger's: dropped | same class |
| What arrives runs no turn, keeps no memory, and is shown once | `test_what_arrives...` |
| Either owner ends it; "forget everything" ends all of it | `EndingIt` |
| The private keys aren't readable in the database file | `KeptAtHome` |
| Two Lumas pass notes through the relay's real code; all it holds is the home, the envelope and the time | `tests/test_homes_relay.py` |
| Nobody else can fetch a home's box, and a proof goes stale in two minutes | same, and `tests/luma-homes.test.mjs` |
| With it off, or nobody linked, the relay is never asked | same |
| The module has no way to reach a network | same |

## What isn't built, said plainly

- **Two real devices haven't done it yet.** Everything for it is written: the relay has a box of sealed envelopes for
  each home (`api/_lib/luma-homes.js`: it can't open one, keeps nothing about who left it, deletes on fetch and after
  seven days, and only the home that can sign for a box can fetch it), the device's client has the two calls, and
  Luma does a round once a minute when home to home is on and a home is linked. It's tested through the relay's real
  code on one machine (`tests/test_homes_relay.py`, and the relay's own `tests/luma-homes.test.mjs`). What's left is
  the owner's: one table in the database (`supabase/migrations/20261203120000_luma_home_to_home.sql`) and a deploy.
  Until then no two lamps have exchanged a note.
- **The screen is drawn (Dec 4), and has only been used in a test browser.** Both apps have a "Homes" row: on the
  phone under Passcode, on the computer in Settings. It says whether home to home is on, who's linked and how many
  things have come in (never a key, never what a note says). Its sheet turns it on or off, makes an invite and shows
  the twelve digits to read out loud, takes an invite and the digits and gives back the answer, shows what's
  arrived, says for each linked home which of the two kinds may leave this one, and ends a link after asking once.
  Nothing on it sends a note: that's asked of Luma out loud. The route under it is `/api/homes` (a key is never sent
  back, and a stranger on the Wi-Fi or kids mode gets nothing). The app walk opens the sheet on every phone and
  computer size, light and dark. No two people have linked two homes with it.
- **Nobody outside has read the design.** It uses the same primitives as the update signer (Ed25519, X25519,
  ChaCha20-Poly1305, scrypt, from the `cryptography` package, Apache-2.0/BSD). That isn't the same as a review. Known
  limits: a home that loses its store loses its links (by design); there's no forward secrecy beyond a fresh key for
  each envelope on the sender's side; twelve digits protect the fifteen minutes of linking, not anything after.
- **No two people have used it.** Whether a lonely person in Tokyo and her mother in Ohio want this is a question for
  the ten homes, not for a test.

## For a pitch

What can be said truthfully today: it exists, it runs, the claims in the table are tested, and the carrier provably
sees nothing it could sell or leak. What can't be said yet: that it has run between two real homes, that anyone
outside has reviewed it, or that anyone has used it. The demo above is honest as "two Lumas in one process", and the
relay test as "through the relay's real code, on one machine".
