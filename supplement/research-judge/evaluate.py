"""Serial retry replay. Only the reliable-check reference sees the hidden grade."""

import argparse
import json
import random
from collections import Counter
from fractions import Fraction
from itertools import permutations
from math import comb
from pathlib import Path

from fetch import HERE, check
from panels import jobs, terminal_panel, zero_panel
from receipts import errors

POLICIES = ("first", "replace", "clear", "fewer", "always_fewer", "reliable")
BLIND = ("blind_starts", "blind_time")
WINDOWS = {
    "one": {"n": 1},
    "five": {"n": 5},
    "all": {"n": None},
    "direct": {"direct": True},
    "unknown_error": {"pessimistic": True},
}
DRAWS = 10000
SEED = 342026


def purchase(policy, first, y=None):
    """Return whether to pay. No second-trial information enters this function."""
    if policy == "reliable":
        check(y in (0, 1), "missing reference grade")
        return not y
    check(y is None and policy in POLICIES, "invalid input to visible policy")
    if policy == "first":
        return False
    return policy == "always_fewer" or first > 0


def choose_second(policy, first, second):
    """Called only after a paid second solve."""
    if policy in ("replace", "reliable"):
        return True
    if policy == "clear":
        return second == 0
    check(policy in ("fewer", "always_fewer"), "invalid selection policy")
    return second < first


def one_task(trials, options=None):
    m = len(trials)
    h = [errors(t.history, **(options or {})) for t in trials]
    s = sum(t.success for t in trials)
    f = sum(x > 0 for x in h)
    a = sum(t.success for t, x in zip(trials, h, strict=True) if x > 0)
    totals = {name: Counter() for name in POLICIES}
    for i, j in permutations(range(m), 2):
        u, v = trials[i], trials[j]
        for rule, c in totals.items():
            buy = purchase(rule, h[i], u.success if rule == "reliable" else None)
            take = buy and choose_second(rule, h[i], h[j])
            check(not take or buy, "unpaid second attempt")
            selected = v if take else u
            c["wins"] += selected.success
            c["retries"] += buy
            c["switches"] += take
            c["gained"] += selected.success > u.success
            c["lost"] += selected.success < u.success
            c["usec"] += u.usec + (v.usec if buy else 0)
    base = s * (m - 1)
    check(totals["first"]["wins"] == base, "first identity")
    check(
        totals["replace"]["wins"] == totals["clear"]["wins"] == base + f * s - m * a,
        "alert identity",
    )
    check(totals["reliable"]["wins"] == base + s * (m - s), "oracle identity")
    check(totals["always_fewer"]["wins"] == totals["fewer"]["wins"], "extra clears cannot help")
    check(totals["always_fewer"]["usec"] == 2 * totals["first"]["usec"], "serial time identity")
    return (f, s, a), totals


def conditional(rows, m):
    """Integer distribution of alerted successes under within-task permutation."""
    dist = Counter({0: 1})
    denominator = 1
    observed = 0
    for f, s, a in rows:
        observed += a
        next_dist = Counter()
        for k in range(max(0, f + s - m), min(s, f) + 1):
            weight = comb(f, k) * comb(m - f, s - k)
            for t, w in dist.items():
                next_dist[k + t] += weight * w
        denominator *= comb(m, s)
        dist = next_dist
    numerator = sum(w for k, w in dist.items() if k <= observed)
    check(denominator == sum(dist.values()) and dist[observed] > 0, "invalid null distribution")
    return {
        "tail": numerator,
        "total": denominator,
        "p": numerator / denominator,
        "minimum": min(dist),
        "maximum": max(dist),
        "observed": observed,
    }


def report(raw, n, oracle):
    wins = raw["wins"]
    return {
        **raw,
        "missed": oracle - wins,
        "attempts": n + raw["retries"],
        "pass_rate": wins / n,
        "mean_starts": 1 + raw["retries"] / n,
        "mean_seconds": raw["usec"] / (n * 1e6),
        "seconds_per_success": raw["usec"] / (wins * 1e6) if wins else None,
    }


def blind(policy, base, gate, n, oracle):
    """Expected totals for independent blind choice. Interchange i and j."""
    if policy == "blind_starts":
        q = Fraction(gate["retries"], n)
    else:
        q = Fraction(gate["usec"] - base["usec"], base["usec"])
    check(0 <= q <= 1, "impossible blind match")
    d = oracle - base["wins"]
    return {
        "q": float(q),
        "fraction": [q.numerator, q.denominator],
        **report(
            {
                "retries": float(n * q),
                "switches": float(n * q),
                "gained": float(d * q),
                "lost": float(d * q),
                "wins": base["wins"],
                "usec": float(base["usec"] * (1 + q)),
            },
            n,
            oracle,
        ),
    }


def contrast(rows, m):
    """Grouped task margins and the counts needed to recover the exact test."""
    tally = Counter(rows)
    by_task = Counter(
        {
            "positive": 0,
            "negative": 0,
            "tied": 0,
            "mixed_grade": 0,
            "mixed_alert": 0,
            "mixed_both": 0,
        }
    )
    for f, s, a in rows:
        by_task["mixed_grade"] += 0 < s < m
        by_task["mixed_alert"] += 0 < f < m
        by_task["mixed_both"] += 0 < s < m and 0 < f < m
        by_task["positive" if f * s > m * a else "negative" if f * s < m * a else "tied"] += 1
    return {
        "cells": [[*cell, count] for cell, count in sorted(tally.items())],
        "tasks": dict(by_task),
        "alerts": sum(f for f, _, _ in rows),
        "alert_passes": sum(a for _, _, a in rows),
        "passes": sum(s for _, s, _ in rows),
        "exact": conditional(rows, m),
    }


def interval(values):
    return [values[249], values[9749]]


def bootstrap(totals, m):
    """Paired whole-task draws. Blind rates are matched within every draw."""
    rng = random.Random(SEED)
    n = len(totals) * m * (m - 1)
    order = list(range(len(totals)))
    wins = {k: [row[k]["wins"] for row in totals] for k in POLICIES}
    usec = {k: [row[k]["usec"] for row in totals] for k in POLICIES}
    buys = [row["replace"]["retries"] for row in totals]
    gains = {k: [] for k in POLICIES + BLIND}
    changes = {k: [] for k in POLICIES + BLIND}
    for _ in range(DRAWS):
        idx = rng.choices(order, k=len(order))
        cand = {k: sum(map(v.__getitem__, idx)) for k, v in wins.items()}
        times = {k: sum(map(v.__getitem__, idx)) for k, v in usec.items()}
        base = cand["first"]
        t0 = times["first"]
        cand.update(blind_time=base, blind_starts=base)
        times.update(
            blind_time=times["replace"],
            blind_starts=Fraction(t0 * (n + sum(map(buys.__getitem__, idx))), n),
        )
        for k, v in cand.items():
            gains[k].append(v - base)
            if v and base:
                changes[k].append(Fraction(times[k] * base - t0 * v, v * base))
    return {
        k: {
            "rate_change": [v / n for v in interval(sorted(gains[k]))],
            "undefined": DRAWS - len(changes[k]),
            "time_per_pass_change": [float(v / 10**6) for v in interval(sorted(changes[k]))]
            if len(changes[k]) == DRAWS
            else None,
        }
        for k in gains
    }


def optimize(cells, base_us, base_wins):
    """Hindsight bound. The optimal fractional policy has a deterministic optimum.

    A cell is (total added time, maximum extra successes, retry count) if all
    occurrences of one first state are retried. Sort by marginal cost per win.
    The sums are over equally weighted ordered pairs.
    """
    check(base_us > 0 and base_wins > 0, "undefined baseline rate")
    useful = sorted((Fraction(t, g), t, g, n) for t, g, n in cells if g > 0)
    added = gains = buys = 0
    for _, t, g, n in useful:
        if t * (base_wins + gains) >= g * (base_us + added):
            break
        added += t
        gains += g
        buys += n
    return {
        "states": len(cells),
        "useful_states": len(useful),
        "max_gains": sum(g for _, _, g, _ in useful),
        "cheapest_increment_seconds": float(useful[0][0] / 10**6) if useful else None,
        "best_retries": buys,
        "best_gains": gains,
        "best_added_usec": added,
        "best_seconds_per_success": (base_us + added) / (10**6 * (base_wins + gains)),
    }


def ceiling(data, feature):
    """Post hoc policy envelope. Charge all j for every first state that retries."""
    by = Counter()
    gained = Counter()
    cost = Counter()
    first_n = Counter()
    n_distinct = t0 = w0 = 0
    for task, group in enumerate(data):
        states = []
        for slot, r in enumerate(group):
            if feature == "count":
                states.append(errors(r.history))
            elif feature == "task_codes":
                codes = tuple(h.code for h in r.history if h.code is not None)[-3:]
                states.append((task, codes))
            else:
                check(feature == "slot", "unknown state space")
                states.append((task, slot))
        for i, j in permutations(range(len(group)), 2):
            a, b = states[i], states[j]
            u, v = group[i], group[j]
            by[a, b] += 1
            gained[a, b] += v.success - u.success
            cost[a] += v.usec
            first_n[a] += 1
            n_distinct += a != b and u.success < v.success
            t0 += u.usec
            w0 += u.success
    check(sum(cost.values()) == t0, "extra time must cover the same slots")
    potential = Counter()
    for (a, _), delta in gained.items():
        potential[a] += max(0, delta)
    result = optimize([(cost[a], potential[a], first_n[a]) for a in cost], t0, w0)
    result["different_state_discordant"] = n_distinct
    if feature == "count":
        result.update(
            cell_counts=[[by[a, b] for b in range(4)] for a in range(4)],
            cell_gain=[[gained[a, b] for b in range(4)] for a in range(4)],
            max_by_count=[potential[a] for a in range(4)],
            added_usec=[cost[a] for a in range(4)],
        )
    return result


def summarize(data, counts):
    m = len(data[0])
    check(m >= 2 and all(len(g) == m for g in data), "ragged panel")
    n = len(data) * m * (m - 1)
    margins, totals = zip(*(one_task(g) for g in data), strict=True)
    raw = {}
    for k in POLICIES:
        raw[k] = Counter()
        for t in totals:
            raw[k].update(t[k])
    oracle = raw["reliable"]["wins"]
    rules = {k: report(dict(val), n, oracle) for k, val in raw.items()}
    rules.update({k: blind(k, raw["first"], raw["replace"], n, oracle) for k in BLIND})
    delta = rules["replace"]["wins"] - rules["first"]["wins"]
    loo = [(delta - f * s + m * a) / (n - m * (m - 1)) for f, s, a in margins]
    variants = {}
    for label, opts in WINDOWS.items():
        cells, sums = zip(*(one_task(g, opts) for g in data), strict=True)
        v = Counter()
        for g in sums:
            v.update(g["replace"])
        variants[label] = {**contrast(cells, m), "policy": report(dict(v), n, oracle)}
    hist = Counter((errors(r.history), r.success) for g in data for r in g)
    return {
        "tasks": len(data),
        "m": m,
        "pairs": n,
        "receipts": counts,
        "count_by_fail_pass": [[hist[h, 0], hist[h, 1]] for h in range(4)],
        "alert": contrast(margins, m),
        "policies": rules,
        "leave_one_out": [min(loo), max(loo)],
        "resampling": bootstrap(totals, m),
        "sensitivity": variants,
        "post_hoc_ceiling": {
            state: ceiling(data, state) for state in ("count", "task_codes", "slot")
        },
    }


def study(zero, index, terminal):
    result = {}
    for name, (data, counts) in [
        ("zero", zero_panel(zero, index)),
        ("terminal", terminal_panel(terminal)),
    ]:
        result[name] = summarize(data, counts)
        if name == "terminal":
            groups = jobs()[0]
            kept = [
                g
                for g, rows in zip(data, groups.values(), strict=True)
                if all(t["retry_count"] == 0 for t in rows.values())
            ]
            _, by_rule = zip(*(one_task(g) for g in kept), strict=True)
            n = len(kept) * 20
            oracle = sum(d["reliable"]["wins"] for d in by_rule)
            sensitivity = {
                "tasks": len(kept),
                "pairs": n,
                "slots_with_prior_retry": sum(
                    r["retry_count"] > 0 for group in groups.values() for r in group.values()
                ),
            }
            for policy in ("first", "replace"):
                pooled = Counter()
                for d in by_rule:
                    pooled.update(d[policy])
                sensitivity[policy] = report(dict(pooled), n, oracle)
            result[name]["post_hoc_no_platform_retry"] = sensitivity
        strict = [g for g in data if all(t.strict for t in g)]
        if len(strict) != len(data):
            result[name + "_strict"] = summarize(strict, {}) if len(strict) > 1 else None
    return json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("zero", type=Path)
    p.add_argument("index", type=Path)
    p.add_argument("terminal", type=Path)
    p.add_argument("--write", action="store_true", help="create aggregate report, refuse changes")
    opts = p.parse_args()
    output = study(opts.zero, opts.index, opts.terminal)
    target = HERE / "summary.json"
    if opts.write and not target.exists():
        target.write_text(output)
    check(output == target.read_text(), "aggregate replay differs")
    print("Zero2Repo and Terminal-Bench aggregate replay verified")
