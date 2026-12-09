"""The harvest (scripts/harvest.py): the brain's own words, kept only when Luma said them as written (docs/BRAIN_PLAN.md, step 3).

A stand-in model sits behind Luma's real reply path (luma.llm.inference._plan_here), so everything around it is the real
Luma: what's recorded is what a brain would read and write on a device."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

import harvest  # noqa: E402
from luma.llm import inference  # noqa: E402


class StandIn:
    """Answers like a friend, in the JSON Luma asks for; YES/NO questions get NO."""

    def __init__(self):
        self.n = 0

    def tokenize(self, data, add_bos=False):
        return list(range(max(1, len(data) // 4)))

    def create_chat_completion(self, messages, stream=False, **kw):
        self.n += 1
        last = str(messages[-1].get("content") or "")
        if "YES or NO" in last or "Answer YES" in last:
            text = "NO"
        elif kw.get("response_format"):
            text = json.dumps({"type": "reply", "text": ["Ha, okay. Then what happened?", "Oof, that's a lot. I'm here.",
                                                         "No way. How'd that go?"][self.n % 3]})
        else:
            text = "Sounds good."
        if stream:
            return iter([{"choices": [{"delta": {"content": text}}]}])
        return {"choices": [{"message": {"content": text}}]}


class TheHarvest(unittest.TestCase):
    def test_it_keeps_what_luma_said_as_written_with_what_the_brain_read(self):
        model = StandIn()
        out = Path(tempfile.mkdtemp())
        args = type("A", (), {"people": 2, "shard": "0/1", "minutes": 10, "seed": 3, "out": str(out)})()
        env = {k: v for k, v in os.environ.items() if k not in ("LUMA_HARVEST", "LUMA_BAKED")}
        env["LUMA_DEVICE_TIER"] = "budget"
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(inference, "_load_model", return_value=model), \
                mock.patch("luma.llm.worker.enabled", return_value=False), mock.patch("luma.llm.brain.yes_or_no", return_value="NO"):
            counts = harvest.run(args)
        self.assertEqual(counts["people"], 2)
        self.assertGreater(counts["asked_brain"], 0)
        kept = [json.loads(line) for line in (out / "keep.jsonl").read_text().splitlines()]
        self.assertEqual(len(kept), counts["kept"])
        self.assertGreater(len(kept), 0)
        for row in kept:
            self.assertEqual(harvest.reply_of(row["raw"]) is not None, True)
            self.assertIsInstance(row["recent"], list)
            self.assertIn("Current local date and time", row["this_turn"])
            self.assertEqual(row["recent"][-1]["role"], "user")   # the brain answered their newest message
        self.assertTrue((out / "counts.json").exists())

    def test_nothing_is_written_unless_the_harvest_asks(self):
        with mock.patch.dict(os.environ, {"LUMA_HARVEST": ""}):
            inference._harvest_note("s", "t", [], "{}")   # no file named: nothing happens
        source = "\n".join(p.read_text() for p in (ROOT / "src").rglob("*.py"))
        self.assertNotIn('environ["LUMA_HARVEST"]', source)   # nothing in Luma turns it on
        self.assertNotIn('environ["LUMA_BAKED"]', source)

    def test_went_out_as_written(self):
        self.assertTrue(harvest.went_out_as_written("Oof, that's a lot. I'm here.", "Oof, that's a lot. I'm here."))
        self.assertTrue(harvest.went_out_as_written("*sighs* Oof, that's a lot. I'm here.", "Oof, that's a lot. I'm here."))
        self.assertFalse(harvest.went_out_as_written("Oof, that's a lot.", "Oof, that's a lot. That means a lot to me."))
        self.assertFalse(harvest.went_out_as_written("As an AI I can't feel. But that sounds hard, honestly a lot.", "That sounds hard."))

    def test_a_baked_brain_reads_the_short_lines_and_a_stock_one_reads_them_all(self):
        model, seen = StandIn(), []
        real = model.create_chat_completion

        def spy(messages, **kw):
            seen.append(messages[0]["content"])
            return real(messages, **kw)
        model.create_chat_completion = spy
        from luma.llm.prompts import BAKED_STEADY
        for flag in ("", "1"):
            with mock.patch.dict(os.environ, {"LUMA_BAKED": flag, "LUMA_HARVEST": ""}), mock.patch.object(inference, "_load_model", return_value=model):
                inference._plan_here([{"role": "user", "content": "hey"}], [], {}, "friend")
        self.assertGreater(len(seen[0]), 5000)
        self.assertEqual(seen[1], BAKED_STEADY)


class LearningFromIt(unittest.TestCase):
    def test_a_harvested_row_is_laid_out_as_on_a_device_with_the_short_lines(self):
        import train_luma
        from luma.llm.prompts import BAKED_STEADY
        path = Path(tempfile.mkdtemp()) / "keep.jsonl"
        recent = [{"role": "user", "content": f"line {i}"} if i % 2 == 0 else {"role": "assistant", "content": f"reply {i}"} for i in range(9)]
        row = {"this_turn": "Current local date and time: now", "recent": recent, "raw": json.dumps({"type": "reply", "text": "Ha, okay."})}
        path.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n")
        rows = train_luma.harvested([str(path)])
        self.assertEqual(len(rows), 1)   # the same reply to the same line is learned once
        messages = rows[0]["messages"]
        self.assertEqual(messages[0], {"role": "system", "content": BAKED_STEADY})
        self.assertEqual(messages[-1]["content"], row["raw"])
        self.assertEqual(messages[-2], {"role": "user", "content": "line 8"})
        self.assertEqual(messages[-3]["content"], "Current local date and time: now")   # the turn's notes, just before their newest line
        self.assertEqual(sum(m["role"] != "system" for m in messages[:-1]), train_luma.HARVEST_RECENT)


if __name__ == "__main__":
    unittest.main()
