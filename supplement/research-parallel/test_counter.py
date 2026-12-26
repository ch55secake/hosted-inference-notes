"""Causal-order, contamination and accounting checks on synthetic observations."""

import json
import unittest
from collections import Counter
from pathlib import Path

from analyze import resample, verify
from bench import summarize as summarize_timing
from counter import SYSTEMS, Replay, identify, without_reasoning


def command(text, **options):
    return ("Bash", {"command": text, **options}, {"content": "ok"})


def read_request(text, n=1, limit=1):
    args = {"file_path": "sample", "limit": limit}
    if text is None:
        return "Read", args, None
    file = {
        "filePath": "sample",
        "numLines": 1,
        "totalLines": n,
        "content": text,
        "startLine": 1,
    }
    meta = {"tool_use_result": {"file": file, "type": "text"}}
    return "Read", args, {"content": text, "extra": {"tool_result_metadata": meta}}


def step(*calls, model=SYSTEMS[0]):
    tools = []
    results = []
    for n, (name, args, result) in enumerate(calls):
        tools.append({"tool_call_id": str(n), "function_name": name, "arguments": args})
        if result is not None:
            results.append({"source_call_id": str(n), **result})
    return {
        "source": "agent",
        "model_name": model,
        "tool_calls": tools,
        "observation": {"results": results},
    }


class Accounting(unittest.TestCase):
    def test_cache_does_not_remove_side_effects(self):
        c = "cat > sample <<'DOC'\nbody\nDOC\n"
        state = Replay()
        state.trial([step(command(c), command(c), command(c + "true"))])
        state.trial([step(command("cd . && " + c), command(c, run_in_background=True))])
        s = state.s
        self.assertEqual((s["command_hits"], s["body_hits"]), (1, 2))
        self.assertEqual((s["tools"], s["direct"], s["extended"]), (5, 3, 4))
        self.assertEqual((s["direct_trials"], s["extended_trials"]), (1, 2))

    def test_read_agreement_and_break(self):
        q = Replay()
        q.trial([step(read_request("a"), read_request("a"))])
        self.assertEqual(q.s["earlier_step"], 0)
        q.trial([step(read_request("a"))])
        self.assertEqual(q.s["earlier_trial"], 1)
        self.assertEqual(q.s["agreement"], 0)
        q.trial([step(read_request("b"))])
        q.trial([step(read_request("b"))])
        self.assertEqual(q.s["agreement"], 1)
        self.assertEqual(q.s["agreement_visible_different"], 1)
        self.assertEqual(q.s["earlier_trial"], 3)
        self.assertEqual(q.s["earlier_trial_different"], 1)

    def test_arguments_missing_and_changed_metadata(self):
        q = Replay()
        q.trial(
            [
                step(read_request("a")),
                step(read_request("a", 2)),
                step(read_request(None)),
            ]
        )
        self.assertEqual(q.s["earlier_step"], 2)
        self.assertEqual(q.s["earlier_step_different"], 2)
        self.assertEqual(q.s["earlier_step_visible_different"], 0)
        self.assertEqual(q.s["earlier_step_no_reply"], 1)
        q.trial([step(read_request("a", limit=2))])
        self.assertEqual(q.s["earlier_trial"], 0)

    def test_mixed_or_missing_agent(self):
        name = SYSTEMS[0]
        d = {"agent": {"model_name": name}, "steps": [step(model=None)]}
        self.assertEqual(identify(d, name), ("other", []))
        d["steps"].append(step(model=name))
        self.assertEqual(identify(d, name)[0], "consistent")
        d["steps"].append(step(model="other"))
        self.assertEqual(identify(d, name), ("other_with_target", [d["steps"][1]]))
        d["agent"]["model_name"] = "other"
        self.assertEqual(identify(d, name)[0], "other_with_target")
        self.assertEqual(
            without_reasoning({"reasoning_content": "unused", "n": 4}), {"n": 4}
        )

    def test_no_unexpected_fields(self):
        item = {
            "counts": {"scheduled": 5, "missing": 5},
            "rank": 1,
            "model": SYSTEMS[0],
            "inputs_sha256": "0" * 64,
            "strict": {},
            "with_target_steps": {},
        }
        verify(item)
        with self.assertRaises(AssertionError):
            verify(dict(item, strict={"text": "unexpected"}))

    def test_cluster_bootstrap(self):
        s = resample([Counter(extra=1, tools=10), Counter(extra=2, tools=20)])
        self.assertEqual(s["extra_per_100_tools"]["interval95"], [10, 10])
        self.assertIsNone(s["direct_per_100_shell"]["interval95"])
        self.assertEqual(s["direct_per_100_shell"]["undefined_draws"], 10000)

    def test_timing_recount(self):
        report = json.loads(Path(__file__).with_name("timing.json").read_bytes())
        self.assertEqual(summarize_timing(report["pairs"]), report["summary"])


if __name__ == "__main__":
    unittest.main()
