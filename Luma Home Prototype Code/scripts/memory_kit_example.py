#!/usr/bin/env python3
"""The memory kit with a model that isn't Luma's: twenty lines an assistant would add.

    PYTHONPATH=src python3 scripts/memory_kit_example.py

`their_model` stands in for whatever model the assistant already calls. The kit hands it a few lines of what this
person has said before, and keeps what's said now. Nothing here opens a connection.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from luma.memory.kit import Memory  # noqa: E402


def their_model(system, said):
    """A stand-in: it just shows what it was handed."""
    return f"(a model's reply, written knowing:\n{system or '   nothing yet'})"


def turn(memory, said):
    known = memory.context(said)                               # what bears on this, from everything said before
    reply = their_model("\n".join("   " + line for line in known.splitlines()), said)
    memory.heard(said, reply=reply)                            # and this turn is kept, sealed
    return reply


def main():
    with tempfile.TemporaryDirectory() as folder, Memory(Path(folder) / "user-4821") as memory:
        memory.remember("My sister's name is Dana")
        for said in ("i left the spare key under the blue flowerpot by the back door",
                     "the plumber quoted me four hundred dollars to fix the water heater",
                     "where did i leave the spare key?",
                     "what's my sister called?"):
            print("they say:", said)
            print(turn(memory, said), "\n")
        print("forgetting the spare key:", memory.forget_about("the spare key"), "things went")
        print("asked again:", memory.ask("where did i leave the spare key?"))
        print("kept:", memory.stats())


if __name__ == "__main__":
    main()
