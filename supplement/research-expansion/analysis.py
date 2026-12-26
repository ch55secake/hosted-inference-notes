"""Policy replay with integer tool counts and exact-rational optimization."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from fractions import Fraction as Q
from itertools import combinations, permutations, product
from math import comb
from pathlib import Path
from random import Random
from typing import NamedTuple

from collect import frozen
from sources import HERE, check, ids, sha

TRIAL_SHA = "42dce9eafa1c1f58ca3a4540daa66821c830bb56b7dcc6b7d0a3305252e0a111"
PRICE = 10**18
DRAWS = 10000
SEED = 392026
FAMILIES = ("streams", "opus_all", "concise", "builder")
PAIR_POLICIES = ("A", "B", "AB", "BA")
REPEAT = ("AA", "BB")
MIXES = {"switch": ("AB", "BA"), "repeat": ("AA", "BB")}


class Run(NamedTuple):
    y: int
    calls: int
    turns: int
    fresh: int
    output: int
    read: int
    write: int
    tokens: int
    price: int


class Sample(NamedTuple):
    slot: int
    order: int
    shard: int | None
    run: Run


def load(root):
    frozen()
    data = (root / "trials.jsonl").read_bytes()
    check(sha(data) == TRIAL_SHA, "projection digest mismatch")
    grouped = {name: {} for name in FAMILIES}
    for row, line in enumerate(data.splitlines()):
        source, t, r, a, order, folder, *v, p = json.loads(line)
        charge = Decimal(p) * PRICE
        check(charge == int(charge), "lost list-price precision")
        group = grouped[FAMILIES[source]].setdefault(t, {})
        check((r, a) not in group, "duplicate block")
        group[r, a] = Sample(row, order, folder, Run(*v, int(charge)))
    opus = grouped["opus_all"]
    missing = ids().index("sympy__sympy-13091")
    check(set(opus[missing]) == {(1, 0)}, "missing Opus partner changed")
    del opus[missing]
    for source, (n, m) in zip(FAMILIES, [(75, 2), (74, 1), (8, 10), (75, 1)], strict=True):
        g = grouped[source]
        check(
            len(g) == n
            and all(set(rows) == set(product(range(1, m + 1), range(2))) for rows in g.values()),
            "unexpected group shape",
        )
    return grouped


def schedule(fields):
    """Every entry is one within-file design. Neither task outcomes nor measured costs enter."""
    labels = ids()
    streams = fields["streams"]
    concentrated = fields["concise"]
    opus = fields["opus_all"]
    d2 = list(permutations((1, 2), 2))
    d10 = list(permutations(range(1, 11), 2))
    once = [(1, 1)]
    out = {
        "streams": (streams, d2),
        "concise": (concentrated, d10),
        "builder": (fields["builder"], once),
        "opus": ({k: g for k, g in opus.items() if g[1, 0][1:3] == g[1, 1][1:3]}, once),
        "opus_all": (opus, once),
        "streams_price": (streams, once),
        "streams_12": (streams, [(1, 2)]),
        "streams_21": (streams, [(2, 1)]),
        "streams_same_shard": (
            {k: g for k, g in streams.items() if g[2, 0].shard == g[2, 1].shard},
            d2,
        ),
        "streams_unsharded": (
            {k: g for k, g in streams.items() if g[2, 0].shard is g[2, 1].shard is None},
            d2,
        ),
        "streams_django": (
            {k: g for k, g in streams.items() if labels[k].startswith("django")},
            d2,
        ),
        "streams_sympy": ({k: g for k, g in streams.items() if labels[k].startswith("sympy")}, d2),
        "concise_blocks": (concentrated, list(product(range(1, 6), range(6, 11)))),
    }
    for key, group, m in (("streams", streams, 2), ("concise", concentrated, 10)):
        out[key + "_aligned"] = (group, [(i, i) for i in range(1, m + 1)])
        out[key + "_all"] = (group, list(product(range(1, m + 1), repeat=2)))
    for key, n in [("opus", 68), ("streams_same_shard", 59), ("streams_unsharded", 24)]:
        check(len(out[key][0]) == n, "schedule mismatch")
    return out


def action(policy, first, second, price=False):
    """Pay once, then pay for a reset only after a failed first grade."""
    eligible = len(policy) == 2
    retry = eligible and not first.y
    result = second if retry else first
    c = Counter(
        wins=result.y,
        starts=1 + int(retry),
        initial_calls=first.calls,
        paid_retry_calls=second.calls if retry else 0,
        avoided_retry_calls=second.calls if eligible and not retry else 0,
    )
    for k in Run._fields[1:]:
        if k == "price" and not price:
            continue
        c[k] = getattr(first, k) + (getattr(second, k) if retry else 0)
    return c


def per_task(g, pairs, price=False):
    can_repeat = all(i != j for i, j in pairs)
    names = PAIR_POLICIES + REPEAT if can_repeat else PAIR_POLICIES
    out = {k: Counter() for k in names}
    identity = 0
    for i, j in pairs:
        da = g[i, 0].run.y - g[i, 1].run.y
        db = g[j, 0].run.y - g[j, 1].run.y
        identity += da * db
        for policy in names:
            u = g[i, int(policy[0] == "B")].run
            v = g[j, int(policy[-1] == "B")].run
            out[policy].update(action(policy, u, v, price))
    if can_repeat:
        check(
            identity
            == out["AB"]["wins"] + out["BA"]["wins"] - out["AA"]["wins"] - out["BB"]["wins"],
            "cross-round sign identity",
        )
    if set(pairs) == {(j, i) for i, j in pairs}:
        check(out["AB"]["wins"] == out["BA"]["wins"], "balanced switch disagreement")
    return out


def frontier(points, budget):
    """Maximum mean passes of a blind mixture under a mean tool-call cap."""
    feasible = [(Q(y), a, a, Q(0)) for a, (x, y) in points.items() if x <= budget]
    for a, b in combinations(points, 2):
        x, y = points[a]
        u, v = points[b]
        if min(x, u) < budget < max(x, u):
            q = Q(budget - x, u - x)
            feasible.append((y + q * (v - y), a, b, q))
    return max(feasible, key=lambda z: z[0]) if feasible else None


def ratio(x, y):
    return Q(x, y) if y else None


def prospects(c, w, n):
    pts = {p: (c[p], w[p]) for p in ("A", "B", "AA", "BB")}
    out = {}
    for policy in ("AB", "BA", "switch"):
        cx = c[policy] if policy != "switch" else Q(c["AB"] + c["BA"], 2)
        wy = w[policy] if policy != "switch" else Q(w["AB"] + w["BA"], 2)
        top = frontier(pts, cx)
        if top is None:
            out[policy] = None
        else:
            best, p, q, beta = top
            out[policy] = {
                "gap": (wy - best) / n,
                "best": best / n,
                "low": p,
                "other": q,
                "share": beta,
            }
    return out


def differences(c, w, n, p=None):
    diff = {"calls_delta": Q(c["BA"] - c["AB"], n)}
    ok = w["AB"] and w["BA"]
    diff["calls_per_pass_delta"] = Q(c["BA"], w["BA"]) - Q(c["AB"], w["AB"]) if ok else None
    if p is not None:
        diff["usd_delta"] = Q(p["BA"] - p["AB"], n * PRICE)
        diff["usd_per_pass_delta"] = (
            (Q(p["BA"], w["BA"]) - Q(p["AB"], w["AB"])) / PRICE if ok else None
        )
    if "AA" in w:
        diff["switch_minus_repeat"] = Q(w["AB"] + w["BA"] - w["AA"] - w["BB"], 2 * n)
        for key, point in prospects(c, w, n).items():
            diff["budget_gap_" + key] = point["gap"] if point is not None else None
    return diff


def metrics(total, n):
    d = {"denominator": n, "total": dict(total), "pass_rate": Q(total["wins"], n)}
    for k in total:
        if k == "wins":
            continue
        divisor = PRICE if k == "price" else 1
        name = "usd" if k == "price" else k
        d["mean_" + name] = Q(total[k], n * divisor)
        if k in ("calls", "turns", "price"):
            d[name + "_per_pass"] = ratio(total[k], total["wins"] * divisor)
    return d


def summarize(items, n):
    summed = {}
    for policy in items[0]:
        x = Counter()
        for obs in items:
            x.update(obs[policy])
        summed[policy] = x
    reports = {k: metrics(x, n) for k, x in summed.items()}
    for mix, (a, b) in MIXES.items():
        if b in summed:
            total = summed[a].copy()
            total.update(summed[b])
            reports[mix] = metrics(total, 2 * n)
    c = {k: v["calls"] for k, v in summed.items()}
    w = {k: v["wins"] for k, v in summed.items()}
    p = {k: v["price"] for k, v in summed.items()} if "price" in summed["A"] else None
    report = {"policies": reports, "contrasts": differences(c, w, n, p)}
    if "AA" in w:
        report["frontier"] = prospects(c, w, n)
    return report


def boot(items, strata, n):
    """Resample whole pull requests. All policy contrasts reuse the same indices."""
    rng = Random(SEED)
    variables = ["calls", "wins"] + (["price"] if "price" in items[0]["A"] else [])
    data = [{p: [t[p][k] for t in items] for p in items[0]} for k in variables]
    dist = {}
    for _ in range(DRAWS):
        idx = [i for group in strata if group for i in rng.choices(group, k=len(group))]
        totals = [{k: sum(map(xs.__getitem__, idx)) for k, xs in values.items()} for values in data]
        d = differences(totals[0], totals[1], n, totals[2] if len(totals) > 2 else None)
        for k, x in d.items():
            out = dist.setdefault(k, [])
            if x is not None:
                out.append(x)
    summary = {}
    for key, v in dist.items():
        v.sort()
        ci = [v[249], v[9749]] if len(v) == DRAWS else None
        summary[key] = {"interval": ci, "undefined": DRAWS - len(v)}
    return summary


def exact(rows):
    table = Counter()
    delta = []
    for g in rows:
        d1, d2 = (g[r, 0].run.y - g[r, 1].run.y for r in (1, 2))
        table[d1, d2] += 1
        delta.append(d1 * d2)
    pos = delta.count(1)
    neg = delta.count(-1)
    count = pos + neg
    tail = sum(comb(count, x) for x in range(pos, count + 1))
    loo = [Q(sum(delta) - x, 2 * (len(delta) - 1)) for x in delta]
    return {
        "grid": [[table[i, j] for j in (-1, 0, 1)] for i in (-1, 0, 1)],
        "agree": pos,
        "reverse": neg,
        "conditioning": count,
        "tail": tail,
        "cases": 2**count,
        "p": Q(tail, 2**count),
        "leave_one_out": [min(loo), max(loo)],
    }


def conditions(groups):
    out = []
    for r in sorted({i for g in groups for i, a in g.keys()}):
        a = [g[r, 0] for g in groups]
        b = [g[r, 1] for g in groups]
        out.append(
            {
                "round": r,
                "pairs": len(groups),
                "A_appended_first": sum(u.slot < v.slot for u, v in zip(a, b, strict=True)),
                "order_equal": sum(u.order == v.order for u, v in zip(a, b, strict=True)),
                "folder_equal": sum(u.shard == v.shard for u, v in zip(a, b, strict=True)),
                "both_unsharded": sum(
                    u.shard is v.shard is None for u, v in zip(a, b, strict=True)
                ),
            }
        )
    return out


def analyze(root):
    panels = schedule(load(root))
    results = {}
    labels = ids()
    for name, (g, pairs) in panels.items():
        order = sorted(g)
        groups = [g[k] for k in order]
        strata = [
            [idx for idx, t in enumerate(order) if labels[t].startswith(s)]
            for s in ("django", "sympy")
        ]
        items = [per_task(t, pairs, name == "streams_price") for t in groups]
        n = len(items) * len(pairs)
        report = summarize(items, n)
        report.update(tasks=len(g), repositories=list(map(len, strata)), round_pairs=len(pairs))
        report["bootstrap"] = boot(items, strata, n)
        if name in FAMILIES or name == "opus":
            report["schedule"] = conditions(groups)
        if name == "streams":
            report["primary"] = exact(groups)
            report["primary"]["supported"] = (
                report["primary"]["p"] <= Q(1, 20)
                and report["bootstrap"]["switch_minus_repeat"]["interval"][0] > 0
            )
        results[name] = report
    return results


def encode(results):
    def render(x):
        if isinstance(x, Q):
            return float(x)
        raise TypeError("unrecognized report value")

    return json.dumps(results, default=render, sort_keys=True, indent=2, allow_nan=False) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--write", action="store_true")
    opts = p.parse_args()
    observed = encode(analyze(opts.cache))
    target = HERE / "results.json"
    if opts.write and not target.exists():
        target.write_text(observed)
    check(target.read_text() == observed, "aggregate result mismatch")
    print(
        "Verified all 758 matched observations, policy totals, frontiers and whole-task intervals"
    )
