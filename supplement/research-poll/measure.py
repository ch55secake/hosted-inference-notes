"""Measure consecutive visible actions. Never execute or reproduce a terminal body."""

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = HERE.parent / "research-frontier"
NATIVE = HERE.parent / "research-judge"
MODEL = "gpt-6.3-astra"
TIMES = (1, 5, 10, 30, 300)
PANELS = ("dev", "test", "native-dev", "native-test")
DIRECT = re.compile(
    r"\AChunk ID: [a-zA-Z0-9_-]+\nWall time: ([0-9]+(?:\.[0-9]+)?) seconds\n"
    r"Process (?:running with session ID ([0-9]+)|exited with code (-?[0-9]+))\n"
    r"Original token count: ([0-9]+)\nOutput:\n"
)


def load_jsonl(path):
    return [json.loads(s) for s in path.read_bytes().splitlines() if s]


def micros(s):
    v = Decimal(s) * 1_000_000
    assert v == int(v)
    return int(v)


@dataclass(frozen=True)
class Reply:
    state: str
    session: int | None
    wall: int
    silent: bool


def header(body):
    if not isinstance(body, str) or not (m := DIRECT.match(body)):
        return None
    return Reply(
        "running" if m[2] else "exit",
        int(m[2]) if m[2] else None,
        micros(m[1]),
        m[4] == "0" and m.end() == len(body),
    )


@dataclass(frozen=True)
class Turn:
    tool: str = ""
    request: int | None = None
    limit: int | None = None
    budget: int | None = None
    receipt: Reply | None = None
    time: datetime | None = None
    transition: str = ""


def timestamp(value):
    return datetime.fromisoformat(value) if value else None


def is_natural(x):
    return type(x) is int and x >= 0


def make_turn(
    calls, replies, prose, control, timestamp_value, transition, counts, unique
):
    """Require a unique call and receipt. Extra actions preclude singleton credit."""
    for call in calls:
        if call.get("function_name") == "write_stdin":
            counts["writes"] += 1
            if (call.get("arguments") or {}).get("chars") == "":
                counts["empty"] += 1
        if call.get("function_name") == "exec_command":
            counts["executions"] += 1
    if len(calls) != 1 or control:
        return Turn()
    call = calls[0]
    name = call.get("function_name")
    args = call.get("arguments")
    key = call.get("tool_call_id")
    if name not in ("exec_command", "write_stdin") or not isinstance(args, dict):
        return Turn()
    if (
        not key
        or key not in unique
        or len(replies) != 1
        or replies[0].get("source_call_id") != key
    ):
        counts["unmatched"] += 1
        return Turn()
    if any(
        k in args and not is_natural(args[k])
        for k in ("max_output_tokens", "yield_time_ms")
    ):
        counts["invalid_limits"] += 1
        return Turn()
    if name == "exec_command":
        if args.get("tty", False) is not False:
            return Turn()
        tag = "exec"
        counts["solo_command"] += 1
    else:
        if (
            prose
            or args.get("chars") != ""
            or not is_natural(args.get("session_id"))
            or set(args) - {"session_id", "chars", "max_output_tokens", "yield_time_ms"}
        ):
            return Turn()
        tag = "poll"
        counts["solo_poll"] += 1
    rec = header(replies[0].get("content"))
    if not rec:
        counts["non_direct"] += 1
    return Turn(
        tag,
        args.get("session_id"),
        args.get("max_output_tokens"),
        args.get("yield_time_ms"),
        rec,
        timestamp(timestamp_value),
        transition,
    )


def atif(buf, c):
    t = json.loads(buf)
    assert t["agent"]["name"] == "codex" and t["agent"]["model_name"] == MODEL
    assert t["agent"]["version"] == "0.177.1"
    ids = Counter()
    result_ids = Counter()
    for s in t["steps"]:
        ids.update(a.get("tool_call_id") for a in s.get("tool_calls") or [])
        result_ids.update(
            a.get("source_call_id")
            for a in (s.get("observation") or {}).get("results") or []
        )
    unique = {i for i, n in ids.items() if n == 1 and result_ids[i] == 1}
    c["nonunique_ids"] += len(set(ids) | set(result_ids)) - len(unique)
    events = []
    between = []
    for s in t["steps"]:
        if s["source"] != "agent":
            between.append(s)
            continue
        assert s["model_name"] == MODEL and s["llm_call_count"] == 1
        c["calls"] += 1
        transition = "none"
        if between:
            if any(r["source"] != "system" for r in between):
                transition = "blocked"
            else:
                rec = events[-1].receipt if events else None
                expected = (
                    f"<command_sessions>running {rec.session}</command_sessions>"
                    if rec
                    else None
                )
                transition = (
                    "sole"
                    if len(between) == 1
                    and expected
                    and between[0].get("message") == expected
                    else "other"
                )
        events.append(
            make_turn(
                s.get("tool_calls") or [],
                (s.get("observation") or {}).get("results") or [],
                bool(s.get("message")),
                False,
                s.get("timestamp"),
                transition,
                c,
                unique,
            )
        )
        between = []
    return events


def native(buf, c):
    items = [json.loads(s) for s in buf.splitlines() if s]
    assert items[0]["type"] == "session_meta"
    assert items[0]["payload"]["cli_version"] == "0.166.0"
    contexts = [
        row["payload"]["model"] for row in items if row["type"] == "turn_context"
    ]
    assert contexts and all(v.removeprefix("openai/") == MODEL for v in contexts)
    ids, results, api = Counter(), Counter(), Counter()
    for row in items:
        v = row["payload"]
        if row["type"] == "response_item":
            if v.get("type") == "function_call":
                ids[v.get("call_id")] += 1
            if v.get("type") == "function_call_output":
                results[v.get("call_id")] += 1
        if row["type"] == "token_usage_record":
            api[v.get("response_id")] += 1
    unique = {i for i, n in ids.items() if n == 1 and results[i] == 1}
    c["nonunique_ids"] += len(set(ids) | set(results)) - len(unique)
    c["usage_records"] += sum(api.values())
    c["usage_distinct"] += len(api)
    c["bad_usage_id"] += int(None in api or len(api) != sum(api.values()))
    events = []
    calls = []
    receipts = []
    ts = None
    visible = control = False
    usage = 0
    for row in items:
        ty = row["type"]
        p = row["payload"]
        kind = p.get("type")
        if ty == "token_usage_record":
            usage += 1
            continue
        if ty == "event_msg" and kind == "token_count":
            c["calls"] += 1
            c["irregular"] += usage != 1
            events.append(
                make_turn(
                    calls,
                    receipts,
                    visible,
                    control or usage != 1,
                    ts,
                    "none",
                    c,
                    unique,
                )
            )
            calls = []
            receipts = []
            ts = None
            visible = control = False
            usage = 0
            continue
        if ty != "response_item":
            continue
        if kind == "function_call":
            try:
                args = json.loads(p["arguments"])
            except (TypeError, ValueError, KeyError):
                args = {}
                control = True
            if not isinstance(args, dict):
                args = {}
                control = True
            calls.append(
                {
                    "tool_call_id": p.get("call_id"),
                    "function_name": p.get("name"),
                    "arguments": args,
                }
            )
            ts = row.get("timestamp")
        elif kind == "function_call_output":
            if not calls:
                control = True
            receipts.append(
                {"source_call_id": p.get("call_id"), "content": p.get("output")}
            )
        elif kind == "message":
            if p.get("role") == "assistant":
                visible = True
            elif events or calls:
                control = True
        elif kind != "reasoning":
            control = True
    c["leftover"] += int(bool(usage or calls or receipts))
    return events


def delta_us(first, last):
    if first.time is None or last.time is None:
        return None
    delta = last.time - first.time
    return delta.days * 86400_000_000 + delta.seconds * 1_000_000 + delta.microseconds


def aligns(first, nxt):
    return (
        nxt.tool == "poll"
        and nxt.transition != "blocked"
        and first.receipt.session == nxt.request
    )


def measure(seq, c, *, native_log=False):
    for i, first in enumerate(seq):
        rec = first.receipt
        if first.tool != "exec" or not rec or rec.state != "running":
            continue
        c["running_launch"] += 1
        c["silent_launch"] += rec.silent
        nxt = seq[i + 1] if i + 1 < len(seq) else Turn()
        sole = not native_log and nxt.transition == "sole"
        group = "sole" if rec.silent else "speaking"
        if rec.silent:
            c["relaxed_eligible"] += 1
        if sole:
            c[group + "_eligible"] += 1
        if not aligns(first, nxt):
            continue
        if rec.silent:
            c["relaxed_aligned"] += 1
        if sole:
            c[group + "_aligned"] += 1
        if nxt.limit != first.limit:
            if rec.silent:
                c["limit_changes"] += 1
            continue
        tags = []
        if rec.silent:
            tags.append("relaxed")
        if sole:
            tags.append(group)
        for tag in tags:
            p = tag + "_"
            c[p + "compatible"] += 1
            if not nxt.receipt:
                c[p + "unknown"] += 1
                continue
            if nxt.receipt.state == "running":
                c[p + "active"] += 1
            else:
                c[p + "exit"] += 1
                c[p + "zero"] += nxt.receipt.wall == 0
                c[p + "same_yield"] += (
                    first.budget is not None and first.budget == nxt.budget
                )
                delta = delta_us(first, nxt)
                if delta is None or delta < 0:
                    c[p + "clock_missing"] += 1
                else:
                    limit = delta + nxt.receipt.wall
                    for v in TIMES:
                        c[p + "within_" + str(v)] += limit <= v * 1_000_000
            # An aligned chain continues only through silent replies from the same job.
            for j in range(i + 1, len(seq)):
                z = seq[j]
                if not aligns(first, z) or z.limit != first.limit or not z.receipt:
                    break
                if j > i + 1 and z.transition != "none":
                    break
                if z.receipt.state == "running" and z.receipt.session != rec.session:
                    break
                c[p + "chain_polls"] += 1
                if z.receipt.state == "exit":
                    c[p + "chain_exits"] += 1
                    c[p + "chain_exit_polls"] += j - i
                    break
                if not z.receipt.silent:
                    break
    c["sessions"] += 1
    for tag in ("sole", "relaxed", "speaking"):
        c[tag + "_hit_sessions"] += c[tag + "_exit"] > 0
        assert (
            c[tag + "_exit"] + c[tag + "_active"] + c[tag + "_unknown"]
            == c[tag + "_compatible"]
        )
        assert c[tag + "_exit"] <= c[tag + "_chain_exits"] <= c[tag + "_eligible"]
        assert c[tag + "_chain_polls"] <= c["solo_poll"]
    return c


def inputs(root, panel):
    is_native = panel.startswith("native-")
    if is_native:
        sessions = json.loads((NATIVE / "sessions.json").read_text())
        keys = (NATIVE / "cases.txt").read_text().splitlines()
        assert keys == list(sessions) and keys[:3] == ["case001", "case003", "case005"]
        chosen = keys[:3] if panel.endswith("dev") else keys[3:]
        for key in chosen:
            group = []
            for i, (length, digest) in enumerate(sessions[key], 1):
                buf = (root / "astra" / key / f"run-{i}.jsonl").read_bytes()
                assert len(buf) == length and sha256(buf).hexdigest() == digest
                group.append(buf)
            yield group
    else:
        pins = {x["id"]: x for x in load_jsonl(LABELS / f"identity-{panel}.jsonl")}
        jobs = load_jsonl(HERE.parent / "research-claude-bench" / f"{panel}.jsonl")
        for key in (LABELS / f"{panel}.txt").read_text().splitlines():
            group = []
            for v in jobs:
                if v["task_name"] != key or v["model_name"] != MODEL:
                    continue
                uid = v["id"]
                buf = (root / "atif" / panel / MODEL / (uid + ".json")).read_bytes()
                assert sha256(buf).hexdigest() == pins[uid]["sha256"]
                group.append(buf)
            assert len(group) == 5
            yield group


def projection(root, panel):
    nat = panel.startswith("native-")
    out = []
    for group in inputs(root, panel):
        counts = Counter()
        for buf in group:
            c = Counter()
            rows = (native if nat else atif)(buf, c)
            counts.update(measure(rows, c, native_log=nat))
        out.append({k: v for k, v in sorted(counts.items()) if v})
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("panel", choices=PANELS)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    print(json.dumps(projection(args.root, args.panel), sort_keys=True, indent=2))
