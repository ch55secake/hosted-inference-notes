"""Synthetic tests of route eligibility. Never execute benchmark programs."""

import unittest

from rule import POLICIES, Plan, plan


def search(n=3, **changes):
    return dict(
        {
            "n": n,
            "sha": "a" if n else None,
            "timeouts": 0,
            "aborted": False,
            "outer": False,
        },
        **changes,
    )


class RuleTests(unittest.TestCase):
    def test_clean_unique(self):
        self.assertEqual(plan("always", None), Plan(search=False))
        for name in POLICIES[1:]:
            self.assertEqual(plan(name, search(1)), Plan(confirm=True))
            for n in range(4):
                for failure in ({"timeouts": 1}, {"aborted": True}, {"outer": True}):
                    self.assertEqual(plan(name, search(n, **failure)), Plan())
            self.assertEqual(plan(name, search(0)), Plan())

    def test_confirmation(self):
        self.assertFalse(Plan().skip(None))
        with self.assertRaises(ValueError):
            Plan(confirm=True).skip(None)
        for green in (True, False):
            for same in (True, False):
                self.assertEqual(
                    Plan(confirm=True).skip({"green": green, "same": same}),
                    green and same,
                )

    def test_pairs_avoid_deletions(self):
        for name in ("two", "guard", "first", "nonempty", "all"):
            self.assertEqual(plan(name, search(2)), Plan(confirm=True))
        self.assertEqual(plan("unique", search(2)), Plan())
        self.assertEqual(
            plan("stable", search(2), [search(2)] * 4), Plan(deletions=4, confirm=True)
        )
        self.assertEqual(plan("stable", search(2), [search()] * 4), Plan(deletions=4))
        self.assertEqual(plan("two", search(3)), Plan())

    def test_missing(self):
        with self.assertRaises(ValueError):
            plan("guard", search(), [search()] * 3)
        with self.assertRaises(ValueError):
            plan("probe", search())
        with self.assertRaises(ValueError):
            plan("unknown", search())

    def test_four_deletions(self):
        q = search()
        self.assertEqual(plan("guard", q, [q] * 4), Plan(deletions=4, confirm=True))
        for bad in (
            search(4),
            search(2),
            search(0),
            search(sha="b"),
            search(timeouts=1),
            search(outer=True),
            search(aborted=True),
        ):
            for i in range(4):
                trials = [q] * 4
                trials[i] = bad
                self.assertEqual(plan("guard", q, trials), Plan(deletions=4))
                self.assertEqual(
                    plan("guard", q, trials, prefix=True), Plan(deletions=i + 1)
                )
        self.assertTrue(plan("first", q, [search(4)] * 4).confirm)
        self.assertFalse(plan("first", q, [search(sha="b")] * 4).confirm)
        self.assertTrue(plan("nonempty", q, [search(sha="b")] * 4).confirm)
        self.assertFalse(plan("nonempty", q, [search(0)] * 4).confirm)

    def test_probe(self):
        base = {"outer": False, "n": 3, "classes": 1, "timeouts": 0, "probes": 1}
        self.assertEqual(
            plan("probe", search(), probe=base), Plan(probe=True, confirm=True)
        )
        for update in (
            {"n": 4},
            {"classes": 2},
            {"timeouts": 1},
            {"probes": 0},
            {"outer": True},
        ):
            self.assertEqual(
                plan("probe", search(), probe=dict(base, **update)), Plan(probe=True)
            )
        self.assertEqual(
            plan("probe", search(), probe={"outer": True}), Plan(probe=True)
        )


if __name__ == "__main__":
    unittest.main()
