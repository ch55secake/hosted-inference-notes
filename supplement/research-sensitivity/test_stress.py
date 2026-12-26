"""Checks of acquisition order, conditional means, numerical errors and rare events."""

import sys
import unittest
from dataclasses import replace
from pathlib import Path

from stress import Pair, limit, one, report, summarize


class Stress(unittest.TestCase):
    def test_pilot(self):
        by = report(19, "4", "dev")
        self.assertEqual(
            by["proposal_gaps"][0],
            {"min_gap": 0, "would_accept": 14, "different_tokens": 1},
        )
        self.assertEqual(
            by["proposal_gaps"][3],
            {"min_gap": 1, "would_accept": 11, "different_tokens": 0},
        )
        self.assertEqual(by["total"]["mistakes"], 0)
        self.assertIsNone(report(19, "7", "dev")["break_even_accept_pct"])

    def test_mix(self):
        yes = Pair(40, 20, 15, True, True, True, 2, True)
        no = Pair(40, 45, 45, False, False, True, None, False)
        q = summarize([yes, no] * 10)
        self.assertEqual(q["break_even_accept_pct"], 20)
        self.assertEqual(q["total"]["saved_pct"], 18.75)
        self.assertEqual(q["total"]["equal_prefill_saved_pct"], 25)
        self.assertEqual(q["verifier_first"]["pairs"], 10)
        self.assertEqual(q["verifier_last"]["pairs"], 10)
        self.assertEqual(q["trimmed"]["pairs"], 19)
        self.assertEqual(q["trimmed"]["verification_ns"], 630)
        self.assertIsNone(summarize([yes])["break_even_accept_pct"])
        self.assertIsNone(
            summarize([replace(no, verified=35), yes])["break_even_accept_pct"]
        )

    def test_limit(self):
        self.assertAlmostEqual(limit(1, 0), 95)
        for n in (4, 50, 200):
            self.assertAlmostEqual((1 - limit(n, 0) / 100) ** n, 0.05)
        self.assertIsNone(limit(0, 0))
        self.assertIsNone(limit(10, 1))

    def test_retry(self):
        # The synthetic record from the paired study has a custom margin of one.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research-retry"))
        from test_decisions import fake

        _, row, _ = fake()
        for trial in row["trials"]:
            trial["threshold"] = 0.5
        p = one(20, row["trials"])
        self.assertTrue(p.agreed and p.accepted and p.draft_agrees)
        self.assertEqual(p.delta, 700)
        reversed_p = one(20, list(reversed(row["trials"])))
        self.assertNotEqual(p.first, reversed_p.first)
        self.assertEqual(p.delta, reversed_p.delta)
        a = next(t for t in row["trials"] if t["arm"] == "ordinary")
        a["token_sha"] = "x" * 64
        changed = one(20, row["trials"])
        self.assertFalse(changed.agreed or changed.draft_agrees)
        self.assertEqual(
            summarize([changed])["proposal_gaps"][2]["different_tokens"], 1
        )


if __name__ == "__main__":
    unittest.main()
