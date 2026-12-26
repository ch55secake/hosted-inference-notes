# /// script
# requires-python = ">=3.13,<3.14"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Stream paired *data* to the local replay process. Never invoke archived code."""

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

FILES = (
    (
        "openhands.parquet",
        "5144311d73969e9620948c0fd2065cede5bc268feb06bb48344bb31008face4f",
    ),
    (
        "sweagent.parquet",
        "5bc6b9b451f7abb06fd1ad4bc9242a511bdfa565d1a459255bd4404b4ca281dc",
    ),
)
SHELL = ("execute_bash", "bash")
EDITOR = "str_replace_editor"
PILOT = 120


def reject_nonfinite(_):
    raise ValueError("invalid number literal")


def extract(messages, cohort):
    """Assistant-first pass, including omissions. Tags identify packet charges."""
    assistant = calls = tool = batch = unpaired = malformed = 0
    pairs = []
    for i, message in enumerate(messages):
        role = message["role"]
        tool += role == "tool"
        if role != "assistant":
            continue
        assistant += 1
        actions = message["tool_calls"] or []
        calls += len(actions)
        for action in actions:
            function = action.get("function") or {}
            name = function.get("name")
            if name not in (SHELL[cohort], EDITOR):
                continue
            if len(actions) != 1:
                batch += 1
                continue
            if (
                i + 1 == len(messages)
                or messages[i + 1]["role"] != "tool"
                or (i + 2 < len(messages) and messages[i + 2]["role"] == "tool")
            ):
                unpaired += 1
                continue
            identifier = action.get("id")
            args = function.get("arguments")
            observation = messages[i + 1]["content"]
            if (
                action.get("type") != "function"
                or not isinstance(identifier, str)
                or not identifier
                or not isinstance(args, str)
                or not isinstance(observation, str)
                or not observation
            ):
                malformed += 1
                continue
            try:
                obj = json.loads(args, parse_constant=reject_nonfinite)
            except ValueError:
                obj = None
            if not isinstance(obj, dict):
                malformed += 1
                continue
            tag = (
                0
                if name != EDITOR
                else (1 if obj.get("command") == "str_replace" else 2)
            )
            pairs.append((tag, name + "\n" + args, observation))
    return [assistant, calls, tool, batch, unpaired, malformed], pairs


def reverse_index(messages, cohort):
    """Independent receipt-first check of order, category and exact bytes."""
    roles = [m["role"] for m in messages] + [None]
    allowed = ({"execute_bash", "str_replace_editor"}, {"bash", "str_replace_editor"})[
        cohort
    ]
    for j, item in enumerate(messages):
        if roles[j : j + 2] == ["tool", "tool"] or roles[j] != "tool" or not j:
            continue
        before = messages[j - 1]
        if before["role"] != "assistant":
            continue
        match (before.get("tool_calls"), item["content"]):
            case (
                [
                    {
                        "type": "function",
                        "id": str(uid),
                        "function": {"name": str(name), "arguments": str(raw)},
                    }
                ],
                str(text),
            ) if uid and text and name in allowed:
                try:
                    decoded = json.JSONDecoder(parse_constant=reject_nonfinite).decode(
                        raw
                    )
                except ValueError:
                    continue
                if type(decoded) is dict:
                    category = 0
                    if name == "str_replace_editor":
                        category = 2 - (decoded.get("command") == "str_replace")
                    yield (
                        category,
                        b"\n".join((name.encode(), raw.encode())),
                        text.encode(),
                    )


def metadata(db, paths):
    tables = []
    for path, (_, expected) in zip(paths, FILES, strict=True):
        with path.open("rb") as src:
            assert hashlib.file_digest(src, "sha256").hexdigest() == expected
        rows = db.execute(
            "SELECT file_row_number, repo, instance_id FROM read_parquet(?, file_row_number=true) ORDER BY file_row_number",
            [str(path)],
        ).fetchall()
        assert [r[0] for r in rows] == list(range(2500))
        issues = [(repo.lower(), issue) for _, repo, issue in rows]
        assert len({issue for _, issue in issues}) == 2500
        tables.append(issues)
    tasks = set().union(*tables)
    groups = {repo for repo, _ in tasks}
    repo_ids = {
        r: i
        for i, r in enumerate(
            sorted(groups, key=lambda x: hashlib.sha256(x.encode()).digest())
        )
    }
    task_ids = {
        t: i
        for i, t in enumerate(
            sorted(tasks, key=lambda x: hashlib.sha256("\0".join(x).encode()).digest())
        )
    }
    pilots = {r for table in tables for r, _ in table[:PILOT]}
    primary = [{t for t in table if t[0] not in pilots} for table in tables]
    shared = set.intersection(*primary)
    assert [
        (len(group), len({t[0] for t in group})) for group in (*primary, shared)
    ] == [(1744, 967), (1765, 964), (187, 165)]
    return [
        [(repo_ids[r], task_ids[r, t], int(r not in pilots)) for r, t in table]
        for table in tables
    ]


def produce(root, pilot):
    import duckdb

    paths = [root / name for name, _ in FILES]
    with duckdb.connect(config={"threads": 1, "memory_limit": "2GB"}) as db:
        tables = metadata(db, paths)
        sql = "SELECT file_row_number, messages FROM read_parquet(?, file_row_number=true)"
        if pilot:
            sql += f" WHERE file_row_number < {PILOT}"
        for cohort, path in enumerate(paths):
            q = db.execute(sql, [str(path)])
            seen = set()
            while batch := q.fetchmany(12):
                for ordinal, messages in batch:
                    assert ordinal not in seen
                    seen.add(ordinal)
                    metrics, pairs = extract(messages, cohort)
                    check = list(reverse_index(messages, cohort))
                    assert [(t, x.encode(), y.encode()) for t, x, y in pairs] == check
                    row = [cohort, ordinal, *tables[cohort][ordinal], *metrics, pairs]
                    line = json.dumps(row, ensure_ascii=False, separators=(",", ":"))
                    sys.stdout.buffer.write(line.encode() + b"\n")
            assert seen == set(range(PILOT if pilot else 2500))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    if not stat.S_ISFIFO(os.fstat(sys.stdout.fileno()).st_mode):
        raise SystemExit("Pipe directly into replay.py")
    produce(args.root.resolve(), args.pilot)
