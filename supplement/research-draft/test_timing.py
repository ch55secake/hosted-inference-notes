"""Integrity of the public timing projection and the paired claim."""

import unittest
from copy import deepcopy

from dialog import digest, token_digest
from timing import public, score, validate_public


class Timing(unittest.TestCase):
    def setUp(self):
        self.ids = [11, 8, 6, 2]
        self.meta = {
            "key": "fake",
            "input": 12,
            "prompt_sha": digest("prompt"),
            "draft": len(self.ids),
            "syntax": 2,
            "draft_sha": token_digest(self.ids),
            "syntax_sha": token_digest(self.ids[:2]),
        }

    def row(self, name, cost, *, fallback=False):
        proposal = {"complete": "draft", "syntax": "syntax"}.get(name)
        info = None
        if proposal:
            length = self.meta[proposal]
            info = {
                "accepted": not fallback,
                "match": True,
                "prefix": length,
                "length": length,
                "gap": 0.999 if fallback else 1.0,
            }
        r = {
            "key": "fake",
            "method": name,
            "threshold": 1.0,
            "input": self.meta["input"],
            "prompt_sha": self.meta["prompt_sha"],
            "proposal_sha": self.meta[proposal + "_sha"] if proposal else None,
            "block": info,
            "output": len(self.ids),
            "stopped": True,
            "ids": self.ids.copy(),
            "token_sha": token_digest(self.ids),
            "text_sha": digest("answer"),
            "prefill_ns": 10,
            "decode_ns": cost - 10,
            "total_ns": cost,
        }
        numeric = public(self.meta, r)
        self.assertNotIn("ids", numeric)
        self.assertIn("ids", r)
        validate_public(self.meta, numeric, 1.0)
        return numeric

    def test_projection(self):
        for method in ("syntax", "complete"):
            kept = self.row(method, 110)
            for k, replacement in (
                ("method", "other"),
                ("input", 20),
                ("syntax_output", digest("bad")),
                ("threshold", 0.5),
                ("stopped", "yes"),
                ("total_ns", 109),
                ("text_sha", "f" * 63 + "Z"),
                ("proposal_sha", digest("wrong")),
            ):
                with (
                    self.subTest(k=k, method=method),
                    self.assertRaises(AssertionError),
                ):
                    validate_public(self.meta, dict(kept, **{k: replacement}), 1)
            for k, replacement in (
                ("gap", 0.9),
                ("gap", float("inf")),
                ("prefix", 1),
                ("match", False),
                ("accepted", False),
            ):
                bad = deepcopy(kept)
                bad["block"][k] = replacement
                with (
                    self.subTest(k=k, method=method),
                    self.assertRaises(AssertionError),
                ):
                    validate_public(self.meta, bad, 1)
        final = self.row("complete", 110)
        with self.assertRaises(AssertionError):
            validate_public(self.meta, dict(final, token_sha=digest("wrong")), 1)

    def test_fallback(self):
        fallback = self.row("complete", 140, fallback=True)
        fallback["block"].update(prefix=0, match=False, gap=2.0)
        validate_public(self.meta, fallback, 1)
        with self.assertRaises(AssertionError):
            fallback["block"]["accepted"] = True
            validate_public(self.meta, fallback, 1)

    def test_charge_misses_and_disallow_changed_tokens(self):
        cases = [
            {
                "complete": self.row("complete", ms, fallback=ms > 100),
                "serial": self.row("serial", 100),
                "syntax": self.row("syntax", 80),
                "stock": self.row("stock", 99),
            }
            for ms in [25] * 9 + [125]
        ]
        report = score(cases, 1)
        self.assertTrue(report["favorable"])
        costs = report["paired"]["complete-vs-serial"]["total_ns"]
        self.assertEqual(costs["faster"], 9)
        self.assertAlmostEqual(costs["saved_pct"], 65)
        self.assertEqual(report["arms"]["complete"]["block"]["low_margin"], 1)
        cases[1]["serial"]["token_sha"] = digest("different")
        report = score(cases, 1)
        self.assertFalse(report["favorable"])
        self.assertEqual(report["paired"]["complete-vs-serial"]["equal"], 9)
        self.assertEqual(report["arms"]["complete"]["block"]["accepted_changes"], 1)

    def test_equal_speed_fails(self):
        case = {m: self.row(m, 100) for m in ("serial", "stock", "syntax", "complete")}
        report = score([case], 1)
        self.assertFalse(report["favorable"])
        self.assertEqual(
            report["paired"]["complete-vs-serial"]["total_ns"]["ci95_pct"], [0.0, 0.0]
        )


if __name__ == "__main__":
    unittest.main()
