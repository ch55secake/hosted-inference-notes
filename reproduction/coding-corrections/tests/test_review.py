import itertools
import json
import statistics
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "answers"), str(ROOT)]
from lead import barriers
from prepare import Book, Signal, aggregate, cues
from review import Review

from example_session import event, sample, tool


class ReviewTests(unittest.TestCase):
    def test_continuity(self):
        a = Review()
        self.assertIsNone(a.poll("v", 0, 1, phase="final_answer"))
        a.patched("v")
        self.assertIsNone(a.poll("v", 0, 1, empty=True))
        self.assertIsNone(a.poll("v", 248, 1, empty=True))
        self.assertIsNone(a.poll("v", 249, 2, empty=True))
        self.assertIsNone(a.poll("v", 250, 2, empty=True))
        first = a.poll("v", 499, 2, empty=True)
        self.assertEqual(first.kind, "prepare")
        self.assertIsNone(a.poll("v", 500, 2, phase="final_answer"))
        a.before_tool()
        self.assertIsNone(a.finish("v", clean=True, reported=False))
        self.assertEqual(a.patched("v").epoch, first.epoch)
        second = a.poll("v", 530, 2, phase="final_answer")
        self.assertGreater(second.epoch, first.epoch)
        self.assertEqual(a.finish("v", clean=True, reported=True).epoch, second.epoch)
        self.assertIsNone(a.finish("v", clean=True, reported=True))

    def test_abort_and_clock(self):
        for condition in ("patch", "unknown", "back", "nan", "error", "stale", "none"):
            x = Review()
            x.patched("x")
            a = x.poll("x", 10, 0, phase="final_answer")
            b = {
                "patch": lambda: x.patched("y"),
                "unknown": lambda: x.poll(None, 11, 0),
                "back": lambda: x.poll("x", 9, 0),
                "nan": lambda: x.poll("x", float("nan"), 1),
                "error": lambda: x.finish("x", clean=False, reported=True),
                "stale": lambda: x.finish("y", clean=True, reported=True),
                "none": x.invalidate,
            }[condition]()
            self.assertEqual(b.kind, "discard")
            self.assertEqual(a.epoch, b.epoch)
            self.assertIsNone(x.finish("x", clean=True, reported=True))
        for invalid in (True, 1.5, -1):
            with self.assertRaises(ValueError):
                Review(invalid)

    def test_deterministic_schedule(self):
        # The event-driven cue agrees with the independent replay at exact scheduled ticks.
        for phases in itertools.product(("commentary", "final_answer", None), repeat=2):
            for widths in itertools.product((90, 250, 251, 890), repeat=2):
                a = Review()
                a.patched("rev")
                b = Book()
                b.rev = "rev"
                b.eligible = 0
                ts = []
                for i, (phase, width) in enumerate(zip(phases, widths)):
                    t = i * 1000
                    b.text(Signal(t, t + width, phase))
                    actions = [(t, True, None)]
                    if width > 250:
                        actions.append((t + 250, True, None))
                    actions.append((t + width, False, phase))
                    for at, empty, label in actions:
                        x = a.poll("rev", at, i, empty=empty, phase=label)
                        if x:
                            ts.append(at)
                self.assertLessEqual(len(ts), 1)
                self.assertEqual(ts[0] if ts else None, b.marks.get("hybrid250"))

    def test_trace_replay(self):
        z = aggregate([sample()])
        self.assertEqual(z["scope"], dict(versions=2, reports=1))
        self.assertEqual(z["policies"]["hybrid250"]["lead"]["minimum"], 370)
        self.assertEqual(z["policies"]["phase"]["lead"]["minimum"], 70)
        self.assertEqual(z["policies"]["edit"]["counts"]["discarded"], 1)
        txt = dict(
            type="text",
            text="Done",
            native=dict(phase="final_answer"),
            stored=[3010, 3400],
        )
        self.assertEqual(list(cues(event(2, "x", "x", tool("read"), txt))), [])

    def test_captured_data(self):
        def read(k):
            return [
                json.loads(s)
                for s in (ROOT / "results" / (k + ".jsonl")).read_bytes().splitlines()
            ]

        b = barriers(read("barrier"))
        self.assertEqual(
            (b["n"], b["blank"], b["premature"], b["final_at_end"]), (20, 20, 0, 12)
        )
        z = read("live")
        self.assertEqual(len(z), 36)
        for a, b in zip(z[::2], z[1::2]):
            self.assertEqual((a["position"], b["position"]), (0, 1))
            for key in (
                "block",
                "case",
                "paced",
                "calls",
                "stop",
                "matched",
                "equal_diff",
            ):
                self.assertEqual(a[key], b[key])
            self.assertNotEqual(a["enabled"], b["enabled"])
            self.assertTrue(a["equal_diff"] and a["matched"])
            for t in (a, b):
                self.assertEqual(t["stop"], t["case"] != "false_end")
                self.assertEqual(t["usable"], t["enabled"] and t["stop"])
                self.assertEqual(t["calls"], 2 if t["stop"] else 3)
        timed = [q["lead_us"] for q in z if q["paced"] and q["usable"]]
        self.assertEqual(len(timed), 12)
        self.assertGreater(min(timed), 0)
        self.assertEqual(statistics.median(timed), 213441)
        self.assertEqual(
            sum(q["lead_us"] < 0 for q in z if not q["paced"] and q["usable"]), 1
        )


if __name__ == "__main__":
    unittest.main()
