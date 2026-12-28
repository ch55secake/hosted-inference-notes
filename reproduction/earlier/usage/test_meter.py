"""Synthetic streaming and masking tests. No private cache or network is needed."""

import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import meter
from meter import MODEL, Incomplete, Meter
from replay import hidden, project, single
from report import metrics, tail


def counts(fresh=5, short=3, long=7, read=11, output=13):
    return {
        "input_tokens": fresh,
        "output_tokens": output,
        "cache_creation_input_tokens": short + long,
        "cache_read_input_tokens": read,
        "cache_creation": {
            "ephemeral_5m_input_tokens": short,
            "ephemeral_1h_input_tokens": long,
        },
        "service_tier": "standard",
        "inference_geo": "global",
        "speed": "standard",
    }


def assistant(sid="session", request="request", message="message", child=False, **opts):
    return {
        "type": "assistant",
        "session_id": sid,
        "uuid": "delivery",
        "request_id": request,
        "parent_tool_use_id": "child_link" if child else None,
        "message": {"id": message, "model": MODEL, "usage": counts(**opts)},
    }


def result(sid="session", uuid="end", **opts):
    u = counts(**opts)
    return {
        "type": "result",
        "session_id": sid,
        "uuid": uuid,
        "usage": u,
        "total_cost_usd": 999,
        "modelUsage": {
            MODEL: {
                "inputTokens": u["input_tokens"],
                "outputTokens": u["output_tokens"],
                "cacheCreationInputTokens": u["cache_creation_input_tokens"],
                "cacheReadInputTokens": u["cache_read_input_tokens"],
                "webSearchRequests": 0,
                "provider": "firstParty",
                "costBasis": "list",
                "canonicalModel": MODEL,
                "costUSD": 123,
            }
        },
    }


def charge(events, mode="parity"):
    m = Meter(mode)
    for e in events:
        m.add(e)
    return m.finish()


EXPECTED = 5 * 4000 + 3 * 5000 + 7 * 8000 + 11 * 200 + 13 * 20000


class SessionTests(unittest.TestCase):
    def test_correct_price(self):
        out = charge([assistant(), result()])
        self.assertEqual(out["nanodollars"], EXPECTED)
        self.assertEqual(out["estimate_usd"], "0.000353200")
        self.assertEqual(out["requests"], 1)

    def test_masked_prices(self):
        events = list(project([assistant(), result()]))
        serialized = json.dumps(events)
        self.assertNotIn("costUSD", serialized)
        self.assertNotIn("total_cost_usd", serialized)
        local = hidden(events[-1], "fallback")
        self.assertNotIn("modelUsage", local)
        masked = hidden(events[-1], "requests")
        self.assertNotIn("input_tokens", masked["usage"])
        self.assertEqual(
            charge([events[0], local], "fallback")["nanodollars"], EXPECTED
        )

    def test_whitelist(self):
        msg = assistant()
        msg["message"]["content"] = "private text"
        msg["task_description"] = "secret"
        msg["message"]["usage"]["iterations"] = [{"content": "internal"}]
        string = json.dumps(list(project([msg])))
        self.assertNotIn("private", string)
        self.assertNotIn("secret", string)
        self.assertNotIn("internal", string)

    def test_duplicate_turns(self):
        a, b = assistant(), result()
        events = [a, {**a, "uuid": "delivery-2"}, b] * 2
        self.assertEqual(charge(events), charge([a, b]))

    def test_shared_ids_distinct_sessions(self):
        both = charge([assistant(), result(), assistant("s2"), result("s2")])
        self.assertEqual(both["nanodollars"], 2 * EXPECTED)
        self.assertEqual(both["sessions"], 2)

    def test_repeated_results_have_distinct_locals(self):
        a = assistant()
        b = assistant(request="next", message="another")
        end = result(uuid="next_result")
        end["modelUsage"] = result(fresh=10, short=6, long=14, read=22, output=26)[
            "modelUsage"
        ]
        events = [a, result(), b, end]
        self.assertEqual(charge(events)["nanodollars"], 2 * EXPECTED)
        with self.assertRaisesRegex(Incomplete, "multiple_results"):
            charge(events, "fallback")

    def test_unsupported_tariff(self):
        for key, value in (
            ("inference_geo", "us"),
            ("inference_geo", "not_available"),
            ("speed", "fast"),
            ("service_tier", "priority"),
        ):
            a = assistant()
            a["message"]["usage"][key] = value
            with self.assertRaisesRegex(Incomplete, "unsupported"):
                charge([a, result()])

    def test_assistant_speed_unspecified(self):
        a = assistant()
        del a["message"]["usage"]["speed"]
        self.assertEqual(charge([a, result()])["nanodollars"], EXPECTED)

    def test_bad_result_tariff(self):
        for field, value in (
            ("webSearchRequests", 1),
            ("costBasis", "discount"),
            ("provider", "other"),
            ("canonicalModel", "other"),
        ):
            r = result()
            r["modelUsage"][MODEL][field] = value
            with self.assertRaisesRegex(Incomplete, "unsupported"):
                charge([assistant(), r])

    def test_mixed_model(self):
        r = result()
        r["modelUsage"]["another"] = {}
        with self.assertRaisesRegex(Incomplete, "mixed"):
            charge([assistant(), r])

    def test_model_mismatch(self):
        a = assistant()
        a["message"]["model"] = "other"
        with self.assertRaisesRegex(Incomplete, "unsupported_model"):
            charge([a, result()])

    def test_non_integer_and_negative(self):
        for bad in (True, None, 2.3, -1):
            a = assistant()
            a["message"]["usage"]["input_tokens"] = bad
            with self.assertRaisesRegex(Incomplete, "invalid_count"):
                charge([a, result()])

    def test_broken_partition(self):
        a = assistant()
        a["message"]["usage"]["cache_creation_input_tokens"] += 1
        with self.assertRaisesRegex(Incomplete, "bad_write_partition"):
            charge([a, result()])

    def test_count_overflow(self):
        with self.assertRaisesRegex(Incomplete, "impossible_write_partition"):
            charge([assistant(long=12), result()], "requests")

    def test_request_and_message_collision(self):
        for other in (
            assistant(fresh=6),
            assistant(message="different"),
            assistant(request="different"),
        ):
            with self.assertRaisesRegex(Incomplete, "conflict"):
                charge([assistant(), other, result()])

    def test_conflicting_result(self):
        with self.assertRaisesRegex(Incomplete, "result_conflict"):
            charge([assistant(), result(), result(fresh=6)])

    def test_missing_evidence(self):
        for events in (
            [],
            [assistant()],
            [result()],
            [assistant(request=None), result()],
        ):
            with self.assertRaises(Incomplete):
                charge(events)

    def test_loss_alarm(self):
        events = [assistant(long=2), result()]
        with self.assertRaisesRegex(Incomplete, "ttl_mismatch"):
            charge(events)
        self.assertEqual(charge(events, "requests")["nanodollars"], EXPECTED - 5 * 3000)

    def test_partial_output_not_used(self):
        events = [assistant(output=0), result()]
        self.assertEqual(charge(events)["nanodollars"], EXPECTED)
        self.assertEqual(charge(events, "fallback")["nanodollars"], EXPECTED)

    def test_guarded_underestimate_is_possible(self):
        events = [assistant(), result()]
        events[-1]["modelUsage"][MODEL]["outputTokens"] += 99
        self.assertEqual(charge(events, "fallback")["nanodollars"], EXPECTED)
        self.assertEqual(
            charge(events, "requests")["nanodollars"], EXPECTED + 99 * 20_000
        )

    def test_children_reject_fallback(self):
        attention = {
            "type": "system",
            "session_id": "session",
            "subtype": "task_progress",
            "usage": {"total_tokens": 100},
        }
        for events in (
            [assistant(child=True), result()],
            [assistant(), attention, result()],
            [assistant(), {**result(), "subagent_stats": {"spawned": 1}}],
        ):
            self.assertEqual(charge(events)["nanodollars"], EXPECTED)
            with self.assertRaisesRegex(Incomplete, "child_evidence"):
                charge(events, "fallback")

    def test_corruption_stress(self):
        sample = [
            assistant(),
            assistant(message="m2", request="r2", long=2),
            result(fresh=10, short=6, long=9, read=22, output=26),
        ]
        sample[-1]["total_cost_usd"] = (2 * EXPECTED - 5 * 8000) / 1e9
        report = single(sample)
        self.assertEqual(report["stress"]["conflict"]["requests"][0], "abstained")
        self.assertEqual(report["stress"]["missing"]["parity"][0], "abstained")
        self.assertEqual(report["stress"]["replay_stream"]["parity"][0], "unchanged")

    def test_bad_document_returns_no_payload(self):
        out = io.StringIO()
        with (
            patch(
                "sys.stdin", io.TextIOWrapper(io.BytesIO(b"not-json-private-content\n"))
            ),
            patch("sys.argv", ["meter.py"]),
            redirect_stdout(out),
        ):
            self.assertEqual(meter.main(), 2)
        self.assertEqual(json.loads(out.getvalue()), {"abstain": "malformed_event"})

    def test_tie_break_and_denominator(self):
        data = [
            {"target": 200, "tie": i, "estimators": {"m": {"error": "abstain"}}}
            for i in reversed(range(11))
        ]
        self.assertEqual([r["tie"] for r in tail(data)], [0, 1])
        m = metrics(data, "m")
        self.assertIsNone(m["weighted_absolute_error"])
        self.assertEqual(m["reported"], 0)


if __name__ == "__main__":
    unittest.main()
