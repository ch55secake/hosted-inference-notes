"""Repeat the entire search stage with an outer timeout of one second."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns

from experiment import rows, save
from local_run import CHILD


def search(task, code, is_source=False):
    start = perf_counter_ns()
    try:
        worker = subprocess.run(
            [sys.executable, "-I", "-B", str(CHILD)],
            input=json.dumps([task, code, is_source]).encode(),
            capture_output=True,
            timeout=1,
            env={},
            check=True,
        )
    except subprocess.TimeoutExpired:
        ms = round((perf_counter_ns() - start) / 1e6, 3)
        return None, {
            "n": 0,
            "labels": [],
            "sha": None,
            "ms": ms,
            "wall_ms": ms,
            "aborted": True,
            "worker_timeout": True,
        }
    text, report = json.loads(worker.stdout)
    report["wall_ms"] = round((perf_counter_ns() - start) / 1e6, 3)
    return text, report


def choose(root):
    tasks, existing = rows(root / "tasks.jsonl"), rows(root / "chosen.jsonl")

    def one(pair):
        t, r = pair
        assert t["id"] == r["id"]
        s, sm = search(t, t["source"], True)
        if r["meta"]["rewrite"]["green"]:
            a, am = None, {"n": 0, "sha": None, "ms": 0, "labels": []}
        else:
            a, am = search(t, r["picks"]["rewrite"])
        return {
            "id": t["id"],
            "picks": {"source": s, "rewrite": a},
            "meta": {"source": sm, "rewrite": am},
        }

    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(one, zip(tasks, existing, strict=True)))
    for r in results:
        for k in ("source", "rewrite"):
            value = r["picks"][k]
            assert (sha256(value.encode()).hexdigest() if value else None) == r["meta"][
                k
            ]["sha"]
    save(root / "fast-neighbors.jsonl", results)
    print(
        root.name,
        len(results),
        "starts,",
        sum(
            m.get("worker_timeout", False) for r in results for m in r["meta"].values()
        ),
        "outer timeouts",
        flush=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folders", type=Path, nargs="+")
    for folder in p.parse_args().folders:
        choose(folder)
