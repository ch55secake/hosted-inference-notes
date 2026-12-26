"""Example orders, overlap and zero-call decisions."""

import unittest

from interleave import choose, concentrated, interleave


class Queue(unittest.TestCase):
    def test_first_and_ties(self):
        left = [3, 5, 7, 9, 11]
        self.assertEqual(left, interleave(left, left))
        self.assertEqual(interleave(left, [3, 2, 4, 6, 8]), [3, 5, 2, 7, 4])
        self.assertEqual(interleave(left, [1, 2, 5, 7, 9]), [3, 1, 5, 2, 7])
        with self.assertRaises(ValueError):
            interleave(left, [3] * 5)

    def test_skip(self):
        near = [20, 31, 25, 32, 15]
        self.assertTrue(concentrated(near))
        self.assertEqual(choose("selective", near, self.fail), near)
        self.assertEqual(choose("lexical", near, self.fail), near)

    def test_ask(self):
        wide = [20, 31, 26, 32, 15]
        self.assertFalse(concentrated(wide))
        calls = []

        def request():
            calls.append(1)
            return [9, 7, 3, 2, 8]

        self.assertEqual(choose("selective", wide, request), [9, 20, 7, 31, 3])
        self.assertEqual(calls, [1])


if __name__ == "__main__":
    unittest.main()
