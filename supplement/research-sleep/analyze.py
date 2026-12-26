"""Aggregate study 35 outcomes, preserving tasks as the unit of analysis."""

import argparse
import json
import random
from collections import Counter
from fractions import Fraction
from itertools import product
from math import fsum
from pathlib import Path

from timers import DISPOSITIONS, SECOND, cohort

METRICS = ("G", "H", "R", "share_difference")
WINDOWS = ("compatible", "empty_stderr", "within60", "no_background")


def ratio(x, y):
    return x / y if y else None


def inventory(trials):
    c = Counter()
    for t in trials:
        c.update(t.counts)
    fields = [
        *DISPOSITIONS,
        "detected",
        "eligible",
        "within60",
        "shuffle",
        "varied_eligible",
        "varied_within60",
        "varied_shuffle",
        "empty_stderr",
        "no_background",
        "date_query",
        "date_read",
        "date_intersects",
        "date_near",
        "flag_background",
        "flag_interrupted",
        "flag_timed_out",
        "flag_error",
    ]
    summary = {key: {"n": c[key], "us": c[key + "_us"]} for key in fields}
    for key in (
        "tool_calls",
        "bash_calls",
        "side_sessions",
        "invalid_sessions",
        "background_sessions",
        "compatible_gap_us",
    ):
        summary[key] = c[key]
    summary.update(
        tasks=len({t.task for t in trials}),
        trials=len(trials),
        successes=sum(t.grade for t in trials),
        execution_us=sum(t.duration for t in trials),
        compatible_fraction=ratio(c["compatible_us"], c["detected_us"]),
    )
    for key in ("detected", "compatible", "date_read"):
        selected = [t for t in trials if t.counts[key]]
        summary[key].update(trials=len(selected), tasks=len({t.task for t in selected}))
    assert sum(c[k] for k in DISPOSITIONS) == c["detected"]
    return summary


def task_effect(s, o, metric="compatible", aligned=False):
    """Exact task-level arithmetic including a separate ordered-path check."""
    assert s and o and len({t.task for t in s + o}) == 1
    pairs = list(zip(s, o, strict=True) if aligned else product(s, o))
    if aligned:
        assert all(x.rank == y.rank for x, y in pairs)
    row = {"pairs": len(pairs)}
    for key, trials in (("S", s), ("O", o)):
        row["T_" + key] = Fraction(sum(t.duration for t in trials), len(trials))
        row["W_" + key] = Fraction(
            sum(t.counts[metric + "_us"] for t in trials), len(trials)
        )
        row["p_" + key] = Fraction(sum(t.grade for t in trials), len(trials))
    for kind, getter in (
        ("T", lambda x: x.duration),
        ("W", lambda x: x.counts[metric + "_us"]),
    ):
        diff = 0
        for first, second, ordered in (
            ("S", "O", pairs),
            ("O", "S", [(y, x) for x, y in pairs]),
        ):
            order_mean = Fraction(
                sum(getter(x) + (1 - x.grade) * getter(y) for x, y in ordered),
                len(ordered),
            )
            component = Fraction(
                sum(y.grade * getter(x) for x, y in ordered), len(ordered)
            )
            if not aligned:
                assert (
                    order_mean
                    == row[kind + "_" + first]
                    + (1 - row["p_" + first]) * row[kind + "_" + second]
                )
                assert component == row["p_" + second] * row[kind + "_" + first]
            row[kind + "_" + first + second] = order_mean
            row[kind + "_" + first + "_charged"] = component
            diff += component if first == "S" else -component
        assert diff == row[kind + "_SO"] - row[kind + "_OS"]
        row["G" if kind == "T" else "H"] = diff
    row["R"] = row["G"] - row["H"]
    row["W_both"] = row["W_S"] + row["W_O"]
    assert row["W_SO"] <= row["T_SO"] and row["W_OS"] <= row["T_OS"]
    return row


def numeric(rows):
    return [
        {
            k: float(v if k.startswith("p_") or k == "pairs" else v / SECOND)
            for k, v in row.items()
        }
        for row in rows
    ]


def means(rows, keys=None):
    assert rows
    keys = keys or rows[0].keys()
    return {k: fsum(row[k] for row in rows) / len(rows) for k in keys}


def shares(m):
    return {k: ratio(m["W_" + k], m["T_" + k]) for k in ("S", "O")}


def endpoints(sample):
    m = means(sample, ("G", "H", "R", "T_S", "T_O", "W_S", "W_O"))
    rates = shares(m)
    return {
        "G": m["G"],
        "H": m["H"],
        "R": m["R"],
        "share_difference": None if None in rates.values() else rates["S"] - rates["O"],
    }


def overview(rows):
    if not rows:
        return None
    m = means(rows)
    m.update(
        tasks=len(rows),
        pairs=int(sum(r["pairs"] for r in rows)),
        shares=shares(m),
        H_over_G=ratio(m["H"], m["G"]),
        envelope=[m["G"] - m["W_S_charged"], m["G"] + m["W_O_charged"]],
        signs={
            k: {
                "positive": sum(r[k] > 0 for r in rows),
                "zero": sum(r[k] == 0 for r in rows),
                "negative": sum(r[k] < 0 for r in rows),
            }
            for k in ("G", "H", "R")
        },
    )
    m.update(endpoints(rows))
    return m


def bootstrap(rows):
    rng = random.Random(261235)
    draws = [endpoints(rng.choices(rows, k=len(rows))) for _ in range(10000)]
    out = {}
    for k in METRICS:
        values = sorted(d[k] for d in draws if d[k] is not None)
        missing = len(draws) - len(values)
        out[k] = {
            "undefined": missing,
            "range": None if missing else [values[249], values[9749]],
        }
    return out


def deletion(rows):
    values = [endpoints(rows[:i] + rows[i + 1 :]) for i in range(len(rows))]
    return {
        k: {
            "range": [min(r[k] for r in values), max(r[k] for r in values)],
            "positive": sum(r[k] > 0 for r in values),
        }
        for k in METRICS
    }


def concentration(exact):
    out = {}
    for key in ("W_both", "H"):
        order = sorted(exact, key=lambda r: abs(r[key]), reverse=True)
        total = sum(abs(r[key]) for r in exact)
        out[key] = {
            "nonzero_tasks": sum(r[key] != 0 for r in exact),
            "leading_share": [
                float(sum(abs(r[key]) for r in order[:n]) / total) if total else None
                for n in (1, 2)
            ],
        }
        if key == "H":
            out[key]["delete"] = [overview(numeric(order[n:])) for n in (1, 2)]
    return out


def analyze(selected):
    by_task = {k: {} for k in ("S", "O")}
    for k, group in by_task.items():
        for t in selected[k]:
            slot = group.setdefault(t.task, {})
            assert t.rank not in slot
            slot[t.rank] = t
    common = sorted(by_task["S"].keys() & by_task["O"].keys())
    kept = {k: [t for t in selected[k] if t.task in common] for k in by_task}
    effects = {k: [] for k in WINDOWS}
    matched = []
    paired = []
    for task in common:
        s, o = by_task["S"][task], by_task["O"][task]
        for metric in WINDOWS:
            effects[metric].append(
                task_effect(list(s.values()), list(o.values()), metric)
            )
        overlap = sorted(s.keys() & o.keys())
        if overlap:
            sub_s = [s[r] for r in overlap]
            sub_o = [o[r] for r in overlap]
            matched.append(task_effect(sub_s, sub_o))
            paired.append(task_effect(sub_s, sub_o, aligned=True))
    primary = effects["compatible"]
    rows = numeric(primary)
    return {
        "own": {k: inventory(selected[k]) for k in by_task},
        "common": {k: inventory(kept[k]) for k in by_task},
        "primary": overview(rows),
        "bootstrap": bootstrap(rows),
        "leave_one_out": deletion(rows),
        "concentration": concentration(primary),
        "sensitivity": {
            metric: overview(numeric(effects[metric])) for metric in WINDOWS[1:]
        },
        "shared_ranks": {
            "product": overview(numeric(matched)),
            "paired": overview(numeric(paired)),
        },
    }


def evaluate(root, split):
    out = analyze(cohort(root, split))
    assert out["primary"]["tasks"] == {"dev": 9, "test": 39}[split]
    return json.dumps(out, indent=2, sort_keys=True, allow_nan=False) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=("dev", "test"))
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled")
    print(evaluate(args.root, args.split), end="")
