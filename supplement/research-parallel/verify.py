"""Verify study 33 from text-free task records. Raw ATIF rerun is optional."""

import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

import analyze
import bench
import counter
import figures
import read_orders

HERE = Path(__file__).resolve().parent


def check_hashes():
    for manifest in ("implementation.sha256", "observations.sha256", "audit.sha256"):
        for line in (HERE / manifest).read_text().splitlines():
            digest, name = line.split()
            path = (HERE / name).resolve()
            assert path.is_relative_to(HERE.parent)
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError("Digest mismatch for " + name)


def primary(rows, report):
    """Independent ratio and percentile calculation from task-level pairs."""
    for model in counter.SYSTEMS:
        counts = [r["strict"] for r in rows if r["model"] == model]
        record = report["models"][model]["strict"]
        totals = Counter()
        for c in counts:
            totals.update(c)
        totals["extra"] = totals["direct"] - totals["body_hits"]
        assert totals == Counter(record["totals"])
        values = [
            (c.get("direct", 0) - c.get("body_hits", 0), c.get("tools", 0))
            for c in counts
        ]
        rng = random.Random(261239)
        rates = []
        for _ in range(10_000):
            sample = rng.choices(range(len(values)), k=len(values))
            numerator = sum(values[j][0] for j in sample)
            denominator = sum(values[j][1] for j in sample)
            if denominator:
                rates.append(100 * numerator / denominator)
        rates.sort()
        ci = [rates[249], rates[9749]] if len(rates) == 10_000 else None
        frozen = record["coverage"]["extra_per_100_tools"]
        assert frozen["interval95"] == ci
        assert frozen["undefined_draws"] == 10000 - len(rates)
        assert frozen["value"] == (
            100 * totals["extra"] / totals["tools"] if totals["tools"] else None
        )


def audit(raw=None, paper=None):
    check_hashes()
    for split in ("dev", "test"):
        rows = list(
            map(json.loads, (HERE / (split + ".jsonl")).read_bytes().splitlines())
        )
        result = json.loads((HERE / (split + ".json")).read_bytes())
        assert analyze.summarize(rows, split) == result
        primary(rows, result)
        if raw:
            assert counter.collect(raw, split) == rows
        print("Verified", split, len(rows), "task and model cells")
    order = json.loads((HERE / "read-orders.json").read_bytes())
    read_orders.verify(order["cases"])
    assert read_orders.aggregate(order["cases"]) == order["totals"]
    if raw:
        assert read_orders.calculate(raw) == order
    time = json.loads((HERE / "timing.json").read_bytes())
    assert bench.summarize(time["pairs"]) == time["summary"]
    print("Checked retry ordering and", len(time["pairs"]), "synthetic timing pairs")
    if paper:
        figures.check(paper)
        print("Checked three tables and the timing plot")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw", type=Path, help="Parent containing atif/ and split maps"
    )
    parser.add_argument("--paper", type=Path, help="Standalone manuscript source")
    options = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions")
    audit(options.raw, options.paper)
