"""Home to home, shown end to end in one process: two Lumas that have never met, linked by their two owners, with a
stand-in carrier between them that keeps only what a carrier could ever see.

    PYTHONPATH=src python3 scripts/home_to_home.py

Nothing here touches a network. The route through Luma's real relay isn't built."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from luma.agent import homes  # noqa: E402
from luma.agent.runtime import Agent  # noqa: E402
from luma.memory.store import Store  # noqa: E402


def home(root, name):
    (root / name).mkdir()
    agent = Agent(store=Store(root / name / "s.db", root / name / "k"), use_model=False)
    agent.store.set_setting(homes.SETTING, True)
    return agent


def main():
    say = print
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        maya, mom, relay = home(root, "maya"), home(root, "mom"), homes.Relay()
        say("1. Maya, in Tokyo, asks her Luma for an invite.")
        made = homes.invite(maya, "Maya's home")
        say(f"   Her Luma gives her twelve digits to read to her mom on the phone: {made['code']}")
        say(f"   The invite itself ({len(made['invite'])} characters) can travel any way at all. The digits aren't in it.")
        say("2. Her mom, in Ohio, types the digits beside the invite. That's her yes.")
        try:
            homes.accept(mom, made["invite"], "0000 0000 0000")
        except homes.Refused as why:
            say(f"   (A wrong code first: \"{why}\")")
        got = homes.accept(mom, made["invite"], made["code"], "Mom's home")
        homes.finish(maya, got["answer"])
        to_mom, to_maya = homes.view(maya)["homes"][0]["id"], homes.view(mom)["homes"][0]["id"]
        say("   Linked. Nothing may cross yet.")
        try:
            homes.send(maya, to_mom, "note", "goodnight, love you")
        except homes.Refused as why:
            say(f"3. Maya tries a note before saying yes to notes: \"{why}\"")
        homes.allow(maya, to_mom, "note"); homes.allow(maya, to_mom, "free"); homes.allow(mom, to_maya, "note")
        say("4. Each owner says yes to what may leave her own home. Then:")
        homes.send(maya, to_mom, "note", "goodnight, love you")
        homes.send(maya, to_mom, "free", minutes=45)
        homes.send(mom, to_maya, "note", "call me when you're up, sweetheart")
        relay.carry(maya, mom)
        for who, agent in (("Mom's Luma has", mom), ("Maya's Luma has", maya)):
            for item in homes.waiting(agent):
                say(f"   {who}: {item['line']}")
        say("5. What the carrier saw, all of it:")
        for seen in relay.seen:
            say(f"   an envelope of {seen['bytes']} bytes for home {seen['to'][:8]}...")
        say("   No sender, no words, and every envelope the same size whatever was in it.")
        say("6. Maya ends the link with a word.")
        homes.unlink(maya, to_mom)
        relay.carry(maya, mom)
        try:
            homes.send(mom, to_maya, "note", "are you there")
        except homes.Refused as why:
            say(f"   Mom's Luma, asked to send one more: \"{why}\"")
        say(json.dumps({"carried": relay.carried, "kinds_that_can_cross": list(homes.KINDS)}))


if __name__ == "__main__":
    main()
