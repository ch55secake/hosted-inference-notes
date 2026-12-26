"""Check every decision path including attempts that fail twice."""

import unittest
from itertools import product

from route import Proposal, route


class TestOrder(unittest.TestCase):
    def test_routes(self):
        for mode, a, l, r, allow in product(
            ("base", "late", "early"), *[(False, True)] * 4
        ):
            self.check_path(mode, a, l, r, allow)

    def check_path(self, mode, a, l, r, allow):
        steps = []
        first = Proposal("rewrite", a)

        def rewrite():
            steps.append("rewrite")
            return first

        def search():
            steps.append("search")
            return Proposal("local", True) if l else None

        def retry(attempt):
            steps.append("retry")
            self.assertIs(attempt, first)
            self.assertFalse(attempt.passed)
            return Proposal("retry", r)

        out = route(
            mode, rewrite=rewrite, search=search, retry=retry if allow else None
        )
        self.assertEqual(out.steps, tuple(steps))
        use = l and (mode == "early" or (mode == "late" and not a))
        second = allow and not a and not use
        self.assertEqual(
            out.selection.value,
            "local" if use else "retry" if second else "rewrite",
        )
        self.assertEqual(out.selection.passed, use or a or (second and r))
        self.assertEqual(out.calls, int(not (mode == "early" and l)) + int(second))
        self.assertEqual(
            steps.count("search"),
            int(mode == "early" or (mode == "late" and not a)),
        )

    def test_bad_visible_result(self):
        with self.assertRaises(ValueError):
            route(
                "early",
                rewrite=lambda: self.fail("unexpected request"),
                search=lambda: Proposal("unconfirmed", False),
                retry=None,
            )
        with self.assertRaises(ValueError):
            Proposal(None, 1)
        with self.assertRaises(ValueError):
            route("other", search=lambda: None, rewrite=lambda: None, retry=None)


if __name__ == "__main__":
    unittest.main()
