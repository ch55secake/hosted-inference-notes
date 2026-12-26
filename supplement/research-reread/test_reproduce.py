"""Offline checks for the numerical supplement. Standard library only."""

import json
import unittest
from hashlib import sha256
from pathlib import Path

from audit import audit
from report import population
from versioned import experiment

HERE = Path(__file__).resolve().parent


def numerical(value):
    return type(value) is int or (
        isinstance(value, list) and all(map(numerical, value))
    )


class Reproduce(unittest.TestCase):
    def test_all_partitions(self):
        recorded = json.loads((HERE / "audit.json").read_text())
        for split in ("dev", "test"):
            path = HERE / (split + ".jsonl")
            self.assertEqual(audit(path), recorded[split])

    def test_synthetic(self):
        self.assertEqual(
            experiment(), json.loads((HERE / "synthetic.json").read_text())
        )

    def test_protocol_and_ledgers(self):
        self.assertEqual(
            sha256((HERE / "protocol.md").read_bytes()).hexdigest(),
            "93995b1a59f7d51683d32a4675aa842e0f38af1a69c5f2823fbe71a28a248492",
        )
        independent = json.loads((HERE / "crosscheck.json").read_text())
        for split, n, r in (("dev", 1605, 350), ("test", 4701, 1473)):
            path = HERE / (split + ".jsonl")
            with path.open() as f:
                self.assertTrue(all(numerical(json.loads(x)) for x in f))
            c, groups, _ = population(path)
            data = json.loads(path.with_suffix(".json").read_text())
            self.assertEqual(dict(c), data["counts"])
            for k, v in independent[split].items():
                if k in c:
                    self.assertEqual(v, c[k])
            self.assertEqual((c["issues"], len(groups)), (n, r))
            self.assertEqual(c["strict_wrong"] + c["contradictions"], 0)
            self.assertGreater(
                data["resampling"]["min_over_literal_hits_per_finite"][0], 0.005
            )
            self.assertLess(
                data["resampling"]["max_over_single_hits_per_finite"][1], 0.01
            )


if __name__ == "__main__":
    unittest.main()
