"""Compare post hoc pairing and deletion bounds to exhaustive tiny examples."""

import unittest
from fractions import Fraction
from itertools import permutations, product

from stress import SCENARIOS, bound
from test_timers import fixture
from timers import SECOND


class Coupling(unittest.TestCase):
    def test_small_unequal(self):
        for grades in product(range(2), repeat=5):
            s = [fixture(0, i, grades[i], 20 + 6 * i, 2 * i) for i in range(2)]
            o = [fixture(0, i, grades[i + 2], 28 - 3 * i, i) for i in range(3)]
            s[0].counts["detected_us"] = 30 * SECOND
            for key in SCENARIOS:
                result = bound(s, o, key)
                sx = s * 3
                vals = []
                for perm in permutations(o * 2):
                    total = 0
                    for x, y in zip(sx, perm, strict=True):
                        credit = 0 if key == "none" else x.counts[key + "_us"]
                        total += (
                            y.grade * max(x.duration - credit, 0) - x.grade * y.duration
                        )
                    vals.append(Fraction(total, len(sx)))
                self.assertEqual(result["assignment"], min(vals))
                self.assertEqual(result["product"], sum(vals) / len(vals))
                self.assertLessEqual(result["marginal"], min(vals))


if __name__ == "__main__":
    unittest.main()
