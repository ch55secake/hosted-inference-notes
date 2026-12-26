"""Check the four penalty regions against direct cost arithmetic."""

import unittest
from fractions import Fraction
from itertools import product

from burden import limit


class TestBurden(unittest.TestCase):
    def test_brackets(self):
        modes = set()
        for c0, c1, s0, s1, f0, f1 in product(
            range(1, 4), range(1, 4), range(1, 4), range(1, 4), range(4), range(4)
        ):
            answer = limit(
                {"solved": s0, "calls": c0, "false_green": f0},
                {"solved": s1, "calls": c1, "false_green": f1},
            )
            how = answer["case"]
            modes.add(how)
            t = answer["threshold"]
            for w in (0, 0.25, 1, 2.5, 50):
                beats = (c0 + w * f0) / s0 > (c1 + w * f1) / s1
                self.assertEqual(
                    beats,
                    how == "all"
                    or how == "below"
                    and w < t
                    or how == "above"
                    and w > t,
                )
            if t is not None:
                w = Fraction(answer["intercept"], answer["slope"])
                self.assertEqual((c0 + w * f0) / s0, (c1 + w * f1) / s1)
        self.assertEqual(modes, {"all", "above", "none", "below"})

    def test_no_solution(self):
        self.assertEqual(limit({"solved": 0}, {"solved": 1}), {"case": "undefined"})


if __name__ == "__main__":
    unittest.main()
