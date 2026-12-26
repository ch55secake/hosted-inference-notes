"""Post hoc lower bound on extra source rows under two simpler read methods."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path

from audit import (
    SYSTEMS,
    calls,
    category,
    discard,
    entries,
    evidence,
    process,
    read_ids,
    recover,
    request,
)
from vectors import groups

WIDTH = 8


def packets(n):
    return (n + WIDTH - 1) // WIDTH


def best(whole, choices, budget):
    """Minimize newly covered rows given groupable whole paths and a request cap.

    Each remaining path has a nonnegative extra row count and one or more
    baseline same-path range operations. Promoting it to a whole read adds
    one path to the collective whole batches, replacing its range operations.
    """
    states = {(whole, 0): 0}
    for cost, operations in choices:
        successor = {}
        for (full, ranges), rows in states.items():
            for state, extra in (
                ((full, ranges + operations), 0),
                ((full + 1, ranges), cost),
            ):
                value = rows + extra
                if state not in successor or successor[state] > value:
                    successor[state] = value
        states = successor
    return min(v for (n, r), v in states.items() if packets(n) + r <= budget)


def exhaustive(whole, choices, budget):
    feasible = []
    for n in range(len(choices) + 1):
        for promoted in combinations(range(len(choices)), n):
            ops = packets(whole + n) + sum(
                requests for i, (_, requests) in enumerate(choices) if i not in promoted
            )
            if ops <= budget:
                feasible.append(sum(choices[i][0] for i in promoted))
    return min(feasible)


def compare(reads, lookup):
    """Evaluate only when every relevant count is reported and jointly consistent."""
    paths = {}
    total_needed = 0
    for r in reads:
        if not recover([r], lookup, "shared"):
            return None
        f = evidence(lookup[r.key])[2]["file"]
        total = f["totalLines"]
        current = paths.setdefault(
            r.path, {"total": total, "rows": {}, "ranges": set(), "whole": False}
        )
        if current["total"] != total:
            return None
        if r.whole and f["numLines"] == total:
            current["whole"] = True
        current["ranges"].add(r.args)
        for i, value in enumerate(f["content"].split("\n"), r.start):
            if current["rows"].setdefault(i, value) != value:
                return None
    batches = groups(reads)
    if not all(recover(g, lookup, "shared") for g in batches):
        return None
    whole = 0
    all_rows = 0
    choices = []
    for data in paths.values():
        total_needed += len(data["rows"])
        all_rows += data["total"]
        if data["whole"]:
            whole += 1
        else:
            choices.append(
                (data["total"] - len(data["rows"]), packets(len(data["ranges"])))
            )
    target = len(batches)
    base = packets(whole) + sum(c for _, c in choices)
    cost = best(whole, choices, target)
    if len(choices) <= 16:
        assert cost == exhaustive(whole, choices, target)
    assert 0 <= cost <= all_rows - total_needed
    assert packets(len(paths)) <= target
    conservative = Counter(
        steps=1,
        reads=len(reads),
        unique_files=len(paths),
        planned_vector=target,
        planned_path=len(groups(reads, "path")),
        repacked_path=base,
        all_whole=packets(len(paths)),
        requested_unique_rows=total_needed,
        all_whole_rows=all_rows,
        minimum_extra=cost,
        steps_needing_extra=int(cost > 0),
        steps_where_repacked_needs_more=int(base > target),
        steps_where_repacked_needs_less=int(base < target),
        extra_calls_if_no_upgrade=max(0, base - target),
        independently_enumerated=int(len(choices) <= 16),
    )
    if cost:
        conservative["affected_vector"] = target
        conservative["affected_repacked"] = base
        conservative["affected_requested_rows"] = total_needed
        conservative["affected_all_rows"] = all_rows
    return conservative


def replay(root):
    outcomes = {k: Counter() for k in ("S", "O")}
    index = {SYSTEMS[k]: k for k in outcomes}
    for job, metadata in read_ids("test"):
        m = job["model_name"]
        if m not in index or category(job, metadata) != "consistent":
            continue
        data = (root / "atif" / "test" / m / (job["id"] + ".json")).read_bytes()
        assert sha256(data).hexdigest() == metadata["sha256"]
        steps = json.loads(data, object_hook=discard)["steps"]
        trial = process(steps)
        if not trial["candidate_steps"]:
            continue
        counts = outcomes[index[m]]
        accounted = 0
        for step in steps:
            if step.get("source") != "agent" or len(calls(step)) < 2:
                continue
            if any(t.get("function_name") != "Read" for t in calls(step)):
                continue
            try:
                reads = [request(t) for t in calls(step)]
            except ValueError:
                continue
            if len({r.key for r in reads}) != len(reads):
                continue
            accounted += 1
            row = compare(reads, entries(step))
            if row is None:
                counts["unidentified_steps"] += 1
                counts["unidentified_reads"] += len(reads)
            else:
                counts.update(row)
        assert accounted == trial["candidate_steps"]
    for counts in outcomes.values():
        for key in (
            "unidentified_steps",
            "unidentified_reads",
            "affected_vector",
            "affected_repacked",
            "affected_requested_rows",
            "affected_all_rows",
        ):
            counts[key] += 0
    return outcomes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    print(json.dumps(replay(args.root), sort_keys=True, indent=2))
