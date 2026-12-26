"""Reconstruct sequential work under a reliable binary gate from pinned ledgers."""

import argparse
import json
import math
from collections import Counter
from decimal import Decimal
from random import Random

from identity import SOURCE, SYSTEMS, category, lines, matched, read_ids, tags
from policy import Attempt, all_orders, average, cap_bound, mean, task

DRAWS = 10000
SEED = 261230


def money(s):
    if s is None:
        return None
    x = Decimal(s) * 10**9
    assert abs(x - round(x)) < Decimal("0.0001")
    return round(x)


def prices(x):
    """Scenario in nanodollars at the advertised standard short rates."""
    system = x["model_name"]
    if system == SYSTEMS["A"]:
        return (None,) * 3
    price = {SYSTEMS["S"]: 2000, SYSTEMS["O"]: 4000}[system]
    n = x["input_tokens"]
    read = x["cache_tokens"]
    w = x["cache_write_tokens"]
    out = x["output_tokens"]
    assert 0 <= read <= n and (w is None or 0 <= w <= n - read)
    extra = n - read if w is None else w
    base = (n - read + 5 * out) * price + read * (price // 20)
    return (
        base + (w or 0) * (price // 4),
        base + extra * (price // 4),
        base + extra * price,
    )


def prepare(split):
    observations = read_ids(split)
    details = lines(SOURCE / f"{split}-details.jsonl")
    lookup = {x["id"]: x for x in details}
    assert len(details) == len(lookup) == len(observations)
    records = []
    for x, a in observations:
        det = lookup[x["id"]]
        assert x["agent_version"] == (
            "0.177.1" if x["model_name"] == SYSTEMS["A"] else "2.1.354"
        )
        assert det["timestamps_equal"] and det["job_eval_equal"]
        assert not det["verifier_config"]["disable"]
        who = next(k for k, v in SYSTEMS.items() if v == x["model_name"])
        attr = category(x, a)
        r = Attempt(
            x["reward"],
            money(x["cost_usd_decimal"]),
            det["agent_execution_us"],
            det["trial_us"],
            x["output_tokens"],
            *prices(x),
        )
        assert who == "A" or (r.spend is not None and r.spend > 0)
        records.append((x, who, r, attr, matched(x, a), det))
    return records


def stratify(records, keys, condition):
    groups = {k: {s: [] for s in SYSTEMS} for k in keys}
    hashes = {k: set() for k in keys}
    for row, code, a, attr, header, detail in records:
        task_id = row["task_name"]
        hashes[task_id].add(detail["task_ref"])
        if condition == "consistent" and attr != "consistent":
            continue
        if condition == "header" and not header:
            continue
        if condition == "submitted":
            assert row["trial_rank"] == len(groups[task_id][code])
        groups[task_id][code].append(a)
    assert all(len(g) == 1 and None not in g for g in hashes.values()), (
        "Distinct task references"
    )
    return groups


def percent(new, reference):
    return 100 * (1 - new / reference) if reference else None


def intervals(xs):
    ordered = sorted(v for v in xs if v is not None)
    assert len(xs) == DRAWS
    return {
        "ci95": [ordered[249], ordered[9749]] if len(ordered) == DRAWS else None,
        "undefined": DRAWS - len(ordered),
    }


def compare(raw):
    """Task index bootstrap, ratios of totals, in frozen acquisition-independent order."""
    a = [v["SO"] for v in raw]
    b = [v["OS"] for v in raw]
    for x, y in zip(a, b, strict=True):
        assert x["wins"] == y["wins"]
    metrics = [
        k
        for k in ("spend", "execution", "whole", "attempts", "output")
        if all(d[k] is not None for d in a + b)
    ]
    pairs = [
        (x["wins"], *[c[m] for m in metrics for c in (x, y)])
        for x, y in zip(a, b, strict=True)
    ]

    def statistics(sample):
        vals = list(map(math.fsum, zip(*sample, strict=True)))
        v = vals[0]
        return [
            percent(j, k) if v else None
            for j, k in zip(vals[1::2], vals[2::2], strict=True)
        ]

    rng = Random(SEED)
    sims = list(
        zip(
            *(statistics(rng.choices(pairs, k=len(pairs))) for _ in range(DRAWS)),
            strict=True,
        )
    )
    values = statistics(pairs)
    return {
        m: {"saved_pct": v, **intervals(dist)}
        for m, v, dist in zip(metrics, values, sims, strict=True)
    }


def report(groups, exact=True):
    keep = [(t, g) for t, g in groups.items() if g["O"] and g["S"]]
    if not keep:
        return {"tasks": 0}
    data = [all_orders(g) for _, g in keep]
    same_orders = set.intersection(*(set(d) for d in data))
    costs = {k: average([d[k] for d in data]) for k in sorted(same_orders)}
    for v in costs.values():
        v["spend_per_pass"] = (
            v["spend"] / v["wins"] if v["spend"] is not None and v["wins"] else None
        )
    summary = compare(data)
    saved = summary["spend"]
    raw = costs["OS"]["spend"] - costs["SO"]["spend"]
    tests = []
    for d in data:
        s, o = d["S"], d["O"]
        diff = d["OS"]["spend"] - d["SO"]["spend"]
        check = s["wins"] * o["spend"] - o["wins"] * s["spend"]
        assert math.isclose(diff, check, abs_tol=1e-9)
        tests.append(1 if check > 1e-9 else -1 if check < -1e-9 else 0)
    so = costs["SO"]
    os = costs["OS"]
    omitted = []
    for d in data:
        x = len(data) * so["spend"] - d["SO"]["spend"]
        y = len(data) * os["spend"] - d["OS"]["spend"]
        if y > 0:
            omitted.append(percent(x, y))
    controls = {
        m: {q: costs[m][q] for q in ("cheap", "short", "long")} for m in ("SO", "OS")
    }
    # Loose ratio bounds. Opposite price extremes need not be jointly attained.
    charges = {"scenarios": controls}
    for comparator in ("short", "long"):
        charges[comparator + "_bounds_pct"] = [
            percent(so[comparator], os["cheap"]),
            percent(so["cheap"], os[comparator]),
        ]
    result = {
        "tasks": len(data),
        "policies": costs,
        "paired": summary,
        "favorable": bool(saved["ci95"] and saved["ci95"][0] > 0),
        "savings_per_task_usd": raw,
        "task_signs": {
            "S_first": tests.count(1),
            "O_first": tests.count(-1),
            "tie": tests.count(0),
        },
        "leave_one_task_out_pct": [min(omitted), max(omitted)] if omitted else None,
        "sensitivity": charges,
    }
    gap = so["attempts"] - os["attempts"]
    result["extra_attempts"] = gap
    result["break_even_extra_charge_each"] = raw / gap if gap else None
    if exact:
        pairs = []
        for first, second in ("SO", "OS"):
            pairs.append(
                average([task(g[first], g[second], indexed=True) for _, g in keep])
            )
        assert pairs[0]["wins"] == pairs[1]["wins"]
        result["index_pair"] = {
            "wins": pairs[0]["wins"],
            "so_usd": pairs[0]["spend"],
            "os_usd": pairs[1]["spend"],
            "saved_pct": percent(pairs[0]["spend"], pairs[1]["spend"]),
        }
    return result


def false_accept(groups, report):
    """A false acceptance averts a second attempt. Affected tasks lose p_second."""
    policies = report["policies"]
    out = {}
    for order in ("SO", "OS"):
        x, y = order
        one = policies[x]
        two = policies[order]
        gain = two["wins"] - one["wins"]
        spending = two["spend"] - one["spend"]
        available = sorted(
            (
                mean([v.passed for v in g[y]])
                for g in groups.values()
                for u in g[x]
                if not u.passed
            ),
            reverse=True,
        )
        denom = len(groups) * 5
        assert math.isclose(sum(available) / denom, gain, abs_tol=1e-12)
        dif = two["wins"] - policies[y]["wins"]
        cross = dif / gain if gain else None

        def point(f, two=two, gain=gain, spending=spending, one=one):
            return {
                "wins": two["wins"] - gain * f,
                "spend": two["spend"] - spending * f,
                "wrong": (1 - one["wins"]) * f,
            }

        out[order] = {
            "failed_slots": len(available),
            "maximal_gain": gain,
            "tie_other_single_rate": cross
            if cross is not None and 0 <= cross <= 1
            else None,
            "uniform": {str(f): point(f) for f in (0, 0.01, 0.05, 0.1, 0.25, 0.5, 1)},
            "worst_loss": {
                str(k): sum(available[:k]) / denom
                for k in (1, 2, 5, 10)
                if k <= len(available)
            },
        }
    return out


def audit(records):
    info = {}
    for system in SYSTEMS:
        rows = [x for x in records if x[1] == system]
        agg = Counter()
        for x, who, a, label, h, d in rows:
            agg["n"] += 1
            agg["no_charge"] += a.spend is None
            agg["no_execution"] += a.execution is None
            agg["no_verifier_grade"] += d["grade"] is None
            agg["inconsistent_grade"] += d["grade_equal"] is False
            agg["no_writes"] += x["cache_write_tokens"] is None
            if system != "A":
                err = a.cheap <= a.spend <= a.short
                agg["outside_short_band"] += not err
                if label == "consistent":
                    agg["consistent"] += 1
                    agg["consistent_outside_short_band"] += not err
                    agg["consistent_outside_long_band"] += (
                        not a.cheap <= a.spend <= a.long
                    )
        info[system] = dict(agg)
    return info


def result(segments):
    data = [row for segment in segments for row in prepare(segment)]
    keys = [key for s in segments for key in tags(s)]
    base = stratify(data, keys, "submitted")
    assert all(len(x) == 5 for g in base.values() for x in g.values())
    primary = report(base)
    cons = stratify(data, keys, "consistent")
    alternative = report(cons, False)
    cap = {str(q): cap_bound(list(cons.values()), q) for q in (0, 0.1)}
    return {
        "submitted": primary,
        "consistent": alternative,
        "header": report(stratify(data, keys, "header"), False),
        "bounds": cap,
        "gate": false_accept(base, primary),
        "audit": audit(data),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cohort", choices=["dev", "test", "all"])
    a = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    print(
        json.dumps(
            result(["test", "dev"] if a.cohort == "all" else [a.cohort]),
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
    )
