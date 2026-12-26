"""Adversarial formatting, escaped fallback and delivery checks for the follow-up."""

import random
import struct
import unittest
from unittest.mock import patch

import fold
import fold_report
import replay
import report

try:
    from compression import zstd
except ImportError:
    zstd = None


def numbered(start, count, body=b"line"):
    return b"".join(b"%6d\t" % (start + i) + body + b"\n" for i in range(count))


class FoldTests(unittest.TestCase):
    def check(self, data, expected):
        reference, removed = fold.independent(data)
        self.assertEqual(removed, expected)
        self.assertEqual(reference, fold.gutter.pack(data))
        self.assertEqual(fold.gutter.unpack(reference), data)
        return reference

    def test_exact_threshold_and_lf(self):
        for n in (1, 2, 3):
            raw = numbered(6, n)
            self.assertEqual(self.check(raw, 0), b"\0" + raw)
        raw = numbered(1, 4)
        self.assertEqual(
            self.check(raw, 4), struct.pack(">BIII", 1, 0, 1, 4) + b"line\n" * 4
        )
        self.check(raw[:-1], 0)
        self.check(numbered(1, 5)[:-1], 4)
        self.check(b"other\n" + numbered(999997, 6, b"\t\t\r") + b"last", 6)
        self.check(numbered(999999996, 5, b""), 4)
        self.check(numbered(0, 5, b""), 4)

    def test_tie_break_and_bad_padding(self):
        a = numbered(200, 5)
        b = numbered(2, 5)
        data = self.check(a + b, 5)
        self.assertEqual(struct.unpack_from(">BIII", data), (1, 0, 200, 5))
        data = self.check(a + b + numbered(7, 1), 6)
        self.assertEqual(struct.unpack_from(">BIII", data), (1, len(a), 2, 6))
        for bad in (b"   001", b"+00001", b"   1", b"      1", b"     0"):
            self.check(bad + b"\tbad\n" + numbered(2, 3), 0)

    def test_fragment_arrays(self):
        rng = random.Random(501)
        for _ in range(500):
            chunks = []
            for _ in range(rng.randrange(1, 12)):
                start = rng.choice((1, 999997, 999999992, rng.randrange(1, 1000000)))
                body = rng.randbytes(rng.randrange(1, 16)).replace(b"\n", b".")
                chunks.append(numbered(start, rng.randrange(1, 13), body))
                chunks.append(rng.randbytes(rng.randrange(8)))
            source = b"".join(chunks)
            encoded, n = fold.independent(source)
            self.assertEqual(encoded, fold.gutter.pack(source))
            self.assertEqual(bool(n), bool(encoded[0]))
            self.assertEqual(fold.gutter.unpack(encoded), source)

    def test_reject_incorrect_inverse(self):
        data = [(0, b"request", b"original")]
        with (
            patch.object(fold.gutter, "unpack", return_value=b"wrong"),
            self.assertRaises(AssertionError),
        ):
            fold.measure(data, [b"\0original"], "raw", 3, True)

    @unittest.skipUnless(zstd, "Zstandard support required")
    def test_fold_prefix(self):
        unpack = replay.duplex.unpack

        def transmit(last, arm):
            packets = []

            def capture(block):
                packets.append(block)
                return unpack(block)

            triples = [(1, b"request", numbered(213, 20)), (2, b"later", last)]
            encoded = [fold.gutter.pack(y) for _, _, y in triples]
            with patch.object(replay.duplex, "unpack", capture):
                paid = fold.measure(triples, encoded, *arm)
            self.assertEqual(sum(paid), sum(map(len, packets)))
            return packets

        for arm in fold.EXTENSION:
            a = transmit(numbered(1000, 200), arm)
            b = transmit(b"error", arm)
            self.assertEqual(a[:3], b[:3])
            self.assertNotEqual(a[3], b[3])

    @unittest.skipUnless(zstd, "Zstandard support required")
    def test_real_policies(self):
        row = [
            0,
            1,
            2,
            3,
            1,
            2,
            2,
            2,
            0,
            0,
            0,
            [(1, "α", "☃"), (2, "x", numbered(6, 5).decode())],
        ]
        expected = report.Row(*replay.replay(row))
        extra = fold_report.Extra(*fold.followup(row, expected))
        extra.validate(expected)
        self.assertEqual(extra.runs, [0, 0, 1])
        self.assertEqual(extra.lines, [0, 0, 5])
        result = fold_report.summary([(expected, extra)])
        self.assertEqual(result["fold_raw_vs_raw"]["saved"], 5 * 7 - 13 - 1)


if __name__ == "__main__":
    unittest.main()
