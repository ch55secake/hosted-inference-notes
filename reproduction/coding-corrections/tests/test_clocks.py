import itertools
import random
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "stream"))
from clock import Clock, extent, flank, score
from power import Calendar, evaluate, periods
from repeat import confirmed, evidence, repeat
from restarts import Sequence, durations, summarize


class Time(unittest.TestCase):
    def test_extent_against_points(self):
        gen = random.Random(44)
        for _ in range(1000):
            take, remove = [
                [
                    sorted([gen.randrange(-5, 30) for _ in range(2)])
                    for _ in range(gen.randrange(12))
                ]
                for _ in range(2)
            ]

            def points(v):
                return {i for a, b in v for i in range(a, b)}

            self.assertEqual(extent(take, remove), len(points(take) - points(remove)))

    def test_known_and_unknown(self):
        x = Clock("transport", 100, 200, 301000, 302000, starts=(400, 700))
        self.assertEqual(x.alarm("first", 300000), 300200)
        self.assertEqual(x.alarm("reset", 300000), 300700)
        self.assertIsNone(replace(x, ran=(300200,)).alarm("first", 300000))
        self.assertIsNone(replace(x, s=300200).alarm("first", 300000))
        self.assertIsNone(replace(x, e=100).alarm("first", 1))
        self.assertIsNone(replace(x, t=False).alarm("first", 1))
        self.assertIsNone(replace(x, can_dispatch=False).alarm("first", 1))
        self.assertEqual(replace(x, can_dispatch=False).alarm("stream", 1), 201)
        self.assertEqual(x.alarm("complete", 1), 101)
        self.assertEqual(flank(100, 2300, [599, 1601])["flanked_60"], 2)
        self.assertEqual(flank(100, 2300, [600, 1600])["flanked_60"], 0)
        z = score(
            [("g", 0, x), ("g", 1, Clock("normal", 300500, 300600, 300700, 300800))],
            "first",
            300,
            True,
        )
        self.assertEqual(z["lead_ms"], 800)
        self.assertEqual(z["uncovered_ms"], 500)

    def test_conservative_overlap(self):
        r = Clock("transport", 1000, 1200, 600000, 600100)
        ticks = [
            (0, "Wake"),
            (3000, "Sleep"),
            (500000, "DarkWake"),
            (510000, "Sleep"),
            (599000, "Wake"),
            (700000, "Sleep"),
        ]
        self.assertEqual(periods(ticks, False), [(3000, 500000), (510000, 599000)])
        self.assertEqual(periods(ticks, True), [(3000, 599000)])
        self.assertEqual(
            durations(ticks, [(3000, 497000), (510000, 89000)])["match"], 2
        )
        got = evaluate([r], Calendar(ticks))
        self.assertEqual(
            (got["hit_asleep"], got["hit_covered"], got["hit_covered_adjusted"]),
            (1, 1, 0),
        )
        self.assertEqual(evaluate([r], Calendar(ticks[2:]))["hit_uncovered"], 1)
        self.assertEqual(Sequence(ticks).state(501000, 2000), "edge")
        with self.assertRaises(ValueError):
            Calendar(ticks[::-1])
        with self.assertRaises(ValueError):
            Calendar([(0, "Wake Requests")])

    def test_exhaustive_calendar(self):
        for p in itertools.product(("Wake", "DarkWake", "Sleep"), repeat=4):
            ticks = list(zip([2, 6, 9, 13], p)) + [(16, "Wake")]
            for long in (True, False):
                for pad in (-1, 0, 2):
                    cal = Calendar(ticks, long, pad)
                    simple = {
                        i
                        for a, b in periods(ticks, long)
                        for i in range(a - pad, b + pad)
                    }
                    for i in range(-1, 21):
                        self.assertEqual(cal.lost(-1, i), sum(x < i for x in simple))
                        self.assertEqual(cal.inside(i), i in simple)

    def test_confirmation_rejects_ambiguous_durations(self):
        ticks = [
            (0, "Wake"),
            (50, "Sleep"),
            (100, "DarkWake"),
            (120, "Sleep"),
            (150, "Wake"),
        ]
        self.assertEqual(confirmed(ticks, [(50, 50), (120, 39)]), [(50, 100)])
        self.assertEqual(
            confirmed(ticks, [(50, 50), (50, 50), (120, 30)]), [(120, 150)]
        )
        self.assertEqual(confirmed(ticks, []), [])
        with self.assertRaises(ValueError):
            confirmed(ticks, [(50, -1)])
        with self.assertRaises(ValueError):
            evidence([], ticks, [], -1)

    def test_matched_spans_shorten_clock_only_inside_coverage(self):
        ticks = [(0, "Wake"), (3000, "Sleep"), (503000, "DarkWake"), (700000, "Wake")]
        r = Clock("transport", 100, 200, 600500, 600600)
        out = repeat([("g", [r, replace(r, e=710000)])], ticks, [(3000, 500000)])
        a, b = (out["corroborated"][k] for k in ("0", "2000"))
        self.assertEqual((a["covered"], a["unknown"], a["eligible"]), (1, 1, 0))
        self.assertEqual((a["longest_ms"], b["longest_ms"]), (100300, 104300))
        self.assertEqual(evidence([r], ticks, [], 0)["active_lead_ms"], 300300)

    def test_run_break(self):
        e = [(0, "Sleep"), (1, "DarkWake"), (200, "Wake")]
        f = Clock("transport", 10, 11, 12, 13, follows="normal")
        n = Clock("normal", 20, 22, 25, 30)
        a = summarize([("g", [f, n])], e)
        self.assertEqual(a["dark_retry"]["held_normal_ms"], 180)
        self.assertNotIn(
            "dark_retry", summarize([("g", [replace(f, ran=(11,)), n])], e)
        )
        self.assertNotIn(
            "dark_retry", summarize([("g", [replace(f, follows="break"), n])], e)
        )
        self.assertNotIn("dark_retry", summarize([("g", [f, replace(n, t=11)])], e))


if __name__ == "__main__":
    unittest.main()
