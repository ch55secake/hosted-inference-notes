"""Optional macOS / Python 3.13 integration check on author-written examples."""

import sys
import unittest
from unittest.mock import patch

from audit_retry import grade
from select_replies import choose, digest, first_pass


class Workers(unittest.TestCase):
    def test_timeout(self):
        import subprocess

        with patch(
            "select_replies.subprocess.run",
            side_effect=subprocess.TimeoutExpired("child", 1),
        ):
            for rule in ("token", "tree"):
                picked, data = first_pass({}, rule, None)
                self.assertIsNone(picked)
                self.assertTrue(data["aborted"] and data["worker_timeout"])

    @unittest.skipUnless(
        sys.platform == "darwin" and sys.version_info[:2] == (3, 13),
        "optional macOS integration",
    )
    def test_first_survivor(self):
        source = "x = int(input())\nprint(x - 1)"
        right = "x = int(input())\nprint(x + 1)"
        task = {
            "id": 123,
            "group": "toy",
            "source": source,
            "examples": [(str(i), str(i + 1)) for i in range(4)],
        }
        label = {"id": 123, "tests": [(str(i), str(i + 1)) for i in range(10, 25)]}
        trials = [
            {
                "arm": m,
                "text": source,
                "accepted": m == "verify",
                "variants": [{"text": right}, {"text": "print(0)"}],
            }
            for m in ("ordinary", "verify")
        ]
        chosen = choose(task, trials)
        self.assertFalse(chosen["visible"]["ordinary"]["green"])
        self.assertEqual(chosen["visible"]["ordinary"], chosen["visible"]["verify"])
        for decision in chosen["edits"].values():
            self.assertTrue(decision["use"])
            self.assertEqual(decision["picked"], 1)
            self.assertEqual(decision["examined"], 1)
            self.assertEqual(decision["runs"], 1)
            self.assertEqual(decision["sha"], digest(right))
        g = grade((task, label, chosen))
        for k in ("reserved", "recheck"):
            self.assertTrue(g[k][digest(right)]["blind"])
            self.assertFalse(g[k][digest(source)]["blind"])


if __name__ == "__main__":
    unittest.main()
