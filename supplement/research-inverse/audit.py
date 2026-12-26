# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1"]
# ///
"""An independent, post-hoc cross-check from structured fields and line strings.

Uses neither the token library, the frozen search implementation nor Qwen
serialization. Any disagreements with trigger and decision bits are counted.
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from unicodedata import normalize

NAME = "str_replace_editor"
ORDER = ("path", "new_str", "old_str", "command")
CAT = "Here's the result of running " + chr(96) + "cat -n" + chr(96) + " on "
LINE = re.compile(r"([ ]*[0-9]{1,12})\t([^\n]*)\n")
METHODS = (
    "primary",
    "ends",
    "prefix",
    "width",
    "ngram",
    "fixed",
    "copy",
    "reads",
    "creates",
    "stitched",
)
HERE = Path(__file__).resolve().parent


def fields(msg):
    calls = msg.get("tool_calls") or []
    if msg["role"] == "assistant" and len(calls) == 1:
        f = calls[0]["function"]
        if f["name"] == NAME:
            return json.loads(f["arguments"])
    return {}


def display(request, result):
    args = fields(request)
    if not args or result.get("name") != NAME or result["role"] != "tool":
        return
    if (
        not result.get("tool_call_id")
        or result["tool_call_id"] != request["tool_calls"][0]["id"]
    ):
        return
    key = args.get("path")
    if not isinstance(key, str) or not key or "\n" in key:
        return
    command = args.get("command")
    text = result.get("content") or ""
    if command == "create":
        body = args.get("file_text")
        if (
            isinstance(body, str)
            and body
            and text == "File created successfully at: " + key
        ):
            return key, command, 1, body
        return
    if command == "view":
        header = CAT + key + ":\n"
    elif command == "str_replace":
        header = (
            "The file "
            + key
            + " has been edited. "
            + CAT
            + "a snippet of "
            + key
            + ":\n"
        )
    else:
        return
    if not text.startswith(header):
        return
    position = len(header)
    rows = []
    origin = None
    while match := LINE.match(text, position):
        number = int(match[1])
        if len(match[1]) > 12 or number < 1 or str(number).rjust(6) != match[1]:
            break
        if origin is None:
            origin = number
        if number != origin + len(rows) or "<response clipped>" in match[2]:
            break
        rows.append(match[2])
        position = match.end()
    if rows:
        return key, command, origin, "\n".join(rows)


def run(left, right):
    total = 0
    for a, b in zip(left, right):
        if a != b:
            break
        total += 1
    return total


def rank(replacement, corpus):
    """Direct exhaustive reference rankings, including all aligned n-grams."""
    replacement = replacement.split("\n")
    width = len(replacement)
    sources = [x.split("\n") for x in dict.fromkeys(corpus)]
    prefix = ends = gram = None
    for index, lines in enumerate(sources):
        head = [i for i, t in enumerate(lines) if t == replacement[0]]
        tail = [i for i, t in enumerate(lines) if t == replacement[-1]]
        for start in head:
            a = run(replacement, lines[start:])
            key = (-a, index, start, start + a)
            if prefix is None or key < prefix:
                prefix = key
            for last in tail:
                if start > last:
                    continue
                b = run(replacement[::-1], lines[last::-1])
                length = last - start + 1
                key = (
                    -min(length, width, a + b),
                    -min(length, a, b),
                    abs(width - length),
                    index,
                    start,
                    last + 1,
                )
                if ends is None or key < ends:
                    ends = key
        positions = defaultdict(list)
        for i, t in enumerate(lines):
            positions[t].append(i)
        for x, anchor in enumerate(replacement):
            if anchor.strip():
                for y in positions[anchor]:
                    if y >= x:
                        k = run(replacement[x:], lines[y:])
                        size = len("\n".join(lines[y : y + k])) + 1
                        key = (-size, -k, index, y, x)
                        if gram is None or key < gram:
                            gram = key
    if gram:
        _, _, index, y, x = gram
        gram = (index, y - x, y - x + width)
    top = ends or prefix or gram

    def extract(candidate, fixed=False):
        if candidate:
            index, start, stop = candidate[-3:]
            return "\n".join(sources[index][start : start + width if fixed else stop])
        return None

    return [
        extract(top),
        extract(ends),
        extract(prefix),
        extract(prefix, True),
        extract(gram),
        extract(top, True),
    ]


def candidates(new, prior):
    originals = []
    with_creation = []
    reads = []
    numbered = {}
    for command, origin, body in reversed(prior):
        with_creation.append(body)
        if command != "create":
            originals.append(body)
            for n, line in enumerate(body.split("\n"), origin):
                numbered.setdefault(n, line)
        if command == "view":
            reads.append(body)
    stitched = originals[:]
    for n in sorted(numbered):
        if n - 1 not in numbered:
            end = n + 1
            while end in numbered:
                end += 1
            stitched.append("\n".join(numbered[i] for i in range(n, end)))
    return [
        *rank(new, originals),
        new,
        rank(new, reads)[0],
        rank(new, with_creation)[0],
        rank(new, stitched)[0],
    ]


def inspect(messages):
    memory = defaultdict(list)
    events = {}
    for i, msg in enumerate(messages):
        if msg["role"] == "tool" and i:
            result = display(messages[i - 1], msg)
            if result:
                path, command, origin, text = result
                memory[path].append((command, origin, text))
        a = fields(msg)
        if tuple(a)[:2] != ORDER[:2]:
            continue
        if not isinstance(a["path"], str) or not isinstance(a["new_str"], str):
            continue
        path = normalize("NFC", a["path"])
        new = normalize("NFC", a["new_str"])
        proposals = candidates(new, memory[path])
        canonical = (
            tuple(a) == ORDER
            and a["command"] == "str_replace"
            and isinstance(a["old_str"], str)
        )
        old = normalize("NFC", a["old_str"]) if canonical else None
        bits = []
        for value in proposals:
            attempted = value is not None and "<|im_end|>" not in value
            exact = attempted and canonical and normalize("NFC", value) == old
            bits.append((attempted, exact))
        events[i] = (canonical, bits)
    return events


def id_of(x):
    return sha256(x.encode()).digest()


def compare(rows, reference):
    totals = Counter()
    assert len(rows) == len(reference)
    for i, ((_, _, events), row) in enumerate(
        zip(sorted(rows), reference, strict=True)
    ):
        assert i == row[1]
        hits = {event[0]: event for event in row[7]}
        totals["issues"] += 1
        totals["structured_triggers"] += len(events)
        totals["missing_from_structure"] += len(hits.keys() - events.keys())
        totals["missing_from_ledger"] += len(events.keys() - hits.keys())
        for index in events.keys() & hits.keys():
            row = hits[index]
            canonical, answers = events[index]
            totals["canonical_disagreements"] += int(canonical != row[3])
            for name, (d, k), (tried, exact) in zip(
                METHODS, row[13:], answers, strict=True
            ):
                totals[name + "_attempt_differences"] += int(tried != (d > 0))
                totals[name + "_exact_differences"] += int(
                    exact != (d == k == row[1] - row[2])
                )
                totals[name + "_structured_hits"] += int(exact)
    return totals


def audit(root, split, ref):
    import duckdb

    rows = []
    with duckdb.connect(config={"threads": 1, "memory_limit": "1GB"}) as db:
        stream = db.execute(
            "select repo,instance_id,trajectory from read_parquet(?)",
            [str(root / (split + ".parquet"))],
        )
        while batch := stream.fetchmany(12):
            for repo, issue, msgs in batch:
                rows.append((id_of(repo), id_of(issue), inspect(msgs)))
    return compare(rows, [json.loads(line) for line in ref.read_text().splitlines()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("split", choices=("dev", "test"))
    args = parser.parse_args()
    result = audit(args.root, args.split, HERE / f"events-{args.split}.jsonl")
    print(json.dumps(result, indent=2, sort_keys=True))
