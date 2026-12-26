# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5"]
# ///
"""Reproduce both sets of bounds, sensitivity checks and repository resampling."""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from archive import COUNTS
from intervals import ARMS, METRICS, UNION, ZERO, Event, bounds, plus, split_all

SEED = 261223
PREFIXES = ("min", "max", "flush")


def read_ledger(path):
    with path.open() as f:
        for j, row in enumerate(f):
            repo, issue, fields, traces = json.loads(row)
            assert issue == j
            yield (
                repo,
                Counter(dict(zip(COUNTS, fields, strict=True))),
                [[Event(*q) for q in trace] for trace in traces],
            )


def population(path):
    groups = defaultdict(Counter)
    budgets = []
    largest = 0
    for repo, count, traces in read_ledger(path):
        totals = [ZERO, ZERO, ZERO]
        count["issues"] = 1
        count["segments"] = len(traces)
        count["finite_issues"] = int(count["finite"] > 0)
        count["observations"] = sum(map(len, traces))
        count["own_wrong_issues"] = int(count["own_wrong"] > 0)
        count["never_wrong_issues"] = int(count["never_wrong"] > 0)
        for trace in traces:
            n = sum(q.gap for q in trace)
            count["gaps"] += n
            largest = max(largest, n)
            try:
                small, large, costs = bounds(trace)
            except ValueError:
                count["contradictions"] += 1
                count["abstained"] += len(trace)
                continue
            flush = split_all(trace)
            assert small[:4] == flush[:4]
            assert costs[n] == (flush[UNION], flush[UNION])
            assert all(x <= y <= z for x, y, z in zip(small, flush, large, strict=True))
            assert min(a for a, _ in costs.values()) == small[UNION]
            assert max(b for _, b in costs.values()) == large[UNION]
            totals = [
                plus(x, y) for x, y in zip(totals, (small, large, flush), strict=True)
            ]
            budgets.append(costs)
            count["forced_segments"] += int(min(costs) > 0)
        for prefix, vals in zip(PREFIXES, totals, strict=True):
            for name, value in zip(METRICS, vals, strict=True):
                count[prefix + "_" + name] = value
                if name.endswith("_hits"):
                    count[prefix + "_" + name[:-5] + "_issues"] = int(value > 0)
        assert count["max_union_hits"] <= count["local_matches"]
        if not count["contradictions"]:
            assert (
                count["flush_union_hits"]
                == count["strict_candidates"] - count["strict_wrong"]
            )
        groups[repo].update(count)
    assert sorted(groups) == list(range(len(groups)))
    totals = Counter(repos=len(groups), max_gaps=largest, contradictions=0, abstained=0)
    for group in groups.values():
        for p in PREFIXES:
            for a in ARMS:
                key = f"{p}_{a}"
                totals[key + "_repos"] += int(group[key + "_hits"] > 0)
        totals["own_wrong_repos"] += int(group["own_wrong"] > 0)
        totals.update(group)
    return totals, groups, budgets


def budget_summary(costs, totals):
    """Min-plus convolution across independent segments. Charge one per path-gap."""
    import numpy as np

    cuts = low = high = gap_total = 0
    savings = np.zeros(1, dtype=np.int64)
    for table in costs:
        first = min(table)
        cuts += first
        gap_total += max(table)
        low += table[first][0]
        high += table[first][1]
        # Skip dominated states. Extra cuts are a cap, not a requirement.
        gains = [(0, 0)]
        for k in sorted(table):
            gain = table[first][0] - table[k][0]
            if gain > gains[-1][1]:
                gains.append((k - first, gain))
        if len(gains) == 1:
            continue
        new = np.zeros(len(savings) + gains[-1][0], dtype=np.int64)
        for extra, gain in gains:
            where = new[extra : extra + len(savings)]
            np.maximum(where, savings + gain, out=where)
        savings = np.maximum.accumulate(new)
    curve = (low - savings).tolist()
    assert curve[-1] == totals["min_union_hits"]
    upper = totals["max_union_hits"]
    half = next((d for d, hits in enumerate(curve) if 2 * hits <= upper), None)
    points = sorted(
        {
            0,
            *(f * (gap_total - cuts) // 100 for f in (1, 5, 10, 25, 50, 75, 100)),
            len(curve) - 1,
        }
    )
    return {
        "minimum_cuts": cuts,
        "minimum_cuts_hits": [low, high],
        "possible_cuts": gap_total,
        "extra_to_half_maximum": half,
        "min_hits_at_half_and_previous": (
            [curve[half], curve[half - 1] if half else None]
            if half is not None
            else None
        ),
        "extra_to_minimum": len(curve) - 1,
        "extra_cuts_min_hits": [[d, curve[min(d, len(curve) - 1)]] for d in points],
        "curve_sha256": sha256(
            json.dumps(curve, separators=(",", ":")).encode()
        ).hexdigest(),
    }


def bootstrap(groups):
    import numpy as np

    denoms = {f"{p}_{a}_hits": "finite" for p in PREFIXES for a in ARMS}
    for p in ("min", "max"):
        denoms[p + "_union_bytes"] = "finite_bytes"
        for a in ("union", "over_literal", "over_single"):
            denoms[p + "_" + a + "_issues"] = "issues"
    cols = sorted(set(denoms) | set(denoms.values()))
    records = np.array(
        [[groups[i][k] for k in cols] for i in sorted(groups)], dtype=np.int64
    )
    rng = np.random.default_rng(SEED)
    values = defaultdict(list)
    for _ in range(100):
        draws = rng.integers(0, len(groups), size=(100, len(groups)))
        samples = records[draws].sum(axis=1).T
        for key, den in denoms.items():
            numer, d = samples[cols.index(key)], samples[cols.index(den)]
            assert np.all(d > 0)
            values[key + "_per_" + den].extend(numer / d)
    return {k: np.quantile(v, [0.025, 0.975]).tolist() for k, v in values.items()}


def result(path):
    totals, groups, budgets = population(path)
    limits = bootstrap(groups)
    model_ok = totals["contradictions"] == totals["strict_wrong"] == 0
    return {
        "ledger_sha256": sha256(path.read_bytes()).hexdigest(),
        "counts": dict(totals),
        "change_budget": budget_summary(budgets, totals),
        "resampling": limits,
        "conclusions": {
            "compatible": model_ok,
            "minimum_over_literal_exceeds_half_percent": model_ok
            and limits["min_over_literal_hits_per_finite"][0] > 0.005,
            "maximum_over_single_below_one_percent": model_ok
            and limits["max_over_single_hits_per_finite"][1] < 0.01,
            "minimum_with_unrestricted_background_writes": 0,
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    data = result(args.ledger)
    with args.output.open("x") as f:
        print(json.dumps(data, sort_keys=True, indent=2), file=f)
    print(data["conclusions"])
