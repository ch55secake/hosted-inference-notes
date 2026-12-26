"""Exhaustive decision and budget tests on synthetic callback results."""

from itertools import product
from unittest import TestCase, main

from router import Decision, Proposal, Search, first_pass, retry_indices


class TestRouter(TestCase):
    def test_calls(self):
        for n, timeout, stop, confirmed, changed, examples in product(
            range(3), range(2), *([range(2)] * 4)
        ):
            self.check_case(n, timeout, stop, confirmed, changed, examples)

    def check_case(self, n, timeout, stop, confirmed, changed, examples):
        events = []

        def search():
            events.append("search")
            return Search("value = 1" if n else None, n, timeout, bool(stop))

        def confirm(text):
            self.assertEqual(text, "value = 1")
            events.append("confirm")
            return Proposal("value = 2" if changed else text + "\n", bool(confirmed))

        def model():
            events.append("model")
            return Proposal(None, False)

        d = first_pass(search, confirm, model, has_examples=bool(examples))
        verify = bool(examples and n == 1 and not (timeout or stop))
        skip = bool(verify and confirmed and not changed)
        expected = ["search"] if examples else []
        if verify:
            expected.append("confirm")
        if not skip:
            expected.append("model")
        self.assertEqual(events, expected)
        self.assertEqual(d.requested, not skip)
        self.assertEqual(d.proposal.accepted, skip)

    def test_invalid(self):
        for bad in ((None, 1), ("x", 0), ("x", -1), ("x", 1, -1), ("x", True)):
            with self.assertRaises(ValueError):
                Search(*bad)
        with self.assertRaises(ValueError):
            Proposal(" ", True)
        with self.assertRaises(ValueError):
            Decision(Proposal(None, False), False)

    def test_batch(self):
        pool = (
            Decision(Proposal("x", True), False),
            Decision(Proposal("y", True), True),
            Decision(Proposal("z", False), True),
        )
        for n in range(8):
            for seq in product(range(3), repeat=n):
                indices = retry_indices(pool[x] for x in seq)
                self.assertEqual(
                    indices, [k for k, x in enumerate(seq) if x == 2][: seq.count(0)]
                )
                self.assertLessEqual(n - seq.count(0) + len(indices), n)


if __name__ == "__main__":
    main()
