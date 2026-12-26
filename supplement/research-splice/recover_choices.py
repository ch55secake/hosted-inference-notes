"""Apply the original local selector with an explicit outer timeout outcome.

The first main selection batch aborted on an unhandled 60-second subprocess
timeout, before saving any results. This wrapper leaves the worker, its
limits and its search untouched. A timed-out process contributes no program.
"""

import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter_ns

import local_run

ORIGINAL = local_run.search


def allowed(task, code, is_source=False):
    start = perf_counter_ns()
    try:
        return ORIGINAL(task, code, is_source)
    except subprocess.TimeoutExpired as exc:
        if exc.timeout != 60:
            raise
        ms = round((perf_counter_ns() - start) / 1e6, 4)
        print(
            "Outer timeout",
            task["id"],
            "source" if is_source else "rewrite",
            ms,
            flush=True,
        )
        # No inner measurements survive a killed worker. Charge wall time for
        # both ledgers. Missing internal trial counts are explicitly unknown.
        return None, {
            "n": 0,
            "sha": None,
            "labels": [],
            "wall_ms": ms,
            "ms": ms,
            "aborted": True,
            "worker_timeout": True,
        }


def choose(root, workers):
    local_run.search = allowed
    try:
        with ThreadPoolExecutor(workers) as pool:
            local_run.choose(root, pool)
    finally:
        local_run.search = ORIGINAL


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    a = parser.parse_args()
    choose(a.root, a.workers)
