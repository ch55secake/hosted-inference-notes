"""Post-audit comparisons of already committed routes. No new selection.

The direct Probe versus Guard comparison, allocation at Probe's observed
coverage and review-price sensitivity were added after reviewing results.
The estimates in results.json and the original protocol are unchanged.
"""

import json
from collections import Counter
from fractions import Fraction

from comparisons import uniform_errors
from estimate import SIZES, action, load, paired, totals
from rule import POLICIES


def wrong(sample):
    return sample.result("7", True, "reserved") == "false"


def allocation(pool):
    picked = [v for v in pool if "probe" in v.route["skip"]]
    n = len(pool)
    errors = sum(map(wrong, pool))
    return {
        "pool": n,
        "errors": errors,
        "selected": len(picked),
        "observed": sum(map(wrong, picked)),
        "random": uniform_errors(n, errors, len(picked)),
    }


def threshold(old, new):
    """Sign of k-w*d determines if the extension costs less per solve."""
    k = old["calls"] * new["solved"] - new["calls"] * old["solved"]
    d = new["false"] * old["solved"] - old["false"] * new["solved"]
    return {"intercept": k, "slope_cost": d, "equal_at": k / d if d else None}


def envelope(summary):
    """Intervals on which a cost line is minimal. Breakpoint ties share endpoints."""
    lines = {
        k: (Fraction(v["calls"], v["solved"]), Fraction(v["false"], v["solved"]))
        for k, v in summary.items()
        if v["solved"]
    }
    runs = []
    for k, (a, b) in lines.items():
        lo, hi = Fraction(0), None
        for c, d in lines.values():
            if b > d:
                cross = (c - a) / (b - d)
                hi = cross if hi is None else min(cross, hi)
            elif b < d:
                lo = max(lo, (c - a) / (b - d))
            elif a > c:
                hi = Fraction(-1)
                break
        if hi is None or lo < hi:
            runs.append(
                {
                    "name": k,
                    "start": str(lo),
                    "end": str(hi) if hi is not None else None,
                }
            )
    return sorted(runs, key=lambda item: Fraction(item["start"]))


def model(samples, size):
    views = {k: [action(v, size, k) for v in samples] for k in POLICIES}
    summary = {k: totals(v) for k, v in views.items()}
    direct = paired(
        {k: views[k] for k in ("probe", "guard")},
        comparisons=(("probe", "guard"),),
    )["probe-vs-guard"]
    diff = Counter()
    for a, b in zip(views["probe"], views["guard"], strict=True):
        if a.calls != b.calls:
            diff[b.verdict + "-to-" + a.verdict] += 1
    n = summary["two"]["calls"] - summary["guard"]["calls"]
    amount = sum(
        summary["two"][k] - summary["guard"][k]
        for k in ("model_check_us", "generation_us")
    )
    return {
        "paired": direct,
        "minimum_cost": envelope(summary),
        "transitions_guard_to_probe": diff,
        "displaced_seconds_larger": amount / 1e6,
        "displaced_mean_seconds_larger": amount / 1e6 / n if n else None,
        "review_vs_unique": {
            k: threshold(summary["unique"], summary[k])
            for k in ("guard", "probe", "all")
        },
        "audit_changes_by_route": {
            k: sum(x.recheck != x.verdict and not x.calls for x in actions)
            for k, actions in views.items()
        },
    }


def analyze(samples):
    pool = [v for v in samples if v.extra is not None]
    raw = {}
    for v in pool:
        accepted = v.route["skip"]
        label = (
            ("both" if "probe" in accepted else "guard_only")
            if "guard" in accepted
            else ("probe_only" if "probe" in accepted else "neither")
        )
        group = raw.setdefault(label, Counter())
        group["n"] += 1
        group["errors"] += wrong(v)
        group["pairs"] += v.route["search"]["n"] == 2
        group["zero_probes"] += v.route["probe"].get("probes") == 0
    observed = [v for v in pool if v.route["probe"].get("probes", 0) > 0]
    groups = {
        "all": pool,
        "observed": observed,
        "pair": [v for v in pool if v.route["search"]["n"] == 2],
        "larger": [v for v in pool if v.route["search"]["n"] > 2],
    }
    return {
        "overlap": raw,
        "probe_allocations": {k: allocation(group) for k, group in groups.items()},
        "models": {size: model(samples, size) for size in SIZES},
    }


if __name__ == "__main__":
    print(json.dumps(analyze(load()), sort_keys=True, indent=2, allow_nan=False))
