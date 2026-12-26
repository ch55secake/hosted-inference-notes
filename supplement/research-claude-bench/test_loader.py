"""Offline checks on synthetic fixtures and pinned public metadata."""

import json
import unittest
from decimal import Decimal
from http.client import IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from acquire import detail_record, duration, pin_entry
from census import census, matches, step_times
from loader import trials, validate
from sources import CONSTANTS, HERE, MODELS, ReadOnly, encoded, labels, write_once

MODEL = next(iter(MODELS))
ROW = {
    "model_name": MODEL,
    "model_provider": "anthropic",
    "agent_name": "fixture",
    "agent_version": "test-1",
    "input_tokens": 2,
    "output_tokens": 5,
    "cache_tokens": 0,
    "cost_usd_decimal": "0.05",
    "id": "0037cdc9-143e-424e-aead-6d622d8967d0",
    "job_id": "fixture-job",
    "task_name": "fixture",
    "started_at": "2026-12-20T23:59:58.456786+00:00",
    "finished_at": "2026-12-21T00:00:00.000001+00:00",
    "reward": 1,
}


def sample(names, header=MODEL, version="test-1", tools=False):
    agent = {"name": ROW["agent_name"], "model_name": header, "version": version}
    steps = [
        {
            "source": "user",
            "model_name": "irrelevant",
            "message": "fixture-user-contents",
        }
    ]
    for name in names:
        steps.append(
            {
                "source": "agent",
                "model_name": name,
                "metrics": {
                    "prompt_tokens": 2,
                    "cached_tokens": 0,
                    "completion_tokens": 5,
                    "cost_usd": 0.05,
                },
                "tool_calls": [{"arguments": "fixture-arguments"}],
                "reasoning_content": "fixture-private",
                "observation": "fixture-response",
            }
        )
    blob = encoded(
        {"agent": agent, "steps": steps, "session_id": "fixture-session"}
    ).encode()
    return census(blob, ROW, tools)


def detail():
    return {
        **{
            k: ROW[k]
            for k in ("id", "job_id", "task_name", "started_at", "finished_at")
        },
        "job_visibility": "public",
        "agent_info": {
            "model_info": {"name": MODEL, "provider": "anthropic"},
            "name": "fixture",
            "version": "test-1",
        },
        "trajectory_path": "trials/" + ROW["id"] + "/trajectory.json",
        "verifier_result": {"rewards": {"reward": 0}},
    }


class ProjectionTest(unittest.TestCase):
    def test_prefix_and_agent_only(self):
        item = sample([MODEL, "anthropic/" + MODEL])
        self.assertEqual(item["class"], 4)
        self.assertEqual(item["agent"]["n"], 2)
        self.assertEqual(item["agent"]["sum_reported"]["cost_usd"], "0.10")

    def test_classes(self):
        self.assertEqual(sample([MODEL], version="wrong")["class"], 2)
        self.assertEqual(sample([None])["class"], 3)
        self.assertEqual(sample([MODEL], header=None)["class"], 3)
        self.assertEqual(sample(["other"], header="other")["class"], 5)
        self.assertEqual(sample([MODEL, "other"])["class"], 6)
        self.assertEqual(sample(["other/" + MODEL])["class"], 6)

    def test_unnamed(self):
        item = sample([MODEL, None])
        self.assertEqual(item["class"], 4)
        self.assertEqual(item["unnamed_steps"], 1)
        self.assertEqual(sum(x["n"] for x in item["by_model"]), 2)

    def test_no_text_or_extra_fields(self):
        item = sample([MODEL])
        for token in (
            "fixture-user-contents",
            "fixture-arguments",
            "fixture-session",
            "fixture-private",
            "fixture-response",
            "tool_calls",
        ):
            self.assertNotIn(token, encoded(item))
        self.assertEqual(sample([MODEL], tools=True)["agent"]["tool_calls"], 1)

    def test_missing_metrics(self):
        item = sample([MODEL])
        self.assertIsNone(item["job_vs_final"]["input_tokens"])
        self.assertTrue(item["job_vs_agent_sums"]["cache_tokens"])
        self.assertNotIn("cache_creation_input_tokens", item["agent"]["sum_reported"])
        self.assertIsNone(matches(None, 0))

    def test_decimal(self):
        self.assertTrue(matches("0.1100001", "0.11", Decimal("0.0000001")))
        self.assertFalse(matches("0.1100002", "0.11", Decimal("0.0000001")))

    def test_timings(self):
        self.assertEqual(duration(ROW["started_at"], ROW["finished_at"]), 1_543_215)
        self.assertIsNone(duration(None, ROW["finished_at"]))
        summary = step_times(
            [
                {"timestamp": ROW["finished_at"]},
                {"timestamp": ROW["started_at"]},
                {},
                {"timestamp": ROW["started_at"]},
            ]
        )
        self.assertEqual(
            (
                summary["timestamped"],
                summary["adjacent_timestamp_pairs"],
                summary["negative_intervals"],
            ),
            (3, 1, 1),
        )

    def test_grades_survive_disagreement(self):
        projected = detail_record(detail(), ROW)
        self.assertEqual(projected["grade"], 0)
        self.assertFalse(projected["grade_equal"])
        self.assertEqual(projected["trial_us"], 1_543_215)

    def test_grade_missing(self):
        projected = detail_record({**detail(), "verifier_result": None}, ROW)
        self.assertIsNone(projected["grade_equal"])
        self.assertIsNone(projected["agent_execution_us"])

    def test_private_or_wrong_record_rejected(self):
        for replacement in (
            {"job_visibility": "private"},
            {"id": "mismatch"},
            {"trajectory_path": "different"},
        ):
            with self.assertRaises(ValueError):
                detail_record({**detail(), **replacement}, ROW)

    def test_atif_pin(self):
        item = sample([MODEL])
        pin_entry(item, item)
        for field in ("id", "sha256", "bytes"):
            with self.assertRaises(ValueError):
                pin_entry(item, {**item, field: None})


class ReadTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.client = ReadOnly(self.root)

    def test_write_once(self):
        target = self.root / "fake"
        write_once(target, b"first")
        write_once(target, b"first")
        with self.assertRaises(ValueError):
            write_once(target, b"second")
        self.assertEqual(target.read_bytes(), b"first")

    def test_source_checks(self):
        with self.assertRaises(ValueError):
            self.client.get("https://example.invalid/", "fixture")
        with self.assertRaises(ValueError):
            self.client.trajectory("../different")
        with self.assertRaises(ValueError):
            self.client.job("different")

    def test_unauthorized_response_stops(self):
        with patch("sources.build_opener") as opener:
            op = opener.return_value.open
            op.side_effect = HTTPError(CONSTANTS, 403, "denied", {}, None)
            with self.assertRaises(RuntimeError):
                self.client.get(CONSTANTS, "fixture")
            self.assertEqual(op.call_count, 1)

    def test_truncated_response_retries(self):
        with (
            patch("sources.build_opener") as opener,
            patch("sources.time.sleep") as pause,
        ):
            op = opener.return_value.open
            op.side_effect = IncompleteRead(b"x")
            with self.assertRaises(RuntimeError):
                self.client.get(CONSTANTS, "fixture")
            self.assertEqual(op.call_count, 6)
            self.assertEqual(
                [x.args[0] for x in pause.call_args_list], [1, 2, 5, 10, 20]
            )
            logs = list(
                map(
                    json.loads, (self.root / "requests.jsonl").read_bytes().splitlines()
                )
            )
            self.assertEqual(len(logs), 6)


class ReleaseTest(unittest.TestCase):
    def test_pinned_design(self):
        self.assertEqual(len(labels()["tasks"]), 51)
        rows = list(trials("dev")) + list(trials("test"))
        self.assertEqual(len(rows), 765)
        self.assertEqual(len({t.job["id"] for t in rows}), 765)
        self.assertEqual(len({t.session["sha256"] for t in rows}), 765)
        self.assertEqual(len({t.session["session_sha256"] for t in rows}), 765)
        self.assertEqual(
            len({(t.job["task_name"], t.detail["task_ref"]) for t in rows}), 51
        )

    def test_wrong_join(self):
        first, second, *_ = trials()
        with self.assertRaises(ValueError):
            validate(first.job, second.detail, first.session, "dev")


if __name__ == "__main__":
    unittest.main()
