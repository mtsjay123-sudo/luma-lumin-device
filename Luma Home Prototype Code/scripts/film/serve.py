"""A Luma for filming: seeded with a few things said, no brain (so everything it says here is done by its own code)."""
import sys, tempfile, threading, time
from pathlib import Path
from luma.agent.runtime import Agent
from luma.control.server import make_server
from luma.memory.store import Store

root = Path(tempfile.mkdtemp())
store = Store(root / "s.db", root / "k")
store.set_setting("signed_up", True)
store.set_setting("luma_account_pending", {"email": "sam@example.invalid", "name": "Sam"})
agent = Agent(store=store, use_model=False)
for line in ["my sister's name is Dana", "my mom's birthday is June 3", "I left my keys on the hook by the door", "I'm allergic to shellfish",
             "my mom lives in Tampa", "add milk and eggs to my shopping list", "every weekday at 8, tell me what's on my to-do list",
             "I don't need advice, I just need to vent", "please don't bring up my ex again", "remind me to water the plants tomorrow at 9am"]:
    agent.chat(line)
server = make_server(agent, int(sys.argv[1]))
print("serving", server.server_port, flush=True)
server.serve_forever()
