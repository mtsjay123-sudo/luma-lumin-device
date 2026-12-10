"""Training Luma's own brain on a Mac: the same conversations and checks as the cloud run, an mlx-lm config that trains every
layer on Luma's words only, the add-on rewritten exactly the way llama.cpp's converter reads a PEFT adapter, and the result
installed where Settings > Brain finds it."""
import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("train_on_mac", ROOT / "scripts" / "train_on_mac.py")
mac = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mac)


class TrainOnMacTests(unittest.TestCase):
    def test_every_layer_learns_only_lumas_words_on_a_schedule_over_the_whole_run(self):
        args = types.SimpleNamespace(base=mac.BASE, batch=4, lr=1e-4, max_len=512, rank=16, alpha=32.0)
        cfg = mac.config(args, Path("/d"), Path("/a"), 830)
        self.assertTrue(cfg["mask_prompt"], "the question is context, not something to learn")
        self.assertEqual(cfg["num_layers"], -1)
        self.assertEqual(cfg["lora_parameters"]["scale"], 2.0, "alpha 32 over rank 16, like the cloud run")
        self.assertEqual(set(cfg["lora_parameters"]["keys"]), {"self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj",
                                                               "mlp.gate_proj", "mlp.up_proj", "mlp.down_proj"})
        schedule = cfg["lr_schedule"]
        self.assertEqual(schedule["name"], "cosine_decay")
        self.assertEqual(schedule["warmup"] + schedule["arguments"][1], 830, "warm-up plus the decay cover every step")
        json.loads(json.dumps(cfg))  # written as JSON, which mlx-lm reads as YAML

    def test_the_add_on_is_rewritten_the_way_llama_cpp_reads_a_peft_adapter(self):
        r, d_in, d_out = 4, 6, 10
        a = np.arange(d_in * r, dtype=np.float32).reshape(d_in, r)       # mlx-lm: lora_a is (in, r)
        b = np.arange(r * d_out, dtype=np.float32).reshape(r, d_out)     # and lora_b is (r, out)
        saved = {}
        fake = types.SimpleNamespace(load=lambda path: {"model.layers.0.self_attn.q_proj.lora_a": a, "model.layers.0.self_attn.q_proj.lora_b": b,
                                                        "model.layers.3.mlp.down_proj.lora_a": a, "model.layers.3.mlp.down_proj.lora_b": b},
                                     float32=np.float32, save_safetensors=lambda path, tensors: saved.update(tensors))
        with tempfile.TemporaryDirectory() as root, mock.patch.dict(sys.modules, {"mlx": types.ModuleType("mlx"), "mlx.core": fake}):
            sys.modules["mlx"].core = fake
            n = mac.to_peft(Path(root), Path(root) / "adapter", mac.BASE, rank=r, alpha=8.0)
            config = json.loads((Path(root) / "adapter" / "adapter_config.json").read_text())
        self.assertEqual(n, 2)
        A = saved["base_model.model.model.layers.0.self_attn.q_proj.lora_A.weight"]
        B = saved["base_model.model.model.layers.0.self_attn.q_proj.lora_B.weight"]
        self.assertEqual(A.shape, (r, d_in))
        self.assertEqual(B.shape, (d_out, r))
        x = np.ones((1, d_in), dtype=np.float32)
        scale = 2.0
        np.testing.assert_allclose(scale * (x @ a) @ b, x @ ((config["lora_alpha"] / config["r"]) * (B @ A)).T,
                                   err_msg="the same change to the brain's output, before and after the rewrite")
        self.assertEqual((config["peft_type"], config["r"], config["lora_alpha"]), ("LORA", r, 8.0))
        self.assertEqual(sorted(config["target_modules"]), ["down_proj", "q_proj"])

    def test_it_installs_where_settings_finds_it_and_keeps_the_last_one(self):
        with tempfile.TemporaryDirectory() as root:
            models = Path(root) / "models"
            new = Path(root) / "new.gguf"
            new.write_bytes(b"GGUF" + b"\0" * 64)
            (models / "luma-brain").mkdir(parents=True)
            (models / "luma-brain" / mac.OWN_FILE).write_bytes(b"GGUF old")
            where = mac.install(new, models)
            self.assertEqual(where, models / "luma-brain" / "luma-brain-lora.gguf")
            self.assertEqual(where.read_bytes()[:4], b"GGUF")
            self.assertEqual((models / "luma-brain" / (mac.OWN_FILE + ".before-mac-training")).read_bytes(), b"GGUF old")
            with mock.patch.dict(os.environ, {"LUMA_MODEL_PATH": str(models / "Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf")}):
                self.assertEqual(mac.luma_models_dir(), models)

    def test_a_trainer_that_fails_halfway_is_never_started_again_from_step_one(self):
        # Dec 9: out of the graphics chip's memory at step 1,878 of 7,512, and the older name of the trainer was tried,
        # which began again at step 1
        calls = []
        with tempfile.TemporaryDirectory() as root, mock.patch.object(mac.subprocess, "run",
                                                                       side_effect=lambda cmd, **kw: calls.append(cmd) or types.SimpleNamespace(returncode=1)):
            with self.assertRaises(SystemExit):
                mac.run_mlx_lora(Path(root) / "lora.yaml")
        self.assertEqual(len(calls), 1)

    def _harvest_cfg(self, **extra):
        args = types.SimpleNamespace(base=mac.BASE, batch=4, accum=1, lr=1e-4, max_len=512, rank=16, alpha=32.0, epochs=2.0,
                                     harvest=["h.jsonl"], resume="", done=0)
        vars(args).update(extra)
        rows = [{"messages": [{"role": "system", "content": "s"}, {"role": "user", "content": f"u{i}"},
                              {"role": "assistant", "content": f"a{i}"}]} for i in range(1000)]
        t = types.SimpleNamespace(harvested=lambda paths: rows)
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(mac, "run_mlx_lora", side_effect=SystemExit("stop here")), \
                mock.patch.dict(sys.modules, {"finetune_data": types.SimpleNamespace(question_examples=lambda: [])}), \
                mock.patch.object(mac, "one_system", side_effect=lambda r, base: r):
            out = Path(root)
            (out / "data").mkdir()
            with self.assertRaises(SystemExit):
                mac.harvest_run(t, args, out, out / "data", out / "adapters")
            return json.loads((out / "lora.yaml").read_text())

    def test_two_batches_added_up_learn_as_one_twice_the_size_in_the_same_number_of_steps(self):
        whole = self._harvest_cfg()
        halves = self._harvest_cfg(batch=2, accum=2)
        self.assertEqual(halves["grad_accumulation_steps"], 2)
        self.assertEqual(halves["iters"], 2 * whole["iters"], "mlx-lm counts batches")
        self.assertEqual(halves["lr_schedule"], whole["lr_schedule"], "its schedule counts steps")

    def test_going_on_from_a_saved_add_on_runs_only_the_rest_on_the_same_schedule(self):
        whole = self._harvest_cfg()
        total = whole["iters"]
        later = self._harvest_cfg(batch=2, accum=2, resume="/saved", done=400)
        self.assertEqual(later["iters"], (total - 400) * 2)
        self.assertTrue(later["resume_adapter_file"].endswith("adapters.safetensors"))
        start, steps, end = later["lr_schedule"]["arguments"]
        self.assertNotIn("warmup", later["lr_schedule"], "no second warm-up")
        self.assertEqual(steps, total - 400)
        self.assertAlmostEqual(start, mac.lr_at(400, total, 1e-4, whole["lr_schedule"]["warmup"]))
        self.assertLess(start, 1e-4)
        self.assertEqual(end, whole["lr_schedule"]["arguments"][2])
        self.assertNotEqual(later["seed"], whole["seed"], "not the first run's opening batches again")

    def test_it_trains_on_the_cloud_runs_conversations_and_checks_with_its_judge(self):
        t = mac.trainer()
        rows = t.conversations()
        held = t.held_out(rows, 48)
        self.assertEqual(len(held), 48)
        import finetune_data
        # Luma's own short instructions on every row, except the YES/NO safety question, which is practised under the one
        # line the device asks it under (tests/test_finetune_data.py holds it to that)
        asked = [r for r in rows if r["messages"][0]["content"] == finetune_data.QUESTION_SYSTEM]
        self.assertEqual(len(asked), 3 * len(finetune_data.question_examples()))
        self.assertTrue(all(r["messages"][0]["content"].startswith(t.SHORT_SYSTEM) for r in rows if r not in asked))
        # what a brain is judged on before and after is Luma talking with someone, never one of those
        self.assertTrue(all(r["messages"][0]["content"].startswith(t.SHORT_SYSTEM) for r in held))
        self.assertFalse(any(r["messages"][1]["content"].startswith("They just said:") for r in held))
        summary, scores = t.summarize(held[:2], ["I don't know that one.", "It means to talk."], "check")
        self.assertEqual(summary["replies"], 2)
        self.assertIn("wrong_slang_meanings", summary)


if __name__ == "__main__":
    unittest.main()
