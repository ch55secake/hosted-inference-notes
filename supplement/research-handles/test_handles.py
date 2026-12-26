"""Offline synthetic and numeric controls for single-view decisions."""

import json
import unittest

from analyze import HERE, classify, paired, synthetic, verified
from decisions import read
from handles import MODES, WORDS, column, labels, lines, render


class TestLabels(unittest.TestCase):
    def test_columns(self):
        self.assertEqual(
            [column(i) for i in (1, 26, 27, 52, 53, 702, 703)],
            ["A", "Z", "AA", "AZ", "BA", "ZZ", "AAA"],
        )
        self.assertEqual(len({column(i) for i in range(1, 1448)}), 1447)
        self.assertRaises(ValueError, column, 0)

    def test_revision(self):
        code = "x=0\nprint(x)\n"
        v = render("src.py", code, "dictionary")
        self.assertEqual(v.resolve(path="src.py", current_source=code, label="AB"), 2)
        self.assertRaises(
            ValueError, v.resolve, path="other.py", current_source=code, label="AB"
        )
        self.assertRaises(
            ValueError, v.resolve, path="src.py", current_source="\n" + code, label="AB"
        )
        for bad in ("ab", "...", "AB\t", "", None, 2, "2", "?"):
            self.assertRaises(ValueError, v.lookup, bad)

    def test_clipped(self):
        code = "".join(f"{i} the text\twith indents\n" for i in range(1, 1500))
        truth = lines(code)
        for mode in MODES:
            v = render("x", code, mode)
            rows = lines(v.body)
            self.assertEqual(len(rows), len(v.names) + 1)
            self.assertEqual(v.addresses[-1], 1499)
            for row in rows:
                tag, body = row.split("\t", 1)
                if tag == "...":
                    self.assertIn("fragments only", body)
                else:
                    self.assertEqual(truth[v.lookup(tag) - 1], body)
            self.assertRaises(ValueError, v.lookup, "...")

    def test_dictionary_budget(self):
        self.assertEqual(
            len(labels("dictionary", range(1, len(WORDS) + 1))), len(WORDS)
        )
        self.assertRaises(ValueError, labels, "dictionary", range(1, len(WORDS) + 2))
        self.assertRaises(ValueError, labels, "dictionary", [1, 1])
        self.assertRaises(ValueError, labels, "invalid", [1])

    def test_parse(self):
        for answer in ("1", "AA", "ABC", "?"):
            self.assertEqual(read(" " + answer + "\n"), answer)
            self.assertIsNone(read("`" + answer + "`"))
            self.assertEqual(read("`" + answer + "`", True), answer)
            self.assertEqual(read("```\n" + answer + "\n```", True), answer)
        for bad in ("00", "02", "abc", "AA AB", "AB is correct", "12.", "\n", "@#"):
            self.assertIsNone(read(bad, True))

    def test_unknown(self):
        case = {"lines": (1, 2, 5)}
        self.assertEqual(classify("3", case, "absolute"), ("absent", None))
        self.assertEqual(classify("3", case, "relative"), ("address", 5))
        self.assertEqual(classify("AC", case, "dictionary"), ("address", 5))
        self.assertEqual(classify("?", case, "column"), ("abstain", None))

    def test_denominators(self):
        def make(a, hit):
            return {"input": a, "hit": hit, "near": hit, "ms": 5, "addr": 11}

        benefit = paired([make(8, True)], [make(10, True)])
        self.assertAlmostEqual(benefit["saved_input_per_hit_pct"]["value"], 20)
        self.assertTrue(benefit["criterion"])
        missing = paired([make(8, False)], [make(10, True)])
        self.assertIsNone(missing["saved_input_per_hit_pct"]["value"])
        self.assertFalse(missing["criterion"])

    def test_corpus(self):
        cases = verified()
        self.assertEqual(synthetic(cases)["bm25"]["hits"], 22)
        self.assertEqual(synthetic(cases)["rows"], 65126)
        for size in (7, 4):
            q = json.loads((HERE / f"prompts-{size}.json").read_text())
            self.assertEqual(len(q), 4 * len(cases))
            self.assertEqual(
                sum(r["size"] for r in q if r["mode"] == "absolute"), 771386
            )
            self.assertEqual(
                sum(r["size"] for r in q if r["mode"] == "dictionary"), 654511
            )
            for j in range(0, len(q), 4):
                four = q[j : j + 4]
                self.assertEqual({r["mode"] for r in four}, set(MODES))
                self.assertEqual(len({r["key"] for r in four}), 1)
                self.assertEqual(len({r["size"] - r["tags"] for r in four}), 1)


if __name__ == "__main__":
    unittest.main()
