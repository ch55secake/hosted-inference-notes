"""Enumerate every allowed partition separately for each ledger segment.

The exhaustive scorer uses sets of previously seen row numbers. It has no
latest-observation thresholds or dynamic-programming path recurrence.
"""

import argparse
import json
from bisect import bisect_right
from collections import Counter
from functools import cache
from hashlib import sha256
from itertools import pairwise, product
from pathlib import Path

from intervals import BOUNDED, METRICS, WHOLE, bounds, split_all
from report import read_ledger


def direct(trace):
    """Score one unbroken generation. Return independent counts and differences."""
    seen = set()
    ranges = []
    exact = set()
    whole = False
    scores = [0] * 28
    for q in trace:
        if q.kind == BOUNDED:
            match = (q.lo, q.hi) in exact
            contained = any(l <= q.lo and q.hi <= h for l, h in ranges)
            joined = seen.issuperset(range(q.lo, q.hi + 1))
            assert match <= contained <= joined
            by_whole = whole or match
            assert by_whole <= contained
            values = (
                match,
                by_whole,
                contained,
                joined,
                joined and not match,
                joined and not by_whole,
                joined and not contained,
            )
            for i, flag in enumerate(values):
                if flag:
                    scores[i] += 1
                    scores[i + 7] += q.size
                    scores[i + 14] += q.ink
                    scores[i + 21] += q.hi > q.lo
            exact.add((q.lo, q.hi))
        elif q.kind == WHOLE:
            whole = True
        ranges.append((q.lo, q.hi))
        seen.update(range(q.lo, q.hi + 1))
    return tuple(scores)


def enumerate_all(trace):
    """Exhaust all permitted cut subsets, including inconsistent ones."""

    @cache
    def epoch(i, j):
        run = trace[i:j]
        if any(q.floor > i for q in run):
            return None
        # Exploratory policy. Keep only the newest response on this path,
        # replacing even a larger previous response on every hit.
        last = sum(
            b.kind == BOUNDED and a.lo <= b.lo and b.hi <= a.hi
            for a, b in pairwise(run)
        )
        return (*direct(run), last)

    choices = [i for i, q in enumerate(trace) if q.gap]
    small = large = flush = None
    costs = {}
    possible = set()
    valid = 0
    for bits in product((0, 1), repeat=len(choices)):
        starts = [0] + [j for j, take in zip(choices, bits, strict=True) if take]
        pieces = [
            epoch(i, j) for i, j in zip(starts, starts[1:] + [len(trace)], strict=True)
        ]
        if None in pieces:
            continue
        valid += 1
        stats = tuple(map(sum, zip(*pieces, strict=True)))
        count, last = stats[:-1], stats[-1]
        assert last <= count[2]
        possible.add(count[:4] + (last,))
        small = count if small is None else tuple(map(min, small, count))
        large = count if large is None else tuple(map(max, large, count))
        k = sum(bits)
        x = count[3]
        a, b = costs.get(k, (x, x))
        costs[k] = min(a, x), max(b, x)
        if k == len(choices):
            flush = count
    return (small, large, costs), flush, possible, valid


def independent_budget(tables):
    """Minimize cuts for each absolute loss of hits, inverting the main problem."""
    start = maximum_at_start = required = 0
    # dist[t] is the minimum number of extra cuts to lose at least t hits.
    dist = [0]
    for table in tables:
        first = min(table)
        base = table[first][0]
        start += base
        maximum_at_start += table[first][1]
        required += first
        losses = [
            min(k - first for k, (lo, _) in table.items() if base - lo >= wanted)
            for wanted in range(1, base - min(x[0] for x in table.values()) + 1)
        ]
        if not losses:
            continue
        new = dist + [10**12] * len(losses)
        for amount, price in enumerate(losses, 1):
            for j, spent in enumerate(dist, amount):
                more = spent + price
                new[j] = min(new[j], more)
        dist = new
    curve = [start + 1 - bisect_right(dist, i) for i in range(dist[-1] + 1)]
    fingerprint = sha256(json.dumps(curve, separators=(",", ":")).encode()).hexdigest()
    return required, [start, maximum_at_start], fingerprint


def extremal_share(sets, index, largest):
    """Post-plan analysis. Exact fractional optimization by integer comparisons.

    Find the smallest or largest share of Union hits requiring more than
    policy 'index'. Every segment picks ONE common history for both counts.
    """
    p, q = 0, 1
    while True:
        numer = denom = 0
        for options in sets:
            pairs = [(s[3] - s[index], s[3]) for s in options]
            select = max if largest else min
            a, b = select(pairs, key=lambda z: (z[0] * q - p * z[1], z[1]))
            numer += a
            denom += b
        if denom <= 0:
            raise ValueError("This analysis requires positive union coverage")
        if numer * q == p * denom:
            return [numer, denom]
        p, q = numer, denom


def memory_bounds(sets):
    """Additional paired comparisons on the enumerated histories."""
    contrasts = {
        "latest": lambda x: x[4],
        "single_minus_literal": lambda x: x[2] - x[0],
        "single_minus_latest": lambda x: x[2] - x[4],
        "older_minus_combining": lambda x: (x[2] - x[4]) - (x[3] - x[2]),
    }
    return {
        key: [sum(fn(map(score, group)) for group in sets) for fn in (min, max)]
        for key, score in contrasts.items()
    }


def audit(path):
    summary = json.loads(path.with_suffix(".json").read_text())
    assert sha256(path.read_bytes()).hexdigest() == summary["ledger_sha256"]
    counts = summary["counts"]
    observed = Counter()
    tables, sets = [], []
    exceptions = []
    examined = valid = 0
    for _, fields, traces in read_ledger(path):
        observed.update(fields)
        observed["issues"] += 1
        observed["segments"] += len(traces)
        for trace in traces:
            assert trace and trace[0].gap == 0
            for j, q in enumerate(trace):
                assert q.kind in (1, 2, 3) and q.hi >= q.lo > 0
                assert 0 <= q.floor <= j and q.gap in (0, 1) and q.ink in (0, 1)
                assert q.size > 0 and (q.kind != WHOLE or q.lo == 1)
            (lo, hi, curve), flush, possible, n = enumerate_all(trace)
            examined += 2 ** sum(u.gap for u in trace)
            valid += n
            assert n and (lo, hi, curve) == bounds(trace)
            assert flush == split_all(trace)
            # A matching suffix can still span a change forced by two of
            # its earlier observations. Record only the numerical example.
            local = 0
            for j, q in enumerate(trace):
                if q.kind != BOUNDED or not j:
                    continue
                donors = {
                    line for w in trace[q.floor : j] for line in range(w.lo, w.hi + 1)
                }
                local += donors.issuperset(range(q.lo, q.hi + 1))
            if local > hi[3]:
                exceptions.append(
                    {
                        "local": local,
                        "maximum": hi[3],
                        "observations": [
                            [q.gap, q.lo, q.hi, q.kind, q.floor] for q in trace
                        ],
                    }
                )
            tables.append(curve)
            sets.append(possible)
            for prefix, vector in zip(
                ("min", "max", "flush"), (lo, hi, flush), strict=True
            ):
                for k, x in zip(METRICS, vector, strict=True):
                    observed[prefix + "_" + k] += x
    assert all(v == counts[k] for k, v in observed.items())
    costs = summary["change_budget"]
    assert independent_budget(tables) == (
        costs["minimum_cuts"],
        costs["minimum_cuts_hits"],
        costs["curve_sha256"],
    )
    return {
        "partitions_examined": examined,
        "compatible_partitions": valid,
        "segments": len(tables),
        "local_exceeds_joint": exceptions,
        "exploratory_memory": memory_bounds(sets),
        "paired_excess_divided_by_union": {
            name: [extremal_share(sets, i, False), extremal_share(sets, i, True)]
            for i, name in enumerate(("literal", "whole", "single"))
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledgers", nargs="+", type=Path)
    args = p.parse_args()
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled")
    print(
        json.dumps({p.stem: audit(p) for p in args.ledgers}, indent=2, sort_keys=True)
    )
