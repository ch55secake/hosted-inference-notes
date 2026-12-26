"""Measure opt-in wait modes on existing local computation and verification commands."""

import argparse
import hashlib
import json
import platform
import random
import re
import subprocess
import sys
import time
from pathlib import Path
from statistics import median

from quiet_wait import Waiter

BASE = Path(__file__).resolve().parent.parent
COMMANDS = [
    ("frontier", "identity.py"),
    ("frontier", "turns.py"),
    ("frontier", "estimate.py", "test"),
    ("frontier", "recount.py", "test"),
    ("frontier", "verify.py"),
    ("claude-bench", "loader.py", "--split", "all"),
    ("transfer", "verify.py"),
    ("parallel", "verify.py"),
    ("claude-sources", "verify.py"),
]
POLICIES = ["short", "grace", "long"]


def order():
    rng = random.Random(312027)
    choices = list(range(len(COMMANDS)))
    modes = list(POLICIES)
    for b in range(3):
        rng.shuffle(choices)
        for j in choices:
            rng.shuffle(modes)
            for m in modes:
                yield b, j, m


def digest(x):
    return hashlib.sha256(x).hexdigest()


def observe(b, j, m):
    name, *argv = COMMANDS[j]
    root = BASE / ("research-" + name)
    started = time.monotonic_ns()
    with subprocess.Popen(
        [sys.executable, "-E", "-s", "-S", "-B", *argv],
        cwd=root,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as p:
        w = Waiter(p)
        results = []
        try:
            r = w.collect(
                10000 if m == "long" else 1000,
                extra_if_empty_ms=9000 if m == "grace" else 0,
            )
            while True:
                results.append(r)
                if r.reason == "exit":
                    break
                if r.reason != "timeout" or len(results) > 24:
                    raise RuntimeError("Unexpected output volume or duration")
                r = w.collect(
                    9000
                    if len(results) == 1 and m != "long" and not r.extended
                    else 10000
                )
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
    total = time.monotonic_ns() - started
    out = b"".join(x.stdout for x in results)
    err = b"".join(x.stderr for x in results)
    normalized = err
    if COMMANDS[j] == ("frontier", "verify.py"):
        normalized, n = re.subn(
            rb"(?m)^(Ran [0-9]+ tests? in )[0-9.]+s$", rb"\g<1><runtime>s", err
        )
        if n != 1:
            raise ValueError("Unexpected test output format")
    if results[-1].returncode:
        raise RuntimeError("Local workload failed with " + str(results[-1].returncode))
    return {
        "block": b,
        "index": j,
        "mode": m,
        "exit": r.returncode,
        "stdout": digest(out),
        "stderr": digest(err),
        "stable_stderr": digest(normalized),
        "total_ns": total,
        "receipts": [
            [e.reason, e.elapsed_ns, len(e.stdout), len(e.stderr), int(e.extended)]
            for e in results
        ],
    }


def summary(rows):
    for x, k in zip(rows, order(), strict=True):
        assert (x["block"], x["index"], x["mode"]) == k
        assert x["exit"] == 0 and x["receipts"][-1][0] == "exit"
        if x["index"] != 4:
            assert x["stderr"] == x["stable_stderr"]
        for i, (status, ns, out, err, ext) in enumerate(x["receipts"]):
            assert (status == "exit") == (i == len(x["receipts"]) - 1)
            assert status in ("exit", "timeout") and ns > 0 and min(out, err) >= 0
            assert not ext or (i == 0 and x["mode"] == "grace")

    def panel(entries):
        sources = {x["index"] for x in entries}
        raw = {
            j: {(x["stdout"], x["stderr"]) for x in rows if x["index"] == j}
            for j in sources
        }
        stable = {
            j: {(x["stdout"], x["stable_stderr"]) for x in rows if x["index"] == j}
            for j in sources
        }
        first = []
        over = []
        for row in entries:
            events = row["receipts"]
            t = 0
            emitted = False
            for i, (reason, ns, n, m, ext) in enumerate(events):
                ms = 10000 if i or row["mode"] == "long" or ext else 1000
                if i == 1 and row["mode"] != "long" and not events[0][-1]:
                    ms = 9000
                if reason == "timeout":
                    assert ns >= ms * 1_000_000
                over.append(ns / 1e6 - ms)
                t += ns
                if not emitted and (n or m or reason == "exit"):
                    first.append(t / 1e6)
                    emitted = True
        assert len(first) == len(entries)
        return {
            "runs": len(entries),
            "receipts": sum(len(x["receipts"]) for x in entries),
            "silent": sum(
                not (v[2] or v[3]) for x in entries for v in x["receipts"][:-1]
            ),
            "extensions": sum(x["receipts"][0][-1] for x in entries),
            "median_first_ms": median(first),
            "median_end_ms": median(x["total_ns"] / 1e6 for x in entries),
            "max_overrun_ms": max(0, max(over)),
            "over_10ms": sum(t > 10 for t in over),
            "over_deadline": sum(t > 0 for t in over),
            "unstable_raw_commands": sum(len(v) > 1 for v in raw.values()),
            "unstable_adjusted_commands": sum(len(v) > 1 for v in stable.values()),
        }

    return {
        str(j): {
            m: panel(
                [x for x in rows if x["mode"] == m and (j == "all" or x["index"] == j)]
            )
            for m in POLICIES
        }
        for j in ["all", *range(len(COMMANDS))]
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path)
    parser.add_argument(
        "--input", type=Path, default=Path(__file__).with_name("local.json")
    )
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    if args.run:
        with args.run.open("x") as f:
            rows = []
            for key in order():
                rows.append(observe(*key))
                print(*key, len(rows), file=sys.stderr, flush=True)
            json.dump(
                {
                    "os": platform.system(),
                    "arch": platform.machine(),
                    "python": platform.python_version(),
                    "rows": rows,
                },
                f,
                indent=2,
                sort_keys=True,
            )
            f.write("\n")
    else:
        rows = json.loads(args.input.read_bytes())["rows"]
    print(json.dumps(summary(rows), indent=2, sort_keys=True, allow_nan=False))
