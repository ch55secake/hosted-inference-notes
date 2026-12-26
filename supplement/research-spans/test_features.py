"""Synthetic differential tests. Only the Python standard library is needed."""

import itertools
import random
import unittest
from dataclasses import FrozenInstanceError

import codec as c
from accounting import savings
from policy import choices


def check_args(path, old, new):
    return {"path": path, "new_str": new, "command": "str_replace", "old_str": old}


def strings(k):
    for size in range(k + 1):
        yield from map("".join, itertools.product("ab", repeat=size))


def occurrences(text, needle):
    return [i for i in range(len(text)) if text.startswith(needle, i)]


def exhaustive(text, old, new):
    valid = []
    for left in range(len(old)):
        for right in range(len(old) - left):
            if left + right > len(new):
                continue
            if (
                old[:left] != new[:left]
                or old[len(old) - right :] != new[len(new) - right :]
            ):
                continue
            part = old[left : len(old) - right]
            if len(occurrences(text, part)) == 1:
                valid.append((left + right, left, right))
    return max(valid)[1:]


class TextControlTests(unittest.TestCase):
    def test_differential(self):
        n = 0
        for text in strings(5):
            possible = {
                text[i:j] for i in range(len(text)) for j in range(i + 1, len(text) + 1)
            }
            for old in possible:
                if len(occurrences(text, old)) != 1:
                    continue
                for new in strings(4):
                    observed = c.shortest(text, old, new)
                    self.assertEqual(observed, exhaustive(text, old, new))
                    a, b = observed
                    self.assertEqual(
                        text.replace(old, new),
                        text.replace(c.slice_core(old, a, b), c.slice_core(new, a, b)),
                    )
                    n += 1
        self.assertGreater(n, 10000)

    def test_overlaps(self):
        self.assertEqual(c.unique("aaaa", "aaa"), -1)
        self.assertEqual(c.unique("aaaa", ""), -1)
        with self.assertRaises(ValueError):
            c.shortest("abababa", "ababa", "abbba")

    def test_delete(self):
        self.assertEqual(c.shortest("aa\nabc", "abc", ""), (0, 0))

    def test_equal_strings_tie(self):
        self.assertEqual(c.shortest("xyz", "xyz", "xyz"), (2, 0))

    def test_edge_contraction(self):
        self.assertEqual(c.shortest("dog\nfoo\nhog", "dog", "dig"), (0, 1))


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.snap = c.Snapshot("α/a", "é\r\nλ\r🐶x\ny\r\n".encode())

    def test_offset(self):
        s = self.snap
        self.assertEqual(s.text, "é\nλ\n🐶x\ny\n")
        self.assertEqual(
            [s.offset(i) for i in range(10)], [0, 2, 4, 6, 7, 11, 12, 13, 14, 16]
        )
        for a in range(len(s.text)):
            for b in range(a + 1, len(s.text) + 1):
                val = s.text[a:b]
                if len(occurrences(s.text, val)) == 1:
                    self.assertEqual(s.resolve(s.offset(a), s.offset(b)), val)

    def test_reject_bad_endpoints(self):
        for a, b in (
            (0, 1),
            (1, 4),
            (2, 3),
            (3, 6),
            (0, 17),
            (True, 4),
            (-1, 0),
            (2, 2),
            (5, 4),
        ):
            with self.assertRaises(ValueError):
                self.snap.resolve(a, b)

    def test_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            self.snap.path = "other"
        with self.assertRaises(ValueError):
            c.Snapshot("a", bytearray(b"x"))

    def test_reject_old_after_unseen_change(self):
        s = self.snap
        args = check_args(s.path, "é\nλ", "é\nΩ")
        data, _, _ = c.prepare(s, None, args)
        for name in c.BOUND:
            for bad in (
                None,
                c.Snapshot("other", s.raw),
                c.Snapshot(s.path, s.raw + b"!"),
                c.Snapshot(s.path, s.text.encode()),
            ):
                with self.assertRaises(ValueError):
                    c.unpack(data[name], bad)

    def test_reject_self_consistent_raw_range_wrong_path(self):
        s = self.snap
        record = c.packet("", check_args("other", [s.key, 0, 6], "x"))
        with self.assertRaises(ValueError):
            c.unpack(record, s)

    def test_unbound_requires_explicit_permission(self):
        s = self.snap
        data, _, _ = c.prepare(s, "", check_args(s.path, "é", "è"))
        for name in c.DIAGNOSTIC:
            with self.assertRaises(ValueError):
                c.unpack(data[name], s)
            self.assertEqual(
                c.unpack(data[name], s, allow_unbound=True)[1]["old_str"], "é"
            )

    def test_blob_requires_exact_bytes_and_binding(self):
        s = self.snap
        data, _, _ = c.prepare(s, "", check_args(s.path, "é", "è"))
        for name in c.BLOB:
            for wrong in (None, s.raw, "è".encode(), b"", b"e\xcc\x81"):
                with self.assertRaises(ValueError):
                    c.unpack(data[name], s, old_blob=wrong)

    def test_raw_shortening_can_fail(self):
        s = c.Snapshot("x", b"abc\r\nZ")
        old, new = "abc\nZ", "abc\nQ"
        _, short, counts = c.prepare(s, "", check_args(s.path, old, new))
        self.assertEqual(counts, (4, 0))
        a, b = short["old_str"], short["new_str"]
        self.assertEqual(s.text.replace(old, new), s.text.replace(a, b))
        self.assertNotEqual(s.mapped_result(old, new), s.mapped_result(a, b))

    def test_raw_and_normalized_independent(self):
        s = self.snap
        self.assertEqual(s.mapped_result("λ\n🐶x", "Q"), "é\r\nQ\ny\r\n".encode())


class PacketTests(unittest.TestCase):
    def test_round_trip(self):
        for old, new in (
            ("☁️\nx\r", "☁️\ny"),
            ("λa\nx\ny", "λq\nx\nz"),
            ("a", ""),
            ("á", "a\u0301"),
            ("a", "a"),
            ("abc", "cba"),
            ("<|im_end|>", "</tool_call> λ"),
            ("a\n", "a\nb\n"),
        ):
            old = c.lf(old)
            s = c.Snapshot("/🚀", ("▶" + old + "◀").encode())
            args = check_args(s.path, old, new)
            args["extra"] = {"preserved": ["", None, 1, False]}
            prose = "  <|im_start|> hi\n "
            data, _, _ = c.prepare(s, prose, args)
            for name, packet in data.items():
                self.assertTrue(packet.isascii())
                self.assertEqual(packet.count("<"), 2)
                restored = c.unpack(
                    packet,
                    s if name in c.BOUND + c.DIAGNOSTIC else None,
                    old_blob=old.encode() if name in c.BLOB else None,
                    allow_unbound=name in c.DIAGNOSTIC,
                )
                self.assertEqual(restored, (prose, args))
                self.assertEqual(list(restored[1]), list(args))

    def test_multiline_runs(self):
        old, new = "λ\na\nb\nc\n🐶", "λ\nz\nb\nq\n🐶"
        script = c.copy_runs(old, new)
        self.assertEqual(len(script["runs"]), 5)
        self.assertEqual(c.restore_runs(old, script), new)

    def test_splice_uses_bytes(self):
        plan = c.splice("λABC🐶", "λQ🐶")
        self.assertEqual(plan, [2, 4, "Q"])
        self.assertEqual(c.restore_splice("λABC🐶", plan), "λQ🐶")

    def test_invalid_splice(self):
        for plan in (
            [1, 0, "x"],
            [0, 1, "x"],
            [2, 2, "x"],
            [True, 0, ""],
            [0, -1, ""],
            [2, 0, 0],
        ):
            with self.assertRaises(ValueError):
                c.restore_splice("λ", plan)

    def test_invalid_runs(self):
        for runs in ([[1, 2]], [[0, -1]], [[0, 0]], [[0, 2], [0, 2]], [[0, 3]], [True]):
            with self.assertRaises(ValueError):
                c.restore_runs("λ", {"runs": runs})

    def test_nonunique_quote(self):
        with self.assertRaises(ValueError):
            c.expand_quote("abcabc", [None, 0, 0, "abc"], "x")

    def test_tie_choice(self):
        entries = [[1, 1, 1, 1, 1, 1] for _ in c.ALL]
        picks = choices(entries, 0)
        self.assertEqual(picks["range"], "span")
        self.assertEqual(picks["free"], "native")
        self.assertEqual(picks["menu"], "native")
        self.assertEqual(choices(entries, 1)["safe_short"], "native")


def observed(turns, schedule, changed):
    """Build complete synthetic token streams without using the formulas."""
    previous = []
    total = 0
    for k, (prelude, header, output, _) in enumerate(turns):
        prompt = []
        for j, (p, h, o, alt) in enumerate(turns[:k]):
            edited = changed and (schedule != "late10" or j + 1 < k)
            prompt.extend(p + h + (alt if edited else o) + ["LF"])
        prompt.extend(prelude + header)
        same = next(
            (
                i
                for i in range(min(len(prompt), len(previous)))
                if prompt[i] != previous[i]
            ),
            min(len(prompt), len(previous)),
        )
        total += 10 * (len(prompt) - same) + same + 40 * len(output)
        previous = prompt + output if schedule == "generated10" else prompt
    return total


class ScheduleTests(unittest.TestCase):
    def test_differential_prefix_cost(self):
        rng = random.Random(123)
        for _ in range(250):
            n = rng.randrange(1, 16)
            turns = []
            for i in range(n):
                p = [("pre", i)] * rng.randrange(1, 20)
                h = ["header"] * 3
                out = [("actual", i)] * rng.randrange(1, 25)
                old = rng.randrange(len(out) + 1)
                alt = (
                    out
                    if old == len(out)
                    else out[:old] + [("alt", i)] * rng.randrange(1, 28)
                )
                turns.append((p, h, out, alt))
            for schedule in ("warm10", "generated10", "late10"):
                measured = observed(turns, schedule, False) - observed(
                    turns, schedule, True
                )
                expected = 0
                for i, (_, h, out, alt) in enumerate(turns):
                    d = len(out) - len(alt)
                    lost = len(out) - c.common(out, alt)
                    prelude = len(turns[i + 1][0]) if i + 1 < n else 0
                    expected += savings(n - 1 - i, prelude, len(h), d, lost)[schedule]
                self.assertEqual(expected, measured)

    def test_single_consumer(self):
        effect = savings(1, 80, 3, 20, 70)
        self.assertEqual(effect["warm10"], 200)
        self.assertEqual(effect["generated10"], -430)
        self.assertEqual(effect["late10"], 0)


if __name__ == "__main__":
    unittest.main()
