"""Small offline tests. No external data or third-party Python modules required."""

import unittest
from dataclasses import replace
from types import SimpleNamespace

from labels import (
    MODE,
    Binding,
    RoutingTable,
    Selection,
    codes,
    column,
    display,
    read_dictionary,
    restore,
)


class TestLabels(unittest.TestCase):
    def test_spreadsheet_boundaries(self):
        cases = {
            1: "A",
            26: "Z",
            27: "AA",
            52: "AZ",
            53: "BA",
            702: "ZZ",
            703: "AAA",
            18278: "ZZZ",
            18279: "AAAA",
        }
        for n, label in cases.items():
            self.assertEqual(column(n), label)
        for bad in (-1, 0, 1.0, True):
            with self.assertRaises(ValueError):
                column(bad)

    def test_dictionary_and_fallback(self):
        words = read_dictionary()
        self.assertEqual(len(words), 1447)
        self.assertEqual(len(words[550]), 2)
        self.assertEqual(len(words[551]), 3)
        mode, exact = codes("dictionary", 731, 1447, words)
        self.assertEqual(mode, "dictionary")
        self.assertEqual(exact, words)
        mode, overflow = codes("dictionary", 731, 1448, words)
        self.assertEqual(mode, "absolute")
        self.assertEqual(overflow[0], "731")
        self.assertEqual(overflow[-1], "2178")
        self.assertTrue(all(x.isdigit() for x in overflow))

    def test_payload_round_trip(self):
        view = SimpleNamespace(
            header="Here is /example.txt:\n",
            start=489,
            values=("", "\tx", "   00\t", "\u2028∆", "AA", "<response clipped>", ""),
        )
        words = read_dictionary()
        absolute = display(
            view, codes("absolute", view.start, len(view.values), words)[1]
        )
        for mode in MODE:
            _, tags = codes(mode, view.start, len(view.values), words)
            for note in (True, False):
                seen = display(view, tags, note)
                self.assertEqual(restore(seen, tags, view.start, note), absolute)
                modified = seen.replace(tags[0] + "\t", "?\t", 1)
                with self.assertRaises(ValueError):
                    restore(modified, tags, view.start, note)
                with self.assertRaises(ValueError):
                    restore(seen[:-1], tags, view.start, note)

    def test_typed_lookup(self):
        identity = Binding("f", "rev1", "view1", "dictionary")
        table = RoutingTable(identity, ("AA", "AB", "AC"), (317, None, 999))
        self.assertEqual(table.resolve(Selection(identity, "AA"), "rev1"), 317)
        self.assertEqual(table.resolve(Selection(identity, "AC"), "rev1"), 999)
        for altered in (
            replace(identity, file_id="g"),
            replace(identity, revision_id="rev2"),
            replace(identity, view_id="view2"),
            replace(identity, encoding="spreadsheet"),
        ):
            with self.assertRaises(ValueError):
                table.resolve(Selection(altered, "AA"), "rev1")
        with self.assertRaises(ValueError):
            table.resolve(Selection(identity, "AA"), "rev2")
        for bad in ("AB", "", "aa", "AA ", "❶", "317", "AD", 1):
            with self.assertRaises(ValueError):
                table.resolve(Selection(identity, bad), "rev1")
        with self.assertRaises(ValueError):
            table.resolve("AA", "rev1")

    def test_numeric_types(self):
        local = Binding("f", "rev1", "view1", "local")
        table = RoutingTable(local, ("1", "2"), (302, 303))
        self.assertEqual(table.resolve(Selection(local, "2"), "rev1"), 303)
        absolute = replace(local, encoding="absolute")
        with self.assertRaises(ValueError):
            table.resolve(Selection(absolute, "2"), "rev1")
        with self.assertRaises(ValueError):
            RoutingTable(absolute, ("1", "2"), (302, 303))
        with self.assertRaises(ValueError):
            RoutingTable(local, ("1", "1"), (302, 303))
        with self.assertRaises(ValueError):
            RoutingTable(local, ("2", "1"), (302, 303))
        with self.assertRaises(ValueError):
            RoutingTable(replace(local, view_id=""), ("1",), (302,))


if __name__ == "__main__":
    unittest.main()
