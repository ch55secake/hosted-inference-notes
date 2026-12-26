"""Locate the fixed paper 14 edit population. Every path opened is a vetted digest."""

import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
EARLIER = HERE.parent / "research-toolrounds"
sys.path.insert(0, str(EARLIER))
INDEX_HASH = "4be93e28dcc2fdd9b7d0b898700e0818b1d7170628e7ffa22b00b7e9cab6fff4"
EDITOR = "str_replace_editor"
HEADER = "Here's the result of running " + chr(96) + "cat -n" + chr(96) + " on "


def files(root, split):
    data = (root / "matches-all.jsonl").read_bytes()
    assert sha256(data).hexdigest() == INDEX_HASH
    known = json.loads((EARLIER / "snapshots.json").read_text())
    rows = {}
    for line in data.splitlines():
        entry = json.loads(line)
        if entry["split"] == split:
            assert entry["key"] in known
            rows[entry["issue"]] = entry
    label = next(
        line
        for line in (root / "sdk_constants.txt").read_text().splitlines()
        if line.startswith("TEXT_FILE_CONTENT_TRUNCATED_NOTICE:")
    )
    notice = json.loads(label.split(" = ", 1)[1].split("  #")[0])
    assert len(notice) == 250
    return rows, known, notice


def snapshot(root, row, known, marker, messages):
    key = row["key"]
    assert len(key) == 64 and all(c in "0123456789abcdef" for c in key)
    raw = (root / "source" / key).read_bytes()
    assert sha256(raw).hexdigest() == known[key]
    text = raw.decode().replace("\r\n", "\n").replace("\r", "\n")
    assert len(text) == row["size"] and len(text) > 16000
    rows = (text[:16000] + marker).split("\n")
    display = (
        HEADER
        + row["requested"]
        + ":\n"
        + "".join(f"{i:6d}\t{s}\n" for i, s in enumerate(rows, 1))
    )
    assert display == messages[row["index"]]["content"]
    return raw, text


def unique(text, old):
    if not old:
        return -1
    first = text.find(old)
    if first < 0 or text.find(old, first + 1) >= 0:
        return -1
    return first


def edits(messages, row, text, c):
    path = row["requested"]
    for i in range(row["index"] + 1, len(messages)):
        msg = messages[i]
        before = messages[i - 1]
        if (
            msg["role"] != "tool"
            or msg["name"] != EDITOR
            or before["role"] != "assistant"
        ):
            continue
        calls = before.get("tool_calls") or []
        if len(calls) != 1 or calls[0]["id"] != msg["tool_call_id"]:
            continue
        f = calls[0]["function"]
        if f["name"] != EDITOR:
            continue
        args = json.loads(f["arguments"])
        if args.get("path") != path or args.get("command") != "str_replace":
            continue
        c["requested"] += 1
        old = args.get("old_str") or ""
        if not old or not (msg["content"] or "").startswith(
            f"The file {path} has been edited."
        ):
            continue
        c["accepted"] += 1
        position = unique(text, old)
        if position < 0:
            continue
        c["unique"] += 1
        yield i - 1, args, position


def population(root, split):
    import duckdb

    rows, known, notice = files(root, split)
    with duckdb.connect(config={"threads": 1, "memory_limit": "1GB"}) as db:
        stream = db.execute(
            "select repo,instance_id,trajectory from read_parquet(?)",
            [str(root / (split + ".parquet"))],
        )
        while batch := stream.fetchmany(12):
            for repo, issue, messages in batch:
                stats = Counter()
                evidence = None
                if issue in rows:
                    row = rows[issue]
                    assert row["repo"] == repo
                    raw, text = snapshot(root, row, known, notice, messages)
                    entries = list(edits(messages, row, text, stats))
                    evidence = raw, text, entries
                yield repo, issue, messages, stats, evidence
