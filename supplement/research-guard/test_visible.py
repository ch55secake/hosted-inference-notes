"""Test sealed selection and grading with artificial data and fake workers."""

import json
import unittest
from unittest.mock import Mock

from records import check_record, search_record, sha
from score import score_one
from visible import choose


def event(n=4, timeout=False):
    text = "FAKE PROPOSAL" if n else None
    search = {
        "n": n,
        "sha": sha(text),
        "examined": 48,
        "runs": 60,
        "timeouts": int(timeout),
        "aborted": False,
        "worker_timeout": False,
        "wall_ms": 120.5,
    }
    c = {"green": True, "valid": True, "same": True, "sha": sha(text), "check_ms": 40.1}
    old = n == 1 and not timeout
    held = {
        "id": 1,
        "need": not old,
        "event": {
            "id": 1,
            "model": None,
            "confirm": dict(c, text=text) if old else None,
            "source_pick": text,
            "search": search,
        },
    }
    probe = {
        "n": n,
        "classes": 1,
        "splits": 0,
        "probes": 5,
        "tried": 48,
        "outer": False,
        "timeouts": 0,
        "wall_us": 125000,
    }
    aux = {"id": 1, "drop": [search_record(search) for _ in range(4)], "probe": probe}
    return held, c, aux


TASK = {
    "id": 1,
    "source": "FAULTY INPUT",
    "examples": [(str(i), "v") for i in range(4)],
}
LABEL = {"id": 1, "tests": [(str(i), "h") for i in range(4, 12)]}
GRADE = {"blind": True, "pack": True, "timed_out": False}
PRIOR = {"id": 1, "n": 8, "reserved": {}, "recheck": {}}


class LedgerTests(unittest.TestCase):
    def test_unreached(self):
        for n, timeout in ((0, False), (1, False), (4, True), (1, True)):
            held, _, _ = event(n, timeout)
            deny = Mock(side_effect=AssertionError("Unexpected worker call"))
            r = choose(TASK, held, diagnostic=deny, checker=deny)
            self.assertEqual("guard" in r["skip"], n == 1 and not timeout)
            self.assertIsNone(
                score_one(TASK, held, r, LABEL, PRIOR, judge=deny, longer=deny)
            )
            deny.assert_not_called()

    def test_commitment(self):
        held, c, aux = event()
        diag = Mock(return_value=aux)
        checker = Mock(return_value=c)
        r = choose(TASK, held, diagnostic=diag, checker=checker)
        diag.assert_called_once_with(TASK, 4)
        checker.assert_called_once_with(TASK, "FAKE PROPOSAL")
        self.assertNotIn("FAKE", json.dumps(r))
        self.assertNotIn("FAULTY", json.dumps(r))
        self.assertTrue("guard" in r["skip"] and "two" not in r["skip"])
        with self.assertRaises(AssertionError):
            check_record(dict(r, skip=[]))
        with self.assertRaises(AssertionError):
            check_record(dict(r, raw="FAULTY"))
        with self.assertRaises(AssertionError):
            check_record(dict(r, probe=dict(r["probe"], text="bad")))
        held["event"]["model"] = {"text": "UNSEEN"}
        with self.assertRaises(AssertionError):
            choose(TASK, held, diagnostic=diag, checker=checker)

    def test_failed_confirmation_and_tie(self):
        for n in (2, 4):
            held, c, aux = event(n)
            aux["drop"][1]["n"] += 1

            def pick(held=held, aux=aux, c=c):
                return choose(
                    TASK, held, diagnostic=lambda *_: aux, checker=lambda *_: c
                )

            r = pick()
            self.assertEqual("guard" in r["skip"], n == 2)
            self.assertNotIn("stable", r["skip"])
            c["green"] = False
            self.assertFalse(pick()["skip"])

    def test_audit_only_committed(self):
        held, c, aux = event()
        r = choose(TASK, held, diagnostic=lambda *_: aux, checker=lambda *_: c)
        outcomes = {c["sha"]: GRADE}
        answer = {"id": 1, "blind_n": 8, "outcomes": outcomes, "wall_ms": 15}
        short = Mock(return_value=answer)
        long = Mock(return_value=outcomes)
        fresh = score_one(TASK, held, r, LABEL, PRIOR, judge=short, longer=long)
        known = dict(PRIOR, reserved=outcomes, recheck=outcomes)
        reused = score_one(TASK, held, r, LABEL, known, judge=short, longer=long)
        self.assertTrue(reused["reused"])
        self.assertFalse(fresh["reused"])
        self.assertEqual(fresh["reserved"], reused["reserved"])
        proposed = {c["sha"]: "FAKE PROPOSAL"}
        short.assert_called_once_with("audit", LABEL, proposed)
        long.assert_called_once_with(TASK, LABEL, proposed)
        with self.assertRaises(AssertionError):
            overlap = dict(LABEL, tests=[("0 ", "x")] + LABEL["tests"][1:])
            score_one(TASK, held, r, overlap, PRIOR, judge=short, longer=long)
        with self.assertRaises(AssertionError):
            held["event"]["source_pick"] = "OTHER"
            score_one(TASK, held, r, LABEL, PRIOR, judge=short, longer=long)


if __name__ == "__main__":
    unittest.main()
