"""Independent brute-force checks for the exploratory controls."""

import random
import unittest

from codec import Snapshot
from compact import (
    FORMATS,
    ORDERS,
    aligned,
    build,
    decode,
    line_trim,
    recover_copy,
    supported,
)


def exhaustive(text, position, old, new):
    best = (0, 0, 0)
    for a in range(len(old)):
        i = position + a
        if i and text[i - 1] != "\n":
            continue
        for b in range(len(old) - a):
            j = position + len(old) - b
            if j < len(text) and text[j] != "\n" and text[j - 1] != "\n":
                continue
            if (
                a + b > len(new)
                or old[:a] != new[:a]
                or old[len(old) - b :] != new[len(new) - b :]
            ):
                continue
            part = text[i:j]
            if text.find(part) == text.rfind(part) == i:
                best = max(best, (a + b, a, b))
    return best[1:]


class CompactTests(unittest.TestCase):
    def test_boundary_rules(self):
        self.assertTrue(aligned("a\nb", 0, 1))
        self.assertTrue(aligned("a\nb", 0, 2))
        self.assertTrue(aligned("a\nb", 2, 3))
        self.assertFalse(aligned("a\nb", 1, 3))
        self.assertFalse(aligned("abc", 0, 2))

    def test_line_trim_differential(self):
        rng = random.Random(11026)
        n = 0
        for _ in range(4000):
            text = "".join(
                rng.choices(["\n", "a", "b", "α", " "], k=rng.randrange(2, 18))
            )
            i, j = sorted(rng.sample(range(len(text) + 1), 2))
            old = text[i:j]
            if text.find(old) != text.rfind(old):
                continue
            a = rng.randrange(len(old) + 1)
            b = rng.randrange(a, len(old) + 1)
            new = old[:a] + rng.choice(["", "b", "\n", "abc", "漢"]) + old[b:]
            self.assertEqual(
                line_trim(text, i, old, new), exhaustive(text, i, old, new)
            )
            n += 1
        self.assertGreater(n, 2400)

    def test_full_permutation_round_trips(self):
        old = (
            "α\n"
            + "longer than sixteen bytes\n" * 2
            + "change 🐕\n"
            + "unchanged tail more than 16\n"
        )
        new = old.replace("change 🐕", "new 🧭")
        s = Snapshot(
            "a/b", ("prefix\n" + old.replace("\n", "\r\n") + "suffix").encode()
        )
        fields = {
            "old_str": old,
            "new_str": new,
            "command": "str_replace",
            "path": s.path,
        }
        for order in ORDERS:
            args = {k: fields[k] for k in order}
            for prose in (None, "", "⇧\n", "early\n\nlate\n"):
                packets = build(s, prose, args)
                self.assertEqual(tuple(packets), FORMATS)
                for mode, data in packets.items():
                    is_range = mode.startswith("range_")
                    result = decode(data, s if is_range else None)
                    self.assertEqual(result, (prose, args))
                    self.assertEqual(tuple(result[1]), order)
                    if is_range:
                        with self.assertRaises(ValueError):
                            decode(data, Snapshot(s.path, s.raw + b" "))

    def test_empty_deletion_or_copy(self):
        s = Snapshot("x", b"old\n")
        for new in ("", "old\n", "🐘"):
            args = {
                "new_str": new,
                "old_str": "old\n",
                "path": "x",
                "command": "str_replace",
            }
            for record in build(s, None, args).values():
                self.assertEqual(decode(record, s), (None, args))

    def test_unsupported(self):
        args = {
            "new_str": "new",
            "old_str": "old",
            "path": "a",
            "command": "str_replace",
        }
        self.assertFalse(supported("a\u0301", args))
        self.assertFalse(supported(None, dict(args, path="<|im_start|>")))
        self.assertFalse(supported("", dict(args, extra=True)))

    def test_reject_invalid_copy(self):
        for body in (b"=0 8\n", b"+5\nhi", b"+0\n", b"=0 2\n=1 1\n", b"*2\n"):
            with self.assertRaises(ValueError):
                recover_copy("abc", body)


if __name__ == "__main__":
    unittest.main()
