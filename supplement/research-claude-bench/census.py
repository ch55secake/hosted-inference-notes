"""Project session identity and usage from digest-pinned plain JSON.

This parser never indexes arbitrary content, reasoning, observations or tool
arguments. It only counts tool array entries if explicitly asked to do so.
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from acquire import paths
from sources import HERE, MODELS, check, digest, encoded, lines, write_once


def label(value):
    if value is None or value == "":
        return None
    check(
        isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._+/:-]{1,88}", value),
        "unexpected metadata label",
    )
    return value


def accepted(name, provider):
    if name and name.startswith(provider + "/"):
        return name.removeprefix(provider + "/")
    return name


def identity(header, groups, row):
    if (header["name"], header["version"]) != (row["agent_name"], row["agent_version"]):
        return 2
    model = accepted(header["model_name"], row["model_provider"])
    names = {
        accepted(x["model_name"], row["model_provider"])
        for x in groups
        if x["model_name"]
    }
    if not model or not names:
        return 3
    if names == {model}:
        return 4 if model == row["model_name"] else 5
    return 6


def instant(value):
    if not value:
        return None
    time = datetime.fromisoformat(value)
    check(time.tzinfo is not None, "time zone missing")
    return time


def micros(delta):
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def step_times(steps):
    stamps = [instant(x.get("timestamp")) for x in steps]
    observed = [x for x in stamps if x]
    differences = [micros(b - a) for a, b in pairwise(stamps) if a and b]
    return {
        "timestamped": len(observed),
        "first_timestamp": observed[0].isoformat() if observed else None,
        "last_timestamp": observed[-1].isoformat() if observed else None,
        "range_us": micros(max(observed) - min(observed)) if observed else None,
        "adjacent_timestamp_pairs": len(differences),
        "negative_intervals": sum(d < 0 for d in differences),
        "equal_intervals": sum(d == 0 for d in differences),
    }


def numeric(value):
    if value is not None:
        check(type(value) in (int, Decimal), "usage type")
        if isinstance(value, Decimal):
            check(value.is_finite(), "nonfinite price")
    return value


def show(number):
    return str(number) if isinstance(number, Decimal) else number


FIELDS = ("prompt_tokens", "completion_tokens", "cached_tokens", "cost_usd")
EXTRA = (
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "cache_write_input_tokens",
)
TTLS = ("ephemeral_1h_input_tokens", "ephemeral_5m_input_tokens")


def usage(steps, tools=False):
    totals = Counter()
    coverage = Counter()
    sources = Counter()
    for step in steps:
        metrics = step.get("metrics") or {}
        extra = metrics.get("extra") or {}
        ttls = extra.get("cache_creation") or {}
        for source, keys in (
            (metrics, FIELDS),
            (extra, EXTRA),
            (ttls, TTLS),
            (step, ("llm_call_count",)),
        ):
            for key in keys:
                value = numeric(source.get(key))
                if value is not None:
                    totals[key] += value
                    coverage[key] += 1
        sources[label(extra.get("cost_source")) or "unspecified"] += 1
    item = {
        "n": len(steps),
        "steps_with_metrics": sum(bool(s.get("metrics")) for s in steps),
        "reported": dict(coverage),
        "sum_reported": {k: show(v) for k, v in totals.items()},
        "cost_source": dict(sources),
        **step_times(steps),
    }
    if tools:
        item["tool_calls"] = sum(len(x.get("tool_calls") or []) for x in steps)
    return item


def final_totals(data):
    final = data.get("final_metrics") or {}
    extra = final.get("extra") or {}
    cli = extra.get("cost_from_cli_result")
    check(cli is None or type(cli) is bool, "cost source flag")
    return {
        **{
            key: show(numeric(final.get("total_" + key))) for key in FIELDS + ("steps",)
        },
        **{key: show(numeric(extra.get("total_" + key))) for key in EXTRA},
        "cost_source": label(extra.get("cost_source")),
        "cost_from_cli_result": cli,
    }


def matches(a, b, epsilon=Decimal(0)):
    if a is None or b is None:
        return None
    return abs(Decimal(a) - Decimal(b)) <= epsilon


def compare(row, totals):
    fields = {
        "input_tokens": "prompt_tokens",
        "output_tokens": "completion_tokens",
        "cache_tokens": "cached_tokens",
        "cost_usd_decimal": "cost_usd",
    }
    return {
        k: matches(
            row[k],
            totals.get(v),
            Decimal("0.0000001") if v == "cost_usd" else Decimal(0),
        )
        for k, v in fields.items()
    }


def census(raw, row, tools=False):
    obj = json.loads(raw, parse_float=Decimal)
    header = {
        key: label(obj["agent"].get(key)) for key in ("name", "version", "model_name")
    }
    steps = [s for s in obj["steps"] if s.get("source") == "agent"]
    by_model = defaultdict(list)
    for step in steps:
        by_model[label(step.get("model_name"))].append(step)
    groups = [
        {"model_name": name, **usage(group, tools)}
        for name, group in sorted(by_model.items(), key=lambda p: p[0] or "")
    ]
    totals = final_totals(obj)
    session = obj.get("session_id")
    aggregate = usage(steps, tools)
    return {
        "id": row["id"],
        "sha256": digest(raw),
        "bytes": len(raw),
        "session_sha256": digest(session.encode()) if session else None,
        "schema": label(obj.get("schema_version")),
        "header": header,
        "class": identity(header, groups, row),
        "unnamed_steps": len(by_model.get(None, [])),
        "total_steps": len(obj["steps"]),
        "agent": aggregate,
        "by_model": groups,
        "final": totals,
        "job_vs_final": compare(row, totals),
        "job_vs_agent_sums": compare(row, aggregate["sum_reported"]),
    }


def records(root, split, tools=False):
    metadata = list(
        map(json.loads, (HERE / (split + ".jsonl")).read_bytes().splitlines())
    )
    entries = list(
        map(json.loads, (root / (split + "-inventory.jsonl")).read_bytes().splitlines())
    )
    for row, entry in zip(metadata, entries, strict=True):
        check(entry["id"] == row["id"], "wrong join")
        if "error" in entry:
            yield {"id": row["id"], "class": 1, "error": label(entry["error"])}
            continue
        _, path = paths(root, row)
        raw = path.read_bytes()
        check(
            digest(raw) == entry["sha256"] and len(raw) == entry["bytes"],
            "changed ATIF",
        )
        item = census(raw, row, tools)
        check(item["total_steps"] == entry["steps"], "changed step count")
        yield item


def summary(split, items):
    rows = list(map(json.loads, (HERE / (split + ".jsonl")).read_bytes().splitlines()))
    pairs = list(zip(rows, items, strict=True))
    ans = {}
    for model in MODELS:
        chosen = [entry for row, entry in pairs if row["model_name"] == model]
        present = [x for x in chosen if x["class"] != 1]
        names = Counter()
        for trial in present:
            for group in trial["by_model"]:
                names[group["model_name"] or "unnamed"] += group["n"]
        ans[model] = {
            "planned": len(chosen),
            "available": len(present),
            "failures": dict(Counter(x["error"] for x in chosen if "error" in x)),
            "classes": dict(Counter(x["class"] for x in chosen)),
            "strict_all_named": sum(
                x["class"] == 4 and not x["unnamed_steps"] for x in present
            ),
            "headers": dict(
                Counter(x["header"]["model_name"] or "unnamed" for x in present)
            ),
            "agent_steps": dict(names),
            "final_cost_source": dict(
                Counter(x["final"]["cost_source"] or "unspecified" for x in present)
            ),
            "cost_from_cli_result": sum(
                x["final"]["cost_from_cli_result"] is True for x in present
            ),
            "job_vs_final": {
                field: dict(Counter(str(x["job_vs_final"][field]) for x in present))
                for field in (
                    "input_tokens",
                    "output_tokens",
                    "cache_tokens",
                    "cost_usd_decimal",
                )
            },
        }
    return ans


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    parser.add_argument(
        "--tool-counts",
        action="store_true",
        help="separate local-only counts, no names or arguments",
    )
    args = parser.parse_args()
    for split in ("dev", "test"):
        if args.split not in (split, "all"):
            continue
        items = list(records(args.raw, split, args.tool_counts))
        path = split + ("-tools-local.jsonl" if args.tool_counts else "-sessions.jsonl")
        write_once(args.raw / path, lines(items))
        if (HERE / path).exists():
            check(
                (HERE / path).read_bytes() == lines(items), "session projection differs"
            )
        summary_blob = (encoded(summary(split, items)) + "\n").encode()
        write_once(args.raw / (split + "-summary.json"), summary_blob)
        print(split, len(items), "rows", digest(lines(items)))


if __name__ == "__main__":
    main()
