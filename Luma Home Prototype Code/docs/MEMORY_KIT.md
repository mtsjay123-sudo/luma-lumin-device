# The memory kit: Luma's memory for another assistant

The owner, Dec 4: "a way for these companies to have endless memory". This is the first thing another company can
plug into. It's the same memory Luma has, with no Luma in it: an assistant hands it what was said and asks it what
it knows. The model that does the talking is theirs.

## In Python

```python
from luma.memory.kit import Memory

memory = Memory("/var/lib/acme/memory/user-4821")      # a folder for one person
memory.heard("i left the spare key under the blue flowerpot", reply="Got it.")
memory.remember("My sister's name is Dana")            # a lasting fact

lines = memory.context("where's my spare key?")        # a few lines to put in front of any model
# On Friday Dec 4 they said: i left the spare key under the blue flowerpot

memory.ask("what did i say on tuesday")                # moments, by words or by the time named
memory.recall("what's my sister called")               # facts, knowing what's true now
memory.forget_about("the spare key")                   # exact: every moment and fact that mentions it
```

`PYTHONPATH=src python3 scripts/memory_kit_example.py` runs twenty lines of it with a stand-in model.

## From anything else

```
LUMA_MEMORY_KEY=<a long random string> python scripts/memory_service.py --folder /var/lib/acme/memory --port 8765
```

`POST /heard`, `/ask`, `/context`, `/remember`, `/recall`, `/forget`, `/stats`, each with `Authorization: Bearer <key>`
and `"who"` in the body. One folder per person. It listens on the machine it runs on and nowhere else, and it won't
start without a key.

## What it promises

| | |
|---|---|
| Kept | Every moment, in order, to the second; and lasting facts that know what's true now from what used to be. |
| Found | By the words of a question (and other forms of them: "leave" finds "left"), by a time it names, in milliseconds at ten years. |
| Sealed | Everything on disk is encrypted with a key that sits beside the database and nowhere else. |
| Private | The kit opens no connection. Nothing is logged. A card number is masked before it's kept. |
| Safe | A moment someone might not be safe in is never kept, so it's never said back. That check can be replaced with the assistant's own (`keeps=`). It can't be removed. |
| Forgotten | A moment, a subject, a day, everything before a date, everything. Exact before fast. |
| The vault | The only thing that leaves, and only after `vault_yes(version)` with the words a person was shown. Each day is locked a second time; whoever holds the copy can't read it. `vault_stop()` empties it. |

Measured through the real sealed store on a cloud machine, a made-up person saying 60 things a day: ten years is
219,050 moments in 55 MB and a question takes 10 ms; fifty years is 263 MB and 58 ms (`scripts/timeline_eval.py`).

## What it isn't

- Not a hosted service and not a package on an index. It's a class in this repository and a small local server.
- Not a model. It finds what was said; it doesn't write a reply.
- Not found by meaning. A question that shares no word with the moment finds nothing. The mechanism is built, and both
  meaning models Luma has were counted with it and failed (the right moment first 0 and 2 times in 12, with something
  "found" for a thing never said 4 to 12 times in 12), so it's off.
- English word forms. One process at a time uses a folder.
- Not priced, not licensed to anyone, and no company has used it. Those are the owner's.

Tests: `tests/test_memory_kit.py`.
