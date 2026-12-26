# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Post-hoc structural transfer audit without the streaming decoder or its filters."""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from audit import CAT, LINE, NAME, rank

HERE = Path(__file__).resolve().parent


def action(message):
    calls = message.get("tool_calls") or []
    if (
        message["role"] != "assistant"
        or not calls
        or calls[0]["function"]["name"] != NAME
    ):
        return None
    try:
        entries = json.loads(calls[0]["function"]["arguments"], object_pairs_hook=list)
    except (ValueError, TypeError):
        return []
    return entries


def evidence(messages, i, h):
    if i == 0 or messages[i]["role"] != "tool":
        return
    fields = action(messages[i - 1])
    if not fields or len(messages[i - 1]["tool_calls"]) != 1:
        return
    args = dict(fields)
    path = args.get("path")
    if (
        not isinstance(path, str)
        or not path
        or "\n" in path
        or len(fields) != len(args)
    ):
        return
    headers = {
        "view": CAT + path + ":\n",
        "str_replace": "The file "
        + path
        + " has been edited. "
        + CAT
        + "a snippet of "
        + path
        + ":\n",
    }
    if args.get("command") not in headers:
        return
    raw = (messages[i].get("content") or "").replace("\r\n", "\n")
    expected = ("OBSERVATION:\n" if h == 1 else "") + headers[args["command"]]
    if not raw.startswith(expected):
        return
    lines = []
    position = len(expected)
    first = None
    while row := LINE.match(raw, position):
        n = int(row[1])
        if n < 1 or len(row[1]) > 12 or str(n).rjust(6) != row[1]:
            break
        if first is None:
            first = n
        if n != first + len(lines) or "<response clipped>" in row[2]:
            break
        lines.append(row[2])
        position = row.end()
    if lines:
        return path, "\n".join(lines)


def choices(new, history):
    primary, pair, _, _, _, fixed = rank(new, history)
    return primary, fixed, fixed if pair is None else pair


def independently(messages, h):
    current = None
    displays = defaultdict(list)
    events = []
    starts = edits = 0
    for i, msg in enumerate(messages):
        source = evidence(messages, i, h)
        if source:
            current, body = source
            displays[current].insert(0, body)
        pairs = action(msg)
        if pairs is None:
            continue
        starts += 1
        args = dict(pairs)
        edits += int(args.get("command") == "str_replace")
        if (
            len(pairs) < 2
            or pairs[1][0] != "new_str"
            or not isinstance(pairs[1][1], str)
        ):
            continue
        path = args.get("path")
        if pairs[0] == ("command", "str_replace"):
            kind = 1
            guess = current
            tail = ["old_str", "path"]
        elif (
            pairs[0][0] == "path"
            and isinstance(path, str)
            and path
            and "\n" not in path
        ):
            kind = 0
            guess = path
            tail = ["old_str", "command"]
        else:
            continue
        new = pairs[1][1]
        prefix = choices(new, displays[guess])
        diagnostic = choices(new, displays[path])
        correct = (
            [key for key, _ in pairs[2:]] == tail
            and len(msg["tool_calls"]) == 1
            and args["command"] == "str_replace"
            and isinstance(path, str)
            and bool(path)
            and "\n" not in path
            and isinstance(args["old_str"], str)
        )
        known = isinstance(path, str) and bool(path) and "\n" not in path
        right = known and guess == path
        flags = [int(x is not None) for x in prefix]
        exact = [int(correct and right and x == args["old_str"]) for x in prefix]
        after = [int(correct and x == args["old_str"]) for x in diagnostic]
        events.append(
            [
                i,
                kind,
                int(correct),
                int(guess is not None),
                int(right),
                *flags,
                *exact,
                *after,
            ]
        )
    return [sum(msg["role"] == "assistant" for msg in messages), starts, edits, events]


def key(text):
    return sha256(text.encode()).digest()


def crosscheck(root):
    import duckdb

    names = ["openhands", "sweagent"]
    prefixes = set()
    excluded = set()
    data = []
    with duckdb.connect(config={"threads": 1, "memory_limit": "1GB"}) as db:
        for part in ("dev", "test", *names):
            query = "select repo,instance_id from read_parquet(?)"
            if part in names:
                query += " limit 120"
            for repo, issue in db.execute(
                query, [str(root / (part + ".parquet"))]
            ).fetchall():
                prefixes.add(repo.lower())
                excluded.add(issue.lower())
        for h, name in enumerate(names):
            stream = db.execute(
                "select repo,instance_id,messages from read_parquet(?)",
                [str(root / (name + ".parquet"))],
            )
            while batch := stream.fetchmany(10):
                for repo, issue, messages in batch:
                    if repo.lower() in prefixes or issue.lower() in excluded:
                        continue
                    data.append(
                        (
                            h,
                            key(repo.lower()),
                            key(issue.lower()),
                            independently(messages, h),
                        )
                    )
    reference = [
        json.loads(line) for line in (HERE / "transfer.jsonl").read_text().splitlines()
    ]
    repos = {value: index for index, value in enumerate(sorted({r[1] for r in data}))}
    issues = {value: index for index, value in enumerate(sorted({r[2] for r in data}))}
    result = Counter(repos=len(repos), issues=len(issues), rows=len(data))
    for (h, r, i, stats), row in zip(sorted(data), reference, strict=True):
        result[names[h] + "_row_differences"] += int(
            [h, repos[r], issues[i], *stats] != row
        )
        result[names[h] + "_triggers"] += len(stats[-1])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(crosscheck(parser.parse_args().root), indent=2, sort_keys=True))
