"""Read selected data as JSON, CSV or plain text. No execution or shell use."""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from math import isclose, isfinite

from opus import FIELDS, OPUS, index, published
from source import (
    EFFORTS,
    MODEL,
    PINS,
    TASKS,
    development,
    get_manifest,
    read_file,
    require,
    trace_name,
    validate_cases,
)
from specifications import read_sizes

TICKS = 5_000_000  # USD 0.0000002 is the smallest unit at either price.
MODELS = {MODEL: EFFORTS, OPUS: EFFORTS[:3]}


@dataclass(frozen=True)
class Run:
    score: float
    bill: int
    full_reads: int
    top: int
    repeated: int
    strict: bool


@dataclass(frozen=True)
class Tokens:
    fresh: int
    read: int
    output: int

    def price(self, model, discount=True):
        require(
            all(type(x) is int and x >= 0 for x in (self.fresh, self.read, self.output)),
            "invalid token categories",
        )
        return {MODEL: 2, OPUS: 1}[model] * (
            20 * self.fresh + (1 if discount else 20) * self.read + 100 * self.output
        )


def board(blob, model, effort, which):
    prefix = f'"{model}_{effort}":'
    (line,) = [s for s in blob.decode("utf-8").splitlines() if s.startswith(prefix)]
    parts = re.findall(r'\["([a-zA-Z0-9_.-]+)"(,[^\]]+)\]', line)
    validate_cases([k for k, _ in parts])
    selected = {}
    for k, rest in parts:
        if development(k) in which:
            row = json.loads('["' + k + '"' + rest + "]")
            selected[k] = dict(zip(FIELDS, row, strict=True))
    return selected


def export(root, effort, which):
    lines = (
        read_file(root / effort, "scores.csv", PINS[effort]["files"]["scores.csv"])
        .decode()
        .splitlines()
    )
    keys = [s.split(",", 5)[4] for s in lines[1:]]
    validate_cases(keys)
    selected = [s for s, k in zip(lines[1:], keys, strict=True) if development(k) in which]
    data = {v["instance_id"]: v for v in csv.DictReader([lines[0]] + selected)}
    require(set(data) == {k for k in keys if development(k) in which}, "malformed export selection")
    return data


def increment(c, key, flag):
    if flag:
        c[key] += 1


def prompt_hash(doc):
    require(doc["messages"][0]["role"] == "user", "expected initial user input")
    return sha256(doc["messages"][0]["content"].encode("utf-8")).digest()


def provenance(doc, model, effort, c):
    a = model == MODEL
    info = doc["info"]
    cmd = info.get("codex_shell_command" if a else "claude_shell_command", "")
    flag = "model_reasoning_effort=" if a else "--effort "
    labels = re.findall(r"(?:--model(?:=| )|\s-m )([^\s]{1,45})", cmd)
    levels = re.findall(re.escape(flag) + r"([a-z]+)\b", cmd)
    header_ok = info.get("model") == model and info.get("reasoning" if a else "effort") == effort
    cli_ok = labels == [model] and levels == [effort]
    increment(c, "header_match", header_ok)
    increment(c, "launch_match", cli_ok)
    names = []
    assistant = False
    result = False
    missing = False
    synthetic = False
    version = set()
    events = doc["codex_events" if a else "claude_json_events"]
    for event in events:
        if event.get("claude_code_version"):
            version.add(event["claude_code_version"])
        message = event.get("message", {})
        if event.get("type") == "assistant":
            tag = message.get("model")
            assistant |= tag == model
            missing |= tag is None
            synthetic |= tag == "<synthetic>"
            increment(c, "assistant_matching_tags", tag == model)
            increment(c, "assistant_older_tags", tag == "claude-opus-4-8")
            increment(
                c,
                "assistant_older_nested",
                tag == "claude-opus-4-8" and bool(event.get("parent_tool_use_id")),
            )
            increment(c, "assistant_missing_tags", not tag)
        for obj in (event, message, event.get("usage", {}), event.get("item", {})):
            if not isinstance(obj, dict):
                continue
            for field in ("model", "model_id", "model_name", "canonicalModel"):
                if obj.get(field):
                    names.append(obj[field])
        if event.get("type") == "result":
            usage = event.get("modelUsage", {})
            result |= model in usage
            for key, values in usage.items():
                names.append(key)
                if values.get("canonicalModel"):
                    names.append(values["canonicalModel"])
    other = {key for key in names if key not in (model, "<synthetic>", "unknown")}
    unknown = missing or "unknown" in names
    for label, flagged in (
        ("event_model_present", bool(names)),
        ("recorded_assistant_model", assistant),
        ("recorded_result_model", result),
        ("other_model", bool(other)),
        ("older_48", "claude-opus-4-8" in other),
        ("unknown_tag", unknown),
        ("synthetic_tag", synthetic),
        ("claude_code_2_1_280", version == {"2.1.280"}),
    ):
        increment(c, label, flagged)
    strict = header_ok and cli_ok and not other and (a or (assistant and result))
    increment(c, "strict", strict)
    increment(c, "strict_uncertain", strict and (unknown or synthetic))
    return strict


def pair_count(requests, returns, c):
    req = Counter(k for _, k, _ in requests)
    ret = Counter(k for _, k, _ in returns)
    c["calls"] += len(requests)
    c["receipts"] += len(returns)
    c["duplicate_request_ids"] += sum(n > 1 for n in req.values())
    c["duplicate_receipt_ids"] += sum(n > 1 for n in ret.values())
    positions = {k: i for i, k, _ in returns}
    matched = {k for i, k, _ in requests if k and req[k] == ret[k] == 1 and positions[k] > i}
    c["id_paired"] += len(matched)
    c["unpaired_calls"] += len(requests) - len(matched)
    c["unpaired_receipts"] += len(returns) - len(matched)
    return matched


def tools(doc, model, c):
    """Astra uses completed command items and projects adjacent message rows.
    Opus records requests and receipts in two separate native message blocks.
    """
    if model == MODEL:
        calls = [
            (i, t.get("id"), t)
            for i, m in enumerate(doc["messages"])
            if m["role"] == "assistant"
            for t in m.get("tool_calls", [])
        ]
        replies = [
            (i, m.get("tool_call_id"), m)
            for i, m in enumerate(doc["messages"])
            if m["role"] == "tool"
        ]
        paired = pair_count(calls, replies, c)
        qs = {k: b for _, k, b in calls}
        rs = {k: b for _, k, b in replies}
        commands = []
        for event in doc["codex_events"]:
            if event["type"] != "item.completed":
                continue
            item = event["item"]
            if item["type"] == "command_execution":
                commands.append(item)
            elif item["type"] == "file_change":
                c["separate_file_changes"] += 1
        c["commands"] += len(commands)
        ids = Counter(item["id"] for item in commands)
        for item in commands:
            key = item["id"]
            code = item.get("exit_code")
            increment(c, "exit_status_present", type(code) is int)
            increment(c, "nonzero_exit", type(code) is int and code != 0)
            if key not in paired or ids[key] != 1:
                continue
            f = qs[key]["function"]
            check_arg = json.loads(f["arguments"]).get("command") == item["command"]
            text = (
                f"<returncode>{code}</returncode>\n<output>\n{item['aggregated_output']}</output>"
            )
            matches = text == rs[key]["content"]
            increment(c, "exact_command_output", matches and check_arg)
            increment(c, "receipt_content_match", matches)
            increment(c, "command_arg_match", check_arg)
        return
    calls = []
    replies = []
    for i, e in enumerate(doc["claude_json_events"]):
        role = e.get("type")
        if role not in ("assistant", "user"):
            continue
        blocks = e["message"]["content"]
        if not isinstance(blocks, list):
            continue
        for block in blocks:
            if not isinstance(block, dict):
                continue
            if role == "assistant" and block["type"] == "tool_use":
                calls.append((i, block.get("id"), block))
                increment(c, "nested_calls", bool(e.get("parent_tool_use_id")))
                increment(c, "shell_calls", block.get("name") == "Bash")
            elif role == "user" and block["type"] == "tool_result":
                replies.append((i, block.get("tool_use_id"), block))
                increment(c, "is_error", block.get("is_error") is True)
    paired = pair_count(calls, replies, c)
    normalized = {m["tool_call_id"] for m in doc["messages"] if m["role"] == "tool"}
    c["paired_ids_in_messages"] += len(normalized & paired)


def opustokens(m):
    return Tokens(
        m["inputTokens"] + m["cacheCreationInputTokens"],
        m["cacheReadInputTokens"],
        m["outputTokens"],
    )


def opus_cost(doc, c):
    sessions = defaultdict(list)
    nested = any(e.get("parent_tool_use_id") for e in doc["claude_json_events"])
    increment(c, "nested_record", nested)
    for e in doc["claude_json_events"]:
        if e.get("type") == "result":
            require(e.get("session_id"), "missing session id")
            sessions[e["session_id"]].append(e)
    if not sessions or any(not group[-1].get("modelUsage") for group in sessions.values()):
        c["missing_aggregate"] += 1
        return None
    increment(c, "multiple_sessions", len(sessions) > 1)
    increment(c, "multiple_results", any(len(g) > 1 for g in sessions.values()))
    bill = undiscounted = repeated = 0
    reported = 0.0
    for group in sessions.values():
        final = group[-1]
        m = final["modelUsage"]
        c["cli_results"] += len(group)
        increment(c, "changing_snapshot_sessions", any(e.get("modelUsage") != m for e in group))
        local_outputs = sum(e["usage"]["output_tokens"] for e in group)
        complete_outputs = sum(x["outputTokens"] for x in m.values())
        increment(c, "equal_output_sums", local_outputs == complete_outputs)
        increment(c, "smaller_output_aggregate", complete_outputs < local_outputs)
        increment(c, "older_in_aggregate", "claude-opus-4-8" in m)
        increment(
            c,
            "snapshot_output_decrease",
            any(
                sum(x["outputTokens"] for x in before["modelUsage"].values())
                > sum(x["outputTokens"] for x in after["modelUsage"].values())
                for before, after in zip(group[:-1], group[1:], strict=True)
            ),
        )
        for e in group:
            increment(c, "different_usage_snapshots", e.get("modelUsage") != m)
            repeated += sum(opustokens(x).price(OPUS) for x in e.get("modelUsage", {}).values())
        total = sum(x["costUSD"] for x in m.values())
        increment(
            c, "reported_cost_mismatch", not isclose(total, final["total_cost_usd"], abs_tol=1e-5)
        )
        reported += final["total_cost_usd"]
        for x in m.values():
            tok = opustokens(x)
            bill += tok.price(OPUS)
            undiscounted += tok.price(OPUS, False)
    u = doc["usage"]
    last = next(
        e["usage"] for e in reversed(doc["claude_json_events"]) if e.get("type") == "result"
    )
    increment(
        c,
        "last_local_matches_top",
        all(
            u[k] == last[k]
            for k in (
                "input_tokens",
                "cache_creation_input_tokens",
                "cache_read_input_tokens",
                "output_tokens",
            )
        ),
    )
    local = Tokens(
        u["input_tokens"] + u["cache_creation_input_tokens"],
        u["cache_read_input_tokens"],
        u["output_tokens"],
    )
    top = local.price(OPUS)
    c["last_local_ticks"] += top
    c["aggregate_ticks"] += bill
    c["repeated_ticks"] += repeated
    increment(c, "top_under", top < bill)
    increment(c, "top_under_nested", top < bill and nested)
    increment(c, "top_over", top > bill)
    increment(c, "top_below_half", 2 * top < bill)
    increment(c, "summing_over", repeated > bill)
    return bill, undiscounted, top, repeated, reported


def astra_cost(doc, row, task, c):
    def sub(k):
        return row[task + "_" + k]

    require(sub("evaluation_status") == "complete", "incomplete Astra evaluation")
    require(sub("cost_method") == "token_estimate", "unrecognized cost")
    u = doc["usage"]
    tok = Tokens(
        int(sub("input_tokens")), int(sub("cached_input_tokens")), int(sub("output_tokens"))
    )
    check = Tokens(
        u["input_tokens"] - u["cached_input_tokens"], u["cached_input_tokens"], u["output_tokens"]
    )
    turns = [e["usage"] for e in doc["codex_events"] if e.get("type") == "turn.completed"]
    c["turns"] += len(turns)
    increment(
        c,
        "turn_mismatch",
        len(turns) != 1 or any(u.get(k) != v for t in turns for k, v in t.items()),
    )
    increment(c, "category_mismatch", tok != check)
    increment(c, "cache_write_positive", int(sub("cache_write_tokens")) > 0)
    increment(c, "unattributed", int(sub("unattributed_tokens")) != 0)
    increment(
        c,
        "price_mismatch",
        not isclose(tok.price(MODEL) / TICKS, float(sub("cost_usd")), abs_tol=1e-8),
    )
    if task == "codegen":
        total = int(sub("reference_tests"))
        passed = int(sub("reference_passed"))
        expected = 100 * passed / total if total else 0.0
        increment(
            c, "code_ratio_mismatch", not isclose(expected, float(sub("score_pct")), abs_tol=1e-8)
        )
    else:
        total = int(sub("mutants"))
        numerator = int(sub("mutants_killed_explicit_failures"))
        expected = 100 * numerator / total if total else 0.0
        increment(
            c,
            "mutation_ratio_mismatch",
            not isclose(expected, float(sub("mutation_score_pct")), abs_tol=1e-8),
        )
        require(
            isclose(
                float(sub("mutation_score_pct")),
                float(sub("mutation_score_explicit_failures_pct")),
                abs_tol=1e-8,
            ),
            "unexpected explicit kill score",
        )
    cost = tok.price(MODEL)
    return cost, tok.price(MODEL, False), cost, cost


def collect(root, which=(True,)):
    sizes = read_sizes(root / "astra63")
    blob = published(root / "opus55")
    data = {}
    audit = {}
    prompts = defaultdict(set)
    images = defaultdict(set)
    for model, efforts in MODELS.items():
        a = model == MODEL
        base = root / ("astra63" if a else "opus55")
        for effort in efforts:
            cases, files = get_manifest(base / effort, effort) if a else index(base, effort)
            published_rows = board(blob, model, effort, which)
            rows = export(base, effort, which) if a else published_rows
            for task in TASKS:
                for dev in which:
                    section = "development" if dev else "evaluation"
                    c = Counter()
                    dates = []
                    key = (section, model, task, effort)
                    data[key] = {}
                    for case in cases:
                        if development(case) != dev:
                            continue
                        c["records"] += 1
                        name = trace_name(task, case)
                        doc = json.loads(read_file(base / effort, name, files[name]))
                        require(doc["instance_id"] == case, "wrong project in trace")
                        row = rows[case]
                        require(row["instance_id"] == case, "wrong project in grades")
                        dates.append(int(doc["info"]["started_at"][:10].replace("-", "")))
                        prompts[section, task].add(prompt_hash(doc))
                        images[section, model, task, case].add(doc["info"].get("image"))
                        strict = provenance(doc, model, effort, c)
                        tools(doc, model, c)
                        if a:
                            require(
                                row["model"] == MODEL and row["reasoning"] == effort,
                                "wrong pricing row",
                            )
                            require(strict, "unexpected Astra model or setting")
                            for field in FIELDS[1:]:
                                if field.startswith(task):
                                    increment(
                                        c,
                                        "board_mismatch",
                                        not isclose(
                                            float(published_rows[case][field]),
                                            float(row[field]),
                                            abs_tol=1e-8,
                                        ),
                                    )
                            bill, undiscounted, top, repeated = astra_cost(doc, row, task, c)
                        else:
                            pricing = opus_cost(doc, c)
                            if pricing is None:
                                continue
                            bill, undiscounted, top, repeated, cli = pricing
                            if task == "testgen":
                                price = float(row["testgen_cost_usd"])
                                for label, amt in (
                                    ("bill", bill / TICKS),
                                    ("top", top / TICKS),
                                    ("cli", cli),
                                ):
                                    increment(
                                        c,
                                        "public_matches_" + label,
                                        isclose(price, amt, abs_tol=1e-5),
                                    )
                                increment(
                                    c,
                                    "public_unexplained",
                                    all(
                                        not isclose(price, amt, abs_tol=1e-5)
                                        for amt in (bill / TICKS, top / TICKS, cli)
                                    ),
                                )
                        score = float(
                            row[
                                "codegen_score_pct"
                                if task == "codegen"
                                else "testgen_mutation_score_pct"
                            ]
                        )
                        require(isfinite(score) and 0 <= score <= 100, "invalid score")
                        data[key][case] = Run(score, bill, undiscounted, top, repeated, strict)
                    c["first_day"] = min(dates)
                    c["last_day"] = max(dates)
                    audit["/".join(key)] = dict(c)
                print(model, effort, task, "audited", flush=True)
    audit["prompts"] = {"/".join(k): len(v) for k, v in prompts.items()}
    grouped = Counter()
    for (section, model, task, _), v in images.items():
        if len(v) == 1 and None not in v:
            grouped["/".join((section, model, task))] += 1
    audit["same_image_name"] = dict(grouped)
    combined = Counter()
    for (section, model, task, case), v in images.items():
        if (
            model == MODEL
            and len(v) == 1
            and None not in v
            and images[section, OPUS, task, case] == v
        ):
            combined["/".join((section, task))] += 1
    audit["cross_model_same_image_name"] = dict(combined)
    audit["distinct_initial_messages"] = {
        t: len(set().union(*(v for (_, task), v in prompts.items() if t == task))) for t in TASKS
    }
    return sizes, data, audit
