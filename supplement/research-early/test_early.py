"""Offline regression and synthetic policy checks."""

import unittest
from decimal import Decimal
from fractions import Fraction

import analyze
import data


class Tests(unittest.TestCase):
    def test_pin(self):
        data.pin_plan()
        self.assertEqual(len(data.local()), 188)
        with self.assertRaisesRegex(ValueError, "source changed"):
            data.extract(b"unverified source")

    def test_precision(self):
        s = "0.000000000000000000000017"
        self.assertEqual(data.decimal_text(data.dollars(Decimal(s))), s)
        for x in ("0", "-1", "1e-25"):
            with self.assertRaisesRegex(ValueError, "invalid cost"):
                data.dollars(Decimal(x))

    def test_isolate(self):
        self.assertIsNone(data.metadata(b'{"suite":"other"'))
        row = b'{"suite":"small","model":"claude-sonnet-5-6","task":"config-spec","arm":"stock","source":"final-small.ndjson","pair":1,"claude":"2.1.358",'
        self.assertEqual(data.metadata(row)["task"], "config-spec")
        self.assertIsNone(data.metadata(row.replace(b"config-spec", b"skip")))
        self.assertIsNone(data.metadata(row.replace(b"stock", b"other")))
        self.assertIsNone(data.metadata(row.replace(b"5-6", b"unknown")))

    def test_threshold(self):
        ref = analyze.Totals(100, 1, 10)
        self.assertEqual(
            analyze.choose(analyze.Totals(90, 1, 500), ref, 10), (True, True, True)
        )
        self.assertEqual(
            analyze.choose(analyze.Totals(91, 2, 10), ref, 10), (False, True, False)
        )
        self.assertEqual(
            analyze.choose(analyze.Totals(60, 0, 10), ref, 10), (True, False, False)
        )
        self.assertEqual(analyze.choose(ref, ref, 0), (False, True, False))

    def test_flip_types(self):
        cases = [
            ((True, True, True), (True, False, False)),
            ((True, False, False), (False, True, False)),
            ((False, False, False), (False, True, False)),
        ]
        self.assertEqual(
            analyze.changes(cases),
            {"changed_pass": 1, "same_costpass": 1, "same_pass": 1},
        )

    def panel(
        self, prices=(90, 95, 90), wins=(1, 1, 1), reserve=(10, 90, 65), later=(1, 1, 1)
    ):
        rows = {}
        for i, t in enumerate(data.TASKS["small"]):
            for j in range(1, 11):
                rows[data.SMALL, t, "stock", j] = (100, 1, 5)
                rows[data.SMALL, t, "concise", j] = (
                    (prices[i], wins[i], 6) if j < 3 else (reserve[i], later[i], 3)
                )
        return analyze.panel(rows, data.SMALL, (1, 2), 10)

    def test_no_peek(self):
        a = self.panel()
        b = self.panel(reserve=(500, 1, 600), later=(0, 1, 0))
        self.assertEqual(a["adopted_task_indices"], [1, 3])
        self.assertEqual(a["adopted_task_indices"], b["adopted_task_indices"])
        self.assertEqual(b["reserved_qualifying_task_indices"], [2])
        self.assertFalse(b["favorable"])
        self.assertTrue(b["loses_passes"])
        self.assertIsNone(b["future_break_even_rounds"])

    def test_quality(self):
        a = self.panel(wins=(0, 1, 1))
        self.assertEqual(a["adopted_task_indices"], [3])
        self.assertEqual(
            a["pilot_components"], {"n": 3, "cost": 2, "quality": 2, "joint": 1}
        )

    def test_uniform(self):
        s = self.panel()
        self.assertEqual(s["uniform_choices"], 3)
        self.assertTrue(s["favorable"])
        expected = (8 * Fraction(175 + 200 + 255, 3)) / data.SCALE
        self.assertAlmostEqual(
            s["strategies"]["uniform"]["cost_usd"] * data.SCALE,
            float(expected) * data.SCALE,
        )
        self.assertEqual(s["dominates_target"], 0)
        self.assertEqual(s["ties_including_target"], 1)
        self.assertEqual(s["future_break_even_rounds"], 5)

    def test_quality_of_ratio(self):
        s = self.panel(later=(0, 1, 1))
        u = s["strategies"]["uniform"]
        self.assertAlmostEqual(u["full_passes"], 24 - 16 / 3)
        self.assertAlmostEqual(
            u["usd_per_success"] * data.SCALE,
            (8 * (175 + 200 + 255) / 3) / (24 - 16 / 3),
        )

    def test_constant(self):
        for costs in [(100, 100, 100), (1, 1, 1)]:
            s = self.panel(prices=costs)
            self.assertEqual(s["uniform_choices"], 1)
            self.assertEqual(s["ties_including_target"], 1)
            self.assertEqual(s["strategies"]["pilot"], s["strategies"]["uniform"])
            self.assertFalse(s["favorable"])
        abstain = self.panel(prices=(100, 100, 100))
        self.assertIsNone(abstain["precision"])
        self.assertIsNone(abstain["future_break_even_rounds"])

    def test_no_wins(self):
        x = analyze.Totals(12, 0, 3)
        self.assertTrue(analyze.choose(x, analyze.Totals(24, 0, 1), 10)[2])
        self.assertIsNone(analyze.score_card(x, 3, x)["usd_per_success"])

    def test_pilot_guard(self):
        with self.assertRaisesRegex(ValueError, "pilot positions"):
            analyze.panel({}, data.SMALL, (1, 1), 10)
