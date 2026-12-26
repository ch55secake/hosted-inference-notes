# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "pyarrow==22.0.0",
#   "numpy==2.5.5",
#   "tree-sitter==0.25.2",
#   "tree-sitter-bash==0.25.1",
# ]
# ///
"""Synthetic incremental and cumulative patch checks, with only inert fixtures."""

import json
import unittest

from split_transfer import account, digest
from test_guard import DIFF, SUBMIT, WRITE


def history(size=3, changed=False, no_tool=False):
    users = []
    sequence = []
    steps = []
    records = []
    messages = []
    calls = 0
    for j in range(size):
        users.append(j)
        messages.append(
            {"role": "user", "content": "three separate tool calls " + SUBMIT}
        )
        delta = DIFF.replace("return 4", "return " + str(j + 4))
        cumulative = "earlier" + str(j) + delta
        sequence.append(cumulative)
        steps.append(delta)
        report = {
            "part_index": j,
            "status": "submitted",
            "issue_phase": {"usage_records": []},
        }
        for key, text in [("submitted", delta), ("cumulative", cumulative)]:
            report[key + "_patch_sha256"] = digest(text)
            report[key + "_patch_bytes"] = len(text.encode())
        records.append(report)
        for item, cmd in enumerate([WRITE, "cat patch.txt", SUBMIT]):
            ident = str(j * 3 + item)
            usage = {"input_tokens": 3, "output_tokens": 1}
            if item == 2 and j == 2 and no_tool:
                report["issue_phase"]["usage_records"].append(
                    {"message_index": len(messages), "usage": usage}
                )
                messages.append(
                    {
                        "role": "user",
                        "content": "No tool calls found in the response",
                        "extra": {"interrupt_type": "FormatError"},
                    }
                )
                calls += 1
            output = [
                {
                    "type": "function_call",
                    "name": "bash",
                    "call_id": ident,
                    "arguments": json.dumps({"command": cmd}),
                }
            ]
            if item == 2:
                output.append({"type": "message", "content": [{"text": "Done."}]})
            messages.append({"output": output, "usage": usage})
            calls += 1
            if item != 2:
                raw = delta if item == 1 else ""
                messages.append(
                    {
                        "type": "function_call_output",
                        "call_id": ident,
                        "output": "short",
                        "extra": {"returncode": 0, "raw_output": raw},
                    }
                )
    if changed:
        sequence[0] += "unexpected"
    messages.append(
        {
            "role": "exit",
            "content": sequence[-1],
            "extra": {
                "submission": sequence[-1],
                "prompt_records": records,
                "step_patches": steps,
                "sequential_patches": sequence,
            },
        }
    )
    return {
        "instance_id": "instance_repo__name-" + "0" * 40,
        "run": 1,
        "input_tokens": 3 * calls,
        "cached_input_tokens": 0,
        "output_tokens": calls,
        "cost_usd": 1.0,
        "api_calls": calls,
        "delivered_prompt_order": users,
        "status": "successful",
        "reward": 1.0,
        "resolved": True,
        "exit_status": "Submitted",
        "submission": sequence[-1],
        "messages": json.dumps(messages),
    }


class Transfer(unittest.TestCase):
    def test_final_only(self):
        row = account(1, history())
        self.assertEqual(row["b"]["calls"], 9)
        self.assertEqual(row["b"]["third_calls"], 3)
        self.assertEqual(row["preview"]["calls"], 1)
        self.assertEqual(row["preflight"]["calls"], 2)
        self.assertEqual(row["preview"]["full_raw"], 1)
        self.assertEqual(row["preview"]["full_display"], 0)
        self.assertEqual(row["preview"]["last_text"], 1)

    def test_incomplete(self):
        for n in (1, 2):
            row = account(1, history(n))
            self.assertEqual(row["b"]["calls"], 3 * n)
            self.assertEqual(row["preview"]["calls"], 0)
            self.assertEqual(row["preflight"]["calls"], 0)
            self.assertEqual(row["preflight"]["lost"], 0)

    def test_mismatch(self):
        row = account(1, history(changed=True))
        for key in ("preview", "preflight"):
            self.assertEqual(row[key]["calls"], 0)
            self.assertEqual(row[key]["lost"], 1)
            self.assertEqual(row[key]["unverified"], 1)

    def test_error(self):
        row = account(1, history(no_tool=True))
        self.assertEqual(row["b"]["calls"], 10)
        self.assertEqual(row["b"]["count_mismatch"], 0)
        self.assertEqual(row["b"]["price_mismatch"], 0)
        self.assertEqual(row["preview"]["calls"], 2)
        self.assertEqual(row["preflight"]["calls"], 3)


if __name__ == "__main__":
    unittest.main()
