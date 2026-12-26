"""The host can suggest a position for review, never change a valid choice."""

import unittest

from recover import identify, suggest


class Identify(unittest.TestCase):
    def test_boundaries(self):
        data = {1: "foo = 0", 4: "Foo()", 7: "bar.foo()", 8: "foob", 9: "_foo"}
        rank = [4, 8, 9, 7, 1]
        self.assertEqual(identify(" foo ", data, rank)["first"], 7)
        self.assertEqual(identify("foo", data, rank)["positions"], 2)
        self.assertEqual(identify("Foo", data, rank)["positions"], 1)
        for name in ["?", "foo()", "foo!", "1", "foo bar"]:
            self.assertIsNone(identify(name, data, rank)["first"])

    def test_rules(self):
        self.assertEqual(suggest(7, 4, 1, 1)["ranked"], 7)
        self.assertEqual(suggest(None, 4, 1, 1)["unique"], 4)
        self.assertIsNone(suggest(None, 4, 2, 1)["unique"])
        self.assertEqual(suggest(None, 4, 2, 1)["ranked"], 4)
        self.assertEqual(suggest(None, 4, 2, 1)["default"], 1)
        self.assertEqual(suggest(None, None, 0, 1)["ranked"], 1)


if __name__ == "__main__":
    unittest.main()
