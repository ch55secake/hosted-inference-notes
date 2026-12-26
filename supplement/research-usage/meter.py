"""Offline Claude Code JSONL meter for standard, global Opus 5.5.

No network, API key or SDK. Read events in order from stdin. Write a single
numeric result, or a short abstention reason with status 2. Never log payloads.
"""

import argparse
import json
import sys
from dataclasses import dataclass, field
from typing import NamedTuple

MODEL = "claude-opus-5-5"


class Incomplete(ValueError):
    """This input is outside the estimator's supported domain."""


def need(condition, reason):
    if not condition:
        raise Incomplete(reason)


def identifier(value):
    need(isinstance(value, str) and 0 < len(value) <= 512, "missing_id")
    return value


def nonnegative(value):
    need(type(value) is int and value >= 0, "missing_or_invalid_count")
    return value


class Usage(NamedTuple):
    fresh: int
    write: int
    read: int
    output: int
    long: int

    def price(self):
        need(0 <= self.long <= self.write, "impossible_write_partition")
        return standard(self[:4], self.long)


def standard(counts, long):
    """Nanodollars at 26 December 2026 first-party standard global rates."""
    fresh, write, read, output = counts
    return 4000 * fresh + 5000 * write + 200 * read + 20000 * output + 3000 * long


def tariff(data, assistant):
    need(data.get("service_tier") == "standard", "unsupported_service")
    need(data.get("inference_geo") == "global", "unsupported_geography")
    need(
        data.get("speed") == "standard" or (assistant and data.get("speed") is None),
        "unsupported_speed",
    )
    extra = data.get("server_tool_use") or {}
    need(not extra.get("web_search_requests"), "unsupported_search")


def usage(data):
    split = data.get("cache_creation") or {}
    short = nonnegative(split.get("ephemeral_5m_input_tokens"))
    long = nonnegative(split.get("ephemeral_1h_input_tokens"))
    counts = Usage(
        *(
            nonnegative(data.get(k))
            for k in (
                "input_tokens",
                "cache_creation_input_tokens",
                "cache_read_input_tokens",
                "output_tokens",
            )
        ),
        long,
    )
    need(short + long == counts.write, "bad_write_partition")
    return counts


def snapshot(event):
    models = event.get("modelUsage") or {}
    need(set(models) == {MODEL}, "missing_or_mixed_aggregate")
    model = models[MODEL]
    need(
        model.get("provider") == "firstParty" and model.get("costBasis") == "list",
        "unsupported_basis",
    )
    need(model.get("canonicalModel") in (None, MODEL), "unsupported_model")
    need(model.get("webSearchRequests") == 0, "unsupported_search")
    return tuple(
        nonnegative(model.get(k))
        for k in (
            "inputTokens",
            "cacheCreationInputTokens",
            "cacheReadInputTokens",
            "outputTokens",
        )
    )


@dataclass
class Session:
    requests: dict = field(default_factory=dict)
    results: dict = field(default_factory=dict)
    messages: dict = field(default_factory=dict)
    child: bool = False
    deliveries: int = 0
    repeated: int = 0
    occurrence_long: int = 0

    def add(self, e, mode):
        kind = e.get("type")
        if kind == "system":
            self.child = True
            return
        if kind == "assistant":
            m = e["message"]
            need(m.get("model") == MODEL, "unsupported_model")
            u = m.get("usage") or {}
            tariff(u, True)
            counts = usage(u)
            rid = identifier(e.get("request_id"))
            child = bool(e.get("parent_tool_use_id"))
            self.child |= child
            message = identifier(m.get("id"))
            need(self.messages.setdefault(message, rid) == rid, "message_conflict")
            record = (message, child, counts)
            need(self.requests.setdefault(rid, record) == record, "request_conflict")
            self.deliveries += 1
            self.occurrence_long += counts.long
            return
        local = e.get("usage") or {}
        tariff(local, False)
        self.child |= bool((e.get("subagent_stats") or {}).get("spawned"))
        key = identifier(e.get("uuid"))
        model = None if mode == "fallback" else snapshot(e)
        raw = None if mode == "requests" else usage(local)
        payload = (model, raw)
        if key in self.results:
            self.repeated += 1
        need(self.results.setdefault(key, payload) == payload, "result_conflict")

    def inspect(self, mode):
        need(self.results, "missing_result")
        need(self.requests, "missing_requests")
        counts, local = next(reversed(self.results.values()))
        if mode == "fallback":
            need(len(self.results) == 1, "multiple_results")
            need(not self.child, "child_evidence")
            for index in (0, 1, 2, 4):
                need(
                    sum(rec[2][index] for rec in self.requests.values())
                    == local[index],
                    "input_mismatch",
                )
            return local
        long = sum(rec[2].long for rec in self.requests.values())
        need(long <= counts[1], "impossible_write_partition")
        if mode == "parity":
            need(
                long == sum(pair[1].long for pair in self.results.values()),
                "ttl_mismatch",
            )
        return Usage(*counts, long)


@dataclass
class Meter:
    """Retains numeric counters and local identifiers only. Close after the last event."""

    mode: str = "parity"
    sessions: dict = field(default_factory=dict)

    def __post_init__(self):
        need(self.mode in ("requests", "parity", "fallback"), "unsupported_mode")

    def add(self, event):
        kind = event.get("type")
        if kind not in ("assistant", "result") and not (
            kind == "system"
            and event.get("subtype") in ("task_progress", "task_notification")
            and event.get("usage")
        ):
            return
        sid = identifier(event.get("session_id"))
        if sid not in self.sessions:
            self.sessions[sid] = Session()
        self.sessions[sid].add(event, self.mode)

    def finish(self):
        need(self.sessions, "no_sessions")
        values = [s.inspect(self.mode) for s in self.sessions.values()]
        used = Usage(*(sum(col) for col in zip(*values, strict=True)))
        fee = used.price()
        return {
            "mode": self.mode,
            "sessions": len(values),
            "requests": sum(len(x.requests) for x in self.sessions.values()),
            "children_observed": any(s.child for s in self.sessions.values()),
            "usage": used._asdict(),
            "nanodollars": fee,
            "estimate_usd": f"{fee // 1_000_000_000}.{fee % 1_000_000_000:09d}",
            "uses_session_counters": self.mode != "fallback",
        }


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--mode", choices=("parity", "requests", "fallback"), default="parity"
    )
    meter = Meter(args.parse_args().mode)
    try:
        for line in sys.stdin.buffer:
            if line.strip():
                meter.add(json.loads(line))
        result = meter.finish()
    except Incomplete as exc:
        print(json.dumps({"abstain": str(exc)}))
        return 2
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        UnicodeError,
        RecursionError,
    ):
        print(json.dumps({"abstain": "malformed_event"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
