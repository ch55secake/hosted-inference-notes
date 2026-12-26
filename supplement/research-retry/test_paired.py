"""Exercise the sampler, offline checks and single-pass score extraction."""

import copy
import importlib.util
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import paired
from cohort import ARMS, cases, dialog, order
from repeat import END, digest

ENABLED = all(importlib.util.find_spec(m) for m in ("mlx", "mlx_lm"))


class ToyTokenizer:
    eos_token_ids = frozenset([4])
    all_special_ids = (4, 5)

    def __len__(self):
        return 6

    def encode(self, text, **_):
        return [4] if text == END else list(map(int, text))

    def decode(self, ids):
        return "".join(map(str, ids))

    def apply_chat_template(self, messages, **_):
        return "110"


class Decisions(unittest.TestCase):
    def test_order_and_cutoff(self):
        data = [
            {"id": i, "model": {"green": i < 3}, "shadow": None, "budget": None}
            for i in range(120)
        ]
        data[8].update(model=None, shadow={"green": False})
        self.assertEqual(len(cases(data, "4")), 24)
        self.assertEqual(cases(data, "4"), cases(list(reversed(data)), "4"))
        self.assertEqual(len(cases(data[:10], "4")), 7)
        a = cases(data, "7")
        self.assertEqual(len(a), 117)
        self.assertEqual(sum(c.shadow for c in a), 1)
        self.assertEqual(a, cases(list(reversed(data)), "7"))
        self.assertEqual(set(order(2, "4")), set(ARMS["4"]))

    def test_unfinished_launch(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "attempts"
            row = {"id": 12, "messages_sha": "A"}
            data = [(row, "verify"), (row, "ordinary")]
            mark = paired.marker(0, row, "verify", "4", 0.5)
            f.write_text(paired.encode(mark) + "\n")
            with self.assertRaises(ValueError):
                paired.check_attempts(f, data, [], "4", 0.5)
            self.assertEqual(
                paired.check_attempts(f, data, [], "4", 0.5, repeat_unfinished=True),
                {0: 1},
            )
            f.write_text(f.read_text() * 2)
            self.assertEqual(
                paired.check_attempts(f, data, [{"attempts": 2}], "4", 0.5), {0: 2}
            )
            for change in [("7", 0.5), ("4", 0.25)]:
                with self.assertRaises(ValueError):
                    paired.check_attempts(f, data, [{"attempts": 2}], *change)
            with self.assertRaises(ValueError):
                paired.check_attempts(f, data, [{"attempts": 1}], "4", 0.5)

    def test_control(self):
        msg = [{"role": "user", "content": "feedback"}]
        self.assertEqual(dialog(msg, "ordinary"), dialog(msg, "verify"))
        changed = dialog(msg, "change")
        self.assertNotEqual(changed, msg)
        self.assertEqual(msg[0]["content"], "feedback")

    def test_alternate_candidates(self):
        choices = [(4.0, 0), (2.0, 5), (4.0, 1), (0.1, 0)]
        result = paired.edits(ToyTokenizer(), [1, 2, 3, 4], choices)
        self.assertEqual([c["text"] for c in result], ["023", "121"])
        self.assertEqual([c["position"] for c in result], [0, 2])
        self.assertEqual(result[0]["sha"], digest("023"))


@unittest.skipUnless(ENABLED, "optional MLX check")
class Inference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import mlx.core as mx

        cls.saved = mx.default_device()
        mx.set_default_device(mx.cpu)

    @classmethod
    def tearDownClass(cls):
        import mlx.core as mx

        mx.set_default_device(cls.saved)

    def test_runner_order(self):
        import mlx.core as mx

        scores = mx.array([[[1.5, 4, 3, 0], [1, 2, 0, 2], [2, 1, 0, 6]]])
        seen = paired.runners(scores, [1, 1, 3])
        for (gap, v), (exp, w) in zip(seen, [(1, 2), (0, 3), (4, 0)], strict=True):
            self.assertAlmostEqual(gap, exp, places=5)
            self.assertEqual(v, w)

    def test_accepted_rejected_and_ineligible(self):
        import mlx.core as mx
        from test_block import ToyCache

        tokenizer = ToyTokenizer()
        for old, gap, accepted in [
            ("123", 1, True),
            ("123", 8, False),
            ("103", 1, False),
            ("", 1, False),
        ]:
            record = {"id": 1, "before_sha": digest(old), "messages_sha": "S"}
            calls = []

            def block(x, *, cache, calls=calls):
                expected = []
                for v in x[0].tolist():
                    cache[0].words.append(v)
                    expected.append(
                        [
                            4.0 if idx == v + 1 else 2.0 if idx == 0 else 0.0
                            for idx in range(6)
                        ]
                    )
                calls.append("score")
                return mx.array([expected])

            def direct(model, cache, tok, last, calls=calls):
                self.assertEqual(cache[0].words, [])
                calls.append("decode")
                return [1, 2, 3, 4]

            with (
                patch.object(paired, "baseline", direct),
                patch.object(paired, "prefill", return_value=[ToyCache()]),
            ):
                messages = [{"content": old}, {"content": "feedback"}]
                trial = paired.measure(block, tokenizer, messages, "verify", gap)
            trial.update(
                id=1, messages_sha="S", snapshot=paired.signature("7"), threshold=gap
            )
            self.assertEqual(trial["accepted"], accepted)
            self.assertEqual("decode" in calls, not accepted)
            self.assertEqual("score" in calls, bool(old))
            self.assertEqual(len(trial["variants"]), 3 if accepted else 0)
            record["messages"] = messages
            paired.validate_trial(trial, record, "verify", "7", gap, tokenizer)
            bad = copy.deepcopy(trial)
            bad["accepted"] = not accepted
            with self.assertRaises(AssertionError):
                paired.validate_trial(bad, record, "verify", "7", gap)
            if accepted:
                bad = copy.deepcopy(trial)
                bad["variants"][0]["position"] = 3
                with self.assertRaises(AssertionError):
                    paired.validate_trial(bad, record, "verify", "7", gap)


if __name__ == "__main__":
    unittest.main()
