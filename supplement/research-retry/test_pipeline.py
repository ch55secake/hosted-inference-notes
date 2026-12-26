"""One isolated mock retry run with actual sealed grading of a toy program."""

import sys
import unittest
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import audit_retry
import cohort
import paired
import select_replies
import summarize
from repeat import digest

# isort: split
import commitments
from online import encode, file_digest, record, rows


@unittest.skipUnless(
    sys.platform == "darwin" and sys.version_info[:2] == (3, 13),
    "optional macOS integration",
)
class WholeRun(unittest.TestCase):
    def test_journals(self):
        old = "x = int(input())\nprint(x - 1)"
        new = "x = int(input())\nprint(x + 1)"
        with (
            TemporaryDirectory() as temp,
            ExitStack() as stack,
            redirect_stdout(StringIO()),
        ):
            root = Path(temp)
            gate = root / "gate"
            gate.mkdir()
            saved = root / "published"
            saved.mkdir()
            journal = root / "experiment"
            journal.mkdir()
            for module in (cohort, select_replies, audit_retry):
                stack.enter_context(patch.object(module, "HERE", saved))
                stack.enter_context(patch.object(module, "GATE", gate))
            stack.enter_context(patch.object(commitments, "HERE", gate))
            # The frozen manifests are exercised on the real experiment.
            # Keep this fixture independent of a particular calibrated margin.
            for module in (cohort, select_replies, audit_retry):
                stack.enter_context(patch.object(module, "frozen", return_value=1))
            (saved / "live.sha256").write_text("test-only")
            task = {
                "id": 37,
                "group": "toy",
                "goal": "Add one to the integer.",
                "source": old,
                "examples": [(str(i), str(i + 1)) for i in range(4)],
            }
            labels = {"id": 37, "tests": [(str(i), str(i + 1)) for i in range(10, 25)]}
            record(gate / "tasks.jsonl", task)
            record(gate / "labels.jsonl", labels)
            membership = {
                k + "_sha": file_digest(gate / (k + ".jsonl"))
                for k in ("tasks", "labels")
            }
            membership["items"] = [[37, "toy"]]
            (gate / "membership.json").write_text(encode(membership))
            prior = {
                "id": 37,
                "model": {"green": False, "call": {"answer_sha": digest(old)}},
                "shadow": None,
                "budget": None,
            }
            public = {}
            for size in cohort.SIZES:
                record(gate / f"decisions-{size}.jsonl", prior)
                public[size] = commitments.summarize(size, [prior], {})
            (gate / "choices.json").write_text(encode(public))
            for size in cohort.SIZES:
                messages = [
                    {"role": a, "content": b}
                    for a, b in (
                        ("system", "Python."),
                        ("user", "Add one."),
                        ("assistant", old),
                        ("user", "Fix it."),
                    )
                ]
                msg = {
                    "id": 37,
                    "messages": messages,
                    "before_sha": digest(old),
                    "shadow": False,
                    "overlap": False,
                    "feedback_ms": 2,
                    "messages_sha": digest(encode(messages)),
                }
                record(journal / f"feedback-{size}.jsonl", msg)
                for i, arm in enumerate(cohort.order(37, size)):
                    record(
                        journal / f"launches-{size}.jsonl",
                        paired.marker(i, msg, arm, size, 1),
                    )
                    v = arm == "verify"
                    change = arm == "change"
                    text = new if change else old
                    ids = [1, 2] if change else [0, 2]
                    tokens = paired.fingerprint(ids)
                    r = {
                        "id": 37,
                        "input": 16,
                        "output": 2,
                        "attempts": 1,
                        "arm": arm,
                        "threshold": 1,
                        "text": text,
                        "ids": ids,
                        "token_sha": tokens,
                        "answer_sha": digest(text),
                        "prompt_sha": digest("change" if change else "prompt"),
                        "snapshot": paired.signature(size),
                        "pre_ns": 1000,
                        "decode_ns": 3000 if v else 4000,
                        "verify_ns": 2000 if v else 0,
                        "total_ns": 4000 if v else 5000,
                        "edit_ns": 200 if v else 0,
                        "messages_sha": msg["messages_sha"],
                        "stopped": True,
                        "accepted": v,
                        "block": {
                            "prefix": 2,
                            "draft": 2,
                            "match": True,
                            "gap": 1,
                            "candidate_sha": tokens,
                        }
                        if v
                        else None,
                        "variants": [
                            {"sha": digest(new), "text": new, "position": 0, "gap": 1}
                        ]
                        if v
                        else [],
                    }
                    record(journal / f"trials-{size}.jsonl", r)
                select_replies.choose_all(gate, journal, size)
                prev = file_digest(journal / f"selected-{size}.jsonl")
                select_replies.choose_all(gate, journal, size)
                self.assertEqual(prev, file_digest(journal / f"selected-{size}.jsonl"))
            select_replies.seal(journal, saved)
            audit_retry.main(journal, gate, saved)
            for size in cohort.SIZES:
                released = audit_retry.decisions(size)
                for program in (old, new):
                    self.assertNotIn("int(input())", encode(released))
                    self.assertIn(digest(program), encode(released))
                grades = rows(saved / f"grades-{size}.jsonl")
                result = summarize.estimate(released, grades, size)
                self.assertTrue(result["favorable"])
                self.assertEqual(result["launches"], len(cohort.ARMS[size]))
                self.assertEqual(result["main"]["ordinary"]["solved"], 0)
                for policy in ("tree", "token"):
                    self.assertEqual(result["main"][policy]["solved"], 1)
            with (journal / "launches-7.jsonl").open("a") as f:
                print("{}", file=f)
            with self.assertRaises(AssertionError):
                audit_retry.verify_files(journal)


if __name__ == "__main__":
    unittest.main()
