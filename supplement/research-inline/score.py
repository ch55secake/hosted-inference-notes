"""Study 38 measurements over complete tasks, with no per-task publication."""

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from audit import WIDTHS, cohort
from vectors import POLICIES

FIELDS = (
    "trials",
    "tools",
    "reads",
    "read_steps",
    "trials_with_read",
    "singleton",
    "mixed",
    "pure_steps",
    "side",
    "clock",
    "background",
    "guard",
    "unsupported",
    "candidate",
    "candidate_steps",
    "whole",
    "without_single_inference",
    "trials_with_candidate",
)
MEASURES = (
    "attempts",
    "grouped",
    "accepted",
    "restored",
    "saved",
    "load_saved",
    "rejected",
    "fallback",
    "trials_saved",
    "trials_rejected",
)


def merge(stream):
    total = Counter()
    for c in stream:
        total.update(c)
    return total


def pct(a, b):
    return 100 * a / b if b else None


def metrics(group, w):
    counts = merge(group)
    out = {}
    for p in POLICIES:
        v = {m: counts[w, p, m] for m in MEASURES}
        assert v["attempts"] == v["accepted"] + v["rejected"]
        assert v["grouped"] == v["restored"] + v["fallback"]
        assert v["saved"] == v["restored"] - v["attempts"]
        v.update(
            dispatches=counts["reads"] - v["saved"],
            loads=counts["reads"] - v["load_saved"],
            per_100_Read=pct(v["saved"], counts["reads"]),
            per_100_tools=pct(v["saved"], counts["tools"]),
            tasks_saved=sum(c[w, p, "saved"] > 0 for c in group),
        )
        out[p] = v
    assert out["shared"]["dispatches"] == out["vector"]["dispatches"]
    return out


def totals(group):
    counts = merge(group)
    return {
        "tasks": len(group),
        "tasks_with_read": sum(c["reads"] > 0 for c in group),
        "tasks_with_candidate": sum(c["candidate"] > 0 for c in group),
        **{k: counts[k] for k in FIELDS},
    }


def paired(tasks, w):
    rows = []
    for c in tasks:
        vector = c[w, "shared", "saved"]
        rows.append(
            (
                c["reads"],
                c["tools"],
                vector - c[w, "whole", "saved"],
                vector - c[w, "path", "saved"],
                vector,
                c[w, "shared", "load_saved"] - c[w, "vector", "load_saved"],
            )
        )
    labels = ("beyond_whole", "beyond_path", "beyond_single", "loads_beyond_vector")
    total = [sum(v) for v in zip(*rows, strict=True)]
    rng = random.Random(261238)
    slots = [[] for _ in labels]
    for _ in range(10000):
        sample = rng.choices(rows, k=len(rows))
        sums = tuple(map(sum, zip(*sample, strict=True)))
        if sums[0]:
            for i, values in enumerate(slots):
                values.append(pct(sums[i + 2], sums[0]))
    report = {}
    for i, label in enumerate(labels, 2):
        amounts = [row[i] for row in rows]
        absolute = [abs(a) for a in amounts]
        values = sorted(slots[i - 2])
        loo = [pct(total[i] - row[i], total[0] - row[0]) for row in rows]
        report[label] = {
            "count": total[i],
            "per_100_Read": pct(total[i], total[0]),
            "per_100_tools": pct(total[i], total[1]),
            "positive_tasks": sum(t > 0 for t in amounts),
            "negative_tasks": sum(t < 0 for t in amounts),
            "largest_abs_pct": pct(max(absolute), sum(absolute)),
            "leave_out_pct": [min(loo), max(loo)] if None not in loo else None,
            "undefined": 10000 - len(values),
            "interval_pct": [values[249], values[9749]]
            if len(values) == 10000
            else None,
        }
    return report


def summarize(records):
    out = {}
    for model, groups in records.items():
        trial_lists = [groups[i] for i in sorted(groups)]
        primary = [merge(group) for group in trial_lists]
        clean = [
            merge(c for c in group if not c["background"]) for group in trial_lists
        ]
        clean = [group for group in clean if group["trials"]]
        out[model] = {
            "cases": totals(primary),
            "width": {str(w): metrics(primary, w) for w in WIDTHS},
            "paired": paired(primary, 8),
            "no_background": {"cases": totals(clean), "width8": metrics(clean, 8)},
        }
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=("dev", "test"))
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    print(
        json.dumps(
            summarize(cohort(args.root, args.split)),
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
    )
