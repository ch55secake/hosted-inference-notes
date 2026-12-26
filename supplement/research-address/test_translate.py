"""Synthetic checks including indistinguishable legacy displays."""

import json
import unittest
from pathlib import Path

from codec import _NOTICE
from translate_view import bind

META = {"path": "/sample.py", "request": "read-A", "revision": "v1"}
HEADER = "Here's the result of running `cat -n` on /sample.py:\n"


class Translation(unittest.TestCase):
    def test_published_counts(self):
        folder = Path(__file__).resolve().parent
        runs = {
            mode: json.loads((folder / f"sdk-{mode}.json").read_text())
            for mode in ("before", "after", "translated")
        }
        before = runs["before"]["counts"]
        after = runs["after"]["counts"]
        mapped = runs["translated"]["counts"]
        self.assertEqual(
            runs["translated"]["display_sha256"], runs["before"]["display_sha256"]
        )
        self.assertNotEqual(
            runs["after"]["display_sha256"], runs["before"]["display_sha256"]
        )
        for k in ("views", "complete", "probes"):
            self.assertEqual(mapped[k], before[k])
            self.assertEqual(mapped[k], after[k])
        self.assertEqual(mapped["views"], mapped["joins_rejected"])
        self.assertEqual(mapped["complete"], mapped["correct"])
        self.assertEqual(mapped["probes"], mapped["landed"])
        self.assertEqual(mapped["landed"], after["landed"])
        self.assertEqual(before["landed"], 0)

    def test_plain(self):
        c = bind(
            HEADER + "    42\tx\n    43\t\n", snippet="x\n\n", start_line=42, **META
        )
        self.assertEqual([c.resolve(v, **META) for v in [42, 43]], [42, 43])
        for value in ("42", 42.0, True, None, 41, 44, 0):
            with self.assertRaises(ValueError):
                c.resolve(value, **META)
        with self.assertRaises(ValueError):
            bind(HEADER, snippet="x\r\n", **META)
        with self.assertRaises(ValueError):
            bind(HEADER + "    42\tx", snippet="x", start_line=42, **META)
        empty = bind(HEADER, snippet="", **META)
        with self.assertRaises(ValueError):
            empty.resolve(1, **META)

    def test_equal_legacy_views(self):
        # All 252 omissions have the same length and the same displayed bytes.
        first, last = "a\n" + "x" * 7873, "y" * 7871 + "\nb\nc"
        display = HEADER + "    11\ta\n    12\t" + first[2:] + _NOTICE + last[:-4]
        display += "\n    13\tb\n    14\tc\n"
        reached = set()
        for j in range(252):
            middle = "\n" * j + "-" * (251 - j)
            meta = {**META, "revision": f"r{j}"}
            b = bind(display, snippet=first + middle + last, start_line=11, **meta)
            self.assertEqual(b.resolve(11, **meta), 11)
            with self.assertRaises(ValueError):
                b.resolve(12, **meta)
            reached.add(b.resolve(13, **meta))
            self.assertEqual(b.resolve(14, **meta), 14 + j)
        self.assertEqual(reached, set(range(13, 265)))

    def test_binding(self):
        v = bind(HEADER + "     1\tx\n", snippet="x", **META)
        for key in META:
            changed = {**META, key: "different"}
            with self.assertRaises(ValueError):
                v.resolve(1, **changed)
        with self.assertRaises(ValueError):
            bind(HEADER, snippet="", **{**META, "request": ""})
        with self.assertRaises(ValueError):
            bind(HEADER + "     1\tx\n", snippet="y", **META)

    def test_newlines_at_cut(self):
        head = "a" * 7874 + "\n"
        tail = "\n" + "z" * 7873 + "\n"
        d = HEADER + f"     1\t{head}     2\t{_NOTICE}{tail[:1]}     3\t{tail[1:]}"
        v = bind(d, snippet=head + "\n" * 252 + tail, **META)
        self.assertEqual(v.resolve(3, **META), 255)
        self.assertEqual(v.resolve(1, **META), 1)
        with self.assertRaises(ValueError):
            v.resolve(2, **META)


if __name__ == "__main__":
    unittest.main()
