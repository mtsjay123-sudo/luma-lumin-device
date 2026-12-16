"""The brain keeps its place in the conversation across a quick side question (the owner, Dec 15: "we need the fastest
replies ... find a way to get these things running on our device").

The engine holds one conversation in memory. A quick YES/NO question in the middle of a turn has its own words after
Luma's steady instructions, so the engine dropped everything after them, and the reply that followed read the whole
conversation again: on a Mac's graphics chip half a second for 900 tokens, on four processor cores (a stand-in for a
lamp) 4.6 to 6.8 seconds. Now what the engine holds is set aside before the side question and put back before the
reply (llama.cpp's own calls for it), which took 0.02 to 0.07 s there, and gave the same numbers as never losing it.

Here a stand-in engine: what's checked is when Luma sets the place aside, when it puts it back, and that it never leaves
the engine believing it holds something it doesn't. The real engine is measured on the Mac (CLAUDE.md)."""
import json
import os
import unittest
from unittest import mock

import numpy as np

from luma.llm import inference

TOOLS = {}
KNOWN = [{"text": "likes tea"}]  # the conversation's own reply always comes with what Luma knows this turn


class Engine:
    """Stands in for llama.cpp's memory of one conversation: a list of numbers, saved and put back by the three calls."""

    def __init__(self, fail_restore=False, size=None):
        self.saves, self.restores, self.fail_restore, self.size = 0, 0, fail_restore, size

    def calls(self):
        def get_size(ctx, seq):
            return self.size if self.size is not None else max(1, len(ctx.held)) * 8

        def get_data(ctx, buf, size, seq):
            self.saves += 1
            ctx.saved = list(ctx.held)
            return size

        def set_data(ctx, buf, size, seq):
            self.restores += 1
            if self.fail_restore:
                return 0
            ctx.held = list(ctx.saved)
            return size
        return get_size, get_data, set_data


class Ctx:
    def __init__(self):
        self.held, self.saved = [], []


class Wrapped:
    def __init__(self):
        self.ctx = Ctx()


class Model:
    """A brain that 'reads' a request as one number a word and keeps it, the way the engine keeps tokens."""

    def __init__(self):
        self._ctx, self.n_tokens, self.input_ids, self.read = Wrapped(), 0, np.zeros(4096, dtype=np.intc), []

    def tokenize(self, data, add_bos=False):
        return data.split()

    def create_chat_completion(self, **kwargs):
        words = [abs(hash(w)) % 100000 for m in kwargs["messages"] for w in str(m["content"]).split()][:4000]
        same = 0
        for a, b in zip(self.input_ids[:self.n_tokens], words):
            if a != b:
                break
            same += 1
        self.read.append(len(words) - same)  # what had to be read fresh
        self.input_ids[:len(words)] = words
        self.n_tokens = len(words)
        self._ctx.ctx.held = list(words)
        asked = kwargs.get("response_format", {}).get("schema", {}).get("properties", {})
        if "answer" in asked:
            return {"choices": [{"message": {"content": json.dumps({"answer": "NO"})}}]}
        return {"choices": [{"message": {"content": json.dumps({"type": "reply", "text": "hey"})}}]}


def talk(n):
    said = []
    for i in range(n):
        said += [{"role": "user", "content": f"thing number {i} they said about their long day at work"},
                 {"role": "assistant", "content": f"reply number {i} from luma about that"}]
    return said + [{"role": "user", "content": "and then the deadline moved again"}]


class KeepsItsPlace(unittest.TestCase):
    def setUp(self):
        inference._place.update(holds=None, kept=None, buf=None)
        self.addCleanup(lambda: inference._place.update(holds=None, kept=None, buf=None))

    def run_turns(self, env=None, engine=None, side=1):
        engine = engine or Engine()
        model = Model()
        settings = {"LUMA_TIMEZONE": "UTC", "LUMA_DEVICE_TIER": "", "LUMA_EXTRA_LOOKS": "", "LUMA_KEEP_PLACE": "", "LUMA_KEEP_PLACE_MB": ""}
        settings.update(env or {})
        with mock.patch.object(inference, "_load_model", return_value=model), mock.patch.object(inference, "_state_calls", engine.calls), \
                mock.patch.dict(os.environ, settings):
            inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
            for _ in range(side):
                inference._yes_or_no_here("Did something go wrong for them?")
            inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
        return model, engine

    def test_the_reply_after_a_side_question_reads_nothing_again(self):
        model, engine = self.run_turns()
        self.assertEqual((engine.saves, engine.restores), (1, 1))
        self.assertEqual(model.read[-1], 0, "the same conversation, put back: nothing to read fresh")

    def test_without_it_the_whole_conversation_is_read_again(self):
        model, engine = self.run_turns({"LUMA_KEEP_PLACE": "0"})
        self.assertEqual((engine.saves, engine.restores), (0, 0), "the switch is the old way exactly")
        self.assertGreater(model.read[-1], 100)

    def test_three_side_questions_set_it_aside_once(self):
        model, engine = self.run_turns(side=3)
        self.assertEqual((engine.saves, engine.restores), (1, 1), "what's kept is the conversation, never a side question")
        self.assertEqual(model.read[-1], 0)

    def test_a_conversation_too_big_to_set_aside_is_left_the_old_way(self):
        model, engine = self.run_turns({"LUMA_KEEP_PLACE_MB": "1"}, Engine(size=5_000_000))
        self.assertEqual((engine.saves, engine.restores), (0, 0))
        self.assertGreater(model.read[-1], 100)

    def test_a_place_that_cant_be_put_back_starts_from_the_top(self):
        """Whatever the engine holds after a failed restore isn't known, so Luma says it holds nothing: the reply reads
        everything, and is never written over a memory that isn't what Luma thinks it is."""
        engine, model = Engine(fail_restore=True), Model()
        with mock.patch.object(inference, "_load_model", return_value=model), mock.patch.object(inference, "_state_calls", engine.calls), \
                mock.patch.dict(os.environ, {"LUMA_TIMEZONE": "UTC", "LUMA_DEVICE_TIER": "", "LUMA_KEEP_PLACE": ""}):
            inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
            whole = model.read[-1]
            inference._yes_or_no_here("Did something go wrong for them?")
            inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
        self.assertEqual(engine.restores, 1)
        self.assertEqual(model.read[-1], whole, "read from the first word, as if nothing were held")

    def test_a_brain_loaded_fresh_is_never_handed_another_brains_memory(self):
        engine, first, second = Engine(), Model(), Model()
        with mock.patch.object(inference, "_state_calls", engine.calls), mock.patch.dict(os.environ, {"LUMA_TIMEZONE": "UTC", "LUMA_DEVICE_TIER": ""}):
            with mock.patch.object(inference, "_load_model", return_value=first):
                inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
                inference._yes_or_no_here("Did something go wrong for them?")
            with mock.patch.object(inference, "_load_model", return_value=second):
                inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
        self.assertEqual((engine.saves, engine.restores), (1, 0))
        self.assertIsNone(inference._place["kept"])

    def test_a_second_try_at_a_draft_is_a_side_request_too(self):
        """Found on the Mac at a lamp's speed: after a reply, Luma asked the brain to write a draft again ("They said: ...
        Your draft reply: ..."), through the same door as the conversation but with nothing Luma knows. It was taken for
        the conversation, so the real one was gone and the next reply read 1,182 tokens again."""
        engine, model = Engine(), Model()
        with mock.patch.object(inference, "_load_model", return_value=model), mock.patch.object(inference, "_state_calls", engine.calls), \
                mock.patch.dict(os.environ, {"LUMA_TIMEZONE": "UTC", "LUMA_DEVICE_TIER": "", "LUMA_KEEP_PLACE": ""}):
            inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
            inference._plan_here([{"role": "user", "content": "They said: hi\nYour draft reply: hey\nRewrite it."}], [], {}, "friend")
            inference._yes_or_no_here("Did something go wrong for them?")
            inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
        self.assertEqual((engine.saves, engine.restores), (1, 1))
        self.assertEqual(model.read[-1], 0, "the conversation, not the second try, is what was kept")

    def test_an_engine_without_the_calls_is_left_alone(self):
        model = Model()
        with mock.patch.object(inference, "_load_model", return_value=model), mock.patch.object(inference, "_state_calls", lambda: None), \
                mock.patch.dict(os.environ, {"LUMA_TIMEZONE": "UTC", "LUMA_DEVICE_TIER": ""}):
            inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
            self.assertEqual(inference._yes_or_no_here("Did something go wrong for them?"), "NO")
            out = inference._plan_here(talk(6), KNOWN, TOOLS, "friend")
        self.assertEqual(out["text"], "hey")

    def test_a_stand_in_brain_with_no_engine_inside_still_answers(self):
        """Most of Luma's tests hand it a brain that is only a function: nothing here may need more than that."""
        class Bare:
            def tokenize(self, data, add_bos=False):
                return data.split()

            def create_chat_completion(self, **kwargs):
                return {"choices": [{"message": {"content": json.dumps({"type": "reply", "text": "hey", "answer": "YES"})}}]}

        with mock.patch.object(inference, "_load_model", return_value=Bare()), mock.patch.dict(os.environ, {"LUMA_TIMEZONE": "UTC", "LUMA_DEVICE_TIER": ""}):
            inference._plan_here(talk(2), [], TOOLS, "friend")
            self.assertEqual(inference._yes_or_no_here("Is the sky up?"), "YES")
            self.assertEqual(inference._plan_here(talk(2), [], TOOLS, "friend")["text"], "hey")

    def test_what_the_side_question_is_asked_is_word_for_word_what_it_was(self):
        """Nothing a brain reads changes: the safety question is asked after exactly the words it was asked after before."""
        asked = {}
        for switch in ("", "0"):
            seen = []

            class Listening(Model):
                def create_chat_completion(self, **kwargs):
                    seen.append(json.dumps(kwargs["messages"], sort_keys=True))
                    return super().create_chat_completion(**kwargs)

            inference._place.update(holds=None, kept=None, buf=None)
            with mock.patch.object(inference, "_load_model", return_value=Listening()), mock.patch.object(inference, "_state_calls", Engine().calls), \
                    mock.patch.dict(os.environ, {"LUMA_TIMEZONE": "UTC", "LUMA_DEVICE_TIER": "", "LUMA_KEEP_PLACE": switch}), \
                    mock.patch.object(inference, "datetime") as clock:
                clock.now.return_value.isoformat.return_value = "2026-12-15T10:00+00:00"
                inference._plan_here(talk(3), KNOWN, TOOLS, "friend")
                inference._yes_or_no_here("Might they not be safe?")
                inference._plan_here(talk(3), KNOWN, TOOLS, "friend")
            asked[switch] = seen
        self.assertEqual(asked[""], asked["0"])


if __name__ == "__main__":
    unittest.main()
