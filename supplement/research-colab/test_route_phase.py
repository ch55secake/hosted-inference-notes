"""Visible-only decisions can be staged before asking the model."""

import unittest
from itertools import product

from route_phase import digest, hold, schedule


def trial(count, timeout, checked):
    task = {"id": 1, "source": "print(1)", "examples": [("", "2")]}

    def finder(t, source, confirm):
        assert t == task and confirm and source == t["source"]
        answer = "print(2)" if count else None
        return answer, {
            "labels": [{"trial": 0}] if count else [],
            "n": count,
            "sha": digest(answer),
            "wall_ms": 10,
            "timeouts": timeout,
        }

    def evaluate(t, s):
        return {
            "text": s,
            "green": checked,
            "valid": True,
            "sha": digest(s),
            "check_ms": 1,
        }

    return hold(task, finder=finder, checker=evaluate)


class TestRoute(unittest.TestCase):
    def test_stop_before_request(self):
        for count, timeout, passed in product((0, 1, 2), (0, 1), (True, False)):
            item = trial(count, timeout, passed)
            self.assertEqual(item["need"], not (count == 1 and not timeout and passed))
            self.assertIsNone(item["event"]["model"])
            self.assertEqual(
                item["event"]["confirm"] is not None, count == 1 and not timeout
            )

    def test_phases(self):
        tasks = [{"id": n} for n in range(6)]
        held = [{"id": n, "need": n not in (1, 3)} for n in range(6)]
        bad = {"text": "rejected", "green": False}
        good = {"text": "confirmed", "green": True}
        replies = [bad, None, good, None, bad, bad]
        initial = [{"model": m, "confirm": good if not m else None} for m in replies]
        for phase, indices in zip(
            ("first", "budget", "shadow"), ([0, 2, 4, 5], [0, 4], [1, 3]), strict=True
        ):
            self.assertEqual(schedule(tasks, held, initial, phase), indices)
        held[0]["need"] = False
        with self.assertRaises(AssertionError):
            schedule(tasks, held, initial, "budget")


if __name__ == "__main__":
    unittest.main()
