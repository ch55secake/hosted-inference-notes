"""Small complete enumerations independent of the count and pairing algorithms."""

import itertools
import math
import random
import unittest
from fractions import Fraction as F

import recount as r


def slot(grade, amount):
    row = dict.fromkeys(r.METRICS, amount)
    row.update(pass_=grade, attempts=1)
    return row


def group(s, o):
    return {
        "S": [slot(v, t + 1) for t, v in enumerate(s)],
        "O": [slot(v, 5 - t) for t, v in enumerate(o)],
    }


def brute_plan(g, plan):
    draws = itertools.product(*(itertools.permutations(g[k]) for k in "SO"))
    values = []
    for s, o in draws:
        queue = {"S": iter(s), "O": iter(o)}
        spend = 0
        for n, c in enumerate(plan, 1):
            draw = next(queue[c])
            spend += draw["spend"]
            if draw["pass_"]:
                break
        values.append([spend, n, draw["pass_"]])
    return [F(sum(x), len(x)) for x in zip(*values, strict=True)]


def all_pairs(g):
    s, o = g["S"], g["O"]
    count = math.lcm(len(s), len(o))
    ss = s * (count // len(s))
    oo = o * (count // len(o))
    for perm in itertools.permutations(oo):
        a = b = h = 0
        for u, v in zip(ss, perm, strict=True):
            a += u["spend"] + (0 if u["pass_"] else v["spend"])
            b += v["spend"] + (0 if v["pass_"] else u["spend"])
            h += u["pass_"] or v["pass_"]
        yield F(a, count), F(b, count), F(h, count)


class Recount(unittest.TestCase):
    def test_draw_order(self):
        g = group([1, 0, 0, 1, 0], [0, 1, 0])
        for plan in ("SSSSS", "SSO", "SOO", "OSS", "OSSO", "OSO", "OOO", "OOOSSSSS"):
            ref = brute_plan(g, plan)
            actual = r.run(g, plan)
            self.assertEqual(ref, [actual[k] for k in ("spend", "attempts", "wins")])

    def test_all_zero(self):
        g = group([0, 0, 0], [0])
        self.assertEqual(r.run(g, "OSSS")["attempts"], 4)
        self.assertEqual(r.run(g, "SSSO")["wins"], 0)
        self.assertEqual(r.extremes([g])["minimum"]["pct"], 0)

    def test_denominator(self):
        g = group([1, 1], [1, 1])
        self.assertEqual(r.run(g, "OS")["spend"], F(9, 2))
        self.assertEqual(r.run(g, "SO")["spend"], F(3, 2))
        self.assertEqual(r.extremes([g])["maximum"]["pct"], F(200, 3))

    def test_optimality(self):
        rng = random.Random(730)
        for n in range(1, 8):
            for _ in range(8):
                weights = [[rng.randrange(-8, 8) for _ in range(n)] for _ in range(n)]
                optimal = sum(weights[i][j] for i, j in r.assignment(weights))
                self.assertEqual(
                    optimal,
                    min(
                        sum(row[j] for row, j in zip(weights, p, strict=True))
                        for p in itertools.permutations(range(n))
                    ),
                )

    def test_unequal_and_joint(self):
        examples = [
            [group([0, 1, 0], [1, 0])],
            [group([0, 1], [1, 0, 1]), group([1, 1, 0], [0, 0, 1])],
            [group([1, 1, 1], [0, 0, 0]), group([0, 1], [0])],
            [group([0, 0, 0], [1, 1]), group([0, 1], [1, 0])],
            [group([1, 0, 0, 1, 1], [1, 0, 1, 1, 0])],
        ]
        for gs in examples:
            candidates = []
            wins = []
            for assignment in itertools.product(*(set(all_pairs(g)) for g in gs)):
                a, b, h = map(sum, zip(*assignment, strict=True))
                candidates.append(100 * (b - a) / b)
                wins.append(h / len(gs))
            bound = r.extremes(gs)
            self.assertEqual(min(candidates), bound["minimum"]["pct"])
            self.assertEqual(max(candidates), bound["maximum"]["pct"])
            self.assertEqual([min(wins), max(wins)], bound["wins"])

    def test_errors(self):
        g = group([1, 0, 0], [1, 0])
        s = {k: r.run(g, k) for k in ("S", "O", "SO", "OS")}
        for row in r.acceptance(s):
            f, d = row["false_accept"], row["false_reject"]
            for order in ("SO", "OS"):
                x, y = order
                cost = win = 0
                for a, b in itertools.product(g[x], g[y]):
                    p_continue = d if a["pass_"] else 1 - f
                    cost += a["spend"] + p_continue * b["spend"]
                    win += (1 - p_continue) * a["pass_"] + p_continue * b["pass_"]
                self.assertEqual(row[order]["true"], win / 6)
                self.assertEqual(row[order]["spend"], cost / 6)

    def test_coverage_of_pricing(self):
        g = group([1, 0], [1, 1])
        g["O"][0]["spend"] = None
        self.assertIsNone(r.run(g, "SO")["spend"])
        self.assertEqual(r.run(g, "SO")["wins"], 1)

    def test_mixtures(self):
        def summary(x, p):
            return {"spend": F(x), "wins": F(p)}

        s = {"S": summary(2, ".5"), "O": summary(4, ".7"), "SO": summary(3, ".6")}
        m = r.mixtures(s, 1)
        self.assertEqual(m["max_fraction"]["value"], F(".6"))
        self.assertEqual(m["min_charge"]["value"], 3)
        self.assertEqual(m["min_charge"]["fraction_first"], F(".5"))


if __name__ == "__main__":
    unittest.main()
