"""Synthetic end-to-end policy and accounting checks without an interpreter."""

import copy
import json
import unittest

from audit_retry import selected_hashes, selected_programs
from cohort import Case, order
from paired import signature
from repeat import digest
from select_replies import choose, project, validate_record
from summarize import estimate

OLD = "bad_candidate"
NEW = "better_candidate"
OTHER = "overfit_candidate"
T = 1


def check(_task, text):
    return {
        "text": text,
        "check_ms": 1,
        "sha": digest(text),
        "valid": True,
        "green": text != OLD,
    }


def note(text):
    return text, {
        "examined": 1,
        "runs": 1,
        "picked": 1,
        "sha": digest(text),
        "aborted": False,
        "timeouts": 0,
        "worker_timeout": False,
        "wall_ms": 2,
    }


def sub(_task, variants):
    assert variants[0]["text"] == NEW
    return note(NEW)


def tree(_task, old):
    assert old == OLD
    return note(OTHER)


def fake(key=1, size="7", repeat=True):
    first = {"call": {"answer_sha": digest(OLD)}}
    case = Case(key, first, False, True)
    meta = {
        "id": key,
        "before_sha": digest(OLD),
        "messages_sha": digest("messages"),
        "feedback_ms": 1,
        "shadow": False,
        "overlap": True,
    }
    batch = []
    for arm in order(key, size):
        probe = arm == "verify"
        variant = arm == "change"
        text = OTHER if variant else (OLD if repeat else NEW)
        verified = repeat and probe
        token = digest("tokens" + text)
        batch.append(
            {
                "arm": arm,
                "attempts": 1,
                "id": key,
                "snapshot": signature(size),
                "input": 25,
                "output": 2,
                "prompt_sha": digest("changed" if variant else "standard"),
                "threshold": T,
                "answer_sha": digest(text),
                "token_sha": token,
                "messages_sha": meta["messages_sha"],
                "block": (
                    {
                        "prefix": 2 if repeat else 0,
                        "match": repeat,
                        "draft": 2,
                        "candidate_sha": digest("tokens" + OLD),
                        "gap": 2,
                    }
                    if probe
                    else None
                ),
                "stopped": True,
                "accepted": verified,
                "text": text,
                "pre_ns": 100,
                "decode_ns": 200 if verified else (1100 if probe else 900),
                "verify_ns": 100 if probe else 0,
                "total_ns": 300 if verified else (1200 if probe else 1000),
                "edit_ns": 100 if verified else 0,
                "variants": (
                    [{"text": NEW, "sha": digest(NEW), "gap": 2, "position": 0}]
                    if verified
                    else []
                ),
            }
        )
    data = choose({"id": key}, batch, check, sub, tree)
    record = project(meta, batch, data)
    validate_record(record, case, size, T)
    codes = selected_programs(data)
    assert set(codes) == selected_hashes(record)
    grade = {
        k: {"blind": v == NEW, "timed_out": False, "pack": True}
        for k, v in codes.items()
    }
    return case, record, {"id": key, "n": 12, "reserved": grade, "recheck": grade}


class Decisions(unittest.TestCase):
    def test_full_projection(self):
        _, record, grade = fake()
        body = json.dumps(record)
        for value in (OLD, NEW, OTHER):
            self.assertNotIn(value, body)
        self.assertEqual(set(record["visible"]), {"ordinary", "verify", "change"})
        report = estimate([record], [grade], "7")
        self.assertTrue(report["favorable"])
        self.assertEqual(report["measured_model_calls"], 3)
        self.assertEqual(report["main"]["token"]["solved"], 1)
        self.assertEqual(report["main"]["tree"]["false"], 1)
        self.assertEqual(report["main"]["token"]["extra_ns"], 3000100)
        self.assertEqual(report["main"]["ordinary"]["serial_ns"], 2001000)
        self.assertEqual(report["main"]["token"]["serial_ns"], 5000400)
        self.assertAlmostEqual(
            report["paired"]["verify-vs-ordinary"]["saved_inference_pct"]["value"], 70
        )

    def test_miss(self):
        _, record, grade = fake(size="4", repeat=False)
        self.assertFalse(record["edits"])
        results = estimate([record], [grade], "4")
        self.assertFalse(results["favorable"])
        self.assertEqual(results["measured_model_calls"], 2)
        self.assertEqual(results["main"]["token"]["solved"], 1)
        self.assertEqual(results["main"]["tree"]["extra_ns"], 0)
        self.assertEqual(results["agreement"]["cases"]["mismatch"]["n"], 1)

    def test_no_inference_only_claim_on_drift(self):
        case, record, grade = fake()
        next(x for x in record["trials"] if x["arm"] == "ordinary")["token_sha"] = (
            digest("other")
        )
        validate_record(record, case, "7", T)
        result = estimate([record], [grade], "7")
        self.assertFalse(result["favorable"])
        self.assertEqual(result["agreement"]["differences"], [1])

    def test_malformed_data(self):
        case, entry, grade = fake()
        for key, value in (
            ("picked", 2),
            ("examined", 0),
            ("use", False),
            ("sha", digest(OLD)),
        ):
            altered = copy.deepcopy(entry)
            altered["edits"]["token"][key] = value
            with self.assertRaises(AssertionError):
                validate_record(altered, case, "7", T)
        grade["reserved"].pop(digest(OTHER))
        with self.assertRaises(AssertionError):
            estimate([entry], [grade], "7")


if __name__ == "__main__":
    unittest.main()
