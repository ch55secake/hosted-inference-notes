# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Independent reconstruction from the source parquet and the numerical ledger.

Read each assistant request before its receipt. Work in UTF-8 bytes and copy
entire earlier numbered lines, never regenerating the archived body.
"""

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import duckdb

HEADER = (
    b"Here's the result of running " + bytes([96]) + b"cat -n" + bytes([96]) + b" on "
)


@dataclass
class Window:
    position: int
    last: int
    rows: dict
    eof: bool
    ending: bool | None


def extract(wire, prefix, shape, start, end):
    if wire.startswith(b"ERROR:"):
        return "error"
    if b"<response clipped>" in wire:
        return "clip"
    if not shape or not wire.startswith(prefix) or not wire.endswith(b"\n"):
        return "shape"
    plain = wire.decode()
    if any(s in plain for s in "\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"):
        return "separator"
    data = {}
    length = -1
    for i, line in enumerate(wire[len(prefix) :].splitlines(keepends=True), start):
        label, sep, body = line.partition(b"\t")
        if not sep or label != str(i).rjust(6).encode():
            return "number"
        data[i] = line
        length += len(body.decode())
    if not data or length > 16000:
        return "size"
    last = max(data)
    if shape == 1 and last != end:
        return "length"
    ending = None
    if shape == 2:
        ending = data[last].endswith(b"\t\n") and data[last].count(b"\t") == 1
        if ending:
            del data[last]
    return (data, ending) if data else "empty"


def assemble(prefix, history, lo, hi):
    # Copy the latest available numbered byte strings, retaining all tabs.
    seen = {}
    for w in reversed(history):
        for n, line in w.rows.items():
            if lo <= n <= hi:
                seen.setdefault(n, line)
    if len(seen) != hi - lo + 1:
        return None
    ordered = [seen[n] for n in sorted(seen)]
    if sum(len(row.split(b"\t", 1)[1].decode()) for row in ordered) - 1 > 16000:
        return None
    return prefix + b"".join(ordered)


def agrees(w, rows, end_known, terminal):
    n = max(rows)
    if w.eof and w.last < n:
        return False
    if end_known and n < w.last:
        return False
    if terminal is not None and w.ending is not None and terminal != w.ending:
        return False
    return all(w.rows[i] == rows[i] for i in w.rows.keys() & rows.keys())


def measure(messages, total):
    last_tool = -1
    seen_user = False
    last_edit = defaultdict(lambda: -1)
    barrier = defaultdict(lambda: -1)
    by_path = defaultdict(list)
    traces = []
    current = {}
    receipts = 0
    for i, msg in enumerate(messages):
        if msg["role"] == "user":
            if seen_user:
                last_tool = i
            seen_user = True
        if msg["role"] != "assistant" or not msg.get("tool_calls"):
            continue
        calls = msg["tool_calls"]
        if (
            len(calls) != 1
            or i + 1 >= len(messages)
            or messages[i + 1]["role"] != "tool"
        ):
            last_tool = i
            continue
        call = calls[0]
        receipt = messages[i + 1]
        func = call["function"]
        assert call["id"] == receipt["tool_call_id"] and receipt["name"] == func["name"]
        receipts += 1
        if func["name"] != "str_replace_editor":
            last_tool = i
            continue
        args = json.loads(func["arguments"])
        path = args["path"]
        if args["command"] != "view" or not set(args).issubset(
            {"command", "path", "view_range"}
        ):
            last_tool = last_edit[path] = barrier[path] = i
            continue
        total["views"] += 1
        prefix = HEADER + path.encode() + b":\n"
        lo, hi, kind = 1, 0, 2
        if "view_range" in args:
            kind = 0
            r = args["view_range"]
            if isinstance(r, list) and len(r) == 2 and all(type(x) is int for x in r):
                lo, hi = r
                if lo >= 1:
                    kind = 3 if hi == -1 else int(hi >= lo)
        hist = by_path[path]
        segment = [w for w in hist if w.position > barrier[path]]
        if kind == 1:
            total["finite"] += 1
            proposals = {
                "never": assemble(prefix, hist, lo, hi),
                "own": assemble(
                    prefix, [w for w in hist if w.position > last_edit[path]], lo, hi
                ),
                "strict": assemble(
                    prefix, [w for w in segment if w.position > last_tool], lo, hi
                ),
            }
            # Try every possible starting point for a cache generation.
            forecasts = [
                assemble(prefix, segment[k:], lo, hi) for k in range(len(segment))
            ]

        wire = (receipt["content"] or "").encode()
        if kind == 1:
            for label, guess in proposals.items():
                if guess is not None:
                    total[label + "_candidates"] += 1
                    if guess != wire:
                        total[label + "_wrong"] += 1
                        suffix = "_error" if wire.startswith(b"ERROR:") else "_other"
                        total[label + "_wrong" + suffix] += 1
        item = extract(wire, prefix, kind, lo, hi)
        if isinstance(item, str):
            if kind == 1:
                total["excluded_" + item] += 1
            barrier[path] = i
            continue
        rows, ending = item
        gap = int(bool(segment) and segment[-1].position < last_tool)
        if not segment:
            current[path] = []
            traces.append(current[path])
        floor = len(segment)
        while floor > 0 and agrees(segment[floor - 1], rows, kind != 1, ending):
            floor -= 1
        if kind == 1:
            proved = False
            for k, candidate in enumerate(forecasts):
                if candidate is not None and k >= floor:
                    assert candidate == wire
                    proved = True
            total["local_matches"] += int(proved)
        payload = [line.split(b"\t", 1)[1].decode().strip() for line in rows.values()]
        current[path].append(
            [gap, lo, max(rows), kind, floor, len(wire), int(any(payload))]
        )
        hist.append(Window(i, max(rows), rows, kind != 1, ending))
        total["observations"] += 1
    assert receipts == sum(1 for m in messages if m["role"] == "tool")
    return traces


def check(root, ledger):
    counts = Counter(strict_wrong=0)
    expected = json.loads(ledger.with_suffix(".json").read_text())["counts"]
    traces = [json.loads(line)[3] for line in ledger.read_text().splitlines()]
    source = str(root / (ledger.stem + ".parquet"))
    with duckdb.connect(config={"threads": 1, "memory_limit": "500MB"}) as db:
        ids = db.execute(
            "select instance_id from read_parquet(?) order by sha256(repo), sha256(instance_id)",
            [source],
        ).fetchall()
        index = {r[0]: i for i, r in enumerate(ids)}
        assert len(index) == len(traces)
        q = db.execute("select instance_id, trajectory from read_parquet(?)", [source])
        while records := q.fetchmany(32):
            for issue, messages in records:
                j = index.pop(issue)
                assert measure(messages, counts) == traces[j], j
        assert not index
    for k in (
        "views",
        "finite",
        "observations",
        "local_matches",
        "never_candidates",
        "never_wrong",
        "own_candidates",
        "own_wrong",
        "strict_candidates",
        "strict_wrong",
    ):
        assert counts[k] == expected[k], k
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("ledgers", type=Path, nargs="+")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled")
    print(
        json.dumps(
            {p.stem: check(args.root, p) for p in args.ledgers},
            sort_keys=True,
            indent=2,
        )
    )
