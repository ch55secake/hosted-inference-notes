"""Check stop handling, acceptance, cache restoration, and exact toy decisions."""

import importlib.util
import itertools
import unittest

from block import assisted, check_shape, permitted, serial
from dialog import candidate, sequence

HAVE_MLX = (
    importlib.util.find_spec("mlx") is not None
    and importlib.util.find_spec("mlx_lm") is not None
)


class Decision(unittest.TestCase):
    def test_margin(self):
        self.assertTrue(permitted([3], [3], 1, 1))
        for x in (float("nan"), float("inf"), 0, -1, 0.99):
            self.assertFalse(permitted([3], [3], x, 1))
        self.assertFalse(permitted([2], [3], 2, 1))
        self.assertFalse(permitted([], [], 2, 1))
        with self.assertRaises(ValueError):
            permitted([3], [3], 1, 0)

    def test_termination(self):
        check_shape([1, 5], {5}, 3, True)
        check_shape([2, 3], {5}, 3, False)
        for seq, terminal in (
            ([5, 2], False),
            ([3], True),
            ([], False),
            ([5], False),
            ([1, 1, 1, 5], True),
        ):
            with self.assertRaises(ValueError):
                check_shape(seq, {5}, 3, terminal)

    def test_data(self):
        name = "/workspace/demo/file_check.py"
        self.assertTrue(
            candidate(name, "complete").startswith(candidate(name, "syntax"))
        )
        with self.assertRaises(ValueError):
            candidate("/tmp/example.py", "complete")
        items = [{"key": str(i)} for i in range(3)]
        self.assertEqual(list(sequence(items)), list(sequence(list(reversed(items)))))


class ToyCache:
    def __init__(self):
        self.words = []

    @property
    def offset(self):
        return len(self.words)

    def is_trimmable(self):
        return True

    def trim(self, n):
        old = len(self.words)
        del self.words[-n:]
        return old - len(self.words)


@unittest.skipUnless(HAVE_MLX, "optional MLX implementation test")
class ModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import mlx.core as mx

        cls.saved = mx.default_device()
        mx.set_default_device(mx.cpu)

    @classmethod
    def tearDownClass(cls):
        import mlx.core as mx

        mx.set_default_device(cls.saved)

    @staticmethod
    def model(x, *, cache):
        import mlx.core as mx

        c = cache[0]
        predictions = []
        for token in x[0].tolist():
            c.words.append(token)
            index = (sum(c.words) + len(c.words)) % 4 if c.offset < 4 else 4
            predictions.append([float(k == index) * 2 for k in range(5)])
        return mx.array([predictions])

    def test_all_paths(self):
        for seed in (1, 2):
            cache = ToyCache()
            expected = serial(self.model, [cache], seed, {4}, 8)
            self.assertEqual(expected[-1], 4)
            trials = [expected, expected[:-1], [4], [0], [1], [3, 1], [0, 2, 4]]
            for draft, margin in itertools.product(trials, (1.0, 3.0)):
                state = ToyCache()
                actual, out = assisted(
                    self.model,
                    [state],
                    seed,
                    {4},
                    8,
                    draft,
                    margin,
                    terminal=draft[-1] == 4,
                )
                self.assertEqual(expected, actual)
                self.assertEqual(state.words, cache.words)
                self.assertEqual(
                    out["accepted"], draft == expected[: len(draft)] and margin < 3
                )


if __name__ == "__main__":
    unittest.main()
