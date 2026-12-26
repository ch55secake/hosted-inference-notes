"""Exercise the analytic identities and the join of the two preceding studies."""

import copy
import itertools
import unittest

from replay import METHODS, Action, Task, bounds, paired, report, select, task_record

# isort: split
from test_decisions import fake


def task(key, first, local, retry=None):
    actions = {}
    if retry is not None:
        actions = {m: Action(retry, 10, 30, 100, 5, 2) for m in METHODS}
    return Task(
        key, Action(first, 10, 20, 70, 2), Action(local, original_search=14), actions
    )


class OrderChecks(unittest.TestCase):
    def test_complete(self):
        data = [
            task(0, "solved", "false"),
            task(1, "solved", "abstain"),
            task(2, "failed", "solved", "failed"),
            task(3, "failed", "false", "solved"),
            task(4, "failed", "abstain", "false"),
            task(5, "failed", "solved", "failed"),
        ]
        info = report(data, True, 200)
        groups = info["ordinary"]
        expected = {
            "base": (10, 3, 1, 0, 6 * 72 + 4 * 107),
            "late": (7, 4, 2, 4, 6 * 72 + 4 * 14 + 107),
            "early": (3, 3, 3, 6, 2 * 72 + 6 * 14 + 107),
        }
        for name, v in expected.items():
            self.assertEqual(
                tuple(
                    groups[name][k]
                    for k in (
                        "calls",
                        "known_solved",
                        "known_false",
                        "searches",
                        "serial_ns",
                    )
                ),
                v,
            )
        self.assertEqual(groups["base"]["weighted"], 6 * 90 + 4 * 130)
        self.assertEqual(info["ordinary"]["late"]["feedback_ns"], 2)
        self.assertEqual(info["identities"]["early_time_saved_ns"], 4 * 72 - 2 * 14)
        self.assertEqual(info["paired"]["late_vs_base"]["penalty_per_extra_false"], 1)
        self.assertEqual(info["paired"]["late_vs_base"]["losses"], 1)
        self.assertEqual(info["cost_of_retry"]["base"]["calls_per_new_solve"], 4)
        self.assertIsNone(info["cost_of_retry"]["early"]["calls_per_new_solve"])
        self.assertEqual(
            info["other_feedback"]["token"]["early"]["total"], groups["early"]
        )
        self.assertEqual(info["late_vs_base_bounds"]["solve_change"], [1, 1])

    def test_unknown(self):
        data = [
            task(0, "solved", "abstain"),
            task(1, "failed", "solved"),
            task(2, "failed", "abstain"),
            task(3, "false", "solved"),
        ]
        result = report(data, False, draws=80)
        self.assertNotIn("paired", result)
        self.assertEqual(result["ordinary"]["base"]["missing"], 2)
        self.assertEqual(result["ordinary"]["late"]["missing"], 1)
        self.assertEqual(result["identities"]["missing_displaced"], 1)
        self.assertEqual(result["identities"]["missing_shared"], 1)
        self.assertNotIn("serial_ns", result["ordinary"]["late"])
        self.assertEqual(result["identities"]["early_vs_late"]["gains"], 1)
        self.assertEqual(result["identities"]["early_time_saved_ns"], 2 * 72 - 2 * 14)
        self.assertEqual(result["late_vs_base_bounds"]["solve_change"], [0, 1])
        self.assertEqual(result["early_vs_late_bounds"]["solve_change"], [1, 1])
        self.assertEqual(
            result["early_vs_late_bounds"]["calls_per_solve_saved_pct"],
            [100 * (1 - 3 * 3 / (5 * 4)), 100 * (1 - 3 * 2 / (5 * 3))],
        )
        self.assertIn("early_vs_late", result["stop_paired"])
        with self.assertRaises(ValueError):
            select(data[2], "base", "tree")
        with self.assertRaises(AssertionError):
            paired(
                [select(data[2], "base", "ordinary")],
                [select(data[2], "late", "ordinary")],
            )

    def test_extremes(self):
        for b, l, d, k in itertools.product(
            range(1, 6), range(1, 6), range(6), range(6)
        ):
            result = bounds(b, l, 30, 23, d, k)
            choices = [
                100 * (1 - 23 * (b + x + y) / (30 * (l + y)))
                for x in range(d + 1)
                for y in range(k + 1)
            ]
            self.assertEqual(
                result["calls_per_solve_saved_pct"], [min(choices), max(choices)]
            )
        self.assertIsNone(bounds(0, 2, 3, 2, 1, 0)["calls_per_solve_saved_pct"])

    def test_undefined(self):
        miss = select(task(0, "failed", "abstain", "failed"), "base", "ordinary")
        info = paired([miss], [miss], 40)
        self.assertEqual(info["calls_per_solve_saved_pct"]["undefined"], 40)
        self.assertIsNone(info["calls_per_solve_saved_pct"]["ci95"])
        self.assertEqual(info["serial_saved_pct"]["ci95"], [0, 0])

    def test_public_records(self):
        case, row, grade = fake()
        initial = {
            "id": case.key,
            "model": {
                "green": False,
                "check_ms": 2,
                "call": dict(case.original["call"], input=10, output=3, ms=5),
            },
            "shadow": None,
            "search": {"wall_ms": 2},
            "confirm": None,
        }
        audit = {"id": case.key, "n": grade["n"]}
        t = task_record(initial, audit, row, grade, "reserved")
        self.assertEqual(select(t, "base", "ordinary").cost.status, "failed")
        self.assertEqual(select(t, "late", "tree").cost.status, "false")
        self.assertEqual(select(t, "early", "token").cost.status, "solved")
        self.assertEqual(select(t, "base", "token").cost.elapsed, 12_000_400)
        self.assertEqual(select(t, "early", "token").cost.elapsed, 14_000_400)
        for k, v in (("id", -1), ("before_sha", "incorrect"), ("shadow", True)):
            bad = copy.deepcopy(row)
            bad[k] = v
            with self.assertRaises(AssertionError):
                task_record(initial, audit, bad, grade, "reserved")
        with self.assertRaises(AssertionError):
            task_record(initial, dict(audit, n=8), row, grade, "reserved")

    def test_timeout_veto_and_recheck(self):
        model = {
            "green": True,
            "sha": "r",
            "check_ms": 1,
            "call": {"input": 4, "output": 8, "ms": 4},
        }
        data = {
            "id": 3,
            "model": model,
            "shadow": None,
            "search": {"wall_ms": 2},
            "confirm": {"same": False, "green": True, "check_ms": 3, "sha": "x"},
        }
        audit = {
            "id": 3,
            "reserved": {"r": {"blind": False}},
            "recheck": {"r": {"blind": True}},
        }
        confirmed = task_record(data, audit, None, None, "reserved")
        result = select(confirmed, "early", "ordinary")
        self.assertEqual(result.cost.status, "false")
        self.assertEqual(result.cost.original_search, 5_000_000)
        self.assertEqual(result.steps, ("search", "rewrite"))
        repeat = task_record(data, audit, None, None, "recheck")
        self.assertEqual(select(repeat, "late", "ordinary").cost.status, "solved")
        self.assertEqual(select(repeat, "late", "ordinary").cost.original_search, 0)


if __name__ == "__main__":
    unittest.main()
