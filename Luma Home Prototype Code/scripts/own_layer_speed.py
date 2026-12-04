"""How long Luma's own code takes on a turn before any brain is asked: the readers, the small models, the store.

    PYTHONPATH=src python3 scripts/own_layer_speed.py            (--profile: where the time goes)

No brain and no voice run here, so this says nothing about how fast a conversation is on a lamp: it says how much of a
turn is Luma's own layer."""
import cProfile, pstats, sys, tempfile, time
from pathlib import Path
from luma.agent.runtime import Agent
from luma.memory.store import Store
SAID = ["set a timer for ten minutes", "what time is it", "i had such a long day at work", "my sister's name is Dana", "add milk to my shopping list",
        "ugh my boss moved the deadline again", "what's on my list", "i'm kinda nervous about tomorrow", "remind me to call mom at 6", "you're my only friend",
        "do you think i was too harsh with her", "lol that's so true", "how many ounces in a cup", "i miss my dad", "thanks for listening"]
with tempfile.TemporaryDirectory() as temp:
    store = Store(Path(temp) / "s.db", Path(temp) / "k"); agent = Agent(store=store, use_model=False)
    agent.chat("hello")                                   # the first turn loads the small models
    times = []
    def run():
        for said in SAID * 2:
            t = time.perf_counter(); agent.chat(said); times.append((time.perf_counter() - t, said))
    if "--profile" in sys.argv:
        prof = cProfile.Profile(); prof.runcall(run)
        pstats.Stats(prof).sort_stats("cumulative").print_stats(28)
    else:
        run()
    times.sort()
    print(f"median {1000 * times[len(times) // 2][0]:.0f} ms, slowest {1000 * times[-1][0]:.0f} ms ({times[-1][1]!r}), fastest {1000 * times[0][0]:.0f} ms")
    for t, said in times[-5:]: print(f"   {1000 * t:.0f} ms  {said}")
    store.close()
