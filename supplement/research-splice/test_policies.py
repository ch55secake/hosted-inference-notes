"""Synthetic checks for accepted and displaced repairs. No benchmark execution."""

import unittest
from itertools import product

from analysis import path, skipped, summary


def synthetic(w, m, r, count=1):
    def result(flag):
        return {"green": flag > 0, "blind": flag == 2, "pack": True}

    def edit(flag):
        return {"n": count if flag else 0, "blind": flag == 2, "pack": True}

    return {
        "meta": {"rewrite": result(w), "retry": result(r)},
        "local": {"rewrite": edit(m), "source": edit(m)},
        "calls": {
            "rewrite": {"input": 200, "output": 5, "ms": 20},
            "retry": {"input": 300, "output": 3, "ms": 30},
        },
    }


class TestReplay(unittest.TestCase):
    def test_success_preserved(self):
        for w, m, r in product([1, 2], range(3), range(3)):
            row = synthetic(w, m, r)
            for p in (
                "after-rewrite",
                "rewrite-retry",
                "retry",
                "source-retry",
                "unique-source",
            ):
                self.assertEqual(path(row, p), path(row, "rewrite"))

    def test_decline(self):
        row = synthetic(0, 0, 2)
        self.assertEqual(path(row, "rewrite-retry"), path(row, "retry"))
        self.assertEqual(path(row, "rewrite-retry").calls, 2)
        self.assertEqual(path(row, "rewrite-retry").units, 532)
        self.assertEqual(path(row, "rewrite-retry").generation, 50)

    def test_incorrect_acceptance_blocks_solution(self):
        row = synthetic(0, 1, 2)
        original, changed = path(row, "retry"), path(row, "rewrite-retry")
        self.assertTrue(original.good)
        self.assertFalse(changed.good)
        self.assertTrue(changed.green)
        self.assertEqual(skipped([row], "rewrite", False), {"false-vs-solve": 1})
        self.assertEqual(changed.calls, 1)

    def test_query_skip(self):
        row = synthetic(0, 2, 1)
        self.assertTrue(path(row, "source-first").good)
        self.assertFalse(path(row, "source-first").calls)
        self.assertEqual(path(row, "source-first").units, 0)
        self.assertEqual(path(row, "after-source").calls, 1)

    def test_multiple(self):
        row = synthetic(0, 1, 2, count=2)
        self.assertTrue(path(row, "rewrite1-retry").good)
        self.assertFalse(path(row, "rewrite-retry").good)
        self.assertEqual(skipped([row], "rewrite", True), {})

    def test_accounting(self):
        # Retain one direct solve so the calls-per-success ratios are defined.
        for cells in product(range(3), repeat=6):
            data = [synthetic(2, 0, 0)] + [
                synthetic(0, m, r) for m, r in zip(cells[::2], cells[1::2])
            ]
            base = summary([path(d, "retry") for d in data])
            test = summary([path(d, "rewrite-retry") for d in data])
            matrix = skipped(data, "rewrite", False)
            k = sum(matrix.values())
            x = sum(n for name, n in matrix.items() if name.startswith("solve-"))
            h = sum(n for name, n in matrix.items() if name.endswith("-solve"))
            s, c = base["solved"], base["calls"]
            self.assertEqual(test["calls"], c - k)
            self.assertEqual(test["solved"], s + x - h)
            saving = 1 - test["calls_per_solve"] / base["calls_per_solve"]
            self.assertAlmostEqual(saving, (k * s + c * (x - h)) / (c * (s + x - h)))
            self.assertEqual(saving > 1e-12, c * (h - x) < k * s)


if __name__ == "__main__":
    unittest.main()
