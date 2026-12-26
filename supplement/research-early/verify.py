"""Independent arithmetic audit using decimal dollars and task cost differences.

The archived full-pass indicator is constant across setups at every task-round.
Check that property first. This lets the audit reduce quality constraints to
identities, use subset cost sums and verify the reported quality quantities.
"""

import argparse
import csv
import json
from collections import Counter
from decimal import ROUND_CEILING, getcontext
from decimal import Decimal as D
from itertools import combinations
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
getcontext().prec = 60
MARGINS = (0, 5, 10, 20)
PANELS = {"screen": (8, 2), "django": (8, 5), "small": (3, 10)}


def ensure(condition, label):
    if not condition:
        raise ValueError(label)


def same(actual, expected, field):
    if isinstance(expected, D):
        ensure(isclose(actual, float(expected), rel_tol=1e-13, abs_tol=1e-17), field)
    else:
        ensure(actual == expected, field)


def read():
    result = {}
    flags = {}
    for name, (n, r) in PANELS.items():
        flags[name] = {}
        for i in range(1, n + 1):
            for j in range(1, r + 1):
                flags[name][i, j] = set()
                for arm in (
                    ["stock", "stock2", "concise"]
                    if name == "screen"
                    else ["stock", "concise"]
                ):
                    result[name, i, j, arm] = None
    with (ROOT / "observations.csv").open() as inp:
        reader = csv.reader(inp)
        next(reader)
        for name, idx, arm, rnd, cost, win, turns in reader:
            key = (name, int(idx), int(rnd), arm)
            ensure(result[key] is None and D(cost) > 0 and win in {"0", "1"}, "cell")
            result[key] = D(cost), int(win), int(turns)
            flags[name][key[1:3]].add(int(win))
    ensure(len(result) == 188 and all(result.values()), "complete")
    for gs in flags.values():
        ensure(all(len(s) == 1 for s in gs.values()), "pass indicator differs")
    return result


def passes(cost, ref, margin):
    return cost < ref and 100 * (ref - cost) >= margin * ref


def identical_or_cost(k, total):
    return {
        key: n for key, n in (("same_neither", total - k), ("changed_cost", k)) if n
    }


def gate_summary(k, n):
    return {"joint": k, "quality": n, "cost": k, "n": n}


def screen(src, report):
    pairs = [
        (src["screen", i, j, "stock"][0], src["screen", i, j, "stock2"][0])
        for i in range(1, 9)
        for j in [1, 2]
    ]
    fixed = [
        sum(src["screen", i, j, "concise"][0] for j in [1, 2]) for i in range(1, 9)
    ]
    total_baseline = sum(a + b for a, b in pairs)
    gaps = sorted(abs(a - b) / ((a + b) / 2) for a, b in pairs)
    same(report["full_pass_disagreements"], 0, "pass disagreement")
    same(report["matched_pairs"], len(gaps), "pairs")
    same(
        report["at_least_ten_percent_cheaper"],
        sum(passes(min(a, b), max(a, b), 10) for a, b in pairs),
        "single",
    )
    for k, v in zip(
        ["minimum", "median", "maximum"], (gaps[0], (gaps[7] + gaps[8]) / 2, gaps[-1])
    ):
        same(report["relative_spread"][k], v, "spread")
    # Convolve one task at a time, keeping multiplicities on equal-dollar sums.
    histories = []
    dist = Counter({D(0): 1})
    for offset in range(0, len(pairs), 2):
        (a, b), (c, d) = pairs[offset : offset + 2]
        costs = (a + c, a + d, b + c, b + d)
        histories.append(costs)
        nxt = Counter()
        for start, count in dist.items():
            for p in costs:
                nxt[start + p] += count
        dist = nxt
    ensure(sum(dist.values()) == 65536, "orientations")
    all_c = sum(fixed)
    for margin in MARGINS:
        slot = report[str(margin)]
        gate = [
            [passes(f, c, margin) for c in opts] for f, opts in zip(fixed, histories)
        ]
        if margin == 10:
            same(list(map(int, gate[0])), [1, 0, 1, 1], "first history")
            same(list(map(int, gate[4])), [0, 0, 1, 0], "fifth history")
        counts = list(map(sum, gate))
        against = sum(passes(g[0] + g[3] - v, v, margin) for g in histories for v in g)
        aggregate = sum(n for c, n in dist.items() if passes(all_c, c, margin))
        null = sum(n for c, n in dist.items() if passes(total_baseline - c, c, margin))
        expected = {
            "n_adopting_histories": counts,
            "adoption_histogram": dict(Counter(map(str, counts))),
            "unstable": sum(v not in (0, 4) for v in counts),
            "fixed_stock_adoptions": sum(v[0] for v in gate),
            "fixed_stock2_adoptions": sum(v[3] for v in gate),
            "stock_vs_stock2": identical_or_cost(sum(v[0] != v[3] for v in gate), 8),
            "all_history_comparisons": identical_or_cost(
                sum(v * (4 - v) for v in counts), 48
            ),
            "reference_histories": gate_summary(sum(counts), 32),
            "null_histories": gate_summary(against, 32),
            "reference_suite": gate_summary(aggregate, 65536),
            "null_suite": gate_summary(null, 65536),
        }
        same(slot, expected, "screen")


def retest(src, report, name):
    n, r = PANELS[name]
    tasks = range(1, n + 1)
    positions = set(range(1, r + 1))
    for margin in MARGINS:
        choices = Counter()
        sizes = []
        prices = []
        savings = []
        favorable = 0
        for pj in combinations(sorted(positions), 2):
            hold = positions - set(pj)

            def total(i, arm, seats, column=0):
                return sum(src[name, i, j, arm][column] for j in seats)

            def select(seats, margin=margin):
                return [
                    i
                    for i in tasks
                    if passes(
                        total(i, "concise", seats), total(i, "stock", seats), margin
                    )
                ]

            train = select(pj)
            confirm = select(hold)
            m = len(train)
            choices.update(train)
            sizes.append(m)
            wins = sum(total(i, "stock", hold, 1) for i in tasks)
            baselines = {}
            diffs = {}
            for typ in (0, 2):
                baselines[typ] = sum(total(i, "stock", hold, typ) for i in tasks)
                diffs[typ] = {
                    i: total(i, "concise", hold, typ) - total(i, "stock", hold, typ)
                    for i in tasks
                }
            stats = {}
            for typ in (0, 2):
                b = baselines[typ]
                delta = diffs[typ]
                gain = sum(delta.values())
                stats[typ] = {
                    "stock": b,
                    "concise": b + gain,
                    "pilot": b + sum(delta[i] for i in train),
                    "uniform": b + D(m) * gain / n,
                }
            B, T, U = (stats[0][a] for a in ["stock", "pilot", "uniform"])
            ok = T < B and T < U
            prices.append(float(T))
            savings.append(float(1 - T / B))
            favorable += ok
            if pj != (1, 2):
                continue
            primary = report[str(margin)]["pilot"]
            both = len(set(train) & set(confirm))
            flipped = m + len(confirm) - 2 * both
            usd = sum(total(i, "concise", pj) for i in tasks)
            subset_costs = [
                B + sum(diffs[0][i] for i in tasks if mask & (1 << (i - 1)))
                for mask in range(2**n)
                if mask.bit_count() == m
            ]
            slots = len(hold) * n
            expected = {
                "pilot": list(pj),
                "reserved_rounds": sorted(hold),
                "reserved_slots": slots,
                "adopted_task_indices": train,
                "reserved_qualifying_task_indices": confirm,
                "pilot_components": gate_summary(len(train), n),
                "reserved_components": gate_summary(len(confirm), n),
                "flips": identical_or_cost(flipped, n),
                "confusion": {
                    "keep": n - flipped - both,
                    "new": len(confirm) - both,
                    "reversed": m - both,
                    "persist": both,
                },
                "precision": both / m if m else None,
                "cost_qualifications": [
                    [int(i in train), int(i in confirm)] for i in tasks
                ],
                "pass_qualifications": [[1, 1]] * n,
                "uniform_choices": len(subset_costs),
                "dominates_target": sum(x < T for x in subset_costs),
                "ties_including_target": subset_costs.count(T),
                "favorable": ok,
                "additional_pilot_usd": usd,
                "future_savings_per_round_usd": (B - T) / len(hold),
                "future_break_even_rounds": int(
                    (usd * len(hold) / (B - T)).to_integral_value(
                        rounding=ROUND_CEILING
                    )
                )
                if T < B
                else None,
                "loses_passes": False,
            }
            ensure(set(primary) == set(expected) | {"strategies"}, "primary keys")
            for k, v in expected.items():
                same(primary[k], v, k)
            for arm, cost in stats[0].items():
                item = primary["strategies"][arm]
                turns = D(stats[2][arm])
                entries = {
                    "cost_usd": cost,
                    "full_passes": wins,
                    "mean_usd": cost / slots,
                    "pass_fraction": D(wins) / slots,
                    "usd_per_success": cost / wins if wins else None,
                    "mean_turns": turns / slots,
                    "total_turns": turns,
                    "saving_fraction_vs_stock": 1 - cost / B,
                    "additional_passes_vs_stock": 0,
                }
                ensure(set(item) == set(entries), "card keys")
                for k, v in entries.items():
                    same(item[k], v, k)
        expected = {
            "partitions": len(sizes),
            "adoption_frequency": [choices[i] for i in tasks],
            "adoption_count_range": [min(sizes), max(sizes)],
            "target_cost_range_usd": [min(prices), max(prices)],
            "target_saving_range": [min(savings), max(savings)],
            "target_pass_difference_range": [0, 0],
            "favorable_count": favorable,
        }
        same(report[str(margin)]["rotations"], expected, "partitions")


def illustration(src):
    """Post-protocol decomposition of the primary panel, retaining all labels."""
    totals = []
    print("Django 10% diagnostic. Percent savings and full passes for each assignment.")
    print(
        "ID    pilot     held   wins(2,3)   adopted  saving USD   increment vs uniform USD"
    )
    for i in range(1, 9):

        def paired(positions, i=i):
            def get(arm):
                return sum(src["django", i, j, arm][0] for j in positions)

            baseline = get("stock")
            discount = baseline - get("concise")
            return (
                discount,
                100 * discount / baseline,
                sum(src["django", i, j, "stock"][1] for j in positions),
            )

        _, p, w = paired([1, 2])
        g, h, r = paired([3, 4, 5])
        totals.append((i, p, h, w, r, int(p >= 10), g))
    share = sum(row[5] for row in totals) / D(len(totals))
    gains = []
    for i, p, h, w, r, a, g in totals:
        gross = a * g
        increment = (a - share) * g
        gains.append((gross, increment, w + r == 0))
        print(
            f"{i:2} {p:8.3f} {h:8.3f}    {w:2},{r:1}      {a}        {gross:.8f}    {increment:+.9f}"
        )
    gross = sum(g[0] for g in gains)
    target = sum(g[1] for g in gains)
    pilot_cost = sum(
        src["django", i, j, "concise"][0] for i in range(1, 9) for j in (1, 2)
    )
    rounds = (pilot_cost * 3 / target).to_integral_value(rounding=ROUND_CEILING)
    print(
        f"Illustrative future suite rounds against an external six-task quota = {rounds}"
    )
    print(
        f"Allocation volume explains {(1 - target / gross) * 100:.3f}% of gross savings."
    )
    for label, x in (("gross", 0), ("increment", 1)):
        frac = sum(g[x] for g in gains if g[2]) / sum(g[x] for g in gains)
        print(f"Labels with zero full passes explain {100 * frac:.3f}% of {label}.")


if __name__ == "__main__":
    rows = read()
    summary = json.loads((ROOT / "summary.json").read_bytes())
    screen(rows, summary["screen"])
    for suite in ("django", "small"):
        retest(rows, summary[suite], suite)
    print(
        "Independent decimal audit passed. Each matched task-round has identical full-pass indicators across setups."
    )

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--explain",
        action="store_true",
        help="Print the secondary arithmetic in the paper",
    )
    if parser.parse_args().explain:
        illustration(rows)
