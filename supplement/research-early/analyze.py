"""Exact finite histories and disjoint-round policy evaluation for the frozen comparison."""

import json
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from math import ceil, comb
from statistics import median
from typing import NamedTuple

from data import DJANGO, HERE, PLAN, SCALE, SCREEN, SMALL, TASKS, check, local

CUTS = (0, 5, 10, 20)


class Totals(NamedTuple):
    cost: int
    wins: int
    turns: int

    def __add__(self, other):
        return Totals(
            self.cost + other.cost, self.wins + other.wins, self.turns + other.turns
        )


ZERO = Totals(0, 0, 0)


def add(values):
    return sum(values, ZERO)


def choose(candidate, base, pct):
    cost = (
        100 * candidate.cost <= (100 - pct) * base.cost and candidate.cost < base.cost
    )
    quality = candidate.wins >= base.wins
    return cost, quality, cost and quality


def summary(rows):
    counts = Counter()
    for outcome in rows:
        counts.update(
            {
                "n": 1,
                "cost": int(outcome[0]),
                "quality": int(outcome[1]),
                "joint": int(outcome[2]),
            }
        )
    return dict(counts)


def changes(pairs):
    table = Counter()
    for p, q in pairs:
        delta = ("cost" if p[0] != q[0] else "") + ("pass" if p[1] != q[1] else "")
        table[("changed_" if p[2] != q[2] else "same_") + (delta or "neither")] += 1
    return dict(table)


def aa_task(data, task, pct):
    c = add(Totals(*data[SCREEN, task, "concise", i]) for i in (1, 2))
    stock = [
        [Totals(*data[SCREEN, task, b, i]) for b in ("stock", "stock2")] for i in (1, 2)
    ]
    refs = [a + b for a, b in product(*stock)]
    decisions = [choose(c, r, pct) for r in refs]
    null = [choose(a, b, pct) for a, b in zip(refs, reversed(refs), strict=True)]
    return decisions, null


def suite_histories(data):
    cells = [
        tuple(Totals(*data[SCREEN, task, b, i]) for b in ("stock", "stock2"))
        for task in TASKS["django"]
        for i in (1, 2)
    ]
    fixed = add(
        Totals(*data[SCREEN, task, "concise", i])
        for task in TASKS["django"]
        for i in (1, 2)
    )
    pairs = [(ZERO, ZERO)]
    for x, y in cells:
        pairs = [
            (ref + first, other + second)
            for ref, other in pairs
            for first, second in ((x, y), (y, x))
        ]
    return fixed, pairs


def aa(data):
    pairs = [
        tuple(Totals(*data[SCREEN, task, b, i]) for b in ("stock", "stock2"))
        for task in TASKS["django"]
        for i in (1, 2)
    ]
    distance = [Fraction(2 * abs(a.cost - b.cost), a.cost + b.cost) for a, b in pairs]
    baseline = {
        "matched_pairs": len(pairs),
        "full_pass_disagreements": sum(a.wins != b.wins for a, b in pairs),
        "relative_spread": {
            "minimum": float(min(distance)),
            "median": float(median(distance)),
            "maximum": float(max(distance)),
        },
        "at_least_ten_percent_cheaper": sum(
            10 * min(a.cost, b.cost) <= 9 * max(a.cost, b.cost) for a, b in pairs
        ),
    }
    fixed, history = suite_histories(data)
    for pct in CUTS:
        situations = [aa_task(data, task, pct) for task in TASKS["django"]]
        nflip = [sum(x[2] for x in rows) for rows, _ in situations]
        baseline[str(pct)] = {
            "n_adopting_histories": nflip,
            "adoption_histogram": dict(sorted(Counter(map(str, nflip)).items())),
            "unstable": sum(0 < n < 4 for n in nflip),
            "fixed_stock_adoptions": sum(rows[0][2] for rows, _ in situations),
            "fixed_stock2_adoptions": sum(rows[-1][2] for rows, _ in situations),
            "stock_vs_stock2": changes((rows[0], rows[-1]) for rows, _ in situations),
            "all_history_comparisons": changes(
                pair for rows, _ in situations for pair in combinations(rows, 2)
            ),
            "reference_histories": summary(r for rows, _ in situations for r in rows),
            "null_histories": summary(r for _, rows in situations for r in rows),
            "null_suite": summary(choose(other, ref, pct) for ref, other in history),
            "reference_suite": summary(choose(fixed, ref, pct) for ref, _ in history),
        }
    return baseline


def score_card(totals, n, base):
    return {
        "cost_usd": float(totals.cost / SCALE),
        "full_passes": float(totals.wins),
        "mean_usd": float(totals.cost / (SCALE * n)),
        "pass_fraction": float(totals.wins / n),
        "usd_per_success": float(totals.cost / (SCALE * totals.wins))
        if totals.wins
        else None,
        "mean_turns": float(totals.turns / n),
        "total_turns": float(totals.turns),
        "saving_fraction_vs_stock": float((base.cost - totals.cost) / base.cost),
        "additional_passes_vs_stock": float(totals.wins - base.wins),
    }


def panel(data, source, pilot, pct):
    suite, rounds, _ = PLAN[source]
    tasks = TASKS[suite]
    n = len(tasks)
    rest = tuple(j for j in range(1, rounds + 1) if j not in pilot)
    check(len(pilot) == 2 and len(rest) == rounds - 2, "pilot positions")

    def block(indices):
        return [
            (
                add(Totals(*data[source, task, "stock", j]) for j in indices),
                add(Totals(*data[source, task, "concise", j]) for j in indices),
            )
            for task in tasks
        ]

    train = block(pilot)
    earlier = [choose(candidate, base, pct) for base, candidate in train]
    selected = {i for i, (_, _, take) in enumerate(earlier) if take}
    m = len(selected)
    test = block(rest)
    later = [choose(candidate, base, pct) for base, candidate in test]
    held_positive = sum(x[2] for x in later)
    confirmed = sum(later[i][2] for i in selected)
    base = add(x for x, _ in test)
    all_c = add(y for _, y in test)

    def use(ids):
        return add(y if i in ids else x for i, (x, y) in enumerate(test))

    target = use(selected)
    choices = [use(group) for group in combinations(range(n), m)]
    total = add(choices)
    count = len(choices)
    check(count == comb(n, m) and target in choices, "policy allocation")
    uniform = Totals(*(Fraction(x, count) for x in total))
    check(
        all(
            x * n == (n - m) * y + m * z
            for x, y, z in zip(uniform, base, all_c, strict=True)
        ),
        "uniform arithmetic",
    )
    superior = sum(
        v.cost <= target.cost
        and v.wins >= target.wins
        and (v.cost < target.cost or v.wins > target.wins)
        for v in choices
    )
    ties = sum(v.cost == target.cost and v.wins == target.wins for v in choices)
    favorable = target.cost < min(base.cost, uniform.cost) and target.wins >= max(
        base.wins, uniform.wins
    )
    training_cost = sum(x.cost for _, x in train)
    net = base.cost - target.cost
    break_even = ceil(Fraction(training_cost * len(rest), net)) if net > 0 else None
    size = n * len(rest)
    return {
        "pilot": list(pilot),
        "reserved_rounds": list(rest),
        "reserved_slots": size,
        "adopted_task_indices": [k + 1 for k in sorted(selected)],
        "reserved_qualifying_task_indices": [
            i + 1 for i, x in enumerate(later) if x[2]
        ],
        "pilot_components": summary(earlier),
        "reserved_components": summary(later),
        "flips": changes(zip(earlier, later, strict=True)),
        "confusion": {
            "keep": n - m - held_positive + confirmed,
            "new": held_positive - confirmed,
            "reversed": m - confirmed,
            "persist": confirmed,
        },
        "precision": confirmed / m if m else None,
        "cost_qualifications": [
            [int(a[0]), int(b[0])] for a, b in zip(earlier, later, strict=True)
        ],
        "pass_qualifications": [
            [int(a[1]), int(b[1])] for a, b in zip(earlier, later, strict=True)
        ],
        "uniform_choices": count,
        "dominates_target": superior,
        "ties_including_target": ties,
        "favorable": favorable,
        "strategies": {
            k: score_card(v, size, base)
            for k, v in (
                ("stock", base),
                ("concise", all_c),
                ("pilot", target),
                ("uniform", uniform),
            )
        },
        "additional_pilot_usd": training_cost / SCALE,
        "future_savings_per_round_usd": net / (SCALE * len(rest)),
        "future_break_even_rounds": break_even,
        "loses_passes": target.wins < base.wins,
    }


def range_of(sequence):
    values = list(sequence)
    return [min(values), max(values)]


def rotations(data, source, pct):
    suite, rounds, _ = PLAN[source]
    options = [
        panel(data, source, p, pct) for p in combinations(range(1, rounds + 1), 2)
    ]
    tasks = range(1, len(TASKS[suite]) + 1)
    targets = [x["strategies"]["pilot"] for x in options]
    return {
        "partitions": len(options),
        "adoption_frequency": [
            sum(k in d["adopted_task_indices"] for d in options) for k in tasks
        ],
        "adoption_count_range": range_of(
            len(x["adopted_task_indices"]) for x in options
        ),
        "target_cost_range_usd": range_of(x["cost_usd"] for x in targets),
        "target_saving_range": range_of(x["saving_fraction_vs_stock"] for x in targets),
        "target_pass_difference_range": range_of(
            x["additional_passes_vs_stock"] for x in targets
        ),
        "favorable_count": sum(x["favorable"] for x in options),
    }


def run():
    data = local()
    return {
        "screen": aa(data),
        **{
            label: {
                str(pct): {
                    "pilot": panel(data, source, (1, 2), pct),
                    "rotations": rotations(data, source, pct),
                }
                for pct in CUTS
            }
            for label, source in (("django", DJANGO), ("small", SMALL))
        },
    }


if __name__ == "__main__":
    result = run()
    content = (
        json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()
    check((HERE / "summary.json").read_bytes() == content, "summary differs")
    print("All three panels and four fixed thresholds reproduced.")
