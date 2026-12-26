"""Synthetic tests for post-audit arithmetic."""

import unittest
from fractions import Fraction

from explore import envelope, threshold


def record(calls, false, solves=10):
    return {"calls": calls, "false": false, "solved": solves}


class Sensitivity(unittest.TestCase):
    def test_piecewise_minimum(self):
        summary = {
            "fewest": record(1, 3),
            "middle": record(3, 1),
            "clean": record(7, 0),
            "dominated": record(8, 2),
            "parallel": record(4, 1),
            "no_solves": record(1, 1, 0),
        }
        self.assertEqual(
            envelope(summary),
            [
                {"name": "fewest", "start": "0", "end": "1"},
                {"name": "middle", "start": "1", "end": "4"},
                {"name": "clean", "start": "4", "end": None},
            ],
        )

    def test_threshold_distinct_denominators(self):
        a, b = record(7, 2, 6), record(6, 3, 7)
        info = threshold(a, b)
        w = Fraction(info["intercept"], info["slope_cost"])
        self.assertEqual((7 + 2 * w) / 6, (6 + 3 * w) / 7)
        self.assertEqual(envelope({"a": a, "b": b})[1]["start"], str(w))


if __name__ == "__main__":
    unittest.main()
