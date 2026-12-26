"""Test all-or-nothing detection and restoration on an inert causal model."""

import importlib.util
import unittest

from repeat import END, accepts, proposal, summarize, verify

ENABLED = all(importlib.util.find_spec(name) for name in ("mlx", "mlx_lm"))


class Tokenizer:
    eos_token_ids = frozenset({4})

    def encode(self, text, **_):
        return [4] if text == END else list(map(int, text))

    def decode(self, ids):
        return "".join(map(str, ids))


class Decision(unittest.TestCase):
    def test_terminal(self):
        tok = Tokenizer()
        self.assertEqual(proposal(tok, "123", 4), [1, 2, 3, 4])
        for raw in ("", "1231", "143", "4"):
            self.assertEqual(proposal(tok, raw, 4), [])
        tok.decode = lambda ids: "different"
        self.assertEqual(proposal(tok, "123"), [])

    def test_gate(self):
        meta = summarize([1, 2, 4], [1, 2, 4], 0.5)
        self.assertTrue(accepts(meta, 0.5))
        self.assertFalse(accepts(meta, 0.51))
        self.assertFalse(accepts(None, 1))
        self.assertFalse(accepts(summarize([1, 2, 4], [1, 2, 3], 4), 1))
        with self.assertRaises(ValueError):
            summarize([], [], 0)
        for x in [-1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                accepts(meta, x)
            with self.assertRaises(ValueError):
                summarize([1], [1], x)


@unittest.skipUnless(ENABLED, "MLX not installed")
class Machine(unittest.TestCase):
    def test_causal(self):
        import mlx.core as mx
        from test_block import ToyCache

        device = mx.default_device()
        mx.set_default_device(mx.cpu)
        try:

            def model(x, *, cache):
                result = []
                for word in x[0].tolist():
                    cache[0].words.append(word)
                    result.append([float(i == word + 1) * 4 for i in range(6)])
                return mx.array([result])

            for stream, prefix in [([1, 2, 3, 4], 4), ([3, 4], 0), ([1, 2, 4], 2)]:
                state = ToyCache()
                state.words = [1, 2, 4]
                result = verify(model, [state], 0, stream)
                self.assertEqual(result["prefix"], prefix)
                self.assertEqual(accepts(result, 3.9), prefix == len(stream))
                self.assertFalse(accepts(result, 4.1))
                self.assertEqual(state.words, [1, 2, 4])
        finally:
            mx.set_default_device(device)


if __name__ == "__main__":
    unittest.main()
