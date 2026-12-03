# A person's voice for Luma

Luma's new voice (Chatterbox-Turbo, MIT) can learn a voice from about a minute of clean recording. This is how a real
person's voice comes in, with their yes (`src/luma/audio/donor.py`, `scripts/voice_donor.py`). Luma with a person's
voice is still Luma: it never says it's that person, and it never says it's a person.

## For the person recording (five minutes)

1. Somewhere quiet with soft things around (a bedroom, a closet of clothes). No fan, no music, no road.
2. The phone's own voice recorder, on its best quality, a hand's width from your mouth.
3. Read the lines below the way you'd talk to a friend at the end of the day. Not a radio voice. About a minute.
4. Send the file as it is (don't send it through an app that squeezes sound; email or AirDrop is fine).

Print the lines and the words you're agreeing to:

    python scripts/voice_donor.py script

## What they agree to

The exact words are `donor.CONSENT` (version 1). In short: the recording may be used to make the voice Luma speaks
with, in Luma's products and in showing them; Luma will never say it is them; their voice won't be used to make it
seem they said something as themselves; they can take it back at any time and everything is deleted from then on.
Read it to them and give them a copy. Whether they're paid, and a signed paper beside this, is between the company and
them; this file is the record the code checks, not a contract a lawyer wrote.

## Bringing it in

    python scripts/voice_donor.py agreement "Their Name" > consent.json     # then set "agreed": true WITH them
    python scripts/voice_donor.py check recording.wav                        # says what to fix, in plain words
    python scripts/voice_donor.py install recording.wav consent.json
    python scripts/voice_donor.py status
    python scripts/voice_donor.py remove                                     # they took it back

The code refuses to use a voice unless the agreement is whole (their name, the day, the exact words, `"agreed": true`)
and is about this very recording (its fingerprint is kept in the agreement). Swap the recording or edit the agreement
and Luma goes back to the voice it had.

## Not done

Nothing has been heard. The checks were tried on recordings made in code (`tests/test_voice_donor.py`), never on a
person. Whether Chatterbox-Turbo sounds like them from one minute, and whether it's better than its own voice (which
the owner chose by ear on Nov 21), is for ears on a Mac, after an install. The classic voice (everything that isn't Apple Silicon) can't learn a person's voice; there Luma
sounds as it did.
