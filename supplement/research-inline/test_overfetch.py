"""Check the exploratory optimization on independent synthetic cases."""

import unittest
from itertools import product

from audit import entries
from overfetch import best, compare, exhaustive, packets
from test_vectors import fake
from vectors import Read


class PromotionTests(unittest.TestCase):
    def test_grid(self):
        for whole in (0, 1, 7, 8, 9):
            for c in product(((0, 1), (5, 1), (13, 2)), repeat=4):
                for b in range(packets(whole + len(c)), 8):
                    self.assertEqual(best(whole, c, b), exhaustive(whole, c, b))

    def test_conflict(self):
        reads = [Read("a", "/a", 1, 1), Read("b", "/a", 2, 2)]
        lookup = entries(fake(1, reads))
        self.assertEqual(compare(reads, lookup)["requested_unique_rows"], 3)
        lookup["b"]["extra"]["tool_result_metadata"]["tool_use_result"]["file"][
            "totalLines"
        ] = None
        self.assertIsNone(compare(reads, lookup))

    def test_upgrade(self):
        reads = [Read("a", "/a", 1, 2), Read("b", "/b", 2, 2)]
        obs = compare(reads, entries(fake(1, reads)))
        self.assertEqual(obs["all_whole_rows"], 7)
        self.assertEqual(obs["planned_vector"], 1)
        self.assertEqual(obs["repacked_path"], 2)
        self.assertEqual(obs["minimum_extra"], 3)


if __name__ == "__main__":
    unittest.main()
