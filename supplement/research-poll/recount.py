"""Independent event-window and header implementation plus broader poll counts."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

from estimate import interval
from measure import HERE, PANELS, inputs


def parse(value):
    """Line-wise direct parser with an explicit output boundary."""
    if not isinstance(value, str):
        return None
    bits = value.split("\n", 5)
    if len(bits) != 6 or not bits[0].startswith("Chunk ID: ") or bits[4] != "Output:":
        return None
    if not bits[1].startswith("Wall time: ") or not bits[1].endswith(" seconds"):
        return None
    if not bits[3].startswith("Original token count: "):
        return None
    running = bits[2].startswith("Process running with session ID ")
    if not (running or bits[2].startswith("Process exited with code ")):
        return None
    try:
        value = int(bits[2].split()[-1])
        duration = Decimal(bits[1].split()[2])
        count = int(bits[3].split()[-1])
    except (ArithmeticError, ValueError):
        return None
    return value if running else None, duration, count == 0 and not bits[5]


def normalize(buf, nat, n):
    if not nat:
        for step in json.loads(buf)["steps"]:
            if step["source"] != "agent":
                yield step["source"], step.get("message")
                continue
            actions = []
            replies = {}
            for tool in step.get("tool_calls") or []:
                actions.append(
                    (tool["function_name"], tool["arguments"], tool["tool_call_id"])
                )
            for obs in (step.get("observation") or {}).get("results") or []:
                replies[obs["source_call_id"]] = parse(obs.get("content"))
            counts = (
                step["metrics"]["prompt_tokens"],
                step["metrics"]["completion_tokens"],
            )
            yield "turn", (actions, replies, bool(step.get("message")), False, counts)
        return
    window = []
    for obj in map(json.loads, buf.splitlines()):
        if not (
            obj["type"] == "event_msg" and obj["payload"].get("type") == "token_count"
        ):
            window.append(obj)
            continue
        uses = [x for x in window if x["type"] == "token_usage_record"]
        all_items = [x["payload"] for x in window if x["type"] == "response_item"]
        calls = [
            (v["name"], json.loads(v["arguments"]), v["call_id"])
            for v in all_items
            if v["type"] == "function_call"
        ]
        replies = {
            v["call_id"]: parse(v.get("output"))
            for v in all_items
            if v["type"] == "function_call_output"
        }
        hidden = any(
            v["type"]
            not in ("function_call", "function_call_output", "message", "reasoning")
            for v in all_items
        )
        visible = any(
            v["type"] == "message" and v.get("role") == "assistant" for v in all_items
        )
        if n["turns"] and any(
            v["type"] == "message" and v.get("role") != "assistant" for v in all_items
        ):
            hidden = True
        if len(uses) != 1:
            n["unaccounted_windows"] += 1
            n["unaccounted_with_tools"] += int(bool(calls or replies))
        yield "turn", (calls, replies, visible, hidden or len(uses) != 1, (0, 0))
        window = []


def solo(group):
    calls, replies, _, hidden, _ = group
    if hidden or len(calls) != 1 or len(replies) != 1:
        return None
    tool, a, i = calls[0]
    if i not in replies or not replies[i]:
        return None
    return tool, a, replies[i]


def count(buf, nat):
    n = Counter()
    prior = None
    previous_live = []
    previous_kind = None
    status = []
    for kind, value in normalize(buf, nat, n):
        if kind != "turn":
            status.append((kind, value))
            continue
        actions, answers, message, hidden, metrics = value
        n["turns"] += 1
        n["prompt"] += metrics[0]
        n["output"] += metrics[1]
        empty = (
            not hidden
            and bool(actions)
            and not message
            and all(
                k == "write_stdin"
                and a.get("chars") == ""
                and type(a.get("session_id")) is int
                for k, a, _ in actions
            )
        )
        # Additional comparison, independent of the one-launch exit rule.
        if empty:
            n["pure"] += 1
            n["multi"] += len(actions) > 1
            n["poll_actions"] += len(actions)
            n["pure_prompt"] += metrics[0]
            n["pure_output"] += metrics[1]
            outcomes = [answers.get(i) for _, _, i in actions]
            stay = all(v and v[0] is not None for v in outcomes)
            dry = stay and all(t[2] for t in outcomes)
            n["empty_running"] += dry
            n["all_exit"] += all(v and v[0] is None for v in outcomes)
            n["some_exit"] += any(v and v[0] is None for v in outcomes)
            incoming = sorted(a["session_id"] for _, a, _ in actions)
            if incoming == sorted(previous_live):
                n["same_pending"] += 1
                n["from_" + previous_kind] += 1
            if prior and all(k == "system" for k, _ in status):
                now = solo(value)
                if now and set(now[1]) <= {
                    "session_id",
                    "chars",
                    "yield_time_ms",
                    "max_output_tokens",
                }:
                    launch, args, reply = prior
                    sid, _, quiet = reply
                    if (
                        launch == "exec_command"
                        and not args.get("tty")
                        and sid == incoming[0]
                        and now[1].get("max_output_tokens")
                        == args.get("max_output_tokens")
                        and now[2][0] is None
                    ):
                        if quiet:
                            n["relaxed"] += 1
                        if status == [
                            (
                                "system",
                                f"<command_sessions>running {sid}</command_sessions>",
                            )
                        ]:
                            if quiet:
                                n["matches"] += 1
                                n["instant"] += now[2][1] == 0
                                n["match_output"] += metrics[1]
                                n["match_prompt"] += metrics[0]
                            else:
                                n["progress_match"] += 1
        prior = solo(value)
        previous_live = [v[0] for v in answers.values() if v and v[0] is not None]
        previous_kind = (
            "poll"
            if empty
            else (
                "launch"
                if actions and all(k == "exec_command" for k, _, _ in actions)
                else "other"
            )
        )
        status = []
    return n


def audit(root, panel):
    groups = []
    for task in inputs(root, panel):
        groups.append(
            sum((count(buf, panel.startswith("native")) for buf in task), Counter())
        )
    out = sum(groups, Counter())
    check = json.loads((HERE / (panel + "-summary.json")).read_bytes())
    assert out["turns"] == check["counts"]["calls"]
    assert out["relaxed"] == check["relaxed"]["exit"]
    result = {"counts": dict(out)}
    if not panel.startswith("native"):
        raw = json.loads((HERE / (panel + ".json")).read_bytes())
        for ours, other in zip(groups, raw, strict=True):
            for key, k in (
                ("matches", "sole_exit"),
                ("instant", "sole_zero"),
                ("turns", "calls"),
                ("progress_match", "speaking_exit"),
                ("relaxed", "relaxed_exit"),
            ):
                assert ours[key] == other.get(k, 0), (key, ours[key], other.get(k, 0))
        for key, den in (
            ("pure", "turns"),
            ("pure_output", "output"),
            ("pure_prompt", "prompt"),
            ("match_output", "output"),
            ("match_prompt", "prompt"),
            ("empty_running", "turns"),
            ("all_exit", "turns"),
        ):
            result[key] = interval(groups, key, den)
        result["tasks_with_pure"] = sum(g["pure"] > 0 for g in groups)
        result["tasks_with_zero"] = sum(g["empty_running"] > 0 for g in groups)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("terminal", type=Path)
    cli.add_argument("native", type=Path)
    a = cli.parse_args()
    if not __debug__:
        cli.error("Enable assertions")
    print(
        json.dumps(
            {
                k: audit(a.native if k.startswith("native") else a.terminal, k)
                for k in PANELS
            },
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
    )
