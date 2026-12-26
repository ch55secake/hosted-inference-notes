"""Boundary, exhaustive and host tests using invented observations only."""

import json
import unittest
from collections import Counter
from itertools import product

from archive import (
    BOUNDED,
    COUNTS,
    HEADER,
    TO_END,
    WHOLE,
    Segment,
    Source,
    incompatible,
    measure,
    predict,
    render,
    shape,
    source,
)
from audit import enumerate_all, extremal_share, memory_bounds
from intervals import Event, bounds, split_all
from versioned import BAD_RANGE, DENIED, Host, Store, ordinary


def observed(seq, gaps):
    segment = Segment()
    c = Counter()
    for j, p in enumerate(seq):
        wire = render("f", p.lo, p.rows + (("",) if p.terminal else ()))
        candidate = predict(segment.rows, "f", p.lo, p.hi)
        segment.append(p, wire, candidate, sum(gaps[:j]), c)
    return [Event(*x) for x in segment.trace]


def call(args, reply, name="str_replace_editor"):
    func = {"name": name, "arguments": json.dumps(args)}
    return [
        {"role": "assistant", "tool_calls": [{"id": "u", "function": func}]},
        {"role": "tool", "name": name, "tool_call_id": "u", "content": reply},
    ]


def view(lo, hi, rows, path="f"):
    return call(
        {"command": "view", "view_range": [lo, hi], "path": path},
        render(path, lo, rows),
    )


def scored(messages):
    fields, traces = measure(messages)
    return dict(zip(COUNTS, fields, strict=True)), [
        [Event(*e) for e in t] for t in traces
    ]


class Parser(unittest.TestCase):
    def test_range_and_types(self):
        self.assertEqual(shape({}), (WHOLE, 1, None))
        self.assertEqual(shape({"view_range": [2, -1]}), (TO_END, 2, None))
        for bad in (None, [], [False, 2], [1, True], [1.0, 4], [0, 1], [-1, 1], [2, 1]):
            self.assertFalse(shape({"view_range": bad})[0])
        self.assertIsNone(predict({1: "x"}, "f", 1, 10**12))

    def test_whole_and_blank(self):
        for text, real in (
            ("x", ("x",)),
            ("x\n", ("x",)),
            ("x\n\n", ("x", "")),
            ("\n", ("",)),
        ):
            response = ordinary("f", text, None)
            w = source("f", (WHOLE, 1, None), response)
            self.assertEqual(w.rows, real)
            self.assertEqual(w.terminal, text.endswith("\n"))
        self.assertIsNone(source("f", (WHOLE, 1, None), ordinary("f", "", None)))
        lone = source("f", (BOUNDED, 1, 1), render("f", 1, [""]))
        self.assertEqual(lone.rows, ("",))
        tail = source("f", (TO_END, 2, None), render("f", 2, ["", ""]))
        self.assertEqual(tail.rows, ("", ""))

    def test_exactness(self):
        good = ordinary("f", "a\r\nβ\t\r\n", (2, 2))
        self.assertEqual(good, render("f", 2, ["β\t"]))
        self.assertEqual(source("f", (BOUNDED, 2, 2), good).rows, ("β\t",))
        for bad in (
            good[:-1],
            good + "\n",
            render("g", 2, ["x"]),
            render("f", 1, ["x"]),
            render("f", 2, ["a\u2028b"]),
            render("f", 2, ["<response clipped>"]),
            HEADER + "f:\n     2 ",
            good.replace("     2", "2"),
        ):
            self.assertIsNone(source("f", (BOUNDED, 2, 2), bad))
        self.assertIsNotNone(predict({1: "x" * 16000}, "f", 1, 1))
        self.assertIsNone(predict({1: "x" * 16001}, "f", 1, 1))

    def test_resets_and_gaps(self):
        one = view(1, 1, ["x"])
        gap = call({}, "", "think")
        bad = call(
            {"path": "f", "command": "view", "view_range": [1, 3]}, "ERROR: unavailable"
        )
        write = call({"path": "f", "command": "insert"}, "ERROR: failed")
        c, records = scored(one + gap + one + bad + one + write + one)
        self.assertEqual(list(map(len, records)), [2, 1, 1])
        self.assertEqual(records[0][1].gap, 1)
        self.assertEqual(c["finite"], 5)
        self.assertEqual(c["finite_errors"], 1)
        self.assertEqual(c["own_candidates"], 2)
        self.assertEqual(c["never_candidates"], 3)
        self.assertEqual(c["strict_candidates"], 0)
        c, records = scored(one + view(1, 1, ["x"], "other") + one)
        self.assertEqual(c["strict_candidates"], 1)
        self.assertFalse(records[0][1].gap)

    def test_unpaired_and_user(self):
        one = view(1, 1, ["x"])
        broken = view(1, 1, ["x"])
        broken[1]["tool_call_id"] = "different"
        user = [{"role": "user"}]
        c, records = scored(user + one + broken + one + user + one)
        self.assertEqual(c["finite"], 3)
        self.assertEqual(c["unpaired_tools"], 1)
        self.assertEqual([q.gap for q in records[0]], [0, 1, 1])

    def test_stale_would_mask_error(self):
        msg = view(1, 2, ["x", "y"]) + call({}, "", "shell")
        msg += call(
            {"command": "view", "path": "f", "view_range": [2, 2]}, "ERROR: gone"
        )
        c, _ = scored(msg)
        self.assertEqual((c["own_wrong"], c["strict_wrong"]), (1, 0))


class Partitions(unittest.TestCase):
    def test_same_history(self):
        pair = Source(BOUNDED, 1, ("a", "b"), None)
        a = Source(BOUNDED, 1, ("a",), None)
        b = Source(BOUNDED, 2, ("b",), None)
        trace = observed([pair, a, b, pair], [1, 0, 0])
        lo, hi, costs = bounds(trace)
        self.assertEqual((lo[6], hi[6], hi[3] - hi[2]), (0, 1, 0))
        self.assertEqual(costs, {0: (3, 3), 1: (1, 1)})
        self.assertEqual(split_all(trace)[6], 1)

    def test_conflicts(self):
        x = Source(WHOLE, 1, ("a",), True)
        y = Source(WHOLE, 1, ("a",), False)
        z = Source(TO_END, 2, ("a",), None)
        u = Source(BOUNDED, 1, ("x",), None)
        for v, reason in [(y, "terminal"), (z, "length"), (u, "row")]:
            self.assertEqual(incompatible(x, v), reason + "_conflicts")
            self.assertEqual(incompatible(v, x), reason + "_conflicts")
            with self.assertRaises(ValueError):
                bounds(observed([x, v], [0]))
            self.assertEqual(bounds(observed([x, v], [1]))[-1], {1: (0, 0)})

    def test_exhaustive_three(self):
        cases = (
            Source(BOUNDED, 1, ("a",), None),
            Source(BOUNDED, 1, ("x",), None),
            Source(BOUNDED, 2, ("",), None),
            Source(BOUNDED, 1, ("a", ""), None),
            Source(WHOLE, 1, ("a",), False),
            Source(WHOLE, 1, ("a",), True),
            Source(WHOLE, 1, ("a", ""), True),
            Source(TO_END, 2, ("",), None),
        )
        runs = 0
        for take in product(cases, repeat=3):
            for gaps in product((0, 1), repeat=2):
                t = observed(take, gaps)
                full, flush, _, n = enumerate_all(t)
                if not n:
                    with self.assertRaises(ValueError):
                        bounds(t)
                else:
                    self.assertEqual(full, bounds(t))
                    self.assertEqual(flush, split_all(t))
                runs += 1
        self.assertEqual(runs, 2048)

    def test_fractional_enumeration(self):
        options = [{(0, 0, 3, 3), (0, 0, 0, 1)}, {(0, 0, 1, 1), (0, 0, 3, 4)}]
        self.assertEqual(extremal_share(options, 2, False), [0, 4])
        self.assertEqual(extremal_share(options, 2, True), [1, 2])

    def test_latest_discards_prior_containing_interval(self):
        pair = Source(BOUNDED, 1, ("a", "b"), None)
        a = Source(BOUNDED, 1, ("a",), None)
        b = Source(BOUNDED, 2, ("b",), None)
        trace = observed([pair, a, b, pair], [1, 0, 0])
        options = [enumerate_all(trace)[2]]
        values = memory_bounds(options)
        self.assertEqual(values["latest"], [0, 1])
        self.assertEqual(values["single_minus_latest"], [0, 2])
        self.assertEqual(values["older_minus_combining"], [-1, 2])


class Versioning(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.store.bind_new("f", "one\ntwo\nthree\n")
        self.store.alias("also", "f")
        self.store.permitted.add(("p", "f"))
        self.host = Host(self.store)

    def test_overlap_and_missing_row(self):
        self.host.view("p", "f", (1, 1))
        self.host.view("p", "f", (3, 3))
        self.assertFalse(self.host.view("p", "f", (1, 3))[1])
        self.assertTrue(self.host.view("p", "f", (1, 3))[1])
        self.assertEqual(self.store.reads, 3)
        self.assertEqual(self.store.checks, 4)

    def test_stitch(self):
        self.host.view("p", "f", (1, 2))
        self.host.view("p", "f", (3, -1))
        result, hit = self.host.view("p", "f", (2, 3))
        self.assertTrue(hit)
        self.assertEqual(result, render("f", 2, ["two", "three"]))

    def test_actor_and_alias(self):
        self.host.view("p", "f")
        self.assertEqual(self.host.view("p", "also", (1, 1)), (DENIED, False))
        self.store.write("also", "abc\n")
        self.assertEqual(self.host.view("p", "f", (2, 2)), (BAD_RANGE, False))
        self.assertEqual(
            self.host.view("p", "f", (1, 1)), (render("f", 1, ["abc"]), False)
        )
        self.store.permitted.clear()
        self.assertEqual(self.host.view("p", "f", (1, 1)), (DENIED, False))

    def test_oversize_join(self):
        self.store.write("f", "a" * 9000 + "\n" + "b" * 9000)
        self.host.view("p", "f", (1, 1))
        self.host.view("p", "f", (2, 2))
        value, hit = self.host.view("p", "f", (1, 2))
        self.assertFalse(hit)
        self.assertIn("<response clipped>", value)
        self.assertFalse(self.host.view("p", "f", (2, 2))[1])


if __name__ == "__main__":
    unittest.main()
