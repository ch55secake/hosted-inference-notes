import itertools
import unittest
from unittest.mock import Mock

from policy import Attempt, all_orders, minimum_margin, rows, run, task


def a(p, c):
    return Attempt(int(p), c * 10**9, 10**6, 2 * 10**6, 8)


class PolicyChecks(unittest.TestCase):
    def test_controller(self):
        launch = Mock(side_effect=(12, 13))
        self.assertEqual(run("SO", launch, lambda x: x == 12), (12, 1))
        self.assertEqual(launch.call_count, 1)
        calls = []
        self.assertEqual(
            run("SO", lambda name: calls.append(name) or 5, lambda x: False), (None, 2)
        )
        self.assertEqual(calls, ["S", "O"])
        self.assertRaises(ValueError, run, "SSS", launch, bool)
        self.assertRaises(ValueError, run, "O", lambda n: 1, lambda x: 1)

    def test_replay(self):
        s = [a(True, 5), a(False, 6)]
        o = [a(True, 8), a(True, 9)]
        for first, second in [(s, o), (o, s), (s, s)]:
            for x, y in rows(first, second, same=first is second):
                it = iter([x, y])
                pick, n = run(
                    "XY", lambda _, seq=it: next(seq), lambda r: bool(r.passed)
                )
                self.assertEqual(pick is not None, bool(x.passed or y.passed))
                self.assertEqual(n, 2 - x.passed)

    def test_own_retry(self):
        g = all_orders({"S": [a(1, 2), a(0, 10)], "O": [a(1, 8), a(1, 7)]})
        self.assertEqual(g["SS"]["wins"], 1)
        self.assertEqual(g["SS"]["spend"], 7)
        self.assertEqual(g["SO"]["spend"], 9.75)
        self.assertEqual(g["OS"]["spend"], 7.5)
        self.assertEqual(g["SO"]["wins"], g["OS"]["wins"])

    def test_unknown(self):
        missing = Attempt(0, None, None, 12, 72)
        self.assertIsNone(task([missing])["spend"])
        self.assertEqual(task([a(True, 5)], [missing])["spend"], 5)
        self.assertEqual(task([missing])["output"], 72)

    def test_bound(self):
        for sp, op, q, cap in itertools.product(
            (0, 1, 3, 4), (0, 1, 3, 4), (0, 0.1, 0.5), (0, 3)
        ):
            s = [a(i < sp, 1 + i) for i in range(4)]
            o = [a(i < op, 4 - i) for i in range(4)]
            low = minimum_margin({"S": s, "O": o}, q, cap)
            best = float("inf")
            for x, y, z, t in itertools.product((0, 1), repeat=4):
                so = s + [a(x, y * cap)]
                oo = o + [a(z, t * cap)]
                cost = (1 - q) * task(oo, so)["spend"] - task(so, oo)["spend"]
                best = min(best, cost)
            self.assertAlmostEqual(best, low)

    def test_without_replacement(self):
        g = {"S": [a(1, 2), a(0, 2), a(0, 2), a(0, 2), a(0, 2)]}
        self.assertAlmostEqual(all_orders(g)["SS"]["wins"], 0.4)

    def test_empty_arms(self):
        self.assertRaises(ValueError, task, [], [])
        self.assertEqual(all_orders({"S": [], "O": []}), {})
        self.assertNotIn("OO", all_orders({"O": [a(1, 2)]}))


if __name__ == "__main__":
    unittest.main()
