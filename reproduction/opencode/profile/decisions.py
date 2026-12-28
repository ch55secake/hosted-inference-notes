#!/usr/bin/env python3
"""Summarize explicit OpenCode 2.6.7 exports or one-run event streams offline."""
import argparse
import collections
import json
import math
from pathlib import Path
import stat
import sys

LOOKUP = frozenset(("read", "grep", "glob", "codegraph_codegraph_explore"))
EDIT = frozenset(("edit", "patch", "write", "apply_patch"))
SHELL = frozenset(("bash", "shell", "execute"))
LIMIT = 128 * 1024 * 1024

class Unsupported(ValueError):
    pass

def need(condition):
    if not condition:
        raise Unsupported()

def identifier(x):
    need(isinstance(x, str) and 0 < len(x) <= 200)
    return x

def call(name, state):
    need(isinstance(name, str) and name and state.get("status") in {"completed", "error"})
    if name in LOOKUP:
        label = name
    elif name in EDIT:
        label = "edit"
    elif name in SHELL:
        label = "shell"
    else:
        label = "other"
    return (label, state["status"] == "completed")

def export_record(value):
    info, messages = value["info"], value["messages"]
    need(isinstance(messages, list) and info["outcome"] == "succeeded")
    sid = identifier(info["id"])
    seen, result, user_count, boundaries = set(), [], 0, set()
    last_finish = None
    for m in messages:
        kind = m["type"]
        if kind == "user":
            user_count += 1
            if result:
                boundaries.add(len(result))
            last_finish = None
            continue
        if kind == "idle":
            continue
        need(kind == "assistant" and user_count > 0)
        mid = identifier(m["id"])
        need(mid not in seen and m["finish"] in {"stop", "tool-calls"})
        seen.add(mid)
        last_finish = m["finish"]
        need(isinstance(m["content"], list))
        actions = []
        for p in m["content"]:
            if p["type"] == "tool":
                actions.append(call(p["name"], p["state"]))
            else:
                need(p["type"] in {"text", "reasoning"})
        result.append(actions)
    need(result and user_count >= 1 and m["type"] != "user" and last_finish == "stop")
    return sid, result, user_count, boundaries

def events(lines):
    """One JSONL file represents one complete non-nested CLI invocation."""
    sid = active = None
    seen, result = set(), []
    for line in lines:
        if not line.strip():
            continue
        item = json.loads(line)
        key = identifier(item["sessionID"])
        if sid is None:
            sid = key
        need(sid == key)
        p = item["part"]
        need(p["sessionID"] == key)
        mid = identifier(p["messageID"])
        kind = item["type"]
        if kind == "step_start":
            need(active is None and mid not in seen and p["type"] == "step-start")
            seen.add(mid)
            active = mid
            actions = []
            continue
        need(mid == active)
        if kind == "tool_use":
            need(p["type"] == "tool")
            actions.append(call(p["tool"], p["state"]))
        elif kind == "step_finish":
            need(p["type"] == "step-finish" and p["reason"] in {"tool-calls", "stop"})
            result.append(actions)
            last = p["reason"]
            active = None
        else:
            need(kind in {"text", "reasoning"} and p["type"] == kind)
    need(active is None and result and last == "stop")
    return sid, result, None, set()

def read_source(name):
    if name == "-":
        payload = sys.stdin.buffer.read(LIMIT + 1)
    else:
        path = Path(name)
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= LIMIT)
        with path.open("rb") as f:
            payload = f.read(LIMIT + 1)
    need(0 < len(payload) <= LIMIT)
    try:
        obj = json.loads(payload)
    except json.JSONDecodeError:
        return events(payload.splitlines())
    return export_record(obj)

def summarize(samples):
    seen = set()
    metrics = collections.Counter()
    shares = []
    for sid, steps, users, boundaries in samples:
        need(sid not in seen and steps)
        seen.add(sid)
        metrics["sessions"] += 1
        metrics["sessions_with_multiple_user_entries"] += int(bool(users and users > 1))
        metrics["sessions_with_unknown_user_count"] += int(users is None)
        metrics["decisions"] += len(steps)
        metrics["sessions_with_ten_or_fewer_decisions"] += int(len(steps) <= 10)
        shares.append(1 / len(steps))
        leading = True
        for i, actions in enumerate(steps):
            names = [x for x, ok in actions]
            clean = bool(actions) and all(ok and x in LOOKUP for x, ok in actions)
            reads = clean and all(x == "read" for x in names)
            following = i + 1 < len(steps) and i + 1 not in boundaries
            next_edit = following and any(x == "edit" for x, ok in steps[i + 1])
            metrics["tool_events"] += len(actions)
            metrics["tool_errors"] += sum(not ok for x, ok in actions)
            metrics["no_tool_decisions"] += int(not actions)
            metrics["multi_tool_decisions"] += int(len(actions) > 1)
            metrics["lookup_tool_events"] += sum(x in LOOKUP for x in names)
            metrics["completed_lookup_only_decisions"] += int(clean)
            leading = leading and clean and i not in boundaries
            metrics["consecutive_lookup_decisions_at_start"] += int(leading)
            metrics["decisions_with_edit_request"] += int("edit" in names)
            metrics["lookup_events_batched_with_other_work_or_errors"] += sum(x in LOOKUP for x in names) if not clean else 0
            metrics["additional_batched_lookups"] += len(names) - 1 if clean else 0
            metrics["lookup_only_with_another_decision"] += int(clean and following)
            metrics["lookup_only_then_edit_request"] += int(clean and next_edit)
            metrics["decisions_with_shell_or_execute"] += int("shell" in names)
            metrics["decisions_with_other_tool"] += int("other" in names)
            if i == 0:
                metrics["opening_lookup_only"] += int(clean)
                metrics["opening_read_only"] += int(reads)
                metrics["opening_lookup_only_with_another_decision"] += int(clean and following)
                metrics["opening_lookup_only_then_edit_request"] += int(clean and next_edit)
                metrics["opening_with_shell_or_execute"] += int("shell" in names)
                metrics["opening_with_multiple_tools"] += int(len(actions) > 1)
    need(seen)
    need(metrics["lookup_tool_events"] == metrics["completed_lookup_only_decisions"] +
         metrics["lookup_events_batched_with_other_work_or_errors"] + metrics["additional_batched_lookups"])
    return dict(counts=dict(sorted(metrics.items())), hypothetical_percent_of_decisions={
        "one_per_session": round(100 * len(seen) / metrics["decisions"], 5),
        "one_per_session_equal_weight": round(100 * math.fsum(shares) / len(seen), 5),
        "one_per_completed_lookup_opening_with_a_followup": round(
            100 * metrics["opening_lookup_only_with_another_decision"] / metrics["decisions"], 5),
    })

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("files", nargs="+", help="Explicit JSON or JSONL files, or - for one input stream")
    ns = cli.parse_args()
    try:
        result = summarize(read_source(p) for p in ns.files)
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
        return 0
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RecursionError, OverflowError):
        print("Unable to summarize all inputs. Check the schema, size, completion and duplicates. No report written.", file=sys.stderr)
        return 2
if __name__ == "__main__":
    raise SystemExit(main())
