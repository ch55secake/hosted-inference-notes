"""Synthetic fixtures for provenance, pairing, accounting and decision math."""

import random
import unittest
from collections import Counter
from hashlib import sha256
from itertools import product

from opus import OPUS
from policy import chord, compare, effort, mix, percentile, stability
from records import TICKS, Run, Tokens, opus_cost, pair_count, provenance, tools
from source import MODEL, development, trace_name, verify
from verify import envelope


def model_result(session, output, local=2, model=OPUS):
    usage = {
        "inputTokens": 10,
        "cacheCreationInputTokens": 20,
        "cacheReadInputTokens": 50,
        "outputTokens": output,
        "costUSD": 0.1,
        "canonicalModel": model,
    }
    return {
        "type": "result",
        "session_id": session,
        "modelUsage": {model: usage},
        "total_cost_usd": 0.1,
        "usage": {
            "input_tokens": 1,
            "cache_creation_input_tokens": 2,
            "cache_read_input_tokens": 3,
            "output_tokens": local,
        },
    }


def trace(*output):
    events = [{"type": "assistant", "message": {"model": OPUS}}]
    events.extend(model_result("s", x) for x in output)
    return {
        "info": {
            "model": OPUS,
            "effort": "low",
            "claude_shell_command": "--model " + OPUS + " --effort low",
        },
        "claude_json_events": events,
        "usage": events[-1].get("usage", {}),
    }


class InputTests(unittest.TestCase):
    def test_owner(self):
        a = development("SomeUser__a.123abcd")
        self.assertEqual(a, development("someuser__b.abcdef1"))

    def test_path(self):
        with self.assertRaises(ValueError):
            trace_name("testgen", "../escape__x.123abcd")
        with self.assertRaises(ValueError):
            trace_name("../bad", "ok__good.123abcd")

    def test_sha(self):
        spec = {"size": 2, "sha256": sha256(b"ok").hexdigest()}
        self.assertEqual(verify(b"ok", spec), b"ok")
        for data in (b"no", b"x"):
            with self.assertRaises(ValueError):
                verify(data, spec)

    def test_pairing(self):
        c = Counter()
        calls = [(1, "ok", {}), (2, "dup", {}), (3, "dup", {}), (4, "late", {}), (5, "miss", {})]
        returns = [(2, "ok", {}), (8, "dup", {}), (0, "late", {}), (10, "extra", {})]
        self.assertEqual(pair_count(calls, returns, c), {"ok"})
        self.assertEqual(c["unpaired_calls"], 4)
        self.assertEqual(c["unpaired_receipts"], 3)

    def test_nonzero_receipt_and_separate_change(self):
        c = Counter()
        output = "\u2603\n"
        d = {
            "messages": [
                {
                    "role": "assistant",
                    "tool_calls": [{"id": "q", "function": {"arguments": '{"command":"inert"}'}}],
                },
                {
                    "role": "tool",
                    "tool_call_id": "q",
                    "content": f"<returncode>2</returncode>\n<output>\n{output}</output>",
                },
            ],
            "codex_events": [
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": "inert",
                        "exit_code": 2,
                        "aggregated_output": output,
                        "id": "q",
                    },
                },
                {"type": "item.completed", "item": {"type": "file_change"}},
            ],
        }
        tools(d, MODEL, c)
        self.assertEqual(
            (
                c["id_paired"],
                c["exact_command_output"],
                c["separate_file_changes"],
                c["nonzero_exit"],
            ),
            (1, 1, 1, 1),
        )

    def test_mixed_model_and_launch(self):
        d = trace(5)
        self.assertTrue(provenance(d, OPUS, "low", Counter()))
        self.assertFalse(provenance(d, OPUS, "high", Counter()))
        d["claude_json_events"].insert(
            1, {"type": "assistant", "message": {"model": "another-version"}}
        )
        self.assertFalse(provenance(d, OPUS, "low", Counter()))
        d = trace(3)
        d["claude_json_events"][-1]["modelUsage"][OPUS]["canonicalModel"] = "different"
        self.assertFalse(provenance(d, OPUS, "low", Counter()))

    def test_no_fabricated_completion(self):
        self.assertFalse(provenance(trace(), OPUS, "low", Counter()))
        self.assertIsNone(opus_cost(trace(), Counter()))

    def test_nested_tool(self):
        c = Counter()
        d = {
            "claude_json_events": [
                {
                    "type": "assistant",
                    "parent_tool_use_id": "p",
                    "message": {"content": [{"type": "tool_use", "id": "child"}]},
                },
                {
                    "type": "user",
                    "message": {
                        "content": [
                            {"type": "tool_result", "tool_use_id": "child", "is_error": True}
                        ]
                    },
                },
            ],
            "messages": [],
        }
        tools(d, OPUS, c)
        self.assertEqual((c["nested_calls"], c["id_paired"], c["is_error"]), (1, 1, 1))


class AccountingTests(unittest.TestCase):
    def test_prices(self):
        t = Tokens(1_000_000, 1_000_000, 1_000_000)
        self.assertEqual(t.price(MODEL) / TICKS, 48.4)
        self.assertEqual(t.price(OPUS) / TICKS, 24.2)
        self.assertEqual(t.price(OPUS, False) / TICKS, 28)
        with self.assertRaises(ValueError):
            Tokens(3, -2, 0).price(OPUS)

    def test_repetition_and_changed_snapshot(self):
        for values in [(12, 12), (4, 12)]:
            c = Counter()
            bill, _, top, repeated, cli = opus_cost(trace(*values), c)
            self.assertEqual(bill, Tokens(30, 50, 12).price(OPUS))
            self.assertEqual(repeated, sum(Tokens(30, 50, x).price(OPUS) for x in values))
            self.assertEqual(c["changing_snapshot_sessions"], int(values[0] != values[1]))
            self.assertEqual(top, Tokens(3, 3, 2).price(OPUS))
            self.assertEqual(cli, 0.1)

    def test_two_sessions(self):
        d = trace(7, 7)
        d["claude_json_events"].append(model_result("next", 8))
        a = opus_cost(d, Counter())
        self.assertEqual(a[0], Tokens(60, 100, 15).price(OPUS))

    def test_two_models_once(self):
        d = trace(2)
        result = d["claude_json_events"][-1]
        result["modelUsage"].update(model_result("s", 3, model="older")["modelUsage"])
        result["total_cost_usd"] = 0.2
        c = Counter()
        a = opus_cost(d, c)
        self.assertEqual(a[0], Tokens(60, 100, 5).price(OPUS))
        self.assertEqual(c["reported_cost_mismatch"], 0)
        self.assertFalse(provenance(d, OPUS, "low", c))


class RoutingTests(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(effort(40960), "low")
        self.assertEqual(effort(40961), "medium")
        for x in (True, -1, 4.3):
            with self.assertRaises(ValueError):
                effort(x)

    def test_four_settings(self):
        got = mix([1, 2, 3, 4], [3, 3, 8, 7], 2)
        self.assertEqual(got, (5.5, 0, 2, 0.5))
        self.assertIsNone(mix([5, 4], [1, 2], 3))
        self.assertEqual(mix([2, 2], [3, 3], 2), (3, 0, 0, 0.0))

    def test_grid_exhaustive(self):
        # Integer costs in 0..2 and integer budgets imply any active segment
        # has a vertex at a multiple of 1/2. Enumerate all three-way half mixes.
        for costs in product(range(3), repeat=3):
            for grades in product(range(3), repeat=3):
                for budget in range(3):
                    expected = max(
                        (
                            (grades[i] + grades[j]) / 2
                            for i in range(3)
                            for j in range(3)
                            if costs[i] + costs[j] <= 2 * budget
                        ),
                        default=None,
                    )
                    row = mix(costs, grades, budget)
                    self.assertEqual(row[0] if row else None, expected)
                    self.assertEqual(envelope(costs, grades, budget), expected)

    def test_unequal_upgrade_costs(self):
        # Half of projects get medium but require three quarters of its additional spend.
        small = {"n": 1, "delta_cost": 1, "delta_q": 1}
        large = {"n": 1, "delta_cost": 3, "delta_q": 2}
        val = chord(small, large, {"gap": -0.2})
        self.assertAlmostEqual(val["weight"], 0.75)
        self.assertAlmostEqual(val["lift"], -0.125)
        self.assertAlmostEqual(val["additional_frontier"], 0.075)

    def test_owner_resampling_matches_direct_replay(self):
        keys = [
            "a__project.123abcd",
            "a__other.123abcd",
            "b__another.123abcd",
            "c__smaller.123abcd",
        ]
        levels = ("low", "medium", "high")
        panel = {
            k: {
                level: Run(5 + ((i + idx) % 4), 10 + idx * (i + 1), 0, 0, 0, True)
                for idx, level in enumerate(levels)
            }
            for i, k in enumerate(keys)
        }
        route = {k: levels[i % 2] for i, k in enumerate(keys)}
        actual = stability(panel, keys, levels, route, draws=100)
        rng = random.Random(32026)
        values = []
        for _ in range(100):
            labels = ["abc"[rng.randrange(3)] for _ in range(3)]
            sample = [k for label in labels for k in keys if k.startswith(label)]
            values.append(compare(panel, sample, levels, route)["gap"])
        self.assertAlmostEqual(actual["p025"], percentile(sorted(values), 0.025))
        self.assertAlmostEqual(actual["p975"], percentile(sorted(values), 0.975))
        self.assertEqual(actual["owners"], 3)


if __name__ == "__main__":
    unittest.main()
