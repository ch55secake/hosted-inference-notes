"""Offline independent framing and state tests. Only the native trials require a build."""

import importlib.util
import random
import sys
import unittest

import gutter
from duplex import (
    Peer,
    Receiver,
    Sender,
    chunks,
    exchange,
    frame,
    header,
    payload,
    unpack,
)

KINDS = ("deflate", "zstd") if sys.version_info >= (3, 14) else ("deflate",)


def lines(i, n, data=b"foo"):
    return b"".join(b"%6d\t" % j + data + b"\n" for j in range(i, i + n))


class Framing(unittest.TestCase):
    def test_lengths_and_states(self):
        for msg in (b"", b"a", b"\0", b"this is plain text"):
            for a, b in ((False, False), (True, False), (True, True)):
                encoded = header(frame(msg), a, b)
                packet, again, last = unpack(encoded)
                self.assertEqual((a, b), (again, last))
                self.assertEqual(msg, payload(packet))
                self.assertEqual(len(encoded), len(msg) + 4)
                with self.assertRaises(ValueError):
                    unpack(encoded + b"x")
        with self.assertRaises(ValueError):
            header(frame(b""), False, True)
        with self.assertRaises(ValueError):
            payload(b"\0")

    def test_reconstruct(self):
        seq = [(b"one", b"ok then"), (b"\0text\0", b"a" * 4800), (b"z", b"x")]
        for k in KINDS:
            for width in (0, 129):
                records = list(chunks(seq, width))
                for policy in ("split", "joint", "raw", "fresh"):
                    sizes = list(exchange(records, policy, k))
                    self.assertEqual(len(sizes), len(records))
                    self.assertTrue(all(x >= 4 for x in sizes))

    def test_independent_endpoint(self):
        rng = random.Random(221740)
        for kind in KINDS:
            a, b = Peer(kind), Peer(kind)
            writer = Sender(kind)
            for i in range(60):
                body = rng.randbytes(2000) if i % 2 else (b"x\n" * 5000)
                packet = a.send(body)
                self.assertEqual(packet, writer.emit(body))
                self.assertEqual(body, b.receive(packet))
                if i % 3:
                    a, b = b, a

    def test_final(self):
        for k in KINDS:
            with self.assertRaises(ValueError):
                list(exchange([(1, b"foo", False, False)], "joint", k))
            with self.assertRaises(ValueError):
                list(exchange([(0, b"x", True, False)], "joint", k))
            writer, reader = Sender(k), Receiver(k)
            block = writer.emit(b"foo", True)
            self.assertEqual(b"foo", reader.accept(block, True))
            with self.assertRaises(ValueError):
                writer.emit(b"a")
            with self.assertRaises(ValueError):
                reader.accept(block, True)


class Numbered(unittest.TestCase):
    @staticmethod
    def samples():
        for base in (1, 8, 98, 99999, 999998, 9999999, 99999999, 999999996):
            for n in (3, 4, 7):
                for text in (b"", b"\xc3\xa9\t ", b"\0\r", b"    20\tfoo"):
                    for tail in (b"", b"x", b"\0", lines(50, 4), lines(4, 5)[:-1]):
                        yield b"start\n" + lines(base, n, text) + tail
        for fragment in (
            b"",
            b"0",
            b" 1",
            b"    01",
            b"     +",
            b"     1",
            b"1234567890",
            b"999999999",
            b"       1",
        ):
            yield (fragment + b"\t\n") * 5 + lines(1, 6)
        yield lines(1, 12) + lines(7, 11)
        yield lines(3, 1000, b"d" * 3000)

    def test_run(self):
        for raw in self.samples():
            self.assertEqual(gutter.unpack(gutter.pack(raw)), raw)
        self.assertEqual(gutter.pack(lines(6, 3))[0], 0)
        self.assertEqual(gutter.pack(lines(6, 4))[0], 1)
        self.assertEqual(gutter.pack(lines(6, 4))[:13], gutter.HEAD.pack(1, 0, 6, 4))
        self.assertEqual(
            gutter.pack(b"x\n" + lines(8, 4) + lines(3, 4))[:13],
            gutter.HEAD.pack(1, 2, 8, 4),
        )

    def test_bad(self):
        for raw in (
            b"",
            b"\0",
            b"\1",
            b"\2foo",
            gutter.HEAD.pack(1, 0, 0, 4) + b"\n" * 4,
            gutter.HEAD.pack(1, 0, 1, 5) + b"\n" * 4,
            gutter.HEAD.pack(1, 1, 1, 4) + b"a" + b"\n" * 4,
            gutter.HEAD.pack(1, 0, 1, 4) + b"abcdef",
        ):
            with self.assertRaises(ValueError):
                gutter.unpack(raw)

    @unittest.skipUnless(
        importlib.util.find_spec("gutter_native"), "optional native version"
    )
    def test_native(self):
        import gutter_native as native

        for raw in self.samples():
            packed = native.pack(raw)
            self.assertEqual(packed, gutter.pack(raw))
            self.assertEqual(native.unpack(packed), raw)
        rng = random.Random(19)
        for _ in range(12000):
            n = rng.randint(1, 15)
            start = rng.randint(1, 999999999)
            raw = rng.randbytes(n) + b"\n" + lines(start, n, rng.randbytes(n))
            self.assertEqual(native.pack(raw), gutter.pack(raw))
            self.assertEqual(native.unpack(native.pack(raw)), raw)
            body = bytearray(native.pack(raw))
            body[rng.randrange(len(body))] ^= rng.randint(1, 255)
            damaged = bytes(body)
            try:
                expected = gutter.unpack(damaged)
            except ValueError:
                with self.assertRaises(ValueError):
                    native.unpack(damaged)
            else:
                self.assertEqual(native.unpack(damaged), expected)


if __name__ == "__main__":
    unittest.main()
