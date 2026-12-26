"""Blocked, randomized comparison on six authored process schedules. No model calls."""

import argparse
import hashlib
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path

from quiet_wait import Waiter

SOFT = 80
HARD = 320
SEED = 312026
BLOCKS = 12
POLICIES = ("short", "grace", "long")
# Total scheduled sleep, time to progress, exit status. -1 means no progress.
JOBS = {
    "fast": (5, -1, 0),
    "quiet": (185, -1, 0),
    "long_job": (460, -1, 0),
    "early": (185, 10, 0),
    "middle": (185, 115, 0),
    "failed": (185, -1, 3),
}
CHILD = r"""
import os,sys,time
total,early,rc=map(int,sys.argv[1:])
if early>=0:
    time.sleep(early/1000)
    os.write(1,b"progress\n")
    total-=early
time.sleep(total/1000)
os.write(1,b"result\x00\n")
if rc:
    os.write(2,b"failure\n")
sys.exit(rc)
"""


def expected(case):
    _, early, code = JOBS[case]
    return (
        (b"progress\n" if early >= 0 else b"") + b"result\x00\n",
        b"failure\n" if code else b"",
        code,
    )


def schedule():
    rng = random.Random(SEED)
    tasks = list(JOBS)
    methods = list(POLICIES)
    for r in range(BLOCKS):
        rng.shuffle(tasks)
        for job in tasks:
            rng.shuffle(methods)
            for mode in methods:
                yield r, job, mode


def observe(mode, argv):
    """After the first observation collect to the same nominal 320 ms boundary.

    Short has a 240 ms second wait. Grace uses that remaining wait only
    after an early nonempty return. Subsequent intervals are 320 ms.
    """
    if mode not in POLICIES:
        raise ValueError(mode)
    start = time.monotonic_ns()
    with subprocess.Popen(
        argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    ) as p:
        w = Waiter(p)
        opened = time.monotonic_ns()
        events = []
        try:
            result = w.collect(
                HARD if mode == "long" else SOFT,
                extra_if_empty_ms=HARD - SOFT if mode == "grace" else 0,
            )
            while True:
                events.append(result)
                if result.reason == "exit":
                    break
                if result.reason != "timeout" or len(events) >= 256:
                    raise RuntimeError("Benchmark grant exhausted")
                soft_return = (
                    len(events) == 1 and mode != "long" and not result.extended
                )
                result = w.collect(HARD - SOFT if soft_return else HARD)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
    return events, opened - start


def record(r, job, mode):
    events, startup = observe(
        mode, [sys.executable, "-I", "-S", "-B", "-c", CHILD, *map(str, JOBS[job])]
    )
    actual = (
        b"".join(e.stdout for e in events),
        b"".join(e.stderr for e in events),
        events[-1].returncode,
    )
    assert actual == expected(job)
    return {
        "block": r,
        "case": job,
        "policy": mode,
        "startup_ns": startup,
        "events": [
            [e.reason, e.elapsed_ns, len(e.stdout), len(e.stderr), int(e.extended)]
            for e in events
        ],
        "stdout": hashlib.sha256(actual[0]).hexdigest(),
        "stderr": hashlib.sha256(actual[1]).hexdigest(),
        "exit": actual[2],
    }


def check(x):
    mode = x["policy"]
    events = x["events"]
    out, err, code = expected(x["case"])
    assert x["exit"] == code and events[-1][0] == "exit"
    assert x["stdout"] == hashlib.sha256(out).hexdigest()
    assert x["stderr"] == hashlib.sha256(err).hexdigest()
    assert sum(v[2] for v in events) == len(out) and sum(v[3] for v in events) == len(
        err
    )
    deadlines = []
    for i, (reason, ns, n, m, ext) in enumerate(events):
        assert ext in (0, 1) and ns > 0
        assert not ext or (i == 0 and mode == "grace")
        ms = HARD if i or mode == "long" or ext else SOFT
        if i == 1 and mode != "long" and not events[0][-1]:
            ms = HARD - SOFT
        if i < len(events) - 1:
            assert reason == "timeout" and ns >= ms * 1_000_000
        deadlines.append(ns / 1e6 - ms)
    return deadlines


def summary(rows):
    assert len(rows) == BLOCKS * len(JOBS) * len(POLICIES)
    for x, keys in zip(rows, schedule(), strict=True):
        assert (x["block"], x["case"], x["policy"]) == keys
        check(x)

    def panel(xs):
        deadlines = [a for row in xs for a in check(row)]
        first = []
        total = []
        for row in xs:
            ns = 0
            for e in row["events"]:
                ns += e[1]
                if e[2] or e[3] or e[0] == "exit":
                    first.append(ns / 1e6)
                    break
            total.append(sum(v[1] for v in row["events"]) / 1e6)
        return {
            "runs": len(xs),
            "receipts": sum(len(x["events"]) for x in xs),
            "empty_returns": sum(
                not (v[2] or v[3]) for x in xs for v in x["events"][:-1]
            ),
            "extended": sum(x["events"][0][-1] for x in xs),
            "median_data_ms": statistics.median(first),
            "median_end_ms": statistics.median(total),
            "max_overrun_ms": max(0, max(deadlines)),
            "over_deadline": sum(v > 0 for v in deadlines),
            "over_10ms": sum(v > 10 for v in deadlines),
            "over_50ms": sum(v > 50 for v in deadlines),
        }

    return {
        case: {
            m: panel(
                [
                    x
                    for x in rows
                    if x["policy"] == m and (case == "all" or x["case"] == case)
                ]
            )
            for m in POLICIES
        }
        for case in ("all", *JOBS)
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run", type=Path, help="new output file, outside the release")
    cli.add_argument(
        "--input", type=Path, default=Path(__file__).with_name("timings.json")
    )
    a = cli.parse_args()
    if not __debug__:
        cli.error("Enable assertions")
    if a.run:
        metadata = {
            "os": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "clock": time.get_clock_info("monotonic").resolution,
            "cpu_count": os.cpu_count(),
        }
        with a.run.open("x") as stream:
            rows = [record(*s) for s in schedule()]
            json.dump(
                {"environment": metadata, "rows": rows},
                stream,
                sort_keys=True,
                indent=2,
            )
            stream.write("\n")
    else:
        rows = json.loads(a.input.read_bytes())["rows"]
    print(json.dumps(summary(rows), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
