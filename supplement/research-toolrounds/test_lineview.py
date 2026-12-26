"""Offline tests for numbering, address lookup, insertion and safe EOF bounds."""

import itertools
import random
import unittest

from lineview import LIMIT, NOTICE_LENGTH, bounded, lines, read_range, show


def numbered(body):
    good = {}
    for entry in lines(body):
        label, row = entry.split("\t", 1)
        if label != "...":
            addr = int(label)
            if addr in good:
                raise AssertionError("duplicate numeric label")
            good[addr] = row
    return good


def legacy(text, start=1, limit=LIMIT, notice="!" * NOTICE_LENGTH):
    """Independent emulation of a middle cut followed by dense numbering."""
    if len(text) > limit:
        keep = limit - len(notice)
        text = text[: (keep + 1) // 2] + notice + text[-(keep // 2) :]
    return "".join(f"{i:6}\t{x}\n" for i, x in enumerate(lines(text), start))


class LineViewTest(unittest.TestCase):
    def test_clipped_tail_address_is_valid_but_wrong(self):
        text = "".join(f"line {i:05d}\n" for i in range(1, 3001))
        old = numbered(legacy(text))
        new = numbered(show(text))
        row = "line 02900"
        old_index = next(k for k, v in old.items() if v == row)
        self.assertTrue(1 <= old_index <= 3000)
        self.assertNotEqual(old_index, 2900)
        self.assertNotEqual(lines(text)[old_index - 1], row)
        self.assertEqual(new[2900], row)
        source = lines(text)
        source.insert(2900, "marker")
        self.assertEqual(source[2899:2901], [row, "marker"])

    def test_no_truncation(self):
        for text in (
            "",
            "alpha",
            "\n",
            "alpha\n",
            "a\n\n",
            "a\tb",
            "\f\u2028",
            "a" * LIMIT,
        ):
            self.assertEqual(show(text, start=31), legacy(text, start=31))

    def test_all_cut_positions_in_short_snapshots(self):
        # Vary every possible prefix/suffix alignment for short rows. Middle
        # padding forces clipping without using an artificially short notice.
        for bits in itertools.product(("a", "\n"), repeat=8):
            content = "".join(bits)
            for missing in ("\n" * 123, "z" * 128, "abc\n\n" * 46):
                text = content + missing + content
                for n in range(2, 13):
                    start = 37
                    limit = 100 + n
                    rendered = show(text, start, limit, notice_len=100)
                    truth = lines(text)
                    for i, value in numbered(rendered).items():
                        self.assertEqual(truth[i - start], value)
                    self.assertEqual(rendered.count("...\t"), 1)

    def test_random_visible_bytes_and_giant_lines(self):
        r = random.Random(251226)
        for i in range(150):
            text = "".join(r.choices("a\t€\n\u2028🦋3", k=18_000 + i))
            first = r.choice((1, 12, 10**6))
            truth = lines(text)
            for compact in (False, True):
                body = show(text, first, compact=compact)
                for addr, value in numbered(body).items():
                    self.assertEqual(truth[addr - first], value)
        self.assertEqual(numbered(show("x" * 18000)), {})
        self.assertEqual(numbered(show("x\n" + "a" * 18000 + "\ny")), {1: "x", 3: "y"})

    def test_fit(self):
        source = "many short lines\n" * 3000
        old = legacy(source)
        fixed, limit = bounded(source, 1, len(old), len(old), len)
        self.assertEqual(limit, LIMIT)
        self.assertLessEqual(len(fixed), len(old))
        _, smaller = bounded(source, 1, len(old) // 2, len(old), len)
        self.assertLess(smaller, LIMIT)
        with self.assertRaises(ValueError):
            bounded(source, 1, 1, 1, len)

    def test_interval_domains(self):
        for n in range(10):
            for a, b in itertools.product(range(-2, 13), repeat=2):
                if 1 <= a <= n and (b == -1 or a <= b):
                    start, end = read_range(a, b, n)
                    self.assertEqual(
                        list(range(start, end + 1)),
                        [i for i in range(1, n + 1) if i >= a and (b == -1 or i <= b)],
                    )
                else:
                    with self.assertRaises(ValueError):
                        read_range(a, b, n)
        for a, b in ((True, 3), (1, False), (1, 4.0), (1, "5")):
            with self.assertRaises(ValueError):
                read_range(a, b, 5)


if __name__ == "__main__":
    unittest.main()
