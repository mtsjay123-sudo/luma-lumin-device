"""The brain a Luma comes with has a license rule 7 allows (MIT, Apache-2.0 or BSD). Until Dec 9 the default path and the
download script pointed at Llama 3.2 3B, whose license is none of those; every Luma that's been tested ran Qwen3 4B
(Apache-2.0), chosen by a setting. Now the default is that brain too."""
import unittest
from pathlib import Path

from luma import config

ROOT = Path(__file__).resolve().parents[1]


class TheBrainLumaComesWith(unittest.TestCase):
    def test_the_default_is_qwen3_4b(self):
        self.assertEqual(config.DEFAULT_LLAMA_MODEL_PATH.name, "Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf")
        self.assertEqual(config.DEFAULT_LLAMA_MODEL_PATH.parent.name, "qwen3-4b")

    def test_nothing_fetches_a_brain_rule_7_leaves_out(self):
        script = (ROOT / "scripts" / "download_models.sh").read_text()
        fetched = [line for line in script.splitlines() if "huggingface.co" in line]
        self.assertTrue(fetched)
        for line in fetched:
            self.assertIn("Qwen_Qwen3", line)                 # Apache-2.0
            self.assertNotIn("llama-3", line.lower())
            self.assertNotIn("meta-llama", line.lower())

    def test_the_add_on_fits_the_brain_it_comes_with(self):
        from luma.llm import inference
        self.assertEqual(inference.ADAPTERS.get(inference.base_of(config.DEFAULT_LLAMA_MODEL_PATH)), "luma-brain-lora.gguf")


if __name__ == "__main__":
    unittest.main()
