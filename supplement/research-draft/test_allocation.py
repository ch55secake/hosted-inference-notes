"""Clock boundaries, acquisition order and the primary journal."""

import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from allocation import CUTOFFS, count, prefix, read, receipt
from dialog import HERE, NAMES, sequence


class Allocation(unittest.TestCase):
    def test_boundaries(self):
        for (minute, n), (_, next_n) in zip(CUTOFFS, (*CUTOFFS[1:], (None, 0))):
            t = datetime(2026, 12, 26, 5, minute, tzinfo=timezone.utc)
            self.assertEqual(count(t), n)
            self.assertEqual(count(t + timedelta(microseconds=1)), next_n)

    def test_order(self):
        data = [{"key": str(k)} for k in range(192)]
        full = list(sequence(data))
        for n in (0, 16, 32, 64, 128, 192):
            got = list(sequence(prefix(data[::-1], n)))
            self.assertEqual(got, full[: n * len(NAMES)])

    def test_journal(self):
        data = json.loads((HERE / "final/preflight.json").read_bytes())["7"]["test"]
        journal = [
            json.dumps(dict(method=m, key=d["key"], prompt_sha=d["prompt_sha"], threshold=1))
            + "\n"
            for d, m in sequence(data)
        ]
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "trial"
            f.write_text("".join(journal))
            row = receipt(f)
            note = Path(tmp) / "receipt"
            note.write_text(json.dumps(row))
            self.assertEqual(read(note), row["transfer"])
            note.write_text(json.dumps(dict(row, transfer=1)))
            with self.assertRaises(AssertionError):
                read(note)
            for rows in (journal[:-1], journal[::-1], journal + [journal[0]]):
                f.write_text("".join(rows))
                with self.assertRaises((ValueError, AssertionError)):
                    receipt(f)


if __name__ == "__main__":
    unittest.main()
