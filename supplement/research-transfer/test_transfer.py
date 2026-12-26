"""Synthetic and aggregate-only checks without any individual release rows."""

import itertools
import json
import unittest
from decimal import Decimal

import evaluate
import project
import time_project
import timing
import verify


def fixture():
    return {
        "case": "case001",
        "model": "claude-sonnet-5-5",
        "requested_model": "anthropic/claude-sonnet-5-5",
        "resolved_model": "anthropic/claude-sonnet-5-5",
        "harness": "Claude Code",
        "harness_version": "2.1.280 (Claude Code)",
        "attempt": 1,
        "solve_seconds": Decimal("5.90"),
        "reward": 0,
        "submitted": True,
        "rejudge_reward": 1,
        "token_usage": {
            "complete": True,
            "input_tokens": 11,
            "cache_read_tokens": 41,
            "cache_write_tokens": 7,
            "output_tokens": 13,
            "total_tokens": 72,
        },
    }


def slot(win, submitted, amount):
    return {
        "reward": win,
        "submitted": submitted,
        "spend": amount,
        "long": 2 * amount,
        "time_cs": amount + 30,
        "output_tokens": amount + 100,
        "total_tokens": amount + 230,
    }


class Projection(unittest.TestCase):
    def test_frozen(self):
        self.assertEqual(len(project.frozen()), 50)
        verify.release()

    def test_price(self):
        row = project.project(fixture())
        self.assertEqual(row["spend"], 11 * 2000 + 41 * 100 + 7 * 2500 + 13 * 10000)
        self.assertEqual(row["long"] - row["spend"], 7 * 1500)
        self.assertEqual(project.price("O", row), 2 * row["spend"])
        self.assertEqual((row["reward"], row["submitted"]), (0, True))

    def test_bad_total(self):
        row = fixture()
        row["token_usage"]["input_tokens"] += 1
        with self.assertRaises(ValueError):
            project.project(row)

    def test_missing_gate(self):
        self.assertIsNone(project.project({**fixture(), "submitted": 1})["submitted"])

    def test_no_astra_price(self):
        row = {
            **fixture(),
            "model": "gpt-6.3-astra",
            "requested_model": "openai/gpt-6.3-astra",
            "resolved_model": "gpt-6.3-astra",
        }
        result = time_project.project(row)
        self.assertEqual(result["code"], "A")
        self.assertNotIn("spend", result)
        with self.assertRaises(ValueError):
            time_project.project({**row, "resolved_model": "different"})

    def test_incomplete_usage(self):
        row = fixture()
        row["token_usage"]["complete"] = False
        with self.assertRaises(ValueError):
            project.project(row)
        self.assertIsNone(time_project.project(row)["total_tokens"])

    def test_corrupt_input(self):
        with self.assertRaises(ValueError):
            project.selection(b"wrong source", [])
        with self.assertRaises(ValueError):
            time_project.selected(b"wrong source", [])


class Policies(unittest.TestCase):
    def test_failed_first_submission(self):
        bad = slot(0, True, 12)
        ok = slot(1, True, 4)
        reliable = evaluate.pair(bad, ok)
        self.assertEqual(
            (reliable["spend"], reliable["wins"], reliable["attempts"]), (16, 1, 2)
        )
        marker = evaluate.pair(bad, ok, "submitted")
        self.assertEqual(
            (marker["spend"], marker["wins"], marker["misses"]), (12, 0, 1)
        )

    def test_deadline_rejection(self):
        fallback = evaluate.pair(slot(0, False, 10), slot(1, True, 2), "submitted")
        self.assertEqual((fallback["wins"], fallback["spend"]), (1, 12))

    def test_exhaustive_flags(self):
        statuses = ((0, False), (0, True), (1, True))
        for pattern in itertools.product(statuses, repeat=6):
            rows = [
                slot(win, accepted, i + 1) for i, (win, accepted) in enumerate(pattern)
            ]
            group = {"S": rows[:3], "O": rows[3:], "A": rows[3:]}
            for gate in ("reward", "submitted"):
                for plan in ("SO", "OS", "SS", "OO"):
                    a = evaluate.sequence(group, plan, gate)
                    b = timing.by_case(group, plan.replace("O", "A"), gate)
                    for key in (
                        "wins",
                        "time_cs",
                        "misses",
                        "attempts",
                        "pairs",
                        "output_tokens",
                    ):
                        self.assertEqual(a[key], b[key])
                    self.assertEqual(a["pairs"], 6 if plan[0] == plan[1] else 9)
                if gate == "reward":
                    self.assertEqual(
                        evaluate.sequence(group, "SO")["wins"],
                        evaluate.sequence(group, "OS")["wins"],
                    )

    def test_alignment(self):
        group = {"S": [slot(1, True, 10), slot(0, True, 5), slot(0, False, 7)]}
        group["O"] = [dict(x) for x in group["S"]]
        paired = evaluate.sequence(group, "SO", aligned=True)
        independent = evaluate.sequence(group, "SO")
        self.assertEqual((paired["wins"], paired["pairs"]), (1, 3))
        self.assertEqual((independent["wins"], independent["pairs"]), (5, 9))
        self.assertEqual(evaluate.sequence(group, "SS")["wins"], 4)

    def test_zero_denominator(self):
        self.assertIsNone(evaluate.decrease(1, 0))
        self.assertIsNone(timing.reduction(1, 0))
        undefined = evaluate.ci([None] + [1.0] * 9999)
        self.assertIsNone(undefined["ci95"])
        self.assertEqual(undefined["undefined"], 1)

    def test_percentile_ranks(self):
        self.assertEqual(evaluate.ci(range(1, 10001))["ci95"], [250, 9750])
        self.assertEqual(
            timing.interval("test", range(1, 10001))["test"]["ci95"], [250, 9750]
        )

    def test_published_aggregate(self):
        for name, plan in (("summary.json", "SO"), ("timing.json", "SA")):
            doc = json.loads((project.HERE / name).read_bytes())
            for gate in ("reward", "submitted"):
                for order in (plan, plan[::-1]):
                    raw = doc[gate][order]["raw_sums"]
                    self.assertEqual(raw["pairs"], 450)
                    self.assertEqual(
                        raw["wins"] + raw["misses"],
                        doc["reward"][order]["raw_sums"]["wins"],
                    )


if __name__ == "__main__":
    unittest.main()
