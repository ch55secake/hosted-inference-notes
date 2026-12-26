"""Retrospective check of exact retry repetition from paper 15."""

import json
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
SPLICE = HERE.parent / "research-splice"
COLUMNS = ("requests", "repeats", "output", "repeated_output", "us", "repeated_us")


def rows(path):
    return list(map(json.loads, path.read_bytes().splitlines()))


def selected(part):
    data = rows(SPLICE / (part + ".jsonl"))
    assert all(("retry" in r["calls"]) != r["meta"]["rewrite"]["green"] for r in data)
    return [r for r in data if "retry" in r["calls"]]


def aggregate(items):
    sums = list(map(sum, zip(*items, strict=True)))
    return dict(zip(COLUMNS, sums, strict=True))


def rates(values):
    return {
        "replies_pct": 100 * values["repeats"] / values["requests"],
        "output_pct": 100 * values["repeated_output"] / values["output"],
        "time_pct": 100 * values["repeated_us"] / values["us"],
    }


def tally(part):
    groups = {}
    solved = visible = parsed = repeat_visible = repeat_solved = 0
    for row in selected(part):
        old, new = (row["calls"][k] for k in ("rewrite", "retry"))
        matched = int(old["answer_sha"] == new["answer_sha"])
        n, cost = new["output"], round(1000 * new["ms"])
        values = (1, matched, n, matched * n, cost, matched * cost)
        groups.setdefault(row["group"], []).append(values)
        initial, result = (row["meta"][k] for k in ("rewrite", "retry"))
        good = result["green"] and result["blind"]
        parsed += int(initial["sha"] == result["sha"])
        visible += int(result["green"])
        solved += int(good)
        repeat_visible += matched * result["green"]
        repeat_solved += matched * good
    cluster = [tuple(aggregate(rs).values()) for _, rs in sorted(groups.items())]
    totals = aggregate(cluster)
    raw = rates(totals)
    rng = Random(261220)
    sims = {k: [] for k in raw}
    for _ in range(10000):
        v = rates(aggregate(rng.choices(cluster, k=len(cluster))))
        for k, x in v.items():
            sims[k].append(x)
    return {
        "problems_with_retries": len(groups),
        "problems_with_repeat": sum(v[1] > 0 for v in cluster),
        "equal_parsed": parsed,
        "visible": visible,
        "solved": solved,
        "repeat_visible": repeat_visible,
        "repeat_solved": repeat_solved,
        "totals": totals,
        "rates": raw,
        "ci95_pct": {
            k: [a[249], a[9749]] for k, a in ((k, sorted(v)) for k, v in sims.items())
        },
    }


if __name__ == "__main__":
    print(
        json.dumps(
            {part: tally(part) for part in ("test", "he")}, indent=2, sort_keys=True
        )
    )
