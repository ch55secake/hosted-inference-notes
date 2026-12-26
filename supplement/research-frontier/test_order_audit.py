"""Checks of sharp ceilings via explicit unequal and multi-task pairings."""

import itertools
import tempfile
import unittest
from pathlib import Path

from order_audit import F, from_csv, report
from test_recount import group


def cases(g):
    """All pairings by independent duplication, without using the assignment solver."""
    s, o = g["S"], g["O"]
    # Duplicating to the product makes every uniform transport vertex realizable.
    # Only enumerate tiny panels.
    for perm in itertools.permutations(o * len(s)):
        rev = fwd = opt = failed = 0
        for a, b in zip(s * len(o), perm, strict=True):
            c = a["spend"] + (0 if a["pass_"] else b["spend"])
            d = b["spend"] + (0 if b["pass_"] else a["spend"])
            fwd += c
            rev += d
            opt += min(c, d)
            failed += d if not a["pass_"] and not b["pass_"] else 0
        yield tuple(F(k, len(perm)) for k in (fwd, rev, opt, failed))


class Audit(unittest.TestCase):
    def test_three_objectives(self):
        for groups in [
            [group([0, 1, 1], [1, 0])],
            [group([0, 1], [0, 1]), group([0, 1, 0], [0, 1])],
            [group([0], [0]), group([1, 1], [0])],
            [group([1, 1], [1]), group([0, 0], [1, 1])],
        ]:
            rows = []
            for choice in itertools.product(*(set(cases(g)) for g in groups)):
                a, b, m, z = map(sum, zip(*choice, strict=True))
                rows.append([100 * (b - a) / b, 100 * (b - m) / b, 100 * z / b])
            result = report(groups, "S", "O", "spend")
            for k, col in zip(
                ("order", "oracle", "both_fail"), zip(*rows, strict=True), strict=True
            ):
                self.assertEqual(
                    result["all_pairings_percent"][k], [min(col), max(col)]
                )

    def test_unsolved(self):
        summary = report([group([0], [0])], "S", "O", "spend")
        self.assertIsNone(summary["amount_per_pass"]["first"])
        self.assertEqual(summary["percent"]["pair_oracle_ceiling"], 0)
        self.assertEqual(summary["percent"]["both_failed_share"], 100)

    def test_example(self):
        records = from_csv(Path(__file__).with_name("example.csv"), "basic", "large")
        result = report(records, "basic", "large", "amount")
        self.assertEqual(result["tasks"], 2)
        self.assertEqual(result["pass_fraction"], F(1, 2))
        self.assertEqual(result["mean_amount"]["reference_first"], F(9, 2))
        self.assertEqual(result["mean_amount"]["candidate_first"], F(33, 8))
        self.assertEqual(result["percent"]["saved"], F(25, 3))
        self.assertEqual(result["percent"]["both_failed_share"], 50)
        with self.assertRaises(ValueError):
            report(records, "basic", "large", "amount", 1)

    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "rows.csv"
            for tail in (
                "",
                "a,S,1,0,1",
                "a,O,1,1,-1",
                "a,O,1,0,NaN",
                "a,O,1,2,4",
                "a,X,1,1,1",
                "a,O,1,0,broken",
                "a,O,1,1,",
                "b,O,1,1,3",
                "a,O,1,1,1,1",
            ):
                p.write_text(
                    "task,system,trial,passed,amount\na,S,1,0,2\n" + tail + "\n"
                )
                with self.assertRaises(ValueError):
                    from_csv(p, "S", "O")


if __name__ == "__main__":
    unittest.main()
