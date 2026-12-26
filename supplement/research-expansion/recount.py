"""Recount directly from numeric measurements with grouped second-attempt sums."""

import argparse
import json
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction as Q
from pathlib import Path
from random import Random

from sources import check, ids, sha
from verify import UNIT, close, metrics, read

CACHE = "42dce9eafa1c1f58ca3a4540daa66821c830bb56b7dcc6b7d0a3305252e0a111"
COLUMNS = ("wins", "calls", "turns", "fresh", "output", "read", "write", "tokens", "price")


def data(root):
    raw = (root / "trials.jsonl").read_bytes()
    check(sha(raw) == CACHE, "unrecognized projection")
    groups = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    for line_number, line in enumerate(raw.splitlines()):
        src, t, p, a, o, s, *obs, price = json.loads(line)
        vec = dict(zip(COLUMNS[:-1], obs, strict=True))
        vec.update(price=int(Decimal(price) * UNIT), at=line_number, order=o, folder=s)
        groups[src][t]["AB"[a]][p] = vec
    return groups


def select(groups, name):
    index = {"streams": 0, "opus": 1, "concise": 2, "builder": 3}[name.split("_")[0]]
    keys = ids()
    out = {}
    for t, obs in sorted(groups[index].items()):
        a = obs["A"]
        b = obs["B"]
        if a.keys() != b.keys():
            check(index == 1 and keys[t] == "sympy__sympy-13091", "unexpected unpaired entry")
            continue
        if name == "opus" and any(a[1][k] != b[1][k] for k in ("order", "folder")):
            continue
        if name == "streams_same_shard" and a[2]["folder"] != b[2]["folder"]:
            continue
        if name == "streams_unsharded" and any(
            v["folder"] is not None for g in obs.values() for v in g.values()
        ):
            continue
        if name in ("streams_django", "streams_sympy") and not keys[t].startswith(name[8:]):
            continue
        out[t] = obs
    return out


def masks(name, m):
    if name == "streams_price":
        return {1: [1]}
    if name == "streams_12":
        return {1: [2]}
    if name == "streams_21":
        return {2: [1]}
    if name == "concise_blocks":
        return {i: list(range(6, 11)) for i in range(1, 6)}
    rounds = range(1, m + 1)
    if name.endswith("aligned") or m == 1:
        return {r: [r] for r in rounds}
    if name.endswith("all"):
        return {r: list(rounds) for r in rounds}
    return {r: [j for j in rounds if j != r] for r in rounds}


def subtotal(group, policy, mask, prices):
    """Group over the eligible suffix before adding any charge for it."""
    total = Counter()
    for i, other in mask.items():
        u = group[policy[0]][i]
        n = len(other)
        paid = len(policy) == 2 and not u["wins"]
        total["starts"] += n * (1 + paid)
        for field in COLUMNS:
            if field == "price" and not prices:
                continue
            second = sum(group[policy[-1]][r][field] for r in other) if len(policy) == 2 else 0
            total[field] += n * u[field] + paid * second
            if field == "calls":
                total["initial_calls"] += n * u[field]
                total["paid_retry_calls"] += paid * second
                total["avoided_retry_calls"] += (1 - paid) * second
    return dict(total)


def standalone(totals, n):
    (p, c, _), (q, d, _) = totals["A"], totals["B"]
    return {
        "pass_rate_B_minus_A": Q(q - p, n),
        "calls_B_minus_A": Q(d - c, n),
        "calls_per_pass_B_minus_A": Q(d * p - c * q, p * q) if p * q else None,
        "ratio_of_rates": Q(d * p, q * c) if p * q * c else None,
    }


def chronological(groups):
    sched = []
    m = len(groups[0]["A"])
    for i in range(1, m + 1):
        pairs = [(g["A"][i], g["B"][i]) for g in groups]
        sched.append(
            {
                "pairs": len(pairs),
                "round": i,
                "A_appended_first": sum(x["at"] < y["at"] for x, y in pairs),
                "order_equal": sum(x["order"] == y["order"] for x, y in pairs),
                "folder_equal": sum(x["folder"] == y["folder"] for x, y in pairs),
                "both_unsharded": sum(
                    x["folder"] is None and y["folder"] is None for x, y in pairs
                ),
            }
        )
    return sched


def audit(name, rows, report, single):
    groups = list(rows.values())
    mask = masks(name, len(groups[0]["A"]))
    labels = ids()
    size = len(groups)
    n_one = sum(len(x) for x in mask.values())
    n = size * n_one
    check(n_one == report["round_pairs"] and size == report["tasks"], "different cohort")
    if "schedule" in report:
        check(chronological(groups) == report["schedule"], "changed order")
    if single:
        freq = Counter((g["A"][r]["wins"], g["B"][r]["wins"]) for g in groups for r in mask)
        check(
            single["grade_pairs"] == [[freq[i, j] for j in range(2)] for i in range(2)],
            "grade pair counts",
        )
    prices = name == "streams_price"
    policy_keys = (
        ("A", "B", "AA", "BB", "AB", "BA")
        if all(i not in js for i, js in mask.items())
        else ("A", "B", "AB", "BA")
    )
    values = {}
    for key in policy_keys:
        records = [subtotal(g, key, mask, prices) for g in groups]
        collapse = Counter()
        for obs in records:
            collapse.update(obs)
        check(dict(collapse) == report["policies"][key]["total"], "policy totals disagree")
        values[key] = [[v.get(k, 0) for v in records] for k in ("wins", "calls", "price")]
    draw = Random(392026)
    strata = [sum(labels[t].startswith(prefix) for t in rows) for prefix in ("django", "sympy")]
    check(strata == report["repositories"] and list(rows) == sorted(rows), "strata mismatch")
    distro = defaultdict(list)
    for _ in range(10000):
        # Integer indices from independent uniform draws, stratified by sorted repository.
        idx = [int(draw.random() * strata[0]) for _ in range(strata[0])]
        idx.extend(strata[0] + int(draw.random() * strata[1]) for _ in range(strata[1]))
        totals = {
            k: (
                sum(map(a.__getitem__, idx)),
                sum(map(b.__getitem__, idx)),
                sum(map(c.__getitem__, idx)) if prices else 0,
            )
            for k, (a, b, c) in values.items()
        }
        effects = metrics(totals, n, prices)
        if single:
            effects.update(standalone(totals, n))
        for k, x in effects.items():
            if x is not None:
                distro[k].append(x)
    for table in (report, single):
        if not table:
            continue
        for item, expected in table["bootstrap"].items():
            actual = sorted(distro[item])
            check(expected["undefined"] == 10000 - len(actual), "undefined boot count")
            if len(actual) == 10000:
                close(expected["interval"][0], actual[249])
                close(expected["interval"][1], actual[-251])


def recount(root):
    results, solo = read()
    groups = data(root)
    for name, r in results.items():
        audit(name, select(groups, name), r, solo.get(name))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    recount(p.parse_args().cache)
    print("Independent schedule, accounting, dual mixtures and 170,000 task bootstrap draws agree")
