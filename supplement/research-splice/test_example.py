"""The two toy repairs in the paper using the same restricted evaluator."""

import unittest

from experiment import run


class TestExample(unittest.TestCase):
    def test_endpoint(self):
        task = {
            "id": 99,
            "source": "n = int(input())\nanswer = n\nprint(answer)\n",
            "examples": [["3", "6"]],
        }
        labels = {"id": 99, "tests": [["4", "8"]]}
        for expr in ["2 * n", "6"]:
            reply = {"range": "3:3\nanswer = " + expr}
            pick = run("select", task, reply)
            self.assertFalse(pick["meta"]["range"]["green"])
            self.assertTrue(pick["meta"]["one"]["green"])
            expected = f"n = int(input())\nanswer = n\nanswer = {expr}\nprint(answer)\n"
            self.assertEqual(pick["picks"]["one"], expected)
            self.assertEqual(pick["picks"]["placed"], expected)
            checks = run("audit", labels, pick["picks"])["outcomes"]
            self.assertEqual(checks["placed"]["blind"], expr == "2 * n")


if __name__ == "__main__":
    unittest.main()
