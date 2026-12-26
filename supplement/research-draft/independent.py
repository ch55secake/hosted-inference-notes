# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Recount exact action matches without the template, tokenizer or draft code."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

import duckdb

HERE = Path(__file__).resolve().parent


def one(m):
    calls = m.get("tool_calls")
    if m["role"] != "assistant" or not calls or len(calls) != 1:
        return None, "", {}
    [c] = calls
    try:
        args = json.loads(c["function"]["arguments"])
    except (TypeError, ValueError):
        args = None
    return c["id"], c["function"]["name"], args if isinstance(args, dict) else {}


def matches(messages):
    result = {}
    for j, receipt in enumerate(messages[1:-1], start=1):
        if receipt["role"] != "tool" or receipt["name"] != "str_replace_editor":
            continue
        before, after = messages[j - 1], messages[j + 1]
        if after["role"] != "assistant":
            continue
        identifier, name, args = one(before)
        if (
            not identifier
            or identifier != receipt["tool_call_id"]
            or name != receipt["name"]
        ):
            continue
        if len(args) != 3 or args.get("command") != "create":
            continue
        if not args.get("file_text") or not isinstance(args["file_text"], str):
            continue
        path = args.get("path", "")
        if not isinstance(path, str) or not path.endswith(".py"):
            continue
        pieces = path[:-3].split("/")
        if len(pieces) != 4 or pieces[:2] != ["", "workspace"]:
            continue
        if any(
            not p or not p.isascii() or p[0] in ".-" or re.search(r"[^\w.\-]", p)
            for p in pieces[2:]
        ):
            continue
        if "File created successfully at: " + path != receipt["content"]:
            continue
        _, tool, fields = one(after)
        folder, _, basename = path.rpartition("/")
        result[j + 1] = (
            not (after.get("content") or "").strip()
            and tool == "execute_bash"
            and fields
            == {"command": " ".join(("cd", folder, "&&", "python", basename))}
        )
    return result


def run(root, split):
    expected = {}
    for line in (HERE / f"events-{split}.jsonl").read_text().splitlines():
        _, issue, _, _, events = json.loads(line)
        expected[issue] = {i: n == d == k for i, n, d, k, _, _ in events}
    actual = 0
    with duckdb.connect(config={"threads": 2, "memory_limit": "2GB"}) as db:
        cursor = db.execute(
            "select instance_id, trajectory from read_parquet(?)",
            [str(root / (split + ".parquet"))],
        )
        while batch := cursor.fetchmany(64):
            for issue, messages in batch:
                got = matches(messages)
                assert got == expected.pop(sha256(issue.encode()).hexdigest())
                actual += sum(got.values())
    assert not expected
    print(split, actual, "exact actions checked")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("split", choices=("dev", "test"))
    a = p.parse_args()
    run(a.root, a.split)
