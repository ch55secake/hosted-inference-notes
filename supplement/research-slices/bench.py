"""Local time cost of generating the snippets, independent of the agent outcomes.

Executions use the same safe test setup as cases.py. Each arm in a round
gets a fresh module and a fresh closure, prepared outside the stopwatch.
The diagnostic and source are assumed available in host memory.
"""
import gc
import json
from pathlib import Path
import random
from statistics import median
import time

import cases
import packet
import prepare

HERE = Path(__file__).resolve().parent
SEED = 371226
REPEATS = 15


def wrap(run):
    try:
        return run()
    except Exception as exc:
        return type(exc).__name__


def one(key, mode, text, query, stack):
    lib = cases.load(text)
    bad = cases.example(key, lib, 0)
    good = cases.example(key, lib, 1)
    t0 = time.perf_counter_ns()
    if mode == "path":
        t_bad = packet.PathRecorder(cases.FILENAME)
        t_good = packet.PathRecorder(cases.FILENAME)
        with t_bad:
            wrap(bad)
        with t_good:
            wrap(good)
        result = packet.packet(text, query, stack, t_bad, t_good)
    else:
        wrap(bad)
        result = packet.packet(text, query, stack) if mode == "search" else ""
    t1 = time.perf_counter_ns()
    return t1 - t0, result


def run():
    rng = random.Random(SEED)
    timings = {}
    for key in cases.CASES:
        text, inputs = prepare.inputs(key)
        got, stack = cases.observe(key, text, 0)
        want, _ = cases.observe(key, cases.source(key, True), 0)
        query = prepare.NOTES[key] + "\n" + got + "\n" + want
        timing = []
        for i in range(REPEATS+1):
            order = list(prepare.ARMS)
            rng.shuffle(order)
            row = {}
            for arm in order:
                elapsed, view = one(key, arm, text, query, stack)
                assert inputs[arm] == inputs["plain"] + ("\nSelected source lines:\n" + view if view else "")
                row[arm] = elapsed
            if i:
                timing.append(row)
        timings[key] = timing
    return timings


def describe(times):
    assert set(times) == set(cases.CASES)
    out = {}
    for a in ("path", "search"):
        values = []
        for key in sorted(times):
            rows = times[key]
            assert len(rows) == REPEATS and all(set(r) == set(prepare.ARMS) for r in rows)
            assert all(v > 0 for r in rows for v in r.values())
            values.append(median(r[a]-r["plain"] for r in rows)/1e6)
        out[a] = {"median_ms": median(values), "slowest_case_median_ms": max(values)}
    return out


if __name__ == "__main__":
    measurements = run()
    print(describe(measurements))
    (HERE / "timing.json").write_text(json.dumps(measurements, indent=2) + "\n")
