"""Synthetic cases only, with independent construction of archived responses."""

import json
import unittest
from copy import deepcopy
from itertools import product

from audit import charge, process
from score import metrics, paired
from vectors import CAP, POLICIES, Read, decode, dispatch, groups, serve, wire

FILES = {"/a": "alpha\nbeta\ngamma\n", "/b": "é\tfoo\n🙂\nrows  ", "/c": "other"}


def get(group, shared=True):
    return serve(group, lambda r: r.path in FILES, FILES.__getitem__, shared)


def fake(step, requests):
    calls = []
    replies = []
    for op in requests:
        params = {"file_path": op.path}
        if op.offset is not None:
            params["offset"] = op.offset
        if op.limit is not None:
            params["limit"] = op.limit
        calls.append(
            {"function_name": "Read", "arguments": params, "tool_call_id": op.key}
        )
        rows = FILES[op.path].split("\n")
        selected = rows[op.start - 1 : op.start + op.count - 1]
        content = "\n".join(
            str(j + op.start) + "\t" + x for j, x in enumerate(selected)
        )
        raw = {"type": "tool_result", "content": content, "tool_use_id": op.key}
        details = {
            "type": "text",
            "file": {
                "filePath": op.path,
                "content": "\n".join(selected),
                "numLines": len(selected),
                "startLine": op.start,
                "totalLines": len(rows),
            },
        }
        meta = {"raw_tool_result": raw, "tool_use_result": details}
        recorded = (
            content.strip()
            + "\n\n[metadata] "
            + json.dumps(details, ensure_ascii=False)
        )
        replies.append(
            {
                "source_call_id": op.key,
                "content": recorded,
                "extra": {"tool_result_metadata": meta},
            }
        )
    return {
        "source": "agent",
        "timestamp": f"2026-12-26T12:00:0{step}Z",
        "llm_call_count": 1,
        "tool_calls": calls,
        "observation": {"results": replies},
    }


def readings():
    return [
        Read("a", "/a"),
        Read("b", "/a", 1, 2),
        Read("c", "/b"),
        Read("d", "/a", 2, 2),
        Read("e", "/b"),
    ]


class GroupTests(unittest.TestCase):
    def test_path_and_parameters(self):
        for name in (
            "/",
            "relative",
            "//server",
            "/a//b",
            "/a/",
            "/a/./b",
            "/a/../b",
            "/a.pdf",
            "/a.PnG",
            "/a\x00",
            "/a\n",
        ):
            with self.assertRaises(ValueError):
                Read("k", name)
        for pos, n in ((False, 2), (0, 2), (1, True), (-1, 2), (1, 2001)):
            with self.assertRaises(ValueError):
                Read("k", "/a", pos, n)

    def test_partition(self):
        req = readings()
        for policy, want in zip(POLICIES, (5, 4, 3, 2, 1, 1), strict=True):
            self.assertEqual(len(groups(req, policy)), want)
        for width in (1, 2, 3, 4):
            self.assertEqual(
                [r.key for g in groups(req, width=width) for r in g],
                [r.key for r in req],
            )
            for p in POLICIES:
                self.assertTrue(all(len(g) <= width for g in groups(req, p, width)))
        with self.assertRaises(ValueError):
            groups(req + req)
        with self.assertRaises(ValueError):
            groups(req, width=0)

    def test_round_trip(self):
        for spec in product(range(4), repeat=4):
            forms = [("/a", None, None), ("/a", 1, 2), ("/b", None, None), ("/a", 2, 3)]
            req = [Read(str(i), *forms[v]) for i, v in enumerate(spec)]
            expected = fake(0, req)["observation"]["results"]
            for policy in POLICIES:
                actual = dispatch(req, get, policy=policy)
                for (content, metadata, raw), obs in zip(actual, expected, strict=True):
                    self.assertEqual(content, obs["content"])
                    q = obs["extra"]["tool_result_metadata"]
                    self.assertEqual(metadata, q["tool_use_result"])
                    self.assertEqual(raw, q["raw_tool_result"])

    def test_authorizations(self):
        checked = []
        loaded = []

        def check(r):
            checked.append(r.key)
            return r.key != "e"

        def load(path):
            loaded.append(path)
            return FILES[path]

        with self.assertRaises(PermissionError):
            serve(readings(), check, load)
        self.assertEqual(checked, list("abcde"))
        self.assertEqual(loaded, [])
        serve(readings(), lambda _: True, load, shared=True)
        self.assertEqual(loaded, ["/a", "/b"])
        loaded.clear()
        serve(readings(), lambda _: True, load, shared=False)
        self.assertEqual(loaded, ["/a", "/a", "/b", "/a"])

    def test_conflict(self):
        req = [Read("a", "/a", 1, 2), Read("b", "/a", 2, 1)]
        baseline = get(req)
        self.assertEqual(decode(req, baseline), decode(req, wire(baseline)))
        for data in (
            baseline[::-1],
            baseline[:1],
            baseline + baseline,
            [*baseline[:1], ["b", 4, "bad"]],
            [*baseline[:1], ["b", 5, "beta"]],
            [*baseline[:1], ["b", 4, "beta\n"]],
        ):
            with self.assertRaises(ValueError):
                decode(req, data)

    def test_range_and_limits(self):
        with self.assertRaises(ValueError):
            get([Read("x", "/a", 10)])
        group = [Read("x", "/a")]
        for invalid in ("\x00", "\r", "a\r\nb", "x" * CAP):
            with self.assertRaises(ValueError):
                serve(group, lambda _: True, lambda _, x=invalid: x)
        with self.assertRaises(ValueError):
            decode(group, b"0" * (CAP + 1))
        partial = serve(group, lambda _: True, lambda _: "a\n" * 2010)
        self.assertEqual(len(decode(group, partial)["x"][1].split("\n")), 2000)
        with self.assertRaises(ValueError):
            decode(group, partial, whole_only=True)

    def test_end_of_file(self):
        r = Read("x", "/a", 3, 500)
        self.assertEqual(get([r]), [["x", 4, "gamma\n"]])
        self.assertEqual(dispatch([r], get)[0][2]["content"], "3\tgamma\n4\t")


class ArchiveTests(unittest.TestCase):
    def test_full(self):
        c = process([fake(1, readings())])
        self.assertEqual(c["candidate"], 5)
        self.assertEqual(c[8, "whole", "saved"], 2)
        self.assertEqual(c[8, "shared", "saved"], 4)
        self.assertEqual(c[8, "shared", "load_saved"], 3)
        self.assertEqual(c[8, "path", "saved"], 3)
        metrics([c], 8)

    def test_failure_cost(self):
        req = readings()[:3]
        q = fake(1, req)
        r = q["observation"]["results"]
        for index in range(3):
            fault = deepcopy(r)
            fault[index]["content"] += "!"
            c = charge([req], {a["source_call_id"]: a for a in fault}, "shared")
            self.assertEqual(c["saved"], -1)
            self.assertEqual(c["load_saved"], -2)
            self.assertEqual(c["fallback"], 3)
        for key in ("raw_tool_result", "tool_use_result"):
            fault = deepcopy(q)
            fault["observation"]["results"][0]["extra"]["tool_result_metadata"].pop(key)
            self.assertEqual(process([fault])[8, "shared", "saved"], -1)

    def test_ambiguous(self):
        q = fake(0, readings())
        q["observation"]["results"] *= 2
        self.assertEqual(process([q])[8, "shared", "rejected"], 1)
        q = fake(0, readings())
        q["tool_calls"][1]["arguments"]["extra"] = True
        self.assertEqual(process([q])["candidate"], 0)
        q = fake(0, readings())
        q["tool_calls"][1]["function_name"] = "other"
        self.assertEqual(process([q])["mixed"], 4)

    def test_clock(self):
        a = fake(2, readings())
        b = fake(1, readings())
        self.assertEqual(process([a, b])["guard"], 10)
        b["extra"] = {"is_sidechain": True}
        self.assertEqual(process([b, a])["guard"], 10)

    def test_undefined(self):
        q = paired([process([])], 8)
        for field in q.values():
            self.assertEqual(field["undefined"], 10000)
            self.assertIsNone(field["interval_pct"])

    def test_negative(self):
        a = fake(1, readings())
        a["observation"]["results"][1]["source_call_id"] = "bad"
        c = process([a])
        self.assertEqual(metrics([c], 8)["shared"]["dispatches"], 6)
        d = paired([c, c], 8)["beyond_whole"]
        self.assertEqual(d["per_100_Read"], -60)
        self.assertEqual(d["interval_pct"], [-60, -60])


if __name__ == "__main__":
    unittest.main()
