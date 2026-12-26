"""Independent synthetic checks of the estimand, charges and rare-event bounds."""

import unittest
from collections import defaultdict
from itertools import product
from random import Random
from unittest.mock import Mock

from comparisons import diagnostic_report, uniform_errors
from estimate import (
    SEED,
    Action,
    Sample,
    action,
    common,
    contrast,
    displacement,
    intervals,
    local_work,
    measured_work,
    paired,
    risk,
    totals,
    verify_addition,
)
from records import sha
from recount import recount
from test_visible import GRADE, PRIOR, TASK, event
from visible import choose


def sample(n=4, *, good=True, approved=True, unstable=False, timeout=False):
    held, c, aux = event(n, timeout)
    if n > 1:
        c["green"] = approved
    if unstable:
        aux["drop"][1]["n"] += 1
    route = choose(
        TASK, held, diagnostic=Mock(return_value=aux), checker=Mock(return_value=c)
    )
    reply = {
        "green": True,
        "valid": True,
        "sha": sha("FIRST"),
        "check_ms": 50,
        "call": {"input": 110, "output": 40, "ms": 450.5, "stop": "length"},
    }
    bad = dict(GRADE, blind=False)
    reserved = {reply["sha"]: GRADE}
    if n == 1 and not timeout:
        reserved[c["sha"]] = GRADE if good else bad
    old = dict(PRIOR, reserved=reserved, recheck=reserved)
    extra = None
    if n > 1 and approved and not timeout:
        extra = {
            "id": TASK["id"],
            "sha": c["sha"],
            "n": 8,
            "reused": False,
            "reserved": GRADE if good else bad,
            "recheck": GRADE,
            "reserved_us": 100,
            "recheck_us": 150,
        }
    verify_addition(route, old, extra)
    return Sample(route, {"7": reply, "4": dict(reply, green=False)}, old, extra)


class Arithmetic(unittest.TestCase):
    def test_fixed_coverage(self):
        examples = [
            sample(2),
            sample(3),
            sample(4, good=False, unstable=True),
            sample(4, good=False, unstable=True),
            sample(3, approved=False),
            sample(1),
            sample(2, timeout=True),
        ]
        d = diagnostic_report(examples)
        self.assertEqual(d["matched_all"]["pool"], 4)
        self.assertEqual(d["matched_all"]["take"], 2)
        self.assertEqual(d["matched_all"]["observed_errors"], 0)
        self.assertEqual(
            d["matched_all"]["random_errors"], {"mean": 1.0, "central95": [0, 2]}
        )
        self.assertEqual(d["matched_all"]["random_switches"]["7"]["losses"], 1.0)
        self.assertEqual(d["matched_all"]["random_switches"]["4"]["gains"], 1.0)
        self.assertEqual(d["matched_larger"]["pool"], 3)
        self.assertEqual(d["matched_larger"]["take"], 1)
        self.assertEqual(d["groups"]["different_count"]["wrong"], 2)
        self.assertEqual(uniform_errors(0, 0, 0)["central95"], [0, 0])
        self.assertEqual(uniform_errors(50, 14, 50)["central95"], [14, 14])
        self.assertEqual(uniform_errors(50, 1, 1)["central95"], [0, 0])
        with self.assertRaises(ValueError):
            uniform_errors(10, 11, 7)

    def test_independent_counter(self):
        examples = [
            sample(0),
            sample(1),
            sample(1, good=False),
            sample(2),
            sample(),
            sample(4, unstable=True),
            sample(4, good=False),
            sample(3, approved=False),
            sample(2, timeout=True),
        ]
        for value in examples:
            for size, reply in value.replies.items():
                ledger = {"model": reply, "shadow": None}
                tally = recount(value.route, ledger, value.prior, value.extra)
                for k, row in tally.items():
                    expected = action(value, size, k)
                    self.assertEqual(row["calls"], expected.calls)
                    self.assertEqual(row["local_us"], expected.local_us)
                    self.assertEqual(row["weighted"], expected.weighted)
                    self.assertEqual(row["serial_us"], expected.serial_us)
                    self.assertEqual(row[expected.verdict], 1)
                    self.assertEqual(row["again_" + expected.recheck], 1)

    def test_deletion_characterization(self):
        # Four displayed cases, each failure mask possible. The first
        # candidate passes all four. Rejection by exactly one case lets
        # an extra competitor return when that case is omitted.
        visible = range(4)

        def trials(bad, keep):
            return [i for i, mask in enumerate(bad) if not mask & keep]

        for tail in product(range(16), repeat=2):
            masks = (0, *tail)
            full = trials(masks, 15)
            for original in range(1, 16):
                observed = True
                for j in visible:
                    keep = 15 ^ (1 << j)
                    found = trials(masks, keep) if original & keep else []
                    if len(found) != len(full) or found[0] != full[0]:
                        observed = False
                        break
                predicted = original.bit_count() >= 2 and all(
                    v.bit_count() != 1 for v in masks
                )
                self.assertEqual(observed, predicted)

    def test_exact(self):
        self.assertIsNone(risk(0, 0)["exact95"])
        self.assertIsNone(risk(0, 0)["one_sided_upper95"])
        self.assertAlmostEqual(risk(0, 27)["exact95"][1], 1 - 0.025 ** (1 / 27))
        self.assertAlmostEqual(risk(0, 27)["one_sided_upper95"], 1 - 0.05 ** (1 / 27))
        self.assertAlmostEqual(risk(1, 2)["exact95"][0], 1 - 0.975**0.5)
        self.assertAlmostEqual(risk(1, 2)["exact95"][1], 0.975**0.5)
        self.assertAlmostEqual(risk(100, 100)["exact95"][0], 0.025**0.01)
        with self.assertRaises(ValueError):
            risk(2, 1)

    def test_local_charges(self):
        single = sample(1)
        pair = sample(2)
        larger = sample()
        other = sample(4, unstable=True)
        failed = sample(3, approved=False)
        dirty = sample(2, timeout=True)
        data = [single, pair, larger, other, failed, dirty]
        costs = measured_work(data)
        self.assertEqual(costs["always"]["local_us"], 0)
        self.assertEqual(costs["unique"]["local_us"], 6 * 120500 + 40100)
        self.assertEqual(costs["two"]["local_us"], 6 * 120500 + 2 * 40100)
        self.assertEqual(costs["guard"]["deletion_workers"], 12)
        self.assertEqual(costs["prefix"]["deletion_workers"], 10)
        self.assertEqual(costs["guard"]["confirm_workers"], 4)
        self.assertEqual(costs["guard"]["failed_confirmations"], 1)
        self.assertEqual(costs["guard"]["local_us"], 18 * 120500 + 4 * 40100)
        self.assertEqual(costs["probe"]["probe_workers"], 4)
        self.assertEqual(costs["stable"]["deletion_workers"], 16)
        self.assertEqual(costs["all"]["confirm_workers"], 5)
        self.assertEqual(
            costs["prefix"]["local_us"], costs["guard"]["local_us"] - 241000
        )
        union = common(data, costs)["collection"]
        self.assertEqual(union["new_visible_us"], 16 * 120500 + 4 * 125000 + 4 * 40100)
        self.assertEqual(union["audits_new"], 3)
        self.assertEqual(local_work(failed.route, "guard")["confirm_us"], 40100)
        self.assertNotIn("confirm_us", local_work(other.route, "guard"))

    def test_displaced_models(self):
        examples = [sample(4, good=False), sample(2), sample(0)]
        pair = {}
        for size in ("7", "4"):
            local = [action(x, size, "guard") for x in examples]
            old = [action(x, size, "unique") for x in examples]
            pair[size] = displacement(local, old)
            q = totals(local)
            self.assertEqual(q["calls"], 1)
            self.assertEqual(q["lengths"], 1)
            self.assertEqual(q["weighted"], 270)
            self.assertEqual(q["false"], 1)
            self.assertEqual(q["model_check_us"], 50_000)
            self.assertEqual(q["generation_us"], 450_500)
            self.assertEqual(q["serial_us"], q["local_us"] + 500_500)
            self.assertEqual(q["recheck"]["changes"], 1)
            self.assertEqual(pair[size]["added"], 2)
            self.assertEqual(pair[size]["error"]["fraction"], 0.5)
        self.assertEqual(pair["7"]["losses"], 1)
        self.assertEqual(pair["7"]["gains"], 0)
        self.assertEqual(pair["4"]["losses"], 0)
        self.assertEqual(pair["4"]["gains"], 1)
        self.assertEqual(
            examples[0].disposition()["models"], {"7": "solved", "4": "unresolved"}
        )

    def test_binding(self):
        v = sample()
        with self.assertRaises(AssertionError):
            verify_addition(v.route, v.prior, dict(v.extra, sha=sha("OTHER")))
        with self.assertRaises(AssertionError):
            verify_addition(v.route, v.prior, None)
        with self.assertRaises(AssertionError):
            verify_addition(v.route, v.prior, dict(v.extra, reused=True))
        with self.assertRaises(AssertionError):
            verify_addition(
                v.route, v.prior, dict(v.extra, reserved=dict(GRADE, timed_out=True))
            )

    def test_paired(self):
        always = [Action("solved", "solved", 110, 1, 80, 10) for _ in range(5)]
        new = [
            *always[:3],
            Action("solved", "solved", 120),
            Action("solved", "solved", 110),
        ]
        names = (("new", "old"),)
        result = paired({"new": new, "old": always}, names, 400)["new-vs-old"]
        item = result["calls_per_solve_saved_pct"]
        self.assertEqual(item["value"], 40)
        self.assertEqual(item["undefined"], 0)
        rng = Random(SEED)
        estimates = sorted(
            100 * (1 - sum(rng.choices([1, 1, 1, 0, 0], k=5)) / 5) for _ in range(400)
        )
        self.assertEqual(item["ci95"], [estimates[9], estimates[389]])
        self.assertEqual(result["solve_pp"]["ci95"], [0, 0])
        self.assertEqual(result["false_pp"]["ci95"], [0, 0])
        bad = [Action("false", "false", 200)] * 5
        missing = paired({"new": bad, "old": always}, names, 40)["new-vs-old"][
            "calls_per_solve_saved_pct"
        ]
        self.assertIsNone(missing["value"])
        self.assertIsNone(missing["ci95"])
        self.assertEqual(missing["undefined"], 40)
        p = contrast((10, 1, 9, 180, 200), (9, 0, 10, 180, 200), 15)
        self.assertAlmostEqual(p["calls_per_solve_saved_pct"], 19)
        self.assertAlmostEqual(p["weighted_per_solve_saved_pct"], 10)
        self.assertAlmostEqual(p["false_pp"], 100 / 15)
        i = intervals({"x": 7}, defaultdict(list, {"x": list(range(1, 10001))}), 10_000)
        self.assertEqual(i["x"]["ci95"], [250, 9750])


if __name__ == "__main__":
    unittest.main()
