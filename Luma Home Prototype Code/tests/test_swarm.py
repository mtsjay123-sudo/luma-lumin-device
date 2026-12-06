"""The swarm (luma.work.engine, Engine._swarm): the owner, Dec 6, "it should be able to swarm agents". Every step
whose needs are finished runs at once, each its own specialist; a step that needs others waits for them; packaging
waits for everything; a step waiting for the owner stops new ones starting; one at a time is still the old order."""
import tempfile
import threading
import time
import unittest
from pathlib import Path

import work_fakes
from luma.memory.store import Store
from luma.work.engine import Engine
from luma.work.projects import Projects


def plan(*needs, tools=None):
    tools = tools or ["research", "analyze_data", "document", "package", "website", "code"]
    return [{"n": i + 1, "title": f"Step {i + 1}", "agent": "research", "tool": tools[i], "task": "t", "needs": list(n), "state": "pending"}
            for i, n in enumerate(needs)]


class TheSwarm(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.store = Store(root / "s.db", root / "k")
        self.addCleanup(self.store.close)
        self.projects = Projects(self.store, root / "projects")
        self.project = self.projects.create("Swarm", "")
        self.times, self.lock = {}, threading.Lock()

    def engine(self, steps, width=3, step=None):
        engine = Engine(self.projects, render=False, width=width)
        engine.plan = lambda project, request, cancel=None: [dict(s) for s in steps]
        engine._step = step or self.timed()
        return engine

    def timed(self, together=(), waits=()):
        """A specialist that takes a moment; those in `together` must all be working at once to get past the barrier."""
        barrier = threading.Barrier(len(together), timeout=5) if together else None

        def step(project_id, run, step, cancel):
            n = step["n"]
            with self.lock:
                self.times[n] = [time.monotonic(), None]
            if barrier and n in together:
                try:
                    barrier.wait()
                except threading.BrokenBarrierError:
                    step["state"] = "attention"
            time.sleep(0.05)
            if n in waits:
                step.update(state="waiting", summary="Waiting for the owner's OK.")
            elif step.get("state") != "attention":
                step["state"] = "done"
            with self.lock:
                self.times[n][1] = time.monotonic()
        return step

    def test_steps_that_dont_need_each_other_work_at_once_and_the_rest_wait(self):
        run = self.engine(plan([], [], [1, 2], [1, 2, 3]), step=self.timed(together=(1, 2))).start(self.project["id"], "go")
        self.assertEqual([s["state"] for s in run["steps"]], ["done"] * 4)     # 1 and 2 met at the barrier: they were at work together
        self.assertGreaterEqual(self.times[3][0], max(self.times[1][1], self.times[2][1]))
        self.assertGreaterEqual(self.times[4][0], self.times[3][1])
        self.assertEqual(run["state"], "done")
        saved = self.projects.get(self.project["id"])["runs"][-1]
        self.assertEqual([s["state"] for s in saved["steps"]], ["done"] * 4)

    def test_packaging_waits_for_everything_whatever_the_plan_says(self):
        self.engine(plan([], [], [], tools=["research", "website", "package"])).start(self.project["id"], "go")
        self.assertGreaterEqual(self.times[3][0], max(self.times[1][1], self.times[2][1]))

    def test_one_at_a_time_is_the_order_they_always_ran_in(self):
        order = []
        self.engine(plan([], [], [1, 2], [1, 2, 3]), width=1,
                    step=lambda pid, run, step, cancel: (order.append(step["n"]), step.update(state="done"))).start(self.project["id"], "go")
        self.assertEqual(order, [1, 2, 3, 4])

    def test_a_step_saved_before_plans_said_what_they_need_waits_for_all_before_it(self):
        steps = plan([], [], [])
        for s in steps:
            s.pop("needs")
        self.engine(steps).start(self.project["id"], "go")
        self.assertGreaterEqual(self.times[2][0], self.times[1][1])
        self.assertGreaterEqual(self.times[3][0], self.times[2][1])

    def test_a_step_waiting_for_the_owner_stops_new_ones_and_lets_the_others_finish(self):
        run = self.engine(plan([], [], [1, 2]), step=self.timed(together=(1, 2), waits=(1,))).start(self.project["id"], "go")
        self.assertEqual(run["state"], "waiting")
        self.assertEqual([s["state"] for s in run["steps"]], ["waiting", "done", "pending"])
        self.assertNotIn(3, self.times)

    def test_a_step_that_needs_a_look_doesnt_hold_the_rest_back(self):
        def step(project_id, run, step, cancel):
            step["state"] = "attention" if step["n"] == 1 else "done"
        run = self.engine(plan([], [1]), step=step).start(self.project["id"], "go")
        self.assertEqual([s["state"] for s in run["steps"]], ["attention", "done"])

    def test_stopping_starts_nothing_new(self):
        cancel = threading.Event()

        def step(project_id, run, step, cancel_):
            cancel.set()
            step["state"] = "stopped"
        run = self.engine(plan([], [1], [2]), width=1, step=step).start(self.project["id"], "go", cancel=cancel)
        self.assertEqual(run["state"], "stopped")
        self.assertEqual([s["state"] for s in run["steps"]], ["stopped", "pending", "pending"])

    def test_the_whole_blueprint_still_builds_with_specialists_at_once(self):
        engine = Engine(self.projects, think=work_fakes.Brain(), search=work_fakes.search, read=lambda url: "", approver=lambda q: True, render=False, width=4)
        run = engine.start(self.project["id"], "Research this business idea, prepare the financial projections, generate the graphics "
                                               "and write a one-page Word summary, then package all the files for me.")
        self.assertEqual(run["state"], "done", run.get("summary"))
        self.assertTrue(all(s["state"] == "done" for s in run["steps"]), [(s["tool"], s["state"], s.get("summary")) for s in run["steps"]])


if __name__ == "__main__":
    unittest.main()
