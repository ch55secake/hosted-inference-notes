"""Pre-run routing from specification lengths and cost-aware replay."""

from __future__ import annotations

import random
from collections import Counter
from itertools import combinations
from math import fsum

from records import TICKS
from source import owner, require

CUTOFF = 40 * 1024
DRAWS = 10_000


def effort(specification_bytes):
    """The deployment rule has exactly one integer input."""
    require(type(specification_bytes) is int and specification_bytes >= 0, "invalid input size")
    return "low" if specification_bytes <= CUTOFF else "medium"


def mix(costs, qualities, budget):
    """Optimize over all constant randomized schedules, in input order.
    Returns (score, endpoint one, endpoint two, weight on the second).
    Values can be totals rather than means, provided denominators agree.
    """
    require(len(costs) == len(qualities) > 0, "mismatched strategies")
    candidates = [
        (q, i, i, 0.0)
        for i, (cost, q) in enumerate(zip(costs, qualities, strict=True))
        if cost <= budget
    ]
    if not candidates:
        return None
    for i, j in combinations(range(len(costs)), 2):
        a, b = costs[i], costs[j]
        if min(a, b) < budget < max(a, b):
            second = (budget - a) / (b - a)
            q = qualities[i] + second * (qualities[j] - qualities[i])
            candidates.append((q, i, j, second))
    return max(candidates, key=lambda x: x[0])


def means(points):
    n = len(points)
    return {
        "n": n,
        "score": fsum(p.score for p in points) / n,
        **{
            k: sum(getattr(p, k) for p in points) / (TICKS * n)
            for k in ("bill", "top", "repeated", "full_reads")
        },
    }


def compare(panel, keys, levels, route, price="bill"):
    n = len(keys)
    if not n:
        return {"n": 0, "gap": None}
    costs = [sum(getattr(panel[k][e], price) for k in keys) for e in levels]
    qualities = [fsum(panel[k][e].score for k in keys) for e in levels]
    choices = [panel[k][route[k]] for k in keys]
    spend = sum(getattr(p, price) for p in choices)
    score = fsum(p.score for p in choices) / n
    best = mix(costs, qualities, spend)
    result = {"n": n, "score": score, "spend": spend / (TICKS * n), "gap": None}
    if best:
        q, i, j, p = best
        result.update(
            {
                "frontier": q / n,
                "gap": score - q / n,
                "first": levels[i],
                "second": levels[j],
                "weight": p,
            }
        )
    return result


def group(panel, keys):
    n = len(keys)
    gains = [panel[k]["medium"].score - panel[k]["low"].score for k in keys]
    costs = [(panel[k]["medium"].bill - panel[k]["low"].bill) / TICKS for k in keys]
    return {
        "n": n,
        "wins": sum(g > 0 for g in gains),
        "ties": sum(g == 0 for g in gains),
        "losses": sum(g < 0 for g in gains),
        "delta_q": fsum(gains) / n,
        "delta_cost": fsum(costs) / n,
        "min_gain": min(gains),
        "max_gain": max(gains),
        "low": means([panel[k]["low"] for k in keys]),
        "medium": means([panel[k]["medium"] for k in keys]),
    }


def chord(small, large, decision):
    """Subtract the low/medium chord first, then the extra four-level advantage."""
    n = small["n"] + large["n"]
    p = large["n"] / n
    delta = p * large["delta_cost"] + (1 - p) * small["delta_cost"]
    if not delta or decision["gap"] is None:
        return None
    weight = p * large["delta_cost"] / delta
    if not 0 <= weight <= 1:
        return None
    lift = (
        p
        * (1 - p)
        * (large["delta_q"] * small["delta_cost"] - small["delta_q"] * large["delta_cost"])
        / delta
    )
    advantage = lift - decision["gap"]
    require(advantage >= -1e-8, "mixture dominates computed optimum")
    return {"weight": weight, "lift": lift, "additional_frontier": advantage}


def percentile(sorted_values, p):
    j = (len(sorted_values) - 1) * p
    i = int(j)
    left = sorted_values[i]
    return left if i == len(sorted_values) - 1 else left + (j - i) * (sorted_values[i + 1] - left)


def stability(panel, keys, levels, route, draws=DRAWS):
    owners = sorted({owner(k) for k in keys})
    leaves = []
    blocks = []
    for name in owners:
        retained = [k for k in keys if owner(k) != name]
        decision = compare(panel, retained, levels, route)
        if decision["gap"] is not None:
            leaves.append(decision["gap"])
        project = [k for k in keys if owner(k) == name]
        cells = [[panel[k][e] for k in project] for e in levels] + [
            [panel[k][route[k]] for k in project]
        ]
        blocks.append(
            tuple(
                [len(project)]
                + [sum(p.bill for p in group) for group in cells]
                + [fsum(p.score for p in group) for group in cells]
            )
        )
    require(len(blocks) > 1, "multiple owners required")
    rng = random.Random(32026)
    arr = []
    n = len(blocks)
    m = len(levels)
    for _ in range(draws):
        sample = [blocks[rng.randrange(n)] for _ in range(n)]
        sums = tuple(map(sum, zip(*sample, strict=True)))
        best = mix(sums[1 : m + 1], sums[m + 2 : -1], sums[m + 1])
        if best:
            arr.append((sums[-1] - best[0]) / sums[0])
    arr.sort()
    return {
        "owners": n,
        "deletion_min": min(leaves, default=None),
        "deletion_max": max(leaves, default=None),
        "deletion_positive": sum(x > 0 for x in leaves),
        "deletion_infeasible": n - len(leaves),
        "replicates": draws,
        "infeasible": draws - len(arr),
        "positive": sum(x > 0 for x in arr),
        "p025": percentile(arr, 0.025) if arr else None,
        "p975": percentile(arr, 0.975) if arr else None,
    }


def capacity(panel, keys, levels, sizes):
    order = sorted(keys, key=lambda k: (-sizes[k], k))
    choices = dict.fromkeys(keys, "low")
    rows = []
    for k in order[:-1]:
        choices[k] = "medium"
        rows.append(compare(panel, keys, levels, choices))
    valid = [r["gap"] for r in rows if r["gap"] is not None]
    n = len(keys)
    return {
        "feasible": len(valid),
        "positive": sum(g > 0 for g in valid),
        "mean_gap": fsum(valid) / len(valid) if valid else None,
        "quartiles": [dict(rows[k - 1], upgrades=k) for k in (n // 4, n // 2, 3 * n // 4)],
    }


def evaluate(panel, sizes, levels, uncertainty=True, capacity_check=True):
    keys = sorted(panel)
    route = {k: effort(sizes[k]) for k in panel}
    groups = {e: group(panel, [k for k in keys if route[k] == e]) for e in ("low", "medium")}
    constants = {e: means([panel[k][e] for k in keys]) for e in levels}
    decision = compare(panel, keys, levels, route)
    out = {
        "n": len(panel),
        "owners": len({owner(k) for k in panel}),
        "assignment": dict(Counter(route.values())),
        "constants": constants,
        "dispatch": decision,
        "groups": groups,
        "chord": chord(groups["low"], groups["medium"], decision),
    }
    if not uncertainty:
        return out
    out["stability"] = stability(panel, keys, levels, route)
    out["checks"] = {
        "positive_scores": compare(
            panel,
            [k for k in keys if min(panel[k][e].score for e in ("low", "medium")) > 0],
            levels,
            route,
        ),
        "below_25": compare(
            panel,
            [k for k in keys if abs(panel[k]["medium"].score - panel[k]["low"].score) < 25],
            levels,
            route,
        ),
        **{
            measure: compare(panel, keys, levels, route, measure)
            for measure in ("top", "repeated", "full_reads")
        },
    }
    for small, large in (("low", "high"), ("medium", "high"), ("medium", "low")):
        alternative = {k: small if route[k] == "low" else large for k in keys}
        out["checks"][small + "_" + large] = compare(panel, keys, levels, alternative)
    if capacity_check:
        out["capacity"] = capacity(panel, keys, levels, sizes)
    return out
