"""Synthetic checks only."""

import unittest
from fractions import Fraction

from policy import (
    METHODS,
    POLICIES,
    decide,
    distance,
    diverse,
    features,
    longest,
    needs,
    order_of_checks,
    plan,
    proposed,
    review_indices,
)


class ReviewTests(unittest.TestCase):
    def test_numeric(self):
        self.assertEqual(
            features("+3 -0 -2 3.2 ٣ 1234567890123456789 xyz"), (3, 1, 1, -2, 3, 3, -2)
        )
        self.assertEqual(features("abc"), (0,) * 7)
        self.assertEqual(distance((0, -1), (2, 3)), Fraction(2, 3) + Fraction(4, 5))
        shown = ["1", "2", "3", "4"]
        pool = ["4", "5", "6", "7", "8", "9", "-1000", "3"]
        self.assertEqual(diverse(shown, pool), 6)
        self.assertEqual(diverse(shown, ["a"] * 8), 0)
        self.assertEqual(longest(["a", "b c", "d e"] + [""] * 5), 1)
        self.assertEqual(
            review_indices("g", [str(i) for i in range(16)]),
            review_indices("g", [f" {i}\n " for i in range(16)]),
        )
        with self.assertRaises(ValueError):
            review_indices("g", ["x"] * 17)

    def test_proposals(self):
        s = {"n": 3, "outer": False, "aborted": False, "timeouts": 0}
        p = {"n": 3, "outer": False, "probes": 2, "classes": 1, "timeouts": 0}
        self.assertTrue(needs("probe", s, p))
        self.assertFalse(needs("unique", s, None))
        self.assertTrue(needs("all", s, None))
        for fail in (
            {"n": 1},
            {"probes": 0},
            {"classes": 2},
            {"timeouts": 1},
            {"outer": True},
        ):
            self.assertFalse(needs("probe", s, dict(p, **fail)))
        for name in POLICIES:
            self.assertTrue(needs(name, dict(s, n=1), None))
            self.assertFalse(needs(name, dict(s, n=1, timeouts=1), None))
            self.assertFalse(needs(name, dict(s, n=0), None))
            r = {
                "search": dict(s, n=1),
                "confirm": {"green": True, "same": False},
                "probe": None,
            }
            self.assertFalse(proposed(name, r))

    def test_check_order(self):
        order = list(order_of_checks())
        self.assertEqual(
            order[:4], [("repeat", 0), ("fresh", 0), ("fresh", 1), ("repeat", 1)]
        )
        self.assertEqual(len(order), 16)
        self.assertEqual(len(set(order)), 16)

    def test_veto(self):
        choices = {"diverse": 2, "longest": 1}
        checks = {
            k: [{"wall_us": j + 1, "green": True, "same": True} for j in range(8)]
            for k in ("repeat", "fresh")
        }
        for k in METHODS:
            self.assertTrue(decide(k, choices, checks)[0])
            self.assertEqual(decide(k, choices, checks)[1], len(plan(k, choices)))
        checks["fresh"][2]["green"] = False
        self.assertEqual(decide("fresh8", choices, checks), (False, 3, 6))
        self.assertEqual(decide("fresh4", choices, checks), (False, 3, 6))
        self.assertEqual(decide("fresh1", choices, checks), (True, 1, 1))
        self.assertEqual(decide("diverse1", choices, checks), (False, 1, 3))
        self.assertEqual(decide("longest1", choices, checks), (True, 1, 2))
        checks["repeat"][3]["same"] = False
        self.assertEqual(decide("repeat8", choices, checks), (False, 4, 10))
        self.assertEqual(decide("none", {}, {}), (True, 0, 0))


if __name__ == "__main__":
    unittest.main()
