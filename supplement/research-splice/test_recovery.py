"""An outer timeout leads to abstention. Other errors must surface."""

import io
import subprocess
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import recover_choices


class RecoveryTest(unittest.TestCase):
    def test_outer_limit(self):
        error = subprocess.TimeoutExpired(["worker"], 60)
        with (
            patch("recover_choices.ORIGINAL", side_effect=error),
            patch("recover_choices.perf_counter_ns", side_effect=[0, 60_001_000_000]),
            redirect_stdout(io.StringIO()),
        ):
            chosen, report = recover_choices.allowed({"id": 1}, "pass")
        self.assertIsNone(chosen)
        self.assertIsNone(report["sha"])
        self.assertEqual(report["n"], 0)
        self.assertEqual(report["labels"], [])
        self.assertTrue(report["aborted"] and report["worker_timeout"])
        self.assertNotIn("runs", report)
        self.assertEqual(report["wall_ms"], 60_001)
        self.assertEqual(report["ms"], 60_001)

    def test_untouched(self):
        returned = ("text", {"n": 1, "labels": [1]})
        with patch("recover_choices.ORIGINAL", return_value=returned) as original:
            result = recover_choices.allowed({"id": 1}, "pass", True)
            self.assertIs(result, returned)
            original.assert_called_once_with({"id": 1}, "pass", True)

    def test_fail_closed(self):
        for error in (subprocess.TimeoutExpired(["worker"], 3), RuntimeError("crash")):
            with (
                patch("recover_choices.ORIGINAL", side_effect=error),
                self.assertRaises(type(error)),
            ):
                recover_choices.allowed({"id": 1}, "pass")


if __name__ == "__main__":
    unittest.main()
