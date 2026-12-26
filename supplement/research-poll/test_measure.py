import json
import unittest
from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from estimate import interval
from measure import Reply, Turn, atif, header, make_turn, measure, native

NOW = datetime.now(UTC)
RUN = "Chunk ID: abc123\nWall time: 0.9999 seconds\nProcess running with session ID 71\nOriginal token count: 0\nOutput:\n"
EXIT = "Chunk ID: 44df\nWall time: 0.0000 seconds\nProcess exited with code -1\nOriginal token count: 1\nOutput:\nX"
LAUNCH = Turn("exec", None, None, 1000, header(RUN), NOW, "blocked")
POLL = Turn("poll", 71, None, 300, header(EXIT), NOW + timedelta(seconds=5), "sole")


def count(*items):
    return measure(items, Counter(solo_poll=sum(v.tool == "poll" for v in items)))


def record(i, args, tool, result):
    return {
        "source": "agent",
        "llm_call_count": 1,
        "model_name": "gpt-6.3-astra",
        "message": "",
        "tool_calls": [
            {"function_name": tool, "arguments": args, "tool_call_id": str(i)}
        ],
        "observation": {"results": [{"content": result, "source_call_id": str(i)}]},
    }


def raw(*middle):
    return json.dumps(
        {
            "agent": {
                "name": "codex",
                "version": "0.177.1",
                "model_name": "gpt-6.3-astra",
            },
            "steps": [
                record(1, {}, "exec_command", RUN),
                *middle,
                record(2, {"session_id": 71, "chars": ""}, "write_stdin", EXIT),
            ],
        }
    ).encode()


def receipt(call, prose=False):
    return make_turn(
        [{"function_name": "write_stdin", "arguments": call, "tool_call_id": "2"}],
        [{"content": EXIT, "source_call_id": "2"}],
        prose,
        False,
        None,
        "sole",
        Counter(),
        {"2"},
    )


class Measurement(unittest.TestCase):
    def test_boundary(self):
        a = count(LAUNCH, POLL)
        self.assertEqual(
            (a["sole_exit"], a["sole_zero"], a["sole_within_5"], a["sole_same_yield"]),
            (1, 1, 1, 0),
        )
        self.assertEqual(a["sole_within_1"], 0)
        self.assertEqual(a["relaxed_aligned"], 1)
        self.assertEqual(
            count(LAUNCH, replace(POLL, time=NOW - timedelta(seconds=1)))[
                "sole_clock_missing"
            ],
            1,
        )
        self.assertEqual(
            count(LAUNCH, replace(POLL, time=None))["sole_clock_missing"], 1
        )

    def test_body(self):
        self.assertIsNone(header("text\n" + RUN))
        self.assertFalse(header(RUN + " ").silent)
        self.assertFalse(header(RUN.replace("count: 0", "count: 1")).silent)
        self.assertIsNone(header(RUN[:-1]))
        self.assertEqual(header(RUN + EXIT).state, "running")
        self.assertEqual(header(EXIT).state, "exit")
        self.assertEqual(header(RUN).wall, 999900)
        self.assertIsNone(header(None))

    def test_user(self):
        c = Counter()
        data = raw({"source": "user", "message": "Stop"})
        self.assertFalse(measure(atif(data, c), c)["relaxed_exit"])

    def test_status(self):
        for content, ok in (
            ("<command_sessions>running 71</command_sessions>", 1),
            ("<command_sessions>running 71 72</command_sessions>", 0),
            ("<command_sessions>running 7</command_sessions>", 0),
        ):
            c = Counter()
            events = atif(raw({"source": "system", "message": content}), c)
            self.assertEqual(measure(events, c)["sole_exit"], ok)
            self.assertEqual(c["relaxed_exit"], 1)
            self.assertEqual(c["calls"], 2)

    def test_types(self):
        values = {"session_id": 71, "chars": ""}
        self.assertEqual(receipt(values).tool, "poll")
        self.assertFalse(receipt(values, True).tool)
        for k, v in (
            ("session_id", True),
            ("session_id", "71"),
            ("chars", "x"),
            ("chars", None),
            ("extra", 1),
            ("max_output_tokens", False),
            ("yield_time_ms", -1),
        ):
            self.assertFalse(receipt(dict(values, **{k: v})).tool)

    def test_alternatives(self):
        self.assertFalse(count(LAUNCH, replace(POLL, limit=1))["sole_exit"])
        self.assertFalse(count(LAUNCH, replace(POLL, request=7))["sole_aligned"])
        self.assertFalse(count(LAUNCH, Turn(), POLL)["sole_aligned"])
        self.assertEqual(count(LAUNCH, replace(POLL, receipt=None))["sole_unknown"], 1)
        self.assertEqual(
            count(replace(LAUNCH, receipt=header(RUN + "visible")), POLL)[
                "speaking_exit"
            ],
            1,
        )

    def test_chain(self):
        later = replace(POLL, transition="none")
        active = replace(POLL, receipt=header(RUN))
        c = count(LAUNCH, active, later)
        self.assertEqual(c["sole_active"], 1)
        self.assertEqual(c["sole_chain_exit_polls"], 2)
        self.assertEqual(c["sole_exit"], 0)
        changed = replace(active, receipt=Reply("running", 71, 1, False))
        self.assertEqual(count(LAUNCH, changed, later)["sole_chain_exits"], 0)
        self.assertEqual(count(LAUNCH, active, POLL)["sole_chain_exits"], 0)

    def test_colliding_ids(self):
        data = json.loads(raw())
        data["steps"][0]["tool_calls"][0]["tool_call_id"] = "2"
        c = Counter()
        self.assertFalse(measure(atif(json.dumps(data), c), c)["relaxed_exit"])

    def test_token_boundaries(self):
        def stream(plus):
            events = [
                ("session_meta", {"cli_version": "0.166.0"}),
                ("turn_context", {"model": "openai/gpt-6.3-astra"}),
            ]
            for i, (name, out, args) in enumerate(
                [
                    ("exec_command", RUN, {}),
                    ("write_stdin", EXIT, {"session_id": 71, "chars": ""}),
                ]
            ):
                if i:
                    events.extend(plus)
                events.extend(
                    [
                        (
                            "response_item",
                            {
                                "type": "function_call",
                                "call_id": str(i),
                                "name": name,
                                "arguments": json.dumps(args),
                            },
                        ),
                        ("token_usage_record", {"response_id": str(i)}),
                        (
                            "response_item",
                            {
                                "type": "function_call_output",
                                "call_id": str(i),
                                "output": out,
                            },
                        ),
                        ("event_msg", {"type": "token_count"}),
                    ]
                )
            return "\n".join(
                json.dumps({"type": k, "payload": v}) for k, v in events
            ).encode()

        for middle, ok in (
            ([], 1),
            ([("response_item", {"type": "message", "role": "assistant"})], 0),
            ([("response_item", {"type": "message", "role": "user"})], 0),
            ([("token_usage_record", {"response_id": "3"})], 0),
        ):
            c = Counter()
            self.assertEqual(
                measure(native(stream(middle), c), c, native_log=True)["relaxed_exit"],
                ok,
            )
            self.assertEqual(c["sole_exit"], 0)

    def test_cluster(self):
        vals = interval([Counter(num=1, den=2), Counter(num=0, den=1)], "num", "den")
        self.assertEqual(vals["ci95"], [0.0, 50.0])
        self.assertEqual(vals["delete_one"], [0.0, 50.0])
        blank = interval([Counter()], "num", "den")
        self.assertIsNone(blank["ci95"])
        self.assertEqual(blank["undefined"], 10000)


if __name__ == "__main__":
    unittest.main()
