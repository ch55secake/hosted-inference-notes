"""Synthetic trials and exhaustive low-dimensional control comparisons."""

import json
from fractions import Fraction as Q
from itertools import permutations, product
from unittest import TestCase, main

import analysis as a
import recount
import verify
from sources import INDEX, extract, ids


def group(ys, costs):
    return {
        (i // 2 + 1, i % 2): a.Sample(
            i, 1, None, a.Run(y, c, 2 * c, c + 1, c, 2, 1, 2 * c + 4, c * 1000)
        )
        for i, (y, c) in enumerate(zip(ys, costs, strict=True))
    }


def references(g):
    return {
        k: {r: {**v.run._asdict(), "wins": v.run.y} for (r, i), v in g.items() if k == "AB"[i]}
        for k in "AB"
    }


class Eligibility(TestCase):
    def test_filter(self):
        task = ids()[0]
        bad = '{"task":"not-in-the-list","arm":"stock",invalid}\n'
        other = '{"task":"' + task + '","arm":"other",invalid}\n'
        r = {
            "task": task,
            "suite": "swe",
            "models": [a_dummy_model()],
            "repo": "django",
            "arm": "stock",
            "order": 1,
            "claude": "2.1.358",
            "pair": 1,
        }

        def records():
            return (bad + other + json.dumps(r) + "\n").encode()

        name = "swe-streams.ndjson"
        self.assertEqual(len(extract(records(), name)), 1)
        with self.assertRaises(ValueError):
            extract(records() * 2, name)
        r["models"].append("other")
        with self.assertRaises(ValueError):
            extract(records(), name)


def a_dummy_model():
    return INDEX["swe-streams.ndjson"][0]


class Accounting(TestCase):
    def test_all_two_round_binary_tables_and_prices(self):
        for bits in product((0, 1), repeat=4):
            for cost in product((1, 3), repeat=4):
                g = group(bits, cost)
                pair = [(1, 2), (2, 1)]
                stats = a.per_task(g, pair, True)
                ref = references(g)
                for name, v in stats.items():
                    self.assertEqual(dict(v), recount.subtotal(ref, name, {1: [2], 2: [1]}, True))
                d = (bits[0] - bits[1]) * (bits[2] - bits[3])
                self.assertEqual(
                    stats["AB"]["wins"]
                    + stats["BA"]["wins"]
                    - stats["AA"]["wins"]
                    - stats["BB"]["wins"],
                    2 * d,
                )
                self.assertEqual(stats["AB"]["wins"], stats["BA"]["wins"])
                observed = a.summarize([stats], 2)
                self.assertEqual(observed["contrasts"]["switch_minus_repeat"], Q(d, 2))
                for name, report in observed["policies"].items():
                    x = report["total"]
                    self.assertEqual(x["calls"], x["initial_calls"] + x["paid_retry_calls"])
                    self.assertEqual(x["price"], 1000 * x["calls"])
                    if name in ("AB", "AA", "BB", "BA"):
                        self.assertEqual(x["starts"], 4 - stats[name[0]]["wins"])

    def test_more_rounds(self):
        for m in (3, 4):
            for ys in product((0, 1), repeat=2 * m):
                g = group(ys, range(1, 2 * m + 1))
                ds = [ys[2 * i] - ys[2 * i + 1] for i in range(m)]
                v = a.per_task(g, list(permutations(range(1, m + 1), 2)))
                observed = a.summarize([v], m * (m - 1))["contrasts"]["switch_minus_repeat"]
                self.assertEqual(
                    observed, Q(sum(ds) ** 2 - sum(x * x for x in ds), 2 * m * (m - 1))
                )

    def test_charge_only_after_failure(self):
        for pass1, pass2 in product((0, 1), repeat=2):
            g = group([pass1, pass2], [3, 9])
            for name in ("A", "AB"):
                v = a.action(name, g[1, 0].run, g[1, 1].run)
                self.assertEqual(v["calls"], 3 + 9 * (name == "AB" and not pass1))
                self.assertEqual(v["wins"], pass1 or name == "AB" and pass2)

    def test_reverse_nominal_direction(self):
        g = group([1, 0, 0, 0], [7, 4, 7, 6])
        v = a.per_task(g, [(1, 2)])
        self.assertEqual((v["AB"]["wins"], v["BA"]["wins"]), (1, 0))
        w = a.per_task(g, [(2, 1)])
        self.assertEqual((w["AB"]["wins"], w["BA"]["wins"]), (0, 1))

    def test_exact_conditional_tail(self):
        ways = [
            group([1, 0, 1, 0], [2] * 4),
            group([1, 0, 0, 1], [2] * 4),
            group([0, 0, 1, 0], [2] * 4),
        ]
        for table in product(range(3), repeat=4):
            v = a.exact([ways[k] for k in table])
            n = sum(i != 2 for i in table)
            tail = sum(sum(y) >= table.count(0) for y in product(range(2), repeat=n))
            self.assertEqual(v["p"], Q(tail, 2**n))
            self.assertEqual(v["cases"], 2**n)


class Budgets(TestCase):
    def test_four_controls_all_discrete_coordinates(self):
        # Four policies each occupy one of nine (cost, pass) points.
        # The exact vertices of a half-step cap have weights in multiples of one quarter.
        points = list(product(range(3), repeat=2))
        mixes = [v for v in product(range(5), repeat=4) if sum(v) == 4]
        for p in product(points, repeat=4):
            ctl = dict(enumerate(p))
            possible = [
                (
                    sum(x[0] * w for x, w in zip(p, m, strict=True)),
                    sum(x[1] * w for x, w in zip(p, m, strict=True)),
                )
                for m in mixes
            ]
            for cap in range(5):
                y = max((v for x, v in possible if x <= 2 * cap), default=None)
                expected = None if y is None else Q(y, 4)
                observed = a.frontier(ctl, Q(cap, 2))
                self.assertEqual(expected, observed[0] if observed else None)
                self.assertEqual(expected, verify.dual(p, cap))

    def test_price_support(self):
        y = a.frontier(
            {"A": (996, 110), "B": (717, 105), "AA": (1306, 114), "BB": (996, 110)}, 1091
        )
        self.assertEqual(y[0], 110 + 4 * Q(95, 310))


if __name__ == "__main__":
    main()
