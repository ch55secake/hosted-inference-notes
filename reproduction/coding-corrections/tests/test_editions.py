"""Checks of job identity, delivery-time comparison and the two-file schedules."""

import json
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "editions")]
from exposure import session
from pending import Pending
from plan import CASES
from receipt import Receipt, advisory
from score import reduce

from example_session import sample


class Notices(unittest.TestCase):
    def test_out_of_order(self):
        p = Pending()
        p.started("one")
        p.changed()
        p.started("two")
        self.assertEqual(p.finished("two"), "no edit observed")
        self.assertEqual(p.finished("one"), "intervening edit")
        self.assertEqual(p.finished("one"), "unlinked")
        for k in ("one", "two", "", None, 5):
            with self.assertRaises(ValueError):
                p.started(k)
        p.started("three")
        p.reset()
        self.assertEqual(p.finished("three"), "unlinked")
        p.started("one")
        self.assertEqual(p.finished(None), "unlinked")

    def test_notice_timing_and_report(self):
        s = list(sample())
        clean = session(s)
        self.assertEqual((clean["all"]["n"], clean["all"]["cross"]), (1, 0))
        s[4], s[5] = s[5], s[4]
        s[5]["metadata"]["exit"] = 0
        x = session(s)
        self.assertEqual(x["overlap_zero"]["n"], 1)
        self.assertEqual(x["scope"]["post"], 1)
        self.assertEqual(x["scope"]["open_report"], 0)
        y = session(s[:6] + s[-1:])
        self.assertEqual(y["scope"]["open_report"], 1)
        self.assertEqual(y["scope"]["last_report"], 1)
        self.assertNotIn("all", session(s[:4] + [{"kind": "gap"}] + s[4:]))
        self.assertNotIn("all", session(s[:5] + s[6:] + [s[5]]))

    def test_incomplete_and_duplicate(self):
        s = list(sample())
        s[4]["metadata"]["state"] = "aborted"
        self.assertNotIn("all", session(s))
        s[4]["metadata"]["state"] = "completed"
        s[4]["metadata"]["exit"] = False
        self.assertNotIn("all", session(s))
        s[4]["metadata"]["exit"] = 0
        with self.assertRaises(ValueError):
            session(s[:3] + s[2:])


class Attribution(unittest.TestCase):
    def test_authority(self):
        seen = {"p": b"18", "f": b"1", "check": b"sum=20"}
        r = Receipt.capture("job", 1, seen, complete=True)
        seen["p"] = b"19"
        self.assertEqual(r.compare("job", seen, complete=True), "different")
        seen["p"] = b"18"
        self.assertEqual(
            r.compare("job", dict(reversed(list(seen.items()))), complete=True),
            "current",
        )
        self.assertEqual(r.status, 1)
        self.assertEqual(
            r.compare("job", seen | {"check": b"sum=19"}, complete=True), "different"
        )
        self.assertEqual(r.compare("other", seen, complete=True), "unknown")
        self.assertEqual(r.compare("job", seen, complete=False), "unknown")
        for empty in (None, {}, {"p": b"18"}, seen | {"f": "1"}, seen | {"": b"0"}):
            self.assertEqual(r.compare("job", empty, complete=True), "unknown")
            self.assertEqual(
                Receipt.capture("job", 0, empty, complete=True).compare(
                    "job", seen, complete=True
                ),
                "unknown",
            )
        self.assertEqual(
            Receipt.capture("job", 0, seen, complete=False).compare(
                "job", seen, complete=True
            ),
            "unknown",
        )
        for key, status in (("", 0), ("job", False), (1, 0)):
            with self.assertRaises(ValueError):
                Receipt.capture(key, status, seen, complete=True)
        self.assertIn("edit", advisory("unknown", changed=True))
        self.assertNotIn("edit", advisory("unknown"))
        self.assertIn("unverified", advisory("different"))

    def test_equal_observations(self):
        a = CASES["old_equal"]
        b = CASES["late_equal"]
        self.assertEqual(a.states(), b.states())
        self.assertEqual(a.oracle()["status"], b.oracle()["status"])
        self.assertFalse(a.oracle()["current"])
        self.assertTrue(b.oracle()["current"])
        x = CASES["middle"].oracle()
        self.assertTrue(x["same"])
        self.assertNotEqual(x["status"], x["reference"])
        x = CASES["delayed"].oracle()
        self.assertTrue(x["issued"])
        self.assertFalse(x["current"])

    def test_all_read_orders(self):
        phantom = CASES["phantom"]
        self.assertEqual([sum(k[:2]) for k in phantom.states()], [22, 21, 19])
        self.assertEqual(
            [
                (i, j)
                for i in range(3)
                for j in range(i, 3)
                if replace(phantom, first=i, second=j).oracle()["status"] == 0
            ],
            [(0, 2)],
        )
        for job, q in CASES.items():
            v = q.states()
            last = q.release if q.release is not None else len(v) - 1
            for i in range(last + 1):
                for j in range(i, last + 1):
                    x = replace(q, first=i, second=j).oracle()
                    seen = dict(price=str(v[i][0]).encode(), fee=str(v[j][1]).encode())
                    now = dict(price=str(v[-1][0]).encode(), fee=str(v[-1][1]).encode())
                    r = Receipt.capture(job, x["status"], seen, complete=q.trust)
                    match = r.compare(job, now, complete=True)
                    if match == "current":
                        self.assertEqual(r.status, x["reference"])
                    self.assertEqual(
                        match,
                        "unknown"
                        if not q.trust
                        else "current"
                        if x["current"]
                        else "different",
                    )

    def test_measured_records(self):
        data = [
            json.loads(k)
            for k in (ROOT / "results/editions.jsonl").read_bytes().splitlines()
        ]
        out = reduce(data)
        self.assertEqual((out["scope"]["n"], out["scope"]["split"]), (45, 6))
        self.assertEqual((out["raw"]["wrong"], out["raw"]["false_pass"]), (18, 12))
        self.assertEqual(
            (out["receipt"]["current"], out["receipt"]["different"]), (21, 0)
        )
        self.assertEqual(out["inputs"]["current"], 12)
        with self.assertRaises(AssertionError):
            reduce([data[0] | {"exit": 1}] + data[1:])
        with self.assertRaises(ValueError):
            reduce(data[:-1])


if __name__ == "__main__":
    unittest.main()
