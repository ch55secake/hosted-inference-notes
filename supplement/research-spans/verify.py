"""Offline verification and paired resampling from the integer ledgers."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import diagnostics
import score

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def check_digests(name):
    for line in (HERE / name).read_text().splitlines():
        want, path = line.split()
        assert sha256((HERE / path).read_bytes()).hexdigest() == want, path


def compare(observed, wanted, quick):
    if quick:
        del wanted["percent"]
    assert observed == wanted


def verify(split, quick):
    ledger = HERE / f"events-{split}.jsonl"
    audit = HERE / f"audit-{split}.jsonl"
    for path in (ledger, audit):
        assert set(path.read_bytes()) <= set(b"0123456789-,[]\n"), path
    results = score.calculate(ledger, split, bootstrap=not quick)
    compare(results, read(HERE / f"summary-{split}.json"), quick)
    checks = diagnostics.diagnostic(ledger, audit, results, split, bootstrap=not quick)
    compare(checks, read(HERE / f"diagnostic-{split}.json"), quick)
    population = results["population"]
    costs = results["lengths"]
    assert population["calls"] == sum(
        row[1] for row in map(json.loads, ledger.read_bytes().splitlines())
    )
    earlier = read(HERE.parent / "research-toolrounds" / f"replay-{split}.json")[
        "counts"
    ]
    assert all(
        population[k] == earlier["base_" + k]
        for k in ("fresh", "cached", "calls", "output", "warm10")
    )
    assert population["traffic"] == population["fresh"] + population["cached"]
    assert population["instruction10"] == 128 * (
        population["calls"] + 9 * population["issues"]
    )
    assert sum(results["range_vs_free_events"].values()) == population["events"]
    # Independent per-event choice by numeric columns alone. The first five
    # include native, two literal controls, multiple runs and zlib. Range
    # chooses the shorter of the next two columns.
    primary = inline = nat = late_original = 0
    for row in map(json.loads, ledger.read_bytes().splitlines()):
        for event in row[-1]:
            columns = event[-1]
            best = min(columns[5:7], key=lambda x: x[0])
            primary += best[2]
            inline += min(x[2] for x in columns[:5])
            nat += columns[0][2]
            if event[1] >= 2:
                invalidated = event[5] + 1 + event[2] + row[6]
                assert best[5] == event[5]
                late_original += (event[1] - 1) * (
                    columns[0][0] - best[0]
                ) - 9 * invalidated
    assert [costs[k]["event_q"] for k in ("range", "free", "native")] == [
        primary,
        inline,
        nat,
    ]
    assert costs["range"]["planned_late10"] == late_original
    print(
        split,
        population["events"],
        "edits, Qwen native, self-contained, range",
        nat,
        inline,
        primary,
    )


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so all assertions execute")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--quick", action="store_true", help="skip only the bootstrap draws"
    )
    args = parser.parse_args()
    for file in ("protocol.sha256", "amendment.sha256", "release.sha256"):
        check_digests(file)
    for split in ("dev", "test"):
        verify(split, args.quick)
    print(
        "All numeric checks passed"
        if not args.quick
        else "All checks except resampling passed"
    )


if __name__ == "__main__":
    main()
