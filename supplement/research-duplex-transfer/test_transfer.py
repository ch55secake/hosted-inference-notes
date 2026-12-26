"""Synthetic extraction, reversible transport, causality and aggregation checks."""

import copy
import json
import random
import unittest
from unittest.mock import patch

import extract
import replay
import report

try:
    from compression import zstd
except ImportError:
    zstd = None


def call(name="execute_bash", args='{"command":"echo"}', uid="a"):
    return {
        "function": {"name": name, "arguments": args},
        "type": "function",
        "id": uid,
    }


def request(*calls):
    return {
        "role": "assistant",
        "content": "private prose",
        "reasoning_content": "omitted",
        "tool_calls": list(calls),
    }


def receipt(content="Error: test\n"):
    return {"role": "tool", "content": content}


class ParseTests(unittest.TestCase):
    def parse(self, messages, h=0):
        metrics, pairs = extract.extract(messages, h)
        independent = list(extract.reverse_index(messages, h))
        self.assertEqual(
            independent, [(k, x.encode(), y.encode()) for k, x, y in pairs]
        )
        return metrics, pairs

    def test_text_and_order(self):
        arg = '  { "command" : "str_replace", "new": "☀" } \n'
        observed = "  missing ü\r\n\n"
        messages = [
            {"role": "system", "content": "skip"},
            request(call("str_replace_editor", arg)),
            receipt(observed),
            request(call()),
            receipt(),
            request(call("str_replace_editor", "{}")),
            receipt(" "),
        ]
        metrics, pairs = self.parse(messages)
        self.assertEqual(metrics, [3, 3, 3, 0, 0, 0])
        self.assertEqual(
            pairs,
            [
                (1, "str_replace_editor\n" + arg, observed),
                (0, 'execute_bash\n{"command":"echo"}', "Error: test\n"),
                (2, "str_replace_editor\n{}", " "),
            ],
        )
        other = copy.deepcopy(messages)
        for m in other:
            if m["role"] == "assistant":
                m.update(content=None, reasoning_content="future answer")
                m["tool_calls"][0]["id"] = "different"
        self.assertEqual(self.parse(messages), self.parse(other))

    def test_observation_boundaries(self):
        controls = [request(call(n)) for n in ("think", "finish", "submit", "bash")]
        messages = [
            receipt(),
            request(call(), call("submit")),
            receipt(),
            receipt(),
            request(call()),
            receipt(),
            receipt(),
            request(call()),
            *controls,
            request(call()),
        ]
        self.assertEqual(self.parse(messages), ([8, 9, 5, 1, 3, 0], []))
        self.assertEqual(self.parse([request(call("bash")), receipt()], 1)[1][0][0], 0)

    def test_malformed(self):
        for args in ("", None, 3, {}, '{"x": NaN}', "[]", "null", "not JSON"):
            self.assertEqual(
                self.parse([request(call(args=args)), receipt()]),
                ([1, 1, 1, 0, 0, 1], []),
            )
        for uid in ("", None, 42):
            self.assertEqual(self.parse([request(call(uid=uid)), receipt()])[1], [])
        for text in ("", None, 0):
            self.assertEqual(self.parse([request(call()), receipt(text)])[1], [])
        broken = call()
        broken["type"] = "other"
        self.assertEqual(self.parse([request(broken), receipt()])[1], [])

    def test_fuzz_receipts(self):
        rng = random.Random(13294)
        items = [
            receipt(),
            receipt(None),
            request(),
            request(call()),
            request(call("bash")),
            request(call("str_replace_editor")),
            request(call("submit")),
            request(call(), call()),
            {"role": "user"},
        ]
        for _ in range(2000):
            self.parse(
                [rng.choice(items) for _ in range(rng.randrange(32))], rng.randrange(2)
            )


class TransportTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(replay.replay([[]]), [0, 0, 0] + [[0] * 8] * 5)

    def test_packet_prefix_and_reset(self):
        # Capture actual transmitted bytes at unpack(), not just their lengths.
        original = replay.duplex.unpack

        def transmit(kind, policy, items):
            packets = []

            def capture(wire):
                packets.append(wire)
                return original(wire)

            with patch.object(replay.duplex, "unpack", capture):
                charged, _ = replay.charge(items, [0] * len(items), policy, kind)
            self.assertEqual(sum(charged), sum(map(len, packets)))
            return packets

        a = [
            (b"request", b"reply" * 5000),
            (b"reply" * 60, b"again"),
            (b"last", b"observation"),
        ]
        for policy, kind in replay.ARMS:
            if policy != "raw" and kind == "zstd" and not zstd:
                continue
            packets = transmit(kind, policy, a)
            for i in range(6):
                b = copy.deepcopy(a)
                j, d = divmod(i, 2)
                b[j] = (b"new", a[j][1]) if not d else (a[j][0], b"new")
                changed = transmit(kind, policy, b)
                self.assertEqual(packets[:i], changed[:i])
                self.assertNotEqual(packets[i], changed[i])
            shorter = transmit(kind, policy, a[:2])
            self.assertEqual(shorter[:4], packets[:4])
            self.assertEqual(transmit(kind, policy, a), packets)

    def test_prefetch_guard(self):
        def faulty(records, *args):
            records = list(records)
            yield from (5 for _ in records)

        with (
            patch.object(replay.duplex, "exchange", faulty),
            self.assertRaises(AssertionError),
        ):
            replay.charge([(b"x", b"y")], [0], "raw", "zstd")

    @unittest.skipUnless(
        zstd, "Zstandard package in the Python standard library required"
    )
    def test_real_policy_layout(self):
        record = [
            0,
            0,
            0,
            0,
            1,
            3,
            3,
            3,
            0,
            0,
            0,
            [(2, "x", "y"), (0, "α", "b"), (1, "ñ", "abc")],
        ]
        row = report.Row(*replay.replay(record))
        row.validate()
        self.assertEqual(row.raw, [6, 5, 6, 7, 5, 5, 5, 5])
        self.assertEqual(report.summarize([row])["unframed"], [5, 5])


class ReportTests(unittest.TestCase):
    def test_cluster_weights(self):
        mix = []
        for i, (repo, x, y) in enumerate(
            ((12, 100, 25), (12, 200, 125), (2, 100, 200))
        ):

            def arm(n):
                return [n - 15, 5, 0, 0, 0, 0, 5, 5]

            row = report.Row(
                0,
                i,
                repo,
                i,
                1,
                1,
                1,
                1,
                0,
                0,
                0,
                1,
                0,
                0,
                arm(200),
                arm(x),
                arm(y),
                arm(y),
                arm(x),
            )
            row.validate()
            mix.append(row)
        # Treat the first two episodes as a single group with 50% joint savings.
        self.assertEqual(report.summarize(mix)["zstd"]["reduction_pct"], 12.5)
        self.assertEqual(report.bootstrap(mix, draws=400)["zstd"], [-100, 50])
        self.assertEqual(
            report.bootstrap(mix, draws=400),
            report.bootstrap(list(reversed(mix)), draws=400),
        )

    def test_full_ledger(self):
        path = report.HERE / "ledger.jsonl"
        if not path.exists():
            self.skipTest("generate ledger.jsonl first")
        rows = report.load(path)
        self.assertEqual(len(rows), 5000)
        summary = report.HERE / "summary.json"
        if summary.exists():
            expected = json.loads(summary.read_text())
            for h, label in enumerate(report.HARNESS):
                actual = report.summarize([r for r in rows if r.cohort == h])
                self.assertEqual(actual, expected[label]["full"])


if __name__ == "__main__":
    unittest.main()
