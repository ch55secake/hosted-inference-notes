"""Paired analysis over the explicit command receipts and reviewed grades."""
from collections import Counter, defaultdict
from math import comb, floor
import json
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent
N = 20_000
SEED = 2026122637
ARMS = ("plain", "search", "path")
PAIRS = (("path", "plain"), ("path", "search"), ("search", "plain"))
METRICS = ("solved", "first", "reads", "interactions", "response_bytes", "input_bytes",
           "excerpt_bytes", "rejected")


def exact(plus, minus):
    n = plus + minus
    return min(1, 2 * sum(comb(n, j) for j in range(min(plus, minus) + 1)) / 2**n)


def pct(values, p):
    assert values
    x = p * (len(values)-1)
    j = floor(x)
    return values[j] + (x-j) * (values[min(j+1, len(values)-1)] - values[j])


def interval(values):
    s = sorted(x for x in values if x is not None)
    if not s:
        return None
    return [pct(s, .025), pct(s, .975)]


def group(rows, by_module):
    units = defaultdict(list)
    for row in rows:
        units[row["module" if by_module else "task"]].append(row)
    return [units[k] for k in sorted(units)]


def compare(rows, a, b, by_module=False):
    """Resample whole matched tasks, or whole modules with their original weights."""
    groups = []
    for unit in group(rows, by_module):
        left, right = [[r for r in unit if r["arm"] == label] for label in (a,b)]
        assert len(left) == len(right) > 0
        cols = ("first", "solved", "reads", "interactions", "response_bytes")
        groups.append([len(left), *[sum(r[k] for r in sample) for sample in (left, right) for k in cols]])
    def measure(aggregates):
        n, x, p, xi, xr, xb, y, q, yi, yr, yb = aggregates
        return dict(first=(x-y)/n, solved=(p-q)/n, reads=(xi-yi)/n, interactions=(xr-yr)/n,
                    bytes=(xb-yb)/n, per_solve=xr/p-yr/q if p and q else None)
    def agg(idx):
        return [sum(vals) for vals in zip(*(groups[i] for i in idx), strict=True)]
    m = len(groups)
    rng = random.Random(SEED)
    actual = measure(agg(range(m)))
    draws = defaultdict(list)
    for _ in range(N):
        for k, v in measure(agg([rng.randrange(m) for _ in range(m)])).items():
            draws[k].append(v)
    drops = [measure(agg([j for j in range(m) if j != i])) for i in range(m)]
    return {k: dict(value=v, interval=interval(draws[k]),
                    undefined=draws[k].count(None),
                    leave_one=[min(z), max(z)] if (z := [d[k] for d in drops if d[k] is not None])
                    else None) for k, v in actual.items()}


def totals(rows):
    ans = {k: sum(t[k] for t in rows) for k in METRICS}
    ans["n"] = len(rows)
    ans["per_solve"] = ans["interactions"] / ans["solved"] if ans["solved"] else None
    ans["read_histogram"] = dict(sorted(Counter(str(t["reads"]) for t in rows).items()))
    return ans


def summarize(data):
    records = data["trials"]
    assert len(records) == 54
    loc = json.loads((HERE / "locations.json").read_text())
    tasks = defaultdict(dict)
    for r in records:
        tasks[r["task"]][r["arm"]] = r
    assert set(tasks) == set(loc) and len(tasks) == 18
    assert all(set(v) == set(ARMS) for v in tasks.values())
    report = {"totals": {}, "exceptions": {}, "returns": {}, "locations": {}, "pairs": {}}
    for a in ARMS:
        rows = [t[a] for t in tasks.values()]
        report["totals"][a] = totals(rows)
        for groupname, state in (("exceptions", True), ("returns", False)):
            report[groupname][a] = totals([t for t in rows if bool(loc[t["task"]]["plain"]["visible"]) == state])
        report["locations"][a] = {k: sum(w[a][k] for w in loc.values()) for k in ("one", "all")}
    for a,b in PAIRS:
        matched = [v for v in tasks.values() if v[a]["solved"] and v[b]["solved"]]
        result = {"common": {k: totals([t[k] for t in matched]) for k in (a, b)}}
        for k in ("first", "solved"):
            diffs = [t[a][k] - t[b][k] for t in tasks.values()]
            plus, minus = diffs.count(1), diffs.count(-1)
            result[k] = {"plus": plus, "minus": minus, "p": exact(plus, minus)}
        result["tasks"] = compare(records, a, b)
        result["modules"] = compare(records, a, b, True)
        report["pairs"][a+"-"+b] = result
    return report


if __name__ == "__main__":
    obj = summarize(json.loads((HERE / "outcomes.json").read_text()))
    (HERE / "summary.json").write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    for arm in ARMS:
        print(arm, obj["totals"][arm])
    for name, pair in obj["pairs"].items():
        print(name, pair["first"], pair["tasks"]["first"])
