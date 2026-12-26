"""Exercise both inference paths with synthetic MLX tensors and a fixed stream."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import mlx.core as mx

from run import call, diagnostic
from views import WORDS


class TestStream(unittest.TestCase):
    def test_threshold_ties(self):
        x = [5, 3, 2, 4] + [1] * 32
        v = mx.array(x, dtype=mx.float16)
        self.assertEqual(
            diagnostic(v, 0), sorted(range(len(x)), key=lambda i: (-x[i], i))[:20]
        )

    def test_decision(self):
        t = {
            "source": "a\nb\nc\nd\ne\nf\n",
            "question": "Choose",
            "key": "test",
            "path": "a.py",
        }
        lookup = {s: i + 5 for i, s in enumerate(WORDS[:6])}
        tok = SimpleNamespace(apply_chat_template=lambda *args, **kwargs: "formatted")

        def step(piece, token, scores, n, reason):
            return SimpleNamespace(
                logprobs=mx.array(scores, dtype=mx.float32),
                token=token,
                text=piece,
                generation_tokens=n,
                prompt_tokens=12,
                finish_reason=reason,
            )

        values = [-20.0] * 32
        values[5:11] = [-6, -5, -4, -3, -2, -1]
        first = step("AF", 10, values, 1, "length")
        with patch("run.stream_generate", return_value=[first]):
            a = call(None, tok, lookup, t, "full-scores")
            self.assertEqual(a["lexicon"][:6], [10, 9, 8, 7, 6, 5])
            self.assertEqual(a["picked"], [6, 5, 4, 3, 2])
        second = step(" AA AB AC AE", 5, list(reversed(values)), 8, "stop")
        with patch("run.stream_generate", return_value=[first, second]):
            a = call(None, tok, lookup, t, "short-list")
            self.assertEqual(a["picked"], [6, 1, 2, 3, 5])
            self.assertTrue(a["strict"])
            self.assertEqual(a["values"], values[5:11])


if __name__ == "__main__":
    unittest.main()
