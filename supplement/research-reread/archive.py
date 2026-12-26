# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Convert inert view records into numerical observations, without source text."""

import argparse
import json
import re
from collections import Counter
from dataclasses import astuple, dataclass, field
from hashlib import sha256
from pathlib import Path

from intervals import BOUNDED, TO_END, WHOLE, Event

EDITOR = "str_replace_editor"
HEADER = "Here's the result of running " + chr(96) + "cat -n" + chr(96) + " on "
UNSUPPORTED = re.compile(r"[\r\v\f\x1c-\x1e\x85\u2028\u2029]")
LIMIT = 16_000
COUNTS = (
    "turns",
    "tools",
    "views",
    "finite",
    "finite_bytes",
    "finite_errors",
    "finite_clips",
    "bounded_sources",
    "whole_sources",
    "end_sources",
    "unsupported",
    "nonviews",
    "unpaired_calls",
    "unpaired_tools",
    "later_users",
    "own_resets",
    "never_candidates",
    "never_wrong",
    "own_candidates",
    "own_wrong",
    "strict_candidates",
    "strict_wrong",
    "local_matches",
    "local_covered",
    "local_wrong",
    "invalid_covered",
    "row_conflicts",
    "length_conflicts",
    "terminal_conflicts",
)


def render(path, start, rows):
    return (
        HEADER
        + path
        + ":\n"
        + "".join(f"{n:6}\t{row}\n" for n, row in enumerate(rows, start))
    )


def predict(cache, path, lo, hi):
    """Use only prior rows and current request arguments, including on errors."""
    if hi - lo + 1 > len(cache):
        return None
    try:
        rows = [cache[n] for n in range(lo, hi + 1)]
    except KeyError:
        return None
    if len("\n".join(rows)) > LIMIT:
        return None
    return render(path, lo, rows)


def paired(messages, i):
    if not 0 < i < len(messages):
        return None
    before, after = messages[i - 1], messages[i]
    calls = before.get("tool_calls") or []
    if before["role"] != "assistant" or after["role"] != "tool" or len(calls) != 1:
        return None
    call = calls[0]
    if not call.get("id") or call["id"] != after.get("tool_call_id"):
        return None
    if call["function"]["name"] != after.get("name"):
        return None
    return call["function"]


def arguments(call):
    if call is None or call["name"] != EDITOR:
        return None
    try:
        fields = json.loads(call["arguments"])
    except (TypeError, ValueError):
        return None
    if not isinstance(fields, dict) or not isinstance(fields.get("path"), str):
        return None
    return fields


def shape(args):
    if "view_range" not in args:
        return WHOLE, 1, None
    v = args["view_range"]
    if isinstance(v, list) and len(v) == 2 and all(type(n) is int for n in v):
        if 0 < v[0] <= v[1]:
            return BOUNDED, v[0], v[1]
        if v[0] > 0 and v[1] == -1:
            return TO_END, v[0], None
    return 0, None, None


@dataclass(frozen=True, slots=True)
class Source:
    kind: int
    lo: int
    rows: tuple[str, ...]
    terminal: bool | None

    @property
    def hi(self):
        return self.lo + len(self.rows) - 1


def source(path, request, reply):
    kind, lo, hi = request
    header = HEADER + path + ":\n"
    if (
        not kind
        or not path
        or "\n" in path
        or UNSUPPORTED.search(reply)
        or "<response clipped>" in reply
        or not reply.startswith(header)
        or not reply.endswith("\n")
    ):
        return None
    raw = reply[len(header) : -1].split("\n")
    if kind == BOUNDED and len(raw) != hi - lo + 1:
        return None
    rows = tuple(row.partition("\t")[2] for row in raw)
    if len("\n".join(rows)) > LIMIT or render(path, lo, rows) != reply:
        return None
    terminal = None
    if kind == WHOLE:
        terminal = rows[-1] == ""
        if terminal:
            rows = rows[:-1]
    return Source(kind, lo, rows, terminal) if rows else None


def incompatible(left, right):
    """A pair determines overlap, length and terminal-line restrictions."""
    if (left.kind != BOUNDED and right.hi > left.hi) or (
        right.kind != BOUNDED and left.hi > right.hi
    ):
        return "length_conflicts"
    if left.kind == right.kind == WHOLE and left.terminal != right.terminal:
        return "terminal_conflicts"
    lo, hi = max(left.lo, right.lo), min(left.hi, right.hi)
    if lo <= hi and (
        left.rows[lo - left.lo : hi - left.lo + 1]
        != right.rows[lo - right.lo : hi - right.lo + 1]
    ):
        return "row_conflicts"
    return None


@dataclass
class Segment:
    clock: int = 0
    trace: list = field(default_factory=list)
    prior: list = field(default_factory=list)
    rows: dict = field(default_factory=dict)
    recent: dict = field(default_factory=dict)

    def append(self, src, response, candidate, clock, count):
        floor = 0
        for k, prev in enumerate(self.prior):
            conflict = incompatible(prev, src)
            if conflict:
                floor = k + 1
                count[conflict] += 1
        if src.kind == BOUNDED:
            # This condition is necessary for ANY witness to claim this read.
            # An earlier incompatible pair elsewhere may rule out the hit too.
            last = min(self.recent.get(n, -1) for n in range(src.lo, src.hi + 1))
            if floor <= last:
                if candidate != response:
                    raise AssertionError("A potentially credited answer differs")
                count["local_matches"] += 1
        j = len(self.prior)
        self.trace.append(
            astuple(
                Event(
                    int(j > 0 and clock != self.clock),
                    src.lo,
                    src.hi,
                    src.kind,
                    floor,
                    len(response.encode()),
                    int(any(row.strip() for row in src.rows)),
                )
            )
        )
        self.prior.append(src)
        self.rows.update(enumerate(src.rows, src.lo))
        self.recent.update((n, j) for n in range(src.lo, src.hi + 1))
        self.clock = clock


def measure(messages):
    count = Counter()
    active, never, own, strict = {}, {}, {}, {}
    traces = []
    clock = 0
    users = 0
    for i, msg in enumerate(messages):
        if msg["role"] == "user":
            if users:
                count["later_users"] += 1
                clock += 1
                strict.clear()
            users += 1
        if msg["role"] == "assistant":
            count["turns"] += 1
            if msg.get("tool_calls") and not paired(messages, i + 1):
                count["unpaired_calls"] += 1
                clock += 1
                strict.clear()
        if msg["role"] != "tool":
            continue
        count["tools"] += 1
        call = paired(messages, i)
        count["unpaired_tools"] += int(call is None)
        args = arguments(call)
        if (
            args is None
            or args.get("command") != "view"
            or set(args) - {"command", "path", "view_range"}
        ):
            count["nonviews"] += 1
            clock += 1
            strict.clear()
            if args is not None:
                path = args["path"]
                active.pop(path, None)
                own.pop(path, None)
                count["own_resets"] += 1
            continue

        count["views"] += 1
        path = args["path"]
        request = shape(args)
        kind, lo, hi = request
        candidate = None
        segment = active.get(path)
        controls = {"never": never, "own": own, "strict": strict}
        if kind == BOUNDED:
            count["finite"] += 1
            if segment is not None:
                candidate = predict(segment.rows, path, lo, hi)
            predictions = {
                name: predict(store.get(path, {}), path, lo, hi)
                for name, store in controls.items()
            }

        # No current reply is consulted before the predictions above.
        response = msg["content"] or ""
        src = source(path, request, response)
        if kind == BOUNDED:
            count["finite_bytes"] += len(response.encode())
            count["finite_errors"] += int(response.startswith("ERROR:"))
            count["finite_clips"] += int("<response clipped>" in response)
            for name, answer in predictions.items():
                if answer is not None:
                    count[name + "_candidates"] += 1
                    count[name + "_wrong"] += int(answer != response)
            if candidate is not None:
                count["local_covered"] += 1
                count["local_wrong"] += int(candidate != response)
                count["invalid_covered"] += int(src is None)
        if src is None:
            count["unsupported"] += 1
            active.pop(path, None)
            strict.pop(path, None)
            continue
        count[
            {BOUNDED: "bounded_sources", WHOLE: "whole_sources", TO_END: "end_sources"}[
                kind
            ]
        ] += 1
        if segment is None:
            segment = active[path] = Segment()
            traces.append(segment.trace)
        segment.append(src, response, candidate, clock, count)
        for store in controls.values():
            store.setdefault(path, {}).update(enumerate(src.rows, src.lo))

    assert not set(count).difference(COUNTS)
    return [count[k] for k in COUNTS], traces


def digest(s):
    return sha256(s.encode()).digest()


def ledger(path, split):
    import duckdb

    items = []
    with duckdb.connect(config={"threads": 1, "memory_limit": "500MB"}) as db:
        q = db.execute(
            "select repo, instance_id, trajectory from read_parquet(?)",
            [str(path / (split + ".parquet"))],
        )
        while batch := q.fetchmany(32):
            for repo, issue, messages in batch:
                items.append((digest(repo), digest(issue), *measure(messages)))
                if len(items) % 500 == 0:
                    print(split, len(items), flush=True)
    repos = sorted({r[0] for r in items})
    assert (len(items), len(repos)) == ((1605, 350) if split == "dev" else (4701, 1473))
    assert len({r[1] for r in items}) == len(items)
    index = {name: i for i, name in enumerate(repos)}
    for j, (repo, _, counters, traces) in enumerate(sorted(items)):
        yield [index[repo], j, counters, traces]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("split", choices=("dev", "test"))
    p.add_argument("out", type=Path)
    args = p.parse_args()
    with args.out.open("x") as f:
        for record in ledger(args.root, args.split):
            print(json.dumps(record, separators=(",", ":")), file=f)
    print("Saved", args.split, flush=True)
