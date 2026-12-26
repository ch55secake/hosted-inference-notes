"""Check displaced windows, a constructed ambiguity and the SDK receipts."""

import json
import unittest
from itertools import product

from neighbors import HERE, encode, sample, summary


class Neighbors(unittest.TestCase):
    def test_blanks_and_boundaries(self):
        # Characters 0 and 1 denote unequal blank and nonblank rows.
        # Characters 2 and 3 denote equal blank and nonblank rows.
        records = [["k", 5, 1, "023331"], ["e", 4, 2, "2"], ["empty", 3, 0, ""]]
        s = sample(records, 1)
        self.assertEqual((s["eligible"], s["equal"], s["equal_nonblank"]), (4, 2, 2))
        self.assertEqual(s["eligible_views"], 1)
        self.assertEqual(sample(records, 2)["equal"], 0)

    def test_field_codes(self):
        for end in ["", "\n"]:
            text = (
                "top\n" + "a" * 8000 + "\nwrong\n" + "b" * 8000 + "\nTARGET\nend" + end
            )
            self.assertEqual(encode(text, "test"), ["test", 3, 2, "11"])

    def test_arbitrary_context(self):
        # Any fixed text window that fits in the visible tail can repeat.
        # Construct two identical blocks with exactly one period omitted.
        for n in (1, 2, 3, 12, 30, 100):
            block = "".join(f"same {i}\n" for i in range(n))
            left = "top\n" + "p" * 7871
            right = "s" * (7874 - len(block)) + "\n" + block
            middle = "\n" + block + "z" * 260
            self.assertEqual(len(left), 7875)
            self.assertEqual(len(right), 7875)
            self.assertEqual(
                encode(left + middle + right, "test"), ["test", 3, n + 1, "3" * n]
            )

    def test_small_exhaustive(self):
        for flags in map("".join, product("0123", repeat=5)):
            for r in (0, 1, 2, 3):
                data = sample([["x", 1, 2, flags]], r)
                self.assertLessEqual(data["equal_nonblank"], data["equal"])
                self.assertLessEqual(data["equal"], data["eligible"])

    def test_receipts(self):
        ledger = list(
            map(json.loads, (HERE / "neighbors.jsonl").read_bytes().splitlines())
        )
        counts = summary(ledger)
        self.assertEqual(counts, json.loads((HERE / "neighbors.json").read_text()))
        a = counts["longest"]
        for mode in ("before", "after", "translate"):
            recorded = json.loads((HERE / f"range-{mode}.json").read_text())
            self.assertEqual(a["key"], recorded["key"])
            self.assertEqual(recorded["mode"], mode)
            self.assertEqual(recorded["expected_first"], a["source"])
            self.assertEqual(recorded["target"], a["source"] + (a["width"] - 1) // 2)
            self.assertEqual(recorded["same_text_lines"], a["width"])
            self.assertEqual(recorded["range_size"], a["width"])
            self.assertEqual(
                recorded["first_displayed"], a["source" if mode == "after" else "label"]
            )
            self.assertEqual(
                recorded["first_reread"], a["label" if mode == "before" else "source"]
            )
            self.assertEqual(
                recorded["observed_displacement"],
                recorded["inserted_after"] - recorded["target"],
            )
            self.assertEqual(
                recorded["observed_displacement"],
                recorded["first_reread"] - a["source"],
            )
            self.assertIs(recorded["landed"], mode != "before")


if __name__ == "__main__":
    unittest.main()
