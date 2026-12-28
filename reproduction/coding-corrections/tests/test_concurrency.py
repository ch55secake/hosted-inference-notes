"""Synthetic tests of timing, matched completion and required shell handling."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "returns")]
from cohort_wait import collect, interval, overlap, waitpart
from inbox import Delivery
from required import Required

from example_session import event, notice, tool


def run(*items):
    return collect([("one", items)])


def returned(a=100, b=500, k=None, **args):
    t = tool("shell", code=0, key=k)
    t["time"] = dict(ran=a, completed=b)
    t["state"]["input"].update(args)
    return t


def finished():
    return event(2, "a", "a", dict(type="text", text="Done."), done=True)


class Counts(unittest.TestCase):
    def test_overlap(self):
        self.assertTrue(overlap([(300, 450), (100, 390)]))
        self.assertFalse(overlap([(100, 300), (300, 450)]))
        for a, b in [(100, 100), (200, 50), (False, 20), (0, 1.0), (-1, 0), (None, 10)]:
            self.assertIsNone(interval(returned(a, b)))

    def test_multi(self):
        data = run(event(0, "a", "a", returned(), returned(120, 300), returned(k="k")))
        self.assertEqual(data["steps"]["overlapping"], 1)
        self.assertEqual(data["steps"]["mixed"], 1)
        self.assertEqual(data["steps"]["multiple"], 1)
        self.assertEqual(data["receipts"]["absent_exit"], 2)

    def test_adjacent(self):
        a, b = event(0, "a", "a", returned()), event(1, "a", "a", returned())
        self.assertEqual(run(a, b)["steps"]["adjacent"], 1)
        self.assertEqual(run(a, dict(kind="break"), b)["steps"]["adjacent"], 0)
        self.assertEqual(run(a, notice(), b)["steps"]["adjacent"], 0)
        b["parts"] += (tool("read"),)
        self.assertEqual(run(a, b)["steps"]["adjacent"], 0)
        self.assertEqual(run(a, b)["steps"]["adjacent_any"], 1)

    def test_report(self):
        pair = event(0, "a", "a", returned(k="a"), returned(k="b", background=True))
        data = run(pair, notice("a"), finished(), notice("b"))
        self.assertEqual(data["explicit_running"]["after_stop"], 1)
        self.assertEqual(data["absent_running"]["after_stop"], 0)
        self.assertEqual(data["running"]["failed"], 2)
        self.assertNotIn("done", run(pair, dict(kind="break"), notice("a"))["running"])
        with self.assertRaises(ValueError):
            run(pair, pair)

    def test_threshold(self):
        self.assertTrue(waitpart({}, (1, 119001))["near_default"])
        self.assertFalse(waitpart({}, (1, 119000))["near_default"])
        self.assertTrue(waitpart(dict(timeout=1000), (1, 1001))["near_configured"])
        for x in (None, True, -1, "1", 1.0):
            self.assertFalse(waitpart(dict(timeout=x), (2, 100))["near"])


class Membership(unittest.TestCase):
    def test_shape(self):
        for v in ([], ["a", "a"], ["a", ""], ["a", 2], "a"):
            with self.assertRaises(ValueError):
                Required(v)

    def test_wait(self):
        a = Required(["price", "stock"])
        a.record("stock", {"exit": 0})
        self.assertEqual(a.state, "awaiting tools")
        a.record("price", dict(status="running", shellID="p"))
        a.deliver(Delivery("a", "optional", 0, False))
        self.assertEqual(a.state, "waiting")
        self.assertIsNone(a.exits())
        a.deliver(Delivery("b", "p", 1, False))
        self.assertEqual(a.exits(), {"price": 1, "stock": 0})
        a.invalidate()
        self.assertEqual(a.state, "unknown")
        self.assertIsNone(a.exits())

    def test_out_of_order(self):
        for first in ("x", "y"):
            a = Required(["x", "y"])
            for k in ("x", "y"):
                a.record(k, dict(status="running", shellID=k))
            second = "y" if first == "x" else "x"
            a.deliver(Delivery("a", first, 1, False))
            self.assertIsNone(a.exits())
            a.deliver(Delivery("b", second, 0, False))
            self.assertEqual(a.exits(), {first: 1, second: 0})
            a.deliver(Delivery("b", second, 0, False))
            self.assertIsNone(a.exits())

    def test_unknown(self):
        for m in (
            {},
            {"status": "running"},
            {"exit": False},
            {"exit": 0, "status": "failed"},
            {"exit": 0, "status": "running", "shellID": "k"},
        ):
            a = Required(["a"])
            a.record("a", m)
            self.assertEqual(a.state, "unknown")
            self.assertIsNone(a.exits())
        b = Required(["a", "b"])
        for k in ["a", "b"]:
            b.record(k, dict(status="running", shellID="job"))
        self.assertEqual(b.state, "unknown")
        c = Required(["c"])
        c.record("c", dict(exit=0))
        c.record("c", dict(exit=1))
        self.assertEqual(c.state, "unknown")


if __name__ == "__main__":
    unittest.main()
