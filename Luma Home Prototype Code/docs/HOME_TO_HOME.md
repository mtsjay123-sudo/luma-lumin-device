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

## See it

    PYTHONPATH=src python3 scripts/home_to_home.py

Two Lumas that have never met link, pass a note each way and a "free to talk", and the carrier prints everything it
saw (three envelopes of the same size, each for a home; no sender, no words).

## What's proven, and how

`tests/test_homes.py`, 18 tests, in one process with a stand-in carrier:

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
| The module has no way to reach a network | same |

## What isn't built, said plainly

- **Nothing carries envelopes between two real devices yet.** `outbox()` hands sealed envelopes to whoever asks and
  `deliver()` takes one in; the route through Luma's relay (a box of envelopes per home, fetched only by the home that
  can sign for it, counts and nothing else kept) is the next piece. Until then this runs in one process.
- **No screen and no spoken ask.** The apps have no "Homes" row, and "tell mom's Luma I'm free to talk" isn't heard by
  the chat path yet. `homes.view()` is ready for the apps.
- **Nobody outside has read the design.** It uses the same primitives as the update signer (Ed25519, X25519,
  ChaCha20-Poly1305, scrypt, from the `cryptography` package, Apache-2.0/BSD). That isn't the same as a review. Known
  limits: a home that loses its store loses its links (by design); there's no forward secrecy beyond a fresh key for
  each envelope on the sender's side; twelve digits protect the fifteen minutes of linking, not anything after.
- **No two people have used it.** Whether a lonely person in Tokyo and her mother in Ohio want this is a question for
  the ten homes, not for a test.

## For a pitch

What can be said truthfully today: it exists, it runs, the claims in the table are tested, and the carrier provably
sees nothing it could sell or leak. What can't be said yet: that it works between two real homes, that anyone has
reviewed it, or that anyone has used it. The demo above is honest as "two Lumas in one process".
