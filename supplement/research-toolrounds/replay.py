# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "numpy==2.5.5"]
# ///
"""Count and price recoverable end-of-file reads on the frozen trajectory split."""

import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np

import qwen
from inputs import connection, rows
from lineview import lines, read_range
from snapshots import HEADER, read_args

HERE = Path(__file__).resolve().parent
CAPS = (128, 256, 512, 1024, 2048, 4096)
PRIMARY = 1024
BT = chr(96)
OVERSHOOT = re.compile(
    r"ERROR:\nInvalid @view_range@ parameter: \[(\d+), (\d+)\]\. Its second element "
    r"@(\d+)@ should be smaller than the number of lines in the file: @(\d+)@\.".replace(
        "@", BT
    )
)
START_ERROR = re.compile(
    r"ERROR:\nInvalid @view_range@ parameter: \[(-?\d+), (-?\d+)\]\. Its first element "
    r"@(-?\d+)@ should be within the range of lines of the file: \[1, (\d+)\]\.".replace(
        "@", BT
    )
)


def match_range(args, out):
    # This is an archive filter. A running editor already knows its
    # arguments, all file metadata and its typed validation result.
    match = OVERSHOOT.fullmatch(out)
    if not match:
        return None
    a, b, echo, n = map(int, match.groups())
    if args.get("view_range") != [a, b] or b != echo or not 1 <= a <= n < b:
        return None
    assert read_range(a, b, n) == (a, n)
    return a, n


def interval(args, path, first, n):
    if not args or args["path"] != path:
        return None
    if "view_range" not in args:
        return "whole" if first == 1 else None
    if args["view_range"] == [first, n]:
        return "number"
    if args["view_range"] == [first, -1]:
        return "sentinel"
    return None


def numbered_response(path, first, rows):
    return (
        HEADER
        + path
        + ":\n"
        + "".join(f"{index:6}\t{line}\n" for index, line in enumerate(rows, first))
    )


def note(n):
    return f"NOTE: EOF at line {n}.\n"


def recover(snapshot, path, start, end, original_error, charge, cap=PRIMARY):
    """Read-only reference handler on an already authorized stable text snapshot.

    Only called after typed out-of-range validation. It never opens paths,
    retries commands or rewrites old context. charge counts the wrapped result.
    """
    content = lines(snapshot)
    n = len(content)
    if type(start) is not int or type(end) is not int or not 1 <= start <= n < end:
        return original_error
    first, last = read_range(start, end, n)
    body = note(n) + numbered_response(path, first, content[first - 1 : last])
    return body if charge(body) <= cap else original_error


def payload(text, path, first, n, allow_phantom):
    """Verify actual row boundaries and reconstruct the canonical response."""
    hdr = HEADER + path + ":\n"
    if (
        not text.startswith(hdr)
        or not text.endswith("\n")
        or "<response clipped>" in text
    ):
        return None
    raw = text[len(hdr) : -1].split("\n")
    if allow_phantom and len(raw) == n - first + 2 and raw[-1] == f"{n + 1:6}\t":
        raw.pop()
    if len(raw) != n - first + 1:
        return None
    content = [x.partition("\t")[2] for x in raw]
    canonical = numbered_response(path, first, content)
    if canonical != hdr + "\n".join(raw) + "\n":
        return None
    return canonical


@dataclass
class Error:
    obs: int
    size: int | None = None
    literal: bool = False
    prose: bool = False
    style: str = ""


def inspect(msgs, counter, c):
    errors = []
    for i, msg in enumerate(msgs):
        if msg["role"] != "tool":
            continue
        c["tools"] += 1
        args = read_args(msgs, i)
        if args is None:
            continue
        c["reads"] += 1
        if args.get("view_range"):
            c["range_reads"] += 1
        out = msg["content"]
        c["read_errors"] += int(out.startswith("ERROR:"))
        if START_ERROR.fullmatch(out):
            c["bad_start"] += 1
            nxt = read_args(msgs, i + 2)
            if nxt and nxt["path"] == args["path"]:
                c["bad_start_same_file_retry"] += 1
            continue
        bounds = match_range(args, out)
        if not bounds:
            continue
        first, n = bounds
        c["overshoot"] += 1
        c["from_one"] += int(first == 1)
        error = Error(i)
        errors.append(error)
        nxt = read_args(msgs, i + 2)
        if not nxt or nxt["path"] != args["path"]:
            continue
        c["same_file_retry"] += 1
        style = interval(nxt, args["path"], first, n)
        if not style:
            continue
        c["interval"] += 1
        c["interval_" + style] += 1
        error.style = style
        error.prose = bool((msgs[i + 1]["content"] or "").strip())
        c["interval_prose"] += int(error.prose)
        answer = msgs[i + 2]["content"]
        body = payload(answer, args["path"], first, n, style == "whole")
        if body is None:
            c["unverified_interval"] += 1
            continue
        c["verified"] += 1
        error.literal = answer == body
        c["literal"] += int(error.literal)
        if i + 3 >= len(msgs) or msgs[i + 3]["role"] != "assistant":
            c["no_immediate_consumer"] += 1
            continue
        error.size = counter.obs(note(n) + body)
    return errors


def record(c, ledger, prefix):
    c[prefix + "fresh"] += ledger.fresh
    c[prefix + "cached"] += ledger.cached
    c[prefix + "output"] += ledger.output
    c[prefix + "calls"] += ledger.calls
    c[prefix + "warm10"] += ledger.units10()
    c[prefix + "cold10"] += ledger.units10(read10=10)
    c[prefix + "free_cache10"] += ledger.units10(read10=0)
    c[prefix + "flat_token10"] += ledger.units10(read10=10, output10=10)


def score(msgs, counter, verify=False):
    c = Counter(issues=1)
    turns = list(counter.turns(msgs, verify=verify))
    index = {t.index: t for t in turns}
    base = qwen.price(turns, counter.prompt_tail)
    record(c, base, "base_")
    errors = inspect(msgs, counter, c)
    c["with_overshoot"] += int(bool(errors))
    c["with_bad_start"] += int(c["bad_start"] > 0)
    c["with_interval"] += int(c["interval"] > 0)
    for cap in CAPS:
        label = f"b{cap}_"
        drop = set()
        overrides = {}
        pessimistic = {}
        for error in errors:
            i = error.obs
            if i + 1 not in index:
                c[label + "terminal"] += 1
                continue
            original = counter.obs(msgs[i]["content"])
            if error.size is not None and error.size > cap:
                c[label + "abstain"] += 1
                continue
            if error.size is None or error.prose:
                # No credit. Retain every later recorded turn, and charge
                # the entire replacement cap whenever the output is unknown.
                penalty = max(0, cap - original)
                pessimistic[i + 1] = index[i + 1].prelude + penalty
                c[label + "unknown"] += 1
                c[label + "extra_upper"] += penalty
                continue
            assert index[i + 1].prelude == original
            assert index[i + 3].prelude == counter.obs(msgs[i + 2]["content"])
            assert i + 3 not in drop and i + 1 not in overrides
            drop.add(i + 1)
            overrides[i + 3] = error.size
            c[label + "matched"] += 1
            c[label + "matched_" + error.style] += 1
            c[label + "literal"] += int(error.literal)
            c[label + "old_errors"] += original
            c[label + "old_bodies"] += index[i + 3].prelude
            c[label + "new_bodies"] += error.size
            c[label + "removed_outputs"] += index[i + 1].completion
        c[label + "affected"] += int(bool(drop))
        assert not overrides.keys() & pessimistic.keys()
        hits = qwen.price(turns, counter.prompt_tail, overrides, drop)
        bound = qwen.price(turns, counter.prompt_tail, overrides | pessimistic, drop)
        assert base.calls - bound.calls == len(drop)
        assert base.output - bound.output == c[label + "removed_outputs"]
        assert bound.units10() >= hits.units10()
        record(c, bound, label)
        c[label + "hits_only_warm10"] += hits.units10()
        c[label + "benefit_warm10"] += base.units10() - bound.units10()
        c[label + "costlier"] += int(base.units10() < bound.units10())
    return c


def intervals(groups):
    # Resample repositories, keeping count, cost and denominator together.
    keys = [
        "issues",
        "overshoot",
        "base_calls",
        "base_warm10",
        "b1024_matched",
        "b1024_affected",
        "b1024_benefit_warm10",
        "interval",
    ]
    data = np.array(
        [[groups[k][v] for v in keys] for k in sorted(groups)], dtype=np.int64
    )
    rng = np.random.default_rng(251226)
    estimates = defaultdict(list)
    for _ in range(100):
        ids = rng.integers(0, len(data), size=(100, len(data)))
        tasks, errors, calls, cost, hits, affected, gain, intent = data[ids].sum(1).T
        for k, r in {
            "matched_per_error": hits / errors,
            "matched_per_call": hits / calls,
            "affected_per_issue": affected / tasks,
            "warm_savings_fraction": gain / cost,
            "interval_per_error": intent / errors,
        }.items():
            estimates[k].extend(r)
    return {k: np.quantile(v, [0.025, 0.975]).tolist() for k, v in estimates.items()}


def analyze(data, split):
    counter = qwen.Counter(data)
    groups = defaultdict(Counter)
    labels = defaultdict(Counter)
    counts = Counter()
    proof = []
    with connection() as db:
        cursor = db.execute(
            """
            select trajectory_id,repo,instance_id,trajectory,resolved
            from read_parquet(?)
        """,
            [str(data / f"{split}.parquet")],
        )
        for i, (tid, repo, issue, msgs, resolved) in enumerate(rows(cursor)):
            counts_i = score(msgs, counter, verify=(i < 3))
            groups[repo].update(counts_i)
            labels[str(resolved)].update(counts_i)
            counts.update(counts_i)
            proof.append((tid, sorted(counts_i.items())))
            if (i + 1) % 500 == 0:
                print(split, i + 1, flush=True)
    counts["repos"] = len(groups)
    assert counts["issues"] == (1605 if split == "dev" else 4701)
    assert counts["repos"] == (350 if split == "dev" else 1473)
    verdict = (
        counts["b1024_matched"] >= 0.75 * counts["overshoot"]
        and counts["b1024_affected"] >= 0.15 * counts["issues"]
        and counts["b1024_benefit_warm10"] > 0
    )
    return {
        "counts": dict(counts),
        "by_archived_resolution": {
            k: {
                x: v[x]
                for x in (
                    "issues",
                    "base_calls",
                    "overshoot",
                    "b1024_matched",
                    "b1024_affected",
                )
            }
            for k, v in labels.items()
        },
        "repository_intervals": intervals(groups),
        "meets_rule": verdict,
        "ledger_sha256": sha256(json.dumps(sorted(proof)).encode()).hexdigest(),
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for split in sys.argv[2:] or ("dev", "test"):
        assert split in ("dev", "test")
        result = analyze(root, split)
        print(split, result["meets_rule"], result["repository_intervals"], flush=True)
        (HERE / f"replay-{split}.json").write_text(
            json.dumps(result, sort_keys=True, indent=2) + "\n"
        )
