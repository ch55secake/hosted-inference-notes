# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "tiktoken==0.14.0"]
# ///
"""Check decimal threshold arithmetic without tokenizing or reading a transcript."""

import random
import unittest

from adaptive import surplus


class DecimalCostTest(unittest.TestCase):
    def test_cut_points(self):
        self.assertEqual(surplus(1, 9, 1), 0)
        self.assertEqual(surplus(1, 10, 1), 1)
        self.assertEqual(surplus(1, 999, 3), 0)
        self.assertEqual(surplus(1, 1000, 3), 1)
        self.assertEqual(surplus(999999, 3, 3), 5)
        self.assertEqual(surplus(8, 18, 1), 16)
        self.assertEqual(surplus(8, 19, 1), 17)

    def test_against_direct_decimal_counts(self):
        randomizer = random.Random(261226)
        for _ in range(1200):
            start = randomizer.randint(1, 10 ** randomizer.randint(1, 9))
            count = randomizer.randint(1, 1500)
            for width in (1, 3):
                true = sum(
                    (len(str(i)) - 1) // width for i in range(start, start + count)
                )
                self.assertEqual(surplus(start, count, width), true)

    def test_unsupported_inputs(self):
        for args in (
            (1, 0, 1),
            (1, 2, 2),
            (0, 2, 3),
            (-2, 2, 3),
            (False, 1, 1),
            (2.0, 2, 3),
        ):
            with self.assertRaises(ValueError):
                surplus(*args)


if __name__ == "__main__":
    unittest.main()
